"""Tunable thresholds for the pipeline. Defaults are deliberately conservative
(correctness first); revisit with the miss-log feedback loop, not by guessing.
"""

# --- corpus scope ---------------------------------------------------------
# How many of the most frequent words to pull from wordfreq for BOTH the
# statistics corpus and (a prefix of) the per-word app data.
TOP_N_WORDS = 12000
# Ignore words rarer than this Zipf value entirely (very long tail = noise).
MIN_WORD_ZIPF = 2.0
# Words actually written to data/word_chunks.json (must be alignable). Keeping
# this >= the stats corpus is fine; the limiter is alignability + zipf.
APP_WORD_LIMIT = 12000

# --- chunk confirmation thresholds ---------------------------------------
# IMPORTANT: the real correctness guard is *per-word* verification — every
# highlight in word_chunks.json is re-checked against that specific word's
# CMUdict pronunciation. This global floor exists only to drop *degenerate*
# patterns whose intended reading almost never actually occurs (e.g. the rime
# 'ed' /ɛd/, drowned by the past-tense suffix at ~2% — it must stay
# un-highlighted so the ⚠ on 're' is not crowded out in words like "red").
# Strong-but-exception-ridden patterns (magic-e, r-controlled) sit at
# 0.3–0.6 and are legitimately highlightable wherever the word verifies them,
# so the floor is deliberately low. Raising it drops real coverage; the
# per-word check keeps correctness regardless.
CONSISTENCY_CONFIRMED = 0.30   # min freq-weighted share of the intended reading to keep the pattern
MIN_DISTINCT_WORDS = 3         # at least this many distinct words read as intended
MIN_COVERAGE_WEIGHT = 6.0      # sum of Zipf weights of words reading as intended

# Categories whose chunks may match at ANY position (verified purely by the
# real pronunciation, per the "str/tr can occur mid-word" requirement).
# Everything else keeps the seed's position constraint.
POSITION_FREE_CATEGORIES = {
    "consonant-blend",
    "digraph-trigraph",
    "final-consonant-cluster",
    "final-stable-syllable",
    "consonant-le",
}
