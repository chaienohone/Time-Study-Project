"""Body/hand tracking with MediaPipe Pose -> per-frame landmark arrays (0 token, deterministic)."""
from __future__ import annotations

import os
import numpy as np

from .video import iter_frames, read_frames_at, resize_long, rotate, ROTATIONS

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
POSE_MODEL = os.path.join(MODEL_DIR, "pose_landmarker_lite.task")

# landmarks kept: shoulders, elbows, wrists, index fingertips, nose
KEEP = {"nose": 0, "l_sh": 11, "r_sh": 12, "l_el": 13, "r_el": 14, "l_wr": 15, "r_wr": 16,
        "l_ix": 19, "r_ix": 20}
KEYS = list(KEEP)
ROTATE_MARGIN = 0.1


def _mp():
    import mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    return mp, vision, BaseOptions


def make_landmarker(video_mode: bool):
    mp, vision, BaseOptions = _mp()
    opts = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=POSE_MODEL),
        running_mode=vision.RunningMode.VIDEO if video_mode else vision.RunningMode.IMAGE,
        num_poses=1, min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
    return vision.PoseLandmarker.create_from_options(opts)


def _to_mp_image(frame_bgr):
    import cv2
    mp, _, _ = _mp()
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB).copy())


def detect_rotation(path: str, n_frames: int, samples: int = 12, long_side: int = 480) -> tuple[int, dict]:
    """Try 0/90/180/270 on evenly spaced frames; pick rotation where an upright person is found most confidently."""
    idx = sorted(set(int(x) for x in np.linspace(0, max(n_frames - 1, 0), samples)))
    frames = read_frames_at(path, idx, rot=0, long_side=long_side)
    scores = {}
    lm = make_landmarker(video_mode=False)
    try:
        for rot in ROTATIONS:
            s = 0.0
            for i in idx:
                if i not in frames:
                    continue
                r = lm.detect(_to_mp_image(rotate(frames[i], rot)))
                if not r.pose_landmarks:
                    continue
                p = r.pose_landmarks[0]
                h, w = rotate(frames[i], rot).shape[:2]
                mx, my = (p[11].x + p[12].x) / 2 * w, (p[11].y + p[12].y) / 2 * h
                dx, dy = p[0].x * w - mx, p[0].y * h - my
                # upward component of shoulder->nose direction: 1 = head straight up, <=0 = sideways/down
                s += max(0.0, -dy / (np.hypot(dx, dy) + 1e-9))
            scores[rot] = round(s / max(len(idx), 1), 4)
    finally:
        lm.close()
    best = max(scores, key=lambda k: (scores[k], -k))  # deterministic tie-break: prefer smaller angle
    # Keep the file's own orientation unless another one is clearly better: the head-up score is weak for
    # arms-raised poses (video "10.": 0° = 0.383 vs 270° = 0.393, and 0° was right).
    if best != 0 and scores[best] < scores[0] + ROTATE_MARGIN:
        best = 0
    return best, scores


def track(path: str, rot: int, long_side: int = 640, progress=None) -> dict:
    """Run pose on every frame. Returns dict of numpy arrays: t (s), xy (N,K,2), vis (N,K), ok (N,)."""
    lm = make_landmarker(video_mode=True)
    ts, xy, vis, ok = [], [], [], []
    last_ms = -1
    try:
        for i, t, f in iter_frames(path, long_side=long_side, rot=rot):
            ms = max(int(round(t * 1000)), last_ms + 1)
            last_ms = ms
            r = lm.detect_for_video(_to_mp_image(f), ms)
            ts.append(t)
            if r.pose_landmarks:
                p = r.pose_landmarks[0]
                xy.append([[p[k].x, p[k].y] for k in KEEP.values()])
                vis.append([p[k].visibility for k in KEEP.values()])
                ok.append(True)
            else:
                xy.append([[np.nan, np.nan]] * len(KEEP))
                vis.append([0.0] * len(KEEP))
                ok.append(False)
            if progress and i % 300 == 0:
                progress(i)
            h, w = f.shape[:2]
    finally:
        lm.close()
    return {"t": np.array(ts), "xy": np.array(xy, dtype=np.float32), "vis": np.array(vis, dtype=np.float32),
            "ok": np.array(ok), "frame_wh": np.array([w, h]), "keys": np.array(KEYS)}
