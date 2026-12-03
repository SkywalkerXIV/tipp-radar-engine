import json
import pytest
from tippradar import backtest as B


def _t(mid, market, p, pm, odd, result, best=False, kind="info", sport="Fußball", league="Bundesliga", date="2026-11-26"):
    return {"mid": mid, "market": market, "p": p, "pm": pm, "odd": odd, "result": result,
            "best": best, "kind": kind, "sport": sport, "league": league, "date": date}


def test_load_ledger_adds_date(tmp_path):
    f = tmp_path / "2026-11-26.json"
    f.write_text(json.dumps({"version": 3, "data": {"date": "2026-11-26", "tips": [{"id": "x", "result": "win"}]}}))
    tips = B.load_ledger([str(f)])
    assert tips == [{"id": "x", "result": "win", "date": "2026-11-26"}]


def test_load_ledger_reads_plain_export(tmp_path):
    f = tmp_path / "2026-11-27.json"
    f.write_text(json.dumps({"date": "2026-11-27", "tips": [{"id": "y", "result": "loss"}]}))
    assert B.load_ledger([str(f)])[0]["date"] == "2026-11-27"


def test_select_one_per_match_takes_highest_market_chance():
    tips = [_t("a", "Sieg", 55, 54, 1.8, "win"), _t("a", "DC", 80, 79, 1.25, "win"), _t("b", "Sieg", 40, 41, 2.5, "loss")]
    sel = B.select_one_per_match(tips)
    assert {t["market"] for t in sel} == {"DC", "Sieg"}
    assert len(sel) == 2


def test_select_respects_min_chance_and_odds():
    tips = [_t("a", "Sieg", 55, 54, None, "win"), _t("b", "Sieg", 70, 68, 1.4, "loss")]
    assert [t["mid"] for t in B.select_one_per_match(tips, min_p=60, need_odds=True)] == ["b"]


def test_compare_reports_hit_and_roi_per_variant():
    tips = [_t("a", "x", 60, 60, 2.0, "win"), _t("b", "x", 60, 60, 2.0, "loss"), _t("c", "x", 30, 30, 4.0, "win")]
    res = B.compare(tips, {"alle": {}, "ab 50": {"min_p": 50}})
    assert res["alle"]["n"] == 3 and res["alle"]["roi"] == pytest.approx((1 - 1 + 3) / 3)
    assert res["ab 50"]["n"] == 2 and res["ab 50"]["hit"] == pytest.approx(0.5)


def test_segment_report_flags_clear_underperformance():
    tips = [_t(str(i), "x", 70, 70, 1.4, "loss" if i < 12 else "win", league="Liga A") for i in range(20)]
    tips += [_t("b" + str(i), "x", 50, 50, 2.0, "win" if i % 2 else "loss", league="Liga B") for i in range(20)]
    rep = B.segment_report(tips, "league")
    a = next(r for r in rep if r["key"] == "Liga A")
    b = next(r for r in rep if r["key"] == "Liga B")
    assert a["flag"] == "schlechter als erwartet"
    assert b["flag"] == ""
