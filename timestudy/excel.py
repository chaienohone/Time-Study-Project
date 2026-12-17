"""Excel export: one block (khung) per video, blocks separated by exactly one empty row (SPEC §8)."""
from __future__ import annotations

import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config",
                             "TimeStudy_Template.xlsx")

HEADERS = ["STT", "Chu kỳ", "Mã TT", "Thao tác", "Bắt đầu (s)", "Kết thúc (s)", "Thời gian (s)",
           "VA/NNVA/NVA", "Hand/Machine/HoM", "Cyclic/NC", "Frequency (1/N sp)", "Phân bổ/sp (s)", "Ghi chú"]
WIDTHS = [6, 8, 8, 44, 12, 12, 13, 13, 17, 11, 17, 14, 30]
COL = {h: i + 1 for i, h in enumerate(HEADERS)}

THIN = Side(style="thin", color="999999")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
F_TITLE = PatternFill("solid", fgColor="1F4E78")
F_HEAD = PatternFill("solid", fgColor="D9E1F2")
F_INPUT = PatternFill("solid", fgColor="FFF2CC")
F_VA = {"VA": PatternFill("solid", fgColor="C6EFCE"), "NNVA": PatternFill("solid", fgColor="FFEB9C"),
        "NVA": PatternFill("solid", fgColor="FFC7CE")}


def station_of(name: str) -> str:
    m = re.match(r"\s*([A-Za-z]*\d+(?:-\d+)?)", name)
    return m.group(1) if m else ""


def write_block(ws, r0: int, final: dict) -> int:
    """Write one video block starting at row r0. Returns the next free row."""
    v = final["video"]
    ws.cell(r0, 1, f"Video: {v['name']}").font = Font(bold=True, color="FFFFFF")
    ws.cell(r0, 5, f"Trạm: {station_of(v['name'])}").font = Font(bold=True, color="FFFFFF")
    ws.cell(r0, 7, f"Thời lượng: {final['duration']:.2f}s").font = Font(color="FFFFFF")
    ws.cell(r0, 9, f"Số chu kỳ đủ: {final['n_cycles']}").font = Font(color="FFFFFF")
    ws.cell(r0, 11, f"fps: {v['fps_nominal']}").font = Font(color="FFFFFF")
    ws.cell(r0, 13, f"ID: {v['sha'][:16]}").font = Font(color="FFFFFF")
    for c in range(1, len(HEADERS) + 1):
        ws.cell(r0, c).fill = F_TITLE
    r = r0 + 1
    if final.get("warnings"):
        ws.cell(r, 1, "Cảnh báo: " + " | ".join(final["warnings"])).font = Font(color="C00000", italic=True)
        r += 1
    for c, h in enumerate(HEADERS, 1):
        x = ws.cell(r, c, h)
        x.font, x.fill, x.border = Font(bold=True), F_HEAD, BORDER
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    r += 1
    for k, row in enumerate(final["rows"], 1):
        note = row.get("note", "")
        if row["partial"] or row["cycle"] == 0:
            note = ("Chu kỳ không đủ" + (f"; {note}" if note else ""))
        if row["lane"] == "machine":
            note = ("Máy chạy song song" + (f"; {note}" if note else ""))
        vals = [k, row["cycle"], row["element"], row["name"], row["start"], row["end"], row["duration"],
                row["va"], row["hmh"], row["nc"], None, None, note]
        for c, val in enumerate(vals, 1):
            x = ws.cell(r, c, val)
            x.border = BORDER
        for h in ("Bắt đầu (s)", "Kết thúc (s)"):
            ws.cell(r, COL[h]).number_format = "0.000"
        ws.cell(r, COL["Thời gian (s)"]).number_format = "0.00"
        ws.cell(r, COL["VA/NNVA/NVA"]).fill = F_VA[row["va"]]
        g = get_column_letter(COL["Thời gian (s)"])
        j = get_column_letter(COL["Cyclic/NC"])
        kk = get_column_letter(COL["Frequency (1/N sp)"])
        if row["nc"] == "NC":
            ws.cell(r, COL["Frequency (1/N sp)"]).fill = F_INPUT
        ws.cell(r, COL["Phân bổ/sp (s)"], f'=IF(AND({j}{r}="NC",ISNUMBER({kk}{r}),{kk}{r}>0),{g}{r}/{kk}{r},"")')
        ws.cell(r, COL["Phân bổ/sp (s)"]).number_format = "0.000"
        r += 1
    return r + 1  # exactly one empty row between blocks


def write_log_sheet(ws, finals: list[dict]) -> None:
    for i, w in enumerate(WIDTHS, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    r = 1
    for f in finals:
        r = write_block(ws, r, f)


def _sort_key(f):
    """Natural order by station number in the file name (9 before 10)."""
    nums = re.findall(r"\d+", f["video"]["name"])
    return ([int(x) for x in nums[:2]], f["video"]["name"])


def export(finals: list[dict], out_path: str, template: str | None = TEMPLATE_PATH) -> str:
    """Sheet 1 = user's template (one block per video), sheet 2 = detailed log with start/end timestamps."""
    finals = sorted(finals, key=_sort_key)
    if template and os.path.exists(template):
        from .template_excel import fill_template
        wb = fill_template(finals, template)
        write_log_sheet(wb.create_sheet("Chi tiết (log)"), finals)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "TimeStudy"
        write_log_sheet(ws, finals)
    wb.properties.creator = "time-study skill"
    wb.save(out_path)
    return out_path
