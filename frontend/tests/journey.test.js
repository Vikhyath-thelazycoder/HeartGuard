import { describe, expect, it } from 'vitest';
import { prefersReducedMotion } from '../src/lib/dom.js';
import { applyState, applyLayout, layoutCallouts, STEPS, PROBLEM_LABELS } from '../src/sections/journey.js';
import { buildTimelineSpec, journeyHeight, staticState, stateAt } from '../src/scroll/timeline.js';

const labelsFor = (ids) => Object.fromEntries(ids.map((id) => [id, document.createElement('div')]));

describe('journey DOM state', () => {
  it('detects reduced motion', () => {
    expect(prefersReducedMotion({ matchMedia: () => ({ matches: true }) })).toBe(true);
    expect(prefersReducedMotion({ matchMedia: () => ({ matches: false }) })).toBe(false);
  });

  it('highlights the active step card and label', () => {
    document.body.textContent = '';
    const steps = STEPS.map(() => document.createElement('li'));
    const labels = labelsFor(STEPS.map((s) => s.id));
    const hero = document.createElement('section');
    applyState({ hero, steps, labels }, staticState(STEPS, 3), { [STEPS[3].id]: { x: 10, y: 20 } });
    expect(steps.map((li) => li.classList.contains('is-active'))).toEqual(STEPS.map((_, i) => i === 3));
    expect(labels[STEPS[3].id].classList.contains('is-active')).toBe(true);
    expect(labels[STEPS[3].id].style.transform).toBe('translate(74.0px, 20.0px)'); // right column, beside its point
    expect(Number(labels[STEPS[0].id].style.opacity)).toBe(1);
  });

  it('fades the hero video, marks the active chapter and shows the problem labels', () => {
    const spec = buildTimelineSpec(STEPS);
    const video = document.createElement('video');
    const chapters = ['skeleton', 'emerge', 'problem'].map((id) => {
      const node = document.createElement('div');
      node.dataset.chapter = id;
      return node;
    });
    const labels = labelsFor(PROBLEM_LABELS.map((l) => l.id));
    const state = stateAt(spec.infarct[1], spec);
    applyState({ video, chapters, steps: [], labels }, state, { plaque: { x: 1, y: 2 } });
    expect(Number(video.style.opacity)).toBe(0);
    expect(chapters.map((c) => c.classList.contains('is-active'))).toEqual([false, false, true]);
    expect(Number(labels.plaque.style.opacity)).toBe(1);
    expect(Number(labels.infarct.style.opacity)).toBe(1);
    expect(labels.plaque.style.transform).toBe('translate(65.0px, 2.0px)');
  });

  it('stacks callout labels so they never overlap, each joined to its own point', () => {
    const anchors = STEPS.map((step, i) => ({ id: step.id, x: 600 + (i % 2 ? 40 : -40), y: 400 + (i % 3) * 6 }));
    const placed = layoutCallouts(anchors, { width: 1400 });
    expect(placed).toHaveLength(STEPS.length);
    for (const side of ['left', 'right']) {
      const column = placed.filter((c) => c.side === side).sort((a, b) => a.y - b.y);
      expect(new Set(column.map((c) => c.x)).size).toBeLessThanOrEqual(1);
      column.slice(1).forEach((c, i) => expect(c.y - column[i].y).toBeGreaterThanOrEqual(44));
    }
    expect(placed.filter((c) => c.side === 'left').every((c) => c.ax < 600)).toBe(true);
    expect(placed.every((c) => c.x >= 226 && c.x <= 1400 - 226)).toBe(true);
    expect(placed.find((c) => c.id === 'aorta')).toMatchObject({ ax: anchors[6].x, ay: anchors[6].y });
  });

  it('uses one-line names on the 3D labels (e.g. "Vena cava")', () => {
    expect(STEPS[0].label).toBe('Vena cava');
    expect(STEPS.every((s) => s.label && !s.label.includes(' and '))).toBe(true);
  });

  it('sets layout heights as CSS variables', () => {
    const root = document.createElement('div');
    applyLayout(root);
    expect(root.style.getPropertyValue('--journey-h')).toBe(`${journeyHeight(STEPS.length)}vh`);
    expect(root.style.getPropertyValue('--step-h')).toBe('70vh');
    expect(root.style.getPropertyValue('--problem-h')).toBe('150vh');
  });
});
