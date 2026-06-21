"""Build data/chunks.json (enriched seed) and data/word_chunks.json (per-word
verified segmentation) from CMUdict + word frequencies.

Run:  python build.py
See pipeline/README.md for the data-source choices and the algorithm.
"""

import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import cmudict
from wordfreq import zipf_frequency, top_n_list

import config
from align import Alignment
from arpabet import strip_stress_seq, ipa_to_arpa, arpa_tuple_to_ipa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SEED_PATH = os.path.join(HERE, "seed_chunks.json")
OUT_CHUNKS = os.path.join(ROOT, "data", "chunks.json")
OUT_WORDS = os.path.join(ROOT, "data", "word_chunks.json")
DATA_VERSION = "2026-06-20-phase1"

VOWEL_LETTERS = set("aeiou")


def is_cons_letter(c):
    return c.isalpha() and c not in VOWEL_LETTERS


# --------------------------------------------------------------------------
# Seed chunks: split into literal / magic-e / slippery(excluded) and attach
# their intended (stress-stripped ARPABET) readings.
# --------------------------------------------------------------------------
def intended_readings(chunk):
    """Set of acceptable stress-stripped ARPABET tuples for a chunk."""
    pat = chunk["pattern"]
    if chunk.get("matchType") == "vce":
        # magic-e: the value is the long-vowel reading of the vowel letter.
        v = pat[0]
        if v == "a":
            return {("EY",)}
        if v == "i":
            return {("AY",)}
        if v == "o":
            return {("OW",)}
        if v == "u":
            return {("Y", "UW"), ("UW",)}
        return set()
    # 'th' is stable across two readings; accept both.
    if pat == "th":
        return {("TH",), ("DH",)}
    r = ipa_to_arpa(chunk["ipa"])
    return {r} if r else set()


def position_ok(category, position, a, plen, wlen):
    if category in config.POSITION_FREE_CATEGORIES:
        return True
    end = a + plen
    if position == "initial":
        return a == 0
    if position == "final":
        return end == wlen
    if position == "medial":
        return a > 0 and end < wlen
    return True  # 'any' / 'split'


def literal_occurrences(word, pattern, category, position):
    plen = len(pattern)
    wlen = len(word)
    i = word.find(pattern)
    while i != -1:
        if position_ok(category, position, i, plen, wlen):
            yield i
        i = word.find(pattern, i + 1)


# --------------------------------------------------------------------------
# Corpus
# --------------------------------------------------------------------------
def build_corpus():
    d = cmudict.dict()
    words = []
    seen = set()
    for w in top_n_list("en", config.TOP_N_WORDS):
        if not w.isalpha() or len(w) < 2:
            continue
        if w in seen:
            continue
        prons = d.get(w)
        if not prons:
            continue
        z = zipf_frequency(w, "en")
        if z < config.MIN_WORD_ZIPF:
            continue
        seen.add(w)
        phones_stress = tuple(prons[0])
        phones = strip_stress_seq(prons[0])
        words.append((w, z, Alignment(w, phones, phones_stress)))
    return words


# --------------------------------------------------------------------------
# Global chunk statistics
# --------------------------------------------------------------------------
def compute_stats(seed, corpus):
    stats = {}  # chunk id -> dict(consistency, matched_w, support, top_readings)
    for chunk in seed["chunks"]:
        cid = chunk["id"]
        pat = chunk["pattern"]
        cat = chunk["category"]
        pos = chunk["position"]
        intended = intended_readings(chunk)
        matched_w = 0.0
        total_w = 0.0
        support = set()
        reading_w = {}      # reading tuple -> weight (for slippery readings display)
        reading_ex = {}     # reading tuple -> best example word

        is_vce = chunk.get("matchType") == "vce"
        for (w, z, A) in corpus:
            if not A.ok:
                continue
            if is_vce:
                v = pat[0]
                sites = []
                for a in range(len(w) - 2):
                    if w[a] == v and w[a + 2] == "e" and is_cons_letter(w[a + 1]):
                        sites.append(a)
                for a in sites:
                    # magic-e is a *stressed* long-vowel phenomenon; unstressed
                    # final syllables (-ate, -ive, -ace) are a different beast
                    # and must not dilute the score.
                    if not A.is_stressed(a, a + 1):
                        continue
                    pv = A.verify_span(a, a + 1)
                    pc = A.verify_span(a + 1, a + 2)
                    pe = A.verify_span(a + 2, a + 3)
                    if pv is None or pc is None or pe is None:
                        continue  # alignment ambiguous here -> can't judge, skip
                    total_w += z
                    if pv in intended and pe == () and len(pc) == 1:
                        matched_w += z
                        support.add(w)
            else:
                for a in literal_occurrences(w, pat, cat, pos):
                    b = a + len(pat)
                    # r-controlled vowels only behave as such before a
                    # consonant / word end (not 'spirit', 'fire' -> 'ire').
                    if cat == "r-controlled" and b < len(w) and w[b] in VOWEL_LETTERS:
                        continue
                    ph = A.verify_span(a, b)
                    if ph is None:
                        continue  # alignment ambiguous here -> can't judge, skip
                    total_w += z
                    reading_w[ph] = reading_w.get(ph, 0.0) + z
                    if ph not in reading_ex or z > reading_ex[ph][1]:
                        reading_ex[ph] = (w, z)
                    if ph in intended:
                        matched_w += z
                        support.add(w)
        consistency = (matched_w / total_w) if total_w > 0 else 0.0
        stats[cid] = {
            "consistency": consistency,
            "matched_w": matched_w,
            "support": len(support),
            "reading_w": reading_w,
            "reading_ex": reading_ex,
        }
    return stats


