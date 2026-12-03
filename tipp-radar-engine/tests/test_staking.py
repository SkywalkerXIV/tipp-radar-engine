import pytest
from tippradar import staking as S


def test_kelly_textbook_example():
    assert S.kelly(0.55, 2.0) == pytest.approx(0.10)


def test_kelly_without_edge_is_zero():
    assert S.kelly(0.45, 2.0) == 0.0


def test_stake_pct_quarter_kelly_capped():
    assert S.stake_pct(0.55, 2.0) == pytest.approx(2.0)        # 0,25 × 10 % = 2,5 % → Deckel 2 %
    assert S.stake_pct(0.52, 2.0) == pytest.approx(1.0)        # 0,25 × 4 % = 1 %


def _bet(k, p, odd, won, cls="V"):
    return {"t": k, "p": p, "odd": odd, "result": "win" if won else "loss", "cls": cls}


def test_challenge_never_falls_below_floor():
    bets = [_bet(i, 0.6, 2.0, False) for i in range(50)]
    r = S.simulate_challenge(bets)
    assert r["bank"] >= 0.5 - 1e-9
    assert r["low"] >= 0.5 - 1e-9


def test_challenge_grows_with_winning_value_bets():
    bets = [_bet(i, 0.6, 2.0, True) for i in range(10)]
    r = S.simulate_challenge(bets)
    assert r["bank"] > 1.0
    assert r["floor"] == pytest.approx(0.5 * r["peak"])


def test_challenge_first_stake_is_half_kelly_of_risk_capital():
    # f = (0,6·2−1)/(2−1) = 0,2; Risikokapital 1 − 0,5 = 0,5; ½ Kelly → 0,05 €
    r = S.simulate_challenge([_bet(0, 0.6, 2.0, True)])
    assert r["log"][0]["stake"] == pytest.approx(0.05)
    assert r["bank"] == pytest.approx(1.05)


def test_challenge_skips_bets_without_edge():
    r = S.simulate_challenge([_bet(0, 0.4, 2.0, True)])
    assert r["n"] == 0 and r["bank"] == pytest.approx(1.0)


def test_overlapping_bets_share_the_risk_capital_like_the_app():
    # Zwei Spiele gleichzeitig: der zweite Einsatz wird berechnet, während der erste noch offen ist.
    bets = [{"t": 0, "end": 10, "p": 0.6, "odd": 2.0, "result": "loss", "cls": "V"},
            {"t": 0, "end": 10, "p": 0.6, "odd": 2.0, "result": "loss", "cls": "V"}]
    r = S.simulate_challenge(bets)
    assert r["bank"] == pytest.approx(0.90)


def test_push_returns_the_stake_and_does_not_count():
    r = S.simulate_challenge([{"t": 0, "p": 0.6, "odd": 2.0, "result": "push", "cls": "V"}])
    assert r["bank"] == pytest.approx(1.0) and r["n"] == 0


def test_unsettled_bet_stays_open_and_future_bet_is_only_planned():
    bets = [{"t": 0, "end": 5, "p": 0.6, "odd": 2.0, "result": None, "cls": "V"},
            {"t": 100, "end": 105, "p": 0.6, "odd": 2.0, "result": None, "cls": "V"}]
    r = S.simulate_challenge(bets, now=50)
    assert r["bank"] == pytest.approx(1.0) and r["cash"] == pytest.approx(0.95)
    assert len(r["open"]) == 1 and len(r["plan"]) == 1


def _tip(mid, kind="value", p=60, odd=2.0, ko="2026-11-26T20:00:00Z", **kw):
    return {"id": mid + "|x" + kind, "mid": mid, "date": "2026-11-26", "kind": kind, "p": p, "odd": odd,
            "kickoff": ko, "market": "Heim Sieg", "sport": "Fußball", "result": "win", **kw}


def test_challenge_bets_pick_one_bet_per_game_value_first():
    tips = [_tip("a", "info", best=True, p=70, odd=1.6), _tip("a", "value", p=55, odd=2.0)]
    B = S.challenge_bets(tips, "2026-11-26T00:00:00Z")
    assert len(B) == 1 and B[0]["cls"] == "V"
    assert B[0]["end"] - B[0]["t"] == 125 * 60000


def test_challenge_bets_skip_kombi_late_entries_pauses_and_small_edges():
    tips = [_tip("k", market="Sieg & Über 2,5", cat="Kombi"),
            _tip("late", addedAt="2026-11-26T20:30:00Z"),
            _tip("pause", ko="2026-11-26T15:00:00Z"),
            _tip("thin", p=50, odd=2.02),
            _tip("early", ko="2026-11-25T20:00:00Z"),
            _tip("ok")]
    B = S.challenge_bets(tips, "2026-11-26T00:00:00Z",
                         pauses=[{"from": "2026-11-26T14:00:00Z", "to": "2026-11-26T16:00:00Z"}])
    assert [b["mid"] for b in B] == ["ok"]
