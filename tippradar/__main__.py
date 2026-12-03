"""Kommandozeile für die Bots: JSON auf stdin, JSON auf stdout.

    echo '{"odds":{"h":1.8,"d":3.7,"a":4.6}}' | python -m tippradar match

Befehle: match, live, kelly, summary, challenge, backtest, history, odds, review
"""
import json
import sys

from . import backtest, books, evaluate, goals, history, live, odds, review, staking

DEFAULT_VARIANTS = {
    "alle Spiele": {},
    "Treffer-Spur ab 58 %": {"min_p": 58},
    "ab 58 % mit Quote": {"min_p": 58, "need_odds": True},
    "ab 65 % mit Quote": {"min_p": 65, "need_odds": True},
    "Preis ≥ −3 %": {"min_p": 58, "min_edge": -0.03},
    "nur Haupt-Tipps": {"best_only": True},
}


def _mix(m_market, m_own, w):
    out = {}
    for k, v in m_market.items():
        if isinstance(v, dict):
            out[k] = {L: v[L] + w * (m_own[k][L] - v[L]) for L in v}
        elif isinstance(v, (int, float)):
            out[k] = v + w * (m_own[k] - v)
    return out


def cmd_match(a):
    o = a["odds"]
    h, d, aw = odds.devig_power([o["h"], o["d"], o["a"]])
    over = None
    if o.get("over25") and o.get("under25"):
        over = odds.devig_power([o["over25"], o["under25"]])[0]
    lh, la = goals.fit_lambdas(h, d, aw, over)
    mm = goals.markets(goals.dc_matrix(lh, la))
    w = a.get("w", 0.25)
    own = a.get("own")
    if own:
        mo = goals.markets(goals.dc_matrix(own["h"], own["a"]))
        bot = _mix(mm, mo, w)
        bot["score"] = goals.markets(goals.dc_matrix(lh + w * (own["h"] - lh), la + w * (own["a"] - la)))["score"]
    else:
        bot = dict(mm)
    edge = {k: odds.price_edge(p, o[k]) for k, p in (("h", h), ("d", d), ("a", aw))}
    return {
        "market": {"h": h, "d": d, "a": aw, "over25": over, "margin": odds.overround([o["h"], o["d"], o["a"]])},
        "lamM": {"h": lh, "a": la},
        "bot": bot,
        "price_edge": edge,
        "value_from": {k: live.value_from(bot[k]) for k in ("h", "d", "a")},
    }


def cmd_live(a):
    sh, sa = (int(x) for x in str(a.get("score", "0:0")).split(":"))
    red = a.get("red") or {}
    st = live.live_state(a["lam"]["h"], a["lam"]["a"], a["minute"], sh, sa,
                         red.get("h", 0), red.get("a", 0), a.get("press"))
    st["value_from"] = {k: live.value_from(st[k]) for k in ("h", "d", "a") if st[k] > 0}
    return st


def cmd_kelly(a):
    return {"kelly": staking.kelly(a["p"], a["odd"]),
            "stake_pct": staking.stake_pct(a["p"], a["odd"], a.get("fraction", 0.25), a.get("cap_pct", 2.0))}


def cmd_summary(a):
    return evaluate.summarize(a["tips"], set(a.get("best_ids") or []))


def cmd_challenge(a):
    bets = a.get("bets")
    if bets is None:
        bets = staking.challenge_bets(a["tips"], a["start_at"], a.get("pauses") or [],
                                      set(a.get("best_ids") or []), a.get("min_edge", 0.02))
    res = staking.simulate_challenge(bets, **{k: a[k] for k in ("start", "floor_share", "cap", "fractions", "now") if k in a})
    if not a.get("log"):
        res.pop("log")
    return res


def cmd_backtest(a):
    tips = a.get("tips") or backtest.load_ledger(a["paths"])
    variants = a.get("variants") or DEFAULT_VARIANTS
    return {
        "variants": backtest.compare(tips, variants),
        "segments": {k: backtest.segment_report(tips, k) for k in a.get("segments", ["sport", "league", "cat"])},
    }


HAUPT_RANGES = [(58, 101), (58, 66), (62, 101), (66, 75), (75, 101), (66, 101)]
VALUE_EDGES = [0.0, 0.02, 0.04, 0.06, 0.08]


def cmd_history(a):
    ms = history.load_matches(a["path"], a.get("since"), a.get("until"), a.get("divisions"))
    out = {"n_matches": len(ms), "from": ms[0]["date"] if ms else None, "to": ms[-1]["date"] if ms else None,
           "bands": history.band_calibration(ms),
           "haupt": [{"lo": lo, "hi": hi, **history.haupt_rule(ms, lo, hi)} for lo, hi in a.get("haupt_ranges", HAUPT_RANGES)],
           "value": []}
    for e in a.get("value_edges", VALUE_EDGES):
        v = history.value_rule(ms, e, a.get("odds_min", 1.4), a.get("odds_max", 4.0))
        v.pop("bets")
        out["value"].append({"min_edge": e, **v})
    if a.get("elo_split"):
        out["elo"] = {str(w): r for w, r in history.elo_model_eval(ms, a["elo_split"]).items()}
    return out


def cmd_odds(a):
    kw = {k: a[k] for k in ("user_book", "ref", "min_books", "min_edge") if k in a}
    if "markets" in a:
        return {"markets": {name: books.compare_books(bk, **kw) for name, bk in a["markets"].items()}}
    return books.compare_books(a["books"], **kw)


def cmd_review(a):
    tips = a.get("tips") or backtest.load_ledger(a["paths"])
    return review.weekly_review(tips, a["since"], a.get("until"), a.get("best_ids"), a.get("w", 0.25), a.get("now"),
                                a.get("odds_min", 1.4), a.get("odds_max", 4.0))


COMMANDS = {"match": cmd_match, "live": cmd_live, "kelly": cmd_kelly,
            "summary": cmd_summary, "challenge": cmd_challenge, "backtest": cmd_backtest,
            "history": cmd_history, "odds": cmd_odds,
            "review": cmd_review}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in COMMANDS:
        print("Befehl fehlt oder unbekannt. Möglich: " + ", ".join(COMMANDS), file=sys.stderr)
        return 2
    raw = sys.stdin.read().strip()
    out = COMMANDS[argv[0]](json.loads(raw) if raw else {})
    json.dump(out, sys.stdout, ensure_ascii=False, default=lambda x: list(x) if isinstance(x, tuple) else str(x))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
