/* Your Media Dashboard: the music of the show. A tiny synth band, made on the spot: nothing is a recording. Every scene has a mood. */
import { rnd } from './scenes.js';
export const MOODS = {
  march: { bpm: 108, root: 50, scale: [0, 2, 3, 5, 7, 8, 10], kick: 'x...x...x...x...', snare: 'x.xxx.x.x.xxxxxx', hat: '', bass: '0...4...0...4.2.', lead: 'x.....x.x.......', wave: 'sawtooth', cut: 1100 },
  gallop: { bpm: 138, root: 45, scale: [0, 2, 3, 7, 10], kick: 'x.xxx.xxx.xxx.xx', snare: '....x.......x...', hat: '', bass: '0...0...3...2...', lead: 'x..x..x.....x...', wave: 'triangle', cut: 2400 },
  float: { bpm: 76, root: 48, scale: [0, 2, 4, 7, 9, 11], kick: 'x...............', snare: '', hat: '..x...x...x...x.', bass: '0.......4.......', lead: 'x...x...x.x.....', wave: 'sine', cut: 3000, pad: 1 },
  sneak: { bpm: 92, root: 45, scale: [0, 2, 3, 5, 7, 11], kick: 'x.....x...x.....', snare: '....x.......x...', hat: 'x.xxx.xxx.xxx.xx', bass: '0..2..4...3..1..', lead: '......x...x.....', wave: 'triangle', cut: 1800 },
  bounce: { bpm: 116, root: 55, scale: [0, 2, 4, 7, 9], kick: 'x...x...x...x...', snare: '..x...x...x...x.', hat: '', bass: '0...3...0...2...', lead: 'x.x.xx..x.x.x...', wave: 'square', cut: 1300 },
  drive: { bpm: 124, root: 45, scale: [0, 3, 5, 7, 10], kick: 'x...x...x...x...', snare: '....x.......x..x', hat: '..x...x...x...x.', bass: '0.00.0030.00.023', lead: 'x.....x...x.....', wave: 'sawtooth', cut: 1500 },
  dread: { bpm: 66, root: 38, scale: [0, 1, 3, 6, 7], kick: 'x..x............', snare: '', hat: '', bass: '0.......1.......', lead: '........x.......', wave: 'sine', cut: 800, pad: 1 },
  western: { bpm: 96, root: 52, scale: [0, 2, 3, 5, 7, 10], kick: 'x.....x.x.....x.', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.', bass: '0.....4.0...2...', lead: 'x..x.xx...x.....', wave: 'triangle', cut: 2600 },
  shanty: { bpm: 112, root: 50, scale: [0, 2, 4, 5, 7, 9], kick: 'x.....x.....x...', snare: '...x.....x.....x', hat: '', bass: '0.....4.....3...', lead: 'x..x..x.x.x..x..', wave: 'square', cut: 1200 },
  quest: { bpm: 104, root: 50, scale: [0, 2, 4, 5, 7, 9, 11], kick: 'x.......x...x...', snare: '....x.......x.xx', hat: '', bass: '0...4...3...4...', lead: 'x...x.xxx...x...', wave: 'sawtooth', cut: 1400 },
  party: { bpm: 120, root: 48, scale: [0, 2, 4, 7, 9], kick: 'x...x...x...x...', snare: '....x.......x...', hat: '..x...x...x...xx', bass: '0..0..3...4..2..', lead: 'x.xx..x.x..x....', wave: 'square', cut: 1700 },
  chip: { bpm: 132, root: 57, scale: [0, 2, 4, 7, 9], kick: 'x...x...x...x...', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.', bass: '0.0.3.3.4.4.2.2.', lead: 'xxx.x.xxx.x.xx..', wave: 'square', cut: 2600 },
  noir: { bpm: 84, root: 46, scale: [0, 2, 3, 5, 7, 9, 10], kick: 'x.........x.....', snare: '', hat: 'x..xx..xx..xx..x', bass: '0...2...4...3...', lead: '..x...x.......x.', wave: 'triangle', cut: 1500 },
  bells: { bpm: 100, root: 60, scale: [0, 2, 4, 5, 7, 9, 11], kick: 'x.......x.......', snare: '', hat: 'x.x.x.x.x.x.x.x.', bass: '0...4...3...4...', lead: 'x.x.x...x.x.x.x.', wave: 'sine', cut: 5000 }
};
export const Sound = {
  on: true, ctx: null, step: -1, mood: null,
  start() { if (this.ctx) { this.ctx.resume(); return; } try { const c = this.ctx = new (window.AudioContext || window.webkitAudioContext)(); this.out = c.createGain(); this.out.gain.value = this.on ? .5 : 0; const k = c.createDynamicsCompressor(); this.out.connect(k).connect(c.destination); const b = this.noise = c.createBuffer(1, c.sampleRate, c.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch { this.ctx = null; } },
  toggle() { this.on = !this.on; if (this.ctx) this.out.gain.setTargetAtTime(this.on ? .5 : 0, this.ctx.currentTime, .05); return this.on; },
  tone(midi, at, len, vol, wave = 'sine', cut = 4000, slide) { const c = this.ctx, o = c.createOscillator(), g = c.createGain(), f = c.createBiquadFilter(); o.type = wave; const hz = 440 * 2 ** ((midi - 69) / 12); o.frequency.setValueAtTime(hz, at); if (slide) o.frequency.exponentialRampToValueAtTime(slide, at + len); f.type = 'lowpass'; f.frequency.value = cut; g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(vol, at + .008); g.gain.exponentialRampToValueAtTime(.0008, at + len); o.connect(f).connect(g).connect(this.out); o.start(at); o.stop(at + len + .02); },
  hiss(at, len, vol, freq, type = 'highpass', to) { const c = this.ctx, s = c.createBufferSource(), g = c.createGain(), f = c.createBiquadFilter(); s.buffer = this.noise; f.type = type; f.frequency.setValueAtTime(freq, at); if (to) f.frequency.exponentialRampToValueAtTime(to, at + len); g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(.0008, at + len); s.connect(f).connect(g).connect(this.out); s.start(at, Math.random() * .5, len + .02); },
  fx(name) { if (!this.ctx || !this.on) return; const t = this.ctx.currentTime; if (name === 'wipe') this.hiss(t, .55, .22, 500, 'bandpass', 3800); if (name === 'land') { this.hiss(t, .07, .2, 900, 'bandpass'); this.tone(48, t, .1, .25, 'sine', 900, 60); } if (name === 'boom') { this.tone(38, t, .9, .9, 'sine', 600, 28); this.hiss(t, .4, .16, 300, 'lowpass'); } if (name === 'medal') { this.tone(76, t, .09, .12, 'square', 3200); this.tone(83, t + .07, .34, .13, 'square', 3200); this.hiss(t, .05, .12, 2500); } if (name === 'tick') this.tone(88, t, .03, .07, 'square', 5000); if (name === 'yes') [72, 76, 79, 84].forEach((n, i) => this.tone(n, t + i * .07, .3, .16, 'square', 3000)); if (name === 'no') [55, 49].forEach((n, i) => this.tone(n, t + i * .16, .3, .2, 'sawtooth', 900)); },
  /* m is seconds into the current mood; schedules the next sliver of music */
  play(name, m, seed) {
    if (!this.ctx || this.ctx.state !== 'running') return; const M = MOODS[name] || MOODS.party, sp = 60 / M.bpm / 4; if (this.mood !== name) { this.mood = name; this.step = Math.floor(m / sp) - 1; } if (this.step * sp > m + 1 || this.step * sp < m - .6) this.step = Math.floor(m / sp);
    while ((this.step + 1) * sp < m + .14) { const n = ++this.step, i = n % 16, bar = Math.floor(n / 16), at = Math.max(this.ctx.currentTime, this.ctx.currentTime + n * sp - m), note = (d, o = 0) => M.root + o + M.scale[((d % M.scale.length) + M.scale.length) % M.scale.length] + 12 * Math.floor(d / M.scale.length);
      if (M.kick[i] === 'x') this.tone(45, at, .16, .55, 'sine', 500, 38); if (M.snare[i] === 'x') this.hiss(at, .09, name === 'march' ? .13 : .2, 1500); if (M.hat[i] === 'x') this.hiss(at, .03, .07, 7000);
      const lift = [0, 0, 3, 4][bar % 4]; if (/\d/.test(M.bass[i])) this.tone(note(+M.bass[i] + lift, -12), at, sp * 3, .3, 'triangle', 900);
      if (M.lead[i] === 'x' && bar > 0) { const r = rnd(i * 3 + (bar % 2) * 7 + (seed || 0)); this.tone(note(Math.floor(r * 6) + lift, 12), at, sp * (M.cut < 1200 ? 4 : 2.4), M.wave === 'sine' ? .2 : .085, M.wave, M.cut); }
      if (M.pad && i === 0) for (const d of [0, 2, 4]) this.tone(note(d + lift, 0), at, sp * 16, .06, 'sawtooth', 600); }
  }
};

