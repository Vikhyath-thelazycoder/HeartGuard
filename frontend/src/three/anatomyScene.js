/**
 * The 3D anatomy scene (D-042, D-043): a real skeleton, the beating heart in the chest, the heart
 * coming out, the coronary plaque and the starved muscle, then the heart opened along its
 * four-chamber plane like a book. One state object (scroll/timeline.js) drives everything.
 *
 * Tissue look: physical materials plus procedural shader detail (wet clear coat over bumpy muscle,
 * fat along the grooves, darker creases, fibrous cut faces) from the masks Blender baked into
 * COLOR_0 (R fat, G crease shading, B muscle downstream of the plaque).
 * Rendering pauses when the canvas is off-screen or the tab is hidden.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { beatPhase, beatWeights } from './heartMath.js';

const FOV = 30;
const HALF_FOV = THREE.MathUtils.degToRad(FOV / 2);
const HEART_OUT = 1.9; // how far the heart comes forward out of the chest (the heart is 2 units)
const OPEN_ANGLE = Math.PI * 0.97;
const SKELETON_HEIGHT = 23; // world units to fit the whole skeleton (feet to skull + margin)
const GLOW = new THREE.Color('#ff4a5c');
const MUSCLE = new Set(['myocardium', 'cut']);

const TISSUE = {
  myocardium: { color: '#6e1a1f', roughness: 0.4, clearcoat: 0.8, bump: 1.0, freq: 9, fat: 1 },
  atrium: { color: '#7a272d', roughness: 0.36, clearcoat: 0.75, bump: 0.9, freq: 10, fat: 1 },
  aorta: { color: '#ad7066', roughness: 0.42, clearcoat: 0.6, bump: 0.5, freq: 6 },
  pulmonary: { color: '#99595e', roughness: 0.42, clearcoat: 0.6, bump: 0.5, freq: 6 },
  vein: { color: '#69384f', roughness: 0.32, clearcoat: 0.75, bump: 0.4, freq: 8 },
  coronary_artery: { color: '#ab3033', roughness: 0.28, clearcoat: 0.9, bump: 0.2, freq: 12 },
  coronary_vein: { color: '#553861', roughness: 0.28, clearcoat: 0.9, bump: 0.2, freq: 12 },
  valve: { color: '#e6cfbf', roughness: 0.5, clearcoat: 0.45, bump: 0.3, freq: 14, sheen: 0.4 },
  plaque: { color: '#e6c982', roughness: 0.65, clearcoat: 0.25, bump: 1.4, freq: 40 },
  cut: { color: '#661a1c', roughness: 0.5, clearcoat: 0.55, bump: 1.3, freq: 22, fibres: 1 },
  bone: { color: '#ded3ba', roughness: 0.62, bump: 0.6, freq: 16, standard: true },
  cartilage: { color: '#cdd0c4', roughness: 0.42, bump: 0.3, freq: 10, standard: true },
};

const TISSUE_GLSL = /* glsl */ `
varying vec3 vObj;
varying vec3 vMask;
uniform float uInfarct;
uniform float uBump;
uniform float uFreq;
uniform float uFibres;
uniform float uFat;
float hash13(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.zyx + 31.32);
  return fract((p.x + p.y) * p.z);
}
float vnoise(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
    mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y),
    f.z);
}
float fbm(vec3 p) {
  float a = 0.5, s = 0.0;
  for (int i = 0; i < 4; i++) { s += a * vnoise(p); p *= 2.03; a *= 0.5; }
  return s;
}
float tissueHeight(vec3 p) {
  float h = fbm(p * uFreq);
  if (uFibres > 0.5) h = mix(h, 0.5 + 0.5 * sin(p.y * uFreq * 7.0 + fbm(p * uFreq * 0.6) * 7.0), 0.55);
  return h;
}
vec3 bumpNormal(vec3 surfPos, vec3 surfNorm, float h, float scale) {
  vec3 sx = dFdx(surfPos);
  vec3 sy = dFdy(surfPos);
  vec3 r1 = cross(sy, surfNorm);
  vec3 r2 = cross(surfNorm, sx);
  float det = dot(sx, r1);
  vec2 dh = vec2(dFdx(h), dFdy(h)) * scale;
  vec3 grad = sign(det) * (dh.x * r1 + dh.y * r2);
  return normalize(abs(det) * surfNorm - grad);
}
`;

