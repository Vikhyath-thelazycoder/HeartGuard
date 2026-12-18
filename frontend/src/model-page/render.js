/**
 * Report renderers for the Model & Data page (docs/09 §3). Every number comes from a
 * report served by the API; a missing report shows "Not yet available" (AC-UI-07).
 * Each chart has a data table alternative.
 */
import { el, clear } from '../lib/dom.js';

const fmt = (v, digits = 3) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(digits) : '—');
const int = (v) => (typeof v === 'number' ? v.toLocaleString('en-IN') : '—');

export function notAvailable(container, what, reason) {
  clear(container);
  container.append(
    el('div', { class: 'not-available' }, [
      el('p', { class: 'na-title', text: `${what}: not yet available` }),
      el('p', { class: 'small', text: reason }),
    ]),
  );
}

function table(headers, rows, caption) {
  return el('div', { class: 'table-wrap' }, [
    el('table', { class: 'data-table' }, [
      caption ? el('caption', { text: caption }) : null,
      el('thead', {}, [el('tr', {}, headers.map((h) => el('th', { scope: 'col', text: h })))]),
      el('tbody', {}, rows.map((r) => el('tr', {}, r.map((c) => el('td', { text: c }))))),
    ]),
  ]);
}

export function tile(label, value, note) {
  return el('div', { class: 'tile card' }, [
    el('p', { class: 'tile-label', text: label }),
    el('p', { class: 'tile-value', text: value }),
    el('p', { class: 'small', text: note }),
  ]);
}

export function renderDataSources(container, report) {
  clear(container);
  const rows = report.sources.map((s) => [
    s.name,
    int(s.published_records),
    s.measured ? int(s.measured.rows) : 'not yet measured',
    s.measured ? s.measured.count_check : '—',
  ]);
  container.append(
    el('h3', { class: 'card-title', text: 'Survey files' }),
    table(['Source', 'Published records', 'Counted in our files', 'Count check'], rows),
    el('p', { class: 'small', text: report.sources.map((s) => s.published_records_source).join(' ') }),
  );
}

export function renderDataQuality(container, report) {
  clear(container);
  container.append(
    el('h3', { class: 'card-title', text: `Data quality · ${int(report.usable_labelled_records)} usable records` }),
    table(['Stage', 'Women', 'Men', 'Total'], report.counts.map((c) => [c.stage, int(c.women), int(c.men), int(c.total)]), 'Records at each step'),
    table(
      ['Group', 'Reported heart disease', 'Share', 'Survey-weighted share'],
      report.target.map((t) => [t.group, int(t.positive), `${fmt(t.positive_pct, 2)} %`, `${fmt(t.weighted_positive_pct, 2)} %`]),
      'Target: currently has heart disease',
    ),
    table(['Check', 'Status', 'Detail'], report.leakage.checks.map((c) => [`${c.id} ${c.title}`, c.status, c.detail]), 'Leakage audit'),
    el('p', { class: 'small', text: report.record_count_rule }),
    ...report.warnings.map((w) => el('p', { class: 'note warning-note', text: `⚠ ${w}` })),
  );
}

export function renderModelComparison(container, report) {
  clear(container);
  const rows = report.rows.map((r) => {
    const m = r.metrics ?? {};
    return [
      r.candidate.replaceAll('_', ' ') + (r.candidate === report.selected ? ' (selected)' : '') + (r.status === 'failed' ? ' — failed' : ''),
      fmt(m.log_loss, 4), fmt(m.brier, 4), fmt(m.roc_auc), fmt(m.pr_auc), fmt(r.accuracy_at_05),
      `${Math.round(r.duration_seconds)} s`,
    ];
  });
  container.append(
    table(['Model', 'Log loss ↓', 'Brier ↓', 'ROC-AUC', 'PR-AUC', 'Accuracy', 'Train time'], rows,
      `Out-of-fold, train + validation (${int(report.rows_used)} rows) · same folds for all models`),
    el('p', { class: 'small', text: `Always answering "no" would be ${(report.majority_class_accuracy * 100).toFixed(1)} % accurate, so accuracy alone says little.` }),
    report.selection_reason ? el('p', { class: 'small', text: report.selection_reason }) : null,
    ...(report.notes ?? []).map((n) => el('p', { class: 'small', text: n })),
  );
}

