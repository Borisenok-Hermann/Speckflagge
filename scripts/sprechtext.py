"""Macht Nachrichtentext sprechbar: Datum, Uhrzeit, Telefonnummern, Alter, Zahlen und
Abkürzungen werden so ausgeschrieben, wie man sie vorliest.

    from sprechtext import sprechbar
    sprechbar("Am 01.12.2026 gegen 07:30 Uhr …")
"""
import re

from num2words import num2words

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]
MONAT_RE = "|".join(MONATE)
ZIFFERN = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun"]


def zahl(n):
    return num2words(int(n), lang="de")


def ordnung(n):
    """1 → ersten (Form nach „am“, „vom“, „bis zum“ – in Meldungen fast immer passend)"""
    return num2words(int(n), lang="de", to="ordinal") + "n"


def jahr(j):
    j = int(j)
    if j < 100:
        j += 2000
    return num2words(j, lang="de", to="year")


def ziffernweise(s):
    gruppen = re.split(r"[\s/\-–]+", s)
    return ", ".join(" ".join(ZIFFERN[int(c)] for c in g if c.isdigit()) for g in gruppen if g)


ABK = [
    (r"\bHbf\.?", "Hauptbahnhof"), (r"\bBf\.", "Bahnhof"), (r"\bStr\.", "Straße"),
    (r"\bstr\.", "straße"), (r"\bNr\.", "Nummer"), (r"\bca\.", "circa"), (r"\bz\.\s?B\.", "zum Beispiel"),
    (r"\bu\.\s?a\.", "unter anderem"), (r"\bbzw\.", "beziehungsweise"), (r"\bggf\.", "gegebenenfalls"),
    (r"\bsog\.", "sogenannte"), (r"\bdt\.", "deutsche"), (r"\binsb\.", "insbesondere"),
    (r"\bStd\.", "Stunden"), (r"\bMin\.", "Minuten"), (r"\bMio\.", "Millionen"), (r"\bMrd\.", "Milliarden"),
    (r"\bkm/h\b", "Kilometer pro Stunde"), (r"\bkm\b", "Kilometer"), (r"\bm²", "Quadratmeter"),
    (r"\bkg\b", "Kilogramm"), (r"\bOT\b", "Ortsteil"), (r"\bBAB\b", "Autobahn"),
    (r"\bPkw\b", "P K W"), (r"\bPKW\b", "P K W"), (r"\bLkw\b", "L K W"), (r"\bLKW\b", "L K W"),
    (r"\bKfz\b", "K F Z"), (r"\bE-Scooter", "E-Scooter"), (r"\bBPOL\b", "Bundespolizei"),
    (r"\bZOLL\b", "Zoll"), (r"\bFKS\b", "Finanzkontrolle Schwarzarbeit"), (r"\bHZA\b", "Hauptzollamt"),
    (r"\bSV Werder\b", "Werder"), (r"€", " Euro"), (r"%", " Prozent"), (r"&", " und "),
]


