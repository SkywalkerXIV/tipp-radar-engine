"""Einsatz: Kelly-Formel und die 1-€-Challenge (Kelly mit Sicherheitsnetz).

Kelly (1956): f* = (p·Quote − 1)/(Quote − 1) maximiert das langfristige Wachstum.
Bruchteile von Kelly senken die Schwankung stark (½ Kelly: ~¾ des Wachstums, halbe Schwankung).
"""

import math
import re
from datetime import datetime

DEFAULT_FRACTIONS = {"V": 0.5, "U": 0.25, "H": 0.25}


def kelly(p, odd):
    if odd <= 1:
        return 0.0
    f = (p * odd - 1) / (odd - 1)
    return max(0.0, f)


def stake_pct(p, odd, fraction=0.25, cap_pct=2.0):
    """Einsatz in % der Kasse: Bruchteil-Kelly mit Deckel."""
    return min(cap_pct, fraction * kelly(p, odd) * 100)


def simulate_challenge(bets, start=1.0, floor_share=0.5, cap=0.2, fractions=None, min_stake=0.01, now=None):
    """1-€-Challenge, gleiche Rechnung wie in der App (Ereignis-Modell mit gleichzeitig offenen Wetten).

    bets: {"t" Anstoß, "end" Spielende (ohne: direkt danach), "p" 0–1, "odd", "result", "cls": V|U|H}.
    Netz = floor_share × max(Start, Höchststand). Arbeitskapital W = Kasse + offene Einsätze − Netz.
    Einsatz = min(Bruchteil-Kelly × W, cap × W, freies Geld über dem Netz), auf Cent abgerundet.
    Wetten nach `now` werden nur geplant; Wetten ohne Ergebnis bleiben offen.
    """
    fr = {**DEFAULT_FRACTIONS, **(fractions or {})}
    ev = []
    for i, b in enumerate(bets):
        end = b.get("end")
        ev.append((b["t"], 1, i))
        ev.append((end if end is not None and end > b["t"] else b["t"] + 1e-6, 0, i))
    ev.sort(key=lambda e: (e[0], e[1]))
    cash = peak = low = float(start)
    n = w = 0
    staked = 0.0
    open_, log, plan = {}, [], []

    def stake_for(b):
        floor = floor_share * max(start, peak)
        W = cash + sum(open_.values()) - floor
        f = kelly(b["p"], b["odd"]) if b["odd"] > 1 else 0.0
        if W <= 0 or f <= 0:
            return 0.0
        k = fr.get(b.get("cls", "V"), 0.25)
        # auf Cent abrunden; 1e-9 fängt Rundungsfehler ab (0,6·2 − 1 ergibt im Rechner 0,19999…)
        return math.floor(min(k * f * W, cap * W, cash - floor) * 100 + 1e-9) / 100

    for at, typ, i in ev:
        b = bets[i]
        if typ == 1:
            st = stake_for(b)
            if st < min_stake:
                continue
            if now is not None and at > now:
                plan.append({"t": at, "stake": st, "id": b.get("id")})
                continue
            cash -= st
            open_[i] = st
            continue
        if i not in open_:
            continue
        res = b.get("result")
        st = open_[i]
        if res == "win":
            cash += st * b["odd"]
        elif res in ("push", "void"):
            cash += st
        elif res != "loss":
            continue
        del open_[i]
        if res in ("win", "loss"):
            n += 1
            w += res == "win"
            staked += st
        bank = cash + sum(open_.values())
        peak = max(peak, bank)
        low = min(low, bank)
        log.append({"t": at, "stake": st, "result": res, "bank": bank, "id": b.get("id")})
    bank = cash + sum(open_.values())
    return {"bank": bank, "cash": cash, "peak": peak, "low": low, "n": n, "w": w, "staked": staked,
            "roi": (bank - start) / staked if staked else None,
            "floor": floor_share * max(start, peak), "log": log, "plan": plan,
            "open": [{"id": bets[i].get("id"), "stake": st} for i, st in open_.items()]}


DURATION_MIN = {"Fußball": 125, "Basketball": 150, "American Football": 200,
                "Eishockey": 160, "Tennis": 300, "Volleyball": 140}


def _ms(x):
    if isinstance(x, (int, float)):
        return x
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return None


def _is_kombi(t):
    if t.get("cat"):
        return t["cat"] == "Kombi"
    return bool(re.search(r" & | und ", str(t.get("market", "")).lower()))


def challenge_bets(tips, start_at, pauses=(), best_ids=None, min_edge=0.02):
    """Welche Tipps die Challenge spielt – gleiche Auswahl wie die App.

    Je Spiel eine Wette: Wett-Tipp (V) vor Favoriten-Sturz (U) vor Haupt-Tipp (H), bei Gleichstand
    der größere Vorteil. Nur echte Quoten, Bot-Vorteil p·Quote − 1 ≥ min_edge, keine Kombis,
    nur Spiele ab Start und außerhalb von Pausen, nur Tipps, die vor dem Anpfiff im Protokoll standen.
    """
    t0 = _ms(start_at)
    P = [(_ms(p["from"]), _ms(p["to"]) if p.get("to") else float("inf")) for p in pauses or ()]
    B = best_ids or set()
    by = {}
    for t in tips:
        try:
            o, p = float(t.get("odd")), float(t.get("p"))
        except (TypeError, ValueError):
            continue
        k = _ms(t.get("kickoff"))
        if not o > 1 or k is None or k < t0 or any(a <= k < z for a, z in P) or _is_kombi(t):
            continue
        added = _ms(t.get("addedAt")) if t.get("addedAt") else None
        if added is not None and added > k + 5 * 60000:
            continue
        e = p / 100 * o - 1
        if e < min_edge:
            continue
        if t.get("kind") == "value":
            cls = "U" if t.get("upset") else "V"
        elif t.get("best") is True or t.get("id") in B:
            cls = "H"
        else:
            continue
        key = f"{t.get('date', '')}|{t.get('mid') or t.get('match')}"
        sc = {"V": 3, "U": 2, "H": 1}[cls] * 10 + e
        if key not in by or sc > by[key]["sc"]:
            by[key] = {"t": k, "end": k + DURATION_MIN.get(t.get("sport"), 150) * 60000, "p": p / 100,
                       "odd": o, "result": t.get("result"), "cls": cls, "e": e, "sc": sc,
                       "id": t.get("id"), "mid": t.get("mid")}
    return sorted(by.values(), key=lambda b: b["t"])