function injectTissue(shader) {
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', '#include <common>\nattribute vec3 color;\nuniform mat4 uLocal;\nvarying vec3 vObj;\nvarying vec3 vMask;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj = (uLocal * vec4(position, 1.0)).xyz;\nvMask = color;');
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', `#include <common>\n${TISSUE_GLSL}`)
    .replace(
      '#include <color_fragment>',
      `#include <color_fragment>
      diffuseColor.rgb *= mix(0.78, 1.12, fbm(vObj * uFreq * 0.35));
      float fat = uFat * smoothstep(0.3, 0.85, vMask.r);
      vec3 fatColour = vec3(0.79, 0.53, 0.22) * mix(0.82, 1.05, vnoise(vObj * uFreq * 3.0));
      diffuseColor.rgb = mix(diffuseColor.rgb, fatColour, fat);
      diffuseColor.rgb *= mix(0.4, 1.0, clamp(vMask.g, 0.0, 1.0));
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.045, 0.012, 0.02), uInfarct * vMask.b * 0.85);`,
    )
    .replace(
      '#include <normal_fragment_maps>',
      `#include <normal_fragment_maps>
      normal = bumpNormal(-vViewPosition, normal, tissueHeight(vObj), uBump * 0.012);`,
    );
}

/** A tissue material by glTF material name (one instance per mesh, so parts glow on their own). */
export function tissueMaterial(name) {
  const spec = TISSUE[name] ?? TISSUE.myocardium;
  const common = { color: spec.color, roughness: spec.roughness, metalness: 0, emissive: GLOW.clone(), emissiveIntensity: 0 };
  const mat = spec.standard
    ? new THREE.MeshStandardMaterial({ ...common, transparent: true })
    : new THREE.MeshPhysicalMaterial({
        ...common,
        clearcoat: spec.clearcoat,
        clearcoatRoughness: 0.14,
        sheen: spec.sheen ?? 0.25,
        sheenColor: new THREE.Color('#ff9a9a'),
        sheenRoughness: 0.5,
      });
  mat.name = name;
  mat.userData.uniforms = {
    uLocal: { value: new THREE.Matrix4() },
    uInfarct: { value: 0 },
    uBump: { value: spec.bump },
    uFreq: { value: spec.freq },
    uFibres: { value: spec.fibres ?? 0 },
    uFat: { value: spec.fat ?? 0 },
  };
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, mat.userData.uniforms);
    injectTissue(shader);
  };
  mat.customProgramCacheKey = () => `tissue-${spec.standard ? 's' : 'p'}`;
  return mat;
}

/** Rotation that turns the cut plane (normal `normal`) to face the camera with anatomical up kept up. */
export function faceCamera(normal, up = new THREE.Vector3(0, 1, 0)) {
  const n = normal.clone().normalize();
  const u = up.clone().addScaledVector(n, -up.dot(n)).normalize();
  const r = new THREE.Vector3().crossVectors(u, n);
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(r, u, n)).invert();
}

/** Camera distance that fits `size` world units into the visible height (or usable width). */
export function fitDistance(height, width, aspect, usableWidth = 1) {
  const byHeight = height / (2 * Math.tan(HALF_FOV));
  const byWidth = width / (2 * Math.tan(HALF_FOV) * aspect * usableWidth);
  return Math.max(byHeight, byWidth);
}

function meshes(root) {
  const out = [];
  root.traverse((o) => o.isMesh && out.push(o));
  return out;
}

