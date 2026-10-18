// AC-UI-08: token contrast ratios re-verified from tokens.css (dark clinical theme, D-041).
import { resolve } from 'node:path';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const css = readFileSync(resolve(process.cwd(), 'src/styles/tokens.css'), 'utf8');
const token = (name) => {
  const m = css.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`));
  if (!m) throw new Error(`token --${name} missing`);
  return m[1];
};
const luminance = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

describe('colour tokens', () => {
  it.each([
    ['text', 'surface', 4.5], ['text-2', 'surface', 4.5], ['primary', 'surface', 4.5],
    ['primary-strong', 'surface', 4.5], ['focus', 'surface', 4.5], ['warning', 'surface', 4.5],
    ['info', 'surface', 4.5], ['success', 'surface', 4.5], ['text', 'bg', 4.5], ['text-2', 'bg', 4.5],
    ['primary', 'bg', 4.5], ['text-2', 'tint', 4.5], ['primary-strong', 'tint', 4.5], ['text', 'surface-2', 4.5],
    ['text-2', 'surface-2', 4.5], ['on-blood', 'blood', 4.5], ['bg', 'bone', 4.5], ['footer-text', 'footer-bg', 4.5],
    ['border-strong', 'surface', 3], ['accent', 'surface', 3],
  ])('%s on %s meets %s:1', (fg, bg, min) => {
    expect(contrast(token(fg), token(bg))).toBeGreaterThanOrEqual(min);
  });

  it('matches the documented ratio for --text on --bg', () => {
    expect(contrast(token('text'), token('bg'))).toBeCloseTo(17.05, 1);
  });
});
