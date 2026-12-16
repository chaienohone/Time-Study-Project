import openpyxl

from timestudy.excel import COL, HEADERS, export


def _final(name, rows):
    return {"video": {"name": name, "sha": "a" * 64, "fps_nominal": 30.0}, "duration": 10.0, "n_cycles": 1,
            "warnings": [], "rows": rows}


def _row(k, nc="Cyclic"):
    return {"cycle": 1, "partial": False, "element": f"E{k}", "name": f"Thao tác {k}", "start": k, "end": k + 1,
            "duration": 1.0, "va": "VA", "hmh": "Hand", "nc": nc, "lane": "operator", "ambiguous": False, "note": ""}


def test_blocks_separated_by_one_empty_row(tmp_path):
    p = tmp_path / "o.xlsx"
    export([_final("S1-1 a.mov", [_row(1), _row(2)]), _final("S2-1 b.mov", [_row(1, "NC")])], str(p))
    ws = openpyxl.load_workbook(p).active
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
    ws = openpyxl.load_workbook(p).active
    f = ws.cell(3, COL["Phân bổ/sp (s)"]).value
    assert f == '=IF(AND(J3="NC",ISNUMBER(K3),K3>0),G3/K3,"")'
