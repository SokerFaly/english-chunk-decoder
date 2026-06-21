"""Letter <-> phoneme alignment.

Given a word's letters and its real (stress-stripped) CMUdict pronunciation,
find the best grapheme segmentation that consumes *every* letter and *every*
phoneme, using only mappings allowed by graphemes.GRAPHEMES.

The point is verification, not guessing: a chunk (a span of letters) is only
trusted when the real pronunciation forces those exact letters to read those
exact phonemes, unambiguously. `Alignment.verify_span` enforces that — it
returns the phonemes for a letter span only when every optimal alignment
agrees on both the span's boundaries and its phonemes. Otherwise the caller
treats the span as uncertain and leaves it plain (the project's safety net).
"""

from graphemes import GRAPHEMES, MAX_GRAPHEME_LEN
from arpabet import arpa_seq_to_ipa

NEG = float("-inf")


def _score(letter_len):
    # Prefer fewer, longer graphemes (phonics-preferred segmentation).
    return letter_len * letter_len


class Alignment:
    def __init__(self, letters, phones, phones_stress=None):
        self.letters = letters
        self.phones = phones          # tuple of stress-stripped ARPABET
        self.phones_stress = phones_stress if phones_stress is not None else phones
        self.ok = False
        self.best = NEG
        self._node_pp = {}            # letter index -> set of optimal phone positions
        self._crossed = set()         # letter indices strictly skipped by an optimal edge
        self._build()

    def _build(self):
        L = len(self.letters)
        P = len(self.phones)
        letters, phones = self.letters, self.phones

        # forward best scores
        fwd = [[NEG] * (P + 1) for _ in range(L + 1)]
        fwd[0][0] = 0
        edges = []  # (i, p, j, q) edges that exist at all
        for i in range(L):
            for p in range(P + 1):
                if fwd[i][p] == NEG:
                    continue
                base = fwd[i][p]
                maxg = min(MAX_GRAPHEME_LEN, L - i)
                for lg in range(1, maxg + 1):
                    g = letters[i:i + lg]
                    opts = GRAPHEMES.get(g)
                    if not opts:
                        continue
                    for t in opts:
                        k = len(t)
                        if p + k <= P and tuple(phones[p:p + k]) == t:
                            j, q = i + lg, p + k
                            sc = base + _score(lg)
                            if sc > fwd[j][q]:
                                fwd[j][q] = sc
        best = fwd[L][P]
        if best == NEG:
            return  # no complete alignment -> word unalignable

        # backward best scores
        bwd = [[NEG] * (P + 1) for _ in range(L + 1)]
        bwd[L][P] = 0
        for i in range(L, -1, -1):
            for p in range(P, -1, -1):
                if i == L and p == P:
                    continue
                if i == L:
                    continue
                best_here = NEG
                maxg = min(MAX_GRAPHEME_LEN, L - i)
                for lg in range(1, maxg + 1):
                    g = letters[i:i + lg]
                    opts = GRAPHEMES.get(g)
                    if not opts:
                        continue
                    for t in opts:
                        k = len(t)
                        if p + k <= P and tuple(phones[p:p + k]) == t:
                            nb = bwd[i + lg][p + k]
                            if nb != NEG:
                                cand = _score(lg) + nb
                                if cand > best_here:
                                    best_here = cand
                bwd[i][p] = best_here

        # nodes & edges that lie on some optimal path
        node_pp = {a: set() for a in range(L + 1)}
        for a in range(L + 1):
            for p in range(P + 1):
                if fwd[a][p] != NEG and bwd[a][p] != NEG and fwd[a][p] + bwd[a][p] == best:
                    node_pp[a].add(p)
        crossed = set()
        for i in range(L):
            for p in node_pp[i]:
                if fwd[i][p] == NEG:
                    continue
                maxg = min(MAX_GRAPHEME_LEN, L - i)
                for lg in range(1, maxg + 1):
                    g = letters[i:i + lg]
                    opts = GRAPHEMES.get(g)
                    if not opts:
                        continue
                    for t in opts:
                        k = len(t)
                        j, q = i + lg, p + k
                        if q <= P and tuple(phones[p:p + k]) == t and bwd[j][q] != NEG:
                            if fwd[i][p] + _score(lg) + bwd[j][q] == best:
                                for inner in range(i + 1, j):
                                    crossed.add(inner)

        self.ok = True
        self.best = best
        self._node_pp = node_pp
        self._crossed = crossed

    def _boundary_pp(self, a):
        """Return the single optimal phone-position at letter boundary `a`, or
        None if `a` is not a clean, unambiguous boundary across all optimal
        alignments."""
        L = len(self.letters)
        if a == 0:
            return 0
        if a == L:
            return len(self.phones)
        if a in self._crossed:
            return None
        pps = self._node_pp.get(a)
        if not pps or len(pps) != 1:
            return None
        return next(iter(pps))

    def phone_range(self, a, b):
        """The phone index range [pa, pb) that letters [a, b) map to, or None if
        that attribution is ambiguous across optimal alignments."""
        if not self.ok:
            return None
        pa = self._boundary_pp(a)
        pb = self._boundary_pp(b)
        if pa is None or pb is None or pb < pa:
            return None
        return (pa, pb)

    def verify_span(self, a, b):
        """Stress-stripped phonemes that letters [a, b) read in THIS word, only
        if unambiguous. Else None."""
        r = self.phone_range(a, b)
        if r is None:
            return None
        return tuple(self.phones[r[0]:r[1]])

    def display_ipa(self, a, b):
        """Stress-aware IPA for letters [a, b) (so AH0 shows as ə not ʌ)."""
        r = self.phone_range(a, b)
        if r is None:
            return None
        return arpa_seq_to_ipa(self.phones_stress[r[0]:r[1]])

    def is_stressed(self, a, b):
        """True if any phone in letters [a, b) carries primary/secondary stress."""
        r = self.phone_range(a, b)
        if r is None:
            return False
        return any(p[-1] in "12" for p in self.phones_stress[r[0]:r[1]])
