import * as THREE from 'three';
import { createScene } from './scene.js';
import { buildNodeMeshes, RACE_COLORS, PERSON_COLOR, EVENT_COLOR, RING_BRIGHTNESS, EVENT_BRIGHTNESS_MULT } from './nodes.js';
import { buildEdgeMeshes } from './edges.js';
import { buildEdgeParticles } from './gfx/edge-particles.js';
import { createDispersion } from './gfx/dispersion.js';
import { createGestureRecognizer } from './gestures/recognizer.js';
import { createInteractions, flyToNode } from './interactions.js';
import { initSearch } from './ui/search.js';
import { initRaceFilter } from './ui/filter.js';
import { initDensityControl } from './ui/density.js';
import { showDetailPanel, hideDetailPanel } from './ui/detail-panel.js';
import { computeRaceHighlightSet } from './highlight.js';
import { fetchGraph, fetchPath } from './api.js';

async function main() {
  const canvas = document.getElementById('graph-canvas');
  const { scene, camera, controls, renderer, composer, starGroups } = createScene(canvas);

  document.getElementById('loading-text').textContent = '获取星图数据…';
  const graphData = await fetchGraph();
  const { nodes, edges, metadata } = graphData;

  document.getElementById('loading-text').textContent = '构建九州星图…';

  const {
    proxyPersonMesh, proxyEventMesh,
    particlePoints, particleMat,
    nodeIdToInstance, nodeDataMap,
    persons, events,
    setNodeColor, flushColors, updateNodeScale,
    setRegatherWaypoints,
  } = buildNodeMeshes(nodes, scene);

  setRegatherWaypoints(edges);

  const { updateEdgeWidth, onResize: onEdgeResize, updateEdgeColors } =
    buildEdgeMeshes(nodes, edges, scene);

  const edgeParticles = buildEdgeParticles(nodes, edges, scene);
  const dispersion    = createDispersion(particleMat, edgeParticles);

  const DIM_NODE_COLOR = new THREE.Color(0x4a5266);
  const PATH_COLOR     = new THREE.Color(0x5ab4e8);
  const _nodeColor     = new THREE.Color();

  const state = {
    activeRace:        null,
    raceMode:          'story',
    hoveredId:         null,
    selectedId:        null,
    pathNodeIds:       null,
    hoveredNeighbors:  new Set(),
    selectedNeighbors: new Set(),
    showWeak:          true,
    showSkeleton:      true,
    showEmotion:       true,
  };

  function getNeighbors(nodeId) {
    const nbSet = new Set();
    edges.forEach(e => {
      if (e.source === nodeId) nbSet.add(e.target);
      if (e.target === nodeId) nbSet.add(e.source);
    });
    return nbSet;
  }

  function refreshVisuals() {
    const raceHighlightSet = state.activeRace
      ? computeRaceHighlightSet(nodeDataMap, edges, state.activeRace, state.raceMode)
      : null;

    let focusNodeSet = null;
    if (state.pathNodeIds) {
      focusNodeSet = state.pathNodeIds;
    } else if (raceHighlightSet) {
      focusNodeSet = raceHighlightSet;
    } else if (state.selectedId !== null) {
      focusNodeSet = new Set([state.selectedId, ...state.selectedNeighbors]);
    } else if (state.hoveredId !== null) {
      focusNodeSet = new Set([state.hoveredId, ...state.hoveredNeighbors]);
    }

    nodeDataMap.forEach((n, nid) => {
      const inst = nodeIdToInstance.get(nid);
      if (!inst) return;

      if (state.pathNodeIds) {
        _nodeColor.copy(state.pathNodeIds.has(nid) ? PATH_COLOR : DIM_NODE_COLOR);
      } else if (raceHighlightSet) {
        if (raceHighlightSet.has(nid)) {
          _nodeColor.copy(RACE_COLORS[state.activeRace] || PERSON_COLOR).multiplyScalar(0.82);
        } else {
          _nodeColor.copy(DIM_NODE_COLOR);
        }
      } else if (focusNodeSet) {
        if (focusNodeSet.has(nid)) {
          _nodeColor.copy(inst.type === 'event' ? EVENT_COLOR : PERSON_COLOR).multiplyScalar(0.82);
          if (inst.type === 'event') _nodeColor.multiplyScalar(EVENT_BRIGHTNESS_MULT);
        } else {
          _nodeColor.copy(DIM_NODE_COLOR);
        }
      } else {
        const brightness = RING_BRIGHTNESS[n.ring] || RING_BRIGHTNESS.ambient;
        _nodeColor.copy(inst.type === 'event' ? EVENT_COLOR : PERSON_COLOR).multiplyScalar(brightness);
        if (inst.type === 'event') _nodeColor.multiplyScalar(EVENT_BRIGHTNESS_MULT);
      }

      setNodeColor(nid, _nodeColor.r, _nodeColor.g, _nodeColor.b);
    });

    flushColors();

    updateEdgeColors(focusNodeSet, {
      showSkeleton: state.showSkeleton,
      showEmotion:  state.showEmotion,
      showWeak:     state.showWeak,
    });
  }

  // Proxy meshes for raycasting (invisible, same interface as old InstancedMesh)
  const interactions = createInteractions(
    camera, renderer, proxyPersonMesh, proxyEventMesh, nodeIdToInstance, nodeDataMap, persons, events
  );

  const tooltip = document.getElementById('tooltip');

  interactions.on('onHover', (id, mx, my) => {
    state.hoveredId = id;
    if (id) {
      state.hoveredNeighbors = getNeighbors(id);
      const n = nodeDataMap.get(id);
      tooltip.textContent = n?.label || id;
      tooltip.style.left = mx + 'px';
      tooltip.style.top  = my + 'px';
      tooltip.classList.remove('hidden');
      document.body.style.cursor = 'pointer';
    } else {
      state.hoveredNeighbors = new Set();
      tooltip.classList.add('hidden');
      document.body.style.cursor = '';
    }
    refreshVisuals();
  });

  interactions.on('onMousePos', (mx, my) => {
    tooltip.style.left = mx + 'px';
    tooltip.style.top  = my + 'px';
  });

  function openNode(id) {
    const n = nodeDataMap.get(id);
    if (!n) return;
    state.selectedId        = id;
    state.selectedNeighbors = getNeighbors(id);
    flyToNode(camera, controls, n);
    showDetailPanel(n, edges, nodeDataMap, (targetId) => {
      openNode(targetId);
      refreshVisuals();
    });
    refreshVisuals();
  }

  interactions.on('onClick', (id) => {
    if (pathQueryState.active) { handlePathClick(id); return; }
    if (!id) {
      state.selectedId        = null;
      state.selectedNeighbors = new Set();
      hideDetailPanel();
      refreshVisuals();
      return;
    }
    openNode(id);
  });

  document.getElementById('detail-close').addEventListener('click', () => {
    state.selectedId        = null;
    state.selectedNeighbors = new Set();
    hideDetailPanel();
    refreshVisuals();
  });

  initRaceFilter(metadata.race_categories, RACE_COLORS, (race) => {
    state.activeRace = race;
    refreshVisuals();
  });

  initDensityControl(({ nodeScale, edgeScale }) => {
    updateNodeScale(nodeScale);
    updateEdgeWidth(edgeScale);
    edgeParticles.setPointSizeScale(edgeScale);
  });

  document.getElementById('toggle-weak-edges').addEventListener('change', e => {
    state.showWeak = e.target.checked; refreshVisuals();
  });
  document.getElementById('toggle-skeleton-edges').addEventListener('change', e => {
    state.showSkeleton = e.target.checked; refreshVisuals();
  });
  document.getElementById('toggle-emotion-edges').addEventListener('change', e => {
    state.showEmotion = e.target.checked; refreshVisuals();
  });

  document.querySelectorAll('input[name="race-mode"]').forEach(radio => {
    radio.addEventListener('change', () => { state.raceMode = radio.value; refreshVisuals(); });
  });

  initSearch((nodeId) => { openNode(nodeId); });

  window.addEventListener('resize', () => { onEdgeResize(window.innerWidth, window.innerHeight); });

  // --- Path query ---
  const pathQueryState = { active: false, sourceId: null };

  document.getElementById('path-query-btn').addEventListener('click', () => {
    pathQueryState.active   = true;
    pathQueryState.sourceId = null;
    document.getElementById('path-overlay').classList.remove('hidden');
    document.getElementById('path-status').textContent = '点击选择起点';
    state.selectedId = null;
    hideDetailPanel();
    refreshVisuals();
  });

  document.getElementById('path-cancel').addEventListener('click', () => {
    pathQueryState.active   = false;
    pathQueryState.sourceId = null;
    document.getElementById('path-overlay').classList.add('hidden');
    state.pathNodeIds = null;
    refreshVisuals();
  });

  async function handlePathClick(id) {
    if (!id) return;
    if (!pathQueryState.sourceId) {
      pathQueryState.sourceId = id;
      document.getElementById('path-status').textContent =
        `起点: ${nodeDataMap.get(id)?.label || id} — 点击选择终点`;
    } else {
      const result = await fetchPath(pathQueryState.sourceId, id);
      pathQueryState.active = false;
      document.getElementById('path-overlay').classList.add('hidden');
      if (result.found) {
        state.pathNodeIds = new Set(result.nodes.map(n => n.id));
        refreshVisuals();
      } else {
        alert('未找到路径');
      }
    }
  }

  // --- Gesture interaction ---
  const gestureRecognizer = createGestureRecognizer();

  gestureRecognizer.on('rotate', dx => {
    const target = controls.target;
    const offset = camera.position.clone().sub(target);
    offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), -dx * 0.4);
    camera.position.copy(target).add(offset);
    camera.lookAt(target);
    controls.update();
  });

  gestureRecognizer.on('zoom', dz => {
    const target = controls.target;
    const offset = camera.position.clone().sub(target);
    offset.multiplyScalar(1 + dz * 0.04);
    camera.position.copy(target).add(offset);
    controls.update();
  });

  gestureRecognizer.on('clap', () => { dispersion.toggle(); });

  const gestureToggle = document.getElementById('gesture-toggle');
  if (gestureToggle) {
    gestureToggle.addEventListener('change', async () => {
      if (gestureToggle.checked) {
        await gestureRecognizer.enable();
      } else {
        gestureRecognizer.disable();
        const el = document.getElementById('gesture-status');
        if (el) el.textContent = '手势未启用';
      }
    });
  }

  refreshVisuals();

  // --- Render loop ---
  let lastFrameTime = performance.now() * 0.001;

  function animate() {
    requestAnimationFrame(animate);
    const now = performance.now() * 0.001;
    const dt  = Math.min(now - lastFrameTime, 0.1); // cap dt to avoid big jumps
    lastFrameTime = now;

    controls.update();
    particleMat.uniforms.uTime.value = now;
    edgeParticles.update(now, dt);
    dispersion.update(now);

    const nearStars = starGroups[2];
    nearStars.mat.opacity = nearStars.baseOpacity + 0.08 * Math.sin(now * 1.2);

    composer.render();
  }
  animate();

  const loading = document.getElementById('loading');
  loading.classList.add('done');
  setTimeout(() => { loading.style.display = 'none'; }, 700);
}

main().catch(console.error);
