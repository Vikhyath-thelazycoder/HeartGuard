// T-19.5: the multi-year section renders the P19 reports. Fixtures are SYNTHETIC (made-up people,
// tools/survival/make_frontend_fixtures.py), so they only pin the report shapes.
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import counts from './fixtures/survival_counts.json';
import models from './fixtures/survival_models_office.json';
import evaluation from './fixtures/survival_evaluation_laboratory.json';
import external from './fixtures/survival_external_office.json';
import india from './fixtures/survival_india.json';
import {
  RENDERERS, WAITING_REASON, renderSurvivalCounts, renderSurvivalModels, renderSurvivalEvaluation, renderSurvivalExternal, renderSurvivalIndia,
} from '../src/model-page/render.js';

const box = () => document.createElement('div');
const NAMES = [
  'survival-counts', 'survival-models-laboratory', 'survival-evaluation-laboratory', 'survival-external-laboratory',
  'survival-models-office', 'survival-evaluation-office', 'survival-external-office', 'survival-india',
];

describe('multi-year risk section (P19)', () => {
  it('is on the Model & Data page before the simulation appendix, with every report slot', () => {
    const html = readFileSync(resolve(process.cwd(), 'model.html'), 'utf8');
    expect(html).toContain('href="#survival"');
    expect(html.indexOf('id="survival"')).toBeLessThan(html.indexOf('id="cohort"'));
    expect(html).toContain('Simulation appendix: 10-year cohort model');
    for (const name of NAMES) {
      expect(html).toContain(`data-report="${name}"`);
      expect(RENDERERS[name]).toBeTypeOf('function');
      expect(WAITING_REASON[name]).toMatch(/heartguard survival/);
    }
    expect(html).toMatch(/not the risk of a heart attack or stroke that a person survives/);
  });

  it('renders the exclusion steps for both surveys', () => {
    const b = box();
    renderSurvivalCounts(b, counts);
    expect(b.textContent).toContain('NHANES 1999–2018 (model data)');
    expect(b.textContent).toContain('NHANES III 1988–1994 (external check)');
    expect(b.textContent).toContain('No prior heart disease or stroke');
  });

  it('renders every candidate at every horizon, marking the selected one', () => {
    const b = box();
    renderSurvivalModels(b, models);
    const rows = b.querySelectorAll('tbody tr');
    expect(rows.length).toBe(Object.keys(models.validation).length * models.horizons_years.length);
    expect(b.textContent).toContain('(selected)');
    expect(b.textContent).toContain('1.5 years');
  });

  it('renders test and external results with intervals and the death-not-attack caveat', () => {
    for (const [render, report, heading] of [[renderSurvivalEvaluation, evaluation, 'Test split'], [renderSurvivalExternal, external, 'NHANES III']]) {
      const b = box();
      render(b, report);
      expect(b.textContent).toContain(heading);
      expect(b.textContent).toContain('not the risk of a heart attack or stroke');
      expect(b.querySelectorAll('table')[0].querySelectorAll('tbody tr').length).toBe(report.horizons.length);
      expect(b.textContent).toMatch(/\d\.\d{3} \(\d\.\d{3}–\d\.\d{3}\)/);
    }
  });

  it('renders the Indian ratios and says which bands borrowed', () => {
    const b = box();
    renderSurvivalIndia(b, india);
    expect(b.querySelectorAll('tbody tr').length).toBe(10);
    expect(b.textContent).toContain('borrowed from');
  });
});
