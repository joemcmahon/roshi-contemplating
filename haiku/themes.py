"""Turn a message into weighted theme tags (Coy-style association, minus stopwords)."""

from __future__ import annotations

import re

from haiku.lexicon import Lexicon

STOPWORDS = frozenset("""
a an the and or but if then so of to in on at by for with from up down out over under
is am are was were be been being do does did have has had will would can could should
may might must shall i me my mine you your yours he him his she her hers it its we us
our ours they them their theirs this that these those there here what which who whom
whose when where why how all any some no not just very too also only own same such
as than about into onto off again once more most other each few both s t don't i'm
it's that's what's you're we're they're let's get got go going yeah yes ok okay oh
roshi
""".split())

_MARKUP = re.compile(r"<(?:@[!&]?\d+|#\d+|a?:\w+:\d+)>")
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")


def tokenize(text: str) -> list[str]:
    text = _URL.sub(" ", _MARKUP.sub(" ", text)).lower().replace("’", "'")
    return _WORD.findall(text)


def _form_index(lex: Lexicon) -> dict[str, frozenset[str]]:
    cached = getattr(lex, "_theme_forms", None)
    if cached is not None:
        return cached
    index: dict[str, set[str]] = {}
    def add(form, tags):
        if form:
            index.setdefault(form.lower(), set()).update(tags)
    for n in lex.nouns:
        add(n.sg, n.tags)
        add(n.pl, n.tags)
    for v in lex.verbs.values():
        for f in (v.sg, v.pl, v.ing):
            add(f, v.tags)
    for a in lex.adjectives:
        add(a.key, a.tags)
    frozen = {k: frozenset(v) for k, v in index.items()}
    lex._theme_forms = frozen
    return frozen


def themes_for(text: str, lex: Lexicon) -> dict[str, float]:
    forms = _form_index(lex)
    triggers: dict[str, list[str]] = {}
    for tag, words in lex.tags.items():
        for w in words:
            triggers.setdefault(w, []).append(tag)
    out: dict[str, float] = {}
    for tok in tokenize(text):
        if tok in STOPWORDS:
            continue
        for tag in triggers.get(tok, ()):
            out[tag] = out.get(tag, 0.0) + 1.0
        for tag in forms.get(tok, ()):
            out[tag] = out.get(tag, 0.0) + 0.5
    return out
