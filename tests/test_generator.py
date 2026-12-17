import random
import re
from pathlib import Path

import pytest
import yaml

from haiku.generator import Haiku, HaikuGenerator, load_fallbacks
from haiku.grammar import load_shapes
from haiku.lexicon import load_lexicon
from haiku.strategies import StrategyBook, load_strategies
from haiku.syllables import SyllableCounter, load_counter
from haiku.themes import STOPWORDS, tokenize

FIX = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parent.parent
counter = SyllableCounter()
lex = load_lexicon(FIX / "lexicon_gen", FIX / "tags.yml", counter)
shapes = load_shapes(FIX / "shapes_gen.yml", lex)
book = StrategyBook(yaml.safe_load((ROOT / "data" / "strategies.yml").read_text()), lex)
fallbacks = load_fallbacks(FIX / "fallback.yml", counter)
FALLBACK_LINES = {l for f in fallbacks for l in f.lines}


def gen(seed, **kw):
    return HaikuGenerator(lex, shapes, book, fallbacks, random.Random(seed), **kw)


def tagged_forms(*tags):
    forms = set()
    for n in lex.nouns:
        if n.tags & set(tags):
            forms |= {n.sg, n.pl} - {None}
    for v in lex.verbs.values():
        if v.tags & set(tags):
            forms |= {v.sg, v.pl, v.ing}
    for a in lex.adjectives:
        if a.tags & set(tags):
            forms.add(a.key)
    return forms


def count_forms(text, forms):
    return sum(1 for f in forms if re.search(rf"\b{re.escape(f)}\b", text))


@pytest.mark.parametrize("seed", range(200))
def test_scans_575(seed):
    h = gen(seed).compose("good night")
    assert [counter.count_text(l) for l in h.lines] == [5, 7, 5]


def test_haiku_text():
    assert Haiku(("a", "b", "c")).text == "a\nb\nc"


def test_bare_mention_still_haiku():
    h = gen(0).compose("")
    assert len(h.lines) == 3 and all(h.lines)


def test_mostly_generated_not_fallback():
    g = gen(3)
    fb = sum(1 for _ in range(200) if set(g.compose("rain").lines) <= FALLBACK_LINES)
    assert fb < 20


def test_no_content_word_repeated():
    g = gen(4)
    for _ in range(200):
        h = g.compose("night water")
        if set(h.lines) <= FALLBACK_LINES:
            continue
        sets = [{t for t in tokenize(l) if t not in STOPWORDS} for l in h.lines]
        assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2]), h.lines


def test_no_recent_line_repeats():
    g = gen(1)
    seen = []
    for _ in range(30):
        seen += [l for l in g.compose().lines if l not in FALLBACK_LINES]
    assert len(seen) == len(set(seen))


def test_want_strategy_includes_one():
    usable = book.whole(5) + book.whole(7) + book.fragments()
    for seed in range(20):
        h = gen(seed).compose("strategy please", want_strategy=True)
        assert any(s.text.lower() in h.text for s in usable), h.lines


def test_theme_bias():
    # winter is a low-baseline tag in the fixture; night/water tag half the words,
    # so their unbiased share is already too high to show a 1.5x shift.
    forms = tagged_forms("winter")
    def total(msg):
        g = gen(5)
        return sum(count_forms(g.compose(msg).text, forms) for _ in range(300))
    assert total("cold winter snow") > 1.5 * total("")


def test_worlds_usually_mixed():
    zen = {n.sg for n in lex.nouns if n.world == "zen"} | {n.pl for n in lex.nouns if n.world == "zen" and n.pl}
    radio = {n.sg for n in lex.nouns if n.world == "radio"} | {n.pl for n in lex.nouns if n.world == "radio" and n.pl}
    zen |= {p.key for p in lex.places if p.world == "zen"}
    radio |= {p.key for p in lex.places if p.world == "radio"}
    g = gen(6)
    mixed = 0
    for _ in range(200):
        t = g.compose().text
        mixed += bool(count_forms(t, zen)) and bool(count_forms(t, radio))
    assert mixed > 120


def test_exhaustion_falls_back(tmp_path):
    d = tmp_path / "lex"
    d.mkdir()
    (d / "one.yml").write_text(yaml.safe_dump({
        "nouns": [{"sg": "crane", "pl": "cranes", "tags": [], "world": "zen", "acts": ["wades"]}],
        "verbs": [{"sg": "wades", "pl": "wade", "ing": "wading", "tags": [], "world": "zen", "places": ["aquatic"]}],
        "places": [{"phrase": "on the dark pond", "class": "aquatic", "tags": [], "world": "zen"}],
    }))
    one = load_lexicon(d, FIX / "tags.yml", counter)
    g = HaikuGenerator(one, load_shapes(FIX / "shapes.yml", one), StrategyBook([], one),
                       fallbacks, random.Random(0))
    assert g.compose().lines in {f.lines for f in fallbacks}


def test_fallback_file_validates(tmp_path):
    p = tmp_path / "f.yml"
    p.write_text('- ["the temple bell fades", "into the synthesizer", "the cedar listens now"]\n')
    with pytest.raises(ValueError):
        load_fallbacks(p, counter)


def test_fallback_needs_three_lines(tmp_path):
    p = tmp_path / "f.yml"
    p.write_text('- ["the temple bell fades", "into the synthesizer"]\n')
    with pytest.raises(ValueError):
        load_fallbacks(p, counter)


def test_real_fallback_file():
    fbs = load_fallbacks(ROOT / "data" / "fallback.yml", load_counter(ROOT / "data" / "overrides.yml"))
    assert len(fbs) >= 10


def test_lowercase_except_I():
    g = gen(8)
    for _ in range(200):
        for line in g.compose("strategy", want_strategy=True).lines:
            assert re.sub(r"\bI\b", "", line) == re.sub(r"\bI\b", "", line).lower(), line
