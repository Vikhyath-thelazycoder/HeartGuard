/**
 * Pure heart-motion maths shared by the 3D scene and its tests.
 * The beat mirrors tools/anatomy_model/render_heart.py, so the hero video and the live heart match.
 */

export const BEAT_PERIOD_S = 0.8; // 75 beats per minute

const bump = (x, centre, width) => Math.exp(-((x - centre) ** 2) / (2 * width * width));
const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Beat phase 0..1 at time t (seconds). */
export const beatPhase = (t) => (t / BEAT_PERIOD_S) % 1;

/**
 * Morph-target weights over one beat: the atria contract first, then the ventricles squeeze
 * (systole: walls move in, the base descends, the apex twists) and relax.
 */
export function beatWeights(phase) {
  const p = phase - Math.floor(phase);
  return {
    atrial: bump(p, 0.06, 0.045),
    systole: smooth(0.12, 0.3, p) * (1 - smooth(0.42, 0.62, p)),
  };
}
