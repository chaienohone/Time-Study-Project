"""Deterministic classification + row building (SPEC §5)."""
from __future__ import annotations

from collections import defaultdict

from .schema import load_rules


def r2(x: float) -> float:
    return float(f"{x + 1e-9:.2f}") if x >= 0 else float(f"{x - 1e-9:.2f}")


def duration(start: float, end: float) -> float:
    """SPEC §5.1: Duration = End − Start, 2 decimals (computed on exact frame times)."""
    return r2(end - start)


def va_class(action_type: str, rules: dict | None = None) -> tuple[str, bool]:
    rules = rules or load_rules()
    a = rules["action_type"].get(action_type, rules["action_type"]["other"])
    return a["value"], bool(a.get("ambiguous"))


def hmh_class(equipment: str, lane: str, rules: dict | None = None, action_type: str | None = None) -> str:
    rules = rules or load_rules()
    wom = rules["hmh"].get("wait_on_machine", {})
    if action_type == "wait" and lane == "operator" and equipment in wom and equipment != "_doc":
        return wom[equipment]  # người chờ máy chạy, không chạm máy
    return rules["hmh"][lane][equipment]


def nc_flags(elements: list[dict], occurrences: list[dict], threshold: float) -> dict[str, bool]:
    """Element is NC if it appears in < threshold of complete cycles, or the AI hinted NC (replenish, change tray...)."""
    complete = sorted({o["cycle"] for o in occurrences if o["cycle"] > 0 and not o.get("partial")})
    seen = defaultdict(set)
    for o in occurrences:
        if o["cycle"] in complete:
            seen[o["element"]].add(o["cycle"])
    out = {}
    for e in elements:
        hint = bool(e.get("nc_hint"))
        if len(complete) >= 2:
            ratio = len(seen[e["id"]]) / len(complete)
            out[e["id"]] = hint or ratio < threshold
        else:
            out[e["id"]] = hint
    return out


def build_rows(elements: list[dict], occurrences: list[dict], rules: dict | None = None) -> list[dict]:
    """occurrences must already carry exact 'start'/'end' seconds (refined). Sorted by start, lane."""
    rules = rules or load_rules()
    cat = {e["id"]: e for e in elements}
    nc = nc_flags(elements, occurrences, rules["nc_threshold"])
    rows = []
    for o in sorted(occurrences, key=lambda o: (o["start"], cat[o["element"]].get("lane", "operator") != "operator",
                                                 o["element"])):
        e = cat[o["element"]]
        lane = e.get("lane", "operator")
        va, amb = va_class(e["action_type"], rules)
        rows.append({
            "cycle": o["cycle"],
            "partial": bool(o.get("partial")),
            "element": e["id"],
            "name": e["name"],
            "start": round(o["start"], 3),
            "end": round(o["end"], 3),
            "duration": duration(o["start"], o["end"]),
            "va": va,
            "hmh": hmh_class(e["equipment"], lane, rules, e.get("action_type")),
            "nc": "NC" if nc[e["id"]] else "Cyclic",
            "lane": lane,
            "ambiguous": amb,
            "note": o.get("note", ""),
        })
    return rows
