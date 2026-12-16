import json
import os
import subprocess
import sys

from timestudy.schema import validate_coarse, validate_picks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_coarse_schema_errors():
    bad = {"elements": [{"id": "E1", "name": "", "action_type": "dance", "equipment": "x"}],
           "occurrences": [{"element": "E9", "cycle": "1", "start": 5, "end": 2}]}
    errs = validate_coarse(bad, 10.0)
    joined = "\n".join(errs)
    assert "thiếu name" in joined and "action_type" in joined and "equipment" in joined
    assert "không có trong elements" in joined and "start < end" in joined and "cycle" in joined


def test_coarse_overlap_detected():
    d = {"elements": [{"id": "E1", "name": "Lấy", "action_type": "get", "equipment": "none"}],
         "occurrences": [{"element": "E1", "cycle": 1, "start": 0, "end": 3},
                         {"element": "E1", "cycle": 1, "start": 2, "end": 4}]}
    assert any("chồng lấn" in e for e in validate_coarse(d, 10.0))


def test_picks_validation():
    idx = {"boundaries": [{"id": "B1", "marks": ["a", "b"]}, {"id": "B2", "marks": ["a", "b"]},
                          {"id": "B3", "marks": ["a"]}]}
    errs = validate_picks({"picks": {"B1": "z", "B2": "?"}}, idx)
    assert len(errs) == 2  # B1 invalid mark, B3 missing; '?' is allowed


def test_corrupt_video_does_not_stop_batch(tmp_path):
    (tmp_path / "broken.mp4").write_bytes(b"not a video")
    r = subprocess.run([sys.executable, "-m", "timestudy", "prep", str(tmp_path)], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    out = json.loads(r.stdout)
    assert r.returncode == 0
    assert out["videos"][0]["status"] == "error"
