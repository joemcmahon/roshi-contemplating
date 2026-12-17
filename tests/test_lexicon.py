from pathlib import Path

import pytest
import yaml

from haiku.lexicon import LexiconError, load_lexicon, load_tags
from haiku.syllables import SyllableCounter

FIX = Path(__file__).resolve().parent / "fixtures"
ROOT = Path(__file__).resolve().parent.parent


def load(lexdir=FIX / "lexicon"):
    return load_lexicon(lexdir, FIX / "tags.yml", SyllableCounter())


def noun(lex, sg):
    return next(n for n in lex.nouns if n.sg == sg)


def write_mini(tmp_path, mutate):
    data = yaml.safe_load((FIX / "lexicon" / "mini.yml").read_text())
    mutate(data)
    d = tmp_path / "lex"
    d.mkdir()
    (d / "mini.yml").write_text(yaml.safe_dump(data))
    return d


def test_loads_fixture():
    lex = load()
    assert len(lex.nouns) == 3
    assert "drifts" in lex.verbs
    assert len(lex.adjectives) == 2
    assert len(lex.places) == 3


def test_kind_acts_merged():
    assert {"calls", "drifts", "wades"} <= noun(load(), "crane").acts


def test_mass_noun_has_no_plural():
    assert noun(load(), "frost").pl is None


def test_noun_key_is_singular():
    assert noun(load(), "crane").key == "crane"


def test_files_are_merged(tmp_path):
    d = write_mini(tmp_path, lambda data: None)
    (d / "more.yml").write_text(yaml.safe_dump(
        {"adjectives": [{"word": "quiet", "tags": ["stillness"], "world": "any"}]}))
    lex = load(d)
    assert {a.key for a in lex.adjectives} == {"autumn", "electric", "quiet"}


def test_syl():
    assert load().syl("on the dark pond") == 4


def test_unknown_tag_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(tags=["nosuchtag"]))
    with pytest.raises(LexiconError, match="nosuchtag"):
        load(d)


def test_dangling_act_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(acts=["flies"]))
    with pytest.raises(LexiconError, match="flies"):
        load(d)


def test_unknown_kind_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(kinds=["fish"]))
    with pytest.raises(LexiconError, match="fish"):
        load(d)


def test_unknown_place_class_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["verbs"][0].update(places=["lunar"]))
    with pytest.raises(LexiconError, match="lunar"):
        load(d)


def test_bad_world_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(world="mars"))
    with pytest.raises(LexiconError, match="mars"):
        load(d)


def test_uncountable_form_fails(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(sg="zzyzxqk"))
    with pytest.raises(LexiconError, match="zzyzxqk"):
        load(d)


def test_error_names_file(tmp_path):
    d = write_mini(tmp_path, lambda data: data["nouns"][0].update(world="mars"))
    with pytest.raises(LexiconError, match="mini.yml"):
        load(d)


def test_real_tags_file_loads():
    tags = load_tags(ROOT / "data" / "tags.yml")
    assert len(tags) >= 15
    assert all(len(words) >= 4 for words in tags.values())