export function renderFinal(container, report) {
  clear(container);
  container.append(
    table(
      ['Metric', 'Value', '95% CI'],
      report.metrics.map((m) => [m.name, fmt(m.value), `${fmt(m.ci_low)} – ${fmt(m.ci_high)}`]),
      'Held-out test set, evaluated once',
    ),
  );
  if (report.subgroups?.length) {
    container.append(
      table(
        ['Subgroup', 'Positives', 'ROC-AUC', 'Note'],
        report.subgroups.map((g) => [g.name, int(g.positives), g.positives >= 100 ? fmt(g.roc_auc) : '—', g.positives >= 100 ? '' : 'insufficient data (< 100 positives)']),
        'Subgroups',
      ),
    );
  }
  if (report.heldout_states) {
    const h = report.heldout_states;
    container.append(el('p', { class: 'small', text: `Held-out states: ROC-AUC ${fmt(h.metrics.roc_auc)} on ${int(h.evaluation_rows)} rows. ${h.note}` }));
  }
  if (report.weighted_metrics) {
    container.append(el('p', { class: 'small', text: `Survey-weighted: Brier ${fmt(report.weighted_metrics.brier, 4)}, ROC-AUC ${fmt(report.weighted_metrics.roc_auc)}.` }));
  }
  for (const item of report.limitations ?? []) container.append(el('p', { class: 'small', text: item }));
}

export function renderVersions(container, report) {
  clear(container);
  container.append(
    table(['Model version', 'SHA-256', 'Active'], report.models.map((m) => [m.version, m.sha256.slice(0, 16) + '…', m.active ? 'yes' : ''])),
  );
}

/** Calibration curves and SHAP bars: chart (if Chart.js is available) + data table. */
export async function renderCalibration(container, report, chartLib) {
  clear(container);
  const canvas = el('canvas', { role: 'img', 'aria-label': 'Calibration curves: predicted against observed probability' });
  container.append(el('div', { class: 'chart-box' }, [canvas]));
  if (chartLib) {
    const css = getComputedStyle(document.documentElement);
    const colors = [css.getPropertyValue('--chart-2').trim(), css.getPropertyValue('--chart-1').trim()];
    new chartLib(canvas, {
      type: 'line',
      data: {
        datasets: [
          ...report.curves.map((c, i) => ({ label: c.label, data: c.points.map(([x, y]) => ({ x, y })), borderColor: colors[i % 2], backgroundColor: colors[i % 2], borderDash: i ? [] : [6, 4] })),
          { label: 'Perfect agreement', data: [{ x: 0, y: 0 }, { x: 1, y: 1 }], borderColor: css.getPropertyValue('--chart-neutral').trim(), borderDash: [2, 4], pointRadius: 0 },
        ],
      },
      options: { parsing: false, animation: false, scales: { x: { type: 'linear', min: 0, max: 1, title: { display: true, text: 'Predicted probability' } }, y: { min: 0, max: 1, title: { display: true, text: 'Observed proportion' } } } },
    });
  }
  container.append(
    table(['Curve', 'Predicted', 'Observed'], report.curves.flatMap((c) => c.points.map(([x, y]) => [c.label, fmt(x), fmt(y)])), 'Calibration data'),
    report.method ? el('p', { class: 'small', text: `Calibration method: ${report.method}` }) : null,
  );
  if (report.thresholds?.length) {
    container.append(
      table(
        ['Threshold', 'Value', 'Sensitivity', 'Specificity', 'Precision'],
        report.thresholds.map((t) => [t.name, fmt(t.threshold, 4), fmt(t.sensitivity), fmt(t.specificity), fmt(t.precision)]),
        'Experimental thresholds',
      ),
      el('p', { class: 'small', text: report.threshold_note }),
    );
  }
}

