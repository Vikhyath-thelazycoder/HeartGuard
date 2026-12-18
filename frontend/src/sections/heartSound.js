/**
 * Optional heartbeat sound (off until the visitor turns it on): a "lub-dub" synthesised with
 * Web Audio, in time with the 3D heart (same clock and 75 beats per minute). No audio file.
 */
import { BEAT_PERIOD_S } from '../three/heartMath.js';

// Within one beat (phase 0..1, see heartMath.beatWeights):
const LUB_AT = 0.13; // S1: start of ventricular systole, the valves between atria and ventricles close
const DUB_AT = 0.47; // S2: end of systole, the aortic and pulmonary valves close
const LOOKAHEAD_S = 0.6;
const TICK_MS = 150;

/** Heart sounds due in [from, to) seconds on the performance clock. Pure. */
export function heartbeatTimes(from, to) {
  const out = [];
  for (let beat = Math.floor(from / BEAT_PERIOD_S); beat * BEAT_PERIOD_S < to; beat += 1) {
    for (const [kind, phase] of [['lub', LUB_AT], ['dub', DUB_AT]]) {
      const t = (beat + phase) * BEAT_PERIOD_S;
      if (t >= from && t < to) out.push({ t, kind });
    }
  }
  return out;
}

export class HeartSound {
  constructor() {
    this.ctx = null;
    this.on = false;
    this.level = 1;
    this.scheduledUntil = 0;
  }

  async toggle() {
    if (this.on) this.stop();
    else await this.start();
    return this.on;
  }

  async start() {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.master = this.ctx.createGain();
      const filter = this.ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = 220;
      this.master.connect(filter).connect(this.ctx.destination);
    }
    await this.ctx.resume();
    this.on = true;
    this.scheduledUntil = performance.now() / 1000;
    this.setLevel(this.level);
    this.timer = setInterval(() => this._schedule(), TICK_MS);
    this._schedule();
  }

  stop() {
    this.on = false;
    clearInterval(this.timer);
    this.ctx?.suspend();
  }

  /** 0..1, e.g. quieter while the heart is open and still, silent after the journey. */
  setLevel(level) {
    this.level = level;
    if (this.ctx && this.on) this.master.gain.setTargetAtTime(0.9 * level, this.ctx.currentTime, 0.15);
  }

  _schedule() {
    const now = performance.now() / 1000;
    const offset = this.ctx.currentTime - now; // performance clock -> audio clock
    const from = Math.max(this.scheduledUntil, now);
    const to = now + LOOKAHEAD_S;
    for (const { t, kind } of heartbeatTimes(from, to)) {
      if (kind === 'lub') this._thump(t + offset, 52, 0.14, 1.0);
      else this._thump(t + offset, 68, 0.1, 0.7);
    }
    this.scheduledUntil = to;
  }

  _thump(at, freq, duration, gain) {
    const osc = this.ctx.createOscillator();
    const env = this.ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq * 1.6, at);
    osc.frequency.exponentialRampToValueAtTime(freq * 0.7, at + duration);
    env.gain.setValueAtTime(0.0001, at);
    env.gain.exponentialRampToValueAtTime(gain, at + 0.012);
    env.gain.exponentialRampToValueAtTime(0.0001, at + duration);
    osc.connect(env).connect(this.master);
    osc.start(at);
    osc.stop(at + duration + 0.05);
  }
}
