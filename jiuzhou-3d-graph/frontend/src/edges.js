import * as THREE from 'three';

const CATEGORY_STYLES = {
  skeleton: { color: 0xffffff, opacity: 0.9 },
  emotion:  { color: 0x4fc3f7, opacity: 0.65 },
  weak:     { color: 0x888899, opacity: 0.18 },
};

const EMOTION_COLORS = {
  ally:    new THREE.Color(0x4fc3f7),
  hostile: new THREE.Color(0xff5252),
  warm:    new THREE.Color(0xf48fb1),
};

const ALLY_RELS = new Set(['盟友', '效忠', '朋友/知己', '战友', '同僚', '同僚/同事']);
const HOSTILE_RELS = new Set(['敌对', '敌视', '对手', '弑兄夺位', '搏杀', '情敌']);

function getEmotionColor(relation) {
  if (ALLY_RELS.has(relation)) return EMOTION_COLORS.ally;
  if (HOSTILE_RELS.has(relation)) return EMOTION_COLORS.hostile;
  return EMOTION_COLORS.warm;
}

function buildCurvePoints(p1, p2, segments = 12) {
  const mid = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);
  const outward = mid.clone().normalize().multiplyScalar(mid.length() * 0.15);
  mid.add(outward);
  const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
  return curve.getPoints(segments);
}

export function buildEdgeMeshes(nodes, edges, scene) {
  const nodePos = new Map();
  nodes.forEach(n => nodePos.set(n.id, new THREE.Vector3(n.x, n.y, n.z)));

  const groups = { skeleton: [], emotion: [], weak: [] };

  edges.forEach(e => {
    const p1 = nodePos.get(e.source);
    const p2 = nodePos.get(e.target);
    if (!p1 || !p2) return;
    const cat = e.category || 'weak';
    const pts = buildCurvePoints(p1, p2);
    groups[cat].push({ pts, relation: e.relation, source: e.source, target: e.target });
  });

  const meshes = {};

  Object.entries(groups).forEach(([cat, edgeList]) => {
    if (edgeList.length === 0) return;

    const style = CATEGORY_STYLES[cat];
    const positions = [];
    const colors = [];

    edgeList.forEach(({ pts, relation }) => {
      const ec = cat === 'emotion' ? getEmotionColor(relation) : null;
      for (let i = 0; i < pts.length - 1; i++) {
        positions.push(pts[i].x, pts[i].y, pts[i].z);
        positions.push(pts[i + 1].x, pts[i + 1].y, pts[i + 1].z);
        if (ec) {
          colors.push(ec.r, ec.g, ec.b);
          colors.push(ec.r, ec.g, ec.b);
        }
      }
    });

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));

    const mat = new THREE.LineBasicMaterial({
      color: style.color,
      opacity: style.opacity,
      transparent: true,
      depthWrite: false,
    });

    if (cat === 'emotion' && colors.length > 0) {
      geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
      mat.vertexColors = true;
    }

    const line = new THREE.LineSegments(geo, mat);
    line.renderOrder = -1;
    scene.add(line);
    meshes[cat] = line;
  });

  return { meshes, groups };
}

export function updateEdgeVisibility(meshes, state) {
  const { showWeak, showSkeleton, showEmotion } = state;
  if (meshes.weak) meshes.weak.visible = showWeak;
  if (meshes.skeleton) meshes.skeleton.visible = showSkeleton;
  if (meshes.emotion) meshes.emotion.visible = showEmotion;
}
