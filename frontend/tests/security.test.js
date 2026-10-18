// docs/08 §8: never insert text as HTML; no eval; API calls are same-origin.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const SRC = resolve(process.cwd(), 'src/');
const files = (dir) => readdirSync(dir).flatMap((n) => (statSync(join(dir, n)).isDirectory() ? files(join(dir, n)) : [join(dir, n)]));
const sources = files(SRC).filter((f) => f.endsWith('.js'));

describe('frontend source safety', () => {
  it.each(sources)('%s uses no HTML sinks or eval', (file) => {
    const text = readFileSync(file, 'utf8');
    expect(text).not.toMatch(/\.(innerHTML|outerHTML)\s*=|insertAdjacentHTML|document\.write|\beval\(|new Function\(/);
  });

  it('only calls relative /api paths', () => {
    const calls = sources.flatMap((f) => [...readFileSync(f, 'utf8').matchAll(/api\(\s*[`'"]([^`'"]+)/g)].map((m) => m[1]));
    expect(calls.length).toBeGreaterThan(3);
    for (const path of calls) expect(path.startsWith('/api/')).toBe(true);
  });

  it('el() sets text with textContent, not markup', async () => {
    const { el } = await import('../src/lib/dom.js');
    const node = el('p', { text: '<img src=x onerror=alert(1)>' });
    expect(node.children).toHaveLength(0);
    expect(node.textContent).toBe('<img src=x onerror=alert(1)>');
  });
});
