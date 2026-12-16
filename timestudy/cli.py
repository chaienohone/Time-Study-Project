"""Command line used by the /time-study skill.

  python -m timestudy prep <folder|video> [--force]   -> stage P for every video, prints a JSON plan
  python -m timestudy fine <id>                       -> validates coarse.json, builds fine sheets
  python -m timestudy finalize <id>                   -> validates picks.json (+review.json), writes final.json
  python -m timestudy table <id>                      -> text table for the Opus review
  python -m timestudy export <folder|video> [--out X] -> Excel for all finished videos of the folder
  python -m timestudy status <folder|video>
  python -m timestudy doctor
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import warnings

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
warnings.filterwarnings("ignore")


def _out(d):
    print(json.dumps(d, ensure_ascii=False, indent=1))


def _videos(target):
    from .video import list_videos
    vids = list_videos(target)
    if not vids:
        raise SystemExit(f"Không có video trong {target}")
    return vids


class _QuietStderr:
    """MediaPipe/TFLite write many C++ log lines to fd 2; keep them out of Claude's context (tokens)."""
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        sys.stderr.flush()
        self.saved = os.dup(2)
        self.f = open(self.path, "ab")
        os.dup2(self.f.fileno(), 2)

    def __exit__(self, *exc):
        sys.stderr.flush()
        os.dup2(self.saved, 2)
        os.close(self.saved)
        self.f.close()


def cmd_prep(a):
    from .pipeline import prep, RESULTS
    os.makedirs(RESULTS, exist_ok=True)
    with _QuietStderr(os.path.join(RESULTS, "prep.log")):
        return _prep(a)


def _prep(a):
    from .pipeline import prep
    res = []
    for v in _videos(a.target):
        try:
            r = prep(v, force=a.force, log=lambda m: None)
            r["id"] = os.path.basename(r.pop("dir"))
            res.append(r)
        except Exception as e:  # one bad file must not stop the batch (SPEC §6)
            res.append({"name": os.path.basename(v), "status": "error", "error": str(e)})
    _out({"videos": res})


def _stage(fn, key):
    from .pipeline import StageError
    try:
        r = fn(key)
        r["id"] = os.path.basename(r.pop("dir"))
        _out(r)
        return 0
    except StageError as e:
        print(str(e), file=sys.stderr)
        return 2


def cmd_status(a):  # noqa: E302
    from .pipeline import status_of, cache_dir
    from .video import file_sha256
    res = []
    for v in _videos(a.target):
        d = cache_dir(file_sha256(v))
        res.append({"name": os.path.basename(v), "id": os.path.basename(d),
                    "status": status_of(d) if os.path.isdir(d) else "need_prep"})
    _out({"videos": res})


def cmd_export(a):
    from .pipeline import cache_dir, _jload
    from .video import file_sha256
    from .excel import export
    finals, missing = [], []
    for v in _videos(a.target):
        p = os.path.join(cache_dir(file_sha256(v)), "final.json")
        if os.path.exists(p):
            finals.append(_jload(p))
        else:
            missing.append(os.path.basename(v))
    if not finals:
        print("Chưa có video nào phân tích xong", file=sys.stderr)
        return 2
    out = a.out
    if not out:
        os.makedirs(os.path.join(os.getcwd(), "output"), exist_ok=True)
        out = os.path.join(os.getcwd(), "output", f"TimeStudy_{dt.datetime.now():%Y%m%d_%H%M}.xlsx")
    export(finals, out)
    _out({"excel": os.path.abspath(out), "videos": len(finals), "not_finished": missing})
    return 0


def cmd_doctor(a):
    ok = True
    for mod in ("cv2", "numpy", "openpyxl", "mediapipe"):
        try:
            __import__(mod)
            print(f"[OK] {mod}")
        except Exception as e:
            ok = False
            print(f"[THIẾU] {mod}: {e}")
    from .track import POSE_MODEL
    print(("[OK] " if os.path.exists(POSE_MODEL) else "[THIẾU] ") + POSE_MODEL)
    ok = ok and os.path.exists(POSE_MODEL)
    print(f"Python {sys.version.split()[0]}")
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="timestudy")
    sp = p.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("prep"); x.add_argument("target"); x.add_argument("--force", action="store_true")
    for n in ("fine", "finalize", "table"):
        sp.add_parser(n).add_argument("id")
    x = sp.add_parser("export"); x.add_argument("target"); x.add_argument("--out")
    sp.add_parser("status").add_argument("target")
    sp.add_parser("doctor")
    a = p.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    from . import pipeline
    if a.cmd == "prep":
        return cmd_prep(a) or 0
    if a.cmd == "fine":
        return _stage(pipeline.fine, a.id)
    if a.cmd == "finalize":
        return _stage(pipeline.finalize, a.id)
    if a.cmd == "table":
        print(pipeline.table_text(a.id))
        return 0
    if a.cmd == "export":
        return cmd_export(a)
    if a.cmd == "status":
        return cmd_status(a) or 0
    if a.cmd == "doctor":
        return cmd_doctor(a)
