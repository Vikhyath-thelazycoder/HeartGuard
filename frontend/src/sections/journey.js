/** Home journey: scroll progress -> hero video, 3D anatomy, chapter cards and labels (D-042). */
import anatomy from '../content/anatomy.json';
import { el, hasWebGL } from '../lib/dom.js';
import { LAYOUT, CHAPTERS, buildTimelineSpec, journeyHeight, stateAt, staticState } from '../scroll/timeline.js';

export const STEPS = anatomy.steps;
export const PROBLEM_LABELS = anatomy.problem.labels;

export function applyLayout(root, layout = LAYOUT) {
  const style = root.style;
  style.setProperty('--journey-h', `${journeyHeight(STEPS.length, layout)}vh`);
  for (const id of [...CHAPTERS, 'step', 'outro']) style.setProperty(`--${id}-h`, `${layout[id]}vh`);
}

const SVG = 'http://www.w3.org/2000/svg';

function buildLabels(container) {
  const labels = {};
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'callouts');
  container.append(svg);
  const add = (id, node, problem) => {
    const line = document.createElementNS(SVG, 'polyline');
    const dot = document.createElementNS(SVG, 'circle');
    line.setAttribute('class', problem ? 'callout-line is-problem' : 'callout-line');
    dot.setAttribute('class', problem ? 'callout-dot is-problem' : 'callout-dot');
    dot.setAttribute('r', '3.5');
    svg.append(line, dot);
    container.append(node);
    labels[id] = Object.assign(node, { callout: { line, dot } });
  };
  STEPS.forEach((step, i) => {
    add(step.id, el('div', { class: 'part-label glass', dataset: { part: step.id } }, [
      el('span', { class: 'part-count', text: `${i + 1} / ${STEPS.length}` }),
      el('span', { class: 'part-name', text: step.label ?? step.name }),
    ]));
  });
  for (const item of PROBLEM_LABELS) {
    add(item.id, el('div', { class: 'part-label problem-label glass', dataset: { part: item.id } }, [el('span', { class: 'part-name', text: item.name })]), true);
  }
  return labels;
}

/**
 * Atlas-style callouts: labels stack in a column on each side of the anatomy, never overlapping,
 * each joined to its point by a leader line. anchors: [{ id, x, y }] in canvas pixels.
 */
export function layoutCallouts(anchors, { height = 34, gap = 10, offset = 64, width = Infinity, labelWidth = 210 } = {}) {
  if (!anchors.length) return [];
  const xs = anchors.map((a) => a.x);
  const centre = xs.reduce((sum, x) => sum + x, 0) / xs.length;
  const columns = {
    left: Math.max(labelWidth + 16, Math.min(...xs) - offset),
    right: Math.min(width - labelWidth - 16, Math.max(...xs) + offset),
  };
  const out = [];
  for (const side of ['left', 'right']) {
    const group = anchors.filter((a) => (a.x < centre) === (side === 'left')).sort((a, b) => a.y - b.y);
    let previous = -Infinity;
    const ys = group.map((a) => (previous = Math.max(a.y, previous + height + gap)));
    // keep the stack centred on its anchors (a constant shift keeps the spacing)
    const shift = group.length ? ys.reduce((sum, y, i) => sum + y - group[i].y, 0) / group.length : 0;
    group.forEach((a, i) => out.push({ id: a.id, ax: a.x, ay: a.y, x: columns[side], y: ys[i] - shift, side }));
  }
  return out;
}

