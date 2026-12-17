"""Plain-text pools Mike edits (haiku.txt, replies.txt), dealt like shuffled decks.

Nothing here raises on a bad file: problems become log lines and the item is skipped
(or, for a haiku that doesn't scan by the dictionary, noted and used as written).
"""

from __future__ import annotations

import logging
import random
from pathlib import Path
from typing import Generic, TypeVar

from haiku.syllables import SyllableCounter, UnknownWordError

log = logging.getLogger("roshi.pools")

T = TypeVar("T")

MAX_CHARS = 2000  # Discord refuses longer messages


class Deck(Generic[T]):
    """Deals every item once, in shuffled order, before any repeats.

    A reshuffle never deals the previous last item first (when there are 2+ items),
    so the same item is never dealt twice in a row.
    """

    def __init__(self, items: list[T], rng: random.Random):
        self._items = list(items)
        self._rng = rng
        self._order: list[T] = []
        self._next = 0
        self._last: T | None = None

    def __len__(self) -> int:
        return len(self._items)

    def _shuffle(self) -> None:
        order = list(self._items)
        self._rng.shuffle(order)
        if len(order) > 1 and self._last is not None and order[0] == self._last:
            j = self._rng.randrange(1, len(order))
            order[0], order[j] = order[j], order[0]
        self._order, self._next = order, 0

    def deal(self) -> T:
        if not self._items:
            raise IndexError("deal from an empty deck")
        if self._next >= len(self._order):
            self._shuffle()
        item = self._order[self._next]
        self._next += 1
        self._last = item
        return item


def _read_lines(path: Path) -> list[tuple[int, str]] | None:
    """(line number, stripped text) for each non-blank, non-comment line; None if unreadable."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        log.warning("%s: file not found; it has nothing to say", path)
        return None
    except (OSError, UnicodeDecodeError) as e:
        log.warning("%s: can't read it as UTF-8 text (%s); skipping the file", path, e)
        return None
    out = []
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line and not line.startswith("#"):
            out.append((n, line))
    return out


def _too_long(name: str, n: int, sent: str) -> bool:
    if len(sent) <= MAX_CHARS:
        return False
    log.warning("%s line %d: %d characters, over Discord's %d limit; skipped",
                name, n, len(sent), MAX_CHARS)
    return True


def load_lines_file(path: Path) -> list[str]:
    """One reply per line."""
    lines = _read_lines(path)
    if not lines:
        return []
    name = Path(path).name
    return [text for n, text in lines if not _too_long(name, n, text)]


def load_haiku_file(path: Path, counter: SyllableCounter) -> list[tuple[str, str, str]]:
    """One haiku per line, written "line 1 / line 2 / line 3", kept exactly as written."""
    lines = _read_lines(path)
    if not lines:
        return []
    name = Path(path).name
    out = []
    for n, text in lines:
        parts = [p.strip() for p in text.split("/")]
        if len(parts) != 3 or not all(parts):
            log.warning("%s line %d: needs three non-empty parts separated by '/'; skipped: %r",
                        name, n, text)
            continue
        haiku = (parts[0], parts[1], parts[2])
        if _too_long(name, n, "\n".join(haiku)):
            continue
        try:
            counts = [counter.count_text(p) for p in haiku]
        except UnknownWordError as e:
            log.info("%s line %d: the dictionary doesn't know %r; used as written", name, n, e.word)
        else:
            if counts != [5, 7, 5]:
                log.info("%s line %d scans %s, not 5-7-5; used as written", name, n, counts)
        out.append(haiku)
    return out
