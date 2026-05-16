import * as THREE from 'three';
import { SPREAD as FLY_SPREAD, FLY_STOP_DIST as _FLY_STOP, FLY_DURATION as _FLY_DUR } from './constants.js';

export function createInteractions(camera, renderer, personMesh, eventMesh, nodeIdToInstance, nodeDataMap, persons, events) {
  const raycaster = new THREE.Raycaster();
  raycaster.params.Line = { threshold: 2 };
  const mouse = new THREE.Vector2();

  let hoveredId = null;
  const callbacks = {};

  function getInstanceAtMouse(mx, my) {
    mouse.x = (mx / window.innerWidth) * 2 - 1;
    mouse.y = -(my / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(mouse, camera);

    const hitP = raycaster.intersectObject(personMesh);
    if (hitP.length > 0) {
      const idx = hitP[0].instanceId;
      return persons[idx]?.id || null;
    }
    const hitE = raycaster.intersectObject(eventMesh);
    if (hitE.length > 0) {
      const idx = hitE[0].instanceId;
      return events[idx]?.id || null;
    }
    return null;
  }

  renderer.domElement.addEventListener('mousemove', (e) => {
    const id = getInstanceAtMouse(e.clientX, e.clientY);
    if (id !== hoveredId) {
      hoveredId = id;
      callbacks.onHover?.(id, e.clientX, e.clientY);
    }
    if (id) callbacks.onMousePos?.(e.clientX, e.clientY);
  });

  renderer.domElement.addEventListener('click', (e) => {
    const id = getInstanceAtMouse(e.clientX, e.clientY);
    callbacks.onClick?.(id);
  });

  return {
    on(event, cb) { callbacks[event] = cb; },
    getHoveredId: () => hoveredId,
  };
}

const FLY_STOP_DIST = _FLY_STOP;

export function flyToNode(camera, controls, nodeData, duration = _FLY_DUR) {
  const target      = new THREE.Vector3(
    nodeData.x * FLY_SPREAD, nodeData.y * FLY_SPREAD, nodeData.z * FLY_SPREAD
  );
  const startPos    = camera.position.clone();
  const startTarget = controls.target.clone();
  const dir         = camera.position.clone().sub(target).normalize();
  const endPos      = target.clone().addScaledVector(dir, FLY_STOP_DIST);

  // 关键：动画期间禁用 OrbitControls，否则 damping + minDistance 会覆盖 lerp 结果
  const wasEnabled = controls.enabled;
  controls.enabled = false;

  const start = performance.now();
  function animate() {
    const elapsed = performance.now() - start;
    const t       = Math.min(elapsed / duration, 1);
    const ease    = 1 - Math.pow(1 - t, 3);

    camera.position.lerpVectors(startPos, endPos, ease);
    controls.target.lerpVectors(startTarget, target, ease);

    if (t < 1) {
      requestAnimationFrame(animate);
    } else {
      controls.enabled = wasEnabled;
      controls.update();   // 动画结束后同步 OrbitControls 内部 spherical state
    }
  }
  animate();
}
