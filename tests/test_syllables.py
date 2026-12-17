from pathlib import Path

import pytest

from haiku.syllables import SyllableCounter, UnknownWordError, count_text, load_counter

OVERRIDES = Path(__file__).resolve().parent.parent / "data" / "overrides.yml"


def test_known_words():
    c = SyllableCounter()
    assert c.count_word("crane") == 1
    assert c.count_word("listening") == 3


def test_punctuation_ignored():
    assert SyllableCounter().count_text("who is listening?") == 5


def test_apostrophe():
    assert SyllableCounter().count_word("don't") == 1


def test_hyphen_sums_parts():
    assert SyllableCounter().count_word("north-east") == 2


def test_hyphenated_unknown_sums_parts():
    assert SyllableCounter().count_word("crane-moon") == 2


def test_override_wins():
    assert SyllableCounter({"fire": 1}).count_word("fire") == 1


def test_unknown_raises():
    with pytest.raises(UnknownWordError) as e:
        SyllableCounter().count_word("zzyzxqk")
    assert e.value.word == "zzyzxqk"


def test_digits_raise():
    with pytest.raises(UnknownWordError):
        SyllableCounter().count_text("7 cranes")


def test_ambiguous_uses_first_listed():
    c = SyllableCounter()
    assert c.count_word("fire") == 2
    assert c.count_word("every") == 3


def test_ambiguous_recorded_not_raised():
    c = SyllableCounter()
    c.count_word("hour")
    c.count_word("crane")
    assert c.ambiguous == {"hour"}


def test_override_clears_ambiguity():
    c = SyllableCounter({"hour": 1})
    c.count_word("hour")
    assert c.ambiguous == set()


def test_case_insensitive():
    assert SyllableCounter().count_word("Crane") == 1


def test_desire_is_three():
    assert SyllableCounter().count_text("abandon desire") == 6


def test_ise_overrides():
    c = load_counter(OVERRIDES)
    assert c.count_word("humanise") == 3
    assert c.count_word("mechanicalise") == 5


def test_overrides_file_loads():
    assert isinstance(load_counter(OVERRIDES), SyllableCounter)


def test_module_count_text():
    assert count_text("the temple bell fades") == 5