/** Apply a visual state to the DOM (hero copy, video, chapter and step cards, callout labels). */
export function applyState(dom, state, positions) {
  if (dom.hero) dom.hero.style.setProperty('--hero-o', state.hero.toFixed(3));
  if (dom.video) dom.video.style.opacity = state.video.toFixed(3);
  dom.chapters?.forEach((node) => node.classList.toggle('is-active', node.dataset.chapter === state.chapter));
  dom.steps.forEach((li, i) => li.classList.toggle('is-active', i === state.activeIndex));
  const opacity = { plaque: state.plaque ?? 0, infarct: state.infarct ?? 0 };
  for (const step of STEPS) opacity[step.id] = state.label[step.id] ?? 0;
  const anchors = [];
  for (const [id, value] of Object.entries(opacity)) {
    const label = dom.labels[id];
    if (!label) continue;
    label.style.opacity = value.toFixed(3);
    label.callout?.line.style.setProperty('opacity', value.toFixed(3));
    label.callout?.dot.style.setProperty('opacity', value.toFixed(3));
    if (value > 0.01 && positions?.[id]) anchors.push({ id, ...positions[id] });
  }
  for (const step of STEPS) dom.labels[step.id]?.classList.toggle('is-active', STEPS[state.activeIndex]?.id === step.id);
  const width = typeof window === 'undefined' ? Infinity : window.innerWidth;
  for (const c of layoutCallouts(anchors, { width })) {
    const label = dom.labels[c.id];
    label.classList.toggle('is-left', c.side === 'left');
    label.style.transform = `translate(${c.x.toFixed(1)}px, ${c.y.toFixed(1)}px)${c.side === 'left' ? ' translateX(-100%)' : ''}`;
    if (!label.callout) continue;
    const elbow = c.side === 'left' ? c.x + 14 : c.x - 14;
    label.callout.line.setAttribute('points', `${c.ax.toFixed(1)},${c.ay.toFixed(1)} ${elbow.toFixed(1)},${c.y.toFixed(1)} ${c.x.toFixed(1)},${c.y.toFixed(1)}`);
    label.callout.dot.setAttribute('cx', c.ax.toFixed(1));
    label.callout.dot.setAttribute('cy', c.ay.toFixed(1));
  }
}

/** Muted loop behind the hero; never autoplays for reduced motion, pauses once scrolled away. */
function heroVideo(video, reducedMotion) {
  if (!video) return () => {};
  if (reducedMotion) {
    video.removeAttribute('autoplay');
    video.pause();
    return () => {};
  }
  video.muted = true;
  const play = () => video.play().catch(() => {});
  play();
  return (visible) => {
    if (visible && video.paused) play();
    else if (!visible && !video.paused) video.pause();
  };
}

export async function initJourney({ root, reducedMotion, trackJourney, onState = () => {} }) {
  applyLayout(root);
  const stage = root.querySelector('[data-stage]');
  const canvas = root.querySelector('[data-heart-canvas]');
  const loading = root.querySelector('[data-heart-loading]');
  const fallback = root.querySelector('[data-heart-fallback]');
  const dom = {
    hero: root.querySelector('[data-hero]'),
    video: root.querySelector('[data-hero-video]'),
    chapters: [...root.querySelectorAll('[data-chapter]')],
    steps: [...root.querySelectorAll('[data-step]')],
    labels: buildLabels(root.querySelector('[data-stage-labels]')),
  };
  const spec = buildTimelineSpec(STEPS);
  const syncVideo = heroVideo(dom.video, reducedMotion);
  const showFallback = () => {
    canvas.hidden = true;
    loading.hidden = true;
    fallback.hidden = false;
    stage.classList.add('no-webgl');
  };

  if (!hasWebGL()) {
    showFallback();
    return { mode: 'fallback' };
  }

  const { AnatomyScene } = await import('../three/anatomyScene.js');
  let positions = null;
  let state = reducedMotion ? staticState(STEPS, 0) : stateAt(0, spec);
  const scene = new AnatomyScene(canvas, {
    steps: STEPS,
    reducedMotion,
    onLabels: (p) => {
      positions = p;
      applyState(dom, state, positions);
    },
  });
  const desktop = window.matchMedia('(min-width: 960px)');
  const layoutScene = () => scene.setLayout(desktop.matches ? { shiftX: 0.17, shiftY: 0 } : { shiftX: 0, shiftY: 0.16 });
  layoutScene();
  desktop.addEventListener('change', layoutScene);

  try {
    await scene.load(`/${anatomy.model.file}`, `/${anatomy.model.skeleton}`);
  } catch {
    showFallback();
    return { mode: 'fallback' };
  }
  loading.hidden = true;
  stage.classList.add('is-ready');

  if (reducedMotion) {
    let active = 0;
    const controls = root.querySelector('[data-step-controls]');
    controls.hidden = false;
    const show = (i) => {
      active = (i + STEPS.length) % STEPS.length;
      state = staticState(STEPS, active);
      scene.setState(state);
      applyState(dom, state, positions);
    };
    controls.querySelector('[data-step-prev]').addEventListener('click', () => show(active - 1));
    controls.querySelector('[data-step-next]').addEventListener('click', () => show(active + 1));
    show(0);
    return { mode: 'static', scene };
  }

  scene.setState(state);
  const stop = trackJourney(root, (progress) => {
    state = stateAt(progress, spec);
    scene.setState(state);
    applyState(dom, state, positions);
    syncVideo(state.video > 0.01);
    onState(state);
  });
  return { mode: 'scroll', scene, stop };
}
