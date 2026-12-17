"""Stages of the pipeline. Every stage reads/writes files in results/<sha16>/ so a rerun is fully reproducible."""
from __future__ import annotations

import json
import os
import string
import time

import numpy as np

from . import __version__
from .classify import build_rows
from .schema import load_rules, validate_coarse, validate_picks, validate_review
from .sheets import overview_sheets, strip_sheet, work_crop
from .signals import hand_signals
from .track import detect_rotation, track
from .video import probe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")

OVERVIEW_STEP_S = 0.5     # 2 fps overview for the segmenter
FINE_HALF_STEPS = 9       # ±9 steps ...
FINE_STEP_FRAMES = 2      # ... of 2 frames  => ±0.6 s at 30 fps, 15 fps sampling, 19 options
MERGE_S = 0.2             # coarse boundaries closer than this are the same boundary
BOUNDARIES_PER_SHEET = 4


class StageError(Exception):
    pass


def _jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _jsave(p, d):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def cache_dir(sha: str) -> str:
    return os.path.join(RESULTS, sha[:16])


def find_dir(key: str) -> str:
    """key = sha prefix or results dir."""
    if os.path.isdir(key):
        return key
    d = os.path.join(RESULTS, key[:16])
    if not os.path.isdir(d):
        raise StageError(f"Không tìm thấy kết quả cho {key}")
    return d


def status_of(d: str) -> str:
    has = lambda n: os.path.exists(os.path.join(d, n))
    if has("final.json"):
        return "done"
    if has("picks.json"):
        return "need_finalize"
    if has("fine_index.json"):
        return "need_picks"
    if has("coarse.json"):
        return "need_fine"
    if has("overview.json"):
        return "need_coarse"
    return "need_prep"


# ---------------------------------------------------------------- stage P: prep
def prep(video: str, force: bool = False, log=print) -> dict:
    info = probe(video)
    d = cache_dir(info.sha)
    if force and os.path.isdir(d):
        for n in os.listdir(d):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                os.remove(p)
    os.makedirs(d, exist_ok=True)
    meta_p = os.path.join(d, "meta.json")
    if os.path.exists(os.path.join(d, "final.json")):
        meta = _jload(meta_p)
        meta["video"]["path"] = info.path  # file may have moved; content identical (same sha)
        _jsave(meta_p, meta)
        return {"dir": d, "status": "done", "cached": True, "name": info.name}
    track_p = os.path.join(d, "track.npz")
    warnings = []
    if not os.path.exists(track_p):
        t0 = time.time()
        rot, scores = detect_rotation(video, info.n_frames)
        info.rotation = rot
        log(f"  [{info.name}] xoay {rot}°; đang theo dõi tay ({info.n_frames} frame)...")
        tr = track(video, rot)
        np.savez_compressed(track_p, **tr)
        if info.fps_nominal and info.fps_nominal < 20:
            warnings.append(f"fps={info.fps_nominal} < 20: không đạt dung sai 0.05 s")
        ok_rate = float(tr["ok"].mean())
        if ok_rate < 0.5:
            warnings.append(f"Chỉ phát hiện người ở {ok_rate:.0%} số frame")
        meta = {"version": __version__, "video": info.to_dict(), "rotation_scores": {str(k): v for k, v in scores.items()},
                "pose_ok_rate": round(ok_rate, 4), "warnings": warnings, "prep_seconds": round(time.time() - t0, 1)}
        _jsave(meta_p, meta)
    meta = _jload(meta_p)
    tr = dict(np.load(track_p))
    box = work_crop(tr, tr["frame_wh"])
    meta["crop_box"] = [float(x) for x in box]
    _jsave(meta_p, meta)
    ov_dir = os.path.join(d, "sheets")
    os.makedirs(ov_dir, exist_ok=True)
    sheets = overview_sheets(video, tr["t"], meta["video"]["rotation"], box, os.path.join(ov_dir, "overview"),
                             step_s=OVERVIEW_STEP_S)
    duration = float(tr["t"][-1])
    sheets.append({"file": timeline_plot(tr, os.path.join(ov_dir, "motion_timeline.png")), "kind": "motion_timeline"})
    ov = {"video": info.name, "duration": round(duration, 3), "fps": meta["video"]["fps_nominal"],
          "step_s": OVERVIEW_STEP_S, "sheets": sheets, "out": os.path.join(d, "coarse.json")}
    _jsave(os.path.join(d, "overview.json"), ov)
    return {"dir": d, "status": status_of(d), "cached": False, "name": info.name}


