"""data/mix.yml: weighted reply sources Mike can add to and tune."""

import logging
import random
from collections import Counter
from pathlib import Path

import pytest

from haiku.mix import KINDS, Mix, Source, load_mix
from haiku.pools import Deck
from haiku.syllables import load_counter

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
counter = load_counter(DATA / "overrides.yml")


def setup_dir(tmp_path, mix, haiku="", replies=""):
    (tmp_path / "mix.yml").write_text(mix)
    (tmp_path / "haiku.txt").write_text(haiku)
    (tmp_path / "replies.txt").write_text(replies)
    return load_mix(tmp_path / "mix.yml", tmp_path, counter, random.Random(0))


def warnings(caplog):
    return [r for r in caplog.records if r.levelno == logging.WARNING]


def shares(mix, n=2000, seed=1):
    rng = random.Random(seed)
    c = Counter(mix.pick(rng).kind for _ in range(n))
    return {k: v / n for k, v in c.items()}


def test_kinds():
    assert KINDS == ("generated", "haiku", "lines")


def test_shipped_mix_loads():
    m = load_mix(DATA / "mix.yml", DATA, counter, random.Random(0))
    # Weights are Mike's to change, so don't pin their values.
    assert [(s.kind, s.file) for s in m.sources] == [
        ("generated", None), ("haiku", "haiku.txt"), ("lines", "replies.txt")]
    assert all(s.weight > 0 for s in m.sources)


def test_pick_follows_weights(tmp_path):
    m = setup_dir(tmp_path,
                  "- {kind: generated, weight: 50}\n- {kind: lines, file: replies.txt, weight: 50}\n",
                  replies="a\nb\nc\nd\n")
    assert 0.4 < shares(m).get("generated", 0) < 0.6


def test_empty_file_source_gives_up_its_share(tmp_path):
    m = setup_dir(tmp_path, "- {kind: generated, weight: 50}\n"
                            "- {kind: haiku, file: haiku.txt, weight: 30}\n"
                            "- {kind: lines, file: replies.txt, weight: 20}\n",
                  haiku="# nothing yet\n", replies="noted.\n")
    s = shares(m)
    assert "haiku" not in s
    assert 0.2 < s["lines"] < 0.4


def test_deal_renders_haiku_as_three_lines(tmp_path):
    m = setup_dir(tmp_path, "- {kind: haiku, file: haiku.txt, weight: 1}\n", haiku="a / b / c\n")
    assert m.sources[0].deal() == "a\nb\nc"


def test_label():
    assert Source("generated", 1).label == "generated"
    assert Source("haiku", 1, "haiku.txt").label == "haiku:haiku.txt"
    assert Source("lines", 1, "replies.txt").label == "lines:replies.txt"


@pytest.mark.parametrize("weight", ['"30"', "0", "-5", "true", None])
def test_bad_weight_skipped(tmp_path, caplog, weight):
    entry = "{kind: lines, file: replies.txt}" if weight is None else \
            f"{{kind: lines, file: replies.txt, weight: {weight}}}"
    m = setup_dir(tmp_path, f"- {{kind: generated, weight: 50}}\n- {entry}\n", replies="noted.\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1


def test_float_weight_ok(tmp_path):
    m = setup_dir(tmp_path, "- {kind: lines, file: replies.txt, weight: 2.5}\n", replies="noted.\n")
    assert m.sources[0].weight == 2.5


def test_unknown_kind_skipped(tmp_path, caplog):
    m = setup_dir(tmp_path, "- {kind: generated, weight: 50}\n- {kind: poems, file: x.txt, weight: 5}\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1


def test_file_kind_without_file_skipped(tmp_path, caplog):
    m = setup_dir(tmp_path, "- {kind: generated, weight: 50}\n- {kind: lines, weight: 5}\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1


def test_entry_not_a_mapping_skipped(tmp_path, caplog):
    m = setup_dir(tmp_path, "- {kind: generated, weight: 50}\n- just some words\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1


@pytest.mark.parametrize("text", ["generated: 50\n", "- {kind: [\n", ""])
def test_unusable_mix_falls_back(tmp_path, caplog, text):
    m = setup_dir(tmp_path, text)
    assert [(s.kind, s.weight) for s in m.sources] == [("generated", 1.0)]
    assert warnings(caplog)


def test_missing_mix_file_falls_back(tmp_path, caplog):
    m = load_mix(tmp_path / "mix.yml", tmp_path, counter, random.Random(0))
    assert [s.kind for s in m.sources] == ["generated"]
    assert warnings(caplog)


def test_nothing_usable_still_picks_generated(tmp_path):
    m = setup_dir(tmp_path, "- {kind: lines, file: replies.txt, weight: 20}\n", replies="")
    assert all(m.pick(random.Random(s)).kind == "generated" for s in range(20))


def test_generated_only():
    m = Mix.generated_only()
    assert m.pick(random.Random(0)).kind == "generated"


def test_has_material():
    assert Source("generated", 1).has_material()
    assert not Source("lines", 1, "r.txt", Deck([], random.Random(0))).has_material()
    assert Source("lines", 1, "r.txt", Deck(["x"], random.Random(0))).has_material()


@pytest.mark.parametrize("weight", [".inf", ".nan", "-.inf"])
def test_non_finite_weight_skipped(tmp_path, caplog, weight):
    """weight: .inf would make every pick raise, silencing Roshi."""
    m = setup_dir(tmp_path, f"- {{kind: generated, weight: 50}}\n"
                            f"- {{kind: lines, file: replies.txt, weight: {weight}}}\n", replies="noted.\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1
    m.pick(random.Random(0))


@pytest.mark.parametrize("file", ["../outside.txt", "/etc/hosts", "sub/../../outside.txt"])
def test_file_outside_data_dir_skipped(tmp_path, caplog, file):
    """A mix entry can't read files outside data/ (e.g. ../.env)."""
    data = tmp_path / "data"
    data.mkdir()
    (tmp_path / "outside.txt").write_text("DISCORD_BOT_TOKEN=secret\n")
    m = setup_dir(data, f"- {{kind: generated, weight: 50}}\n- {{kind: lines, file: '{file}', weight: 50}}\n")
    assert [s.kind for s in m.sources] == ["generated"]
    assert len(warnings(caplog)) == 1


def test_file_in_subfolder_ok(tmp_path):
    (tmp_path / "pools").mkdir()
    (tmp_path / "pools" / "night.txt").write_text("nini\n")
    m = setup_dir(tmp_path, "- {kind: lines, file: pools/night.txt, weight: 5}\n")
    assert m.sources[0].deal() == "nini"