def decide_status(chunk, st):
    if chunk["category"] == "excluded":
        return "excluded"
    if (st["consistency"] >= config.CONSISTENCY_CONFIRMED
            and st["support"] >= config.MIN_DISTINCT_WORDS
            and st["matched_w"] >= config.MIN_COVERAGE_WEIGHT):
        return "confirmed"
    return "candidate"


def top_readings(st, limit=5):
    items = sorted(st["reading_w"].items(), key=lambda kv: -kv[1])
    out = []
    for ph, _w in items[:limit]:
        ex = st["reading_ex"].get(ph, ("", 0))[0]
        ipa = arpa_tuple_to_ipa(ph)
        out.append(f"{ipa} ({ex})" if ex else ipa)
    return out


# --------------------------------------------------------------------------
# Per-word segmentation
# --------------------------------------------------------------------------
def select_intervals(spans):
    """Max-coverage (sum of letter lengths) non-overlapping subset, via
    weighted interval scheduling with weight = letters covered."""
    if not spans:
        return []
    spans = sorted(spans, key=lambda s: (s["b"], s["a"]))
    n = len(spans)
    weight = [s["b"] - s["a"] for s in spans]
    # p[i] = index of the rightmost span that ends at or before span i starts
    p = [-1] * n
    for i in range(n):
        for j in range(i - 1, -1, -1):
            if spans[j]["b"] <= spans[i]["a"]:
                p[i] = j
                break
    dp = [0] * (n + 1)        # dp[i] over first i spans
    for i in range(1, n + 1):
        incl = weight[i - 1] + dp[p[i - 1] + 1]
        dp[i] = max(dp[i - 1], incl)
    chosen = []
    i = n
    while i > 0:
        incl = weight[i - 1] + dp[p[i - 1] + 1]
        if incl >= dp[i - 1]:
            chosen.append(spans[i - 1])
            i = p[i - 1] + 1
        else:
            i -= 1
    chosen.reverse()
    return chosen


