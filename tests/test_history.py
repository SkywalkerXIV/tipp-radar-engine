import json
import subprocess
import sys
import pytest
from tippradar import history as H

HEAD = ("Division,MatchDate,HomeTeam,AwayTeam,HomeElo,AwayElo,FTHome,FTAway,FTResult,"
        "OddHome,OddDraw,OddAway,MaxHome,MaxDraw,MaxAway,Over25,Under25,MaxOver25,MaxUnder25\n")


def _csv(tmp_path, rows):
    p = tmp_path / "m.csv"
    p.write_text(HEAD + "".join(",".join(str(x) for x in r) + "\n" for r in rows), encoding="utf-8")
    return str(p)


ROWS = [
    ["E0", "2020-01-01", "A", "B", 1800, 1600, 2, 1, "H", 1.5, 4.2, 6.5, 1.6, 4.5, 7.0, 1.8, 2.0, 1.9, 2.1],
    ["E0", "2021-01-01", "C", "D", 1600, 1700, 0, 0, "D", 2.9, 3.2, 2.5, 3.0, 3.4, 2.6, 2.1, 1.75, 2.2, 1.8],
    ["D1", "2021-02-01", "E", "F", 1500, 1500, 1, 3, "A", 2.4, 3.3, 3.0, 2.5, 3.5, 3.1, "", "", "", ""],
    ["D1", "2021-03-01", "G", "H", 1500, 1500, "", "", "", 2.4, 3.3, 3.0, "", "", "", "", "", "", ""],
]


def test_load_matches_skips_incomplete_rows_and_filters(tmp_path):
    p = _csv(tmp_path, ROWS)
    ms = H.load_matches(p)
    assert len(ms) == 3
    assert ms[0]["res"] == "H" and ms[0]["odds"] == {"h": 1.5, "d": 4.2, "a": 6.5} and ms[2]["ou"] is None
    assert [m["div"] for m in H.load_matches(p, divisions=["D1"])] == ["D1"]
    assert len(H.load_matches(p, since="2021-01-01")) == 2


def test_market_outcomes_are_fair_and_settled(tmp_path):
    m = H.load_matches(_csv(tmp_path, ROWS))[0]
    out = H.market_outcomes(m)
    assert out["h"]["pm"] + out["d"]["pm"] + out["a"]["pm"] == pytest.approx(1.0)
    assert out["h"]["won"] and not out["d"]["won"]
    assert out["over"]["won"] and not out["under"]["won"]
    assert out["h"]["odd"] == 1.5 and out["h"]["max"] == 1.6


def test_haupt_rule_picks_most_likely_outcome_in_range(tmp_path):
    ms = H.load_matches(_csv(tmp_path, ROWS))
    r = H.haupt_rule(ms, lo=58)
    # nur Spiel 1 hat einen Ausgang ≥ 58 % (Heimsieg bei 1,50)
    assert r["n"] == 1 and r["w"] == 1
    assert r["roi"] == pytest.approx(0.5) and r["roi_max"] == pytest.approx(0.6)


def test_value_rule_bets_only_when_best_price_beats_fair(tmp_path):
    ms = H.load_matches(_csv(tmp_path, ROWS))
    r = H.value_rule(ms, min_edge=0.02, odds_min=1.01, odds_max=10)
    for b in r["bets"]:
        assert b["pm"] * b["max"] - 1 >= 0.02
    assert r["n"] == len(r["bets"]) and r["n"] >= 1


def test_band_calibration_counts_each_outcome_once(tmp_path):
    ms = H.load_matches(_csv(tmp_path, ROWS))
    rows = H.band_calibration(ms)
    assert sum(r["n"] for r in rows) == 3 * 3 + 2 * 2   # 1X2 je Spiel, Über/Unter wo vorhanden


def test_elo_helps_when_market_knows_nothing():
    import random
    rnd = random.Random(1)
    ms = []
    for i in range(4000):
        d = rnd.choice([-300, 0, 300])
        ph = {-300: 0.15, 0: 0.45, 300: 0.75}[d]
        u = rnd.random()
        res = "H" if u < ph else ("D" if u < ph + 0.25 else "A")
        ms.append({"date": f"20{10 + i // 400:02d}-01-01", "res": res, "elo_h": 1500 + d, "elo_a": 1500,
                   "odds": {"h": 2.7, "d": 3.4, "a": 3.4}, "fh": 0, "fa": 0, "ou": None, "max": None, "maxou": None})
    ll = H.elo_model_eval(ms, split_date="2016-01-01", ws=(0.0, 0.5))
    assert ll[0.5]["logloss"] < ll[0.0]["logloss"]


def test_cli_history(tmp_path):
    p = _csv(tmp_path, ROWS)
    r = subprocess.run([sys.executable, "-m", "tippradar", "history"], input=json.dumps({"path": p}),
                       capture_output=True, text=True, check=True)
    out = json.loads(r.stdout)
    assert out["n_matches"] == 3 and "haupt" in out and "value" in out and "bands" in out
