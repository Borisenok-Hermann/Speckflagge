"""Speckflagge – spricht neue Meldungen mit einer natürlichen deutschen KI-Stimme (Piper) ein.

Läuft in GitHub Actions nach dem Sammeln der Nachrichten:
  python scripts/make-audio.py

- Stimme und Klang: stimme.json
- Zahlen, Datum, Uhrzeit, Telefonnummern werden vorher ausgeschrieben (sprechtext.py)
- Pro Meldung eine kurze Datei (Titel + Anreißer) für Storys und Vorlesen,
  bei Volltext-Meldungen (Polizei, Feuerwehr, Zoll) zusätzlich eine lange Datei
- Schon vorhandene Dateien werden von der Live-Seite übernommen statt neu erzeugt
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprechtext import sprechbar  # noqa: E402
import stimme  # noqa: E402

ROOT = stimme.ROOT
DATA = os.path.join(ROOT, "data", "news.json")
OUT = os.path.join(ROOT, "audio")
SITE = (os.environ.get("SITE_URL") or "").rstrip("/")
BUDGET_S = int(os.environ.get("AUDIO_BUDGET_S", "600"))
INTRO_TEXT = "Moin! Hier ist die Speckflagge mit den Nachrichten aus Bremen."


def first_sentences(t, limit=260):
    t = (t or "").strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    p = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: p + 1] if p > 80 else re.sub(r"\s+\S*$", "", cut) + " …"


def fetch_existing(name, dest):
    if not SITE:
        return False
    try:
        with urllib.request.urlopen(f"{SITE}/audio/{name}", timeout=8) as r:
            data = r.read() if r.status == 200 else b""
        if len(data) < 1000:
            return False
        with open(dest, "wb") as f:
            f.write(data)
        return True
    except Exception:
        return False


def main():
    with open(os.path.join(ROOT, "stimme.json"), encoding="utf-8") as f:
        cfg = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    voice_key = json.dumps(cfg, sort_keys=True)
    os.makedirs(OUT, exist_ok=True)
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    stimme.load(cfg["voice"])
    start = time.time()
    made = reused = skipped = 0

    def ensure(prefix, raw):
        nonlocal made, reused, skipped
        text = sprechbar(raw)
        if not text:
            return None
        name = f"{prefix}-{hashlib.sha1((voice_key + text).encode('utf-8')).hexdigest()[:10]}.mp3"
        dest = os.path.join(OUT, name)
        if os.path.exists(dest):
            return "audio/" + name
        if fetch_existing(name, dest):
            reused += 1
            return "audio/" + name
        if time.time() - start > BUDGET_S:
            skipped += 1
            return None
        try:
            stimme.speak(cfg, text, dest)
            made += 1
            return "audio/" + name
        except Exception as e:  # einzelne Fehler dürfen den Lauf nicht stoppen
            print("  Fehler bei", prefix, e)
            return None

    data["intro"] = ensure("intro", INTRO_TEXT) or ""

    # Neueste zuerst, damit bei knapper Zeit die aktuellen Meldungen Ton haben
    for it in data.get("items", []):
        a = ensure(it["id"], f"{it['title']}. {first_sentences(it.get('summary', ''), 220)}")
        if a:
            it["audio"] = a
        if it.get("text"):
            b = ensure(it["id"] + "-voll", f"{it['title']}. {it['text'][:4000]}")
            if b:
                it["audioFull"] = b

    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"Ton ({cfg['voice']}): {made} neu eingesprochen, {reused} übernommen, {skipped} übersprungen "
          f"({time.time() - start:.0f} s)")


if __name__ == "__main__":
    main()
