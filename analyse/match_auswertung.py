#!/usr/bin/env python3
"""Matchanalyse aus beschrifteten Schlägen (z. B. Match 2, 369 Schläge).

Aufruf:
    python3 analyse/match_auswertung.py daten/match2.ttschlag
    python3 analyse/match_auswertung.py daten/match2_labels.csv --erwartet 369
    python3 analyse/match_auswertung.py daten/match2.json -o analyse/match2_auswertung.md

Eingaben (automatisch erkannt):
  * .ttschlag / .json im App-Format: {"schlaege": [{nr, schlagart, ballsituation,
    zeit_s, aufpralle, phasen, spin, ...}, ...]}
  * JSON-Liste von Labels: [{"nr": 1, "schlagart": "vorhand_topspin", ...}, ...]
  * CSV (Trenner , ; oder Tab) mit einer Zeile pro Schlag.

Erkannte Spalten / Felder (Groß/Klein egal, Synonyme in FELDER unten):
  schlagart, ballsituation, ergebnis (treffer/fehler/netz/aus/punkt...),
  spieler, satz, ballwechsel, zeit_s, platzierung. Fehlende Felder werden
  übersprungen – der Bericht sagt, welche Auswertung deshalb fehlt.

Nur Python-Standardbibliothek, keine Installation nötig.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ARTNAME = {
    "vorhand_topspin": "Vorhand-Topspin", "rueckhand_topspin": "Rückhand-Topspin",
    "vorhand_konter": "Vorhand-Konter", "rueckhand_konter": "Rückhand-Konter",
    "vorhand_schupf": "Vorhand-Schupf", "rueckhand_schupf": "Rückhand-Schupf",
    "vorhand_block": "Vorhand-Block", "rueckhand_block": "Rückhand-Block",
    "vorhand_flip": "Vorhand-Flip", "rueckhand_flip": "Rückhand-Flip",
    "vorhand_schuss": "Vorhand-Schuss", "rueckhand_schuss": "Rückhand-Schuss",
}

# Feld -> mögliche Spaltennamen in Label-Dateien
FELDER = {
    "nr": ["nr", "schlag", "schlag_nr", "id", "index"],
    "schlagart": ["schlagart", "art", "label", "schlag_art", "stroke", "stroke_type", "typ"],
    "ballsituation": ["ballsituation", "situation", "ball", "zuspiel"],
    "ergebnis": ["ergebnis", "fehler", "result", "outcome", "status", "bewertung", "treffer"],
    "spieler": ["spieler", "player", "wer"],
    "satz": ["satz", "set", "game"],
    "ballwechsel": ["ballwechsel", "rally", "punkt_nr", "rallye"],
    "zeit_s": ["zeit_s", "zeit", "time", "t", "sekunde"],
    "platzierung": ["platzierung", "placement", "laenge", "länge"],
}

# Ergebniswerte -> Fehler ja/nein (None = unbekannt)
FEHLER_WERTE = {"fehler", "f", "netz", "aus", "out", "net", "error", "miss", "x", "1", "ja",
                "true", "verloren", "zu_lang", "zu lang", "ins_netz", "ins netz", "daneben"}
OK_WERTE = {"ok", "treffer", "drin", "in", "gut", "0", "nein", "false", "punkt", "gewonnen",
            "winner", "hit", "richtig"}


def artname(a):
    return ARTNAME.get(a, a.replace("_", " ") if a else "ohne Schlagart")


def seite(a):
    a = (a or "").lower()
    return "Vorhand" if a.startswith("vorhand") else "Rückhand" if a.startswith(("rueckhand", "rückhand")) else "unbekannt"


def technik(a):
    a = (a or "").lower()
    for t in ("topspin", "konter", "schupf", "block", "flip", "schuss"):
        if t in a:
            return t.capitalize()
    return "unbekannt"


def norm_schlagart(v):
    if v is None:
        return None
    v = str(v).strip().lower().replace("ü", "ue").replace("-", "_").replace(" ", "_")
    v = v.replace("vh_", "vorhand_").replace("rh_", "rueckhand_")
    return v or None


def fehler_aus(v):
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in FEHLER_WERTE:
        return True
    if s in OK_WERTE:
        return False
    return None


def fehlerart(v):
    s = str(v or "").strip().lower()
    return s if fehler_aus(v) else None


# ------------------------------------------------------------------ Platzierung wie in der App (index.html, bewerteAufprall)
def bewerte_aufprall(o):
    bis = 1.37 - o["x"]
    urteil = "zu kurz" if bis > 0.9 else "halblang" if bis > 0.6 else "gut lang" if bis >= 0.1 else "zu lang"
    return urteil, bis


def platzierung_ttschlag(s):
    tp = (s.get("phasen") or {}).get("treffpunkt")
    for o in s.get("aufpralle") or []:
        if o.get("x") is not None and o["x"] > 0 and (tp is None or o.get("lokal", 0) >= tp):
            return bewerte_aufprall(o)[0]
    return None


# ------------------------------------------------------------------ Laden
def zuordnen(zeile):
    klein = {str(k).strip().lower(): v for k, v in zeile.items()}
    out = {}
    for feld, namen in FELDER.items():
        for n in namen:
            if n in klein and klein[n] not in (None, ""):
                out[feld] = klein[n]
                break
    return out


def lade(pfad):
    p = Path(pfad)
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".csv" or (not text.lstrip().startswith(("{", "["))):
        dialekt = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        zeilen = list(csv.DictReader(text.splitlines(), dialect=dialekt))
        return [normalisiere(zuordnen(z)) for z in zeilen], "csv"
    daten = json.loads(text)
    if isinstance(daten, dict) and "schlaege" in daten:
        return [normalisiere(zuordnen(s), s) for s in daten["schlaege"]], "ttschlag"
    if isinstance(daten, dict):
        for k in ("labels", "schlaege", "shots", "strokes", "daten"):
            if isinstance(daten.get(k), list):
                daten = daten[k]
                break
    if not isinstance(daten, list):
        sys.exit(f"Format von {pfad} nicht erkannt (erwartet: Liste von Schlägen oder {{'schlaege': [...]}}).")
    return [normalisiere(zuordnen(s), s) for s in daten], "json"


def normalisiere(f, roh=None):
    s = dict(f)
    s["schlagart"] = norm_schlagart(f.get("schlagart"))
    s["fehler"] = fehler_aus(f.get("ergebnis"))
    s["fehlerart"] = fehlerart(f.get("ergebnis"))
    if roh is not None and isinstance(roh, dict):
        if not s.get("platzierung") and roh.get("aufpralle") is not None:
            s["platzierung"] = platzierung_ttschlag(roh)
        sp = roh.get("spin") or {}
        if (sp.get("dein_ball") or {}).get("stufe"):
            s["spin"] = sp["dein_ball"]["stufe"]
            s["tempo_kmh"] = sp["dein_ball"].get("kmh")
        if (sp.get("zuspiel") or {}).get("stufe"):
            s["spin_zuspiel"] = sp["zuspiel"]["stufe"]
        s["beschriftet"] = roh.get("beschriftet", bool(s["schlagart"]))
    for k in ("zeit_s", "tempo_kmh"):
        try:
            s[k] = float(str(s[k]).replace(",", ".")) if s.get(k) not in (None, "") else None
        except ValueError:
            s[k] = None
    return s


# ------------------------------------------------------------------ Auswertung
def prozent(a, b):
    return f"{100 * a / b:.1f} %" if b else "–"


def tabelle(kopf, zeilen):
    out = ["| " + " | ".join(kopf) + " |", "|" + "|".join("---" for _ in kopf) + "|"]
    out += ["| " + " | ".join(str(z) for z in zeile) + " |" for zeile in zeilen]
    return "\n".join(out)


def verteilung(schlaege, schluessel, titel, namen=lambda x: x):
    c = Counter(schluessel(s) for s in schlaege)
    n = len(schlaege)
    z = [(namen(k), v, prozent(v, n)) for k, v in c.most_common()]
    return f"### {titel}\n\n" + tabelle([titel.split(" nach ")[-1], "Anzahl", "Anteil"], z), c


def fehlertabelle(schlaege, schluessel, kopf, namen=lambda x: x, mindest=1):
    g = defaultdict(lambda: [0, 0])
    for s in schlaege:
        if s["fehler"] is None:
            continue
        g[schluessel(s)][0] += 1
        g[schluessel(s)][1] += s["fehler"]
    zeilen = sorted(((namen(k), n, f, f / n) for k, (n, f) in g.items() if n >= mindest), key=lambda z: -z[3])
    return tabelle([kopf, "bewertet", "Fehler", "Fehlerquote"], [(a, n, f, f"{100 * q:.1f} %") for a, n, f, q in zeilen]), zeilen


def auswerten(schlaege, quelle, erwartet=None, name="Match"):
    n = len(schlaege)
    teile = [f"# Matchanalyse {name}\n", f"Quelle: `{quelle}` · **{n} Schläge**"]
    hinweise = []
    if erwartet and n != erwartet:
        hinweise.append(f"Erwartet waren {erwartet} Schläge, die Datei enthält {n} (Differenz {n - erwartet:+d}).")

    mit_art = [s for s in schlaege if s["schlagart"]]
    ohne = n - len(mit_art)
    if ohne:
        hinweise.append(f"{ohne} Schläge ({prozent(ohne, n)}) ohne Schlagart-Label.")

    # Verteilungen
    teile.append("\n## Verteilung\n")
    t, arten = verteilung(schlaege, lambda s: s["schlagart"], "Schläge nach Schlagart", artname)
    teile.append(t)
    t, seiten = verteilung(schlaege, lambda s: seite(s["schlagart"]), "Schläge nach Seite")
    teile.append("\n" + t)
    t, _ = verteilung(schlaege, lambda s: technik(s["schlagart"]), "Schläge nach Technik")
    teile.append("\n" + t)
    if any(s.get("ballsituation") for s in schlaege):
        t, _ = verteilung(schlaege, lambda s: (s.get("ballsituation") or "–").replace("_", " "), "Schläge nach Ballsituation")
        teile.append("\n" + t)
    if any(s.get("spieler") for s in schlaege):
        t, _ = verteilung(schlaege, lambda s: s.get("spieler") or "–", "Schläge nach Spieler")
        teile.append("\n" + t)
    if any(s.get("spin") for s in schlaege):
        t, _ = verteilung([s for s in schlaege if s.get("spin")], lambda s: s["spin"], "Eigene Bälle nach Spin-Stufe")
        teile.append("\n" + t)

    # Fehlerquoten
    bewertet = [s for s in schlaege if s["fehler"] is not None]
    teile.append("\n## Fehlerquoten\n")
    if not bewertet:
        teile.append("_Keine Ergebnis-/Fehler-Spalte erkannt – Fehlerquoten nicht berechenbar._ "
                     "Spalte `ergebnis` (z. B. `treffer` / `fehler` / `netz` / `aus`) ergänzen.")
        hinweise.append("Keine Fehler-Labels gefunden – Fehlerquoten fehlen.")
    else:
        f_ges = sum(s["fehler"] for s in bewertet)
        teile.append(f"Gesamt: **{f_ges} Fehler bei {len(bewertet)} bewerteten Schlägen = {prozent(f_ges, len(bewertet))}**\n")
        t, z_art = fehlertabelle(bewertet, lambda s: s["schlagart"], "Schlagart", artname)
        teile.append(t)
        t, _ = fehlertabelle(bewertet, lambda s: seite(s["schlagart"]), "Seite")
        teile.append("\n" + t)
        if any(s.get("ballsituation") for s in bewertet):
            t, _ = fehlertabelle(bewertet, lambda s: (s.get("ballsituation") or "–").replace("_", " "), "Ballsituation")
            teile.append("\n" + t)
        arten_f = Counter(s["fehlerart"] for s in bewertet if s["fehler"] and s["fehlerart"] not in (None, "fehler", "f", "1", "x", "ja", "true"))
        if arten_f:
            teile.append("\n**Fehlerarten:** " + ", ".join(f"{k} {v}×" for k, v in arten_f.most_common()))
        # Auffälligkeiten: Schlagarten deutlich über dem Schnitt (mind. 10 bewertete Schläge)
        q_ges = f_ges / len(bewertet)
        for a, nn, f, q in z_art:
            if nn >= 10 and q >= q_ges + 0.10:
                hinweise.append(f"{a}: Fehlerquote {100 * q:.0f} % ({f}/{nn}) liegt deutlich über dem Schnitt ({100 * q_ges:.0f} %).")
            if nn >= 10 and q <= q_ges - 0.10:
                hinweise.append(f"{a}: sehr stabil, nur {100 * q:.0f} % Fehler ({f}/{nn}).")

    # Platzierung
    pl = [s.get("platzierung") for s in schlaege if s.get("platzierung")]
    if pl:
        teile.append("\n## Platzierung (eigene Bälle beim Gegner)\n")
        c = Counter(pl)
        teile.append(tabelle(["Länge", "Anzahl", "Anteil"], [(k, v, prozent(v, len(pl))) for k, v in c.most_common()]))
        kurz = c.get("zu kurz", 0) + c.get("halblang", 0)
        if kurz / len(pl) > 0.4:
            hinweise.append(f"{prozent(kurz, len(pl))} der eigenen Bälle landen kurz/halblang – Länge ist ein Ansatzpunkt.")

    # Verlauf
    if any(s.get("satz") for s in schlaege):
        teile.append("\n## Verlauf nach Satz\n")
        g = defaultdict(list)
        for s in schlaege:
            g[str(s.get("satz") or "–")].append(s)
        z = []
        for k in sorted(g, key=lambda x: (len(x), x)):
            b = [s for s in g[k] if s["fehler"] is not None]
            z.append((k, len(g[k]), prozent(sum(s["fehler"] for s in b), len(b)) if b else "–",
                      artname(Counter(s["schlagart"] for s in g[k]).most_common(1)[0][0])))
        teile.append(tabelle(["Satz", "Schläge", "Fehlerquote", "häufigste Schlagart"], z))
    elif all(s.get("zeit_s") is not None for s in schlaege) and n >= 30 and bewertet:
        teile.append("\n## Verlauf (Drittel des Matches)\n")
        ger = sorted(schlaege, key=lambda s: s["zeit_s"])
        d = len(ger) // 3
        z = []
        for i, teil in enumerate((ger[:d], ger[d:2 * d], ger[2 * d:]), 1):
            b = [s for s in teil if s["fehler"] is not None]
            z.append((f"{i}. Drittel", len(teil), prozent(sum(s["fehler"] for s in b), len(b)) if b else "–"))
        teile.append(tabelle(["Abschnitt", "Schläge", "Fehlerquote"], z))

    if any(s.get("ballwechsel") for s in schlaege):
        rw = Counter(str(s["ballwechsel"]) for s in schlaege)
        laengen = sorted(rw.values())
        teile.append(f"\n## Ballwechsel\n\n{len(rw)} Ballwechsel · Ø {sum(laengen) / len(laengen):.1f} Schläge · "
                     f"Median {laengen[len(laengen) // 2]} · längster {laengen[-1]}")

    # Seitenverhältnis als Auffälligkeit
    vh, rh = seiten.get("Vorhand", 0), seiten.get("Rückhand", 0)
    if vh + rh:
        hinweise.append(f"Vorhand/Rückhand-Verhältnis {vh}:{rh} ({prozent(vh, vh + rh)} Vorhand).")
    if arten:
        top, tn = arten.most_common(1)[0]
        hinweise.append(f"Häufigste Schlagart: {artname(top)} mit {tn} Schlägen ({prozent(tn, n)}).")

    teile.insert(2, "\n## Auffälligkeiten\n\n" + ("\n".join(f"- {h}" for h in hinweise) or "- keine"))
    return "\n".join(teile) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("datei", help=".ttschlag, .json oder .csv mit den Labels")
    ap.add_argument("-o", "--ausgabe", help="Bericht als Markdown speichern (sonst Ausgabe im Terminal)")
    ap.add_argument("--erwartet", type=int, default=None, help="erwartete Anzahl Schläge, z. B. 369")
    ap.add_argument("--name", default="Match 2")
    a = ap.parse_args()
    schlaege, art = lade(a.datei)
    if not schlaege:
        sys.exit("Keine Schläge in der Datei gefunden.")
    bericht = auswerten(schlaege, f"{Path(a.datei).name} ({art})", a.erwartet, a.name)
    if a.ausgabe:
        Path(a.ausgabe).write_text(bericht, encoding="utf-8")
        print(f"Bericht gespeichert: {a.ausgabe}")
    else:
        print(bericht)


if __name__ == "__main__":
    main()
