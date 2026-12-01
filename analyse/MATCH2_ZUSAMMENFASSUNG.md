# Matchanalyse Match 2 – Zusammenfassung

**Stand 01.12.2026: Auswertung vorbereitet, aber noch nicht gelaufen – die Match-2-Labels fehlen im Repo.**

## Was fehlt

Die Label-Datei für Match 2 (369 Schläge) liegt nicht in `tt-technik`, weder im aktuellen Stand
noch in der Git-Historie oder auf einem anderen Branch. Das Repo enthält nur die App
(`index.html`, `sw.js`, Icons, Manifest).

Gebraucht wird **eine** dieser Dateien:

| Format | Inhalt | Liefert |
|---|---|---|
| `match2.ttschlag` (vom PC, App-Format) | `schlaege[]` mit `schlagart`, `ballsituation`, `aufpralle`, `spin` | Schlagarten, Ballsituation, Platzierung, Spin |
| `match2_labels.csv` / `.json` (aus dem Beschriften, z. B. `schlag_pruefen.py`) | eine Zeile pro Schlag | Schlagarten **und Fehlerquoten**, wenn eine Ergebnis-Spalte drin ist |

Für **Fehlerquoten** braucht es pro Schlag ein Ergebnis: Spalte `ergebnis` mit z. B. `treffer`, `fehler`,
`netz`, `aus`. In der `.ttschlag`-Datei steht das bisher nicht, die liefert nur Platzierung (zu kurz /
halblang / gut lang / zu lang).

Minimal-CSV (Trenner `,` `;` oder Tab, Spaltennamen Groß/Klein egal):

```
nr;schlagart;ergebnis;ballsituation;satz;ballwechsel;spieler
1;vorhand_topspin;treffer;lang_ohne;1;1;Timo
2;rueckhand_schupf;netz;kurz_unterschnitt;1;1;Timo
```

Nur `schlagart` ist Pflicht. Die anderen Spalten schalten zusätzliche Teile des Berichts frei.
Auch `VH_Topspin`, `Rückhand-Block` und Ähnliches werden erkannt.

## So läuft die Auswertung

Datei z. B. nach `daten/` legen, dann:

```bash
python3 analyse/match_auswertung.py daten/match2_labels.csv --erwartet 369 -o analyse/match2_auswertung.md
```

Nur Python 3, keine Installation nötig.

## Was der Bericht enthält

- **Auffälligkeiten** ganz oben: Abweichung von den 369 erwarteten Schlägen, Schläge ohne Label,
  Schlagarten mit deutlich höherer oder niedrigerer Fehlerquote als der Schnitt (Unterschied mindestens 10 Prozentpunkte,
  mindestens 10 Schläge), Vorhand-/Rückhand-Verhältnis, häufigste Schlagart, zu viele kurze oder halblange Bälle
- **Verteilung** nach Schlagart, Seite (VH/RH), Technik, Ballsituation, Spieler und Spin-Stufe
- **Fehlerquoten** gesamt, je Schlagart, je Seite und je Ballsituation, dazu die Fehlerarten (Netz/Aus)
- **Platzierung** mit denselben Grenzen wie in der App (`bewerteAufprall` in `index.html`)
- **Verlauf** je Satz, ohne Satz-Spalte nach Dritteln des Matches über `zeit_s`, außerdem die Längen der Ballwechsel

Ergebnisse folgen hier, sobald die Labels da sind.
