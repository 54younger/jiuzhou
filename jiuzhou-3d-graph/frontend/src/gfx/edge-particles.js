import * as THREE from 'three';
import { createEdgeFlowMaterial } from './dual-shader.js';
import {
  SPREAD,
  COLOR_EDGE_SKELETON, COLOR_EDGE_ALLY, COLOR_EDGE_HOSTILE, COLOR_EDGE_WARM,
} from '../constants.js';

const PARTICLES_PER_UNIT = 60;
const MIN_PER_EDGE       = 800;
const MAX_PER_EDGE       = 1500;
const DIMMED_FOCUS_ALPHA = 0.12;

const STRONG_CATS  = new Set(['skeleton', 'emotion']);
const ALLY_RELS    = new Set(['盟友', '效忠', '朋友/知己', '战友', '同僚', '同僚/同事']);
const HOSTILE_RELS = new Set(['敌对', '敌视', '对手', '弑兄夺位', '搏杀', '情敌']);

const COL_SKELETON = new THREE.Color(COLOR_EDGE_SKELETON);
const COL_ALLY     = new THREE.Color(COLOR_EDGE_ALLY);
const COL_HOSTILE  = new THREE.Color(COLOR_EDGE_HOSTILE);
const COL_WARM     = new THREE.Color(COLOR_EDGE_WARM);

function edgeColor(cat, relation) {
  if (cat === 'skeleton') return COL_SKELETON;
  if (HOSTILE_RELS.has(relation)) return COL_HOSTILE;
  if (ALLY_RELS.has(relation))    return COL_ALLY;
  return COL_WARM;
}

function bezierCP(p1, p2) {
  const mid     = p1.clone().add(p2).multiplyScalar(0.5);
  const outward = mid.clone().normalize().multiplyScalar(mid.length() * 0.15);
  mid.add(outward);
  return { p0: p1, ctrl: mid, p2 };
}

export function buildEdgeParticles(nodes, edges, scene) {
  const nodePos = new Map();
  nodes.forEach(n => nodePos.set(n.id, new THREE.Vector3(n.x * SPREAD, n.y * SPREAD, n.z * SPREAD)));

  const strongEdges = [];
  edges.forEach(e => {
    if (!STRONG_CATS.has(e.category)) return;
    const p1 = nodePos.get(e.source), p2 = nodePos.get(e.target);
    if (!p1 || !p2) return;
    const { p0, ctrl, p2: end } = bezierCP(p1.clone(), p2.clone());
    const approxLen = p1.distanceTo(p2);
    const count = Math.max(MIN_PER_EDGE, Math.min(MAX_PER_EDGE, Math.round(approxLen * PARTICLES_PER_UNIT)));
    strongEdges.push({
      p0,
      ctrl,
      end,
      col: edgeColor(e.category, e.relation),
      count,
      source: e.source,
      target: e.target,
      category: e.category,
    });
  });

  const numEdges = strongEdges.length;
  if (numEdges === 0) {
    return { update() {}, setFlowPaused() {}, setPointSizeScale() {}, setVisibility() {}, updateFocus() {} };
  }

  // Edge DataTexture: 4 texels per edge (p0, ctrl, p2, color), total width = 1024
  const edgeData = new Float32Array(1024 * 4);
  strongEdges.forEach((e, i) => {
    const b = i * 4;
    edgeData[(b + 0) * 4]     = e.p0.x;   edgeData[(b + 0) * 4 + 1] = e.p0.y;
    edgeData[(b + 0) * 4 + 2] = e.p0.z;   edgeData[(b + 0) * 4 + 3] = 0;
    edgeData[(b + 1) * 4]     = e.ctrl.x;  edgeData[(b + 1) * 4 + 1] = e.ctrl.y;
    edgeData[(b + 1) * 4 + 2] = e.ctrl.z;  edgeData[(b + 1) * 4 + 3] = 0;
    edgeData[(b + 2) * 4]     = e.end.x;   edgeData[(b + 2) * 4 + 1] = e.end.y;
    edgeData[(b + 2) * 4 + 2] = e.end.z;   edgeData[(b + 2) * 4 + 3] = 0;
    edgeData[(b + 3) * 4]     = e.col.r;   edgeData[(b + 3) * 4 + 1] = e.col.g;
    edgeData[(b + 3) * 4 + 2] = e.col.b;   edgeData[(b + 3) * 4 + 3] = 1;
  });

  const edgeTex = new THREE.DataTexture(edgeData, 1024, 1, THREE.RGBAFormat, THREE.FloatType);
  edgeTex.minFilter = edgeTex.magFilter = THREE.NearestFilter;
  edgeTex.needsUpdate = true;

  // Pre-allocate all particles statically
  let totalParticles = 0;
  strongEdges.forEach(e => (totalParticles += e.count));

  const aEdgeIdx   = new Float32Array(totalParticles);
  const aEdgeT     = new Float32Array(totalParticles);
  const aBrownSeed = new Float32Array(totalParticles);
  const posBuf     = new Float32Array(totalParticles * 3);

  let pOff = 0;
  strongEdges.forEach((e, ei) => {
    for (let i = 0; i < e.count; i++) {
      aEdgeIdx[pOff]   = ei;
      aEdgeT[pOff]     = Math.random();
      aBrownSeed[pOff] = Math.random();
      pOff++;
    }
  });

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position',  new THREE.BufferAttribute(posBuf,    3));
  geo.setAttribute('aEdgeIdx',  new THREE.BufferAttribute(aEdgeIdx,  1));
  geo.setAttribute('aEdgeT',    new THREE.BufferAttribute(aEdgeT,    1));
  geo.setAttribute('aBrownSeed',new THREE.BufferAttribute(aBrownSeed,1));

  const mat    = createEdgeFlowMaterial(edgeTex);
  if (!mat.uniforms.uEdgeVisibility) {
    mat.uniforms.uEdgeVisibility = { value: 1.0 };
  }
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  scene.add(points);

  function update(now) {
    mat.uniforms.uTime.value = now;
  }

  function setFlowPaused(v) {
    mat.uniforms.uFlowPaused.value = v ? 1 : 0;
  }

  function setPointSizeScale(s) {
    mat.uniforms.uPointSizeScale.value = s;
  }

  function setVisibility(v) {
    if (!mat.uniforms.uEdgeVisibility) {
      mat.uniforms.uEdgeVisibility = { value: 1.0 };
    }
    mat.uniforms.uEdgeVisibility.value = Math.max(0, Math.min(1, v));
  }

  function updateFocus(focusNodeSet, dimmedAlpha = DIMMED_FOCUS_ALPHA, focusBlend = 1, catVisible = {}) {
    const dimmed = Math.max(0, Math.min(1, dimmedAlpha));
    const blend = Math.max(0, Math.min(1, focusBlend));
    const blendedDimmed = 1 + (dimmed - 1) * blend;
    const showSkeleton = catVisible.showSkeleton !== false;
    const showEmotion  = catVisible.showEmotion  !== false;
    strongEdges.forEach((e, i) => {
      const catOn = (e.category === 'skeleton' && showSkeleton)
                 || (e.category === 'emotion'  && showEmotion);
      if (!catOn) {
        edgeData[(i * 4 + 3) * 4 + 3] = 0;
        return;
      }
      const focused = focusNodeSet === null
        || (focusNodeSet.has(e.source) && focusNodeSet.has(e.target));
      edgeData[(i * 4 + 3) * 4 + 3] = focused ? 1 : blendedDimmed;
    });
    edgeTex.needsUpdate = true;
  }

  return { update, setFlowPaused, setPointSizeScale, setVisibility, updateFocus };
}
