"""Load and validate the YAML vocabulary (nouns, verbs, adjectives, places, kinds)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from haiku.syllables import SyllableCounter, UnknownWordError

WORLDS = frozenset({"zen", "radio", "any"})


class LexiconError(ValueError):
    """A vocabulary problem; the message names the file and the entry."""


@dataclass(frozen=True)
class Noun:
    key: str
    sg: str
    pl: str | None
    tags: frozenset[str]
    world: str
    acts: frozenset[str]  # own acts plus those of its kinds; verb keys


@dataclass(frozen=True)
class Verb:
    key: str  # == sg (third person singular)
    sg: str
    pl: str
    ing: str
    tags: frozenset[str]
    world: str
    places: frozenset[str]


@dataclass(frozen=True)
class Adjective:
    key: str
    tags: frozenset[str]
    world: str


@dataclass(frozen=True)
class Place:
    key: str  # == phrase
    phrase: str
    cls: str
    tags: frozenset[str]
    world: str


@dataclass
class Lexicon:
    nouns: list[Noun]
    verbs: dict[str, Verb]
    adjectives: list[Adjective]
    places: list[Place]
    tags: dict[str, frozenset[str]]
    counter: SyllableCounter
    _syl: dict[str, int] = field(default_factory=dict, repr=False)

    def syl(self, text: str) -> int:
        n = self._syl.get(text)
        if n is None:
            n = self._syl[text] = self.counter.count_text(text)
        return n


def load_tags(path: Path) -> dict[str, frozenset[str]]:
    data = yaml.safe_load(Path(path).read_text()) or {}
    if not isinstance(data, dict):
        raise LexiconError(f"{path}: expected a mapping of tag -> trigger words")
    return {str(tag): frozenset(str(w).lower() for w in (words or [])) for tag, words in data.items()}


def _req(entry: dict, key: str, where: str):
    if key not in entry:
        raise LexiconError(f"{where}: missing {key!r}")
    return entry[key]


def load_lexicon(lexicon_dir: Path, tags_path: Path, counter: SyllableCounter) -> Lexicon:
    tags = load_tags(tags_path)
    lex = Lexicon(nouns=[], verbs={}, adjectives=[], places=[], tags=tags, counter=counter)
    kinds: dict[str, frozenset[str]] = {}
    raw_nouns: list[tuple[dict, str]] = []
    pending_acts: list[tuple[str, str]] = []  # (verb key, where)

    def check(entry: dict, where: str, forms: list[str | None]) -> tuple[frozenset[str], str]:
        world = entry.get("world", "any")
        if world not in WORLDS:
            raise LexiconError(f"{where}: unknown world {world!r}")
        etags = frozenset(entry.get("tags") or [])
        for t in sorted(etags - tags.keys()):
            raise LexiconError(f"{where}: unknown tag {t!r}")
        for form in forms:
            if form is None:
                continue
            try:
                lex.syl(form)
            except UnknownWordError as e:
                raise LexiconError(f"{where}: no syllable count for {e.word!r} in {form!r}") from e
        return etags, world

    files = sorted(Path(lexicon_dir).glob("*.yml"))
    if not files:
        raise LexiconError(f"{lexicon_dir}: no *.yml vocabulary files")
    for path in files:
        data = yaml.safe_load(path.read_text()) or {}
        for name, spec in (data.get("kinds") or {}).items():
            if name in kinds:
                raise LexiconError(f"{path.name}: kind {name!r} defined twice")
            kinds[name] = frozenset((spec or {}).get("acts") or [])
            pending_acts += [(a, f"{path.name}: kind {name!r}") for a in kinds[name]]
        for e in data.get("nouns") or []:
            raw_nouns.append((e, f"{path.name}: noun {e.get('sg')!r}"))
        for e in data.get("verbs") or []:
            where = f"{path.name}: verb {e.get('sg')!r}"
            sg, pl, ing = _req(e, "sg", where), _req(e, "pl", where), _req(e, "ing", where)
            etags, world = check(e, where, [sg, pl, ing])
            if sg in lex.verbs:
                raise LexiconError(f"{where}: defined twice")
            lex.verbs[sg] = Verb(sg, sg, pl, ing, etags, world, frozenset(e.get("places") or []))
        for e in data.get("adjectives") or []:
            where = f"{path.name}: adjective {e.get('word')!r}"
            word = _req(e, "word", where)
            etags, world = check(e, where, [word])
            lex.adjectives.append(Adjective(word, etags, world))
        for e in data.get("places") or []:
            where = f"{path.name}: place {e.get('phrase')!r}"
            phrase, cls = _req(e, "phrase", where), _req(e, "class", where)
            etags, world = check(e, where, [phrase])
            lex.places.append(Place(phrase, phrase, cls, etags, world))

    seen: set[str] = set()
    for e, where in raw_nouns:
        sg = _req(e, "sg", where)
        pl = e.get("pl")
        etags, world = check(e, where, [sg, pl])
        if sg in seen:
            raise LexiconError(f"{where}: defined twice")
        seen.add(sg)
        acts = set(e.get("acts") or [])
        for k in e.get("kinds") or []:
            if k not in kinds:
                raise LexiconError(f"{where}: unknown kind {k!r}")
            acts |= kinds[k]
        pending_acts += [(a, where) for a in e.get("acts") or []]
        lex.nouns.append(Noun(sg, sg, pl, etags, world, frozenset(acts)))

    for verb, where in pending_acts:
        if verb not in lex.verbs:
            raise LexiconError(f"{where}: act {verb!r} is not a defined verb")
    classes = {p.cls for p in lex.places}
    for v in lex.verbs.values():
        for c in sorted(v.places - classes):
            raise LexiconError(f"verb {v.key!r}: no place has class {c!r}")
    return lex
