# Tipp-Radar Engine

Der Rechenkern hinter dem Tipp-Radar: geprüfter Python-Code statt Rechnungen im Kopf der Bots.
Alle Zahlen der App (Bilanz, Spuren, 1-€-Challenge) lassen sich hier nachrechnen – auf denselben Daten
liefert die Engine dieselben Werte wie die App.

## Was drin ist

| Modul | Aufgabe |
|---|---|
| `odds.py` | Quoten → faire Chancen (multiplikativ, Potenz-Methode, Shin), Marge, Preisvorteil |
| `goals.py` | Tor-Modell: Poisson mit Dixon-Coles (ρ = −0,06), alle Märkte, Torerwartungen aus Quoten |
| `live.py` | Live-Restspiel: Restzeit, rote Karten, Rückstand, Druck → Chancen und „Value ab“-Quote |
| `staking.py` | Kelly-Einsatz und die 1-€-Challenge (Bruchteil-Kelly mit Sicherheitsnetz, wie in der App) |
| `evaluate.py` | Log-Loss, Brier, Wilson-Bereich, Kalibrierung, Bilanz in Spuren (Haupt-, Wett-, alle Tipps) |
| `backtest.py` | Protokoll laden, Regel-Varianten vergleichen (Champion gegen Herausforderer), Fehleranalyse je Liga/Sportart/Markt |
| `history.py` | Historischer Backtest über viele Saisons (Kalibrierung, Haupt- und Wett-Regel, Elo gegen Markt) |
| `books.py` | Quotenvergleich: faire Chance (Pinnacle/Betfair oder Median), Bestpreis je Ausgang, Tipico-Preis und -Vorteil |
| `review.py` | Wochen-Reflexion: Woche gegen Gesamtbilanz, hilft die eigene Rechnung, bestes w, Schlussquote, Fehlschläge, Prozess-Prüfung |

Keine Abhängigkeiten außer der Python-Standardbibliothek (Tests brauchen `pytest`).

## Benutzung durch die Bots

JSON auf stdin, JSON auf stdout:

```bash
echo '{"odds":{"h":1.80,"d":3.70,"a":4.60,"over25":1.85,"under25":2.00},"own":{"h":1.9,"a":1.0}}' \
  | python -m tippradar match

echo '{"lam":{"h":1.6,"a":1.0},"minute":60,"score":"0:1","red":{"a":1}}' | python -m tippradar live
echo '{"p":0.55,"odd":2.0}' | python -m tippradar kelly
echo '{"tips":[...],"best_ids":[...]}' | python -m tippradar summary
echo '{"tips":[...],"start_at":"2026-11-27T12:00:00Z","now":1796250000000}' | python -m tippradar challenge
echo '{"paths":["ledger/2026-11-26.json", "..."]}' | python -m tippradar backtest
echo '{"books":{"Pinnacle":{"h":2.05,"d":3.55,"a":3.9},"Tipico":{"h":2.0,"d":3.4,"a":3.7},"bet365":{"h":2.1,"d":3.4,"a":3.6},"Unibet":{"h":2.0,"d":3.6,"a":3.75}}}' \
  | python -m tippradar odds
echo '{"paths":["ledger/…"],"since":"2026-11-30","until":"2026-12-07","best_ids":[...]}' | python -m tippradar review
```

## Tests

```bash
python -m pytest -q
```

## Abgleich mit der App (Daten vom 27.11.)

| Kennzahl | App | Engine |
|---|---|---|
| Haupt-Tipps | 41 von 67, ROI +3,0 %, Schlussquote 50 % (16) | identisch |
| Alle Tipps | 177 von 364, Bereich 43,5–53,7 % | identisch |
| 1-€-Challenge ab 22.11. | 1,1626 €, Tief 0,9523 €, 10 von 18 | identisch, jeder Einsatz gleich |

Einziger bewusster Unterschied: Die Engine rundet Einsätze robust auf Cent (0,6 × 2 − 1 ergibt im Rechner 0,19999…).

## Historischer Backtest

```bash
git clone --depth 1 https://github.com/xgabora/Club-Football-Match-Data-2000-2025 /tmp/xg
echo '{"path":"/tmp/xg/data/Matches.csv","since":"2005-07-01","elo_split":"2018-07-01"}' | python -m tippradar history
```
Optional: `divisions` (z. B. `["E0","D1","BRA"]`), `until`, `haupt_ranges`, `value_edges`, `odds_min`, `odds_max`.
Ergebnisse vom 03.12.2026: `docs/backtest-2026-12-03.md`.

## Quotenvergleich und Wochen-Reflexion

- `odds`: ein Markt (`books`) oder mehrere (`markets`), je Anbieter die Quoten der Ausgänge. Ergebnis: `fair` (0–1) mit Quelle,
  `best` (Quote und Anbieter je Ausgang), `edge_best`, `user` (Tipico-Preis und Vorteil), `value` (Ausgänge mit Vorteil ≥ `min_edge`),
  `enough` (mindestens 4 Anbieter) und `margins`.
- `review`: Woche (`since` bis ausschließlich `until`) gegen Gesamtbilanz. `skill` vergleicht den Log-Loss von Bot und Markt,
  `w_fit` sucht die beste Stärke der eigenen Abweichung (Vorschlag erst ab 100 Spielen und z ≥ 2), `clv` die Schlussquote,
  `misses` die bittersten Fehlschläge mit erstem Ursachen-Hinweis, `prices` die Rendite zum Tipp-Preis und zu Tipico,
  `checks` Regel- und Protokoll-Lücken. Standardfehler sind je Spiel gebündelt.