def timeline_plot(tr: dict, out: str) -> str:
    """Hand height / horizontal position vs time (body-relative): reaches to bins, flips and cycles show as waves."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sig = hand_signals(tr)
    t = sig["t"]
    fig, ax = plt.subplots(2, 1, figsize=(20, 5), sharex=True)
    for name, col in (("L", "tab:blue"), ("R", "tab:orange")):
        ax[0].plot(t, -sig["pos" + name][:, 1], color=col, lw=1, label=f"tay {name}")
        ax[1].plot(t, sig["pos" + name][:, 0], color=col, lw=1)
    ax[0].set_ylabel("độ cao tay")
    ax[1].set_ylabel("tay trái-phải")
    ax[0].legend(loc="upper right")
    for a in ax:
        a.set_xticks(np.arange(0, t[-1] + 1, 1), minor=True)
        a.set_xticks(np.arange(0, t[-1] + 1, 5))
        a.grid(which="minor", alpha=.15)
        a.grid(which="major", alpha=.5)
        a.set_xlim(0, t[-1])
    ax[1].set_xlabel("giây")
    plt.tight_layout()
    plt.savefig(out, dpi=72)
    plt.close(fig)
    return out


def _fallback_pick(frames: list[int]) -> int:
    """Refiner unsure ('?'): keep the segmenter's coarse estimate = centre frame of the window (deterministic).
    Measured on S6: coarse (Opus) error 0.07-0.33 s, hand-speed-minimum error 0.3-0.8 s -> coarse is better."""
    return len(frames) // 2


# ---------------------------------------------------------------- stage P2: fine sheets
def _boundaries(coarse: dict, duration: float) -> list[float]:
    ts = sorted({round(float(o[k]), 3) for o in coarse["occurrences"] for k in ("start", "end")})
    ts = [t for t in ts if 0.15 < t < duration - 0.15]  # video edges are not refined
    merged = []
    for t in ts:
        if merged and t - merged[-1][-1] < MERGE_S:
            merged[-1].append(t)
        else:
            merged.append([t])
    return [round(float(np.mean(g)), 3) for g in merged]


def load_settings() -> dict:
    p = os.path.join(ROOT, "config", "settings.json")
    s = _jload(p) if os.path.exists(p) else {}
    if s.get("refine", "off") not in ("off", "sonnet", "opus"):
        raise StageError("config/settings.json: refine phải là off | sonnet | opus")
    return s


def fine(key: str) -> dict:
    d = find_dir(key)
    refine_mode = load_settings().get("refine", "off")
    meta, ov = _jload(os.path.join(d, "meta.json")), _jload(os.path.join(d, "overview.json"))
    coarse = _jload(os.path.join(d, "coarse.json"))
    errs = validate_coarse(coarse, ov["duration"])
    if errs:
        raise StageError("coarse.json không hợp lệ:\n- " + "\n- ".join(errs))
    tr = dict(np.load(os.path.join(d, "track.npz")))
    t = tr["t"]
    marks_all = list(string.ascii_lowercase)
    lane = {e["id"]: e.get("lane", "operator") for e in coarse["elements"]}
    bounds = []
    for k, bt in enumerate(_boundaries(coarse, ov["duration"])):
        c = int(np.argmin(np.abs(t - bt)))
        fr = [c + s * FINE_STEP_FRAMES for s in range(-FINE_HALF_STEPS, FINE_HALF_STEPS + 1)]
        fr = [i for i in fr if 0 <= i < len(t)]
        ends = sorted({o["element"] for o in coarse["occurrences"] if abs(float(o["end"]) - bt) < MERGE_S})
        starts = sorted({o["element"] for o in coarse["occurrences"] if abs(float(o["start"]) - bt) < MERGE_S})
        bounds.append({"id": f"B{k + 1}", "coarse_t": bt, "frames": fr,
                       "times": [round(float(t[i]), 3) for i in fr], "marks": marks_all[:len(fr)],
                       "ends": ends, "starts": starts})
    sheet_dir = os.path.join(d, "sheets")
    files = []
    box = tuple(meta["crop_box"])
    names = {e["id"]: e["name"] for e in coarse["elements"]}
    if refine_mode == "off":  # no images, no AI: every boundary keeps the segmenter's estimate
        index = {"video": ov["video"], "elements": names, "boundaries": bounds, "sheets": [],
                 "out": os.path.join(d, "picks.json"), "refine": "off"}
        _jsave(os.path.join(d, "fine_index.json"), index)
        _jsave(os.path.join(d, "picks.json"), {"picks": {b["id"]: "?" for b in bounds}, "notes": {"_": "refine=off"}})
        return {"dir": d, "status": status_of(d), "n_boundaries": len(bounds), "refine_model": None}
    for s in range(0, len(bounds), BOUNDARIES_PER_SHEET):
        rows = []
        for b in bounds[s:s + BOUNDARIES_PER_SHEET]:
            half = (len(b["frames"]) + 1) // 2
            hint = [("end " + ",".join(b["ends"]))[:26], ("start " + ",".join(b["starts"]))[:26]]
            rows.append({"id": b["id"], "frames": b["frames"][:half], "times": b["times"][:half],
                         "marks": b["marks"][:half], "box": box, "hint": hint})
            rows.append({"id": "", "frames": b["frames"][half:], "times": b["times"][half:],
                         "marks": b["marks"][half:], "box": box})
        fn = os.path.join(sheet_dir, f"fine_{s // BOUNDARIES_PER_SHEET + 1:02d}.jpg")
        strip_sheet(meta["video"]["path"], rows, meta["video"]["rotation"], fn, tile_w=145)
        files.append({"file": fn, "boundaries": [b["id"] for b in bounds[s:s + BOUNDARIES_PER_SHEET]]})
    index = {"video": ov["video"], "elements": names, "boundaries": bounds, "sheets": files,
             "out": os.path.join(d, "picks.json"), "refine": refine_mode}
    _jsave(os.path.join(d, "fine_index.json"), index)
    return {"dir": d, "status": status_of(d), "n_boundaries": len(bounds), "refine_model": refine_mode,
            "sheets": len(files)}


# ---------------------------------------------------------------- stage P3: finalize
def finalize(key: str) -> dict:
    d = find_dir(key)
    meta = _jload(os.path.join(d, "meta.json"))
    ov = _jload(os.path.join(d, "overview.json"))
    coarse = _jload(os.path.join(d, "coarse.json"))
    index = _jload(os.path.join(d, "fine_index.json"))
    picks = _jload(os.path.join(d, "picks.json"))
    errs = validate_picks(picks, index)
    if errs:
        raise StageError("picks.json không hợp lệ:\n- " + "\n- ".join(errs))
    exact = {}
    for b in index["boundaries"]:
        m = picks["picks"][b["id"]]
        if m == "?":
            k = _fallback_pick(b["frames"])
        else:
            k = b["marks"].index(m)
        exact[b["coarse_t"]] = b["times"][k]
    duration = ov["duration"]

    def refine(x: float) -> float:
        x = float(x)
        if x <= 0.15:
            return 0.0
        if x >= duration - 0.15:
            return duration
        near = min(exact, key=lambda bt: abs(bt - x)) if exact else None
        return exact[near] if near is not None and abs(near - x) < MERGE_S + 1e-6 else x

    elements = [dict(e) for e in coarse["elements"]]
    review_p = os.path.join(d, "review.json")
    if os.path.exists(review_p):
        review = _jload(review_p)
        tmp_final = {"elements": elements}
        errs = validate_review(review, tmp_final)
        if errs:
            raise StageError("review.json không hợp lệ:\n- " + "\n- ".join(errs))
        for e in elements:
            e.update({k: v for k, v in (review.get("elements") or {}).get(e["id"], {}).items()
                      if k in ("name", "action_type", "equipment", "nc_hint")})
    occ = []
    for o in coarse["occurrences"]:
        s, e = refine(o["start"]), refine(o["end"])
        if e - s < 0.03:  # collapsed by refinement -> keep one frame minimum
            e = s + 1.0 / (meta["video"]["fps_nominal"] or 30)
        occ.append({**o, "start": s, "end": e})
    rules = load_rules()
    rows = build_rows(elements, occ, rules)
    final = {"version": __version__, "video": meta["video"], "warnings": meta.get("warnings", []),
             "duration": duration, "n_cycles": len({o["cycle"] for o in occ if o["cycle"] > 0 and not o.get("partial")}),
             "elements": elements, "rows": rows,
             "ambiguous": sorted({r["element"] for r in rows if r["ambiguous"]})}
    _jsave(os.path.join(d, "final.json"), final)
    return {"dir": d, "status": "done", "rows": len(rows), "ambiguous": final["ambiguous"]}


def table_text(key: str) -> str:
    """Compact text table of a finished video for the Opus review (text only, few tokens)."""
    d = find_dir(key)
    f = _jload(os.path.join(d, "final.json"))
    lines = [f"# {f['video']['name']} | {f['duration']:.2f}s | cycles={f['n_cycles']}",
             "id | name | action_type | equipment | lane | va | hmh | nc | occurrences"]
    cnt = {}
    for r in f["rows"]:
        cnt[r["element"]] = cnt.get(r["element"], 0) + 1
    row_of = {r["element"]: r for r in f["rows"]}
    for e in f["elements"]:
        r = row_of.get(e["id"], {})
        lines.append(f"{e['id']} | {e['name']} | {e['action_type']} | {e['equipment']} | {e.get('lane', 'operator')} | "
                     f"{r.get('va', '')} | {r.get('hmh', '')} | {r.get('nc', '')} | {cnt.get(e['id'], 0)}")
    if f["ambiguous"]:
        lines.append("AMBIGUOUS: " + ", ".join(f["ambiguous"]))
    return "\n".join(lines)
