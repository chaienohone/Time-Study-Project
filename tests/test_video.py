import os

import numpy as np
import pytest

from conftest import SAMPLE_DIR
from timestudy.video import list_videos, probe

VIDS = list_videos(SAMPLE_DIR) if os.path.isdir(SAMPLE_DIR) else []
pytestmark = pytest.mark.skipif(not VIDS, reason="no sample videos")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cached(v):
    d = os.path.join(ROOT, "results", probe(v).sha[:16])
    if not os.path.exists(os.path.join(d, "track.npz")):
        pytest.skip("run `python -m timestudy prep input` first")
    import json
    return dict(np.load(os.path.join(d, "track.npz"))), json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))


@pytest.mark.parametrize("v", VIDS)
def test_pts_monotonic_and_count(v):  # T1
    tr, meta = _cached(v)
    assert np.all(np.diff(tr["t"]) > 0)
    assert abs(len(tr["t"]) - meta["video"]["n_frames"]) <= 2


@pytest.mark.parametrize("v", VIDS)
def test_rotation_and_pose_rate(v):  # T2
    tr, meta = _cached(v)
    if v.lower().find("s4-1") >= 0 or "Open the Box" in v:
        assert meta["video"]["rotation"] != 0
    if "S6-1" in v:
        assert meta["video"]["rotation"] == 0
    assert meta["pose_ok_rate"] >= 0.8
