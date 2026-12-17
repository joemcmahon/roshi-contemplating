import random
from collections import Counter
from pathlib import Path

import pytest

from haiku.grammar import Line, Shape, count_lines, fill_line, load_shapes
from haiku.lexicon import load_lexicon
from haiku.syllables import SyllableCounter

FIX = Path(__file__).resolve().parent / "fixtures"
lex = load_lexicon(FIX / "lexicon", FIX / "tags.yml", SyllableCounter())
NOUNS = {n.key: n for n in lex.nouns}
PLACES = {p.key: p for p in lex.places}


def shape(pattern, number="sg"):
    return Shape(pattern, number, 1)


def lines(sh, target, seeds=range(200), **kw):
    out = [fill_line(sh, target, lex, random.Random(s), **kw) for s in seeds]
    return [l for l in out if l is not None]


@pytest.mark.parametrize("seed", range(50))
def test_hits_exact_target(seed):
    line = fill_line(shape("the {noun} {verb} {place}"), 7, lex, random.Random(seed))
    assert line is None or lex.syl(line.text) == 7


def test_line_syllables_field():
    for l in lines(shape("the {noun} {verb} {place}"), 7):
        assert l.syllables == 7


def test_returns_line_when_possible():
    assert any(fill_line(shape("the {noun} {verb}"), 3, lex, random.Random(s)) for s in range(20))


def test_impossible_target_returns_none():
    assert fill_line(shape("{adj}"), 17, lex, random.Random(0)) is None


def test_plural_agreement():
    sh = shape("{noun} {verb}", "pl")
    got = [l for n in (2, 3) for l in lines(sh, n, range(30))]
    assert got
    for l in got:
        subj, verb = l.text.split()
        assert subj in {n.pl for n in lex.nouns if n.pl}
        assert verb in {v.pl for v in lex.verbs.values()}
        assert "frost" not in l.words  # mass noun never a plural subject


def test_singular_agreement():
    for l in lines(shape("{noun} {verb}"), 2):
        subj, verb = l.text.split()
        assert subj in NOUNS and verb in lex.verbs


def test_verb_comes_from_subject_acts():
    for n in (2, 3, 4):
        for l in lines(shape("{noun} {verb}"), n):
            subj, verb = l.text.split()
            assert verb in NOUNS[subj].acts


def test_ing_comes_from_subject_acts():
    for l in lines(shape("{noun} {ing}"), 3) + lines(shape("{noun} {ing}"), 4):
        subj, ing = l.text.split()
        assert any(lex.verbs[a].ing == ing for a in NOUNS[subj].acts)


def test_place_matches_verb_class():
    got = lines(shape("{noun} {verb} {place}"), 6) + lines(shape("{noun} {verb} {place}"), 7)
    assert got
    for l in got:
        verb = next(w for w in l.words if w in lex.verbs)
        place = next(w for w in l.words if w in PLACES)
        assert PLACES[place].cls in lex.verbs[verb].places


def test_place_before_verb_still_matches_class():
    for l in lines(shape("{place} the {noun} {verb}"), 7):
        verb = next(w for w in l.words if w in lex.verbs)
        place = next(w for w in l.words if w in PLACES)
        assert PLACES[place].cls in lex.verbs[verb].places


def test_later_nouns_distinct_and_singular():
    got = lines(shape("{noun} on the {noun}"), 5)
    assert got
    for l in got:
        a, b = l.text.split(" on the ")
        assert a != b and b in NOUNS


def test_exclude_respected():
    for l in lines(shape("the {noun} {verb} {place}"), 7, exclude=frozenset({"crane", "drifts"})):
        assert "crane" not in l.words and "drifts" not in l.words


def test_bias_shifts_choice():
    sh = shape("the {noun} {verb}")
    def crane_odds(bias):
        # At 3 syllables only crane and frost fit, so compare odds, not raw counts.
        got = [fill_line(sh, 3, lex, random.Random(s), bias=bias) for s in range(500)]
        crane = sum(1 for l in got if l and "crane" in l.words)
        return crane / max(1, 500 - crane)
    assert crane_odds({"water": 10}) > 2 * crane_odds(None)


def test_fragment_slot():
    l = fill_line(shape("{fragment} {place}"), 7, lex, random.Random(0), fragment=("abandon", 3))
    assert l is not None
    assert l.text.startswith("abandon ")
    assert lex.syl(l.text) == 7


def test_fragment_slot_without_fragment_is_none():
    assert fill_line(shape("{fragment} {place}"), 7, lex, random.Random(0)) is None


def test_literal_punctuation_kept():
    got = lines(shape("who is {ing}?"), 4)
    assert got and all(l.text.endswith("?") for l in got)


def test_unknown_slot_rejected(tmp_path):
    p = tmp_path / "s.yml"
    p.write_text('- {pattern: "the {wombat} sleeps", number: sg, weight: 1}\n')
    with pytest.raises(ValueError, match="wombat"):
        load_shapes(p, lex)


def test_uncountable_literal_rejected(tmp_path):
    p = tmp_path / "s.yml"
    p.write_text('- {pattern: "zzyzxqk {noun}", number: sg, weight: 1}\n')
    with pytest.raises(ValueError, match="zzyzxqk"):
        load_shapes(p, lex)


def test_fixture_shapes_load():
    shapes = load_shapes(FIX / "shapes.yml", lex)
    assert len(shapes) == 10
    assert shapes[1].number == "pl" and shapes[0].weight == 3


@pytest.mark.parametrize("pattern,number,target", [
    ("the {noun} {verb}", "sg", 3),
    ("{noun} {verb} {place}", "pl", 7),
    ("the {noun} {verb} {place}", "sg", 7),
    ("{adj} {noun} {place}", "sg", 7),
    ("{noun} on the {noun}", "sg", 5),
    ("{ing} {place}", "sg", 7),
])
def test_count_lines_matches_enumeration(pattern, number, target):
    sh = shape(pattern, number)
    seen = {l.text for l in lines(sh, target, range(3000))}
    assert count_lines(sh, target, lex) == len(seen)


def test_count_lines_with_fragment():
    sh = shape("{fragment} {place}")
    seen = {l.text for l in lines(sh, 7, range(500), fragment=("abandon", 3))}
    assert count_lines(sh, 7, lex, fragment=("abandon", 3)) == len(seen)


def test_line_reports_worlds():
    got = [l for l in lines(shape("{noun} {verb} {place}"), 7, range(500))
           if "crane" in l.words and "into the static" in l.words]
    assert got and got[0].worlds == frozenset({"zen", "radio"})


def test_worlds_exclude_any():
    for l in lines(shape("who is {ing}?"), 4):
        assert "any" not in l.worlds
