/** What-If (docs/09 §E): achievable changes only, numbers before -> after, disclaimers. */
import { el, clear, round1 } from '../lib/dom.js';
import { heartAgeText } from './result.js';

/** Controls offered for a base request and model ('laboratory' | 'non_laboratory'). */
export function availableChanges(request, model) {
  const changes = [];
  if (request.smoking === 'current') changes.push({ key: 'smoking', kind: 'toggle', label: 'Quit smoking' });
  changes.push({ key: 'sbp', kind: 'range', label: 'Systolic blood pressure', unit: 'mmHg', min: 100, max: Math.max(100, request.sbp), step: 1, value: request.sbp });
  if (model === 'laboratory' && request.cholesterol_mg_dl !== undefined) {
    changes.push({ key: 'cholesterol_mg_dl', kind: 'range', label: 'Total cholesterol', unit: 'mg/dL', min: 120, max: Math.max(120, request.cholesterol_mg_dl), step: 1, value: request.cholesterol_mg_dl });
  }
  if (model === 'non_laboratory' && request.weight_kg !== undefined) {
    const min = Math.max(25, Math.round(request.weight_kg * 0.8));
    changes.push({ key: 'weight_kg', kind: 'range', label: 'Weight', unit: 'kg', min, max: request.weight_kg, step: 0.5, value: request.weight_kg });
  }
  return changes;
}

/** Only values that differ from the base are sent. */
export function changesPayload(request, values) {
  const out = {};
  if (values.smoking) out.smoking = 'former';
  for (const key of ['sbp', 'cholesterol_mg_dl', 'weight_kg']) {
    if (values[key] !== undefined && values[key] !== request[key]) out[key] = values[key];
  }
  return out;
}

export function renderControls(container, request, model, onChange) {
  clear(container);
  const values = {};
  for (const change of availableChanges(request, model)) {
    if (change.kind === 'toggle') {
      const input = el('input', { type: 'checkbox', id: `wi-${change.key}` });
      input.addEventListener('change', () => {
        values.smoking = input.checked;
        onChange(changesPayload(request, values));
      });
      container.append(el('label', { class: 'wi-toggle', for: `wi-${change.key}` }, [input, ` ${change.label}`]));
      continue;
    }
    const output = el('output', { for: `wi-${change.key}`, text: `${change.value} ${change.unit}` });
    const input = el('input', {
      type: 'range', id: `wi-${change.key}`, min: change.min, max: change.max, step: change.step, value: change.value,
    });
    input.addEventListener('input', () => {
      values[change.key] = Number(input.value);
      output.textContent = `${input.value} ${change.unit}`;
      onChange(changesPayload(request, values));
    });
    container.append(
      el('div', { class: 'wi-range' }, [
        el('label', { for: `wi-${change.key}` }, [`${change.label}: `, output]),
        input,
      ]),
    );
  }
  container.append(el('p', { class: 'small', text: 'Only changes that can be worked on are shown. Age and sex cannot change.' }));
}

export function renderComparison(container, response) {
  clear(container);
  const { comparison, disclaimers } = response;
  container.append(el('p', { class: 'eyebrow', text: 'With these changes' }));
  const before = comparison.before.risk_percent;
  const after = comparison.after.risk_percent;
  const hBefore = heartAgeText(comparison.heart_age_before);
  const hAfter = heartAgeText(comparison.heart_age_after);
  container.append(
    el('div', { class: 'compare' }, [
      el('div', { class: 'big-number' }, [el('span', { class: 'value', text: `${before}%` }), el('span', { class: 'caption', text: '10-year risk now' })]),
      el('span', { class: 'arrow', 'aria-hidden': 'true', text: '→' }),
      el('div', { class: 'big-number' }, [el('span', { class: 'value', text: `${after}%` }), el('span', { class: 'caption', text: 'with these changes' })]),
    ]),
  );
  if (hBefore && hAfter) {
    container.append(
      el('div', { class: 'compare' }, [
        el('div', { class: 'big-number' }, [el('span', { class: 'value', text: hBefore }), el('span', { class: 'caption', text: 'heart age now' })]),
        el('span', { class: 'arrow', 'aria-hidden': 'true', text: '→' }),
        el('div', { class: 'big-number' }, [el('span', { class: 'value', text: hAfter }), el('span', { class: 'caption', text: 'with these changes' })]),
      ]),
    );
  }
  const pp = round1(Math.abs(comparison.delta_percentage_points));
  const direction = comparison.delta_percentage_points <= 0 ? 'lower' : 'higher';
  let summary = comparison.changed.length === 0 ? 'Move a control to see an estimate.' : `${pp} percentage points ${direction} estimated risk`;
  const years = comparison.heart_age_before.years !== null && comparison.heart_age_after.years !== null
    && comparison.heart_age_before.bound === 'exact' && comparison.heart_age_after.bound === 'exact'
    ? Math.round(comparison.heart_age_before.years - comparison.heart_age_after.years) : null;
  if (comparison.changed.length && years !== null && years !== 0) {
    summary += ` · heart age ${Math.abs(years)} years ${years > 0 ? 'younger' : 'older'}`;
  }
  container.append(el('p', { class: 'delta', text: summary }));
  container.append(el('ul', { class: 'disclaimers' }, disclaimers.map((d) => el('li', { text: d }))));
}
