import openpyxl

from timestudy.excel import COL, HEADERS, export
from timestudy.template_excel import station_and_desc


def _final(name, rows):
    return {"video": {"name": name, "sha": "a" * 64, "fps_nominal": 30.0}, "duration": 100.0, "n_cycles": 1,
            "warnings": [], "rows": rows}


def _log(p):
    return openpyxl.load_workbook(p)["Chi tiết (log)"]


def _row(k, nc="Cyclic"):
    return {"cycle": 1, "partial": False, "element": f"E{k}", "name": f"Thao tác {k}", "start": k, "end": k + 1,
            "duration": 1.0, "va": "VA", "hmh": "Hand", "nc": nc, "lane": "operator", "ambiguous": False, "note": ""}


def test_blocks_separated_by_one_empty_row(tmp_path):
    p = tmp_path / "o.xlsx"
    export([_final("S1-1 a.mov", [_row(1), _row(2)]), _final("S2-1 b.mov", [_row(1, "NC")])], str(p))
    ws = _log(p)
    col_a = [ws.cell(r, 1).value for r in range(1, ws.max_row + 1)]
    # block1: title, header, 2 rows; empty; block2: title, header, 1 row
    assert str(col_a[0]).startswith("Video: S1-1")
    assert col_a[1] == "STT" and col_a[2] == 1 and col_a[3] == 2
    assert col_a[4] is None
    assert str(col_a[5]).startswith("Video: S2-1")
    assert [ws.cell(2, c).value for c in range(1, len(HEADERS) + 1)] == HEADERS


def test_allocation_formula(tmp_path):
    p = tmp_path / "o.xlsx"
    export([_final("S1-1 a.mov", [_row(1, "NC")])], str(p))
    ws = _log(p)
    f = ws.cell(3, COL["Phân bổ/sp (s)"]).value
    assert f == '=IF(AND(J3="NC",ISNUMBER(K3),K3>0),G3/K3,"")'


def test_station_parsing():
    assert station_and_desc("9. Packing Fan Head.mp4") == ("Station 9", "Packing Fan Head")
    assert station_and_desc("S6-1. Cover 2 Tube Heads.MOV") == ("S6-1", "Cover 2 Tube Heads")


def _r(el, cyc, s, e, nc="Cyclic", va="VA", hmh="Hand"):
    return {"cycle": cyc, "partial": False, "element": el, "name": "Thao tác " + el, "start": s, "end": e,
            "duration": round(e - s, 2), "va": va, "hmh": hmh, "nc": nc, "lane": "operator", "ambiguous": False,
            "note": ""}


def test_template_matrix_layout(tmp_path):
    # order A-B in cycle 1, B-A in cycle 2 (SPEC: order may change); cut occurrence at video start
    rows = [_r("E2", 0, 0.0, 2.0), _r("E1", 1, 2.0, 5.0), _r("E2", 1, 5.0, 7.0, hmh="HoM"),
            _r("E2", 2, 7.0, 9.5, hmh="HoM"), _r("E1", 2, 9.5, 12.0), _r("E3", 2, 12.0, 20.0, nc="NC", va="NVA")]
    big = [_r(f"E{k}", 1, 30 + k, 30.5 + k) for k in range(4, 18)]  # 14 more elements -> 17 rows > 12
    p = tmp_path / "t.xlsx"
    export([_final("9. Packing.mp4", rows), _final("10. Box.mp4", big)], str(p))
    ws = openpyxl.load_workbook(p).worksheets[0]
    assert ws["B2"].value == "Station 9" and ws["C2"].value == "Packing"
    assert ws["B4"].value == "Seq" and ws["F5"].value == 1 and ws["P5"].value == "NC"
    assert [ws[f"C{r}"].value for r in (6, 7, 8)] == ["Thao tác E1", "Thao tác E2", "Thao tác E3"]
    assert (ws["F6"].value, ws["G6"].value) == (3.0, 2.5)          # E1 cycle 1, 2
    assert (ws["F7"].value, ws["G7"].value) == (2.0, 2.5)          # E2 cycle 1, 2 (cut cycle-0 one not a column)
    assert ws["D7"].value == "Hand on Machine" and ws["E8"].value == "NVA" and ws["P8"].value == "Yes"
    assert ws["F2"].value == "=SUM(F6:F17)" and ws["H2"].value is None
    # 12 element rows (6..17), one spacer row 18, next block title at 19
    assert ws["B19"].value == "Station 10" and ws["B19"].value is not None and ws["B18"].value is None
    assert ws["B23"].value == 1 and ws["B36"].value == 14 and ws["C37"].value is None  # 14 rows > 12 minimum
