// T-16.1: the 10-year cohort section renders from the real P14-P15 reports, always labelled simulated.
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import validation from './fixtures/cohort_validation.json';
import comparison from './fixtures/cohort_model_comparison.json';
import evaluation from './fixtures/cohort_evaluation.json';
import landmarks from './fixtures/cohort_landmarks.json';
import {
  RENDERERS, WAITING_REASON, renderCohortValidation, renderCohortModels, renderCohortEvaluation, renderCohortLandmarks,
} from '../src/model-page/render.js';

const box = () => document.createElement('div');

describe('10-year cohort section', () => {
  it('is on the Model & Data page with its own tab and every report slot', () => {
    const html = readFileSync(resolve(process.cwd(), 'model.html'), 'utf8');
    expect(html).toContain('href="#cohort"');
    for (const name of ['cohort-validation', 'cohort-model-comparison', 'cohort-evaluation', 'cohort-landmarks']) {
      expect(html).toContain(`data-report="${name}"`);
      expect(RENDERERS[name]).toBeTypeOf('function');
      expect(WAITING_REASON[name]).toMatch(/heartguard cohort/);
    }
    expect(html).toContain('Simulated cohort (10 lakh people, parameters from published Indian studies)');
  });

  it('is not on Home (OQ-15, D-052)', () => {
    const home = readFileSync(resolve(process.cwd(), 'index.html'), 'utf8');
    const homeJs = readFileSync(resolve(process.cwd(), 'src/main.js'), 'utf8');
    expect(home).not.toMatch(/simulated cohort|cohort model|data-report="cohort/i);
    expect(homeJs).not.toMatch(/cohort/i); // Home never requests a cohort report
  });

  it('renders validation with the simulated label and the full table behind a disclosure', () => {
    const b = box();
    renderCohortValidation(b, validation);
    expect(b.textContent).toContain(`${validation.summary.pass} pass`);
    expect(b.textContent).toContain('Simulated people, not real patients');
    expect(b.querySelector('details table')).not.toBeNull();
  });

  it('renders the model comparison with the selected model and split sizes', () => {
    const b = box();
    renderCohortModels(b, comparison);
    expect(b.textContent).toContain('Cox proportional hazards (selected)');
    expect(b.textContent).toContain('7,00,000');
  });

  it('renders test results, a chart with its data table, WHO comparison and subgroups', async () => {
    const b = box();
    await renderCohortEvaluation(b, evaluation, null);
    expect(b.querySelector('canvas')).not.toBeNull();
    expect(b.textContent).toContain('Calibration by tenth of predicted risk');
    expect(b.textContent).toContain('WHO 2019 South Asia');
    expect(b.textContent).toContain('home advantage');
    expect(b.textContent).toContain('simulated_cohort');
    expect(b.textContent).toContain('Simulated people, not real patients');
  });

  it('renders predictions from the later visits and explains year 10', () => {
    const b = box();
    renderCohortLandmarks(b, landmarks);
    expect(b.textContent).toContain('Year 1 visit');
    expect(b.textContent).toContain('next 5 years');
    expect(b.textContent).toContain('Year 10 is the end of follow-up');
  });
});
