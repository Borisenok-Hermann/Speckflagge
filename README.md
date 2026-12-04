# Speckflagge – Nachrichten aus Bremen

Web-App fürs iPhone, die alle 30 Minuten Bremer Nachrichten sammelt und sie
**zum Lesen** oder **als Video-Story** (mit Vorlesestimme) zeigt.

## Was die App kann
- Sammelt Meldungen von **buten un binnen** (Nachrichten, Sport, Videos) und der **Polizei Bremen**
- Leseansicht mit großer Schrift (A−/A+), Vorlesen, Merken, Teilen
- **Video-Storys**: jede Meldung als animierte Story mit Bild und deutscher Vorlesestimme
  (antippen = weiter, gedrückt halten = Pause, nach unten wischen = schließen)
- **Echte Videos**: wenn die Quelle eine Videodatei anbietet, läuft sie direkt in der App, sonst Link zum Original
- Suche, Rubriken, offline lesbar, als App auf den Home-Bildschirm legbar

## So läuft es
1. GitHub Actions (`.github/workflows/news.yml`) startet alle 30 Minuten
2. `scripts/fetch-news.mjs` holt die Feeds aus `sources.json` → `data/news.json`
3. Die fertige, **verschleierte** App aus `public/` wird zusammen mit den Nachrichten auf GitHub Pages veröffentlicht

## Einrichten (einmalig)
Repo → **Settings → Pages → Source: „GitHub Actions“**. Danach unter **Actions** den
Workflow „Nachrichten sammeln & veröffentlichen“ einmal per „Run workflow“ starten.

Auf dem iPhone in Safari öffnen → Teilen → **Zum Home-Bildschirm**.

## Quellen ändern
`sources.json` bearbeiten. Bei Zeitungsartikeln zeigt die App nur Überschrift und Anreißer
und verlinkt aufs Original (Urheberrecht). Volltext nur bei amtlichen Pressemitteilungen.

## Kopierschutz (wie bei Fixora)
`public/` ist die **gebaute, unleserliche** Fassung der App. Der lesbare Quellcode liegt
**verschlüsselt** in `quelle.enc`, der frühere Verlauf in `historie.enc`.
Der Schlüssel liegt **nur beim Besitzer** – nicht auf GitHub.

So wird geändert:

```bash
export QUELLE_KEY='…'            # Schlüssel vom Besitzer
bash build/entschluesseln.sh     # -> app/ (lesbar, wird nie committet)
# … app/ bearbeiten und testen (npm run build -> dist/) …
bash build/veroeffentlichen.sh   # baut public/ + verschlüsselt quelle.enc neu
git add -A && git commit -m "…" && git push
```

Vor jeder Änderung den neuesten Stand holen.

## Lokal testen
```
npm run fetch                    # Nachrichten holen
mkdir -p dist && cp -r public/. dist/ && cp data/news.json dist/
npx --yes serve dist
```
