"""Historischer Backtest auf vielen Saisons (Ergebnisse + Quoten).

Datenquelle der Wahl: Club-Football-Match-Data-2000-2025 (github.com/xgabora, MIT-Lizenz,
Ergebnisse und Quoten von Football-Data.co.uk, Elo von ClubElo). Spalten:
Division, MatchDate, HomeTeam, AwayTeam, HomeElo, AwayElo, FTHome, FTAway, FTResult,
OddHome/OddDraw/OddAway (bet365), MaxHome/MaxDraw/MaxAway (Bestpreis aus ~17 Anbietern),
Over25/Under25 (bet365), MaxOver25/MaxUnder25.

Faire Chance = bet365-Quoten ohne Marge (Potenz-Methode). Es wird nur mit Quoten gerechnet,
die es vor dem Spiel gab; Ergebnisse dienen allein der Abrechnung.
"""
import csv
import math

from .evaluate import wilson, z_score
from .odds import devig_power


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _odds(row, keys, names):
    vals = [_num(row.get(k)) for k in keys]
    if all(v is not None and v > 1 for v in vals):
        return dict(zip(names, vals))
    return None


def load_matches(path, since=None, until=None, divisions=None):
    """Spiele mit Ergebnis und bet365-1X2-Quoten; since/until als ISO-Datum (until exklusiv)."""
    divs = set(divisions) if divisions else None
    out = []
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            res = (row.get("FTResult") or "").strip()
            date = (row.get("MatchDate") or "").strip()
            if res not in ("H", "D", "A") or not date:
                continue
            if since and date < since or until and date >= until:
                continue
            if divs and row.get("Division") not in divs:
                continue
            odds = _odds(row, ("OddHome", "OddDraw", "OddAway"), ("h", "d", "a"))
            fh_, fa_ = _num(row.get("FTHome")), _num(row.get("FTAway"))
            if odds is None or fh_ is None or fa_ is None:
                continue
            out.append({
                "date": date, "div": row.get("Division"), "home": row.get("HomeTeam"), "away": row.get("AwayTeam"),
                "fh": int(fh_), "fa": int(fa_), "res": res, "odds": odds,
                "max": _odds(row, ("MaxHome", "MaxDraw", "MaxAway"), ("h", "d", "a")),
                "ou": _odds(row, ("Over25", "Under25"), ("over", "under")),
                "maxou": _odds(row, ("MaxOver25", "MaxUnder25"), ("over", "under")),
                "elo_h": _num(row.get("HomeElo")), "elo_a": _num(row.get("AwayElo")),
            })
    return out


def market_outcomes(m):
    """Faire Chance, Ergebnis und Quoten je Ausgang (h, d, a, over, under). Wird je Spiel zwischengespeichert."""
    if "_outs" in m:
        return m["_outs"]
    o = m["odds"]
    ph, pd, pa = devig_power([o["h"], o["d"], o["a"]])
    mx = m.get("max") or {}
    outs = {
        "h": {"pm": ph, "won": m["res"] == "H", "odd": o["h"], "max": mx.get("h")},
        "d": {"pm": pd, "won": m["res"] == "D", "odd": o["d"], "max": mx.get("d")},
        "a": {"pm": pa, "won": m["res"] == "A", "odd": o["a"], "max": mx.get("a")},
    }
    if m.get("ou"):
        po, pu = devig_power([m["ou"]["over"], m["ou"]["under"]])
        goals = m["fh"] + m["fa"]
        mo = m.get("maxou") or {}
        outs["over"] = {"pm": po, "won": goals > 2.5, "odd": m["ou"]["over"], "max": mo.get("over")}
        outs["under"] = {"pm": pu, "won": goals < 2.5, "odd": m["ou"]["under"], "max": mo.get("under")}
    m["_outs"] = outs
    return outs


def _stats(bets, price="odd"):
    n = len(bets)
    if not n:
        return {"n": 0, "w": 0, "hit": None, "exp": None, "z": 0.0, "roi": None, "roi_max": None, "ci": None}
    w = sum(1 for b in bets if b["won"])
    P = [b["pm"] for b in bets]

    def roi(key):
        B = [b for b in bets if b.get(key)]
        return sum((b[key] - 1) if b["won"] else -1 for b in B) / len(B) if B else None

    return {"n": n, "w": w, "hit": w / n, "exp": sum(P) / n, "z": z_score(w, P),
            "roi": roi(price), "roi_max": roi("max"), "ci": wilson(w, n)}


