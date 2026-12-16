"""Contact sheets (ảnh ghép) for the vision subagent. Deterministic, small, labelled with frame id + time."""
from __future__ import annotations

import cv2
import numpy as np

from .video import read_frames_at, resize_long

FONT = cv2.FONT_HERSHEY_SIMPLEX


def work_crop(track: dict, frame_wh, margin: float = 0.4) -> tuple[float, float, float, float]:
    """Normalized crop box (x0,y0,x1,y1) covering where the operator's upper body + hands move."""
    xy = track["xy"]
    ok = track["ok"]
    if ok.mean() < 0.3:
        return (0.0, 0.0, 1.0, 1.0)
    pts = xy[ok].reshape(-1, 2)
    pts = pts[np.isfinite(pts).all(1)]
    x0, y0 = np.percentile(pts, 1, axis=0)
    x1, y1 = np.percentile(pts, 99, axis=0)
    w, h = x1 - x0, y1 - y0
    x0, x1 = x0 - w * margin, x1 + w * margin
    y0, y1 = y0 - h * margin, y1 + h * margin
    # keep at least 75% of the frame so context (parts, bins, machine) stays visible
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = max(x1 - x0, 0.75), max(y1 - y0, 0.75)
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    # shift inside [0,1]
    if x0 < 0: x1 -= x0; x0 = 0.0
    if y0 < 0: y1 -= y0; y0 = 0.0
    if x1 > 1: x0 -= x1 - 1; x1 = 1.0
    if y1 > 1: y0 -= y1 - 1; y1 = 1.0
    return (round(max(x0, 0), 4), round(max(y0, 0), 4), round(min(x1, 1), 4), round(min(y1, 1), 4))


def crop(frame, box):
    h, w = frame.shape[:2]
    x0, y0, x1, y1 = box
    return frame[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def label(img, text, scale=0.5):
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, 1)
    cv2.rectangle(img, (0, 0), (tw + 6, th + 8), (0, 0, 0), -1)
    cv2.putText(img, text, (3, th + 4), FONT, scale, (0, 255, 255), 1, cv2.LINE_AA)
    return img


def grid(tiles: list[np.ndarray], cols: int) -> np.ndarray:
    th, tw = tiles[0].shape[:2]
    rows = (len(tiles) + cols - 1) // cols
    out = np.zeros((rows * th, cols * tw, 3), np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, cols)
        out[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = t
    # thin separators
    for c in range(1, cols):
        out[:, c * tw - 1] = 255
    for r in range(1, rows):
        out[r * th - 1, :] = 255
    return out


def fit_tile(img, tile_w: int, tile_h: int):
    h, w = img.shape[:2]
    s = min(tile_w / w, tile_h / h)
    r = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    out = np.zeros((tile_h, tile_w, 3), np.uint8)
    y, x = (tile_h - r.shape[0]) // 2, (tile_w - r.shape[1]) // 2
    out[y:y + r.shape[0], x:x + r.shape[1]] = r
    return out


def overview_sheets(path: str, times: np.ndarray, rot: int, box, out_prefix: str,
                    step_s: float = 0.5, cols: int = 6, rows: int = 5, tile_long: int = 256) -> list[dict]:
    """Sample every `step_s` seconds (nearest real frame), tile into sheets. Returns sheet index."""
    n = len(times)
    targets = np.arange(0, times[-1] + 1e-9, step_s)
    idx = sorted(set(int(np.argmin(np.abs(times - x))) for x in targets))
    frames = read_frames_at(path, idx, rot=rot, long_side=960)
    # tile geometry from crop aspect
    f0 = crop(frames[idx[0]], box)
    ar = f0.shape[1] / f0.shape[0]
    tw, th = (tile_long, int(tile_long / ar)) if ar >= 1 else (int(tile_long * ar), tile_long)
    per = cols * rows
    out = []
    for s in range(0, len(idx), per):
        chunk = idx[s:s + per]
        tiles = [label(fit_tile(crop(frames[i], box), tw, th), f"#{i} {times[i]:.2f}s") for i in chunk]
        img = grid(tiles, cols)
        fn = f"{out_prefix}_{s // per + 1:02d}.jpg"
        cv2.imwrite(fn, img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        out.append({"file": fn, "frames": chunk, "t0": round(float(times[chunk[0]]), 3),
                    "t1": round(float(times[chunk[-1]]), 3)})
    return out


def hand_box(track: dict, i0: int, i1: int, min_sw: float = 2.6) -> tuple[float, float, float, float]:
    """Fixed normalized crop around both hands over frames [i0, i1] (same box for the whole row)."""
    from .track import KEYS
    w, h = [float(v) for v in track["frame_wh"]]
    ids = [KEYS.index(k) for k in ("l_wr", "r_wr", "l_ix", "r_ix", "l_el", "r_el")]
    seg = track["xy"][i0:i1 + 1][:, ids].reshape(-1, 2).astype(float)
    seg = seg[np.isfinite(seg).all(1)]
    sh = track["xy"][i0:i1 + 1][:, [KEYS.index("l_sh"), KEYS.index("r_sh")]].astype(float)
    sw = np.nanmedian(np.linalg.norm((sh[:, 0] - sh[:, 1]) * [w, h], axis=1)) if np.isfinite(sh).any() else 0.3 * w
    if len(seg) == 0:
        return (0.0, 0.0, 1.0, 1.0)
    px = seg * [w, h]
    x0, y0 = px.min(0)
    x1, y1 = px.max(0)
    side = max(x1 - x0, y1 - y0, min_sw * sw) * 1.25
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bw, bh = side * 4 / 3, side  # 4:3 tile
    bw, bh = min(bw, w), min(bh, h)
    x0 = min(max(cx - bw / 2, 0), w - bw)
    y0 = min(max(cy - bh / 2, 0), h - bh)
    return (round(x0 / w, 4), round(y0 / h, 4), round((x0 + bw) / w, 4), round((y0 + bh) / h, 4))


def strip_sheet(path: str, rows_spec: list[dict], rot: int, out_file: str, tile_w: int = 168,
                default_box=None) -> str:
    """rows_spec: [{"id": "B3", "frames": [...], "times": [...], "marks": [...], "box": (x0,y0,x1,y1), "hint": [...]}]
    One row per boundary; each tile labelled with its option mark and time."""
    all_idx = sorted({i for r in rows_spec for i in r["frames"]})
    frames = read_frames_at(path, all_idx, rot=rot, long_side=1280)
    th = int(tile_w * 3 / 4)
    cols = max(len(r["frames"]) for r in rows_spec) + 1
    lines = []
    for r in rows_spec:
        box = r.get("box") or default_box or (0, 0, 1, 1)
        head = np.zeros((th, tile_w, 3), np.uint8)
        cv2.putText(head, r["id"], (6, 30), FONT, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        for k, line in enumerate((r.get("hint") or [])[:5]):
            cv2.putText(head, line[:26], (4, 52 + 15 * k), FONT, 0.36, (200, 200, 200), 1, cv2.LINE_AA)
        tiles = [head]
        for i, t, m in zip(r["frames"], r["times"], r["marks"]):
            tiles.append(label(fit_tile(crop(frames[i], box), tile_w, th), f"{m} {t:.2f}", 0.42))
        while len(tiles) < cols:
            tiles.append(np.zeros((th, tile_w, 3), np.uint8))
        lines.append(grid(tiles, cols))
    img = np.vstack(lines)
    cv2.imwrite(out_file, img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return out_file
