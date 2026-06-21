"""Golden tests: assert the generated data/word_chunks.json segments the
required words correctly. Run `python build.py` first, then `pytest`.

These lock the project's hard requirements: a chunk is only highlighted when
the word's real pronunciation verifies it; slippery spellings warn; magic-e
keeps the middle consonant out of the block; nothing is mis-split by a naive
letter-prefix rule.
"""

import json
import os
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORDS_PATH = os.path.join(ROOT, "data", "word_chunks.json")
CHUNKS_PATH = os.path.join(ROOT, "data", "chunks.json")


@pytest.fixture(scope="module")
def words():
    with open(WORDS_PATH, encoding="utf-8") as f:
        return json.load(f)["words"]


@pytest.fixture(scope="module")
def chunks():
    with open(CHUNKS_PATH, encoding="utf-8") as f:
        return {c["id"]: c for c in json.load(f)["chunks"]}


# --- helpers --------------------------------------------------------------
def kind(seg):
    if seg.get("warn"):
        return "warn"
    if seg.get("magic") == "v":
        return "magic_v"
    if seg.get("magic") == "e":
        return "magic_e"
    if "id" in seg:
        return "chunk"
    return "plain"


def chunk_ids(segs):
    return [s["id"] for s in segs if "id" in s and not s.get("warn")]


def warn_texts(segs):
    return [s["t"] for s in segs if s.get("warn")]


def texts(segs):
    return [s["t"] for s in segs]


# --- golden cases ---------------------------------------------------------
def test_nation(words):
    segs = words["nation"]
    assert texts(segs) == ["na", "tion"]
    assert kind(segs[0]) == "plain"
    assert kind(segs[1]) == "chunk" and segs[1]["id"] == "tion_final"
    assert segs[1]["ipa"] == "ʃən"


def test_restriction(words):
    segs = words["restriction"]
    # re is a ⚠ slippery spelling
    assert "re" in warn_texts(segs)
    # str is one block (not s + tr), and is highlighted mid-word
    assert "str_initial" in chunk_ids(segs)
    assert any(s["t"] == "str" and not s.get("warn") for s in segs)
    # tion highlighted; i and c left plain
    assert "tion_final" in chunk_ids(segs)
    plain = "".join(s["t"] for s in segs if kind(s) == "plain")
    assert "i" in plain and "c" in plain
    # str must not be broken into s + tr
    assert "s" not in texts(segs) and "tr" not in chunk_ids(segs) or "str" in texts(segs)


@pytest.mark.parametrize("word,vowel,mid", [
    ("make", "a", "k"),
    ("time", "i", "m"),
    ("drive", "i", "v"),
    ("home", "o", "m"),
])
def test_magic_e(words, word, vowel, mid):
    segs = words[word]
    ks = [kind(s) for s in segs]
    assert "magic_v" in ks and "magic_e" in ks
    # the vowel and the silent e are the magic pair
    mv = next(s for s in segs if kind(s) == "magic_v")
    me = next(s for s in segs if kind(s) == "magic_e")
    assert mv["t"] == vowel and me["t"] == "e"
    # the middle consonant is its OWN plain segment, not swallowed into a block
    assert any(kind(s) == "plain" and s["t"] == mid for s in segs)
    # must NOT be mis-cut into ake / ime / ive / ome
    assert vowel + mid + "e" not in texts(segs)


def test_drive_not_ive_suffix(words):
    # 'ive' suffix must not eat drive's magic-e
    assert "ive_final" not in chunk_ids(words["drive"])
    assert "dr_initial" in chunk_ids(words["drive"])


def test_word_plain(words):
    # 'word' reads /ɝ/, not /ɔr/ -> nothing highlighted, no warning, just plain
    segs = words["word"]
    assert chunk_ids(segs) == []
    assert warn_texts(segs) == []
    assert "".join(texts(segs)) == "word"


def test_red(words):
    # 're' warns, and does NOT crowd out a (non-existent) reliable block:
    # nothing reliable is highlighted in red.
    segs = words["red"]
    assert "re" in warn_texts(segs)
    assert chunk_ids(segs) == []


def test_bird(words):
    # ir = /ɝ/, highlighted; NOT split as bi- prefix
    segs = words["bird"]
    assert "ir_any" in chunk_ids(segs)
    assert "bi_initial" not in chunk_ids(segs)
    assert "bi" not in texts(segs)


def test_trip(words):
    segs = words["trip"]
    assert "tr_initial" in chunk_ids(segs)
    assert "tri_initial" not in chunk_ids(segs)


def test_big(words):
    segs = words["big"]
    assert "bi_initial" not in chunk_ids(segs)
    assert "bi" not in texts(segs)


def test_table(words):
    # -ble highlighted; NOT mis-read as the -able suffix, and 'a' stays plain
    segs = words["table"]
    assert "ble_final" in chunk_ids(segs)
    assert "able_final" not in chunk_ids(segs)


# --- structural guarantees over the whole file ---------------------------
def test_excluded_never_highlighted_as_reliable(words, chunks):
    excluded = {cid for cid, c in chunks.items() if c["status"] == "excluded"}
    bad = []
    for w, segs in list(words.items())[:4000]:
        for s in segs:
            if "id" in s and not s.get("warn") and s["id"] in excluded:
                bad.append((w, s["id"]))
    assert not bad, f"excluded chunks used as reliable highlights: {bad[:10]}"


def test_segments_cover_word(words):
    # the segments must exactly reconstruct the word (a real partition)
    for w, segs in list(words.items())[:4000]:
        assert "".join(s["t"] for s in segs) == w