export async function renderExplanations(container, report, chartLib) {
  clear(container);
  const features = [...report.features].sort((a, b) => b.mean_abs_shap - a.mean_abs_shap);
  const canvas = el('canvas', { role: 'img', 'aria-label': 'Mean absolute SHAP value per feature' });
  container.append(el('div', { class: 'chart-box' }, [canvas]));
  if (chartLib) {
    const color = getComputedStyle(document.documentElement).getPropertyValue('--chart-1').trim();
    new chartLib(canvas, {
      type: 'bar',
      data: { labels: features.map((f) => f.name), datasets: [{ label: 'Mean |SHAP|', data: features.map((f) => f.mean_abs_shap), backgroundColor: color }] },
      options: { indexAxis: 'y', animation: false, plugins: { legend: { display: false } } },
    });
  }
  container.append(
    table(['Feature', 'Mean |SHAP|'], features.map((f) => [f.name, fmt(f.mean_abs_shap)])),
    el('p', { class: 'small', text: 'Mean |SHAP| on a validation sample. These show what the model uses, not causes.' }),
  );
}

// --- simulated 10-year cohort (P13-P16, D-048): every block carries the simulated label ---

const NAMES = {
  dummy: 'Dummy (same risk for everyone)',
  cox: 'Cox proportional hazards',
  discrete_logistic: 'Discrete-time logistic',
  discrete_xgboost: 'Discrete-time XGBoost',
};
const ci = (m) => (m ? `${fmt(m.estimate)} (${fmt(m.ci_low)}–${fmt(m.ci_high)})` : '—');
const pct = (v, digits = 1) => (typeof v === 'number' ? `${(v * 100).toFixed(digits)} %` : '—');

function simulatedLabel(label) {
  return el('p', { class: 'note simulated-note', text: `${label}. Simulated people, not real patients; shown here and in the report only, never as a personal result.` });
}

export function renderCohortValidation(container, report) {
  clear(container);
  const s = report.summary;
  const key = report.checks.filter((c) => !/ \d{2}-\d{2}$/.test(c.group)); // per-age-band rows go in the full table
  container.append(
    el('h3', { class: 'card-title', text: `Does the simulated cohort match published Indian figures? ${s.pass} pass · ${s.explained} explained · ${s.fail} fail` }),
    simulatedLabel(report.label),
    table(
      ['Check', 'Group', 'Published', 'Generated', 'Difference', 'Status'],
      key.map((c) => [c.name.replaceAll('_', ' '), c.group, c.target === null ? '—' : String(c.target), String(c.generated), c.relative_difference === null ? '—' : pct(c.relative_difference), c.status]),
      `Tolerance ±${pct(report.tolerance, 0)} relative, per sex`,
    ),
    el('details', {}, [
      el('summary', { text: `All ${report.checks.length} checks, including every age group` }),
      table(['Check', 'Group', 'Published', 'Generated', 'Status', 'Note'], report.checks.map((c) => [c.name.replaceAll('_', ' '), c.group, c.target === null ? '—' : String(c.target), String(c.generated), c.status, c.note])),
    ]),
  );
}

export function renderCohortModels(container, report) {
  clear(container);
  const rows = Object.entries(report.validation).map(([name, m]) => [
    NAMES[name] + (name === report.selected ? ' (selected)' : ''),
    fmt(m.integrated_brier, 5), fmt(m.auc_10y), fmt(m.c_index), fmt(m.calibration.o_e), m.calibration.slope === null ? '—' : fmt(m.calibration.slope),
  ]);
  container.append(
    el('h3', { class: 'card-title', text: `${report.window_years ?? report.horizon_years}-year models compared on the validation split` }),
    table(['Model', 'Integrated Brier ↓', 'AUC', 'C-index', 'Observed / expected', 'Slope'], rows, `Train ${int(report.split_counts.train)} · validation ${int(report.split_counts.validation)} · calibration ${int(report.split_counts.calibration)} · test ${int(report.split_counts.test)} people`),
    el('p', { class: 'small', text: `Rule: ${report.selection_rule}. Recalibrated: ${report.calibration_split.recalibrated ? 'yes' : 'no (already within the configured band)'}.` }),
  );
}

