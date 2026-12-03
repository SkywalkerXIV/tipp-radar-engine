import math
import pytest
from tippradar import evaluate as E


def test_log_loss_and_brier_of_coin_flip():
    assert E.log_loss(0.5, True) == pytest.approx(math.log(2))
    assert E.brier(0.5, False) == pytest.approx(0.25)


def test_wilson_interval_30_of_50():
    lo, hi = E.wilson(30, 50)
    assert lo == pytest.approx(0.462, abs=0.002)
    assert hi == pytest.approx(0.724, abs=0.002)


def test_z_score_zero_when_hits_match_expectation():
    assert E.z_score(5, [0.5] * 10) == pytest.approx(0.0)


def test_needed_sample_for_plus_minus_5_points():
    assert E.needed_n(0.6, 0.05) == 369


def test_calibration_buckets_and_shrinkage():
    pairs = [(65, True)] * 30 + [(65, False)] * 30
    rows = E.calibration(pairs)
    r = next(x for x in rows if x["lo"] == 60)
    assert r["n"] == 60 and r["hit"] == pytest.approx(0.5)
    assert 0.5 / 0.65 < r["adj"] < 1.0        # zur 1 hin gezogen


def _tip(p, pm, odd, result, best=False, kind="info", pm_close=None, sport="Fußball"):
    return {"p": p, "pm": pm, "odd": odd, "result": result, "best": best, "kind": kind, "pmClose": pm_close, "sport": sport}


def test_summarize_tracks_and_roi():
    tips = [_tip(60, 58, 1.8, "win", best=True), _tip(60, 58, 1.8, "loss", best=True),
            _tip(40, 36, 2.9, "win", kind="value", pm_close=38), _tip(30, 30, None, "loss"), _tip(50, 50, 2.0, None)]
    s = E.summarize(tips)
    assert s["all"]["n"] == 4 and s["all"]["w"] == 2
    assert s["haupt"]["n"] == 2 and s["haupt"]["hit"] == pytest.approx(0.5)
    assert s["wett"]["roi"] == pytest.approx(1.9)
    assert s["all"]["roi"] == pytest.approx((0.8 - 1 + 1.9) / 3)
    assert s["wett"]["clv"] == pytest.approx(1.0)
    assert s["open"] == 1


def test_summarize_counts_haupt_tipps_marked_in_day_documents():
    tips = [{"id": "a|Sieg", "result": "win"}, {"id": "b|Sieg", "result": "loss", "best": True}, {"id": "c|Sieg", "result": "win"}]
    s = E.summarize(tips, best_ids={"a|Sieg"})
    assert s["haupt"]["n"] == 2 and s["haupt"]["w"] == 1


def test_clv_also_counts_open_tips_because_it_needs_no_result():
    tips = [{"result": None, "pm": 50, "pmClose": 55}, {"result": "loss", "pm": 50, "pmClose": 48}, {"result": "win", "pm": 50, "pmClose": 50}]
    a = E.summarize(tips)["all"]
    assert a["n_clv"] == 2 and a["clv"] == 0.5
