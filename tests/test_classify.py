from timestudy.classify import build_rows, duration, hmh_class, nc_flags, va_class


def test_duration_example_spec_5_1():
    # SPEC §5.1: frame 312 (10.400 s) -> frame 401 (13.367 s) = 2.97 s
    assert duration(10.400, 13.367) == 2.97


def test_va_mapping():
    assert va_class("fasten") == ("VA", False)
    assert va_class("apply") == ("VA", False)
    assert va_class("get") == ("NNVA", False)
    assert va_class("inspect") == ("NNVA", False)
    assert va_class("walk") == ("NVA", False)
    assert va_class("wait") == ("NVA", False)
    assert va_class("other") == ("NNVA", True)


def test_hmh_mapping():
    assert hmh_class("none", "operator") == "Hand"
    assert hmh_class("hand_tool", "operator") == "Hand"
    assert hmh_class("power_tool", "operator") == "HoM"
    assert hmh_class("machine", "operator") == "HoM"
    assert hmh_class("machine", "machine") == "Machine"
    assert hmh_class("machine", "operator", action_type="wait") == "Machine"
    assert hmh_class("none", "operator", action_type="wait") == "Hand"


def _occ(el, cyc, s, e, partial=False):
    return {"element": el, "cycle": cyc, "start": s, "end": e, "partial": partial}


def test_nc_below_half_of_complete_cycles():
    els = [{"id": "E1"}, {"id": "E2"}, {"id": "E3", "nc_hint": True}]
    occ = [_occ("E1", c, c * 10, c * 10 + 5) for c in (1, 2, 3, 4)] + [_occ("E2", 2, 26, 30), _occ("E3", 1, 6, 7)]
    f = nc_flags(els, occ, 0.5)
    assert f == {"E1": False, "E2": True, "E3": True}  # E2 in 1/4 cycles < 50 %; E3 hinted


def test_nc_partial_cycles_ignored():
    els = [{"id": "E1"}, {"id": "E2"}]
    occ = [_occ("E1", 1, 0, 1), _occ("E1", 2, 1, 2), _occ("E2", 3, 2, 3, partial=True)]
    assert nc_flags(els, occ, 0.5) == {"E1": False, "E2": True}


def test_build_rows_sorted_and_classified():
    els = [{"id": "E1", "name": "Lấy vít", "action_type": "get", "equipment": "none"},
           {"id": "E2", "name": "Bắt vít", "action_type": "fasten", "equipment": "power_tool"}]
    occ = [_occ("E2", 1, 1.5, 3.0), _occ("E1", 1, 0.0, 1.5)]
    rows = build_rows(els, occ)
    assert [r["element"] for r in rows] == ["E1", "E2"]
    assert rows[1]["va"] == "VA" and rows[1]["hmh"] == "HoM" and rows[1]["duration"] == 1.5
