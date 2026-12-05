// Speckflagge – sammelt Bremer Nachrichten aus den Feeds in sources.json
// und schreibt sie nach data/news.json. Läuft in GitHub Actions (Node 20+), ohne Zusatzpakete.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const ROOT = new URL('..', import.meta.url);
const OUT = new URL('data/news.json', ROOT);
const UA = 'Mozilla/5.0 (compatible; Speckflagge/1.0; +https://github.com/Borisenok-Hermann/Speckflagge)';
const MAX_AGE_DAYS = 7;
const MAX_ITEMS = 150;
const MAX_ENRICH = 80;

// ---------- Hilfsfunktionen ----------
const NAMED = {
  amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', auml: 'ä', ouml: 'ö', uuml: 'ü',
  Auml: 'Ä', Ouml: 'Ö', Uuml: 'Ü', szlig: 'ß', euro: '€', ndash: '–', mdash: '—', hellip: '…',
  bdquo: '„', ldquo: '“', rdquo: '”', lsquo: '‘', rsquo: '’', sbquo: '‚', laquo: '«', raquo: '»',
  eacute: 'é', egrave: 'è', aacute: 'á', agrave: 'à', ccedil: 'ç', deg: '°', middot: '·', shy: ''
};
export function decode(s = '') {
  return s
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(+d))
    .replace(/&([a-z]+);/gi, (m, n) => (n in NAMED ? NAMED[n] : m));
}
const uncdata = (s = '') => s.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1');
export function stripHtml(html = '') {
  return decode(
    uncdata(html)
      .replace(/<(script|style)[\s\S]*?<\/\1>/gi, '')
      .replace(/<br\s*\/?>/gi, '\n')
      .replace(/<\/(p|div|li|h\d)>/gi, '\n')
      .replace(/<[^>]+>/g, '')
  )
    .replace(/[ \t ]+/g, ' ')
    .replace(/ *\n */g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}
function tag(block, names) {
  for (const n of names) {
    const re = new RegExp(`<${n}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/${n}>`, 'i');
    const m = block.match(re);
    if (m && m[1].trim()) return uncdata(m[1]).trim();
  }
  return '';
}
function attr(block, tagName, attrName, filter) {
  const re = new RegExp(`<${tagName}\\b[^>]*>`, 'gi');
  for (const m of block.matchAll(re)) {
    const t = m[0];
    if (filter && !filter(t)) continue;
    const a = t.match(new RegExp(`${attrName}\\s*=\\s*["']([^"']+)["']`, 'i'));
    if (a) return decode(a[1]);
  }
  return '';
}

export function parseFeed(xml) {
  const items = [];
  for (const m of xml.matchAll(/<(item|entry)\b[\s\S]*?<\/\1>/gi)) {
    const b = m[0];
    const title = stripHtml(tag(b, ['title']));
    let link = tag(b, ['link']);
    if (!link || link.startsWith('<')) {
      link = attr(b, 'link', 'href', (t) => !/rel=["'](?!alternate)/i.test(t));
    }
    link = decode(link.trim());
    const date = tag(b, ['pubDate', 'published', 'updated', 'dc:date']);
    const summary = stripHtml(tag(b, ['description', 'summary']));
    const content = stripHtml(tag(b, ['content:encoded', 'content']));
    const image =
      attr(b, 'enclosure', 'url', (t) => /type=["']image/i.test(t)) ||
      attr(b, 'media:content', 'url', (t) => !/type=["']video/i.test(t)) ||
      attr(b, 'media:thumbnail', 'url');
    const video =
      attr(b, 'enclosure', 'url', (t) => /type=["']video/i.test(t)) ||
      attr(b, 'media:content', 'url', (t) => /type=["']video/i.test(t));
    if (title && link) items.push({ title, link, date, summary, content, image, video });
  }
  return items;
}

async function get(url, ms = 10000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);
  try {
    const r = await fetch(url, { headers: { 'User-Agent': UA, Accept: '*/*' }, signal: ctrl.signal, redirect: 'follow' });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.text();
  } finally {
    clearTimeout(timer);
  }
}

function meta(html, prop) {
  const a = html.match(new RegExp(`<meta[^>]+(?:property|name)=["']${prop}["'][^>]*content=["']([^"']+)["']`, 'i'));
  if (a) return decode(a[1]);
  const b = html.match(new RegExp(`<meta[^>]+content=["']([^"']+)["'][^>]*(?:property|name)=["']${prop}["']`, 'i'));
  return b ? decode(b[1]) : '';
}

export function findVideo(html) {
  const clean = html.replace(/\\\//g, '/').replace(/\\u002F/gi, '/');
  const mp4 = [...new Set(clean.match(/https?:\/\/[^"'\s<>\\]+?\.mp4/gi) || [])];
  const hls = [...new Set(clean.match(/https?:\/\/[^"'\s<>\\]+?\.m3u8/gi) || [])];
  const pick = (list) => list.find((u) => /1280|1920|hd|_l\b|xl/i.test(u)) || list[list.length - 1] || '';
  return pick(mp4) || pick(hls) || meta(html, 'og:video:secure_url') || meta(html, 'og:video') || '';
}

async function enrich(item) {
  try {
    const html = await get(item.link, 8000);
    item.image ||= meta(html, 'og:image');
    const desc = meta(html, 'og:description');
    if (desc && desc.length > (item.summary || '').length) item.summary = desc;
    if (item.type === 'video' || /\/videos?\//.test(item.link)) item.video ||= findVideo(html);
  } catch (e) {
    console.warn('  Anreichern fehlgeschlagen:', item.link, e.message);
  }
}

async function pool(list, n, fn) {
  let i = 0;
  await Promise.all(Array.from({ length: n }, async () => { while (i < list.length) await fn(list[i++]); }));
}

// "POL-HB: Nr.: 0760 --Titel--", "FW-HB: Titel", "POL-Bremerhaven: Titel" → "Titel"
function cleanTitle(t) {
  return t
    .replace(/^[A-ZÄÖÜ]{2,5}-[A-Za-zÄÖÜäöü]+:\s*/, '')
    .replace(/^(FW|POL|BPOL|HZA|ZOLL)[ -][A-Za-zÄÖÜäöü-]+:\s*/, '')
    .replace(/^Nr\.?:?\s*\d+\s*/i, '')
    .replace(/^-+\s*|\s*-+$/g, '')
    .trim();
}

// Darf die Seite in einem Fenster (iframe) in der App angezeigt werden?
const frameCache = new Map();
async function frameable(url) {
  const host = new URL(url).host;
  if (frameCache.has(host)) return frameCache.get(host);
  let ok = false;
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 8000);
    const r = await fetch(url, { headers: { 'User-Agent': UA }, signal: ctrl.signal, redirect: 'follow' });
    clearTimeout(t);
    const xfo = (r.headers.get('x-frame-options') || '').toLowerCase();
    const csp = (r.headers.get('content-security-policy') || '').toLowerCase();
    const fa = (csp.match(/frame-ancestors([^;]*)/) || [])[1];
    ok = r.ok && !xfo && (fa === undefined || /\*|https:(?!\/)/.test(fa) || fa.includes('github.io'));
    console.log(`  Einbetten ${host}: ${ok ? 'erlaubt' : 'gesperrt'} (XFO="${xfo}", frame-ancestors="${(fa || '').trim()}")`);
  } catch (e) {
    console.warn(`  Einbetten ${host}: unbekannt (${e.message})`);
  }
  frameCache.set(host, ok);
  return ok;
}

function cleanPolice(text) {
  return text
    .replace(/^[^\n]{0,80}\[Newsroom\]\s*/i, '')
    .replace(/^[^()\n]{1,40}\(ots\)[\s\u00a0]*[-–—]?[\s\u00a0]*/i, '')
    .replace(/Lesen Sie hier weiter\.*/gi, '')
    .replace(/Original-Content von:[\s\S]*$/i, '')
    .replace(/Rückfragen bitte an:[\s\S]*$/i, '')
    .replace(/(^|\n)\s*(Polizei|Feuerwehr|Ortspolizeibehörde) [A-ZÄÖÜa-zäöü]+\s*\n?\s*Pressestelle[\s\S]*$/i, '')
    .trim();
}

// Presseportal-Feeds enthalten nur den Anfang („…“) → vollständigen Text von der Meldungsseite holen
export function presseportalText(html) {
  let body = html;
  const h1 = body.search(/<h1[\s>]/i);
  if (h1 >= 0) body = body.slice(h1);
  const stop = body.search(/Rückfragen bitte an|Original-Content von|<footer/i);
  if (stop > 0) body = body.slice(0, stop);
  const paras = [...body.matchAll(/<p[^>]*>([\s\S]*?)<\/p>/gi)]
    .map((m) => stripHtml(m[1]).replace(/[ \t]+/g, ' ').trim())
    .filter((t) => t.length > 1 && !/^(Bild|Foto|Download|Teilen|Drucken|PDF)\b/i.test(t) && !/cookie|javascript/i.test(t));
  let txt = [...new Set(paras)].join('\n\n');
  const ots = txt.search(/[^\n]{0,40}\(ots\)/);   // Meldung beginnt mit „Ort (ots) -“
  if (ots >= 0) txt = txt.slice(ots);
  return cleanPolice(txt);
}
const truncated = (t) => !t || /(\.\.\.|…)\s*$/.test(t.trim()) || t.length < 200;

async function loadPrevious() {
  const map = new Map();
  if (!process.env.SITE_URL) return map;
  try {
    const old = JSON.parse(await get(process.env.SITE_URL.replace(/\/$/, '') + '/news.json'));
    for (const it of old.items || []) if (it.text && !truncated(it.text)) map.set(it.link, it.text);
  } catch {}
  return map;
}

async function completeTexts(items) {
  const prev = await loadPrevious();
  let reused = 0, fetched = 0, failed = 0;
  const todo = items.filter((x) => x.text !== '' && x._full && /presseportal\.de/.test(x.link));
  await pool(todo, 4, async (x) => {
    if (prev.has(x.link)) { x.text = cleanPolice(prev.get(x.link)); reused++; return; }
    if (!truncated(x.text)) return;
    try {
      const t = presseportalText(await get(x.link, 10000));
      if (t.length > x.text.replace(/(\.\.\.|…)\s*$/, '').length) { x.text = t; fetched++; }
    } catch (e) { failed++; }
  });
  console.log(`Volltexte: ${fetched} geholt, ${reused} übernommen, ${failed} fehlgeschlagen`);
  const ex = todo.find((x) => x.text && x.text.length > 300);
  if (ex) console.log(`  Beispiel (${ex.text.length} Zeichen): ${ex.text.slice(0, 120).replace(/\n/g, ' ')} … ${ex.text.slice(-80).replace(/\n/g, ' ')}`);
}

// ---------- Senatspressestelle (kein Feed → Webseite lesen) ----------
// Adressen sehen so aus: /pressemitteilungen/<titel>-<nummer>?asl=…  (höhere Nummer = neuer)
export function senatLinks(html, base) {
  const out = new Map();
  for (const m of html.matchAll(/href=["']([^"']*\/pressemitteilungen\/[a-z0-9-]+-(\d{5,})[^"']*)["']/gi)) {
    const url = new URL(decode(m[1]), base);
    url.search = ''; url.hash = '';
    out.set(url.href, +m[2]);
  }
  return [...out.entries()].sort((a, b) => b[1] - a[1]).map(([u]) => u);
}

const GERMAN_MONTHS = { januar: 1, februar: 2, märz: 3, maerz: 3, april: 4, mai: 5, juni: 6, juli: 7, august: 8, september: 9, oktober: 10, november: 11, dezember: 12 };
function findDate(text) {
  let m = text.match(/\b(\d{1,2})\.(\d{1,2})\.(20\d{2})\b/);
  if (m) return new Date(Date.UTC(+m[3], +m[2] - 1, +m[1], 11));
  m = text.match(/\b(\d{1,2})\.\s*(Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+(20\d{2})/i);
  if (m) return new Date(Date.UTC(+m[3], GERMAN_MONTHS[m[2].toLowerCase()] - 1, +m[1], 11));
  return null;
}

export function parseSenatArticle(html) {
  const title = stripHtml((html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '') || meta(html, 'og:title');
  // Bereich ab der Überschrift bis zu Kontakt/Fußzeile
  let body = html;
  const h1 = body.search(/<h1[\s>]/i);
  if (h1 >= 0) body = body.slice(h1);
  const stop = body.search(/Ansprechpartner(in)?\s*für\s*die\s*Medien|Pressekontakt|<footer|id=["']footer|class=["'][^"']*footer/i);
  if (stop > 0) body = body.slice(0, stop);
  const paras = [...body.matchAll(/<(p|li|h2|h3)[^>]*>([\s\S]*?)<\/\1>/gi)]
    .map((m) => stripHtml(m[2]).replace(/\s+/g, ' ').trim())
    .filter((t) => t.length > 25 && !/^(Foto|Bild|Quelle|Zurück|Drucken|Teilen|Seite)\b/i.test(t) && !/javascript|cookie/i.test(t));
  const text = [...new Set(paras)].join('\n\n');
  const date = findDate(stripHtml(body).slice(0, 1500)) || findDate(stripHtml(html));
  return { title, text, date, image: meta(html, 'og:image'), summary: meta(html, 'og:description') };
}

async function fetchSenat(s) {
  const pages = [s.url, ...(s.alsoUrls || [])];
  let links = [];
  for (const p of pages) {
    try { links.push(...senatLinks(await get(p), p)); } catch (e) { console.warn(`  ${s.name}: Übersicht ${p}: ${e.message}`); }
  }
  links = [...new Set(links)].slice(0, s.max || 15);
  console.log(`  ${s.name}: ${links.length} Pressemitteilungen gefunden`);
  const items = [];
  await pool(links, 4, async (link) => {
    try {
      const a = parseSenatArticle(await get(link));
      if (!a.title || a.text.length < 80) return;
      items.push({
        title: a.title, link, date: (a.date || new Date()).toISOString(),
        summary: a.summary || a.text.slice(0, 300), content: a.text, image: a.image && !/logo|wappen/i.test(a.image) ? a.image : '', video: ''
      });
    } catch (e) {
      console.warn(`  ${s.name}: ${link}: ${e.message}`);
    }
  });
  if (items[0]) console.log(`  Beispiel: "${items[0].title}" – ${items[0].content.slice(0, 160).replace(/\n/g, ' ')} …`);
  return items;
}

// ---------- Hauptprogramm ----------
async function main() {
  const { sources } = JSON.parse(await readFile(new URL('sources.json', ROOT), 'utf8'));
  const all = [];
  const status = [];
  for (const s of sources) {
    try {
      const items = s.kind === 'senat' ? await fetchSenat(s) : parseFeed(await get(s.url));
      console.log(`✓ ${s.name}: ${items.length} Meldungen`);
      status.push({ name: s.name, ok: true, count: items.length });
      for (const it of items) {
        const d = new Date(it.date);
        const text = s.fulltext ? cleanPolice(it.content || it.summary) : '';
        let summary = it.summary || '';
        if (s.fulltext) summary = cleanPolice(summary).replace(/^[^()\n]{1,40}\(ots\)[\s\u00a0]*[-–—]?[\s\u00a0]*/i, '');
        all.push({
          id: createHash('sha1').update(it.link).digest('hex').slice(0, 12),
          title: cleanTitle(it.title),
          link: it.link,
          source: s.name,
          type: s.type,
          date: isNaN(d) ? new Date().toISOString() : d.toISOString(),
          summary: summary.slice(0, 600),
          text,
          image: it.image || '',
          video: it.video || '',
          _full: !!s.fulltext,
          _enrich: s.enrich
        });
      }
    } catch (e) {
      console.warn(`✗ ${s.name}: ${e.message}`);
      status.push({ name: s.name, ok: false, error: e.message });
    }
  }

  // Doppelte raus, nach Datum sortieren, nur letzte Tage
  const seen = new Set();
  const cutoff = Date.now() - MAX_AGE_DAYS * 864e5;
  let items = all
    .filter((x) => (seen.has(x.link) ? false : seen.add(x.link)))
    .filter((x) => new Date(x.date).getTime() > cutoff)
    .sort((a, b) => new Date(b.date) - new Date(a.date))
    .slice(0, MAX_ITEMS);

  await pool(items.filter((x) => x._enrich).slice(0, MAX_ENRICH), 6, enrich);
  await completeTexts(items);
  items = items.map(({ _enrich, _full, ...x }) => x);
  // Originalartikel im App-Fenster ist abgeschaltet (Wunsch des Nutzers).
  // Wieder einschalten: for (const x of items) x.frame = await frameable(x.link);

  // Wenn gar nichts kam: alte Daten der Live-Seite behalten
  if (!items.length && process.env.SITE_URL) {
    try {
      const old = JSON.parse(await get(process.env.SITE_URL.replace(/\/$/, '') + '/news.json'));
      console.warn('Keine neuen Meldungen – nehme vorherigen Stand.');
      old.status = status;
      await mkdir(new URL('data/', ROOT), { recursive: true });
      await writeFile(OUT, JSON.stringify(old));
      return;
    } catch {}
  }

  await mkdir(new URL('data/', ROOT), { recursive: true });
  await writeFile(OUT, JSON.stringify({ updated: new Date().toISOString(), status, items }));
  console.log(`→ ${items.length} Meldungen gespeichert.`);
}

if (import.meta.url === `file://${process.argv[1]}`) main();