def band_calibration(matches, bands=((0, 30), (30, 45), (45, 58), (58, 66), (66, 75), (75, 101))):
    """Trifft der Markt, was er verspricht? Alle Einzel-Ausgänge nach fairer Chance gruppiert."""
    groups = {b: [] for b in bands}
    for m in matches:
        for o in market_outcomes(m).values():
            pc = o["pm"] * 100
            for lo, hi in bands:
                if lo <= pc < hi:
                    groups[(lo, hi)].append(o)
                    break
    return [{"lo": lo, "hi": hi, **_stats(groups[(lo, hi)])} for lo, hi in bands if groups[(lo, hi)]]


def haupt_rule(matches, lo=58, hi=101):
    """Haupt-Tipp-Regel: je Spiel der wahrscheinlichste Ausgang mit fairer Chance in [lo, hi) %."""
    bets = []
    for m in matches:
        cands = [o for o in market_outcomes(m).values() if lo <= o["pm"] * 100 < hi]
        if cands:
            bets.append(max(cands, key=lambda o: o["pm"]))
    return _stats(bets)


def value_rule(matches, min_edge=0.02, odds_min=1.4, odds_max=4.0):
    """Wett-Tipp-Regel: Bestpreis über dem fairen Preis (Preis-Vorteil = pm × Bestquote − 1 ≥ min_edge).

    Je Spiel höchstens eine Wette (größter Preis-Vorteil); Rendite zum Bestpreis.
    """
    bets = []
    for m in matches:
        cands = []
        for o in market_outcomes(m).values():
            q = o.get("max")
            if q and odds_min <= q <= odds_max and o["pm"] * q - 1 >= min_edge:
                cands.append({**o, "edge": o["pm"] * q - 1})
        if cands:
            bets.append(max(cands, key=lambda o: o["edge"]))
    st = _stats(bets, price="max")
    st["avg_edge"] = sum(b["edge"] for b in bets) / len(bets) if bets else None
    st["bets"] = bets
    return st


def _elo_bin(m, width=25, clip=600):
    d = max(-clip, min(clip, m["elo_h"] - m["elo_a"]))
    return int(round(d / width))


def elo_model_eval(matches, split_date, ws=(0.0, 0.1, 0.25, 0.5), prior=20):
    """Eigene Rechnung aus Elo gegen den Markt, ehrlich außerhalb der Stichprobe.

    Vor split_date: Häufigkeiten H/D/A je Elo-Differenz-Klasse (25 Punkte), zur Gesamtverteilung gezogen.
    Ab split_date: Bot = pm + w × (Elo − pm); Log-Loss (natürlicher Log) je w. Kleiner ist besser.
    """
    train = [m for m in matches if m["date"] < split_date and m.get("elo_h") and m.get("elo_a")]
    test = [m for m in matches if m["date"] >= split_date and m.get("elo_h") and m.get("elo_a")]
    tot = {"H": 1.0, "D": 1.0, "A": 1.0}
    bins = {}
    for m in train:
        tot[m["res"]] += 1
        b = bins.setdefault(_elo_bin(m), {"H": 0, "D": 0, "A": 0})
        b[m["res"]] += 1
    s = sum(tot.values())
    base = {k: v / s for k, v in tot.items()}

    def own(m):
        b = bins.get(_elo_bin(m), {"H": 0, "D": 0, "A": 0})
        n = sum(b.values())
        return {k: (b[k] + prior * base[k]) / (n + prior) for k in ("H", "D", "A")}

    out = {}
    for w in ws:
        ll = 0.0
        for m in test:
            o = market_outcomes(m)
            pm = {"H": o["h"]["pm"], "D": o["d"]["pm"], "A": o["a"]["pm"]}
            e = own(m)
            p = pm[m["res"]] + w * (e[m["res"]] - pm[m["res"]])
            ll -= math.log(min(0.999, max(0.001, p)))
        out[w] = {"logloss": ll / len(test) if test else None, "n": len(test)}
    return out
