"""Hand-motion signals and boundary candidates (0 token, deterministic).

Boundary definition (SPEC §5.1): a new element starts at the frame where the hand begins moving toward the next
object/location, i.e. a local minimum of hand speed or a sharp change of direction.
"""
from __future__ import annotations

import numpy as np

from .track import KEYS

L_HAND = [KEYS.index("l_wr"), KEYS.index("l_ix")]
R_HAND = [KEYS.index("r_wr"), KEYS.index("r_ix")]
L_SH, R_SH = KEYS.index("l_sh"), KEYS.index("r_sh")


def _interp_nan(a: np.ndarray) -> np.ndarray:
    a = a.astype(np.float64).copy()
    for c in range(a.shape[1]):
        v = a[:, c]
        m = np.isfinite(v)
        if m.sum() == 0:
            v[:] = 0
        elif (~m).any():
            v[~m] = np.interp(np.flatnonzero(~m), np.flatnonzero(m), v[m])
        a[:, c] = v
    return a


def smooth(x: np.ndarray, win: int) -> np.ndarray:
    """Zero-phase moving average (no time shift), edge-padded."""
    if win <= 1:
        return x
    k = np.ones(win) / win
    pad = win // 2
    xp = np.pad(x, [(pad, pad)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    if x.ndim == 1:
        return np.convolve(xp, k, "valid")[: len(x)]
    return np.stack([np.convolve(xp[:, c], k, "valid")[: len(x)] for c in range(x.shape[1])], 1)


def hand_signals(track: dict) -> dict:
    """Body-relative hand position (camera-shake robust) and speeds in shoulder-widths per second."""
    t = track["t"]
    w, h = [float(v) for v in track["frame_wh"]]
    xy = track["xy"].astype(np.float64).copy()
    xy[..., 0] *= w
    xy[..., 1] *= h
    vis = track["vis"]
    xy[vis < 0.3] = np.nan
    flat = _interp_nan(xy.reshape(len(t), -1)).reshape(xy.shape)
    mid = (flat[:, L_SH] + flat[:, R_SH]) / 2
    sw = np.linalg.norm(flat[:, L_SH] - flat[:, R_SH], axis=1)
    scale = np.median(sw[np.isfinite(sw)]) if np.isfinite(sw).any() else 1.0
    scale = max(scale, 1e-6)
    fps = 1.0 / np.median(np.diff(t)) if len(t) > 1 else 30.0
    win = max(3, int(round(fps * 0.1)) | 1)  # ~0.1 s window, odd

    out = {"t": t, "fps": fps}
    for name, ids in (("L", L_HAND), ("R", R_HAND)):
        p = (flat[:, ids].mean(1) - mid) / scale
        p = smooth(p, win)
        v = np.gradient(p, t, axis=0)
        v = smooth(v, win)
        out["pos" + name] = p
        out["vel" + name] = v
        out["spd" + name] = np.linalg.norm(v, axis=1)
    out["spd"] = out["spdL"] + out["spdR"]
    out["valid"] = (vis[:, L_HAND + R_HAND].max(1) >= 0.3)
    return out


def local_minima(x: np.ndarray, min_sep: int, prominence: float) -> list[int]:
    """Indices of local minima with simple prominence (rise on both sides within ±min_sep*3)."""
    n = len(x)
    res = []
    for i in range(1, n - 1):
        if not (x[i] <= x[i - 1] and x[i] < x[i + 1]):
            continue
        lo, hi = max(0, i - 3 * min_sep), min(n, i + 3 * min_sep + 1)
        if min(x[lo:i].max() - x[i], x[i + 1:hi].max() - x[i]) < prominence:
            continue
        res.append(i)
    # enforce separation: keep deepest within min_sep
    res.sort(key=lambda i: x[i])
    kept = []
    for i in res:
        if all(abs(i - j) >= min_sep for j in kept):
            kept.append(i)
    return sorted(kept)


def direction_changes(v: np.ndarray, spd: np.ndarray, min_speed: float, angle_deg: float = 100) -> list[int]:
    """Frames where velocity direction turns sharply (e.g. reach -> return) while moving."""
    out = []
    for i in range(2, len(v) - 2):
        a, b = v[i - 2], v[i + 2]
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na < min_speed or nb < min_speed:
            continue
        cos = float(np.dot(a, b) / (na * nb))
        if cos < np.cos(np.radians(angle_deg)):
            out.append(i)
    # collapse runs -> keep the slowest frame of each run
    groups, cur = [], []
    for i in out:
        if cur and i - cur[-1] > 2:
            groups.append(cur)
            cur = []
        cur.append(i)
    if cur:
        groups.append(cur)
    return [min(g, key=lambda k: spd[k]) for g in groups]


def candidates(sig: dict) -> list[dict]:
    """All boundary candidates with their kind. Deterministic order by frame."""
    fps = sig["fps"]
    sep = max(3, int(round(fps * 0.15)))
    cands = {}
    for key, kind in (("spd", "both_stop"), ("spdL", "L_stop"), ("spdR", "R_stop")):
        x = sig[key]
        prom = 0.15 * float(np.percentile(x, 90))
        for i in local_minima(x, sep, prom):
            cands.setdefault(i, []).append(kind)
    for h in ("L", "R"):
        thr = 0.2 * float(np.percentile(sig["spd" + h], 90))
        for i in direction_changes(sig["vel" + h], sig["spd" + h], thr):
            cands.setdefault(i, []).append(h + "_turn")
    return [{"frame": int(i), "t": round(float(sig["t"][i]), 3), "kind": sorted(k),
             "speed": round(float(sig["spd"][i]), 3)} for i, k in sorted(cands.items())]
