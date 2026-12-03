import math

import pytest

from tippradar import review as R
from tippradar.evaluate import log_loss


def _t(mid, market, p, pm, result, odd=2.0, date="2026-11-30", kind="info", best=None, **kw):
    t = {"id": f"{mid}|{market}", "mid": mid, "match": f"{mid} – x", "market": market, "p": p, "pm": pm,
         "result": result, "odd": odd, "date": date, "kind": kind, "kickoff": f"{date}T18:00:00Z",
         "sport": "Fußball", "league": "Bundesliga", "cat": "Sieg/Remis"}
    if best is not None:
        t["best"] = best
    t.update(kw)
    return t


def test_in_period_uses_ledger_date_and_excludes_until():
    tips = [_t("a", "x", 60, 60, "win", date="2026-11-29"), _t("b", "x", 60, 60, "win", date="2026-11-30"),
            _t("c", "x", 60, 60, "win", date="2026-12-07")]
    assert [t["mid"] for t in R.in_period(tips, "2026-11-30", "2026-12-07")] == ["b"]


def test_skill_compares_bot_and_market_log_loss():
    tips = [_t("a", "x", 70, 60, "win"), _t("b", "x", 30, 40, "loss")]
    s = R.skill(tips)
    exp_bot = (log_loss(0.7, True) + log_loss(0.3, False)) / 2
    exp_mkt = (log_loss(0.6, True) + log_loss(0.4, False)) / 2
    assert s["n"] == 2 and s["ll_bot"] == pytest.approx(exp_bot) and s["ll_market"] == pytest.approx(exp_mkt)
    assert s["diff"] == pytest.approx(exp_bot - exp_mkt) and s["diff"] < 0


def test_skill_ignores_unsettled_and_tips_without_market_chance():
    tips = [_t("a", "x", 70, 60, "win"), _t("b", "x", 70, None, "win"), _t("c", "x", 70, 60, None), _t("d", "x", 70, 60, "push")]
    assert R.skill(tips)["n"] == 1


def test_skill_standard_error_clusters_tips_of_one_match():
    # vier identische Tipps aus einem Spiel sind kein vierfacher Beleg
    one = [_t("a", m, 70, 60, "win") for m in "wxyz"] + [_t("b", "x", 70, 60, "loss")]
    spread = [_t(c, "x", 70, 60, "win") for c in "acde"] + [_t("b", "x", 70, 60, "loss")]
    assert R.skill(one)["se"] > R.skill(spread)["se"]


def test_skill_verdict_needs_clear_evidence():
    good = [_t(f"m{i}", "x", 70, 60, "win") for i in range(350)] + [_t(f"n{i}", "x", 70, 60, "loss") for i in range(150)]
    assert R.skill(good)["verdict"] == "hilft"
    assert R.skill(good[:3])["verdict"] == "nicht erkennbar"


def test_w_fit_finds_scale_that_minimizes_log_loss():
    # Bot weicht 10 Punkte vom Markt ab und liegt damit genau richtig: k = 1 schlägt k = 0
    tips = [_t(f"m{i}", "x", 70, 60, "win" if i % 10 < 7 else "loss") for i in range(200)]
    f = R.w_fit(tips, w_now=0.25)
    assert f["k_best"] == pytest.approx(1.0)
    assert f["ll"]["1.0"] < f["ll"]["0.0"]
    assert f["w_best"] == pytest.approx(0.25)
    assert f["suggest"] is False            # beste Stufe ist die jetzige


def test_w_fit_suggests_less_own_weight_when_market_was_right():
    tips = [_t(f"m{i}", "x", 70, 60, "win" if i % 10 < 6 else "loss") for i in range(600)]
    f = R.w_fit(tips, w_now=0.25)
    assert f["k_best"] == pytest.approx(0.0)
    assert f["suggest"] is True and f["w_suggest"] == pytest.approx(0.1)   # Untergrenze 0,1
    small = R.w_fit(tips[:40], w_now=0.25)
    assert small["suggest"] is False        # zu wenige Spiele