def sprechbar(t):
    t = t or ""
    t = re.sub(r"https?://\S+|www\.\S+|\S+@\S+\.\w+", "", t)
    t = re.sub(r"\bNr\.?:?\s*\d+\b", "", t)            # Polizei-Meldungsnummern
    t = re.sub(r"-{2,}", " ", t)

    # Telefonnummern: 0421/362-3888, 0471 953-4444 → Ziffern einzeln
    t = re.sub(r"\b0\d{2,5}(?:\s?[/\-–]\s?|\s)\d{2,}(?:[\-–\s]\d{1,})*\b",
               lambda m: ziffernweise(m.group(0)), t)

    # Zeiträume: 13.-14.11.26 → dreizehnten bis vierzehnten November zweitausendsechsundzwanzig
    t = re.sub(r"\b(\d{1,2})\.\s?[-–]\s?(\d{1,2})\.(\d{1,2})\.(\d{2,4})\b",
               lambda m: f"{ordnung(m[1])} bis {ordnung(m[2])} {MONATE[int(m[3]) - 1]} {jahr(m[4])}", t)
    # Datum 01.12.2026 / 1.12.26
    t = re.sub(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b",
               lambda m: f"{ordnung(m[1])} {MONATE[int(m[2]) - 1]} {jahr(m[3])}"
               if 1 <= int(m[2]) <= 12 and 1 <= int(m[1]) <= 31 else m[0], t)
    # Datum ohne Jahr: 24.12. → vierundzwanzigsten Dezember
    t = re.sub(r"\b(\d{1,2})\.(\d{1,2})\.(?!\d)",
               lambda m: f"{ordnung(m[1])} {MONATE[int(m[2]) - 1]}"
               if 1 <= int(m[2]) <= 12 and 1 <= int(m[1]) <= 31 else m[0], t)
    # 1. Dezember (2026)
    t = re.sub(rf"\b(\d{{1,2}})\.\s*({MONAT_RE})(?:\s+(\d{{4}}))?",
               lambda m: f"{ordnung(m[1])} {m[2]}" + (f" {jahr(m[3])}" if m[3] else ""), t)

    # Uhrzeit: 07:30 Uhr / 7.30 Uhr → sieben Uhr dreißig; 18 Uhr bleibt
    def uhr(m):
        h, mi = int(m[1]), int(m[2])
        return f"{zahl(h)} Uhr" + (f" {zahl(mi)}" if mi else "")
    t = re.sub(r"\b(\d{1,2})[:.](\d{2})\s*Uhr\b", uhr, t)
    t = re.sub(r"\b(\d{1,2})[:.](\d{2})\b(?=\s*(?:bis|und|[-–]))", lambda m: uhr(m).replace(" Uhr", " Uhr"), t)

    # Alter: 62-Jährigen, 17-jährige → zweiundsechzigjährigen
    t = re.sub(r"\b(\d{1,3})\s?-\s?([Jj]ährig\w*)", lambda m: zahl(m[1]) + m[2].lower(), t)
    # 1,8 Tonnen → eins Komma acht
    t = re.sub(r"\b(\d+),(\d+)\b", lambda m: f"{zahl(m[1])} Komma {' '.join(ZIFFERN[int(c)] for c in m[2])}", t)
    # Tausenderpunkte: 3.500 → 3500
    t = re.sub(r"\b(\d{1,3}(?:\.\d{3})+)\b(?!\.\d)", lambda m: m[1].replace(".", ""), t)
    # Autobahnen: A 27 / A27 → A siebenundzwanzig
    t = re.sub(r"\bA\s?(\d{1,3})\b", lambda m: f"A {zahl(m[1])}", t)

    for muster, ersatz in ABK:
        t = re.sub(muster, ersatz, t)

    # übrige Zahlen ausschreiben (Ordnungszahl, wenn ein Punkt + kleingeschriebenes Wort folgt? zu unsicher → Grundzahl)
    t = re.sub(r"\b\d{1,9}\b", lambda m: zahl(m[0]), t)

    t = re.sub(r"[•·▪►]", ",", t)
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\.\s*\.", ".", t)
    t = re.sub(r"\s+([,.!?])", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()


if __name__ == "__main__":
    for s in [
        "Die Beamten wurden am Dienstagmorgen, 1. Dezember, kurz nach 7 Uhr zur Kreuzung gerufen.",
        "Zeit: 13.-14.11.26 Ort: Bremen-Mitte, OT Bahnhofsvorstadt",
        "Am 01.12.2026 gegen 07:30 Uhr wurde ein 62-Jähriger in der Hamburger Str. von einem Lkw erfasst.",
        "Hinweise unter 0471/953-4444 oder 0421 362-3888.",
        "Über 3.500 Strafverfahren, Schaden von 17 Mio. Euro, 1,8 Tonnen Kokain, 24.12. ab 18 Uhr.",
        "Unfall auf der A27 zwischen 14:00 und 15:30 Uhr, Tempo 120 km/h, 75 % der Fälle.",
        "Am 24. Dezember 2026 ist das Büro geschlossen. Hbf. Bremen, Gleis 3.",
    ]:
        print(sprechbar(s))
