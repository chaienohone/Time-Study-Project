"""Validation of the JSON files written by the subagents. Returns a list of human-readable errors (empty = OK)."""
from __future__ import annotations

import json
import os

RULES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "rules.json")


def load_rules() -> dict:
    with open(RULES_PATH, encoding="utf-8") as f:
        return json.load(f)


EQUIPMENT = {"none", "hand_tool", "power_tool", "machine"}
LANES = {"operator", "machine"}


def validate_coarse(d: dict, duration: float) -> list[str]:
    rules = load_rules()
    errs = []
    cat = d.get("elements")
    occ = d.get("occurrences")
    if not isinstance(cat, list) or not cat:
        return ["'elements' phải là danh sách không rỗng"]
    if not isinstance(occ, list) or not occ:
        return ["'occurrences' phải là danh sách không rỗng"]
    ids = set()
    for e in cat:
        eid = e.get("id")
        if not eid or eid in ids:
            errs.append(f"element id trống hoặc trùng: {eid}")
        ids.add(eid)
        if not str(e.get("name", "")).strip():
            errs.append(f"{eid}: thiếu name (tiếng Việt)")
        if e.get("action_type") not in rules["action_type"]:
            errs.append(f"{eid}: action_type '{e.get('action_type')}' không hợp lệ; chọn trong {sorted(rules['action_type'])}")
        if e.get("equipment") not in EQUIPMENT:
            errs.append(f"{eid}: equipment phải thuộc {sorted(EQUIPMENT)}")
        if e.get("lane", "operator") not in LANES:
            errs.append(f"{eid}: lane phải thuộc {sorted(LANES)}")
    for k, o in enumerate(occ):
        tag = f"occurrences[{k}]"
        if o.get("element") not in ids:
            errs.append(f"{tag}: element '{o.get('element')}' không có trong elements")
        try:
            s, e = float(o["start"]), float(o["end"])
        except (KeyError, TypeError, ValueError):
            errs.append(f"{tag}: start/end phải là số giây")
            continue
        if not (0 <= s < e <= duration + 0.6):
            errs.append(f"{tag}: cần 0 <= start < end <= {duration:.2f} (đang {s}..{e})")
        if not isinstance(o.get("cycle"), int):
            errs.append(f"{tag}: cycle phải là số nguyên (0 = đoạn trước chu kỳ đầu)")
    # operator lane must not overlap itself
    lane = {e["id"]: e.get("lane", "operator") for e in cat if e.get("id")}
    ops = sorted([(float(o["start"]), float(o["end"])) for o in occ
                  if lane.get(o.get("element")) == "operator" and _num(o)], key=lambda x: x[0])
    for (s1, e1), (s2, e2) in zip(ops, ops[1:]):
        if s2 < e1 - 0.3:
            errs.append(f"thao tác của người chồng lấn: {s1}-{e1} và {s2}-{e2}")
    return errs


def _num(o) -> bool:
    try:
        float(o["start"]); float(o["end"])
        return True
    except (KeyError, TypeError, ValueError):
        return False


def validate_picks(d: dict, index: dict) -> list[str]:
    errs = []
    picks = d.get("picks")
    if not isinstance(picks, dict):
        return ["'picks' phải là object {Bxx: mark}"]
    for b in index["boundaries"]:
        m = picks.get(b["id"])
        if m is None:
            errs.append(f"thiếu lựa chọn cho {b['id']}")
        elif m != "?" and m not in b["marks"]:
            errs.append(f"{b['id']}: '{m}' không thuộc {b['marks']}")
    return errs


def validate_review(d: dict, final: dict) -> list[str]:
    rules = load_rules()
    errs = []
    ids = {e["id"] for e in final["elements"]}
    for eid, ch in (d.get("elements") or {}).items():
        if eid not in ids:
            errs.append(f"review: không có element {eid}")
            continue
        if "action_type" in ch and ch["action_type"] not in rules["action_type"]:
            errs.append(f"review {eid}: action_type không hợp lệ")
        if "equipment" in ch and ch["equipment"] not in EQUIPMENT:
            errs.append(f"review {eid}: equipment không hợp lệ")
    return errs