export async function renderCohortEvaluation(container, report, chartLib) {
  clear(container);
  const sel = report.selected_model;
  const w = report.window_years ?? 10;
  const groups = report.calibration.by_group;
  const canvas = el('canvas', { role: 'img', 'aria-label': `Predicted against observed ${w}-year risk by tenth of predicted risk` });
  container.append(
    el('h3', { class: 'card-title', text: `${NAMES[report.selected]} · test split read once (${int(report.test_people)} people, ${int(report.test_cvd_events)} first heart attacks or strokes)` }),
    simulatedLabel(report.label),
    table(
      ['Measure', 'Result (95% bootstrap interval)'],
      [
        ['C-index', ci(sel.c_index)],
        [`AUC at ${w} years`, ci(sel.auc_10y)],
        ['Observed / expected', ci(sel.o_e)],
        ['Calibration slope', ci(sel.calibration_slope)],
        ['Average error vs true risk', ci(sel.mae_vs_true_risk)],
      ],
      `Every simulated person's true risk is known (mean ${pct(report.true_risk.mean)}); the dummy model's error is ${fmt(report.dummy_mae_vs_true_risk)}`,
    ),
    el('div', { class: 'chart-box' }, [canvas]),
  );
  if (chartLib) {
    const css = getComputedStyle(document.documentElement);
    const top = Math.max(...groups.map((g) => Math.max(g.predicted, g.observed))) * 1.1;
    new chartLib(canvas, {
      type: 'line',
      data: {
        datasets: [
          { label: 'Observed (Aalen–Johansen)', data: groups.map((g) => ({ x: g.predicted, y: g.observed })), borderColor: css.getPropertyValue('--chart-1').trim(), backgroundColor: css.getPropertyValue('--chart-1').trim() },
          { label: 'Perfect agreement', data: [{ x: 0, y: 0 }, { x: top, y: top }], borderColor: css.getPropertyValue('--chart-neutral').trim(), borderDash: [2, 4], pointRadius: 0 },
        ],
      },
      options: { parsing: false, animation: false, scales: { x: { type: 'linear', min: 0, max: top, title: { display: true, text: `Predicted ${w}-year risk` } }, y: { min: 0, max: top, title: { display: true, text: 'Observed' } } } },
    });
  }
  container.append(table(['Risk group', 'People', 'Predicted', 'Observed'], groups.map((g) => [String(g.group), int(g.people), pct(g.predicted), pct(g.observed)]), 'Calibration by tenth of predicted risk'));
  const who = report.who_comparison;
  if (who) {
    const rows = [['c_index', 'C-index'], ['auc_10y', 'AUC at 10 years'], ['o_e', 'Observed / expected'], ['mae_vs_true_risk', 'Average error vs true risk']];
    container.append(
      table(['Measure', 'WHO 2019 South Asia', 'This model'], rows.map(([k, label]) => [label, ci(who.who_2019_south_asia[k]), ci(who.selected_model[k])]), `Same ${int(who.rows)} people, ${who.ages}`),
      el('p', { class: 'small', text: 'The simulation uses the INTERHEART / INTERSTROKE risk numbers that this model learns from, so it has a home advantage; the WHO engine was built on other cohorts and is an independent check.' }),
    );
  }
  container.append(
    table(['By', 'Group', 'People', 'Events', 'C-index', 'Observed / expected', 'Error vs truth'], report.subgroups.map((g) => [g.by.replace('_', ' '), g.group, int(g.people), int(g.cvd_events), fmt(g.c_index), fmt(g.o_e), fmt(g.mae_vs_true_risk)]), 'Subgroups (per sex and per source, D-050, D-051)'),
  );
  if (report.explanation?.length) {
    container.append(
      table(['Input', 'Average contribution', 'Direction'], report.explanation.map((e) => [e.feature.replaceAll('_', ' '), fmt(e.mean_abs_contribution), e.direction]), 'What drives the predictions (what the model uses, not causes)'),
    );
  }
}

export function renderCohortLandmarks(container, report) {
  clear(container);
  container.append(
    el('h3', { class: 'card-title', text: 'Predictions from later visits' }),
    el('p', { class: 'small', text: 'From a later visit, the model uses that visit\'s measurements to predict the rest of the 10 years, for people still followed then. Year 10 is the end of follow-up, so nothing after it can be predicted or checked.' }),
    table(
      ['From', 'Window', 'Test people', 'Model', 'C-index', 'Observed / expected', 'Error vs true risk'],
      report.landmarks.map((r) => [`Year ${r.landmark} visit`, `next ${r.window_years} years`, int(r.test_people), NAMES[r.selected], ci(r.selected_model.c_index), ci(r.selected_model.o_e), ci(r.selected_model.mae_vs_true_risk)]),
    ),
  );
}

