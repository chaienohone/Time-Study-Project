"""T8: same video -> identical result. Re-running finalize/export on cached AI outputs must not change anything."""
import json
import os
import subprocess
import sys

import openpyxl
import pytest

from conftest import SAMPLE_DIR

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
DONE = [d for d in (os.listdir(RES) if os.path.isdir(RES) else []) if os.path.exists(os.path.join(RES, d, "final.json"))]


def _run(*a):
    r = subprocess.run([sys.executable, "-m", "timestudy", *a], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.skipif(not DONE, reason="no finished video in results/")
@pytest.mark.parametrize("vid", DONE)
def test_finalize_is_deterministic(vid):
    p = os.path.join(RES, vid, "final.json")
    before = open(p, encoding="utf-8").read()
    _run("finalize", vid)
    assert open(p, encoding="utf-8").read() == before


@pytest.mark.skipif(not DONE or not os.path.isdir(SAMPLE_DIR), reason="needs sample videos + finished results")
def test_prep_uses_cache_and_excel_identical(tmp_path):
    out = json.loads(_run("prep", SAMPLE_DIR))
    assert all(v["status"] == "done" and v["cached"] for v in out["videos"] if v["status"] != "error")
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    _run("export", SAMPLE_DIR, "--out", str(a))
    _run("export", SAMPLE_DIR, "--out", str(b))
    wa, wb = openpyxl.load_workbook(a).active, openpyxl.load_workbook(b).active
    va = [[c.value for c in r] for r in wa.iter_rows()]
    vb = [[c.value for c in r] for r in wb.iter_rows()]
    assert va == vb
