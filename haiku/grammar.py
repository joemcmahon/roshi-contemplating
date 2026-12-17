"""Line shapes, and filling a shape to an exact syllable count.

A shape is a pattern such as "the {noun} {verb} {place}". Slots are filled in
dependency order (nouns, then verbs, then places, adjectives and fragments),
whatever their position in the text, so a place can always follow the verb's
classes even when it is written first.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Mapping, NamedTuple

import yaml

from haiku.lexicon import Lexicon
from haiku.syllables import UnknownWordError
from haiku.themes import STOPWORDS, tokenize

SLOTS = ("noun", "verb", "ing", "adj", "place", "fragment")
# Fill order: subjects and other nouns first, verbs next, then slots that depend on them.
_ORDER = {"noun": 0, "verb": 1, "ing": 1, "place": 2, "adj": 3, "fragment": 4}
# Search nodes per fill_line call before giving up (a guard against pathological shapes).
MAX_NODES = 20_000

_SLOT_RE = re.compile(r"\{([^{}]*)\}")


@dataclass(frozen=True)
class Shape:
    pattern: str
    number: str  # "sg" | "pl": the number of the subject (first {noun})
    weight: int


@dataclass(frozen=True)
class Line:
    text: str
    syllables: int
    words: frozenset[str]  # content keys used
    worlds: frozenset[str]  # worlds of the words used, excluding "any"


class _Cand(NamedTuple):
    key: str
    text: str
    syl: int
    tags: frozenset[str]
    world: str
    ref: object  # the Noun / Verb / Place / Adjective, or None for a fragment


@dataclass(frozen=True)
class _Parsed:
    parts: tuple[str, ...]  # literals at even indexes, slot names at odd indexes
    slots: tuple[str, ...]  # slot names in text order
    order: tuple[int, ...]  # slot indexes in fill order
    literal_text: str


@lru_cache(maxsize=None)
def _words(text: str) -> frozenset[str]:
    """Content words of a rendered piece, for the no-repeat-within-a-line rule."""
    return frozenset(t for t in tokenize(text) if t not in STOPWORDS)


@lru_cache(maxsize=None)
def _parse(pattern: str) -> _Parsed:
    parts = tuple(_SLOT_RE.split(pattern))
    slots = parts[1::2]
    order = tuple(sorted(range(len(slots)), key=lambda i: (_ORDER.get(slots[i], 9), i)))
    return _Parsed(parts, slots, order, " ".join(parts[0::2]))


def load_shapes(path: Path, lex: Lexicon) -> list[Shape]:
    data = yaml.safe_load(Path(path).read_text()) or []
    shapes = []
    for i, e in enumerate(data):
        where = f"{Path(path).name}: shape {i + 1}"
        if not isinstance(e, dict) or "pattern" not in e:
            raise ValueError(f"{where}: needs a pattern")
        pattern = str(e["pattern"])
        number = e.get("number", "sg")
        weight = e.get("weight", 1)
        if number not in ("sg", "pl"):
            raise ValueError(f"{where}: number must be sg or pl, not {number!r}")
        if not isinstance(weight, int) or weight < 1:
            raise ValueError(f"{where}: weight must be a positive integer")
        p = _parse(pattern)
        for s in p.slots:
            if s not in SLOTS:
                raise ValueError(f"{where}: unknown slot {{{s}}} in {pattern!r}")
        if p.slots.count("fragment") > 1:
            raise ValueError(f"{where}: at most one {{fragment}} per shape")
        try:
            lex.syl(p.literal_text)
        except UnknownWordError as err:
            raise ValueError(f"{where}: no syllable count for {err.word!r} in {pattern!r}") from err
        shapes.append(Shape(pattern, number, weight))
    return shapes


# --- candidates -------------------------------------------------------------


class _Ctx:
    """Per-slot candidate lists for one shape, given what is already chosen."""

    def __init__(self, shape: Shape, lex: Lexicon, fragment: tuple[str, int] | None):
        self.lex = lex
        self.shape = shape
        self.p = _parse(shape.pattern)
        self.fragment = fragment
        self.first_noun = self.p.slots.index("noun") if "noun" in self.p.slots else None
        verbish = [i for i in self.p.order if self.p.slots[i] in ("verb", "ing")]
        self.first_verb = verbish[0] if verbish else None
        self.literal_syl = lex.syl(self.p.literal_text)

    def subject_number(self) -> str:
        return self.shape.number if self.first_noun is not None else "sg"

    def candidates(self, i: int, chosen: dict[int, _Cand]) -> list[_Cand]:
        lex, slot = self.lex, self.p.slots[i]
        if slot == "noun":
            if i == self.first_noun and self.shape.number == "pl":
                return [_Cand(n.key, n.pl, lex.syl(n.pl), n.tags, n.world, n) for n in lex.nouns if n.pl]
            return [_Cand(n.key, n.sg, lex.syl(n.sg), n.tags, n.world, n) for n in lex.nouns]
        if slot in ("verb", "ing"):
            if self.first_noun is not None and self.first_noun in chosen:
                verbs = [lex.verbs[a] for a in sorted(chosen[self.first_noun].ref.acts)]
            elif self.first_noun is None:
                verbs = list(lex.verbs.values())
            else:  # subject not chosen yet: only used for bounds
                verbs = list(lex.verbs.values())
            if slot == "ing":
                return [_Cand(v.key, v.ing, lex.syl(v.ing), v.tags, v.world, v) for v in verbs]
            pl = self.subject_number() == "pl"
            return [_Cand(v.key, v.pl if pl else v.sg, lex.syl(v.pl if pl else v.sg), v.tags, v.world, v)
                    for v in verbs]
        if slot == "place":
            places = lex.places
            if self.first_verb is not None and self.first_verb in chosen:
                classes = chosen[self.first_verb].ref.places
                places = [p for p in places if p.cls in classes]
            return [_Cand(p.key, p.phrase, lex.syl(p.phrase), p.tags, p.world, p) for p in places]
        if slot == "adj":
            return [_Cand(a.key, a.key, lex.syl(a.key), a.tags, a.world, a) for a in lex.adjectives]
        if slot == "fragment":
            if self.fragment is None:
                return []
            text, n = self.fragment
            return [_Cand("", text, n, frozenset(), "any", None)]
        raise ValueError(f"unknown slot {{{slot}}}")

    def bounds(self) -> list[tuple[int, int]]:
        """Min and max syllables each slot can take, ignoring dependencies."""
        out = []
        for i in range(len(self.p.slots)):
            sy = [c.syl for c in self.candidates(i, {})]
            out.append((min(sy), max(sy)) if sy else (math.inf, -math.inf))
        return out

    def render(self, chosen: dict[int, _Cand]) -> str:
        parts = list(self.p.parts)
        for i in range(len(self.p.slots)):
            parts[2 * i + 1] = chosen[i].text
        return re.sub(r"\s+", " ", "".join(parts)).strip()


def _weighted_order(cands: list[_Cand], bias: Mapping[str, float] | None, rng: random.Random) -> list[_Cand]:
    """Weighted random shuffle (Efraimidis–Spirakis): heavier candidates tend to come first."""
    def key(c: _Cand) -> float:
        w = 1.0 + (sum(bias.get(t, 0.0) for t in c.tags) if bias else 0.0)
        return rng.random() ** (1.0 / max(w, 1e-9))
    return sorted(cands, key=key, reverse=True)


def fill_line(shape: Shape, target: int, lex: Lexicon, rng: random.Random, *,
              bias: Mapping[str, float] | None = None, exclude: frozenset[str] = frozenset(),
              fragment: tuple[str, int] | None = None) -> Line | None:
    ctx = _Ctx(shape, lex, fragment)
    order = ctx.p.order
    bounds = ctx.bounds()
    if any(lo == math.inf for lo, _ in bounds):
        return None
    # min/max syllables still to come after position k in fill order
    rest_min = [0] * (len(order) + 1)
    rest_max = [0] * (len(order) + 1)
    for k in range(len(order) - 1, -1, -1):
        lo, hi = bounds[order[k]]
        rest_min[k] = rest_min[k + 1] + lo
        rest_max[k] = rest_max[k + 1] + hi
    chosen: dict[int, _Cand] = {}
    used: set[str] = set()
    words: set[str] = set(_words(ctx.p.literal_text))  # no content word twice in a line
    nodes = 0

    def search(k: int, syl: int) -> bool:
        nonlocal nodes
        if k == len(order):
            return syl == target
        i = order[k]
        for c in _weighted_order(ctx.candidates(i, chosen), bias, rng):
            nodes += 1
            if nodes > MAX_NODES:
                return False
            if c.key and (c.key in exclude or c.key in used):
                continue
            cw = _words(c.text)
            if cw & words:
                continue
            s = syl + c.syl
            if s + rest_min[k + 1] > target or s + rest_max[k + 1] < target:
                continue
            chosen[i] = c
            if c.key:
                used.add(c.key)
            words.update(cw)
            if search(k + 1, s):
                return True
            del chosen[i]
            used.discard(c.key)
            words.difference_update(cw)
        return False

    if not search(0, ctx.literal_syl):
        return None
    cs = chosen.values()
    return Line(
        text=ctx.render(chosen),
        syllables=target,
        words=frozenset(c.key for c in cs if c.key),
        worlds=frozenset(c.world for c in cs if c.world != "any"),
    )


# --- counting ---------------------------------------------------------------


def _subset_sums(syls: list[int], k: int) -> dict[int, int]:
    """Number of ordered k-tuples of distinct items, by total syllables."""
    dp = [dict() for _ in range(k + 1)]  # dp[j][s] = j-subsets with sum s
    dp[0][0] = 1
    for sy in syls:
        for j in range(k, 0, -1):
            for s, n in dp[j - 1].items():
                dp[j][s + sy] = dp[j].get(s + sy, 0) + n
    f = math.factorial(k)
    return {s: n * f for s, n in dp[k].items()}


def _convolve(a: dict[int, int], b: dict[int, int], cap: int) -> dict[int, int]:
    out: dict[int, int] = {}
    for sa, na in a.items():
        for sb, nb in b.items():
            if sa + sb <= cap:
                out[sa + sb] = out.get(sa + sb, 0) + na * nb
    return out


def count_lines(shape: Shape, target: int, lex: Lexicon, *,
                fragment: tuple[str, int] | None = None) -> int:
    """Exact number of distinct lines `fill_line` can produce for this shape and length.

    Dependent slots (subject, verbs) are enumerated; independent slots are counted
    by syllable histograms, with distinctness inside each pool handled by counting
    subsets. Assumes no key is shared between pools (a noun and an adjective with the
    same spelling would make this an overcount).
    """
    ctx = _Ctx(shape, lex, fragment)
    slots = ctx.p.slots
    if "fragment" in slots and fragment is None:
        return 0
    subj = ctx.first_noun
    verb_slots = [i for i in ctx.p.order if slots[i] in ("verb", "ing")]
    total = 0

    def free_count(chosen: dict[int, _Cand], syl: int) -> int:
        dist = {syl: 1}
        used = {c.key for c in chosen.values()}
        pools: dict[str, list[int]] = {}
        for i, s in enumerate(slots):
            if i not in chosen:
                pools.setdefault(s, []).append(i)
        for s, idxs in pools.items():
            cands = [c for c in ctx.candidates(idxs[0], chosen) if not (c.key and c.key in used)]
            dist = _convolve(dist, _subset_sums([c.syl for c in cands], len(idxs)), target)
        return dist.get(target, 0)

    def verbs_rec(chosen: dict[int, _Cand], vi: int, syl: int) -> int:
        if syl > target:
            return 0
        if vi == len(verb_slots):
            return free_count(chosen, syl)
        i = verb_slots[vi]
        n = 0
        used = {c.key for c in chosen.values()}
        for c in ctx.candidates(i, chosen):
            if c.key in used:
                continue
            chosen[i] = c
            n += verbs_rec(chosen, vi + 1, syl + c.syl)
            del chosen[i]
        return n

    if subj is None:
        return verbs_rec({}, 0, ctx.literal_syl)
    for c in ctx.candidates(subj, {}):
        total += verbs_rec({subj: c}, 0, ctx.literal_syl + c.syl)
    return total
