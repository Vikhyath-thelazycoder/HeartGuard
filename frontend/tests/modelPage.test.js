// AC-UI-07: numbers come from reports; missing reports show "Not yet available".
import { describe, expect, it } from 'vitest';
import { notAvailable, renderDataSources, renderDataQuality, renderModelComparison, renderFinal, renderCalibration, renderExplanations, RENDERERS, WAITING_REASON } from '../src/model-page/render.js';

describe('Model & Data renderers', () => {
  it('shows a not-available state with the reason', () => {
    const box = document.createElement('div');
    notAvailable(box, 'Model comparison', WAITING_REASON['model-comparison']);
    expect(box.textContent).toContain('Model comparison: not yet available');
    expect(box.textContent).toContain('P5');
  });

  it('renders survey sources with published and measured counts', () => {
    const box = document.createElement('div');
    renderDataSources(box, { sources: [
      { name: 'Women', published_records: 724115, published_records_source: 'catalog', measured: null },
      { name: 'Men', published_records: 101839, published_records_source: 'catalog', measured: { rows: 101839, count_check: 'match' } },
    ] });
    expect(box.textContent).toContain('7,24,115');
    expect(box.textContent).toContain('not yet measured');
    expect(box.textContent).toContain('match');
  });

  it('renders model comparison, final results and suppresses small subgroups', () => {
    const box = document.createElement('div');
    renderModelComparison(box, {
      selected: 'xgboost', rows_used: 657532, majority_class_accuracy: 0.992, selection_reason: 'xgboost: lowest log loss', notes: [],
      rows: [
        { candidate: 'xgboost', status: 'ok', metrics: { log_loss: 0.05123, brier: 0.0101, roc_auc: 0.8, pr_auc: 0.1 }, accuracy_at_05: 0.99, duration_seconds: 61 },
        { candidate: 'random_forest', status: 'failed', metrics: null, accuracy_at_05: null, duration_seconds: 3 },
      ],
    });
    expect(box.textContent).toContain('xgboost (selected)');
    expect(box.textContent).toContain('0.0512');
    expect(box.textContent).toContain('random forest — failed');
    expect(box.textContent).toContain('99.2 % accurate');
    renderFinal(box, { metrics: [{ name: 'ROC-AUC', value: 0.81, ci_low: 0.79, ci_high: 0.83 }], subgroups: [{ name: 'Rural women', positives: 40, roc_auc: 0.7 }] });
    expect(box.textContent).toContain('0.790 – 0.830');
    expect(box.textContent).toContain('insufficient data');
    expect(box.textContent).not.toContain('0.700');
  });

  it('charts always come with a data table and a not-causes note', async () => {
    const box = document.createElement('div');
    await renderCalibration(box, { method: 'isotonic', curves: [{ label: 'after', points: [[0.1, 0.12]] }] }, null);
    expect(box.querySelector('canvas').getAttribute('aria-label')).toMatch(/Calibration/);
    expect(box.querySelector('table')).not.toBeNull();
    await renderExplanations(box, { features: [{ name: 'Systolic BP', mean_abs_shap: 0.4 }, { name: 'Age', mean_abs_shap: 0.6 }] }, null);
    expect([...box.querySelectorAll('tbody tr td:first-child')].map((t) => t.textContent)).toEqual(['Age', 'Systolic BP']);
    expect(box.textContent).toContain('not causes');
  });

  it('renders the data-quality report and the experimental thresholds', async () => {
    const box = document.createElement('div');
    renderDataQuality(box, {
      usable_labelled_records: 821915, record_count_rule: 'D-045: all records',
      counts: [{ stage: 'usable labelled records', women: 720556, men: 101359, total: 821915 }],
      target: [{ group: 'all', positive: 6120, positive_pct: 0.745, weighted_positive_pct: 0.76 }],
      leakage: { checks: [{ id: 'L1', title: 'Target not a feature', status: 'pass', detail: 'ok' }] },
      warnings: ['bmi missing for some men'],
    });
    expect(box.textContent).toContain('8,21,915');
    expect(box.textContent).toContain('L1 Target not a feature');
    expect(box.textContent).toContain('bmi missing');
    await renderCalibration(box, {
      method: 'sigmoid', curves: [{ label: 'after', points: [[0.01, 0.012]] }],
      thresholds: [{ name: 'T_youden', threshold: 0.0123, sensitivity: 0.7, specificity: 0.6, precision: 0.02 }],
      threshold_note: 'Experimental cut-offs, never used to label anyone.',
    }, null);
    expect(box.textContent).toContain('T_youden');
    expect(box.textContent).toContain('never used to label anyone');
    expect(Object.keys(RENDERERS)).toContain('data-quality');
  });
});