def test_misses_lists_lost_tips_by_chance_with_hint():
    tips = [_t("a", "x", 75, 74, "loss", pmClose=68), _t("b", "x", 66, 60, "loss", pmClose=61),
            _t("c", "x", 62, 62, "loss", pmClose=63), _t("d", "x", 90, 90, "win")]
    m = R.misses(tips)
    assert [x["mid"] for x in m] == ["a", "b", "c"]
    assert [x["type"] for x in m] == ["markt", "bot", "pech"]


def test_prices_compares_roi_at_tip_price_and_tipico():
    tips = [_t("a", "x", 60, 60, "win", odd=2.10, oddTipico=2.00), _t("b", "x", 60, 60, "loss", odd=2.10, oddTipico=2.00),
            _t("c", "x", 60, 60, "win", odd=1.90)]
    p = R.prices(tips)
    assert p["odd"]["n"] == 3 and p["odd"]["roi"] == pytest.approx((1.10 - 1 + 0.90) / 3)
    assert p["oddTipico"]["n"] == 2 and p["oddTipico"]["roi"] == pytest.approx(0.0)
    assert p["paired"]["n"] == 2 and p["paired"]["roi_odd"] == pytest.approx(0.05) and p["paired"]["roi_tipico"] == pytest.approx(0.0)


def test_clv_share_and_mean_points():
    tips = [_t("a", "x", 60, 60, "win", pmClose=63), _t("b", "x", 60, 60, "loss", pmClose=58), _t("c", "x", 60, 60, None, pmClose=62)]
    c = R.clv(tips)
    assert c["n"] == 3 and c["share"] == pytest.approx(2 / 3) and c["mean_pts"] == pytest.approx(1.0)


def test_checks_find_rule_and_data_problems():
    tips = [
        _t("a", "x", 60, 60, "win", kind="value", odd=None),            # Wett-Tipp ohne Quote
        _t("b", "x", 60, 60, "win", kind="value", odd=5.0),             # Quote außerhalb 1,40–4,00 und Vorteil > 12 %
        _t("c", "x", 60, None, "win"),                                   # ohne Markt-Chance
        _t("d", "x", 60, 60, "loss"),                                    # abgerechnet ohne Schlussquote
        _t("d", "x", 60, 60, "loss"),                                    # doppelte id
        _t("e", "x", 60, 60, None, best=True, date="2026-12-01"), _t("e", "y", 60, 60, None, best=True, date="2026-12-01"),  # zwei Haupt-Tipps
        _t("f", "x", 60, 60, None, date="2026-11-28"),                  # offen, Anstoß lange vorbei
    ]
    c = R.checks(tips, now="2026-12-01T12:00:00Z")
    assert c["value_ohne_quote"]["n"] == 1 and c["quote_ausserhalb"]["n"] == 1 and c["vorteil_ueber_12"]["n"] == 1
    assert c["ohne_pm"]["n"] == 1 and c["doppelte_ids"]["n"] == 1 and c["mehrere_haupt"]["n"] == 1
    assert c["offen_ueberfaellig"]["ids"] == ["f|x"]
    assert c["ohne_schlussquote"]["n"] >= 2


def test_weekly_review_bundles_week_and_total():
    tips = [_t("a", "x", 70, 60, "win", date="2026-11-24"), _t("b", "x", 65, 60, "loss", date="2026-12-01", best=True)]
    out = R.weekly_review(tips, "2026-11-30", "2026-12-07", now="2026-12-07T08:00:00Z")
    assert out["period"]["n"] == 1 and out["week"]["all"]["n"] == 1 and out["total"]["all"]["n"] == 2
    assert out["week"]["haupt"]["n"] == 1
    assert out["misses"][0]["mid"] == "b"
    assert set(out) >= {"skill", "w_fit", "clv", "segments", "prices", "checks"}
    assert math.isfinite(out["skill"]["total"]["ll_bot"])
