import * as THREE from 'three';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';

import {
  SPREAD, EDGE_WIDTHS, EDGE_OPACITY,
  COLOR_EDGE_SKELETON, COLOR_EDGE_WEAK, COLOR_EDGE_DIM,
  COLOR_EDGE_ALLY, COLOR_EDGE_HOSTILE, COLOR_EDGE_WARM,
} from './constants.js';

const DEFAULT_WIDTHS = EDGE_WIDTHS;
const BASE_OPACITY   = EDGE_OPACITY;

const SEGMENTS     = 12;
const SEG_PER_EDGE = SEGMENTS - 1;

const FOCUS_COLOR = {
  skeleton: new THREE.Color(COLOR_EDGE_SKELETON),
  weak:     new THREE.Color(COLOR_EDGE_WEAK),
};

const DIM_EDGE_COLOR = new THREE.Color(COLOR_EDGE_DIM);

const EMOTION_COLORS = {
  ally:    new THREE.Color(COLOR_EDGE_ALLY),
  hostile: new THREE.Color(COLOR_EDGE_HOSTILE),
  warm:    new THREE.Color(COLOR_EDGE_WARM),
};

const ALLY_RELS    = new Set(['盟友', '效忠', '朋友/知己', '战友', '同僚', '同僚/同事']);
const HOSTILE_RELS = new Set(['敌对', '敌视', '对手', '弑兄夺位', '搏杀', '情敌']);

function getEmotionColor(relation) {
  if (ALLY_RELS.has(relation))    return EMOTION_COLORS.ally;
  if (HOSTILE_RELS.has(relation)) return EMOTION_COLORS.hostile;
  return EMOTION_COLORS.warm;
}

function buildCurvePoints(p1, p2, segments = SEGMENTS) {
  const mid     = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);
  const outward = mid.clone().normalize().multiplyScalar(mid.length() * 0.15);
  mid.add(outward);
  return new THREE.QuadraticBezierCurve3(p1, mid, p2).getPoints(segments);
}

// Write one segment's colors into the flat array (start rgb + end rgb = 6 values)
function writeSegColor(arr, offset, c) {
  arr[offset]     = c.r; arr[offset + 1] = c.g; arr[offset + 2] = c.b;
  arr[offset + 3] = c.r; arr[offset + 4] = c.g; arr[offset + 5] = c.b;
}

export function buildEdgeMeshes(nodes, edges, scene) {
  const nodePos = new Map();
  nodes.forEach(n => nodePos.set(n.id, new THREE.Vector3(n.x * SPREAD, n.y * SPREAD, n.z * SPREAD)));

  // Group raw edges by category, keeping source/target for focus queries
  const catEdges = { weak: [] };
  edges.forEach(e => {
    const p1 = nodePos.get(e.source), p2 = nodePos.get(e.target);
    if (!p1 || !p2) return;
    if ((e.category || 'weak') === 'weak') {
      catEdges.weak.push({ pts: buildCurvePoints(p1, p2),
                           relation: e.relation,
                           source: e.source, target: e.target });
    }
  });

  const meshes    = {};
  const materials = {};
  // Per-category: the mutable color buffer + per-edge metadata
  const catData   = {};
  const res = new THREE.Vector2(window.innerWidth, window.innerHeight);

  Object.entries(catEdges).forEach(([cat, edgeList]) => {
    if (!edgeList.length) return;

    const numSegs  = edgeList.length * SEG_PER_EDGE;
    const posArr   = new Float32Array(numSegs * 6);
    const colorArr = new Float32Array(numSegs * 6);
    const edgeMeta = [];   // { source, target, baseColor, colorOffset }
    const isEmotion = cat === 'emotion';
    let posOff = 0;

    edgeList.forEach((e, ei) => {
      const baseColor   = isEmotion ? getEmotionColor(e.relation) : FOCUS_COLOR[cat];
      const colorOffset = ei * SEG_PER_EDGE * 6;
      edgeMeta.push({ source: e.source, target: e.target, baseColor, colorOffset });

      for (let i = 0; i < SEG_PER_EDGE; i++) {
        const a = e.pts[i], b = e.pts[i + 1];
        posArr[posOff++] = a.x; posArr[posOff++] = a.y; posArr[posOff++] = a.z;
        posArr[posOff++] = b.x; posArr[posOff++] = b.y; posArr[posOff++] = b.z;
        writeSegColor(colorArr, colorOffset + i * 6, baseColor);
      }
    });

    const geo = new LineSegmentsGeometry();
    geo.setPositions(posArr);
    geo.setColors(colorArr, THREE.DynamicDrawUsage);

    // Keep reference to the underlying interleaved buffer for incremental updates
    const colorBuf = geo.attributes.instanceColorStart.data;
    catData[cat]   = { colorArr, colorBuf, edgeMeta };

    const mat  = new LineMaterial({
      linewidth:    DEFAULT_WIDTHS[cat],
      opacity:      BASE_OPACITY[cat],
      transparent:  true,
      depthWrite:   false,
      resolution:   res,
      vertexColors: true,
    });
    const line = new LineSegments2(geo, mat);
    line.renderOrder = -1;
    scene.add(line);
    meshes[cat]    = line;
    materials[cat] = mat;
  });

  function updateEdgeWidth(multiplier) {
    Object.entries(materials).forEach(([cat, mat]) => {
      mat.linewidth = DEFAULT_WIDTHS[cat] * multiplier;
    });
  }

  function onResize(w, h) { res.set(w, h); }

  /**
   * Re-colour all edges based on focus state.
   *
   * focusNodeSet — Set of node IDs that are currently "in focus".
   *   null  → no filter active; all edges use their base colours.
   *   Set   → edges whose BOTH endpoints are in the set get base colour;
   *            all other edges get DIM_EDGE_COLOR.
   *
   * toggles — { showSkeleton, showEmotion, showWeak }
   */
  function updateEdgeColors(
    focusNodeSet,
    { showSkeleton = true, showEmotion = true, showWeak = true, focusBlend = 1 } = {}
  ) {
    const clampedBlend = Math.max(0, Math.min(1, focusBlend));
    const catVisible = { skeleton: showSkeleton, emotion: showEmotion, weak: showWeak };
    const tempColor = new THREE.Color();

    Object.entries(catData).forEach(([cat, { colorArr, colorBuf, edgeMeta }]) => {
      if (meshes[cat]) meshes[cat].visible = catVisible[cat];
      if (!catVisible[cat]) return;

      edgeMeta.forEach(({ source, target, baseColor, colorOffset }) => {
        const focused = focusNodeSet === null
          || (focusNodeSet.has(source) && focusNodeSet.has(target));
        const color = focused
          ? baseColor
          : tempColor.copy(baseColor).lerp(DIM_EDGE_COLOR, clampedBlend);
        for (let i = 0; i < SEG_PER_EDGE; i++) {
          writeSegColor(colorArr, colorOffset + i * 6, color);
        }
      });

      colorBuf.needsUpdate = true;
    });
  }

  return { meshes, updateEdgeWidth, onResize, updateEdgeColors };
}
