"""Fill the user's TimeStudy_Template.xlsx: one block per video (SPEC §8).

Template block (rows of the original file):
  2      title: B = station, C = description, F..O = cycle totals
  3      thin spacer
  4-5    headers: Seq | Description | Type | Category | Observed Time (OT) 1..10 | NC | NC Freq
  6..    one row per element (banded like rows 6/7), at least 12 rows
  then   exactly ONE thin spacer row before the next block (user: "mỗi khung cách nhau 1 row")
"""
from __future__ import annotations

import copy
import re
from collections import OrderedDict, defaultdict

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

COLS = [get_column_letter(c) for c in range(1, 19)]  # A..R
CYCLE_COLS = list("FGHIJKLMNO")                      # 10 observed cycles
MIN_ROWS = 12
TYPE_TXT = {"Hand": "Hand", "Machine": "Machine", "HoM": "Hand on Machine"}
F_INPUT = PatternFill("solid", fgColor="FFF2CC")


def _style(c):
    return {k: copy.copy(getattr(c, k)) for k in ("font", "border", "fill", "number_format", "alignment", "protection")}


def _apply(c, st):
    for k, v in st.items():
        setattr(c, k, copy.copy(v))


def station_and_desc(name: str) -> tuple[str, str]:
    base = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", name).strip()
    m = re.match(r"^([A-Za-z]*\d+(?:-\d+)?)[.\s_-]+(.*)$", base)
    if not m:
        return "", base
    st, desc = m.group(1), m.group(2).strip()
    return (f"Station {st}" if st.isdigit() else st), desc


def element_matrix(final: dict) -> tuple[list[dict], list[int], list[str]]:
    """-> (element rows with per-observed-cycle durations, observed cycle ids, notes).
    Columns = cycles with at least one occurrence not cut by the video start/end.
    Cut occurrences inside those cycles are kept but flagged (cut=True)."""
    dur = final["duration"]
    cut = lambda r: r["start"] <= 1e-3 or r["end"] >= dur - 1e-3
    full = [r for r in final["rows"] if not cut(r)]
    cycles = sorted({r["cycle"] for r in full})
    notes = []
    if len(cycles) > len(CYCLE_COLS):
        notes.append(f"Có {len(cycles)} chu kỳ, chỉ ghi {len(CYCLE_COLS)} chu kỳ đầu (đủ ở sheet 'Chi tiết')")
        cycles = cycles[:len(CYCLE_COLS)]
    col_of = {c: i for i, c in enumerate(cycles)}
    order = OrderedDict()
    # element order = sequence inside the first observed cycle (then anything seen later)
    for r in sorted(final["rows"], key=lambda r: (r["cycle"] not in col_of, col_of.get(r["cycle"], 0),
                                                  r["lane"] != "operator", r["start"])):
        order.setdefault(r["element"], r)
    times = defaultdict(lambda: [None] * len(CYCLE_COLS))
    flags = defaultdict(lambda: [False] * len(CYCLE_COLS))
    for r in final["rows"]:
        if r["cycle"] in col_of:
            k = col_of[r["cycle"]]
            v = times[r["element"]][k]
            times[r["element"]][k] = round((v or 0) + r["duration"], 2)  # repeated in one cycle -> summed
            flags[r["element"]][k] |= cut(r)
    out = []
    for eid, r in order.items():
        out.append({"id": eid, "name": r["name"], "type": TYPE_TXT[r["hmh"]], "cat": r["va"],
                    "nc": "Yes" if r["nc"] == "NC" else "No", "times": times[eid], "cut": flags[eid]})
    return out, cycles, notes


def fill_template(finals: list[dict], template: str):
    wb = load_workbook(template)
    ws = wb.worksheets[0]
    ws.title = "TimeStudy"
    proto = {r: {c: _style(ws[f"{c}{r}"]) for c in COLS} for r in (2, 3, 4, 5, 6, 7)}
    head_vals = {r: {c: ws[f"{c}{r}"].value for c in COLS} for r in (4, 5)}
    h = {r: ws.row_dimensions[r].height for r in (2, 3, 4, 5, 6)}
    # wipe the example blocks
    for m in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(m))
    ws.data_validations.dataValidation = []
    if ws.max_row >= 2:
        ws.delete_rows(2, ws.max_row)
    dv_type = DataValidation(type="list", formula1='"Hand,Machine,Hand on Machine"', allow_blank=True)
    dv_cat = DataValidation(type="list", formula1='"NVA,NNVA,VA"', allow_blank=True)
    dv_nc = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    for dv in (dv_type, dv_cat, dv_nc):
        ws.add_data_validation(dv)

    r0 = 2
    for f in finals:
        elems, cycles, notes = element_matrix(f)
        n = max(MIN_ROWS, len(elems))
        first, last = r0 + 4, r0 + 4 + n - 1
        # title row
        for c in COLS:
            _apply(ws[f"{c}{r0}"], proto[2][c])
        st, desc = station_and_desc(f["video"]["name"])
        ws[f"B{r0}"], ws[f"C{r0}"] = st, desc
        for k, c in enumerate(CYCLE_COLS):
            ws[f"{c}{r0}"] = f"=SUM({c}{first}:{c}{last})" if k < len(cycles) else None
        if notes or f.get("warnings"):
            ws[f"R{r0}"] = " | ".join(notes + f.get("warnings", []))
        ws.row_dimensions[r0].height = h[2]
        # spacer + headers
        for c in COLS:
            _apply(ws[f"{c}{r0 + 1}"], proto[3][c])
            for k in (0, 1):
                cell = ws[f"{c}{r0 + 2 + k}"]
                _apply(cell, proto[4 + k][c])
                cell.value = head_vals[4 + k][c]
        ws.row_dimensions[r0 + 1].height = h[3]
        ws.row_dimensions[r0 + 2].height = h[4]
        ws.row_dimensions[r0 + 3].height = h[5]
        for c in "BCDEQ":
            ws.merge_cells(f"{c}{r0 + 2}:{c}{r0 + 3}")
        ws.merge_cells(f"F{r0 + 2}:P{r0 + 2}")
        # element rows
        for i in range(n):
            rr = first + i
            src = proto[6 if i % 2 == 0 else 7]
            for c in COLS:
                _apply(ws[f"{c}{rr}"], src[c])
            ws.row_dimensions[rr].height = h[6]
            if i < len(elems):
                e = elems[i]
                ws[f"B{rr}"], ws[f"C{rr}"], ws[f"D{rr}"], ws[f"E{rr}"] = i + 1, e["name"], e["type"], e["cat"]
                for k, c in enumerate(CYCLE_COLS):
                    cell = ws[f"{c}{rr}"]
                    cell.value = e["times"][k]
                    cell.number_format = "0.00"
                    if e["cut"][k]:
                        cell.font = Font(name=cell.font.name, size=cell.font.size, italic=True, color="808080")
                        cell.comment = Comment("Bị cắt bởi đầu/cuối video: không phải thời gian đầy đủ", "time-study")
                ws[f"P{rr}"] = e["nc"]
                if e["nc"] == "Yes":
                    ws[f"Q{rr}"].fill = copy.copy(F_INPUT)  # user enters the frequency here
        dv_type.add(f"D{first}:D{last}")
        dv_cat.add(f"E{first}:E{last}")
        dv_nc.add(f"P{first}:P{last}")
        # exactly one thin spacer row, then next block
        ws.row_dimensions[last + 1].height = h[3]
        r0 = last + 2
    return wb
