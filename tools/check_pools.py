"""Check Roshi's reply mix and Mike's files before a deploy.

    python tools/check_pools.py [data_dir]

Prints every warning (a line Roshi will skip, a bad mix entry) and every note
(a haiku that doesn't scan 5-7-5 by the dictionary; it's still used), then one
line per source. Exits 1 if there were warnings, 0 if clean.
"""

from __future__ import annotations

import logging
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from haiku.mix import load_mix  # noqa: E402
from haiku.syllables import DEFAULT_OVERRIDES, load_counter  # noqa: E402


class _Collect(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def main(argv: list[str]) -> int:
    """Print the check; return the number of warnings."""
    data_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "data"
    overrides = data_dir / "overrides.yml"
    counter = load_counter(overrides if overrides.exists() else DEFAULT_OVERRIDES)

    handler = _Collect()
    loggers = [logging.getLogger(n) for n in ("roshi.pools", "roshi.mix")]
    saved = [(lg, lg.level) for lg in loggers]
    for lg in loggers:
        lg.addHandler(handler)
        lg.setLevel(logging.INFO)
    try:
        mix = load_mix(data_dir / "mix.yml", data_dir, counter, random.Random(0))
    finally:
        for lg, level in saved:
            lg.removeHandler(handler)
            lg.setLevel(level)

    for r in handler.records:
        print(f"{'WARNING' if r.levelno >= logging.WARNING else 'note'}: {r.getMessage()}")
    for s in mix.sources:
        if s.kind == "generated":
            print(f"{s.label}: weight {s.weight}")
        else:
            print(f"{s.label}: {len(s.deck)} items, weight {s.weight}")
    return sum(r.levelno >= logging.WARNING for r in handler.records)


if __name__ == "__main__":
    sys.exit(min(main(sys.argv), 1))
