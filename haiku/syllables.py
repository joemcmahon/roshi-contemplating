"""Exact syllable counting: overrides first, then CMU's first-listed pronunciation."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pronouncing
import yaml

log = logging.getLogger(__name__)

DEFAULT_OVERRIDES = Path(__file__).resolve().parent.parent / "data" / "overrides.yml"

# Letters with internal apostrophes or hyphens; digits are kept so they can be rejected.
_TOKEN = re.compile(r"[a-z0-9]+(?:['’\-][a-z0-9]+)*")


class UnknownWordError(ValueError):
    def __init__(self, word: str):
        super().__init__(f"no syllable count for {word!r}")
        self.word = word


class SyllableCounter:
    def __init__(self, overrides: dict[str, int] | None = None):
        self.overrides = {k.lower(): int(v) for k, v in (overrides or {}).items()}
        self.ambiguous: set[str] = set()
        self._cache: dict[str, int] = {}

    def count_word(self, word: str) -> int:
        w = word.lower().replace("’", "'").strip("'-")
        if w in self._cache:
            return self._cache[w]
        n = self._count(w)
        self._cache[w] = n
        return n

    def _count(self, w: str) -> int:
        if not w or any(ch.isdigit() for ch in w):
            raise UnknownWordError(w)
        if w in self.overrides:
            return self.overrides[w]
        phones = pronouncing.phones_for_word(w)
        if phones:
            counts = [pronouncing.syllable_count(p) for p in phones]
            if len(set(counts)) > 1 and w not in self.ambiguous:
                self.ambiguous.add(w)
                log.warning("ambiguous syllables for %r %s; using first-listed %d",
                            w, counts, counts[0])
            return counts[0]
        if "-" in w:
            return sum(self.count_word(part) for part in w.split("-"))
        raise UnknownWordError(w)

    def count_text(self, text: str) -> int:
        return sum(self.count_word(t) for t in _TOKEN.findall(text.lower().replace("’", "'")))


def load_counter(path: Path) -> SyllableCounter:
    data = yaml.safe_load(Path(path).read_text()) or {}
    return SyllableCounter(data)


_default: SyllableCounter | None = None


def default_counter() -> SyllableCounter:
    global _default
    if _default is None:
        _default = load_counter(DEFAULT_OVERRIDES)
    return _default


def count_text(text: str) -> int:
    return default_counter().count_text(text)
