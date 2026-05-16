import * as THREE from 'three';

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

export function flyToNode(camera, controls, nodeData, duration = 1200) {
  const target = new THREE.Vector3(nodeData.x, nodeData.y, nodeData.z);
  const startPos = camera.position.clone();
  const startTarget = controls.target.clone();

  const dir = target.clone().normalize();
  const endPos = target.clone().addScaledVector(dir, 25);

  const start = performance.now();

  function animate() {
    const elapsed = performance.now() - start;
    const t = Math.min(elapsed / duration, 1);
    const ease = 1 - Math.pow(1 - t, 3);

    camera.position.lerpVectors(startPos, endPos, ease);
    controls.target.lerpVectors(startTarget, target, ease);
    controls.update();

    if (t < 1) requestAnimationFrame(animate);
  }
  animate();
}