// --- P19: multi-year risk from real NHANES follow-up -------------------------------------
const FEATURE_SET = { laboratory: 'with cholesterol (laboratory)', office: 'without blood test (office: what the phone has)' };
const SURVEY = { nhanes: 'NHANES 1999–2018 (model data)', nhanes3: 'NHANES III 1988–1994 (external check)' };
const yrs = (h) => `${h} year${h === 1 ? '' : 's'}`;

function caveat(report) {
  return el('p', { class: 'note', text: report.caveat ?? 'Risk of dying from heart disease, learned from US adults (NHANES). It is not the risk of a heart attack or stroke that you survive, and it is not a diagnosis.' });
}

export function renderSurvivalCounts(container, report) {
  clear(container);
  container.append(el('h3', { class: 'card-title', text: `Who is in the data (follow-up to ${report.follow_up_end})` }));
  for (const [name, s] of Object.entries(report.surveys)) {
    container.append(
      table(['Step', 'People left'], s.steps.map(([step, n]) => [step, int(n)]), SURVEY[name] ?? name),
      el('p', { class: 'small', text: `${int(s.people)} people · ${int(s.deaths)} deaths, ${int(s.heart_disease_deaths)} from heart disease and ${int(s.stroke_deaths)} from stroke · median follow-up ${s.median_follow_up_years} years · complete rows: ${Object.entries(s.complete_by_feature_set).map(([k, v]) => `${k} ${int(v)}`).join(', ')}` }),
    );
  }
}

export function renderSurvivalModels(container, report) {
  clear(container);
  const rows = [];
  for (const [name, m] of Object.entries(report.validation)) {
    for (const h of m.horizons) {
      rows.push([`${NAMES[name] ?? name}${name === report.selected ? ' (selected)' : ''}`, yrs(h.years), fmt(m.integrated_brier, 5), int(h.events), fmt(h.c_index), fmt(h.auc), fmt(h.calibration.o_e), fmt(h.calibration.slope)]);
    }
  }
  const sc = report.split_counts;
  const cal = report.calibration_split;
  container.append(
    el('h3', { class: 'card-title', text: `Models compared on the validation split: ${FEATURE_SET[report.feature_set] ?? report.feature_set}` }),
    table(['Model', 'Horizon', 'Integrated Brier ↓', 'Deaths by then', 'C-index', 'AUC', 'Observed / expected', 'Slope'], rows, `Train ${int(sc.train)} · validation ${int(sc.validation)} · calibration ${int(sc.calibration)} · test ${int(sc.test)} people`),
    el('p', { class: 'small', text: `Rule: ${report.selection_rule}. Recalibrated: ${cal.recalibrated ? `yes (intercept ${fmt(cal.intercept)}, slope ${fmt(cal.slope)})` : 'no (already within the configured band)'}.` }),
  );
}

function survivalResult(container, report, heading) {
  clear(container);
  container.append(
    el('h3', { class: 'card-title', text: `${heading}: ${FEATURE_SET[report.feature_set] ?? report.feature_set} · ${NAMES[report.selected] ?? report.selected} · ${int(report.people)} people, ${int(report.events)} heart-disease deaths` }),
    caveat(report),
    table(
      ['Horizon', 'C-index (95% interval)', 'AUC', 'Observed / expected', 'Calibration slope', 'Mean predicted'],
      report.horizons.map((h) => [yrs(h.years), ci(h.c_index), ci(h.auc), ci(h.o_e), ci(h.calibration_slope), pct(report.mean_predicted?.[String(Number(h.years).toFixed(1))], 2)]),
      `${report.split}. Integrated Brier ${fmt(report.integrated_brier, 5)}. ${int(report.other_deaths)} deaths from other causes are a competing risk.`,
    ),
    el('details', {}, [
      el('summary', { text: 'Subgroups (sex, age)' }),
      table(['By', 'Group', 'People', 'Deaths', 'C-index', 'AUC', 'Observed / expected', 'Slope'], report.subgroups.map((g) => [g.by.replace('_', ' '), g.group, int(g.people), int(g.events), fmt(g.c_index), fmt(g.auc), fmt(g.o_e), fmt(g.calibration_slope)])),
    ]),
  );
}

