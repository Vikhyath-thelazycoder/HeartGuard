// AC-UI-02 + D-043/D-044: the 8 part labels exist as HTML text in order; the anatomy assets have
// every part, the heartbeat and the masks, and stay within budget; the hero video is in place.
import { resolve } from 'node:path';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import anatomy from '../src/content/anatomy.json';

const asset = (name) => resolve(process.cwd(), 'public/assets', name);
const html = readFileSync(resolve(process.cwd(), 'index.html'), 'utf8');

function glbJson(path) {
  const buffer = readFileSync(path);
  const length = buffer.readUInt32LE(12);
  return { size: buffer.length, gltf: JSON.parse(buffer.subarray(20, 20 + length).toString('utf8')) };
}
const triangles = (gltf) => gltf.meshes.reduce((n, m) => n + m.primitives.reduce((k, p) => k + gltf.accessors[p.indices].count / 3, 0), 0);

describe('anatomy content', () => {
  it('index.html lists the same 8 parts, names and functions, in order', () => {
    document.documentElement.innerHTML = html;
    const items = [...document.querySelectorAll('[data-step]')];
    expect(items.map((li) => li.dataset.step)).toEqual(anatomy.steps.map((s) => s.id));
    items.forEach((li, i) => {
      expect(li.querySelector('h3').textContent).toBe(anatomy.steps[i].name);
      expect(li.querySelector('p').textContent).toBe(anatomy.steps[i].function);
      expect(li.querySelector('.step-count').textContent).toBe(`${i + 1} of 8`);
    });
  });

  it('heart.glb has both halves of every part, the plaque and the cut plane, within budget', () => {
    const { size, gltf } = glbJson(asset('heart.glb'));
    const nodes = new Set(gltf.nodes.map((n) => n.name));
    for (const step of anatomy.steps) for (const mesh of step.meshes) expect(nodes.has(mesh)).toBe(true);
    expect(nodes.has('plaque')).toBe(true);
    expect(nodes.has('cut_plane')).toBe(true);
    expect(size).toBeLessThan(3 * 1024 * 1024);
    expect(triangles(gltf)).toBeLessThanOrEqual(220000);
    expect(gltf.extensionsUsed).toContain('EXT_meshopt_compression');
    expect(gltf.materials.map((m) => m.name)).toEqual(expect.arrayContaining(['myocardium', 'cut', 'plaque', 'valve']));
  });

  it('every heart mesh beats (systole + atrial morph targets) and carries the tissue masks', () => {
    const { gltf } = glbJson(asset('heart.glb'));
    for (const mesh of gltf.meshes) {
      expect(mesh.extras?.targetNames).toEqual(['systole', 'atrial']);
      for (const primitive of mesh.primitives) {
        expect(primitive.targets).toHaveLength(2);
        expect(primitive.attributes.COLOR_0).toBeDefined();
      }
    }
  });

  it('skeleton.glb has the ribcage and the rest of the skeleton, within budget', () => {
    const { size, gltf } = glbJson(asset('skeleton.glb'));
    expect(gltf.nodes.map((n) => n.name).sort()).toEqual(['ribcage', 'skeleton']);
    expect(size).toBeLessThan(2 * 1024 * 1024);
    expect(triangles(gltf)).toBeLessThanOrEqual(150000);
  });

  it('the hero video, its poster and the no-WebGL image exist and stay small', () => {
    for (const name of ['hero.mp4', 'hero.webm', 'hero_poster.jpg', 'heart_static.png']) expect(existsSync(asset(name))).toBe(true);
    expect(statSync(asset('hero.mp4')).size + statSync(asset('hero.webm')).size).toBeLessThan(6 * 1024 * 1024);
    for (const ref of ['/assets/hero.webm', '/assets/hero.mp4', '/assets/hero_poster.jpg']) expect(html).toContain(ref);
  });

  it('cites the anatomy source and the model licence', () => {
    expect(anatomy.source.url).toMatch(/^https:\/\/www\.nhlbi\.nih\.gov\//);
    expect(anatomy.model.credit).toContain('CC Attribution 4.0');
    expect(html).toContain('BodyParts3D');
  });
});
