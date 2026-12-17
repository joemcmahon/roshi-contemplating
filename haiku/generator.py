"""Compose 5-7-5 haiku from shapes, themes and strategies, avoiding recent repeats."""

from __future__ import annotations

import random
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import yaml

from haiku.grammar import Shape, fill_line, load_shapes
from haiku.lexicon import Lexicon, load_lexicon
from haiku.strategies import Strategy, StrategyBook, load_strategies
from haiku.syllables import SyllableCounter, UnknownWordError, load_counter
from haiku.themes import STOPWORDS, themes_for, tokenize

TAG_BIAS = 4.0  # weight added per matching tag, scaled by theme strength
MIX_PROBABILITY = 0.8  # chance a haiku must hold both a zen and a radio image
STRATEGY_PROBABILITY = 0.1  # chance of using a strategy when none was asked for
MEMORY_SIZE = 200  # recent lines never reused
MAX_ATTEMPTS = 200  # composition attempts before using a fallback
SHAPE_TRIES = 6  # shapes tried per line within one attempt

TARGETS = (5, 7, 5)

# A fragment that ends in, or holds, its own punctuation ("courage!", "bridges: build, burn")
# only goes into shapes where nothing but a space follows {fragment}.
_FRAGMENT_PUNCT = re.compile(r"[!?:;()]")
_BARE_AFTER_FRAGMENT = re.compile(r"\{fragment\}(?:\s|$)")


@dataclass(frozen=True)
class Haiku:
    lines: tuple[str, str, str]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def _case(text: str) -> str:
    """Lowercase everything except the word "I"."""
    return re.sub(r"\bi\b", "I", text.lower())


def _content(text: str) -> set[str]:
    return {t for t in tokenize(text) if t not in STOPWORDS}


def load_fallbacks(path: Path, counter: SyllableCounter) -> list[Haiku]:
    data = yaml.safe_load(Path(path).read_text()) or []
    out = []
    for i, entry in enumerate(data):
        where = f"{Path(path).name}: fallback {i + 1}"
        if not isinstance(entry, list) or len(entry) != 3:
            raise ValueError(f"{where}: needs exactly three lines")
        try:
            counts = [counter.count_text(str(l)) for l in entry]
        except UnknownWordError as e:
            raise ValueError(f"{where}: no syllable count for {e.word!r}") from e
        if counts != list(TARGETS):
            raise ValueError(f"{where}: scans {counts}, not 5-7-5: {entry}")
        out.append(Haiku(tuple(_case(str(l)) for l in entry)))
    if not out:
        raise ValueError(f"{path}: no fallback haiku")
    return out


