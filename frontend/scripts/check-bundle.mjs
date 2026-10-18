/**
 * Build check (T-9.7, AC-SEC-05): the built site loads nothing from other origins.
 * - HTML: every src/href (except <a href> links people click) must be same-origin.
 * - CSS: no url(http...) (fonts and images are bundled).
 * - JS: any http(s) URL must be on the allow-list of licence notices, XML namespaces
 *   and citation links that are displayed, never fetched.
 * Exit code 1 lists every violation.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
const ALLOWED_JS_URLS = [
  /^http:\/\/www\.w3\.org\//,
  /^https:\/\/gsap\.com(\/standard-license)?$/,
  /^https:\/\/www\.chartjs\.org$/,
  /^https:\/\/github\.com\/kurkle\/color#readme$/,
  /^https:\/\/www\.nhlbi\.nih\.gov\/health\/heart\/blood-flow$/,
];

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

const problems = [];
for (const file of files(DIST)) {
  const ext = extname(file);
  if (!['.html', '.css', '.js'].includes(ext)) continue;
  const text = readFileSync(file, 'utf8');
  if (ext === '.html') {
    for (const m of text.matchAll(/<(\w+)[^>]*?\s(src|href)="([^"]+)"/g)) {
      const [, tag, , url] = m;
      if (tag.toLowerCase() === 'a') continue;
      if (/^[a-z]+:\/\//i.test(url) || url.startsWith('//')) problems.push(`${file}: <${tag}> loads ${url}`);
    }
  } else if (ext === '.css') {
    for (const m of text.matchAll(/url\(\s*['"]?(https?:)?\/\/[^)]+\)/g)) problems.push(`${file}: ${m[0]}`);
  } else {
    for (const m of text.matchAll(/https?:\/\/[A-Za-z0-9./_#?=&%-]+/g)) {
      if (!ALLOWED_JS_URLS.some((re) => re.test(m[0]))) problems.push(`${file}: ${m[0]}`);
    }
  }
}
if (problems.length) {
  console.error(`External URLs in the build:\n${problems.join('\n')}`);
  process.exit(1);
}
console.log('BUNDLE-CHECK-OK: no external resources in dist/');
