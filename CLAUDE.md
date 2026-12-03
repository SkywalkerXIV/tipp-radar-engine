# Tipp-Radar Engine – Hinweise für Claude

Rechenkern des Sportwetten-Analyse-Artefakts „Tipp-Radar“ (https://claude.ai/artifact/JH98LDMaaYMdXpiTZUURTs).
Der Nutzer schreibt Deutsch, ist meist mobil und will kurze, ehrliche Antworten.

## Wer den Code benutzt
- Die geplanten Bots (Tagesanalyse, Radar, Live-Check, Anfrage, Quoten-Scout, Wochen-Reflexion) klonen dieses Repo bei jedem Lauf
  (`git clone --depth 1 …` und `cd` in den Ordner mit `pyproject.toml`) und rufen die Kommandozeile auf:
  `python3 -m tippradar match|live|kelly|summary|challenge|backtest|history|odds|review` (JSON auf stdin, JSON auf stdout).
- Diese Schnittstelle ist ein Vertrag: Befehle, Eingabe- und Ausgabefelder nicht umbenennen oder entfernen.
  Neue Felder hinzufügen ist erlaubt.
- `main` ist sofort live für die Bots. Änderungen nur mit grünen Tests auf `main`.

## Arbeitsweise
- Test zuerst (TDD): fehlschlagenden Test schreiben, dann Code. Tests: `python3 -m pytest -q`.
- Nur Standardbibliothek im Paket (die Bots haben kein pip); `pytest` nur für Tests.
- Ergebnisse müssen mit der App übereinstimmen (Bilanz in Spuren, 1-€-Challenge). Abweichungen erklären.

## Fachliche Regeln (Kurzfassung)
- Faire Chance ohne Marge mit der Potenz-Methode; Dixon-Coles mit ρ = −0,06.
- Bot-Chance p = pm + w·(eigene − pm), w = 0,25; Preis-Vorteil = pm × Quote − 1.
- Einsatz ¼ Kelly, höchstens 2 %; Challenge: ½/¼ Kelly vom Risikokapital, Netz 50 % des Höchststands.
- Bilanz immer getrennt: Haupt-Tipps, Wett-Tipps, alle Tipps; Rendite nur aus echten Quoten.
- Nichts erfinden: keine Quoten, Stände oder Aufstellungen ohne Quelle. Kein Echtgeld-Wetten durch Claude.
