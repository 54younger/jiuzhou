// Dispersion / Regather animation state machine.
// States: 0=cohered, 1=dispersing, 2=scattered, 3=regathering
// Drives uAnimMode / uDispersion / uRegather uniforms on particleMat.

export function createDispersion(particleMat, edgeParticles) {
  const DISPERSE_DUR = 0.8;
  const REGATHER_DUR = 1.2;

  let state    = 0;
  let phaseT   = 0;
  let lastTime = null;

  const statusEl = document.getElementById('gesture-status');
  function setStatus(t) { if (statusEl) statusEl.textContent = t; }

  function easeOut(t) { return 1 - Math.pow(1 - t, 3); }
  function easeIn(t)  { return t * t * t; }

  function toggle() {
    if (state === 0) {
      state = 1; phaseT = 0;
      edgeParticles.setFlowPaused(true);
      setStatus('消散中');
    } else if (state === 2) {
      state = 3; phaseT = 0;
      setStatus('重聚中');
    }
    // ignore during active transitions
  }

  function update(nowSec) {
    const dt = lastTime === null ? 0 : nowSec - lastTime;
    lastTime = nowSec;
    if (state === 0 || state === 2) return;

    phaseT += dt;
    const uni = particleMat.uniforms;

    if (state === 1) {
      const p = Math.min(1, phaseT / DISPERSE_DUR);
      uni.uAnimMode.value   = 1.0;
      uni.uDispersion.value = easeOut(p);
      if (p >= 1) {
        state = 2;
        uni.uDispersion.value = 1.0;
        setStatus('已消散 — 双手拍掌重聚');
      }
    } else if (state === 3) {
      const p = Math.min(1, phaseT / REGATHER_DUR);
      uni.uAnimMode.value = 2.0;
      uni.uRegather.value = easeIn(p);
      if (p >= 1) {
        state = 0;
        uni.uAnimMode.value   = 0;
        uni.uDispersion.value = 0;
        uni.uRegather.value   = 0;
        edgeParticles.setFlowPaused(false);
        setStatus('凝聚');
      }
    }
  }

  setStatus('凝聚');
  return { toggle, update };
}
