"""Mike's plain-text files (haiku.txt, replies.txt) and the shuffled decks they're dealt from."""

import logging
import random
from pathlib import Path

import pytest

from haiku.pools import Deck, load_haiku_file, load_lines_file
from haiku.syllables import load_counter

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
counter = load_counter(DATA / "overrides.yml")


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def warnings(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


def infos(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]


# -- Deck ---------------------------------------------------------------------

def test_deck_deals_every_item_before_repeating():
    d = Deck(list("abcde"), random.Random(1))
    first, second = [d.deal() for _ in range(5)], [d.deal() for _ in range(5)]
    assert sorted(first) == sorted(second) == list("abcde")


def test_deck_reshuffle_never_repeats_last_item_first():
    for seed in range(200):
        d = Deck(["a", "b"], random.Random(seed))
        dealt = [d.deal() for _ in range(20)]
        assert all(x != y for x, y in zip(dealt, dealt[1:])), (seed, dealt)


def test_deck_single_item_repeats():
    d = Deck(["a"], random.Random(0))
    assert [d.deal() for _ in range(3)] == ["a", "a", "a"]


def test_deck_len():
    assert len(Deck([1, 2, 3], random.Random(0))) == 3


def test_empty_deck_raises():
    with pytest.raises(IndexError):
        Deck([], random.Random(0)).deal()


def test_deck_does_not_mutate_input():
    items = ["a", "b", "c"]
    Deck(items, random.Random(0)).deal()
    assert items == ["a", "b", "c"]


# -- haiku.txt ----------------------------------------------------------------

def test_haiku_file_parses_slash_lines(tmp_path):
    p = write(tmp_path, "haiku.txt", "# Mike's haiku\n\nold pond / a frog jumps in / sound of water\n")
    assert load_haiku_file(p, counter) == [("old pond", "a frog jumps in", "sound of water")]


def test_haiku_kept_as_written(tmp_path):
    p = write(tmp_path, "haiku.txt", "The Fire / burns in the hour / OK\n")
    assert load_haiku_file(p, counter) == [("The Fire", "burns in the hour", "OK")]


def test_haiku_bad_line_skipped_with_warning(tmp_path, caplog):
    text = ("old pond / a frog jumps in / sound of water\n"
            "only / two\n"
            "a / b / c / d\n"
            "a / b / c /\n"
            "winter moon / the needle settles in / static\n")
    p = write(tmp_path, "haiku.txt", text)
    with caplog.at_level(logging.INFO):
        got = load_haiku_file(p, counter)
    assert len(got) == 2
    w = warnings(caplog)
    assert len(w) == 3
    for line_no, msg in zip((2, 3, 4), w):
        assert "haiku.txt" in msg and f"line {line_no}" in msg


def test_haiku_not_575_noted_but_kept(tmp_path, caplog):
    p = write(tmp_path, "haiku.txt", "one / two / three\n")
    with caplog.at_level(logging.INFO):
        assert load_haiku_file(p, counter) == [("one", "two", "three")]
    assert any("5-7-5" in m for m in infos(caplog))
    assert not warnings(caplog)


def test_haiku_unknown_word_noted_but_kept(tmp_path, caplog):
    p = write(tmp_path, "haiku.txt", "zxqv / a frog jumps in the pond / sound of water\n")
    with caplog.at_level(logging.INFO):
        assert len(load_haiku_file(p, counter)) == 1
    assert any("zxqv" in m for m in infos(caplog))
    assert not warnings(caplog)


def test_haiku_file_bom_and_crlf(tmp_path):
    p = tmp_path / "haiku.txt"
    p.write_bytes(b"\xef\xbb\xbfa / b / c\r\nd / e / f\r\n")
    got = load_haiku_file(p, counter)
    assert got == [("a", "b", "c"), ("d", "e", "f")]


def test_missing_file_warns_and_returns_empty(tmp_path, caplog):
    assert load_haiku_file(tmp_path / "nope.txt", counter) == []
    assert load_lines_file(tmp_path / "nope.txt") == []
    assert len(warnings(caplog)) == 2


def test_undecodable_file_warns_and_returns_empty(tmp_path, caplog):
    p = tmp_path / "haiku.txt"
    p.write_bytes(b"\xff\xfe\x00bad")
    assert load_haiku_file(p, counter) == []
    assert load_lines_file(p) == []
    assert len(warnings(caplog)) == 2


# -- replies.txt --------------------------------------------------------------

def test_lines_file(tmp_path):
    p = write(tmp_path, "replies.txt", "# c\n\nword.\n  noted.  \n")
    assert load_lines_file(p) == ["word.", "noted."]


def test_shipped_files_load(caplog):
    """Mike's files load with no skipped lines, whatever he has written."""
    haiku = load_haiku_file(DATA / "haiku.txt", counter)
    assert all(len(h) == 3 and all(h) for h in haiku)
    skipped = [r for r in caplog.records if r.name == "roshi.pools" and r.levelno == logging.WARNING]
    assert not skipped
    replies = load_lines_file(DATA / "replies.txt")
    assert len(replies) == 9
    assert "sorry, I was napping" in replies


def test_overlong_reply_skipped_with_warning(tmp_path, caplog):
    """Discord refuses messages over 2000 characters; that would be a silent failure."""
    from haiku.pools import MAX_CHARS
    assert MAX_CHARS == 2000
    p = write(tmp_path, "replies.txt", "noted.\n" + "x" * 2001 + "\n" + "y" * 2000 + "\n")
    got = load_lines_file(p)
    assert got == ["noted.", "y" * 2000]
    w = warnings(caplog)
    assert len(w) == 1 and "line 2" in w[0] and "replies.txt" in w[0]


def test_overlong_haiku_skipped_with_warning(tmp_path, caplog):
    long = "z" * 1000
    p = write(tmp_path, "haiku.txt", f"{long} / {long} / z\na / b / c\n")  # 2003 chars once joined
    assert load_haiku_file(p, counter) == [("a", "b", "c")]
    w = warnings(caplog)
    assert len(w) == 1 and "line 1" in w[0]
