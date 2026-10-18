// Result, What-If, guidance and form behaviour (AC-UI-03..06, AC-WI-06, AC-HG-02, AC-SF-02).
import { resolve } from 'node:path';
import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, it } from 'vitest';
import ravi from './fixtures/risk_ravi.json';
import arjun from './fixtures/risk_arjun.json';
import meena from './fixtures/risk_meena.json';
import scenario from './fixtures/scenario_ravi.json';
import guidance from './fixtures/guidance.json';
import schema from './fixtures/schema.json';
import { renderResult, renderCheckup, heartAgeText } from '../src/sections/result.js';
import { availableChanges, changesPayload, renderComparison } from '../src/sections/whatIf.js';
import { renderTopics } from '../src/sections/guidance.js';
import { readForm, fillForm, showErrors, apiFieldErrors, bmiText } from '../src/sections/checkForm.js';

const html = readFileSync(resolve(process.cwd(), 'index.html'), 'utf8');
const VERDICT = /high risk|low risk|you are (safe|healthy)|you will|\bpositive\b|\bnegative\b|you (have|do not have) heart disease|diagnosed you/i;

beforeEach(() => {
  document.documentElement.innerHTML = html;
});

describe('result card', () => {
  it('shows the risk, heart age, ranked factors, checks and caveats', () => {
    const box = document.createElement('div');
    renderResult(box, ravi.response, ravi.request);
    const text = box.textContent;
    expect(text).toContain(`${ravi.response.result.risk_percent}%`);
    expect(text).toContain('estimated 10-year risk of heart attack or stroke');
    expect(text).toContain(`heart age (you are ${ravi.request.age})`);
    expect(text).toContain('Blood pressure 152 mmHg');
    expect(text).toContain('Cholesterol 248 mg/dL');
    expect(text).toContain('Only a doctor can decide whether you need any medicine.');
    expect(text).toContain('About this estimate');
    expect(box.querySelectorAll('.chip')).toHaveLength(3);
    expect(text).not.toMatch(VERDICT);
    expect(box.querySelector('[class*="gauge"]')).toBeNull();
  });

  it('shows no number when the model does not apply', () => {
    const box = document.createElement('div');
    renderResult(box, arjun.response, arjun.request);
    expect(box.textContent).toContain('No 10-year estimate');
    expect(box.textContent).not.toMatch(/\d+%/);
    expect(box.textContent).toContain('aged 40 to 74');
  });

  it('explains the BMI-based model', () => {
    const box = document.createElement('div');
    renderResult(box, meena.response, meena.request);
    expect(box.textContent).toContain('BMI-based version');
    expect(box.textContent).toContain('WHO model with BMI');
  });

  it('check-up message strength follows the estimate band (D-26)', () => {
    const box = document.createElement('div');
    renderCheckup(box, ravi.response.checkup);
    expect(box.dataset.level).toBe('higher');
    expect(box.textContent).toContain('see a doctor soon');
    renderCheckup(box, meena.response.checkup);
    expect(box.dataset.level).toBe('lower');
    expect(box.textContent).toContain('does not mean your heart is healthy');
  });

  it('heart-age text handles bounds', () => {
    expect(heartAgeText({ years: 63.4, bound: 'exact' })).toBe('63');
    expect(heartAgeText({ years: 40, bound: 'below' })).toBe('under 40');
    expect(heartAgeText({ years: 80, bound: 'above' })).toBe('over 80');
    expect(heartAgeText({ years: null, bound: 'not_applicable' })).toBeNull();
  });
});

describe('What-If', () => {
  it('offers only achievable changes for the model in use', () => {
    const lab = availableChanges(ravi.request, 'laboratory').map((c) => c.key);
    expect(lab).toEqual(['smoking', 'sbp', 'cholesterol_mg_dl']);
    const nonlab = availableChanges(meena.request, 'non_laboratory').map((c) => c.key);
    expect(nonlab).toEqual(['sbp', 'weight_kg']);
    expect([...lab, ...nonlab]).not.toContain('age');
  });

  it('sends only changed values', () => {
    expect(changesPayload(ravi.request, { smoking: true, sbp: 152, cholesterol_mg_dl: 200 })).toEqual({ smoking: 'former', cholesterol_mg_dl: 200 });
  });

  it('shows before -> after in percentage points and heart-age years with five disclaimers', () => {
    const box = document.createElement('div');
    renderComparison(box, scenario.response);
    const c = scenario.response.comparison;
    expect(box.textContent).toContain(`${c.before.risk_percent}%`);
    expect(box.textContent).toContain(`${c.after.risk_percent}%`);
    expect(box.textContent).toMatch(/percentage points lower estimated risk/);
    expect(box.textContent).toMatch(/heart age \d+ years younger/);
    expect(box.querySelectorAll('.disclaimers li')).toHaveLength(5);
    expect(box.textContent).not.toMatch(/years longer|live longer/i);
  });
});