class HaikuGenerator:
    def __init__(self, lex: Lexicon, shapes: list[Shape], book: StrategyBook,
                 fallbacks: list[Haiku], rng: random.Random, memory_size: int = MEMORY_SIZE):
        if not fallbacks:
            raise ValueError("at least one fallback haiku is required")
        self.lex = lex
        self.book = book
        self.fallbacks = fallbacks
        self.rng = rng
        self.memory: deque[str] = deque(maxlen=memory_size)
        self.plain_shapes = [s for s in shapes if "{fragment}" not in s.pattern]
        self.fragment_shapes = [s for s in shapes if "{fragment}" in s.pattern]
        self.usable = book.whole(5) + book.whole(7)
        if self.fragment_shapes:
            self.usable += book.fragments()

    # -- helpers ----------------------------------------------------------

    def _pick(self, items, weight):
        weights = [weight(x) for x in items]
        return self.rng.choices(items, weights=weights, k=1)[0]

    def _shape_order(self, shapes: list[Shape]) -> list[Shape]:
        rng = self.rng
        return sorted(shapes, key=lambda s: rng.random() ** (1.0 / s.weight), reverse=True)

    def _pick_strategy(self, bias: dict[str, float], want: bool) -> Strategy | None:
        pool = self.usable if want else self.book.all()
        if not pool:
            return None
        return self._pick(pool, lambda s: 1.0 + sum(bias.get(t, 0.0) for t in s.tags))

    # -- composition ------------------------------------------------------

    def _attempt(self, base_bias: dict[str, float], use_strategy: bool, want: bool,
                 mix: bool) -> tuple[str, str, str] | None:
        rng = self.rng
        bias = dict(base_bias)
        lines: list[str | None] = [None, None, None]
        fragment: tuple[str, int] | None = None
        frag_pos: int | None = None
        if use_strategy:
            s = self._pick_strategy(base_bias, want)
            if s is not None:
                if s.syllables == 5:
                    lines[rng.choice((0, 2))] = _case(s.text)
                elif s.syllables == 7:
                    lines[1] = _case(s.text)
                elif s.syllables is not None and s.syllables <= 4 and self.fragment_shapes:
                    fragment = (_case(s.text), s.syllables)
                    frag_pos = rng.randrange(3)
                else:
                    for t in s.tags:
                        bias[t] = bias.get(t, 0.0) + TAG_BIAS
        if want and lines == [None, None, None] and fragment is None:
            return None

        tokens: list[set[str]] = [_content(l) if l else set() for l in lines]
        used_keys: set[str] = set().union(*tokens)
        worlds: set[str] = set()
        for pos in range(3):
            if lines[pos] is not None:
                continue
            shapes = self.plain_shapes
            if pos == frag_pos:
                shapes = self.fragment_shapes
                if _FRAGMENT_PUNCT.search(fragment[0]):
                    shapes = [s for s in shapes if _BARE_AFTER_FRAGMENT.search(s.pattern)]
            line = None
            for shape in self._shape_order(shapes)[:SHAPE_TRIES]:
                line = fill_line(shape, TARGETS[pos], self.lex, rng, bias=bias,
                                 exclude=frozenset(used_keys),
                                 fragment=fragment if pos == frag_pos else None)
                if line is not None:
                    break
            if line is None:
                return None
            lines[pos] = _case(line.text)
            tokens[pos] = _content(line.text) - (_content(fragment[0]) if pos == frag_pos else set())
            used_keys |= line.words | tokens[pos]
            worlds |= line.worlds

        if tokens[0] & tokens[1] or tokens[0] & tokens[2] or tokens[1] & tokens[2]:
            return None
        if any(l in self.memory for l in lines):
            return None
        if mix and not {"zen", "radio"} <= worlds:
            return None
        return tuple(lines)  # type: ignore[return-value]

    def compose(self, message: str = "", want_strategy: bool = False) -> Haiku:
        rng = self.rng
        bias = {tag: TAG_BIAS * w for tag, w in themes_for(message or "", self.lex).items()}
        mix = rng.random() < MIX_PROBABILITY
        use_strategy = want_strategy or rng.random() < STRATEGY_PROBABILITY
        for _ in range(MAX_ATTEMPTS):
            lines = self._attempt(bias, use_strategy, want_strategy, mix)
            if lines is not None:
                self.memory.extend(lines)
                return Haiku(lines)
        fresh = [f for f in self.fallbacks if not any(l in self.memory for l in f.lines)]
        haiku = rng.choice(fresh or self.fallbacks)
        self.memory.extend(haiku.lines)
        return haiku


def build_default(data_dir: Path, rng: random.Random | None = None) -> HaikuGenerator:
    data_dir = Path(data_dir)
    counter = load_counter(data_dir / "overrides.yml")
    lex = load_lexicon(data_dir / "lexicon", data_dir / "tags.yml", counter)
    shapes = load_shapes(data_dir / "shapes.yml", lex)
    book = load_strategies(data_dir / "strategies.yml", lex)
    fallbacks = load_fallbacks(data_dir / "fallback.yml", counter)
    return HaikuGenerator(lex, shapes, book, fallbacks, rng or random.Random())
