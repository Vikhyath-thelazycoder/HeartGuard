import { describe, expect, it } from 'vitest';
import anatomy from '../src/content/anatomy.json';
import { buildTimelineSpec, stateAt, staticState, LAYOUT, CHAPTERS, journeyHeight } from '../src/scroll/timeline.js';

const steps = anatomy.steps;
const spec = buildTimelineSpec(steps);
const mid = ([a, b]) => (a + b) / 2;

describe('scroll timeline (D-042)', () => {
  it('has the 8 parts in the documented order', () => {
    expect(spec.steps.map((s) => s.id)).toEqual([
      'venae_cavae', 'right_atrium', 'right_ventricle', 'pulmonary_artery',
      'left_atrium', 'left_ventricle', 'aorta', 'coronary_arteries',
    ]);
  });

  it('tells the story in order: video, skeleton, dive, heart out, plaque, muscle, turn, open, parts, close', () => {
    const order = [spec.video[0], spec.skeletonIn[0], spec.dive[0], spec.emerge[0], spec.plaque[0], spec.infarct[0], spec.turn[0], spec.open[0], spec.steps[0].start, spec.reassembleStart];
    order.slice(1).forEach((value, i) => expect(value).toBeGreaterThan(order[i]));
    expect(spec.open[1]).toBeLessThanOrEqual(spec.steps[0].start); // fully open before the first part
    spec.steps.forEach((s, i) => {
      expect(s.end).toBeGreaterThan(s.start);
      if (i) expect(s.start).toBeCloseTo(spec.steps[i - 1].end, 9);
    });
    expect(spec.reassembleEnd).toBeLessThanOrEqual(1);
  });

  it('starts on the hero video with the closed, beating heart, and ends the same way', () => {
    const start = stateAt(0, spec);
    expect(start.video).toBe(1);
    expect(start.hero).toBe(1);
    for (const s of [start, stateAt(1, spec)]) {
      expect(s.open).toBeCloseTo(0, 9);
      expect(s.skeleton).toBeCloseTo(0, 9);
      expect(s.plaque + s.infarct).toBeCloseTo(0, 9);
      expect(Object.values(s.label).every((v) => v < 1e-9)).toBe(true);
      expect(s.beat).toBeCloseTo(1, 6);
    }
    expect(stateAt(1, spec).shrink).toBe(1);
  });

  it('shows the whole skeleton after the hero, then the ribs and skeleton fade as the heart comes out', () => {
    const skeleton = stateAt(spec.skeletonIn[1] + 1e-4, spec);
    expect(skeleton.skeleton).toBeCloseTo(1, 3);
    expect(skeleton.video).toBeCloseTo(0, 3);
    expect(skeleton.dive).toBe(0);
    const halfOut = stateAt(mid(spec.emerge) + 0.2 * (spec.emerge[1] - spec.emerge[0]), spec);
    expect(halfOut.ribs).toBeLessThan(halfOut.skeleton);
    const out = stateAt(spec.emerge[1], spec);
    expect(out.emerge).toBeCloseTo(1, 6);
    expect(out.skeleton).toBeCloseTo(0, 6);
  });

  it('grows the plaque first, then darkens the muscle, and clears both before the heart opens', () => {
    const plaque = stateAt(spec.plaque[1], spec);
    expect(plaque.plaque).toBeCloseTo(1, 6);
    expect(plaque.infarct).toBeCloseTo(0, 6);
    const infarct = stateAt(spec.infarct[1], spec);
    expect(infarct.infarct).toBeCloseTo(1, 6);
    expect(infarct.chapter).toBe('problem');
    const open = stateAt(spec.open[1], spec);
    expect(open.plaque + open.infarct).toBeCloseTo(0, 6);
  });

  it('keeps the heart open, still and facing the camera while each part lights up', () => {
    for (const seg of spec.steps) {
      const before = stateAt(seg.start - 1e-4, spec);
      const after = stateAt(seg.end, spec);
      expect(before.label[seg.id]).toBeCloseTo(0, 6);
      expect(after.label[seg.id]).toBeCloseTo(1, 6);
      expect(after.activeIndex).toBeGreaterThanOrEqual(seg.index);
      expect(after.open).toBeCloseTo(1, 6);
      expect(after.turn).toBeCloseTo(1, 6);
      expect(after.beat).toBeCloseTo(0, 6);
    }
    const s = stateAt(mid([spec.steps[3].start, spec.steps[3].end]), spec);
    expect(stateAt(s.progress, spec)).toEqual(s); // pure: same progress, same state
  });

  it('static (reduced-motion) state shows the open heart and lights one part', () => {
    const s = staticState(steps, 2);
    expect(s.open).toBe(1);
    expect(s.skeleton).toBe(0);
    expect(s.glow.right_ventricle).toBe(1);
    expect(s.beat).toBe(0);
    expect(s.hero).toBe(1);
  });

  it('journey height matches the layout constants', () => {
    const chapters = CHAPTERS.reduce((sum, id) => sum + LAYOUT[id], 0);
    expect(journeyHeight(8)).toBe(chapters + 8 * LAYOUT.step + LAYOUT.outro);
  });
});