def segment_word(w, A, confirmed_literals, magic_confirmed, warn_chunks):
    L = len(w)
    spans = []
    for ch in confirmed_literals:
        pat = ch["pattern"]
        for a in literal_occurrences(w, pat, ch["category"], ch["position"]):
            b = a + len(pat)
            ph = A.verify_span(a, b)
            if ph is not None and ph in ch["_intended"]:
                spans.append({"a": a, "b": b, "kind": "chunk", "ch": ch, "ph": ph})
    for ch in magic_confirmed:
        v = ch["pattern"][0]
        for a in range(L - 2):
            if w[a] == v and w[a + 2] == "e" and is_cons_letter(w[a + 1]):
                pv = A.verify_span(a, a + 1)
                pc = A.verify_span(a + 1, a + 2)
                pe = A.verify_span(a + 2, a + 3)
                if pv in ch["_intended"] and pe == () and pc is not None and len(pc) == 1:
                    spans.append({"a": a, "b": a + 3, "kind": "magic", "ch": ch, "ph": pv})
    # dedupe identical letter spans (e.g. er_any vs er_final) -> keep first
    seen_span = set()
    uniq = []
    for s in sorted(spans, key=lambda s: (s["a"], -(s["b"] - s["a"]))):
        key = (s["a"], s["b"], s["kind"])
        if key in seen_span:
            continue
        seen_span.add(key)
        uniq.append(s)
    selected = select_intervals(uniq)

    owner = [None] * L
    covered = [False] * L
    for s in selected:
        a, b = s["a"], s["b"]
        if s["kind"] == "magic":
            owner[a] = ("magic_v", s)
            owner[a + 2] = ("magic_e", s)
            for i in range(a, b):
                covered[i] = True
        else:
            for i in range(a, b):
                owner[i] = ("chunk", s)
                covered[i] = True

    # warnings fill only fully-uncovered gaps
    for ch in warn_chunks:
        pat = ch["pattern"]
        for a in literal_occurrences(w, pat, ch["category"], ch["position"]):
            b = a + len(pat)
            if any(covered[i] for i in range(a, b)):
                continue
            heard = A.display_ipa(a, b)
            for i in range(a, b):
                owner[i] = ("warn", {"a": a, "b": b, "ch": ch, "heard": heard})
                covered[i] = True

    # build segs
    segs = []
    i = 0
    while i < L:
        o = owner[i]
        if o is None:
            j = i
            buf = []
            while j < L and owner[j] is None:
                buf.append(w[j])
                j += 1
            segs.append({"t": "".join(buf)})
            i = j
        elif o[0] == "chunk":
            s = o[1]
            ch = s["ch"]
            ipa = A.display_ipa(s["a"], s["b"]) or arpa_tuple_to_ipa(s["ph"])
            segs.append({"t": w[s["a"]:s["b"]], "id": ch["id"],
                         "ipa": ipa, "cat": ch["category"]})
            i = s["b"]
        elif o[0] == "magic_v":
            s = o[1]
            ch = s["ch"]
            ipa = A.display_ipa(i, i + 1) or arpa_tuple_to_ipa(s["ph"])
            segs.append({"t": w[i], "id": ch["id"], "ipa": ipa,
                         "cat": "magic-e", "magic": "v"})
            i += 1
        elif o[0] == "magic_e":
            s = o[1]
            segs.append({"t": w[i], "id": s["ch"]["id"], "cat": "magic-e", "magic": "e"})
            i += 1
        elif o[0] == "warn":
            s = o[1]
            ch = s["ch"]
            # readings/category live once in chunks.json; the app looks them up
            # by id, so we don't repeat them per word here.
            seg = {"t": w[s["a"]:s["b"]], "warn": True, "id": ch["id"]}
            if s.get("heard"):
                seg["heard"] = s["heard"]
            segs.append(seg)
            i = s["b"]
    return segs


