from pathlib import Path

from haiku.lexicon import load_lexicon
from haiku.syllables import SyllableCounter
from haiku.themes import STOPWORDS, themes_for, tokenize

FIX = Path(__file__).resolve().parent / "fixtures"
lex = load_lexicon(FIX / "lexicon", FIX / "tags.yml", SyllableCounter())


def test_trigger_word():
    assert themes_for("good night everyone", lex)["night"] >= 1.0


def test_lexicon_word_contributes_tags():
    t = themes_for("I saw a crane", lex)
    assert t["water"] == 0.5 and t["autumn"] == 0.5


def test_plural_and_verb_forms_count():
    assert "sound" in themes_for("needles calling", lex)


def test_weights_add_up():
    assert themes_for("rain and more rain", lex)["water"] == 2.0


def test_stopwords_ignored():
    assert themes_for("a is the of", lex) == {}


def test_bot_name_is_stopword():
    assert "roshi" in STOPWORDS


def test_empty():
    assert themes_for("", lex) == {}


def test_discord_markup_and_urls():
    assert tokenize("<@123> <@!55> <@&789> <#42> hi <:spiral:456> <a:spin:9> https://x.y/z 🌙") == ["hi"]


def test_case_and_punctuation():
    assert tokenize("Night, NIGHT... don't!") == ["night", "night", "don't"]


def test_non_english_no_crash():
    assert isinstance(themes_for("おやすみ、ロシ", lex), dict)