describe('guidance', () => {
  it('every topic card names its source organisation, link and check date', () => {
    const box = document.createElement('div');
    renderTopics(box, guidance);
    const cards = box.querySelectorAll('.topic');
    expect(cards).toHaveLength(guidance.topics.length);
    cards.forEach((card) => {
      const link = card.querySelector('.sources a');
      expect(link.getAttribute('href')).toMatch(/^https:\/\//);
      expect(link.getAttribute('rel')).toContain('noopener');
      expect(card.textContent).toMatch(/checked \d{1,2} [A-Z][a-z]{2} \d{4}/);
    });
  });

  it('emergency panel with 112 is in the static page in the check and guidance sections', () => {
    const panels = document.querySelectorAll('.emergency');
    expect(panels).toHaveLength(2);
    panels.forEach((p) => expect(p.textContent).toContain('Call 112 now'));
    expect(document.querySelector('#check .emergency')).not.toBeNull();
    expect(document.querySelector('#guidance .emergency')).not.toBeNull();
  });

  it('static emergency text matches the configured safety copy', () => {
    const text = document.querySelector('#check .emergency-text').textContent.replace(/\s+/g, ' ').trim();
    expect(text).toBe(guidance.emergency.message.replace(/\s+/g, ' ').trim());
  });
});

describe('check form', () => {
  const form = () => document.querySelector('[data-check-form]');

  it('form fields are exactly the API request fields the WHO estimate uses (D-052)', () => {
    const nfhs5Only = new Set(['dbp', 'glucose_mg_dl', 'alcohol', 'hypertension']);
    const fields = new Set([...form().elements].map((e) => e.name).filter(Boolean));
    const expected = Object.keys(schema.risk_request.properties).filter((name) => !nfhs5Only.has(name));
    expect(fields).toEqual(new Set(expected));
  });

  it('Home shows only the person\'s own result, no NFHS-5 card (D-052)', () => {
    expect(document.querySelector('[data-ml-card]')).toBeNull();
    expect(document.body.textContent).not.toContain('What Indian data shows');
  });

  it('every demo profile fills the form and reads back without errors (AC-AS-05)', () => {
    expect(schema.demo_profiles.map((p) => p.name)).toEqual(['Ravi', 'Meena', 'Arjun']);
    for (const profile of schema.demo_profiles) {
      fillForm(form(), profile.values);
      const { payload, errors } = readForm(form());
      expect(errors).toEqual({});
      expect(payload).toEqual(profile.values);
    }
  });

  it('reports missing and out-of-range answers and shows no result', () => {
    const f = form();
    f.elements.age.value = '12';
    const { errors } = readForm(f);
    expect(errors.age).toMatch(/between 18 and 110/);
    expect(errors.sex).toMatch(/required/);
    expect(errors.sbp).toMatch(/required/);
    showErrors(f, errors);
    expect(f.querySelector('[data-error-summary]').hidden).toBe(false);
    expect(f.elements.age.getAttribute('aria-invalid')).toBe('true');
    expect(document.querySelector('[data-results]').hidden).toBe(true);
  });

  it('requires height and weight together and shows BMI', () => {
    const f = form();
    fillForm(f, { age: 50, sex: 'male', smoking: 'never', sbp: 130, height_cm: 170 });
    expect(readForm(f).errors.weight_kg).toMatch(/both height and weight/);
    f.elements.weight_kg.value = '82';
    expect(bmiText(f)).toBe('BMI 28.4 kg/m²');
  });

  it('maps API 422 field errors to field names only', () => {
    expect(apiFieldErrors({ fields: [{ field: 'sbp', message: 'Input should be less than or equal to 270' }] }))
      .toEqual({ sbp: 'Systolic blood pressure: Input should be less than or equal to 270' });
  });

  it('privacy line and site disclaimer are on the page', () => {
    expect(document.body.textContent).toContain('Your answers stay on this computer and are not saved.');
    expect(document.querySelector('.site-footer').textContent).toContain('not a medical device');
  });
});
