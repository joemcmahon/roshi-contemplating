"""The reply mix (data/mix.yml): weighted sources Roshi picks from when addressed.

Like pools.py, nothing here raises on a bad file: a bad entry is skipped with a
warning, and with nothing usable Roshi falls back to generated haiku only.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from pathlib import Path

import yaml

from haiku.pools import Deck, load_haiku_file, load_lines_file
from haiku.syllables import SyllableCounter

log = logging.getLogger("roshi.mix")

KINDS = ("generated", "haiku", "lines")


@dataclass
class Source:
    kind: str
    weight: int | float  # kept as written, so 20 prints as 20
    file: str | None = None
    deck: Deck | None = None

    @property
    def label(self) -> str:
        return self.kind if self.file is None else f"{self.kind}:{self.file}"

    def has_material(self) -> bool:
        return self.kind == "generated" or (self.deck is not None and len(self.deck) > 0)

    def deal(self) -> str:
        """The next item from a file source, as the text to send."""
        item = self.deck.deal()
        return "\n".join(item) if self.kind == "haiku" else item


@dataclass
class Mix:
    sources: list[Source]

    @classmethod
    def generated_only(cls) -> Mix:
        return cls([Source("generated", 1.0)])

    def pick(self, rng: random.Random) -> Source:
        live = [s for s in self.sources if s.has_material()]
        if not live:
            return Source("generated", 1.0)
        return rng.choices(live, weights=[s.weight for s in live], k=1)[0]


def _valid_weight(w) -> bool:
    return isinstance(w, (int, float)) and not isinstance(w, bool) and math.isfinite(w) and w > 0


def load_mix(path: Path, data_dir: Path, counter: SyllableCounter, rng: random.Random) -> Mix:
    path, data_dir = Path(path), Path(data_dir)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        log.warning("%s: not found; Roshi will only generate haiku", path)
        return Mix.generated_only()
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        log.warning("%s: can't read it (%s); Roshi will only generate haiku", path, e)
        return Mix.generated_only()
    if not isinstance(data, list):
        log.warning("%s: should be a list of '- {kind: ..., weight: ...}' entries; "
                    "Roshi will only generate haiku", path)
        return Mix.generated_only()

    sources = []
    for i, entry in enumerate(data, start=1):
        where = f"{path.name} entry {i}"
        if not isinstance(entry, dict):
            log.warning("%s: should look like {kind: ..., weight: ...}; skipped: %r", where, entry)
            continue
        kind, weight, file = entry.get("kind"), entry.get("weight"), entry.get("file")
        if kind not in KINDS:
            log.warning("%s: unknown kind %r (use one of %s); skipped", where, kind, ", ".join(KINDS))
            continue
        if not _valid_weight(weight):
            log.warning("%s: weight must be a number above 0, not %r; skipped", where, weight)
            continue
        if kind == "generated":
            sources.append(Source(kind, weight))
            continue
        if not isinstance(file, str) or not file.strip():
            log.warning("%s: kind %s needs a file; skipped", where, kind)
            continue
        file = file.strip()
        target = (data_dir / file).resolve()
        if not target.is_relative_to(data_dir.resolve()):
            log.warning("%s: file %r is outside the data folder; skipped", where, file)
            continue
        items = (load_haiku_file(target, counter) if kind == "haiku"
                 else load_lines_file(target))
        sources.append(Source(kind, weight, file, Deck(items, rng)))
    return Mix(sources)
