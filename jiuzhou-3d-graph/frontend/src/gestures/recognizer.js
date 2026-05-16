// Gesture recognizer: consumes MediaPipe Hands results → rotate / zoom / swipe / pinch / spread / clap events.
// All inputs EMA-smoothed. Mouse button suppresses gesture rotation/zoom.

import { createHandsDetector } from './mediapipe-hands.js';

const EMA_FAST = 0.5;   // for rotation (low latency)
const EMA_SLOW = 0.15;  // for pinch/spread (stability)

const CLAP_SPEED   = 1.5;
const CLAP_DIST    = 0.22;
const CLAP_WINDOW  = 0.20;
const CLAP_COOL    = 1.5;

// Swipe: based on index fingertip trajectory
const SWIPE_THRESHOLD = 0.10;
const SWIPE_TIME      = 0.35;
const SWIPE_COOL      = 0.5;
const SWIPE_MIN_SPEED = 0.25;

// Pinch/spread: thumb to index+middle average distance
const PINCH_THRESHOLD = 0.06;  // below = pinched
const OPEN_THRESHOLD  = 0.15;  // above = spread
const CONFIRM_FRAMES  = 5;     // consecutive frames required
const PINCH_COOL      = 0.8;

export function createGestureRecognizer() {
  const detector  = createHandsDetector();
  const callbacks = {};
  let debugCb = null;
  function emit(name, ...args) { callbacks[name]?.(...args); }

  let prevTime   = null;
  let mouseDown  = false;

  // Rotation state
  let prevWristX = [null, null];
  let smoothVelX = [0, 0];

  // Zoom state (legacy: thumb-index delta)
  let smoothPinchDist = [0.15, 0.15];

  // Swipe state per hand
  let swipeStart = [null, null];
  let lastSwipe  = -999;

  // Five-finger state per hand
  let fingerState   = [null, null];  // 'pinched' | 'open' | null
  let confirmCount  = [0, 0];
  let confirmTarget = [null, null];  // what state we're confirming toward
  let lastPinchEvt  = [-999, -999];

  // Clap
  let clapHist = [];
  let lastClap = -999;

  // Gesture mode: when fist/spread is being confirmed or active, suppress swipe
  let gestureMode = [null, null]; // 'grip' | null

  document.addEventListener('mousedown', () => { mouseDown = true; });
  document.addEventListener('mouseup',   () => { mouseDown = false; });

  function idx(handedness) { return handedness === 'Left' ? 0 : 1; }
  function d2(a, b) { const dx=a.x-b.x, dy=a.y-b.y; return Math.sqrt(dx*dx+dy*dy); }
  function lerp(prev, cur, alpha) { return prev + alpha * (cur - prev); }

  // Pinch metric: average distance from thumb tip to index tip and middle tip
  function pinchDist(lm) {
    return (d2(lm[4], lm[8]) + d2(lm[4], lm[12])) / 2;
  }

  detector.onFrame(({ multiHandLandmarks, multiHandedness }) => {
    if (!multiHandLandmarks || !multiHandLandmarks.length) return;
    const now = performance.now() * 0.001;
    const dt  = prevTime === null ? 0.033 : Math.max(0.001, now - prevTime);
    prevTime  = now;

    const hands = [null, null];
    multiHandLandmarks.forEach((lm, hi) => {
      const label = multiHandedness[hi]?.label ?? 'Right';
      hands[idx(label)] = lm;
    });

    // Emit debug info
    if (debugCb && multiHandLandmarks[0]) {
      const lm = multiHandLandmarks[0];
      const pd = pinchDist(lm);
      debugCb({ pinchDist: pd, indexTip: lm[8] });
    }

    // --- Pinch/Spread (state machine + frame confirmation, PRIORITY over swipe) ---
    for (let i = 0; i < 2; i++) {
      if (!hands[i]) {
        fingerState[i] = null;
        confirmCount[i] = 0;
        confirmTarget[i] = null;
        gestureMode[i] = null;
        continue;
      }

      const pd = pinchDist(hands[i]);
      let candidate = null;
      if (pd < PINCH_THRESHOLD) candidate = 'pinched';
      else if (pd > OPEN_THRESHOLD) candidate = 'open';

      if (candidate && candidate !== fingerState[i]) {
        if (candidate === confirmTarget[i]) {
          confirmCount[i]++;
        } else {
          confirmTarget[i] = candidate;
          confirmCount[i] = 1;
        }

        if (confirmCount[i] >= CONFIRM_FRAMES && now - lastPinchEvt[i] > PINCH_COOL) {
          fingerState[i] = candidate;
          lastPinchEvt[i] = now;
          confirmCount[i] = 0;
          confirmTarget[i] = null;
          gestureMode[i] = 'grip';
          if (candidate === 'pinched') emit('pinch', i === 0 ? 'Left' : 'Right');
          else emit('spread', i === 0 ? 'Left' : 'Right');
        }
      } else if (!candidate || candidate === fingerState[i]) {
        confirmCount[i] = 0;
        confirmTarget[i] = null;
        // Release grip mode after cooldown
        if (gestureMode[i] === 'grip' && now - lastPinchEvt[i] > PINCH_COOL) {
          gestureMode[i] = null;
        }
      }
    }

    // --- Swipe detection (index fingertip trajectory, suppressed during pinch/spread) ---
    for (let i = 0; i < 2; i++) {
      if (!hands[i] || gestureMode[i] === 'grip' || confirmCount[i] >= 2) {
        swipeStart[i] = null;
        continue;
      }

      const tip = hands[i][8]; // index fingertip
      if (!swipeStart[i]) {
        swipeStart[i] = { x: tip.x, y: tip.y, t: now };
      } else {
        const elapsed = now - swipeStart[i].t;
        const dx = tip.x - swipeStart[i].x;
        const dy = tip.y - swipeStart[i].y;
        const dist = Math.sqrt(dx*dx + dy*dy);
        const speed = elapsed > 0 ? dist / elapsed : 0;

        if (dist > SWIPE_THRESHOLD && elapsed < SWIPE_TIME
            && speed > SWIPE_MIN_SPEED && now - lastSwipe > SWIPE_COOL) {
          let direction;
          if (Math.abs(dx) > Math.abs(dy)) {
            direction = dx > 0 ? 'left' : 'right'; // mirrored
          } else {
            direction = dy > 0 ? 'down' : 'up';
          }
          emit('swipe', direction);
          lastSwipe = now;
          swipeStart[i] = null;
        } else if (elapsed > SWIPE_TIME) {
          swipeStart[i] = { x: tip.x, y: tip.y, t: now };
        }
      }
    }

    // --- Rotation — single-hand wrist X ---
    if (!mouseDown) {
      const activeHands = hands.filter(Boolean).length;
      if (activeHands === 1) {
        for (let i = 0; i < 2; i++) {
          if (!hands[i]) { prevWristX[i] = null; continue; }
          const wx = hands[i][0].x;
          if (prevWristX[i] !== null) {
            smoothVelX[i] = lerp(smoothVelX[i], (wx - prevWristX[i]) / dt, EMA_FAST);
            emit('rotate', smoothVelX[i] * 1.8);
          }
          prevWristX[i] = wx;
        }
      } else {
        prevWristX = [null, null];
      }

      // --- Zoom — thumb-index distance delta ---
      for (let i = 0; i < 2; i++) {
        if (!hands[i]) continue;
        const pd = d2(hands[i][4], hands[i][8]);
        const prev = smoothPinchDist[i];
        smoothPinchDist[i] = lerp(prev, pd, EMA_SLOW);
        const delta = smoothPinchDist[i] - prev;
        if (Math.abs(delta) > 0.002) emit('zoom', -delta * 8);
      }
    }

    // --- Clap ---
    if (hands[0] && hands[1]) {
      const d = d2(hands[0][0], hands[1][0]);
      clapHist.push({ t: now, d });
      clapHist = clapHist.filter(h => now - h.t <= CLAP_WINDOW);
      if (clapHist.length >= 3) {
        const oldest = clapHist[0];
        const speed  = (oldest.d - d) / (now - oldest.t);
        if (speed > CLAP_SPEED && d < CLAP_DIST && now - lastClap > CLAP_COOL) {
          lastClap = now;
          clapHist = [];
          emit('clap');
        }
      }
    } else {
      clapHist = [];
    }
  });

  return {
    async enable() { await detector.enable(); },
    disable()      { detector.disable(); },
    on(name, cb)   { callbacks[name] = cb; },
    onDebug(cb)    { debugCb = cb; },
  };
}
