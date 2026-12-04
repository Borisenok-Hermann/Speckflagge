// Baut die veröffentlichte Version nach dist/:
// - JavaScript wird verschleiert (unlesbar gemacht), HTML/CSS verkleinert
// - Nachrichten-Daten (data/news.json) werden mitkopiert
import { readFile, writeFile, mkdir, cp, rm, readdir, stat } from 'node:fs/promises';
import JavaScriptObfuscator from 'javascript-obfuscator';

const ROOT = new URL('..', import.meta.url);
const APP = new URL('app/', ROOT);
const DIST = new URL((process.env.OUT || 'dist').replace(/\/?$/, '/'), ROOT);
const PROTECT = process.env.NO_PROTECT !== '1';

const OBF = {
  compact: true,
  controlFlowFlattening: true,
  controlFlowFlatteningThreshold: 0.4,
  deadCodeInjection: true,
  deadCodeInjectionThreshold: 0.2,
  identifierNamesGenerator: 'hexadecimal',
  renameGlobals: false,
  stringArray: true,
  stringArrayEncoding: ['base64'],
  stringArrayThreshold: 0.8,
  splitStrings: true,
  splitStringsChunkLength: 8,
  transformObjectKeys: true,
  disableConsoleOutput: true,
  numbersToExpressions: true,
  target: 'browser'
};

const minCss = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\s+/g, ' ').replace(/\s*([{}:;,>])\s*/g, '$1').replace(/;}/g, '}').trim();
const minHtml = (s) => s.replace(/<!--(?!\s*build)[\s\S]*?-->/g, '').replace(/>\s+</g, '><').replace(/\s{2,}/g, ' ').trim();

async function walk(dir) {
  const out = [];
  for (const name of await readdir(dir)) {
    const u = new URL(name, dir);
    if ((await stat(u)).isDirectory()) out.push(...(await walk(new URL(name + '/', dir))));
    else out.push(u);
  }
  return out;
}

await rm(DIST, { recursive: true, force: true });
await mkdir(DIST, { recursive: true });
await cp(APP, DIST, { recursive: true });

const version = new Date().toISOString().replace(/\D/g, '').slice(0, 12);
for (const f of await walk(DIST)) {
  const p = f.pathname;
  if (p.endsWith('.js')) {
    let code = (await readFile(f, 'utf8')).replaceAll('__VERSION__', version);
    if (PROTECT) code = JavaScriptObfuscator.obfuscate(code, OBF).getObfuscatedCode();
    await writeFile(f, code);
  } else if (p.endsWith('.css')) {
    await writeFile(f, minCss(await readFile(f, 'utf8')));
  } else if (p.endsWith('.html')) {
    await writeFile(f, minHtml((await readFile(f, 'utf8')).replaceAll('__VERSION__', version)));
  }
}

if (!process.env.OUT) {
  try {
    await cp(new URL('data/news.json', ROOT), new URL('news.json', DIST));
  } catch {
    console.warn('Hinweis: data/news.json fehlt – erst "npm run fetch" ausführen.');
  }
}
await writeFile(new URL('.nojekyll', DIST), '');
console.log(`${process.env.OUT || 'dist'}/ gebaut (Version ${version}, Code-Schutz ${PROTECT ? 'an' : 'aus'})`);
