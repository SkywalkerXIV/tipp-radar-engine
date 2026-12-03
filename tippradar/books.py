"""Quotenvergleich über mehrere Anbieter für einen Markt (z. B. 1X2 oder Über/Unter).

Faire Chance nach der Wett-Regel: margenfreie Chance von Pinnacle oder der Betfair-Börse,
wenn gelistet, sonst Median der margenfreien Chancen aller vollständigen Anbieter.
Dazu je Ausgang der Bestpreis mit Anbieter, der Preis beim Anbieter des Nutzers (Tipico)
und der Preis-Vorteil = faire Chance × Quote − 1.
"""
import statistics

from .odds import devig_power, overround

SHARP = ("pinnacle", "betfair")


def _odd(x):
    try:
        v = float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return v if v > 1 else None


def _clean(books):
    out, outcomes = {}, []
    for name, row in (books or {}).items():
        r = {k: _odd(v) for k, v in (row or {}).items()}
        r = {k: v for k, v in r.items() if v}
        if r:
            out[name] = r
            for k in r:
                if k not in outcomes:
                    outcomes.append(k)
    return out, outcomes


def _find(names, wanted):
    w = wanted.lower()
    for n in names:
        if n.lower() == w:
            return n
    for n in names:
        if w in n.lower():
            return n
    return None


def compare_books(books, user_book="Tipico", ref=None, min_books=4, min_edge=0.02):
    """books: {Anbieter: {Ausgang: Quote}}. Gibt faire Chancen (0–1), Bestpreise und Vorteile zurück."""
    bk, outcomes = _clean(books)
    complete = {n: r for n, r in bk.items() if all(k in r for k in outcomes)}
    dv = {n: dict(zip(outcomes, devig_power([r[k] for k in outcomes]))) for n, r in complete.items()}

    src = None
    for want in ([ref] if ref else []) + list(SHARP):
        hit = _find(dv, want)
        if hit:
            src = hit
            break
    if src:
        fair = dict(dv[src])
    elif dv:
        med = {k: statistics.median(d[k] for d in dv.values()) for k in outcomes}
        s = sum(med.values())
        fair = {k: v / s for k, v in med.items()}
        src = f"Median aus {len(dv)} Anbietern"
    else:
        fair = {}

    best = {}
    for k in outcomes:
        cand = [(r[k], n) for n, r in bk.items() if k in r]
        if cand:
            o, n = max(cand, key=lambda c: c[0])
            best[k] = {"odd": o, "book": n}
    edge_best = {k: fair[k] * best[k]["odd"] - 1 for k in outcomes if k in fair and k in best}

    user = None
    un = _find(bk, user_book) if user_book else None
    if un:
        user = {"book": un}
        for k in outcomes:
            o = bk[un].get(k)
            user[k] = {"odd": o, "edge": fair[k] * o - 1 if o and k in fair else None} if o else None

    value = []
    for k, e in edge_best.items():
        if e >= min_edge:
            u = user.get(k) if user else None
            value.append({"outcome": k, "odd": best[k]["odd"], "book": best[k]["book"], "edge": e,
                          "fair": fair[k], "user_odd": u["odd"] if u else None, "user_edge": u["edge"] if u else None})
    value.sort(key=lambda v: v["edge"], reverse=True)

    return {
        "outcomes": outcomes, "fair": fair, "fair_odd": {k: 1 / p for k, p in fair.items() if p > 0},
        "fair_src": src, "n_books": len(bk), "n_complete": len(complete), "enough": len(bk) >= min_books,
        "best": best, "edge_best": edge_best, "user": user, "value": value,
        "margins": {n: overround([r[k] for k in outcomes]) for n, r in complete.items()},
    }
