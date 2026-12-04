"""Speckflagge – spricht neue Meldungen mit einer natürlichen deutschen KI-Stimme (Piper) ein.

Läuft in GitHub Actions nach dem Sammeln der Nachrichten:
  python scripts/make-audio.py <modell.onnx>

- Pro Meldung eine kurze Datei (Titel + Anreißer) für Storys und Vorlesen
- Bei Meldungen mit Volltext (Polizei, Feuerwehr) zusätzlich eine lange Datei
- Schon vorhandene Dateien werden von der Live-Seite übernommen statt neu erzeugt
- Ergebnis: audio/*.mp3 und die Felder "audio" / "audioFull" in data/news.json
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave

try:
    from piper_tts import PiperVoice
except ImportError:  # ältere Versionen
    from piper import PiperVoice

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "news.json")
OUT = os.path.join(ROOT, "audio")
SITE = (os.environ.get("SITE_URL") or "").rstrip("/")
BUDGET_S = int(os.environ.get("AUDIO_BUDGET_S", "600"))  # max. Rechenzeit pro Lauf
INTRO_TEXT = "Speckflagge. Die Nachrichten aus Bremen."


def first_sentences(t, limit=260):
    t = (t or "").strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    p = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: p + 1] if p > 80 else re.sub(r"\s+\S*$", "", cut) + " …"


def speakable(t):
    """Text für die Stimme glätten (Links, Aufzählungszeichen, Polizei-Kürzel)."""
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\bNr\.?:?\s*\d+\b", "", t)
    t = re.sub(r"-{2,}", " ", t)
    t = re.sub(r"\bOT\b", "Ortsteil", t)
    t = re.sub(r"\bca\.", "circa", t)
    t = re.sub(r"\bz\.\s?B\.", "zum Beispiel", t)
    t = re.sub(r"\bu\.\s?a\.", "unter anderem", t)
    t = re.sub(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", r"\1.\2.\3", t)
    t = re.sub(r"[•·▪►]", ",", t)
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\.\s*\.", ".", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def name_for(prefix, text):
    return f"{prefix}-{hashlib.sha1(text.encode('utf-8')).hexdigest()[:10]}.mp3"


def fetch_existing(name, dest):
    if not SITE:
        return False
    try:
        with urllib.request.urlopen(f"{SITE}/audio/{name}", timeout=8) as r:
            if r.status != 200:
                return False
            data = r.read()
        if len(data) < 1000:
            return False
        with open(dest, "wb") as f:
            f.write(data)
        return True
    except Exception:
        return False


def to_mp3(wav_path, dest):
    """WAV → MP3 (mono, 56 kbit/s) mit lameenc; ffmpeg nur als Notlösung."""
    try:
        import lameenc
    except ImportError:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path,
                        "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "56k", dest], check=True)
        return
    with wave.open(wav_path, "rb") as wf:
        rate, ch, frames = wf.getframerate(), wf.getnchannels(), wf.readframes(wf.getnframes())
    enc = lameenc.Encoder()
    enc.set_bit_rate(56)
    enc.set_in_sample_rate(rate)
    enc.set_channels(ch)
    enc.set_quality(2)
    with open(dest, "wb") as f:
        f.write(enc.encode(frames) + enc.flush())


def synth(voice, text, dest):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wf:
            voice.synthesize_wav(text, wf)
        to_mp3(wav_path, dest)
    finally:
        os.unlink(wav_path)


def main():
    model = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    voice = PiperVoice.load(model)
    start = time.time()
    made = reused = skipped = 0

    def ensure(prefix, text):
        nonlocal made, reused, skipped
        text = speakable(text)
        if not text:
            return None
        name = name_for(prefix, text)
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
            synth(voice, text, dest)
            made += 1
            return "audio/" + name
        except Exception as e:  # einzelne Fehler dürfen den Lauf nicht stoppen
            print("  Fehler bei", prefix, e)
            return None

    ensure("intro", INTRO_TEXT)
    data["intro"] = "audio/" + name_for("intro", speakable(INTRO_TEXT))

    # Neueste zuerst, damit bei knapper Zeit die aktuellen Meldungen Ton haben
    for it in data.get("items", []):
        short = f"{it['title']}. {first_sentences(it.get('summary', ''), 220)}"
        a = ensure(it["id"], short)
        if a:
            it["audio"] = a
        if it.get("text"):
            full = f"{it['title']}. {it['text'][:4000]}"
            b = ensure(it["id"] + "-voll", full)
            if b:
                it["audioFull"] = b

    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"Ton: {made} neu eingesprochen, {reused} übernommen, {skipped} übersprungen "
          f"({time.time() - start:.0f} s)")


if __name__ == "__main__":
    main()
