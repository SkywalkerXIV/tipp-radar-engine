"""Live-Restspiel: Poisson auf die Restzeit mit Karten, Rückstand und Druck.

Gleiche Rechnung wie im Live-Rechner der App:
- Restanteil der Torerwartung: 1 − (Minute/93)^1,15, mindestens 3 %
- Rote Karte: Team in Unterzahl ×0,7, Gegner ×1,2
- zurückliegendes Team ×1,1
- Druck der letzten 20 Minuten verschiebt die Rest-Torerwartung um bis zu ±20 %
"""
import math

from .goals import poisson_pmf


def rem_share(minute):
    if minute >= 90:
        return 0.03
    return max(0.03, 1 - (max(0.0, minute) / 93) ** 1.15)


def press_share(flow, minute, window=20, max_age=15):
    """Heim-Anteil am Druck in den letzten `window` Minuten (None ohne frische Daten)."""
    F = [f for f in (flow or []) if f.get("m1") is not None]
    if not F or minute is None:
        return None
    last = max(f["m1"] for f in F)
    if minute - last > max_age:
        return None
    H = A = 0.0
    for f in F:
        m0 = max(f.get("m0") or 0, minute - window)
        m1 = f["m1"]
        if m1 <= m0:
            continue
        d = m1 - m0
        H += (f.get("h") or 0) * d
        A += (f.get("a") or 0) * d
    return H / (H + A) if H + A > 0 else None


def live_state(lam_h, lam_a, minute, score_h, score_a, red_h=0, red_a=0, press=None, max_goals=10):
    fh = fa = 1.0
    rd = red_h - red_a
    if rd > 0:
        fh *= 0.7
        fa *= 1.2
    elif rd < 0:
        fh *= 1.2
        fa *= 0.7
    if score_h < score_a:
        fh *= 1.1
    elif score_a < score_h:
        fa *= 1.1
    if press is not None:
        d = max(-0.5, min(0.5, press - 0.5))
        fh *= 1 + 0.4 * d
        fa *= 1 - 0.4 * d
    r = rem_share(minute)
    rh, ra = lam_h * r * fh, lam_a * r * fa
    ph = [poisson_pmf(i, rh) for i in range(max_goals)]
    pa = [poisson_pmf(j, ra) for j in range(max_goals)]
    h = d_ = a = 0.0
    for i in range(max_goals):
        for j in range(max_goals):
            p = ph[i] * pa[j]
            fh_, fa_ = score_h + i, score_a + j
            if fh_ > fa_:
                h += p
            elif fh_ == fa_:
                d_ += p
            else:
                a += p
    s = h + d_ + a
    s_l = rh + ra
    no_goal = math.exp(-s_l)
    return {
        "rh": rh, "ra": ra, "h": h / s, "d": d_ / s, "a": a / s,
        "next_h": rh / s_l * (1 - no_goal) if s_l else 0.0,
        "next_a": ra / s_l * (1 - no_goal) if s_l else 0.0,
        "no_goal": no_goal,
    }


def value_from(p):
    """Quote, ab der ein Tipp mit Chance p Value hat: faire Quote + 5 %, aufgerundet auf Hundertstel."""
    return math.ceil(100 / p * 1.05 - 1e-9) / 100
