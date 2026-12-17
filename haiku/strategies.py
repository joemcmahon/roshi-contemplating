"""Oblique Strategies, sorted by how a haiku can use them.

Whole lines (exactly 5 or 7 syllables), fragments (4 or fewer, padded by generated
words), and themes (every strategy's words map to tags).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import yaml

from haiku.lexicon import Lexicon
from haiku.syllables import UnknownWordError
from haiku.themes import themes_for

log = logging.getLogger(__name__)

FRAGMENT_MAX = 4


@dataclass(frozen=True)
class Strategy:
    text: str  # trailing "." stripped
    syllables: int | None  # None if a word has no syllable count
    tags: frozenset[str]


class StrategyBook:
    def __init__(self, texts: list[str], lex: Lexicon):
        self._all: list[Strategy] = []
        uncountable = 0
        for raw in texts:
            text = str(raw).strip().rstrip(".").strip()
            try:
                syl: int | None = lex.counter.count_text(text)
            except UnknownWordError:
                syl = None
                uncountable += 1
            self._all.append(Strategy(text, syl, frozenset(themes_for(text, lex))))
        if uncountable:
            log.debug("%d strategies have uncounted words; used for themes only", uncountable)

    def whole(self, n: int) -> list[Strategy]:
        return [s for s in self._all if s.syllables == n]

    def fragments(self) -> list[Strategy]:
        return [s for s in self._all if s.syllables is not None and s.syllables <= FRAGMENT_MAX]

    def all(self) -> list[Strategy]:
        return list(self._all)


def load_strategies(path: Path, lex: Lexicon) -> StrategyBook:
    return StrategyBook(yaml.safe_load(Path(path).read_text()) or [], lex)
