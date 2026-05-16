// MediaPipe Hands wrapper. Silently degrades if camera permission denied.
// Requires <script> tags for @mediapipe/hands and @mediapipe/camera_utils in index.html.

export function createHandsDetector() {
  let initialized = false;
  let enabled     = false;
  let resultsCallback = null;

  async function init() {
    if (initialized) return;
    initialized = true;

    if (!window.Hands || !window.Camera) {
      console.warn('[gestures] MediaPipe globals not available');
      return;
    }

    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    } catch {
      const el = document.getElementById('gesture-status');
      if (el) el.textContent = '手势未启用（摄像头权限被拒绝）';
      return;
    }

    const videoEl = document.getElementById('hand-cam');
    videoEl.srcObject = stream;

    const hands = new window.Hands({
      locateFile: f => `https://cdn.jsdelivr.net/npm/@mediapipe/hands@0.4/${f}`,
    });
    hands.setOptions({
      maxNumHands: 2,
      modelComplexity: 1,
      minDetectionConfidence: 0.7,
      minTrackingConfidence:  0.6,
    });
    hands.onResults(results => {
      if (enabled && resultsCallback) resultsCallback(results);
    });

    const cam = new window.Camera(videoEl, {
      onFrame: async () => { await hands.send({ image: videoEl }); },
      width: 320, height: 240,
    });
    cam.start();
  }

  return {
    async enable() { enabled = true; await init(); },
    disable()      { enabled = false; },
    onFrame(cb)    { resultsCallback = cb; },
  };
}