export function renderSurvivalEvaluation(container, report) {
  survivalResult(container, report, 'Test split, read once');
}

export function renderSurvivalExternal(container, report) {
  survivalResult(container, report, 'External check on NHANES III (1988–1994)');
}

export function renderSurvivalIndia(container, report) {
  clear(container);
  const bands = Object.keys(report.ratios.male);
  const rows = ['male', 'female'].flatMap((sex) => bands.map((b) => [sex === 'male' ? 'Men' : 'Women', b, fmt(report.india_rates_per_100k[sex][b], 1), fmt(report.ratios[sex][b]), report.borrowed?.[sex]?.[b] ? `borrowed from ${report.borrowed[sex][b]}` : '']));
  container.append(
    el('h3', { class: 'card-title', text: `Indian recalibration (${report.india_source}, ${report.india_year})` }),
    el('p', { class: 'small', text: report.method }),
    table(['Sex', 'Age', 'India deaths per 1,00,000 a year', 'India / US ratio', 'Note'], rows, `A band with fewer than ${report.min_us_deaths_per_band} US deaths uses the nearest band's ratio`),
  );
}

export const RENDERERS = {
  'data-sources': renderDataSources,
  'data-quality': renderDataQuality,
  'model-comparison': renderModelComparison,
  calibration: renderCalibration,
  'final-evaluation': renderFinal,
  explanations: renderExplanations,
  versions: renderVersions,
  'cohort-validation': renderCohortValidation,
  'cohort-model-comparison': renderCohortModels,
  'cohort-evaluation': renderCohortEvaluation,
  'cohort-landmarks': renderCohortLandmarks,
  'survival-counts': renderSurvivalCounts,
  'survival-models-laboratory': renderSurvivalModels,
  'survival-models-office': renderSurvivalModels,
  'survival-evaluation-laboratory': renderSurvivalEvaluation,
  'survival-evaluation-office': renderSurvivalEvaluation,
  'survival-external-laboratory': renderSurvivalExternal,
  'survival-external-office': renderSurvivalExternal,
  'survival-india': renderSurvivalIndia,
};

export const WAITING_REASON = {
  'data-quality': 'Produced by the data pipeline (P3) after the NFHS-5 files are approved and extracted.',
  'model-comparison': 'Produced when the models are trained (P5).',
  calibration: 'Produced after calibration (P6).',
  'final-evaluation': 'Produced by the one-time final test evaluation (P6).',
  explanations: 'Produced with the explanation analysis (P7).',
  versions: 'Produced when a model is registered (P6).',
  'data-sources': 'Start the local service with: heartguard serve',
  'cohort-validation': 'Produced by: heartguard cohort generate, then heartguard cohort validate (P14).',
  'cohort-model-comparison': 'Produced by: heartguard cohort train (P15).',
  'cohort-evaluation': 'Produced by the one-time test evaluation: heartguard cohort evaluate (P15).',
  'cohort-landmarks': 'Produced by: heartguard cohort train / evaluate --landmark 1 (and 5).',
  'survival-counts': 'Produced by: heartguard survival download, then heartguard survival prepare (P19).',
  'survival-models-laboratory': 'Produced by: heartguard survival train --features laboratory (P19).',
  'survival-models-office': 'Produced by: heartguard survival train --features office (P19).',
  'survival-evaluation-laboratory': 'Produced by the one-time test evaluation: heartguard survival evaluate --features laboratory (P19).',
  'survival-evaluation-office': 'Produced by the one-time test evaluation: heartguard survival evaluate --features office (P19).',
  'survival-external-laboratory': 'Produced by the one-time NHANES III check: heartguard survival external --features laboratory (P19).',
  'survival-external-office': 'Produced by the one-time NHANES III check: heartguard survival external --features office (P19).',
  'survival-india': 'Needs published Indian heart-disease death rates in configs/survival.yaml, then: heartguard survival recalibrate (P19).',
};
