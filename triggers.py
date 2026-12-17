"""Decide whether Roshi replies to a message, and whether it asks for a strategy."""

from __future__ import annotations

import random
import re
from enum import Enum, auto
from typing import Iterable

MENTION_PROBABILITY = 0.3  # chance of replying when only mentioned by name

_STRATEGY = re.compile(r"\boblique\b|\bstrateg(?:y|ies)\b", re.IGNORECASE)


class Address(Enum):
    ADDRESSED = auto()  # @mention, DM, or message starting with his name: always replies
    MENTIONED = auto()  # name elsewhere in the message: replies by chance


def classify(text: str, *, bot_name: str, at_mentioned: bool, is_dm: bool,
             author_is_bot: bool) -> Address | None:
    if author_is_bot:
        return None
    if at_mentioned or is_dm:
        return Address.ADDRESSED
    name = re.escape(bot_name)
    if re.match(rf"^\s*@?{name}\b", text, re.IGNORECASE):
        return Address.ADDRESSED
    if re.search(rf"\b{name}\b", text, re.IGNORECASE):
        return Address.MENTIONED
    return None


def is_at_mention(user_ids: Iterable[int], role_ids: Iterable[int], bot_user_id: int,
                  bot_role_ids: Iterable[int]) -> bool:
    """True if the bot's user, or one of the bot's own managed roles, was @mentioned."""
    if bot_user_id in set(user_ids):
        return True
    return bool(set(role_ids) & set(bot_role_ids))


def asks_for_strategy(text: str) -> bool:
    return bool(_STRATEGY.search(text))


def should_reply(address: Address | None, rng: random.Random) -> bool:
    if address is Address.ADDRESSED:
        return True
    if address is Address.MENTIONED:
        return rng.random() < MENTION_PROBABILITY
    return False
