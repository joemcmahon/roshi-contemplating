"""Measure Roshi's haiku space: distinct 5- and 7-syllable lines, and the haiku bound.

    .venv/bin/python tools/space.py [data_dir]

measure() counts the lines the plain shapes (no strategy fragment) can produce,
exactly, with grammar.count_lines. The haiku figure N5 * N7 * N5 is an upper
bound: the generator also refuses repeated words across lines, recent lines,
and (most of the time) haiku that don't mix both worlds. Lines that use an
Oblique Strategy, whole or as a fragment, are reported separately as extras.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from haiku.grammar import count_lines, load_shapes  # noqa: E402
from haiku.lexicon import load_lexicon  # noqa: E402
from haiku.strategies import load_strategies  # noqa: E402
from haiku.syllables import load_counter  # noqa: E402


def _load(data_dir: Path):
    counter = load_counter(data_dir / "overrides.yml")
    lex = load_lexicon(data_dir / "lexicon", data_dir / "tags.yml", counter)
    shapes = load_shapes(data_dir / "shapes.yml", lex)
    return lex, shapes


def measure(data_dir: Path) -> tuple[int, int, int]:
    """(distinct 5-syllable lines, distinct 7-syllable lines, N5 * N7 * N5) from plain shapes."""
    lex, shapes = _load(Path(data_dir))
    plain = [s for s in shapes if "{fragment}" not in s.pattern]
    n5 = sum(count_lines(s, 5, lex) for s in plain)
    n7 = sum(count_lines(s, 7, lex) for s in plain)
    return n5, n7, n5 * n7 * n5


def strategy_extras(data_dir: Path) -> tuple[int, int]:
    """Extra 5- and 7-syllable lines from whole strategies and fragment shapes."""
    data_dir = Path(data_dir)
    lex, shapes = _load(data_dir)
    book = load_strategies(data_dir / "strategies.yml", lex)
    frag_shapes = [s for s in shapes if "{fragment}" in s.pattern]
    out = []
    for target in (5, 7):
        n = len(book.whole(target))
        for f in book.fragments():
            n += sum(count_lines(s, target, lex, fragment=(f.text.lower(), f.syllables))
                     for s in frag_shapes)
        out.append(n)
    return out[0], out[1]


def main(argv: list[str]) -> None:
    data_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "data"
    n5, n7, total = measure(data_dir)
    e5, e7 = strategy_extras(data_dir)
    print(f"5-syllable lines: {n5:,}")
    print(f"7-syllable lines: {n7:,}")
    print(f"haiku upper bound (N5 * N7 * N5): {total:,}")
    print(f"plus strategy lines: {e5:,} at 5, {e7:,} at 7")


if __name__ == "__main__":
    main(sys.argv)