def has_signal(segs):
    return any(("id" in s) or s.get("warn") for s in segs)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    with open(SEED_PATH, encoding="utf-8") as f:
        seed = json.load(f)

    print(f"Loading corpus (top {config.TOP_N_WORDS}, zipf>={config.MIN_WORD_ZIPF}) ...")
    corpus = build_corpus()
    aligned = sum(1 for _w, _z, A in corpus if A.ok)
    print(f"  {len(corpus)} words, {aligned} aligned "
          f"({aligned / len(corpus) * 100:.1f}%).")

    print("Computing chunk statistics ...")
    stats = compute_stats(seed, corpus)

    # enrich seed -> data/chunks.json
    max_w = max((stats[c["id"]]["matched_w"] for c in seed["chunks"]), default=1.0) or 1.0
    counts = {"confirmed": 0, "candidate": 0, "excluded": 0}
    for chunk in seed["chunks"]:
        st = stats[chunk["id"]]
        status = decide_status(chunk, st)
        chunk["status"] = status
        chunk["consistency"] = round(st["consistency"], 3)
        chunk["coverage"] = round(st["matched_w"] / max_w, 3)
        chunk["support"] = st["support"]
        if chunk["category"] == "excluded":
            rd = top_readings(st)
            if rd:
                chunk["readings"] = rd
        counts[status] += 1

    seed["schemaVersion"] = seed.get("schemaVersion", "0.1.0")
    seed["dataVersion"] = DATA_VERSION
    seed["updated"] = "2026-06-20"
    seed["phase"] = 1
    seed["description"] = ("Phase-1 data-validated chunk inventory. consistency/"
                           "coverage/support computed from CMUdict + wordfreq by "
                           "pipeline/build.py.")
    seed["scoreStatus"] = ("consistency = freq-weighted P(intended reading | chunk); "
                           "coverage = matched Zipf weight normalised to max; "
                           "support = distinct words confirming the reading.")
    seed["fieldDocs"]["consistency"] = "0..1, freq-weighted P(intended reading | pattern, position)"
    seed["fieldDocs"]["coverage"] = "0..1, matched Zipf weight normalised to the max across chunks"
    seed["fieldDocs"]["support"] = "count of distinct corpus words that read this chunk as intended"
    seed["fieldDocs"]["status"] = ("confirmed (data-validated) | candidate (insufficient "
                                   "consistency/coverage) | excluded (slippery, shown as ⚠ only)")
    # keep the category list in sync with the actual chunk categories
    # (e.g. the meaning-laden 'affix-prefix' is retagged to the neutral
    # phonetic 'syllable' in the seed; see DECISIONS D23)
    seed["categories"] = sorted({c["category"] for c in seed["chunks"]})
    seed["counts"] = {
        "total": len(seed["chunks"]),
        "confirmed": counts["confirmed"],
        "candidate": counts["candidate"],
        "excluded": counts["excluded"],
        "categories": len(seed.get("categories", [])),
    }

    os.makedirs(os.path.dirname(OUT_CHUNKS), exist_ok=True)
    with open(OUT_CHUNKS, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=2)
    print(f"  wrote {OUT_CHUNKS}  "
          f"(confirmed {counts['confirmed']}, candidate {counts['candidate']}, "
          f"excluded {counts['excluded']})")

    # prepare chunk groups for per-word segmentation
    confirmed_literals = []
    magic_confirmed = []
    warn_chunks = []
    for chunk in seed["chunks"]:
        chunk["_intended"] = intended_readings(chunk)
        if chunk["status"] == "excluded":
            chunk["_readings"] = chunk.get("readings", [])
            warn_chunks.append(chunk)
        elif chunk["status"] == "confirmed":
            if chunk.get("matchType") == "vce":
                magic_confirmed.append(chunk)
            else:
                confirmed_literals.append(chunk)
    # longer patterns first so longer chunks are discovered (selection also prefers length)
    confirmed_literals.sort(key=lambda c: -len(c["pattern"]))

    print("Segmenting words ...")
    words_out = {}
    n_signal = 0
    for (w, z, A) in corpus[:config.APP_WORD_LIMIT]:
        if not A.ok:
            continue
        segs = segment_word(w, A, confirmed_literals, magic_confirmed, warn_chunks)
        words_out[w] = segs
        if has_signal(segs):
            n_signal += 1

    word_doc = {
        "schemaVersion": "1.0.0",
        "dataVersion": DATA_VERSION,
        "generated": "2026-06-20",
        "source": "CMUdict (pronunciation) + wordfreq (frequency); see /NOTICE",
        "thresholds": {
            "consistencyConfirmed": config.CONSISTENCY_CONFIRMED,
            "minDistinctWords": config.MIN_DISTINCT_WORDS,
            "minCoverageWeight": config.MIN_COVERAGE_WEIGHT,
        },
        "fieldDocs": {
            "words": "word -> ordered segments partitioning its letters",
            "seg.t": "the letters of this segment",
            "seg.id": "chunk id (present iff this segment is a verified chunk or a ⚠ warning)",
            "seg.ipa": "this word's actual reading of the chunk (omitted for plain/silent)",
            "seg.cat": "chunk category for UI colour",
            "seg.magic": "'v' = magic-e vowel, 'e' = the silent remote-control e",
            "seg.warn": "true = slippery spelling shown as ⚠ (look up readings/category in chunks.json by id)",
            "seg.heard": "this word's actual reading of the slippery spelling, if alignable",
            "(plain)": "a segment with only 't' is ordinary text (no reliable chunk)",
        },
        "counts": {"words": len(words_out), "withSignal": n_signal},
        "words": words_out,
    }
    with open(OUT_WORDS, "w", encoding="utf-8") as f:
        # compact: this file is fetched by the app, not hand-edited
        json.dump(word_doc, f, ensure_ascii=False, separators=(",", ":"))
    size_kb = os.path.getsize(OUT_WORDS) / 1024
    print(f"  wrote {OUT_WORDS}  ({len(words_out)} words, {n_signal} with chunks/warn, "
          f"{size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
