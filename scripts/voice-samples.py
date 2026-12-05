"""Erzeugt Stimmproben (proben/*.mp3 + proben/index.html) aus proben.json."""
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprechtext import sprechbar  # noqa: E402
import stimme  # noqa: E402

ROOT = stimme.ROOT
OUT = os.path.join(ROOT, "proben")


def main():
    with open(os.path.join(ROOT, "proben.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    os.makedirs(OUT, exist_ok=True)
    text = sprechbar(cfg["text"])
    print("Probetext:", text)
    rows = []
    for p in cfg["proben"]:
        dest = os.path.join(OUT, p["key"] + ".mp3")
        try:
            stimme.speak(p, text, dest)
            rows.append(p)
            print("  ✓", p["key"])
        except Exception as e:
            print("  ✗", p["key"], e)
    items = "".join(
        f'<section><h2>{i + 1}. {html.escape(p["label"])}</h2>'
        f'<audio controls preload="none" src="{p["key"]}.mp3"></audio>'
        f'<p class="k">Kennwort: <b>{html.escape(p["key"])}</b></p></section>'
        for i, p in enumerate(rows))
    page = f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Speckflagge – Stimmproben</title>
<style>body{{font:17px/1.5 Georgia,serif;background:#F3EDE0;color:#1E1B16;max-width:640px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:30px;margin:0 0 6px}}p.i{{font-style:italic;color:#555;border-bottom:3px double #1E1B16;padding-bottom:16px}}
section{{border-bottom:1px solid #CFC5B1;padding:16px 0}}h2{{font-size:19px;margin:0 0 10px}}audio{{width:100%}}
.k{{font:600 12px -apple-system,sans-serif;letter-spacing:1px;text-transform:uppercase;color:#776F61;margin:8px 0 0}}</style></head>
<body><h1>Stimmproben</h1><p class="i">Alle sprechen denselben Text. Sag einfach, welche Nummer dir am besten gefällt.</p>{items}</body></html>"""
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
