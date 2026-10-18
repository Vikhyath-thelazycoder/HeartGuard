import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { BEAT_PERIOD_S, beatPhase, beatWeights } from '../src/three/heartMath.js';
import { faceCamera, fitDistance } from '../src/three/anatomyScene.js';

const sample = (key) => Array.from({ length: 200 }, (_, i) => beatWeights(i / 200)[key]);
const argmax = (xs) => xs.indexOf(Math.max(...xs));

describe('heart motion', () => {
  it('beats at 75 per minute, like the hero video', () => {
    expect(BEAT_PERIOD_S).toBeCloseTo(0.8, 9);
    expect(beatPhase(0.4)).toBeCloseTo(0.5, 9);
    expect(beatWeights(0.25)).toEqual(beatWeights(1.25));
  });

  it('contracts the atria first, then squeezes the ventricles, then rests', () => {
    const atrial = sample('atrial');
    const systole = sample('systole');
    expect(argmax(atrial)).toBeLessThan(argmax(systole));
    expect(Math.max(...systole)).toBeCloseTo(1, 2);
    expect(Math.max(...atrial)).toBeCloseTo(1, 2);
    expect(Math.min(...systole)).toBe(0);
    const rest = beatWeights(0.8);
    expect(rest.atrial + rest.systole).toBeLessThan(0.01);
  });

  it('turns the cut plane to face the camera with anatomical up kept up', () => {
    const normal = new THREE.Vector3(0.3, 0.866, 0.4).normalize();
    const q = faceCamera(normal);
    const facing = normal.clone().applyQuaternion(q);
    expect(facing.z).toBeCloseTo(1, 6);
    const up = new THREE.Vector3(0, 1, 0).applyQuaternion(q);
    expect(up.y).toBeGreaterThan(0);
    expect(up.x).toBeCloseTo(0, 6);
  });

  it('moves the camera back to fit taller or wider subjects', () => {
    expect(fitDistance(4, 1, 1)).toBeGreaterThan(fitDistance(2, 1, 1));
    expect(fitDistance(1, 4, 1)).toBeGreaterThan(fitDistance(1, 4, 2));
    expect(fitDistance(1, 4, 2, 0.5)).toBeGreaterThan(fitDistance(1, 4, 2));
  });
});

describe('heartbeat sound', async () => {
  const { heartbeatTimes } = await import('../src/sections/heartSound.js');

  it('plays lub then dub once per beat, in time with the 3D beat', () => {
    const sounds = heartbeatTimes(0, 4 * BEAT_PERIOD_S);
    expect(sounds).toHaveLength(8);
    expect(sounds.map((s) => s.kind)).toEqual(['lub', 'dub', 'lub', 'dub', 'lub', 'dub', 'lub', 'dub']);
    // lub as the ventricles start to squeeze, dub as they relax (after peak systole)
    const lub = sounds[0].t / BEAT_PERIOD_S;
    const dub = sounds[1].t / BEAT_PERIOD_S;
    expect(beatWeights(lub).systole).toBeLessThan(0.2);
    expect(beatWeights(dub).systole).toBeGreaterThan(0.5);
    expect(beatWeights(dub + 0.1).systole).toBeLessThan(beatWeights(dub).systole);
  });

  it('never schedules a sound twice across back-to-back windows', () => {
    const a = heartbeatTimes(10, 10.6);
    const b = heartbeatTimes(10.6, 11.2);
    const all = [...a, ...b].map((s) => s.t);
    expect(new Set(all).size).toBe(all.length);
    expect(all.every((t) => t >= 10 && t < 11.2)).toBe(true);
  });
});
