"""Protokoll laden, Regel-Varianten vergleichen (Herausforderer-Prinzip), Fehleranalyse.

Idee: Die aktuelle Regel (Champion) und neue Varianten (Herausforderer) laufen auf
demselben Protokoll. Eine Variante ersetzt den Champion erst, wenn sie auf genug
Tipps besser ist – nicht nach drei Glückstreffern.
"""
import json
import os

from .evaluate import _agg, _num, z_score


def load_ledger(paths):
    """Tipps aus Protokoll-Dateien (App-Export {date,tips} oder DB-Dokument {data:{date,tips}})."""
    tips = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        data = doc.get("data", doc)
        date = data.get("date") or os.path.splitext(os.path.basename(path))[0]
        for t in data.get("tips", []):
            tips.append({**t, "date": t.get("date", date)})
    return tips


def _chance(t):
    pm = _num(t.get("pm"))
    return pm if pm is not None else (_num(t.get("p")) or 0.0)


def select_one_per_match(tips, min_p=0, min_edge=None, need_odds=False, best_only=False, kind=None):
    """Pro Spiel ein Tipp: der mit der höchsten Markt-Chance, der alle Bedingungen erfüllt.

    min_p: Mindest-Chance in %. min_edge: Mindest-Preisvorteil (Chance × Quote − 1).
    need_odds: nur Tipps mit echter Quote. best_only: nur Haupt-Tipps. kind: z. B. "value".
    """
    by = {}
    for t in tips:
        if best_only and not t.get("best"):
            continue
        if kind and t.get("kind") != kind:
            continue
        p = _chance(t)
        if p < min_p:
            continue
        odd = _num(t.get("odd"))
        if need_odds and not (odd and odd > 1):
            continue
        if min_edge is not None and not (odd and p / 100 * odd - 1 >= min_edge):
            continue
        key = t.get("mid") or t.get("id")
        if key not in by or p > _chance(by[key]):
            by[key] = t
    return list(by.values())


def compare(tips, variants):
    """Bilanz je Variante: {name: {n, w, hit, exp, z, roi, ...}}."""
    return {name: _agg(select_one_per_match(tips, **params)) for name, params in variants.items()}


def segment_report(tips, key, min_n=15, z_flag=2.0):
    """Fehleranalyse: je Segment (Liga, Sportart, Markt-Art) Treffer gegen Erwartung.

    Markiert Segmente mit mindestens min_n Tipps, deren Treffer mehr als z_flag
    Standardabweichungen unter oder über der Markt-Erwartung liegen.
    """
    groups = {}
    for t in tips:
        if t.get("result") in ("win", "loss"):
            groups.setdefault(t.get(key) or "?", []).append(t)
    rows = []
    for k, S in groups.items():
        n = len(S)
        w = sum(1 for t in S if t["result"] == "win")
        P = [_chance(t) / 100 for t in S]
        z = z_score(w, P)
        flag = ""
        if n >= min_n and z <= -z_flag:
            flag = "schlechter als erwartet"
        elif n >= min_n and z >= z_flag:
            flag = "besser als erwartet"
        rows.append({"key": k, "n": n, "w": w, "hit": w / n, "exp": sum(P) / n, "z": z, "flag": flag})
    return sorted(rows, key=lambda r: r["z"])
