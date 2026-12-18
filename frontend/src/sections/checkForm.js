/** The check form: read/validate answers, example people, BMI hint (docs/09 §C). */
import { round1 } from '../lib/dom.js';

export const NUMBER_FIELDS = ['age', 'sbp', 'cholesterol_mg_dl', 'height_cm', 'weight_kg'];
export const REQUIRED = ['age', 'sex', 'sbp', 'smoking'];
const LABELS = {
  age: 'Age',
  sex: 'Sex',
  sbp: 'Systolic blood pressure',
  cholesterol_mg_dl: 'Total cholesterol',
  height_cm: 'Height',
  weight_kg: 'Weight',
  smoking: 'Smoking',
  diabetes: 'Diabetes',
  smokeless_tobacco: 'Smokeless tobacco',
};

export function fieldLabel(name) {
  return LABELS[name] ?? name;
}

/** Build the API payload from the form; returns { payload, errors }. */
export function readForm(form) {
  const errors = {};
  const payload = {};
  for (const name of REQUIRED) {
    const control = form.elements[name];
    if (!control || control.value === '') errors[name] = `${fieldLabel(name)} is required.`;
  }
  for (const name of NUMBER_FIELDS) {
    const control = form.elements[name];
    if (!control || control.value === '' || control.disabled) continue;
    const value = Number(control.value);
    const min = Number(control.min);
    const max = Number(control.max);
    if (!Number.isFinite(value)) errors[name] = `${fieldLabel(name)} must be a number.`;
    else if (value < min || value > max) errors[name] = `${fieldLabel(name)} must be between ${min} and ${max}.`;
    else payload[name] = name === 'age' ? Math.round(value) : value;
  }
  for (const name of ['sex', 'smoking', 'diabetes']) {
    const value = form.elements[name]?.value;
    if (value) payload[name] = value;
  }
  const smokeless = form.elements.smokeless_tobacco?.value;
  if (smokeless === 'true' || smokeless === 'false') payload.smokeless_tobacco = smokeless === 'true';
  const hasHeight = payload.height_cm !== undefined;
  const hasWeight = payload.weight_kg !== undefined;
  if (hasHeight !== hasWeight) {
    const missing = hasHeight ? 'weight_kg' : 'height_cm';
    errors[missing] = 'Enter both height and weight, or leave both empty.';
  }
  return { payload, errors };
}

export function bmiText(form) {
  const h = Number(form.elements.height_cm.value);
  const w = Number(form.elements.weight_kg.value);
  if (!h || !w) return '';
  return `BMI ${round1(w / (h / 100) ** 2)} kg/m²`;
}

export function fillForm(form, values) {
  form.reset();
  for (const [name, value] of Object.entries(values)) {
    const control = form.elements[name];
    if (control) control.value = String(value);
  }
  const unknown = form.querySelector('[data-chol-unknown]');
  if (unknown) {
    unknown.checked = values.cholesterol_mg_dl === undefined;
    form.elements.cholesterol_mg_dl.disabled = unknown.checked;
  }
}

/** Show field errors (from client checks or API 422 {fields:[{field,message}]}). */
export function showErrors(form, errors) {
  const summary = form.querySelector('[data-error-summary]');
  form.querySelectorAll('[data-error-for]').forEach((p) => {
    p.hidden = true;
    p.textContent = '';
  });
  form.querySelectorAll('[aria-invalid]').forEach((c) => c.removeAttribute('aria-invalid'));
  const entries = Object.entries(errors);
  if (!entries.length) {
    summary.hidden = true;
    summary.textContent = '';
    return;
  }
  for (const [name, message] of entries) {
    const slot = form.querySelector(`[data-error-for="${name}"]`);
    if (slot) {
      slot.textContent = `✕ ${message}`;
      slot.hidden = false;
    }
    form.elements[name]?.setAttribute('aria-invalid', 'true');
  }
  summary.textContent = `Cannot continue: please fix ${entries.length === 1 ? 'one answer' : `${entries.length} answers`} below.`;
  summary.hidden = false;
  summary.focus();
}

export function apiFieldErrors(body) {
  const errors = {};
  for (const item of body?.fields ?? []) {
    const name = String(item.field).split('.')[0];
    errors[name] = `${fieldLabel(name)}: ${item.message}`;
  }
  return errors;
}
