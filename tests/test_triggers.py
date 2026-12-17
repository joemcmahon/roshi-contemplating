import random

from triggers import Address, asks_for_strategy, classify, is_at_mention, should_reply


def c(text, at_mentioned=False, is_dm=False, author_is_bot=False, bot_name="roshi"):
    return classify(text, bot_name=bot_name, at_mentioned=at_mentioned, is_dm=is_dm,
                    author_is_bot=author_is_bot)


def test_at_mention():
    assert c("hey", at_mentioned=True) is Address.ADDRESSED


def test_dm():
    assert c("hey", is_dm=True) is Address.ADDRESSED


def test_starts_with_name():
    assert c("Roshi, what is silence?") is Address.ADDRESSED


def test_starts_with_at_name():
    assert c("  @roshi what is silence?") is Address.ADDRESSED


def test_name_elsewhere():
    assert c("I bet roshi knows") is Address.MENTIONED


def test_name_inside_word_ignored():
    assert c("roshitastic") is None


def test_plain_message_ignored():
    assert c("good night everyone") is None


def test_other_bot_ignored():
    assert c("roshi, an oblique strategy", at_mentioned=True, author_is_bot=True) is None


def test_strategy_alone_ignored():
    assert c("any good strategies?") is None


def test_bot_name_escaped():
    assert c("r.shi hello", bot_name="r.shi") is Address.ADDRESSED
    assert c("rashi hello", bot_name="r.shi") is None


def test_user_mention():
    assert is_at_mention([42], [], bot_user_id=42, bot_role_ids=[7])


def test_own_role_mention():
    assert is_at_mention([], [7], bot_user_id=42, bot_role_ids=[7])


def test_other_role_mention_ignored():
    assert not is_at_mention([], [99], bot_user_id=42, bot_role_ids=[7])


def test_no_role_known():
    assert not is_at_mention([], [7], bot_user_id=42, bot_role_ids=[])


def test_asks_for_strategy():
    assert asks_for_strategy("Roshi, give me an oblique strategy")
    assert asks_for_strategy("any STRATEGIES?")
    assert not asks_for_strategy("strategic planning")


def test_should_reply():
    assert all(should_reply(Address.ADDRESSED, random.Random(s)) for s in range(100))
    assert not any(should_reply(None, random.Random(s)) for s in range(100))
    rng = random.Random(0)
    rate = sum(should_reply(Address.MENTIONED, rng) for _ in range(2000)) / 2000
    assert 0.2 <= rate <= 0.4
