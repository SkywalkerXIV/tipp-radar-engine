"""Auswertung: Log-Loss, Brier, Wilson, Kalibrierung, Spuren, Schlussquote."""
import math


def _clip(p):
    return min(0.99, max(0.01, p))


def log_loss(p, won):
    p = _clip(p)
    return -math.log(p if won else 1 - p)


def brier(p, won):
    return (p - (1.0 if won else 0.0)) ** 2


def wilson(wins, n, z=1.96):
    """95-%-Bereich der echten Trefferquote (Wilson-Intervall)."""
    if n == 0:
        return (0.0, 1.0)
    q = wins / n
    d = 1 + z * z / n
    c = (q + z * z / (2 * n)) / d
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def z_score(wins, probs):
    """Abweichung der Treffer von der Erwartung in Standardabweichungen."""
    exp = sum(probs)
    var = sum(p * (1 - p) for p in probs)
    return (wins - exp) / math.sqrt(var) if var > 0 else 0.0


def needed_n(p=0.6, margin=0.05, z=1.96):
    """Tipps, die man braucht, um eine Trefferquote auf ±margin genau zu kennen."""
    return math.ceil(z * z * p * (1 - p) / margin ** 2)


def calibration(pairs, bins=((0, 30), (30, 45), (45, 60), (60, 75), (75, 101)), prior=60):
    """pairs: (p in %, gewonnen). adj = geglättete Trefferquote / Ø p (mit `prior` Pseudo-Tipps)."""
    rows = []
    for lo, hi in bins:
        sel = [(p, w) for p, w in pairs if lo <= p < hi]
        if not sel:
            continue
        n = len(sel)
        pred = sum(p for p, _ in sel) / n / 100
        hits = sum(1 for _, w in sel if w)
        adj = ((hits + prior * pred) / (n + prior)) / pred
        rows.append({"lo": lo, "hi": hi, "n": n, "pred": pred, "hit": hits / n, "adj": adj})
    return rows


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _agg(tips):
    S = [t for t in tips if t.get("result") in ("win", "loss")]
    n = len(S)
    w = sum(1 for t in S if t["result"] == "win")
    P = [(_num(t.get("pm")) if _num(t.get("pm")) is not None else _num(t.get("p")) or 0) / 100 for t in S]
    O = [t for t in S if (_num(t.get("odd")) or 0) > 1]
    roi = sum((_num(t["odd"]) - 1) if t["result"] == "win" else -1 for t in O) / len(O) if O else None
    C = [t for t in tips if _num(t.get("pm")) is not None and _num(t.get("pmClose")) is not None and _num(t["pmClose"]) != _num(t["pm"])]
    clv = sum(1 for t in C if _num(t["pmClose"]) > _num(t["pm"])) / len(C) if C else None
    return {
        "n": n, "w": w, "hit": w / n if n else None, "exp": sum(P) / n if n else None,
        "z": z_score(w, P) if n else 0.0, "roi": roi, "n_odds": len(O), "clv": clv, "n_clv": len(C),
        "ci": wilson(w, n) if n else None,
    }


def summarize(tips, best_ids=None):
    """Bilanz in Spuren: Haupt-Tipps (best), Wett-Tipps (value), alle Tipps.

    best_ids: Tipp-IDs (Spiel|Markt), die in den Tages-Dokumenten als Haupt-Tipp markiert sind –
    wie die App zählt sie auch dann als Haupt-Tipp, wenn das Protokoll kein best trägt.
    """
    B = best_ids or set()
    return {
        "all": _agg(tips),
        "haupt": _agg([t for t in tips if t.get("best") is True or t.get("id") in B]),
        "wett": _agg([t for t in tips if t.get("kind") == "value"]),
        "open": sum(1 for t in tips if not t.get("result")),
    }
