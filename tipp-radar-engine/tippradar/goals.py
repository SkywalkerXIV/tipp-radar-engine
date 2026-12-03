"""Tor-Modell: Poisson mit Dixon-Coles-Korrektur, Märkte, λ aus Quoten.

Dixon & Coles (1997): Kleine Ergebnisse (0:0, 1:0, 0:1, 1:1) werden mit ρ korrigiert,
weil Tore nicht ganz unabhängig fallen. Der Tipp-Radar nutzt ρ = −0,06.
"""
import math


def poisson_pmf(k, lam):
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1))


def dc_matrix(lam_h, lam_a, rho=-0.06, max_goals=10):
    """Wahrscheinlichkeit jedes Ergebnisses h:a (0…max_goals), normiert auf 1."""
    ph = [poisson_pmf(i, lam_h) for i in range(max_goals + 1)]
    pa = [poisson_pmf(j, lam_a) for j in range(max_goals + 1)]
    M = [[ph[i] * pa[j] for j in range(max_goals + 1)] for i in range(max_goals + 1)]
    if rho:
        M[0][0] *= 1 - lam_h * lam_a * rho
        M[0][1] *= 1 + lam_h * rho
        M[1][0] *= 1 + lam_a * rho
        M[1][1] *= 1 - rho
    s = sum(sum(r) for r in M)
    return [[x / s for x in r] for r in M]


def markets(M, lines=(0.5, 1.5, 2.5, 3.5, 4.5)):
    """Standard-Märkte aus einer Ergebnis-Matrix."""
    n = len(M)
    cells = [(h, a, M[h][a]) for h in range(n) for a in range(n)]
    h = sum(p for i, j, p in cells if i > j)
    d = sum(p for i, j, p in cells if i == j)
    a = sum(p for i, j, p in cells if i < j)
    over = {L: sum(p for i, j, p in cells if i + j > L) for L in lines}
    under = {L: 1 - over[L] for L in lines}
    btts = sum(p for i, j, p in cells if i > 0 and j > 0)
    best = max(cells, key=lambda c: c[2])
    return {
        "h": h, "d": d, "a": a,
        "dc_1x": h + d, "dc_x2": d + a, "dc_12": h + a,
        "over": over, "under": under, "btts": btts,
        "score": f"{best[0]}:{best[1]}",
        "exp_goals": sum((i + j) * p for i, j, p in cells),
    }


def _loss(lh, la, target):
    m = markets(dc_matrix(lh, la))
    err = (m["h"] - target[0]) ** 2 + (m["d"] - target[1]) ** 2 + (m["a"] - target[2]) ** 2
    if target[3] is not None:
        err += (m["over"][2.5] - target[3]) ** 2
    return err


def fit_lambdas(p_home, p_draw, p_away, p_over25=None):
    """Torerwartungen (λ Heim, λ Gast), die die fairen Markt-Chancen am besten treffen.

    Ohne Über/Unter legt die Remis-Chance die Torsumme fest.
    Einfacher Koordinaten-Abstieg auf einem logarithmischen Gitter, danach Verfeinerung.
    """
    target = (p_home, p_draw, p_away, p_over25)
    best = (1.3, 1.1)
    best_e = _loss(*best, target)
    for lh in [0.2 + 0.1 * i for i in range(40)]:
        for la in [0.2 + 0.1 * j for j in range(40)]:
            e = _loss(lh, la, target)
            if e < best_e:
                best, best_e = (lh, la), e
    step = 0.05
    while step > 1e-4:
        improved = False
        for dh, da in ((step, 0), (-step, 0), (0, step), (0, -step), (step, step), (-step, -step), (step, -step), (-step, step)):
            c = (max(0.05, best[0] + dh), max(0.05, best[1] + da))
            e = _loss(*c, target)
            if e < best_e - 1e-15:
                best, best_e, improved = c, e, True
        if not improved:
            step /= 2
    return best
