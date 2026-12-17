"""respond(): the testable core of Roshi's on_message."""

import random
from pathlib import Path

import pytest

from bot import respond
from haiku.generator import build_default
from haiku.syllables import count_text

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def gen():
    return build_default(DATA, random.Random(0))


def call(text, gen, *, at_mentioned=False, is_dm=False, author_is_bot=False, seed=0):
    return respond(text, bot_name="roshi", at_mentioned=at_mentioned, is_dm=is_dm,
                   author_is_bot=author_is_bot, generator=gen, rng=random.Random(seed))


def test_addressed_gets_haiku(gen):
    out = call("Roshi, hello", gen)
    assert out.count("\n") == 2
    assert [count_text(l) for l in out.split("\n")] == [5, 7, 5]


def test_at_mention_gets_haiku(gen):
    assert call("hello there", gen, at_mentioned=True).count("\n") == 2


def test_dm_gets_haiku(gen):
    assert call("hello there", gen, is_dm=True).count("\n") == 2


def test_ignored_returns_none(gen):
    assert call("hello all", gen) is None


def test_bot_author_ignored(gen):
    assert call("roshi!", gen, at_mentioned=True, author_is_bot=True) is None


def test_mentioned_replies_only_sometimes(gen):
    replies = [call("I like roshi a lot", gen, seed=s) for s in range(200)]
    n = sum(r is not None for r in replies)
    assert 20 < n < 120  # MENTION_PROBABILITY is 0.3


def test_strategy_request_uses_strategy(gen):
    texts = [s.text.lower() for s in gen.book.all()]
    for seed in range(5):
        out = call("Roshi, an oblique strategy?", gen, seed=seed).lower()
        assert any(t in out for t in texts), out


def test_log_level_defaults_to_info(monkeypatch):
    """Chat isn't logged in production: MSG lines are DEBUG, so the default must hide them."""
    import logging
    from bot import log_level
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    assert log_level() == logging.INFO


def test_log_level_from_env(monkeypatch):
    import logging
    from bot import log_level
    monkeypatch.setenv("LOG_LEVEL", "debug")
    assert log_level() == logging.DEBUG


def test_log_level_rejects_nonsense(monkeypatch):
    import logging
    from bot import log_level
    monkeypatch.setenv("LOG_LEVEL", "chatty")
    assert log_level() == logging.INFO


# -- reply mix ------------------------------------------------------------------

def call_mix(text, gen, mix, seed=0):
    return respond(text, bot_name="roshi", at_mentioned=False, is_dm=False, author_is_bot=False,
                   generator=gen, rng=random.Random(seed), mix=mix)


def lines_mix(*items):
    from haiku.mix import Mix, Source
    from haiku.pools import Deck
    return Mix([Source("lines", 1, "replies.txt", Deck(list(items), random.Random(0)))])


def test_mix_lines_source_reply(gen):
    assert call_mix("Roshi, hello", gen, lines_mix("noted.")) == "noted."


def test_mix_haiku_source_reply(gen):
    from haiku.mix import Mix, Source
    from haiku.pools import Deck
    mix = Mix([Source("haiku", 1, "haiku.txt", Deck([("a", "b", "c")], random.Random(0)))])
    assert call_mix("Roshi, hello", gen, mix) == "a\nb\nc"


def test_strategy_request_ignores_mix(gen):
    texts = [s.text.lower() for s in gen.book.all()]
    for seed in range(5):
        out = call_mix("Roshi, an oblique strategy?", gen, lines_mix("noted."), seed=seed)
        assert out != "noted."
        assert any(t in out.lower() for t in texts), out


def test_mix_not_consulted_when_ignored(gen):
    assert call_mix("hello all", gen, lines_mix("noted.")) is None


def test_respond_logs_source_label(gen, caplog):
    import logging
    with caplog.at_level(logging.INFO, logger="roshi"):
        call_mix("Roshi, hello", gen, lines_mix("noted."))
    assert any("RESPOND [lines:replies.txt]" in r.getMessage() for r in caplog.records)


def test_mentions_never_ping():
    from bot import SEND_MENTIONS
    assert not (SEND_MENTIONS.everyone or SEND_MENTIONS.users or SEND_MENTIONS.roles
                or SEND_MENTIONS.replied_user)
