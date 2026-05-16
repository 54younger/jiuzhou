import * as THREE from 'three';
import { createScene } from './scene.js';
import { buildNodeMeshes, RACE_COLORS } from './nodes.js';
import { buildEdgeMeshes, updateEdgeVisibility } from './edges.js';
import { createInteractions, flyToNode } from './interactions.js';
import { initSearch } from './ui/search.js';
import { initRaceFilter } from './ui/filter.js';
import { initWorkSelector } from './ui/work-selector.js';
import { showDetailPanel, hideDetailPanel } from './ui/detail-panel.js';
import { computeRaceHighlightSet } from './highlight.js';
import { fetchGraph, fetchPath } from './api.js';

async function main() {
  const canvas = document.getElementById('graph-canvas');
  const { scene, camera, controls, renderer, composer } = createScene(canvas);

  // Fetch data
  document.getElementById('loading-text').textContent = '获取图谱数据…';
  const graphData = await fetchGraph();
  const { nodes, edges, metadata } = graphData;

  // Build scene objects
  document.getElementById('loading-text').textContent = '构建 3D 场景…';

  const { personMesh, eventMesh, nodeIdToInstance, nodeDataMap, persons, events } =
    buildNodeMeshes(nodes, scene);

  const { meshes: edgeMeshes } = buildEdgeMeshes(nodes, edges, scene);

  // Lighting
  scene.add(new THREE.AmbientLight(0xffffff, 0.5));
  const pointLight = new THREE.PointLight(0x4fc3f7, 2, 300);
  pointLight.position.set(0, 0, 0);
  scene.add(pointLight);

  // --- App state ---
  const defaultWork = metadata.works.includes('缥缈录') ? '缥缈录' : (metadata.works[0] ?? '');
  const state = {
    focusWork: defaultWork,
    activeRace: null,
    raceMode: 'story',
    hoveredId: null,
    selectedId: null,
    pathNodeIds: null,
    neighbors: new Set(),
    showWeak: true,
    showSkeleton: true,
    showEmotion: true,
  };

  function getNeighbors(nodeId) {
    const nbSet = new Set();
    edges.forEach(e => {
      if (e.source === nodeId) nbSet.add(e.target);
      if (e.target === nodeId) nbSet.add(e.source);
    });
    return nbSet;
  }

  const RING_BRIGHTNESS = { core: 1.0, middle: 0.7, outer: 0.45, ambient: 0.15 };

  function refreshVisuals() {
    const raceHighlightSet = state.activeRace
      ? computeRaceHighlightSet(nodeDataMap, edges, state.activeRace, state.raceMode)
      : null;

    nodeDataMap.forEach((n, nid) => {
      const inst = nodeIdToInstance.get(nid);
      if (!inst) return;

      let alpha = 1.0;
      let useRaceColor = false;

      // Work focus
      if (state.focusWork) {
        const inWork = n.works && n.works.includes(state.focusWork);
        if (!inWork) alpha = 0.1;
      }

      // Race highlight
      if (raceHighlightSet) {
        if (raceHighlightSet.has(nid)) {
          alpha = Math.max(alpha, 0.9);
          useRaceColor = true;
        } else {
          alpha *= 0.1;
        }
      }

      // Hover dimming
      if (state.hoveredId && nid !== state.hoveredId && !state.neighbors.has(nid)) {
        alpha *= 0.15;
      }
      if (state.selectedId && nid !== state.selectedId && !state.neighbors.has(nid)) {
        alpha *= 0.2;
      }

      // Path highlighting
      if (state.pathNodeIds) {
        alpha = state.pathNodeIds.has(nid) ? 1.0 : 0.04;
        useRaceColor = false;
      }

      const ringBright = RING_BRIGHTNESS[n.ring] || 0.15;
      let baseColor;
      if (useRaceColor && state.activeRace) {
        baseColor = RACE_COLORS[state.activeRace] || new THREE.Color(0xfff5e8);
      } else if (state.pathNodeIds?.has(nid)) {
        baseColor = new THREE.Color(0x2997ff);
      } else {
        baseColor = new THREE.Color(0xfff5e8);
      }

      const finalBright = ringBright * Math.max(alpha, 0.01);
      const fc = baseColor.clone().multiplyScalar(finalBright);

      inst.mesh.instanceColor.array[inst.index * 3] = fc.r;
      inst.mesh.instanceColor.array[inst.index * 3 + 1] = fc.g;
      inst.mesh.instanceColor.array[inst.index * 3 + 2] = fc.b;
    });

    personMesh.instanceColor.needsUpdate = true;
    eventMesh.instanceColor.needsUpdate = true;

    updateEdgeVisibility(edgeMeshes, {
      showWeak: state.showWeak,
      showSkeleton: state.showSkeleton,
      showEmotion: state.showEmotion,
    });
  }

  // --- Interactions ---
  const interactions = createInteractions(
    camera, renderer, personMesh, eventMesh, nodeIdToInstance, nodeDataMap, persons, events
  );

  const tooltip = document.getElementById('tooltip');

  interactions.on('onHover', (id, mx, my) => {
    state.hoveredId = id;
    if (id) {
      state.neighbors = getNeighbors(id);
      const n = nodeDataMap.get(id);
      tooltip.textContent = n?.label || id;
      tooltip.style.left = mx + 'px';
      tooltip.style.top = my + 'px';
      tooltip.classList.remove('hidden');
      document.body.style.cursor = 'pointer';
    } else {
      state.neighbors = new Set();
      tooltip.classList.add('hidden');
      document.body.style.cursor = '';
    }
    refreshVisuals();
  });

  interactions.on('onMousePos', (mx, my) => {
    tooltip.style.left = mx + 'px';
    tooltip.style.top = my + 'px';
  });

  function openNode(id) {
    const n = nodeDataMap.get(id);
    if (!n) return;
    state.selectedId = id;
    state.neighbors = getNeighbors(id);
    flyToNode(camera, controls, n);
    showDetailPanel(n, edges, nodeDataMap, (targetId) => {
      openNode(targetId);
      refreshVisuals();
    });
    refreshVisuals();
  }

  interactions.on('onClick', (id) => {
    if (pathQueryState.active) {
      handlePathClick(id);
      return;
    }
    if (!id) {
      state.selectedId = null;
      state.neighbors = new Set();
      hideDetailPanel();
      refreshVisuals();
      return;
    }
    openNode(id);
  });

  document.getElementById('detail-close').addEventListener('click', () => {
    state.selectedId = null;
    state.neighbors = new Set();
    hideDetailPanel();
    refreshVisuals();
  });

  // --- UI: Work selector ---
  initWorkSelector(metadata.works, (work) => {
    state.focusWork = work;
    refreshVisuals();
  });

  // --- UI: Race filter ---
  initRaceFilter(metadata.race_categories, (race) => {
    state.activeRace = race;
    refreshVisuals();
  });

  // --- UI: Edge toggles ---
  document.getElementById('toggle-weak-edges').addEventListener('change', e => {
    state.showWeak = e.target.checked;
    refreshVisuals();
  });
  document.getElementById('toggle-skeleton-edges').addEventListener('change', e => {
    state.showSkeleton = e.target.checked;
    refreshVisuals();
  });
  document.getElementById('toggle-emotion-edges').addEventListener('change', e => {
    state.showEmotion = e.target.checked;
    refreshVisuals();
  });

  document.querySelectorAll('input[name="race-mode"]').forEach(radio => {
    radio.addEventListener('change', () => {
      state.raceMode = radio.value;
      refreshVisuals();
    });
  });

  // --- UI: Search ---
  initSearch((nodeId) => {
    openNode(nodeId);
  });

  // --- Path query ---
  const pathQueryState = { active: false, sourceId: null };

  document.getElementById('path-query-btn').addEventListener('click', () => {
    pathQueryState.active = true;
    pathQueryState.sourceId = null;
    document.getElementById('path-overlay').classList.remove('hidden');
    document.getElementById('path-status').textContent = '点击选择起点';
    state.selectedId = null;
    hideDetailPanel();
    refreshVisuals();
  });

  document.getElementById('path-cancel').addEventListener('click', () => {
    pathQueryState.active = false;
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

  // --- Initial visual state ---
  refreshVisuals();

  // --- Render loop ---
  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    composer.render();
  }
  animate();

  // --- Hide loading overlay ---
  const loading = document.getElementById('loading');
  loading.classList.add('done');
  setTimeout(() => { loading.style.display = 'none'; }, 600);
}

main().catch(console.error);
