/** Model & Data page entry. */
import '@fontsource-variable/fraunces';
import '../styles/base.css';
import '../styles/model.css';
import { Chart, LineController, BarController, LineElement, BarElement, PointElement, LinearScale, CategoryScale, Legend, Tooltip } from 'chart.js';
import { api } from '../api/client.js';
import { RENDERERS, WAITING_REASON, notAvailable, tile } from './render.js';

Chart.register(LineController, BarController, LineElement, BarElement, PointElement, LinearScale, CategoryScale, Legend, Tooltip);
// dark theme (D-041): axis text and grid lines from the tokens
const tokens = getComputedStyle(document.documentElement);
Chart.defaults.color = tokens.getPropertyValue('--chart-neutral').trim();
Chart.defaults.borderColor = tokens.getPropertyValue('--chart-grid').trim();

const TITLES = {
  'data-sources': 'Survey files',
  'data-quality': 'Data quality report',
  'model-comparison': 'Model comparison',
  calibration: 'Calibration report',
  'final-evaluation': 'Final evaluation',
  explanations: 'Explanation summary',
  versions: 'Model registry',
  'cohort-validation': 'Cohort validation',
  'cohort-model-comparison': 'Cohort model comparison',
  'cohort-evaluation': 'Cohort model test results',
  'cohort-landmarks': 'Predictions from later visits',
  'survival-counts': 'NHANES data counts',
  'survival-models-laboratory': 'Model comparison (with cholesterol)',
  'survival-models-office': 'Model comparison (without blood test)',
  'survival-evaluation-laboratory': 'Test results (with cholesterol)',
  'survival-evaluation-office': 'Test results (without blood test)',
  'survival-external-laboratory': 'NHANES III check (with cholesterol)',
  'survival-external-office': 'NHANES III check (without blood test)',
  'survival-india': 'Indian recalibration',
};

async function load(name) {
  try {
    return await api(`/api/reports/${name}`);
  } catch {
    return null;
  }
}

async function main() {
  const tiles = document.querySelector('[data-tiles]');
  const [risk, sources, final, health, cohort] = await Promise.all([
    load('risk-engine'), load('data-sources'), load('final-evaluation'), api('/api/health').catch(() => null), load('cohort-evaluation'),
  ]);

  const published = sources ? sources.sources.reduce((n, s) => n + s.published_records, 0) : null;
  const measured = sources && sources.sources.every((s) => s.measured) ? sources.sources.reduce((n, s) => n + s.measured.rows, 0) : null;
  const auc = final?.metrics?.find((m) => m.name === 'ROC-AUC');
  const riskCells = risk ? risk.laboratory.reproduced + risk.non_laboratory.reproduced : null;
  const riskTotal = risk ? risk.laboratory.cells + risk.non_laboratory.cells : null;
  tiles.append(
    tile('NFHS-5 records (published)', published === null ? '—' : published.toLocaleString('en-IN'), 'Women + men, as published; our own count comes after extraction'),
    tile('Counted in our files', measured === null ? '—' : measured.toLocaleString('en-IN'), 'After the DHS files are approved and extracted (Gate A)'),
    tile('ML test ROC-AUC', auc ? auc.value.toFixed(3) : '—', auc ? `95% CI ${auc.ci_low.toFixed(3)}–${auc.ci_high.toFixed(3)}` : 'After the final evaluation'),
    tile('Risk engine check', riskCells === null ? '—' : `${riskCells.toLocaleString('en-IN')} / ${riskTotal.toLocaleString('en-IN')}`, 'Published WHO South Asia chart cells reproduced exactly'),
    tile('10-year cohort model C-index', cohort ? cohort.selected_model.c_index.estimate.toFixed(3) : '—', cohort ? 'Simulated cohort, test split' : 'After the cohort evaluation (P15)'),
  );
  document.querySelector('[data-risk-check]').textContent = risk
    ? `Reproduces ${riskCells} of ${riskTotal} published South Asia chart cells (laboratory ${risk.laboratory.reproduced}/${risk.laboratory.cells}, BMI-based ${risk.non_laboratory.reproduced}/${risk.non_laboratory.cells})`
    : 'Not yet available (start the local service)';
  if (health && health.ml_model !== 'unavailable') document.querySelector('[data-ml-status]').textContent = 'Model available';

  for (const container of document.querySelectorAll('[data-report]')) {
    const name = container.dataset.report;
    const report = name === 'data-sources' ? sources : name === 'final-evaluation' ? final : name === 'cohort-evaluation' ? cohort : await load(name);
    const render = RENDERERS[name];
    if (report && render) await render(container, report, Chart);
    else notAvailable(container, TITLES[name], WAITING_REASON[name]);
  }
}

main();
