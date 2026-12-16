"""Video reading with real PTS timestamps and content-based rotation detection."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, asdict

import cv2
import numpy as np

VIDEO_EXT = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".wmv", ".mts"}

# rotation code -> cv2 rotate flag (degrees clockwise)
ROTATIONS = {0: None, 90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


@dataclass
class VideoInfo:
    path: str
    name: str
    sha: str
    width: int
    height: int
    fps_nominal: float
    n_frames: int
    duration: float
    rotation: int = 0

    def to_dict(self):
        return asdict(self)


def file_sha256(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def list_videos(folder: str) -> list[str]:
    if os.path.isfile(folder):
        return [folder]
    out = []
    for n in sorted(os.listdir(folder)):
        p = os.path.join(folder, n)
        if os.path.isfile(p) and os.path.splitext(n)[1].lower() in VIDEO_EXT:
            out.append(p)
    return out


def rotate(frame: np.ndarray, rot: int) -> np.ndarray:
    flag = ROTATIONS[rot]
    return frame if flag is None else cv2.rotate(frame, flag)


def resize_long(frame: np.ndarray, long_side: int) -> np.ndarray:
    h, w = frame.shape[:2]
    s = long_side / max(h, w)
    if s >= 1:
        return frame
    return cv2.resize(frame, (int(round(w * s)), int(round(h * s))), interpolation=cv2.INTER_AREA)


def open_video(path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise IOError(f"Không mở được video: {path}")
    return cap


def iter_frames(path: str, long_side: int | None = None, rot: int = 0):
    """Yield (index, pts_seconds, frame_bgr). PTS comes from the container (VFR safe)."""
    cap = open_video(path)
    i = 0
    last = -1.0
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    try:
        while True:
            ok, f = cap.read()
            if not ok:
                break
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            if t <= last:  # some backends return 0 / duplicates -> fall back to nominal step
                t = last + 1.0 / fps
            last = t
            if long_side:
                f = resize_long(f, long_side)
            yield i, t, rotate(f, rot)
            i += 1
    finally:
        cap.release()


def probe(path: str) -> VideoInfo:
    cap = open_video(path)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    return VideoInfo(path=os.path.abspath(path), name=os.path.basename(path), sha=file_sha256(path),
                     width=w, height=h, fps_nominal=round(fps, 3), n_frames=n,
                     duration=round(n / fps, 3) if fps else 0.0)


def read_frames_at(path: str, indices: list[int], rot: int = 0, long_side: int | None = None) -> dict[int, np.ndarray]:
    """Read specific frame indices sequentially (exact, no seeking errors on VFR)."""
    want = set(indices)
    out = {}
    if not want:
        return out
    last = max(want)
    for i, _t, f in iter_frames(path, long_side=long_side, rot=rot):
        if i in want:
            out[i] = f
        if i >= last:
            break
    return out
