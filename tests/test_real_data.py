"""The shipped vocabulary: it loads, meets the spec's minimums, and always scans 5-7-5."""

import random
import sys
from collections import Counter
from pathlib import Path

import pytest

from haiku.generator import build_default
from haiku.syllables import count_text

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))

MESSAGES = [
    "",
    "good morning roshi",
    "this drone is so peaceful tonight",
    "thanks for the music",
    "goodnight everyone",
    "it's snowing here, so cold",
    "the rain on the window and this ambient set",
    "what is the sound of one hand clapping?",
    "I feel lost today",
    "first time listening, hello!",
    "autumn leaves everywhere",
    "the stream went silent for a second",
    "summer heat and synth pads",
    "spring blossoms outside",
    "this track is so dark and deep",
    "the light through the trees at dawn",
]


@pytest.fixture(scope="module")
def gen():
    return build_default(DATA, random.Random(0))


def test_real_data_loads(gen):
    assert gen.lex.nouns


def test_vocabulary_minimums(gen):
    lex = gen.lex
    assert len(lex.nouns) >= 150
    assert len(lex.verbs) >= 80
    assert len(lex.adjectives) >= 60
    assert len(lex.places) >= 60


def test_seasons_are_adjectives(gen):
    words = {a.key for a in gen.lex.adjectives}
    assert {"spring", "summer", "autumn", "winter"} <= words


def test_both_worlds(gen):
    worlds = Counter(n.world for n in gen.lex.nouns)
    assert worlds["zen"] >= 60
    assert worlds["radio"] >= 60


def test_every_tag_used(gen):
    lex = gen.lex
    words = [*lex.nouns, *lex.verbs.values(), *lex.adjectives, *lex.places]
    uses = Counter(t for w in words for t in w.tags)
    thin = {t: uses[t] for t in lex.tags if uses[t] < 5}
    assert not thin, f"tags used by fewer than 5 words: {thin}"


def test_shape_minimum():
    import yaml
    shapes = yaml.safe_load((DATA / "shapes.yml").read_text())
    assert len(shapes) >= 30
    assert any("{fragment}" in s["pattern"] for s in shapes)
    assert any(s["pattern"].endswith("?") for s in shapes)


def test_2000_haiku_scan():
    g = build_default(DATA, random.Random(7))
    for i in range(2000):
        h = g.compose(MESSAGES[i % len(MESSAGES)])
        assert [count_text(l) for l in h.lines] == [5, 7, 5], h.lines


def test_space_is_large():
    from space import measure
    n5, n7, total = measure(DATA)
    assert total == n5 * n7 * n5
    assert total >= 1_000_000


def test_fallbacks_rare(gen):
    g = build_default(DATA, random.Random(11))
    fallback = {f.lines for f in g.fallbacks}
    hits = sum(g.compose(MESSAGES[i % len(MESSAGES)]).lines in fallback for i in range(500))
    assert hits < 5, f"{hits}/500 composes fell back"


def test_no_noun_acts_its_own_name(gen):
    """'the pulse is pulsing', 'the echo echoes': a noun never takes the verb it names."""
    lex = gen.lex
    clashes = []
    for n in lex.nouns:
        names = {n.sg, n.pl} - {None}
        for a in n.acts:
            v = lex.verbs[a]
            if {v.sg, v.pl} & names:
                clashes.append(f"{n.sg} / {a}")
    assert not clashes, clashes


REVIEW_MESSAGES = ["", "good night everyone", "Roshi, what is silence?", "<@123>",
                   "thanks for the stream", "an oblique strategy please",
                   "winter rain on the water", "おやすみ"]


def _content_tokens(line):
    from haiku.themes import STOPWORDS, tokenize
    return [t for t in tokenize(line) if t not in STOPWORDS]


def test_no_word_repeated_within_a_line():
    """'sine wave on the wave', 'dark tea in the dark': the spec's anti-goal."""
    g = build_default(DATA, random.Random(11))
    bad = []
    for i in range(3000):
        for line in g.compose(REVIEW_MESSAGES[i % len(REVIEW_MESSAGES)]).lines:
            toks = _content_tokens(line)
            if len(toks) != len(set(toks)):
                bad.append(line)
    assert not bad, bad[:10]


def test_fragment_punctuation_does_not_collide():
    """'courage!, like the bowl', 'who is it for?: the crane drifts'."""
    import re
    g = build_default(DATA, random.Random(3))
    clash = re.compile(r"[!?:;)][,:;]")
    bad = set()
    for i in range(1500):
        for line in g.compose("an oblique strategy", want_strategy=True).lines:
            if clash.search(line):
                bad.add(line)
    assert not bad, sorted(bad)[:10]
