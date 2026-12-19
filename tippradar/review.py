"""Wochen-Reflexion: Was lief, wo lag der Bot daneben, hilft die eigene Rechnung, wo hakt der Prozess?

Alle Zahlen kommen aus dem Protokoll (ledger). Chancen p, pm und pmClose stehen dort in Prozent.
Mehrere Tipps eines Spiels hängen zusammen; Standardfehler werden deshalb je Spiel gebündelt
(Cluster nach mid), damit vier Tipps aus einem Spiel nicht als vierfacher Beleg zählen.
"""
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from .backtest import segment_report
from .evaluate import _num, log_loss, summarize

SETTLED = ("win", "loss")
K_GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0)


def _date(t):
    return t.get("date") or str(t.get("kickoff") or "")[:10]


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def in_period(tips, since, until=None):
    """Tipps mit Protokoll-Datum in [since, until)."""
    return [t for t in tips if _date(t) >= since and (until is None or _date(t) < until)]


def _pairs(tips):
    """Abgerechnete Tipps mit Bot- und Markt-Chance (0–1)."""
    out = []
    for t in tips:
        p, pm = _num(t.get("p")), _num(t.get("pm"))
        if t.get("result") in SETTLED and p is not None and pm is not None:
            out.append((t.get("mid") or t.get("id"), p / 100, pm / 100, t["result"] == "win"))
    return out


def _cluster_mean(rows):
    """rows: (Cluster, Wert). Mittelwert je Tipp, Standardfehler gebündelt je Cluster, z-Wert."""
    n = len(rows)
    if not n:
        return None, None, 0.0
    mean = sum(v for _, v in rows) / n
    groups = defaultdict(float)
    for g, v in rows:
        groups[g] += v - mean
    G = len(groups)
    if G < 2:
        return mean, None, 0.0
    var = sum(d * d for d in groups.values()) / (n * n) * G / (G - 1)
    se = math.sqrt(var)
    return mean, se, (mean / se if se > 0 else 0.0)


def skill(tips, z_need=2.0):
    """Hilft die eigene Anpassung? Log-Loss Bot (p) gegen Markt (pm); diff < 0 heißt: Bot besser."""
    P = _pairs(tips)
    if not P:
        return {"n": 0, "n_matches": 0, "ll_bot": None, "ll_market": None, "diff": None, "se": None, "z": 0.0,
                "verdict": "nicht erkennbar"}
    rows = [(g, log_loss(p, w) - log_loss(pm, w)) for g, p, pm, w in P]
    mean, se, z = _cluster_mean(rows)
    verdict = "hilft" if z <= -z_need else "schadet" if z >= z_need else "nicht erkennbar"
    return {"n": len(P), "n_matches": len({g for g, *_ in P}),
            "ll_bot": sum(log_loss(p, w) for _, p, _, w in P) / len(P),
            "ll_market": sum(log_loss(pm, w) for _, _, pm, w in P) / len(P),
            "diff": mean, "se": se, "z": z, "verdict": verdict}


def w_fit(tips, w_now=0.25, ks=K_GRID, min_matches=100, z_need=2.0, w_min=0.1, w_max=0.5):
    """Wie weit sollte der Bot vom Markt abweichen? Skaliert p − pm mit k und sucht den kleinsten Log-Loss.

    k = 1 ist die jetzige Abweichung, k = 0 der reine Markt; w_best = k_best × w_now.
    Vorschlag nur ab min_matches Spielen und wenn der Gewinn gegen k = 1 mindestens z_need Standardfehler groß ist.
    """
    P = _pairs(tips)

    def ll(k, p, pm, w):
        return log_loss(pm + k * (p - pm), w)

    lls = {k: (sum(ll(k, p, pm, w) for _, p, pm, w in P) / len(P) if P else None) for k in ks}
    k_best = min(ks, key=lambda k: lls[k]) if P else 1.0
    mean, se, z = _cluster_mean([(g, ll(1.0, p, pm, w) - ll(k_best, p, pm, w)) for g, p, pm, w in P])
    n_matches = len({g for g, *_ in P})
    w_best = min(w_max, max(w_min, k_best * w_now))
    suggest = bool(P) and n_matches >= min_matches and k_best != 1.0 and z >= z_need and abs(w_best - w_now) > 1e-9
    return {"n": len(P), "n_matches": n_matches, "ll": {str(k): v for k, v in lls.items()},
            "k_best": k_best, "w_now": w_now, "w_best": w_best, "gain": mean, "z": z,
            "suggest": suggest, "w_suggest": w_best if suggest else w_now}


def clv(tips):
    """Schlussquote: Anteil der Tipps, bei denen der Markt danach zu uns lief, und mittlere Bewegung in Punkten."""
    C = [(_num(t.get("pm")), _num(t.get("pmClose"))) for t in tips]
    C = [(a, b) for a, b in C if a is not None and b is not None]
    pos = sum(1 for a, b in C if b > a)
    neg = sum(1 for a, b in C if b < a)
    return {"n": len(C), "pos": pos, "neg": neg, "share": pos / (pos + neg) if pos + neg else None,
            "mean_pts": sum(b - a for a, b in C) / len(C) if C else None}


