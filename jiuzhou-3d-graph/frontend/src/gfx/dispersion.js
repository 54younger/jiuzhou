// Dispersion / Regather animation state machine.
// States: 0=cohered, 1=dispersing, 2=scattered, 3=regathering
// Drives uAnimMode / uDispersion / uRegather uniforms on particleMat.

export function createDispersion(particleMat, edgeParticles) {
  const DISPERSE_DUR = 0.8;
  const REGATHER_DUR = 3.2;
  const INTRO_HOLD_DUR = 0.35;
  const EDGE_FADE_DELAY = 0.12;

  let state    = 0;
  let phaseT   = 0;
  let lastTime = null;
  let introAutoRegather = false;

  function easeOut(t) { return 1 - Math.pow(1 - t, 3); }

  function delayedEdgeProgress(t) {
    if (t <= EDGE_FADE_DELAY) return 0;
    const remap = (t - EDGE_FADE_DELAY) / (1 - EDGE_FADE_DELAY);
    return Math.max(0, Math.min(1, remap));
  }

  function startDispersion(autoRegather = false) {
    if (state === 0) {
      state = 1; phaseT = 0;
      edgeParticles.setFlowPaused(true);
      introAutoRegather = autoRegather;
      return true;
    }
    return false;
  }

  function startRegather() {
    if (state === 2) {
      state = 3;
      phaseT = 0;
      edgeParticles.setFlowPaused(false);
      edgeParticles.setVisibility(0);
      return true;
    }
    return false;
  }

  function toggle() {
    if (startDispersion(false)) {
      return;
    } else if (state === 2) {
      startRegather();
    }
    // ignore during active transitions
  }

  function playIntroSequence() {
    startDispersion(true);
  }

  function playIntroRegatherOnly() {
    const uni = particleMat.uniforms;
    state = 3;
    phaseT = 0;
    lastTime = null;
    introAutoRegather = false;
    edgeParticles.setFlowPaused(false);
    edgeParticles.setVisibility(0);
    // Start fully invisible and animate from scattered positions back to home.
    uni.uAnimMode.value = 2.0;
    uni.uDispersion.value = 1.0;
    uni.uRegather.value = 0.0;
  }

  function update(nowSec) {
    const dt = lastTime === null ? 0 : nowSec - lastTime;
    lastTime = nowSec;

    if (state === 2 && introAutoRegather) {
      phaseT += dt;
      if (phaseT >= INTRO_HOLD_DUR) {
        introAutoRegather = false;
        startRegather();
      }
      return;
    }

    if (state === 0 || state === 2) return;

    phaseT += dt;
    const uni = particleMat.uniforms;

    if (state === 1) {
      const p = Math.min(1, phaseT / DISPERSE_DUR);
      uni.uAnimMode.value   = 1.0;
      uni.uDispersion.value = easeOut(p);
      if (p >= 1) {
        state = 2;
        phaseT = 0;
        uni.uDispersion.value = 1.0;
      }
    } else if (state === 3) {
      const p = Math.min(1, phaseT / REGATHER_DUR);
      const edgeP = delayedEdgeProgress(p);
      uni.uAnimMode.value = 2.0;
      uni.uRegather.value = easeOut(p);
      edgeParticles.setVisibility(easeOut(edgeP));
      if (p >= 1) {
        state = 0;
        uni.uAnimMode.value   = 0;
        uni.uDispersion.value = 0;
        uni.uRegather.value   = 0;
        edgeParticles.setFlowPaused(false);
        edgeParticles.setVisibility(1);
      }
    }
  }

  return { toggle, playIntroSequence, playIntroRegatherOnly, update };
}
