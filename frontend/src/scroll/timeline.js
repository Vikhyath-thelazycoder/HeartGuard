/**
 * Scroll timeline for the home journey (D-042): hero video -> skeleton -> dive into the chest ->
 * the heart comes out -> the heart problem -> the heart opens -> 8 parts -> it closes again.
 * One scroll progress value (0..1) drives everything, so scrolling back reverses exactly.
 * Layout heights (in vh) are the single source of truth for both CSS and the timeline.
 */

export const LAYOUT = {
  stage: 100,
  hero: 100,
  skeleton: 100,
  dive: 80,
  emerge: 90,
  problem: 150,
  intro: 80,
  step: 70,
  outro: 120,
};

/** The chapter blocks before the step cards, in scroll order. */
export const CHAPTERS = ['hero', 'skeleton', 'dive', 'emerge', 'problem', 'intro'];

const clamp01 = (x) => Math.min(1, Math.max(0, x));
export const smoothstep = (a, b, x) => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
export const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

export function journeyHeight(stepCount, layout = LAYOUT) {
  return CHAPTERS.reduce((sum, id) => sum + layout[id], 0) + stepCount * layout.step + layout.outro;
}

/** Ordered progress windows for every chapter, each step and the closing. */
export function buildTimelineSpec(steps, layout = LAYOUT) {
  const total = journeyHeight(steps.length, layout);
  const range = total - layout.stage;
  const at = (vh) => clamp01(vh / range);
  // A block animates while its top travels from 40% below the viewport top to 40% above it,
  // so the 3D change happens while its text is on screen.
  const lead = 0.4 * layout.stage;
  const blocks = {};
  let top = 0;
  for (const id of CHAPTERS) {
    blocks[id] = { start: at(top - lead), end: at(top + layout[id] - lead), top };
    top += layout[id];
  }
  // A step card becomes active when its top passes 60% of the viewport height.
  const segments = steps.map((step, index) => {
    const cardTop = top + index * layout.step - 0.6 * layout.stage;
    return { id: step.id, index, start: at(cardTop), end: at(cardTop + layout.step) };
  });
  const last = segments[segments.length - 1];
  const span = (b, from, to) => [b.start + (b.end - b.start) * from, b.start + (b.end - b.start) * to];
  return {
    heroEnd: at(layout.hero * 0.6),
    video: [at(layout.hero * 0.4), at(layout.hero * 0.9)],
    skeletonIn: [at(layout.hero * 0.6), at(layout.hero * 1.0)], // only once the hero has gone
    dive: [blocks.dive.start, blocks.dive.end],
    emerge: [blocks.emerge.start, blocks.emerge.end],
    plaque: span(blocks.problem, 0, 0.45),
    infarct: span(blocks.problem, 0.45, 0.85),
    turn: span(blocks.intro, 0, 0.45),
    open: span(blocks.intro, 0.2, 0.7),
    chapters: Object.fromEntries(CHAPTERS.map((id) => [id, [at(blocks[id].top - 0.6 * layout.stage), at(blocks[id].top + layout[id] - 0.6 * layout.stage)]])),
    steps: segments,
    reassembleStart: last.end,
    reassembleEnd: at(range - layout.stage * 0.35),
    shrinkStart: at(range - layout.stage * 0.3),
    shrinkEnd: 1,
  };
}

const win = (w, p) => smoothstep(w[0], w[1], p);

/** Visual state at a scroll progress. Pure: same input -> same state. */
export function stateAt(progress, spec) {
  const p = clamp01(progress);
  const reassemble = smoothstep(spec.reassembleStart, spec.reassembleEnd, p);
  const emerge = win(spec.emerge, p);
  const turn = win(spec.turn, p) * (1 - reassemble);
  const open = win(spec.open, p) * (1 - reassemble);
  const skeleton = win(spec.skeletonIn, p) * (1 - smoothstep(spec.emerge[0] + 0.35 * (spec.emerge[1] - spec.emerge[0]), spec.emerge[1], p));
  const ribs = skeleton * (1 - smoothstep(spec.emerge[0], spec.emerge[0] + 0.5 * (spec.emerge[1] - spec.emerge[0]), p));
  const problemOff = 1 - win(spec.turn, p);
  const glow = {};
  const label = {};
  let activeIndex = -1;
  for (const seg of spec.steps) {
    const span = seg.end - seg.start;
    const peak = smoothstep(seg.start, seg.start + span * 0.4, p) * (1 - smoothstep(seg.end, seg.end + span * 0.5, p));
    label[seg.id] = smoothstep(seg.start, seg.start + span * 0.35, p) * (1 - reassemble);
    glow[seg.id] = Math.max(peak, 0.15 * label[seg.id]) * (1 - reassemble);
    if (p >= seg.start) activeIndex = seg.index;
  }
  if (reassemble >= 1) activeIndex = -1;
  let chapter = null;
  for (const [id, [start, end]] of Object.entries(spec.chapters)) if (p >= start && p < end) chapter = id;
  return {
    progress: p,
    hero: 1 - smoothstep(0, spec.heroEnd, p),
    video: 1 - win(spec.video, p),
    skeleton,
    ribs,
    dive: win(spec.dive, p),
    emerge,
    plaque: win(spec.plaque, p) * problemOff,
    infarct: win(spec.infarct, p) * problemOff,
    turn,
    open: easeInOut(open),
    beat: 1 - open,
    glow,
    label,
    activeIndex,
    chapter,
    reassemble,
    shrink: smoothstep(spec.shrinkStart, spec.shrinkEnd, p),
  };
}

/** The opened heart with one part lit, used without scroll animation (reduced motion). */
export function staticState(steps, activeIndex) {
  const glow = {};
  const label = {};
  steps.forEach((step, i) => {
    glow[step.id] = i === activeIndex ? 1 : 0.1;
    label[step.id] = 1;
  });
  return {
    progress: 0, hero: 1, video: 0, skeleton: 0, ribs: 0, dive: 1, emerge: 1, plaque: 0, infarct: 0,
    turn: 1, open: 1, beat: 0, glow, label, activeIndex, chapter: null, reassemble: 0, shrink: 0,
  };
}
