"""ARPABET helpers: stress stripping, ARPABET<->IPA display, and a small
IPA->ARPABET tokenizer used to read the seed chunks' intended pronunciations.

All matching in the pipeline is done on *stress-stripped ARPABET tuples*.
IPA is only ever a display convenience (and a way to read the seed file).
"""

# Vowels carry a stress digit in CMUdict (0/1/2). Consonants never do.
VOWELS = {
    "AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER",
    "EY", "IH", "IY", "OW", "OY", "UH", "UW",
}


def strip_stress(phone):
    """'EY1' -> 'EY', 'N' -> 'N'."""
    if phone and phone[-1].isdigit():
        return phone[:-1]
    return phone


def strip_stress_seq(phones):
    return tuple(strip_stress(p) for p in phones)


# ARPABET (stress-stripped) -> General American IPA, for *display only*.
# AH and ER get a context-free single glyph here; build.py picks the
# stress-aware glyph (ʌ/ə, ɝ/ɚ) when it still has the stress digit.
_ARPA_IPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
    "EH": "ɛ", "ER": "ɝ", "EY": "eɪ", "IH": "ɪ", "IY": "i", "OW": "oʊ",
    "OY": "ɔɪ", "UH": "ʊ", "UW": "u",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "F": "f", "G": "ɡ",
    "HH": "h", "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n",
    "NG": "ŋ", "P": "p", "R": "r", "S": "s", "SH": "ʃ", "T": "t",
    "TH": "θ", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}


def arpa_to_ipa(phone_stress_aware):
    """Map a single (possibly stressed) ARPABET phone to a display IPA glyph."""
    base = strip_stress(phone_stress_aware)
    if base == "AH":
        return "ə" if phone_stress_aware.endswith("0") else "ʌ"
    if base == "ER":
        return "ɚ" if phone_stress_aware.endswith("0") else "ɝ"
    return _ARPA_IPA.get(base, base.lower())


def arpa_seq_to_ipa(phones_stress_aware):
    return "".join(arpa_to_ipa(p) for p in phones_stress_aware)


def arpa_tuple_to_ipa(stripped_tuple):
    """Display IPA for a stress-stripped tuple (used for chunk readings)."""
    return "".join(_ARPA_IPA.get(p, p.lower()) for p in stripped_tuple)


# --- IPA -> ARPABET, only rich enough to parse the seed chunk 'ipa' field. ---
# Longest tokens first so greedy matching is unambiguous.
_IPA_ARPA_TOKENS = [
    ("eɪ", ("EY",)), ("aɪ", ("AY",)), ("oʊ", ("OW",)), ("ɔɪ", ("OY",)),
    ("aʊ", ("AW",)), ("tʃ", ("CH",)), ("dʒ", ("JH",)),
    ("ər", ("ER",)), ("ɚ", ("ER",)), ("ɝ", ("ER",)), ("ju", ("Y", "UW")),
    ("ɑ", ("AA",)), ("æ", ("AE",)), ("ʌ", ("AH",)), ("ə", ("AH",)),
    ("ɔ", ("AO",)), ("ɛ", ("EH",)), ("ɪ", ("IH",)), ("i", ("IY",)),
    ("ʊ", ("UH",)), ("u", ("UW",)), ("ɡ", ("G",)), ("θ", ("TH",)),
    ("ʃ", ("SH",)), ("ð", ("DH",)), ("ŋ", ("NG",)), ("ʒ", ("ZH",)),
    ("b", ("B",)), ("d", ("D",)), ("f", ("F",)), ("g", ("G",)),
    ("h", ("HH",)), ("j", ("Y",)), ("k", ("K",)), ("l", ("L",)),
    ("m", ("M",)), ("n", ("N",)), ("p", ("P",)), ("r", ("R",)),
    ("s", ("S",)), ("t", ("T",)), ("v", ("V",)), ("w", ("W",)),
    ("z", ("Z",)),
]


def ipa_to_arpa(ipa):
    """Parse an IPA string (as used in seed_chunks.json) into a stress-stripped
    ARPABET tuple. Returns None if any glyph is unrecognised."""
    out = []
    i = 0
    while i < len(ipa):
        for tok, arpa in _IPA_ARPA_TOKENS:
            if ipa.startswith(tok, i):
                out.extend(arpa)
                i += len(tok)
                break
        else:
            return None
    return tuple(out)
