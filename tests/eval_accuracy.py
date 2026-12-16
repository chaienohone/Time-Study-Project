"""T4: compare final boundaries with tests/ground_truth/*.json.  usage: python tests/eval_accuracy.py [--tol 0.05]"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tol = float(sys.argv[sys.argv.index("--tol") + 1]) if "--tol" in sys.argv else 0.05
tot = ok = 0
for g in sorted(glob.glob(os.path.join(ROOT, "tests", "ground_truth", "*.json"))):
    gt = json.load(open(g, encoding="utf-8"))
    fp = os.path.join(ROOT, "results", gt["video_sha16"], "final.json")
    if not os.path.exists(fp):
        print(f"{os.path.basename(g)}: chưa có final.json, bỏ qua")
        continue
    rows = json.load(open(fp, encoding="utf-8"))["rows"]
    bounds = sorted({r["start"] for r in rows} | {r["end"] for r in rows})
    for b in gt["boundaries"]:
        near = min(bounds, key=lambda x: abs(x - b["t"]))
        err = near - b["t"]
        tot += 1
        ok += abs(err) <= tol + 1e-9
        print(f"{os.path.basename(g)}  GT {b['t']:7.3f}  tool {near:7.3f}  lệch {err:+.3f}s  {'ĐẠT' if abs(err) <= tol + 1e-9 else 'KHÔNG'}  ({b['desc']})")
print(f"Tổng: {ok}/{tot} mốc lệch <= {tol}s")
