/* The buzzer's sound: an active buzzer makes its own ~2.8 kHz tone (OBO-35C1); the circuit only switches it on and off. */
window.LAB = window.LAB || {};
LAB.Audio = class {
  constructor() { this.enabled = false; this.ctx = null; this.on = false; }
  enable(v) {
    this.enabled = v;
    if (v && !this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
      this.ctx = new AC();
      const o = this.ctx.createOscillator(); o.type = "square"; o.frequency.value = 2800;
      const f = this.ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = 3800;
      this.g = this.ctx.createGain(); this.g.gain.value = 0;
      o.connect(f); f.connect(this.g); this.g.connect(this.ctx.destination); o.start();
    }
    if (this.ctx) { if (v) this.ctx.resume(); this.set(this.on, true); }
  }
  set(on, force) {
    if (!this.ctx || (on === this.on && !force)) return; this.on = on;
    const play = on && this.enabled;
    clearTimeout(this.sus);
    if (play && this.ctx.state !== "running") this.ctx.resume();
    const t = this.ctx.currentTime; this.g.gain.cancelScheduledValues(t);
    this.g.gain.setTargetAtTime(play ? 0.045 : 0, t, 0.004);
    // silent for a while (not just the gap between beeps): stop the audio thread; an idle running context still burns power
    if (!play) this.sus = setTimeout(() => { if (!(this.on && this.enabled) && this.ctx.state === "running") this.ctx.suspend(); }, 1500);
  }
};
