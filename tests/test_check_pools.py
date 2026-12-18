"""tools/check_pools.py: what Mike runs before a deploy."""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))


def test_check_pools_clean_on_shipped_data(capsys):
    from check_pools import main
    assert main(["check_pools.py", str(DATA)]) == 0
    out = capsys.readouterr().out
    # Weights are Mike's to change, so don't pin their values.
    assert re.search(r"^generated: weight [\d.]+$", out, re.M)
    assert re.search(r"^haiku:haiku\.txt: \d+ items, weight [\d.]+$", out, re.M)
    assert re.search(r"^lines:replies\.txt: [1-9]\d* items, weight [\d.]+$", out, re.M)


def test_check_pools_reports_bad_line(tmp_path, capsys):
    from check_pools import main
    shutil.copy(DATA / "overrides.yml", tmp_path / "overrides.yml")
    (tmp_path / "mix.yml").write_text("- {kind: haiku, file: haiku.txt, weight: 30}\n")
    (tmp_path / "haiku.txt").write_text("old pond / a frog jumps in / sound of water\nonly / two\n")
    assert main(["check_pools.py", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "line 2" in out
    assert "haiku:haiku.txt: 1 items, weight 30" in out


def test_check_pools_shows_scansion_notes(tmp_path, capsys):
    from check_pools import main
    shutil.copy(DATA / "overrides.yml", tmp_path / "overrides.yml")
    (tmp_path / "mix.yml").write_text("- {kind: haiku, file: haiku.txt, weight: 30}\n")
    (tmp_path / "haiku.txt").write_text("one / two / three\n")
    assert main(["check_pools.py", str(tmp_path)]) == 0
    assert "5-7-5" in capsys.readouterr().out