export class AnatomyScene {
  constructor(canvas, { steps, reducedMotion = false, onLabels } = {}) {
    this.canvas = canvas;
    this.steps = steps;
    this.reducedMotion = reducedMotion;
    this.onLabels = onLabels;
    this.state = null;
    this.visible = true;
    this.ready = false;
    this.clock = new THREE.Clock();
    this.layout = { shiftX: 0, shiftY: 0 };

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, window.innerWidth < 960 ? 1.25 : 1.75));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;

    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.55;
    pmrem.dispose();

    this.camera = new THREE.PerspectiveCamera(FOV, 1, 0.05, 200);
    const key = new THREE.DirectionalLight('#fff0e6', 2.3);
    key.position.set(-3, 4, 5);
    const rim = new THREE.DirectionalLight('#ff5a5f', 2.6);
    rim.position.set(3, 1.5, -4);
    const fill = new THREE.HemisphereLight('#cfe0ff', '#2a0a10', 0.35);
    this.scene.add(key, rim, fill);

    // body (sways) > heartMount (comes out, shrinks) > heartTurn (cut faces camera) > halves
    this.body = new THREE.Group();
    this.heartMount = new THREE.Group();
    this.heartTurn = new THREE.Group();
    this.back = new THREE.Group();
    this.frontPivot = new THREE.Group(); // hinge of the "book"
    this.front = new THREE.Group();
    this.frontPivot.add(this.front);
    this.heartTurn.add(this.back, this.frontPivot);
    this.heartMount.add(this.heartTurn);
    this.body.add(this.heartMount);
    this.scene.add(this.body);

    this._onResize = () => this.resize();
    this._onVisibility = () => this._syncLoop();
    window.addEventListener('resize', this._onResize);
    document.addEventListener('visibilitychange', this._onVisibility);
    this._observer = new IntersectionObserver((entries) => {
      this.visible = entries.some((e) => e.isIntersecting);
      this._syncLoop();
    });
    this._observer.observe(canvas);
    this.resize();
  }

  async load(heartUrl, skeletonUrl) {
    const loader = new GLTFLoader();
    loader.setMeshoptDecoder(MeshoptDecoder);
    const [heart, skeleton] = await Promise.all([loader.loadAsync(heartUrl), loader.loadAsync(skeletonUrl)]);
    this._setupHeart(heart.scene);
    this._setupSkeleton(skeleton.scene);
    this.ready = true;
    this.resize();
    this._syncLoop();
  }

  _material(mesh, root) {
    const mat = tissueMaterial(mesh.material.name);
    root.updateMatrixWorld(true);
    mat.userData.uniforms.uLocal.value.copy(root.matrixWorld).invert().multiply(mesh.matrixWorld);
    mesh.material = mat;
    return mat;
  }

  _setupHeart(model) {
    model.updateMatrixWorld(true);
    const nodes = new Map(model.children.map((o) => [o.name, o]));
    const plane = nodes.get('cut_plane');
    if (!plane) throw new Error('heart.glb lacks the cut_plane node');
    const normal = new THREE.Vector3(0, 1, 0).applyQuaternion(plane.quaternion).normalize();
    this.turnQ = faceCamera(normal);
    const toModel = this.turnQ.clone().invert();

    this.morph = [];
    this.muscle = [];
    for (const mesh of meshes(model)) {
      const mat = this._material(mesh, model);
      if (MUSCLE.has(mat.name)) this.muscle.push(mat);
      if (mesh.morphTargetDictionary) this.morph.push(mesh);
    }

    // hinge: the back half's right edge on the cut plane, in "turned" space (cut facing the camera)
    const v = new THREE.Vector3();
    const backBox = new THREE.Box3();
    const frontBox = new THREE.Box3();
    for (const [name, obj] of nodes) {
      if (name === 'cut_plane') continue;
      const box = name.endsWith('_back') ? backBox : frontBox;
      for (const mesh of meshes(obj)) {
        const pos = mesh.geometry.attributes.position;
        for (let i = 0; i < pos.count; i += 3) box.expandByPoint(v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld).applyQuaternion(this.turnQ));
      }
    }
    const planeZ = plane.position.clone().applyQuaternion(this.turnQ).z;
    const hinge = new THREE.Vector3(backBox.max.x, (backBox.min.y + backBox.max.y) / 2, planeZ);
    this.hingeAxis = new THREE.Vector3(0, 1, 0).applyQuaternion(toModel);
    const hingeModel = hinge.clone().applyQuaternion(toModel);
    this.frontPivot.position.copy(hingeModel);
    this.front.position.copy(hingeModel).negate();
    const openWidth = 2 * hinge.x - frontBox.min.x - backBox.min.x;
    this.openView = {
      centre: new THREE.Vector3(hinge.x - 0.02 * openWidth, hinge.y, planeZ),
      width: openWidth,
      height: Math.max(backBox.max.y - backBox.min.y, frontBox.max.y - frontBox.min.y),
    };

    // anchors (model space) for the 8 part labels and the two problem labels
    const centreOf = (obj) => new THREE.Box3().setFromObject(obj).getCenter(new THREE.Vector3());
    this.anchors = new Map();
    this.stepMats = new Map();
    for (const step of this.steps) {
      const objs = step.meshes.map((name) => nodes.get(name)).filter(Boolean);
      if (!objs.length) throw new Error(`heart.glb lacks the meshes for ${step.id}`);
      const anchor = objs.find((o) => o.name.endsWith('_back')) ?? objs[0];
      this.anchors.set(step.id, { point: centreOf(anchor), half: anchor.name.endsWith('_back') ? 'back' : 'front' });
      this.stepMats.set(step.id, objs.flatMap((o) => meshes(o).map((m) => m.material)));
    }
    const plaque = nodes.get('plaque');
    const plaqueCentre = centreOf(plaque);
    this.anchors.set('plaque', { point: plaqueCentre, half: 'front' });
    this.anchors.set('infarct', { point: this._infarctCentre(nodes.get('left_ventricle_front')) ?? plaqueCentre, half: 'front' });
    this.problemFocus = plaqueCentre.clone().lerp(this.anchors.get('infarct').point, 0.5);

    // plaque grows from its own centre
    this.plaque = new THREE.Group();
    this.plaque.position.copy(plaqueCentre);
    const inner = new THREE.Group();
    inner.position.copy(plaqueCentre).negate();
    this.plaque.add(inner);

    for (const [name, obj] of nodes) {
      if (name === 'cut_plane') continue;
      if (name === 'plaque') inner.add(obj);
      else (name.endsWith('_back') ? this.back : this.front).add(obj);
    }
    this.front.add(this.plaque);
  }

  _infarctCentre(obj) {
    if (!obj) return null;
    const sum = new THREE.Vector3();
    const v = new THREE.Vector3();
    let n = 0;
    for (const mesh of meshes(obj)) {
      const { position, color } = mesh.geometry.attributes;
      if (!color) continue;
      for (let i = 0; i < position.count; i += 2) {
        if (color.getZ(i) < 0.7) continue;
        sum.add(v.fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld));
        n += 1;
      }
    }
    return n ? sum.divideScalar(n) : null;
  }

  _setupSkeleton(model) {
    this.skeletonMats = [];
    this.ribMats = [];
    for (const node of model.children) {
      const list = node.name === 'ribcage' ? this.ribMats : this.skeletonMats;
      for (const mesh of meshes(node)) list.push(this._material(mesh, model));
    }
    this.ribcage = model.children.find((o) => o.name === 'ribcage');
    this.skeleton = model.children.find((o) => o.name === 'skeleton');
    this.body.add(model);
    const box = new THREE.Box3().setFromObject(model);
    this.bodyCentre = box.getCenter(new THREE.Vector3());
  }

  setLayout({ shiftX = 0, shiftY = 0 }) {
    this.layout = { shiftX, shiftY };
    this._render();
  }

  setState(state) {
    this.state = state;
    if (this.reducedMotion || !this._running) this._render();
  }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this._render();
  }

  _syncLoop() {
    const shouldRun = this.visible && !document.hidden && !this.reducedMotion && this.ready;
    if (shouldRun && !this._running) {
      this._running = true;
      this.renderer.setAnimationLoop(() => this._render());
    } else if (!shouldRun && this._running) {
      this._running = false;
      this.renderer.setAnimationLoop(null);
    }
  }

  /** Camera target and distance for the current state: body -> chest -> heart -> problem -> open. */
  _cameraFor(s) {
    const aspect = this.camera.aspect;
    const usable = 1 - 2 * this.layout.shiftX;
    const keys = [
      [1, this.bodyCentre, fitDistance(SKELETON_HEIGHT, 10, aspect, usable)],
      [s.dive, new THREE.Vector3(0, 0.2, 0), fitDistance(5.6, 4.2, aspect, usable)],
      [s.emerge, new THREE.Vector3(0, 0, HEART_OUT), fitDistance(3.1, 2.6, aspect, usable)],
      [s.plaque, this.problemFocus.clone().setZ(HEART_OUT + 0.4), fitDistance(1.9, 1.7, aspect, usable)],
      [s.turn, this.openView.centre.clone().add(new THREE.Vector3(0, 0, HEART_OUT)), fitDistance(this.openView.height * 1.3, this.openView.width * 1.15, aspect, usable)],
    ];
    const target = keys[0][1].clone();
    let dist = keys[0][2];
    for (const [amount, point, d] of keys.slice(1)) {
      target.lerp(point, amount);
      dist += (d - dist) * amount;
    }
    return { target, dist };
  }

  _render() {
    const s = this.state;
    if (!this.ready || !s) {
      this.renderer.render(this.scene, this.camera);
      return;
    }
    const t = this.clock.getElapsedTime();
    const motion = this.reducedMotion ? 0 : 1;

    // heartbeat: atria, then ventricles (morph targets built in Blender)
    const w = beatWeights(beatPhase(performance.now() / 1000)); // same clock as the heartbeat sound
    const amp = s.beat * motion;
    for (const mesh of this.morph) {
      const dict = mesh.morphTargetDictionary;
      mesh.morphTargetInfluences[dict.systole] = w.systole * amp;
      mesh.morphTargetInfluences[dict.atrial] = w.atrial * amp;
    }

    // skeleton and ribs fade as the heart comes out
    this.skeletonMats.forEach((m) => (m.opacity = s.skeleton));
    this.ribMats.forEach((m) => (m.opacity = s.ribs));
    this.skeleton.visible = s.skeleton > 0.003;
    this.ribcage.visible = s.ribs > 0.003;
    this.body.rotation.y = motion * 0.22 * Math.sin(t * 0.35) * (1 - s.dive);

    // the heart comes forward, turns its cut to the camera, opens like a book, later shrinks away;
    // hidden until the skeleton appears, so the hero shows only the video
    this.heartMount.visible = s.skeleton > 0.01 || s.emerge > 0.001;
    this.heartMount.position.set(0, 0.9 * s.shrink, HEART_OUT * s.emerge);
    this.heartMount.scale.setScalar(1 - 0.6 * s.shrink);
    const idle = motion * s.emerge * (1 - s.turn) * (1 - 0.8 * s.plaque);
    this.heartMount.rotation.set(0, idle * 0.35 * Math.sin(t * 0.45), 0);
    this.heartTurn.quaternion.identity().slerp(this.turnQ, s.turn);
    this.frontPivot.quaternion.setFromAxisAngle(this.hingeAxis, OPEN_ANGLE * s.open);

    // the heart problem: plaque in the LAD, the muscle it feeds darkens
    this.plaque.visible = s.plaque > 0.01;
    this.plaque.scale.setScalar(0.3 + 0.7 * s.plaque);
    for (const mat of this.muscle) mat.userData.uniforms.uInfarct.value = s.infarct;
    for (const [id, mats] of this.stepMats) for (const mat of mats) mat.emissiveIntensity = 0.45 * (s.glow[id] ?? 0);

    const { target, dist } = this._cameraFor(s);
    const viewH = 2 * dist * Math.tan(HALF_FOV);
    target.x -= this.layout.shiftX * viewH * this.camera.aspect;
    target.y -= this.layout.shiftY * viewH;
    this.camera.position.set(target.x, target.y, target.z + dist);
    this.camera.lookAt(target);

    this.renderer.render(this.scene, this.camera);
    if (this.onLabels) this.onLabels(this._labelPositions());
  }

  _labelPositions() {
    const rect = this.canvas.getBoundingClientRect();
    const out = {};
    for (const [id, anchor] of this.anchors) {
      const group = anchor.half === 'back' ? this.back : this.front;
      const p = anchor.point.clone().applyMatrix4(group.matrixWorld).project(this.camera);
      out[id] = { x: (p.x * 0.5 + 0.5) * rect.width, y: (-p.y * 0.5 + 0.5) * rect.height };
    }
    return out;
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    window.removeEventListener('resize', this._onResize);
    document.removeEventListener('visibilitychange', this._onVisibility);
    this._observer.disconnect();
    this.renderer.dispose();
  }
}
