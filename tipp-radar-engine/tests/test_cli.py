import json
import subprocess
import sys
import pytest


def run(cmd, payload):
    r = subprocess.run([sys.executable, "-m", "tippradar", cmd], input=json.dumps(payload), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def test_cli_match_returns_fair_market_and_mixed_model():
    out = run("match", {"odds": {"h": 1.80, "d": 3.70, "a": 4.60, "over25": 1.85, "under25": 2.00}, "own": {"h": 1.9, "a": 1.0}, "w": 0.25})
    m = out["market"]
    assert m["h"] + m["d"] + m["a"] == pytest.approx(1.0, abs=1e-6)
    assert out["bot"]["h"] > m["h"]            # eigene Rechnung sieht Heim stärker
    assert out["lamM"]["h"] > out["lamM"]["a"]
    assert ":" in out["bot"]["score"]


def test_cli_live_returns_value_from():
    out = run("live", {"lam": {"h": 1.6, "a": 1.0}, "minute": 60, "score": "0:1"})
    assert 0 < out["h"] < 1 and out["value_from"]["h"] > 1


def test_cli_kelly():
    out = run("kelly", {"p": 0.55, "odd": 2.0})
    assert out["kelly"] == pytest.approx(0.10) and out["stake_pct"] == pytest.approx(2.0)


def test_cli_summary_counts_haupt_tipps():
    tips = [{"result": "win", "best": True, "pm": 60}, {"result": "loss", "best": True, "pm": 60}, {"result": "win", "pm": 40}, {"result": None}]
    out = run("summary", {"tips": tips})
    assert out["haupt"]["n"] == 2 and out["all"]["n"] == 3 and out["open"] == 1


def test_cli_challenge_never_drops_below_floor():
    bets = [{"t": i, "p": 0.6, "odd": 2.0, "result": "loss", "cls": "V"} for i in range(30)]
    out = run("challenge", {"bets": bets})
    assert out["bank"] >= 0.5 and "log" not in out


def test_cli_unknown_command_fails_cleanly():
    r = subprocess.run([sys.executable, "-m", "tippradar", "gibtsnicht"], input="{}", capture_output=True, text=True)
    assert r.returncode == 2 and "match" in r.stderr


def test_cli_challenge_from_ledger_tips():
    tips = [{"id": "a|x", "mid": "a", "date": "2026-11-26", "kind": "value", "p": 60, "odd": 2.0,
             "kickoff": "2026-11-26T20:00:00Z", "market": "Heim Sieg", "sport": "Fußball", "result": "win"}]
    out = run("challenge", {"tips": tips, "start_at": "2026-11-26T00:00:00Z"})
    assert out["n"] == 1 and out["bank"] == pytest.approx(1.05)