def misses(tips, top=8):
    """Verlorene Tipps mit der höchsten Bot-Chance, mit einem ersten Hinweis auf die Ursache.

    type "markt": Schlussquote mindestens 2 Punkte gegen den Tipp (Info übersehen?);
    "bot": eigene Anpassung mindestens 4 Punkte über dem Markt; sonst "pech" (Markt sah es genauso).
    """
    L = [t for t in tips if t.get("result") == "loss" and _num(t.get("p")) is not None]
    L.sort(key=lambda t: _num(t["p"]), reverse=True)
    out = []
    for t in L[:top]:
        p, pm, pc = _num(t.get("p")), _num(t.get("pm")), _num(t.get("pmClose"))
        if pm is not None and pc is not None and pc <= pm - 2:
            typ = "markt"
        elif pm is not None and p - pm >= 4:
            typ = "bot"
        else:
            typ = "pech"
        out.append({k: t.get(k) for k in ("id", "mid", "match", "market", "sport", "league", "kind", "p", "pm",
                                          "pmClose", "odd", "stars", "score", "lesson")} | {"type": typ})
    return out


def _roi(tips, key):
    B = [t for t in tips if t.get("result") in SETTLED and (_num(t.get(key)) or 0) > 1]
    if not B:
        return {"n": 0, "roi": None}
    return {"n": len(B), "roi": sum((_num(t[key]) - 1) if t["result"] == "win" else -1 for t in B) / len(B)}


def prices(tips, keys=("odd", "oddTipico")):
    """Rendite je Preisquelle: Quote im Tipp (Bestpreis bei Abgabe) und Tipico; dazu der direkte Vergleich."""
    out = {k: _roi(tips, k) for k in keys}
    both = [t for t in tips if (_num(t.get("odd")) or 0) > 1 and (_num(t.get("oddTipico")) or 0) > 1]
    a, b = _roi(both, "odd"), _roi(both, "oddTipico")
    out["paired"] = {"n": a["n"], "roi_odd": a["roi"], "roi_tipico": b["roi"]}
    return out


def checks(tips, best_ids=None, odds_min=1.4, odds_max=4.0, now=None, overdue_h=8):
    """Prozess-Prüfung: Verstöße gegen die Wett-Regeln und Lücken im Protokoll."""
    B = best_ids or set()
    found = defaultdict(list)
    for t in tips:
        tid = t.get("id")
        odd, pm = _num(t.get("odd")), _num(t.get("pm"))
        if t.get("kind") == "value":
            if not (odd and odd > 1):
                found["value_ohne_quote"].append(tid)
            else:
                if not (odds_min <= odd <= odds_max):
                    found["quote_ausserhalb"].append(tid)
                if pm is not None and pm / 100 * odd - 1 > 0.12:
                    found["vorteil_ueber_12"].append(tid)
        if pm is None:
            found["ohne_pm"].append(tid)
        if t.get("result") in SETTLED and _num(t.get("pmClose")) is None:
            found["ohne_schlussquote"].append(tid)
    dup = [i for i, c in Counter(t.get("id") for t in tips).items() if c > 1]
    found["doppelte_ids"] = dup
    haupt = Counter(t.get("mid") for t in tips if t.get("best") is True or t.get("id") in B)
    found["mehrere_haupt"] = [m for m, c in haupt.items() if c > 1]
    if now:
        limit = _ts(now) - timedelta(hours=overdue_h)
        for t in tips:
            k = _ts(t.get("kickoff") or "")
            if not t.get("result") and k and k < limit:
                found["offen_ueberfaellig"].append(t.get("id"))
    names = ("value_ohne_quote", "quote_ausserhalb", "vorteil_ueber_12", "ohne_pm", "ohne_schlussquote",
             "doppelte_ids", "mehrere_haupt", "offen_ueberfaellig")
    return {k: {"n": len(found[k]), "ids": found[k][:5]} for k in names}


def weekly_review(tips, since, until=None, best_ids=None, w_now=0.25, now=None, odds_min=1.4, odds_max=4.0,
                  seg_min_n=15, top=8):
    """Alles für die Wochen-Reflexion in einem Paket: Woche gegen Gesamtbilanz."""
    B = set(best_ids or [])
    week = in_period(tips, since, until)
    segs = {}
    for key in ("sport", "league", "cat"):
        rows = [r for r in segment_report(tips, key, min_n=seg_min_n) if r["n"] >= seg_min_n]
        segs[key] = rows[:3] + [r for r in rows[3:] if r["flag"]]
    return {
        "period": {"since": since, "until": until, "n": len(week),
                   "n_settled": sum(1 for t in week if t.get("result") in SETTLED)},
        "week": summarize(week, B),
        "total": summarize(tips, B),
        "skill": {"week": skill(week), "total": skill(tips)},
        "w_fit": w_fit(tips, w_now),
        "clv": {"week": clv(week), "total": clv(tips)},
        "misses": misses(week, top),
        "segments": segs,
        "prices": prices(tips),
        "checks": checks(week, B, odds_min, odds_max, now),
    }
