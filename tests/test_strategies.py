from pathlib import Path

from haiku.lexicon import load_lexicon
from haiku.strategies import StrategyBook, load_strategies
from haiku.syllables import SyllableCounter, load_counter

FIX = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parent.parent
lex = load_lexicon(FIX / "lexicon", FIX / "tags.yml", SyllableCounter())
real_lex = load_lexicon(FIX / "lexicon", ROOT / "data" / "tags.yml",
                        load_counter(ROOT / "data" / "overrides.yml"))
SAMPLE = ["A line has two sides.", "Accretion", "Abandon desire",
          "Honor thy error as a hidden intention"]


def test_whole_lines_scan():
    assert [s.text for s in StrategyBook(SAMPLE, lex).whole(5)] == ["A line has two sides"]


def test_desire_is_six_not_five():
    assert StrategyBook(["Abandon desire"], lex).all()[0].syllables == 6


def test_fragments():
    assert [s.text for s in StrategyBook(SAMPLE, lex).fragments()] == ["Accretion"]


def test_trailing_period_stripped():
    assert StrategyBook(["A line has two sides."], lex).all()[0].text == "A line has two sides"


def test_tags_from_themes():
    assert "water" in StrategyBook(["Listen to the quiet rain"], lex).all()[0].tags


def test_uncountable_kept_but_not_used():
    b = StrategyBook(["Zzyzxqk something free of error"], lex)
    assert b.all()[0].syllables is None
    assert b.whole(5) == [] and b.fragments() == []


def test_real_file_counts():
    b = load_strategies(ROOT / "data" / "strategies.yml", real_lex)
    assert len(b.all()) == 182
    assert all(s.syllables is not None for s in b.all())
    assert len(b.whole(5)) == 20
    assert len(b.whole(7)) == 18
    assert len(b.fragments()) == 32
