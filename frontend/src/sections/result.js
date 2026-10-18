/** The forecast card (docs/09 §D): neutral number, heart age, what raises it, checks, caveats. */
import { el, clear, round1 } from '../lib/dom.js';

const IMPACT_WORDS = ['biggest', 'large', 'medium', 'smaller'];

function factorValueText(factor, request) {
  switch (factor.factor) {
    case 'sbp':
      return `Blood pressure ${request.sbp} mmHg`;
    case 'cholesterol':
      return `Cholesterol ${request.cholesterol_mg_dl} mg/dL`;
    case 'bmi':
      return `BMI ${round1(request.weight_kg / (request.height_cm / 100) ** 2)}`;
    case 'age':
      return `Age ${request.age}`;
    default:
      return factor.label;
  }
}

export function heartAgeText(heartAge) {
  if (!heartAge || heartAge.years === null) return null;
  if (heartAge.bound === 'below') return 'under 40';
  if (heartAge.bound === 'above') return 'over 80';
  return String(Math.round(heartAge.years));
}

export function renderResult(container, response, request) {
  clear(container);
  const { result } = response;
  container.append(el('p', { class: 'eyebrow', text: 'Your heart forecast' }));

  if (!result.applicable) {
    container.append(
      el('h3', { class: 'card-title', text: 'No 10-year estimate for these answers' }),
      ...response.messages.map((m) => el('p', { class: 'note', text: m })),
      el('p', { class: 'small', text: response.medicine_disclaimer }),
    );
    return;
  }

  const age = heartAgeText(response.heart_age);
  container.append(
    el('div', { class: 'headline-numbers' }, [
      el('div', { class: 'big-number' }, [
        el('span', { class: 'value', text: `${result.risk_percent}%` }),
        el('span', { class: 'caption', text: 'estimated 10-year risk of heart attack or stroke' }),
      ]),
      age
        ? el('div', { class: 'big-number' }, [
            el('span', { class: 'value', text: age }),
            el('span', { class: 'caption', text: `heart age (you are ${response.age})` }),
          ])
        : null,
    ]),
  );

  const changeable = response.factors.filter((f) => f.changeable);
  const max = Math.max(...changeable.map((f) => f.impact_percentage_points), 0.0001);
  const list = el('ul', { class: 'factor-list' });
  changeable.forEach((factor, i) => {
    const width = Math.max(6, Math.round((factor.impact_percentage_points / max) * 100));
    const bar = el('span', { class: 'bar' });
    bar.style.setProperty('--w', `${width}%`);
    list.append(
      el('li', {}, [
        el('span', { class: 'factor-name', text: factorValueText(factor, request) }),
        el('span', { class: 'bar-track', 'aria-hidden': 'true' }, [bar]),
        el('span', { class: 'factor-word', text: `${IMPACT_WORDS[Math.min(i, 3)]} · raises your estimate` }),
      ]),
    );
  });
  const ageFactor = response.factors.find((f) => f.factor === 'age');
  if (ageFactor) {
    list.append(
      el('li', { class: 'fixed' }, [
        el('span', { class: 'factor-name', text: factorValueText(ageFactor, request) }),
        el('span', { class: 'bar-track', 'aria-hidden': 'true' }),
        el('span', { class: 'factor-word', text: 'cannot be changed' }),
      ]),
    );
  }
  container.append(el('h3', { class: 'card-title', text: "What's raising your estimate" }), list);

  const modelText = result.model === 'laboratory' ? 'WHO model with cholesterol' : 'WHO model with BMI (no cholesterol)';
  container.append(
    el('ul', { class: 'chips', 'aria-label': 'Input checks' }, [
      el('li', { class: 'chip chip-ok', text: '✓ Inputs valid' }),
      el('li', { class: 'chip chip-ok', text: '✓ Within model age range (40–74)' }),
      el('li', { class: 'chip', text: `${modelText} · South Asia` }),
    ]),
    ...response.messages.map((m) => el('p', { class: 'note warning-note', text: `⚠ ${m}` })),
    el('p', { class: 'small', text: `${response.estimate_disclaimer} ${response.medicine_disclaimer}` }),
    el('details', { class: 'about' }, [
      el('summary', { text: 'About this estimate' }),
      el('p', {
        text: 'This number comes from the World Health Organization 2019 cardiovascular risk model, recalibrated for South Asia (Kaptoge et al., Lancet Global Health 2019). It estimates the chance of a heart attack or stroke in the next 10 years for people aged 40 to 74 with values like yours who do not already have heart disease.',
      }),
      el('p', {
        text: 'It does not include family history, smokeless tobacco, kidney disease or other factors, and it was built mostly from cohorts outside India. It is not a diagnosis.',
      }),
    ]),
  );
}

export function renderCheckup(container, checkup) {
  clear(container);
  container.dataset.level = checkup.level;
  container.append(
    el('p', { class: 'checkup-text', text: checkup.text }),
    el('a', { class: 'btn btn-light', href: '#guidance-topics', text: 'See general guidance ↓' }),
  );
  container.hidden = false;
}
