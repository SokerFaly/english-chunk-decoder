"""Grapheme -> allowed ARPABET phoneme-tuples.

This is the knowledge the aligner uses to map a word's *letters* to its
CMUdict *phonemes*. It is deliberately permissive: the aligner is constrained
hard by the requirement that it consume EVERY phoneme of the real
pronunciation, so an over-broad entry rarely produces a bogus alignment. When
no complete alignment exists, the word is simply skipped (safety net).

Values are sets of tuples of stress-stripped ARPABET symbols. The empty tuple
() means "silent" (the letters are present but produce no phoneme).
"""

# Doubled consonants almost always collapse to the single phoneme.
_DOUBLE = {
    "bb": {("B",)}, "dd": {("D",)}, "ff": {("F",)}, "gg": {("G",), ("JH",)},
    "kk": {("K",)}, "ll": {("L",)}, "mm": {("M",)}, "nn": {("N",)},
    "pp": {("P",)}, "rr": {("R",)}, "tt": {("T",)}, "vv": {("V",)},
    "zz": {("Z",), ("T", "S")}, "cc": {("K",), ("K", "S")},
    "ss": {("S",), ("SH",), ("Z",)},
}

GRAPHEMES = {
    # --- single consonants (with common silent allowances) ---
    "b": {("B",), ()},
    "c": {("K",), ("S",), ("CH",), ("SH",)},
    "d": {("D",), ("JH",), ("T",), ()},
    "f": {("F",), ("V",)},
    "g": {("G",), ("JH",), ("ZH",), ()},
    "h": {("HH",), ()},
    "j": {("JH",), ("Y",), ("HH",)},
    "k": {("K",), ()},
    "l": {("L",), ()},
    "m": {("M",)},
    "n": {("N",), ("NG",)},
    "p": {("P",), ()},
    "q": {("K",)},
    "r": {("R",)},
    "s": {("S",), ("Z",), ("SH",), ("ZH",)},
    "t": {("T",), ("CH",), ("SH",), ("D",), ()},
    "v": {("V",)},
    "w": {("W",), ()},
    "x": {("K", "S"), ("G", "Z"), ("Z",), ("K", "SH")},
    "y": {("Y",), ("IH",), ("IY",), ("AY",), ("AH",)},
    "z": {("Z",), ("ZH",), ("S",), ()},
    # --- single vowels ---
    "a": {("AE",), ("AH",), ("AA",), ("AO",), ("EY",), ("EH",), ("IH",), ("OW",)},
    "e": {("EH",), ("IY",), ("IH",), ("AH",), ("EY",), ("ER",), ()},
    "i": {("IH",), ("IY",), ("AY",), ("AH",), ("Y",), ()},
    "o": {("AA",), ("AH",), ("AO",), ("OW",), ("UH",), ("UW",), ("ER",), ("W",), ()},
    "u": {("AH",), ("UW",), ("UH",), ("ER",), ("IH",), ("Y", "UW"), ("W",), ()},
    # --- vowel teams ---
    "ai": {("EY",), ("EH",), ("AY",), ("AH",), ("IY",)},
    "ay": {("EY",), ("IY",), ("AY",)},
    "au": {("AO",), ("AE",), ("AA",), ("AH",)},
    "aw": {("AO",), ("AA",)},
    "ea": {("IY",), ("EH",), ("EY",), ("AH",), ("IH",)},
    "ee": {("IY",), ("IH",)},
    "ei": {("EY",), ("IY",), ("AY",), ("EH",)},
    "eu": {("Y", "UW"), ("UW",)},
    "ew": {("UW",), ("Y", "UW"), ("OW",)},
    "ey": {("IY",), ("EY",), ("AY",)},
    "ie": {("IY",), ("AY",), ("EH",), ("IH",)},
    "oa": {("OW",), ("AO",)},
    "oe": {("OW",), ("UW",), ("AH",)},
    "oi": {("OY",)},
    "oo": {("UW",), ("UH",), ("AH",), ("OW",)},
    "ou": {("AW",), ("AH",), ("OW",), ("UW",), ("UH",), ("AO",)},
    "ow": {("AW",), ("OW",)},
    "oy": {("OY",)},
    "ue": {("UW",), ("Y", "UW"), ()},
    "ui": {("UW",), ("IH",), ("W", "IH")},
    "uy": {("AY",)},
    "igh": {("AY",)},
    "augh": {("AO",), ("AE",)},
    "eigh": {("EY",), ("AY",)},
    "ough": {("AO",), ("OW",), ("UW",), ("AW",), ("AH", "F"), ("AO", "F")},
    # --- r-controlled ---
    "ar": {("AA", "R"), ("ER",), ("AO", "R"), ("EH", "R")},
    "or": {("AO", "R"), ("ER",), ("R",)},
    "er": {("ER",), ("EH", "R")},
    "ir": {("ER",), ("AY", "R"), ("IH", "R")},
    "ur": {("ER",), ("UH", "R"), ("Y", "UH", "R")},
    "yr": {("ER",), ("IH", "R"), ("AY", "R")},
    "air": {("EH", "R")},
    "are": {("EH", "R"), ("AA", "R")},
    "ear": {("IH", "R"), ("EH", "R"), ("ER",), ("AA", "R")},
    "eer": {("IH", "R")},
    "eir": {("EH", "R"), ("IH", "R")},
    "ere": {("IH", "R"), ("EH", "R"), ("ER",)},
    "ier": {("IH", "R"), ("AY", "R")},
    "ire": {("AY", "R"), ("AY", "ER")},
    "oar": {("AO", "R")},
    "oor": {("UH", "R"), ("AO", "R")},
    "ore": {("AO", "R")},
    "our": {("AW", "R"), ("AO", "R"), ("ER",), ("UH", "R")},
    "ure": {("Y", "UH", "R"), ("UH", "R"), ("ER",)},
    # --- consonant digraphs / trigraphs ---
    "sh": {("SH",)},
    "ch": {("CH",), ("K",), ("SH",)},
    "th": {("TH",), ("DH",), ("T",)},
    "ph": {("F",), ("V",)},
    "gh": {("G",), ("F",), ()},
    "ck": {("K",)},
    "ng": {("NG",), ("NG", "G"), ("N", "JH")},
    "nk": {("NG", "K")},
    "qu": {("K", "W"), ("K",)},
    "wh": {("W",), ("HH",)},
    "wr": {("R",)},
    "kn": {("N",)},
    "gn": {("N",)},
    "mb": {("M",), ("M", "B")},
    "mn": {("M",)},
    "sch": {("SH",), ("S", "K")},
    "tch": {("CH",)},
    "dge": {("JH",)},
    "dg": {("JH",)},
    "gu": {("G",), ("G", "W")},
    "rh": {("R",)},
    "ps": {("S",)},
    "sc": {("S",), ("S", "K"), ("SH",)},
    # --- final stable syllables (high-value, very regular) ---
    "tion": {("SH", "AH", "N"), ("CH", "AH", "N")},
    "sion": {("SH", "AH", "N"), ("ZH", "AH", "N")},
    "cian": {("SH", "AH", "N")},
    "tial": {("SH", "AH", "L")},
    "cial": {("SH", "AH", "L")},
    "cious": {("SH", "AH", "S")},
    "tious": {("SH", "AH", "S")},
    "gious": {("JH", "AH", "S")},
    "ture": {("CH", "ER",)},
    "sure": {("ZH", "ER",), ("SH", "ER",)},
    "ous": {("AH", "S")},
    "le": {("AH", "L"), ("L",)},
}
GRAPHEMES.update(_DOUBLE)

# Longest grapheme we ever need to try (perf bound for the aligner).
MAX_GRAPHEME_LEN = max(len(g) for g in GRAPHEMES)
