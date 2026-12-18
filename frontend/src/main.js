/** Home page entry: 3D journey, check, result, What-If, guidance. */
import '@fontsource-variable/fraunces';
import './styles/base.css';
import './styles/home.css';
import { api, ApiError } from './api/client.js';
import { prefersReducedMotion } from './lib/dom.js';
import { setupSmoothScroll, trackJourney } from './scroll/smoothScroll.js';
import { initJourney } from './sections/journey.js';
import { HeartSound } from './sections/heartSound.js';
import { readForm, showErrors, apiFieldErrors, fillForm, bmiText } from './sections/checkForm.js';
import { renderResult, renderCheckup } from './sections/result.js';
import { renderControls, renderComparison } from './sections/whatIf.js';
import { renderTopics } from './sections/guidance.js';

const reducedMotion = prefersReducedMotion();
document.body.classList.toggle('reduced-motion', reducedMotion);
const { lenis } = setupSmoothScroll({ reducedMotion });

// Smooth in-page links through Lenis (keyboard and no-JS still use normal anchors).
document.addEventListener('click', (event) => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || !lenis) return;
  const target = document.querySelector(link.getAttribute('href'));
  if (!target) return;
  event.preventDefault();
  lenis.scrollTo(target, { offset: -24 });
  target.setAttribute('tabindex', '-1');
  target.focus({ preventScroll: true });
});

const nav = document.querySelector('[data-nav]');
const onScroll = () => nav.classList.toggle('is-solid', window.scrollY > window.innerHeight * 0.6);
window.addEventListener('scroll', onScroll, { passive: true });
onScroll();

// heartbeat sound: off until the visitor asks for it (browsers block sound before a click)
const sound = new HeartSound();
const soundToggle = document.querySelector('[data-sound-toggle]');
if (window.AudioContext || window.webkitAudioContext) {
  soundToggle.hidden = false;
  soundToggle.addEventListener('click', async () => {
    const on = await sound.toggle();
    soundToggle.setAttribute('aria-pressed', String(on));
    soundToggle.classList.toggle('is-on', on);
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && sound.on) sound.ctx?.suspend();
    else if (!document.hidden && sound.on) sound.ctx?.resume();
  });
}

initJourney({
  root: document.querySelector('[data-journey]'),
  reducedMotion,
  trackJourney,
  onState: (state) => sound.setLevel(Math.max(0.25, state.beat) * (1 - state.shrink)),
});

// --- the check -------------------------------------------------------------------------
const form = document.querySelector('[data-check-form]');
const results = document.querySelector('[data-results]');
const resultCard = document.querySelector('[data-result]');
const serviceState = document.querySelector('[data-service-state]');
const whatIfSection = document.querySelector('[data-whatif-section]');
const checkup = document.querySelector('[data-checkup]');
const cholUnknown = form.querySelector('[data-chol-unknown]');
const exampleTag = form.querySelector('[data-example-tag]');
let demoProfiles = [];
let demoIndex = 0;

function setOffline(message) {
  serviceState.textContent = message;
  serviceState.hidden = false;
  form.querySelector('[data-submit]').disabled = true;
}

api('/api/health').catch(() => setOffline("The estimate service isn't running. Start it with: heartguard serve"));
api('/api/schema')
  .then((schema) => {
    demoProfiles = schema.demo_profiles ?? [];
  })
  .catch(() => {});

const updateBmi = () => {
  form.querySelector('[data-bmi]').textContent = bmiText(form);
};
form.elements.height_cm.addEventListener('input', updateBmi);
form.elements.weight_kg.addEventListener('input', updateBmi);
cholUnknown.addEventListener('change', () => {
  form.elements.cholesterol_mg_dl.disabled = cholUnknown.checked;
  if (cholUnknown.checked) form.elements.cholesterol_mg_dl.value = '';
});

// Never restore results for a profile the user has changed or cleared.
let revision = 0;
let scenarioTimer = null;
let scenarioRevision = 0;
const invalidate = () => {
  revision += 1;
  scenarioRevision += 1;
  clearTimeout(scenarioTimer);
  results.hidden = true;
  whatIfSection.hidden = true;
  checkup.hidden = true;
  exampleTag.hidden = true;
  const submit = form.querySelector('[data-submit]');
  submit.disabled = false;
  submit.textContent = 'Predict my 10-year risk';
};
form.addEventListener('input', invalidate);
form.querySelector('[data-example]').addEventListener('click', () => {
  if (!demoProfiles.length) return;
  invalidate();
  const profile = demoProfiles[demoIndex % demoProfiles.length];
  demoIndex += 1;
  fillForm(form, profile.values);
  exampleTag.textContent = `Example: ${profile.name} (fictional) — ${profile.description}`;
  exampleTag.hidden = false;
  updateBmi();
});
form.addEventListener('reset', () => {
  invalidate();
  showErrors(form, {});
  form.elements.cholesterol_mg_dl.disabled = false;
  setTimeout(updateBmi);
});

function setupWhatIf(request, response) {
  if (!response.result.applicable) {
    whatIfSection.hidden = true;
    return;
  }
  whatIfSection.hidden = false;
  const output = document.querySelector('[data-whatif-output]');
  const run = (changes) => {
    clearTimeout(scenarioTimer);
    const active = ++scenarioRevision;
    output.textContent = 'Estimating…';
    scenarioTimer = setTimeout(async () => {
      try {
        const comparison = await api('/api/scenario', { method: 'POST', body: { base: request, changes } });
        if (active === scenarioRevision) renderComparison(output, comparison);
      } catch {
        if (active === scenarioRevision) output.textContent = 'The What-If estimate could not be calculated.';
      }
    }, 180);
  };
  renderControls(document.querySelector('[data-whatif-controls]'), request, response.result.model, run);
  run({});
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const wasExample = !exampleTag.hidden;
  invalidate();
  exampleTag.hidden = !wasExample;
  const active = revision;
  const { payload, errors } = readForm(form);
  showErrors(form, errors);
  if (Object.keys(errors).length) return;
  const button = form.querySelector('[data-submit]');
  button.disabled = true;
  button.textContent = 'Estimating…';
  try {
    const response = await api('/api/risk', { method: 'POST', body: payload });
    if (active !== revision) return;
    renderResult(resultCard, response, payload);
    renderCheckup(checkup, response.checkup);
    results.hidden = false;
    setupWhatIf(payload, response);
    resultCard.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  } catch (error) {
    if (active !== revision) return;
    results.hidden = true;
    if (error instanceof ApiError && error.kind === 'invalid') showErrors(form, apiFieldErrors(error.body));
    else if (error instanceof ApiError && error.kind === 'offline') setOffline("The estimate service isn't running. Start it with: heartguard serve");
    else showErrors(form, { age: 'The estimate could not be calculated. No number is shown.' });
  } finally {
    if (active === revision) {
      button.disabled = false;
      button.textContent = 'Predict my 10-year risk';
    }
  }
});

// --- guidance -----------------------------------------------------------------------------
api('/api/guidance')
  .then((guidance) => renderTopics(document.querySelector('[data-topics]'), guidance))
  .catch(() => {
    document.querySelector('[data-topics]').textContent =
      'Guidance could not be loaded. Start the local service with: heartguard serve';
  });
