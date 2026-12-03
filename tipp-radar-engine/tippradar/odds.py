"""Quoten in Chancen umrechnen und die Buchmacher-Marge entfernen.

Drei Verfahren:
- multiplikativ: alle Chancen gleich stark kürzen (einfach, verzerrt bei Außenseitern)
- Potenz-Methode: p_i = (1/o_i)^k mit Σ p_i = 1 (nimmt Außenseitern mehr Marge ab)
- Shin: Modell mit Anteil z an Insider-Geld (Standard in der Forschung zum Favoriten-Außenseiter-Effekt)
"""
import math


def implied(odds):
    """Rohe Chancen 1/Quote (mit Marge)."""
    return [1.0 / o for o in odds]


def overround(odds):
    """Marge des Buchmachers: Σ 1/Quote − 1."""
    return sum(implied(odds)) - 1.0


def devig_multiplicative(odds):
    q = implied(odds)
    s = sum(q)
    return [x / s for x in q]


def devig_power(odds, tol=1e-12):
    """Potenz-Methode: k so bestimmen, dass Σ (1/o_i)^k = 1 (Bisektion)."""
    q = implied(odds)
    f = lambda k: sum(x ** k for x in q) - 1.0
    lo, hi = 0.5, 3.0
    while f(lo) < 0:
        lo /= 2
    while f(hi) > 0:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    k = (lo + hi) / 2
    p = [x ** k for x in q]
    s = sum(p)
    return [x / s for x in p]


def _shin_probs(q, z):
    s = sum(q)
    return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]


def devig_shin(odds, tol=1e-12):
    """Shin-Methode: z so bestimmen, dass die Chancen sich zu 1 summieren."""
    q = implied(odds)
    if abs(sum(q) - 1.0) < 1e-12:
        return list(q)
    f = lambda z: sum(_shin_probs(q, z)) - 1.0
    lo, hi = 0.0, 0.5
    if f(lo) * f(hi) > 0:
        return devig_multiplicative(odds)
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < tol:
            break
    p = _shin_probs(q, (lo + hi) / 2)
    s = sum(p)
    return [x / s for x in p]


def price_edge(p_fair, odd):
    """Preis-Vorteil = faire Chance × Quote − 1."""
    return p_fair * odd - 1.0
