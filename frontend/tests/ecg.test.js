import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

it('keeps experimental rhythm results separate from personal risk', () => {
  const model = readFileSync('model.html', 'utf8');
  const home = readFileSync('index.html', 'utf8');
  expect(home).toContain('/model#ecg');
  expect(home).toContain('low battery');
  expect(home).toContain('sensor is off');
  expect(model).toContain('id="ecg"');
  for (const text of ['1,706', '0.784', '42.3%', '46.9%', 'not a diagnosis', 'never triggers']) {
    expect(model).toContain(text);
  }
});
