import * as THREE from 'three';
import { TEX_W, createNodeParticleMaterial } from './gfx/dual-shader.js';
import {
  SPREAD, NODE_RADIUS_COEFF, PERSON_RADIUS_MULT, NODE_PARTICLE_DENSITY, NODE_PROXY_SCALE,
  COLOR_PERSON, COLOR_EVENT,
  EVENT_BRIGHTNESS_MULT as _EVENT_MULT, RING_BRIGHTNESS as _RING_BRT,
} from './constants.js';

export { EVENT_BRIGHTNESS_MULT } from './constants.js';
export const RING_BRIGHTNESS = _RING_BRT;
export const PERSON_COLOR = new THREE.Color(COLOR_PERSON);
export const EVENT_COLOR  = new THREE.Color(COLOR_EVENT);

export const RACE_COLORS = {
  '蛮族': new THREE.Color(0xe8733a),
  '华族': new THREE.Color(0x7eb5e0),
  '羽族': new THREE.Color(0x89c98b),
  '人族': new THREE.Color(0xe8d06b),
  '魅族': new THREE.Color(0xb88fd4),
  '龙族': new THREE.Color(0xd47a5a),
  '河络': new THREE.Color(0x6dbdb5),
  '鲛族': new THREE.Color(0x7fb3d4),
};

function particleCount(degree, isPerson) {
  const r = nodeRadius(degree, isPerson);
  return Math.max(300, Math.min(20000, Math.round(NODE_PARTICLE_DENSITY * r * r)));
}

function nodeRadius(degree, isPerson) {
  const baseRadius = 1 + Math.sqrt(degree) * NODE_RADIUS_COEFF;
  return isPerson ? baseRadius * PERSON_RADIUS_MULT : baseRadius;
}

function randomDir() {
  let x, y, z, len;
  do {
    x = Math.random() * 2 - 1;
    y = Math.random() * 2 - 1;
    z = Math.random() * 2 - 1;
    len = x * x + y * y + z * z;
  } while (len > 1 || len < 1e-10);
  const inv = 1 / Math.sqrt(len);
  return [x * inv, y * inv, z * inv];
}

function randomL1Dir() {
  const [x, y, z] = randomDir();
  const l1 = Math.abs(x) + Math.abs(y) + Math.abs(z) || 1;
  return [x / l1, y / l1, z / l1];
}

// Map rgb luminance to particle alpha
function colorToAlpha(r, g, b) {
  const lum = 0.299 * r + 0.587 * g + 0.114 * b;
  return lum < 0.15 ? Math.max(0.04, lum * 0.5) : Math.min(0.92, lum * 1.15);
}

export function buildNodeMeshes(nodes, scene) {
  const persons = nodes.filter(n => n.type === 'Person');
  const events  = nodes.filter(n => n.type === 'Event');

  const nodeGlobalIndex = new Map();
  nodes.forEach((n, i) => nodeGlobalIndex.set(n.id, i));

  // DataTextures: TEX_W × 1, RGBA float
  const centerData   = new Float32Array(TEX_W * 4);
  const stateData    = new Float32Array(TEX_W * 4);
  const regatherData = new Float32Array(TEX_W * 4);

  nodes.forEach((n, i) => {
    const cx = n.x * SPREAD, cy = n.y * SPREAD, cz = n.z * SPREAD;
    centerData[i * 4]     = cx;
    centerData[i * 4 + 1] = cy;
    centerData[i * 4 + 2] = cz;
    centerData[i * 4 + 3] = 1;

    // Default regather waypoint = own center (overwritten by setRegatherWaypoints)
    regatherData[i * 4]     = cx;
    regatherData[i * 4 + 1] = cy;
    regatherData[i * 4 + 2] = cz;
    regatherData[i * 4 + 3] = 1;

    const base = n.type === 'Person' ? PERSON_COLOR : EVENT_COLOR;
    let brt    = _RING_BRT[n.ring] || _RING_BRT.ambient;
    if (n.type !== 'Person') brt *= _EVENT_MULT;
    const c    = base.clone().multiplyScalar(brt);
    stateData[i * 4]     = c.r;
    stateData[i * 4 + 1] = c.g;
    stateData[i * 4 + 2] = c.b;
    stateData[i * 4 + 3] = colorToAlpha(c.r, c.g, c.b);
  });

  function makeTex(data) {
    const t = new THREE.DataTexture(data, TEX_W, 1, THREE.RGBAFormat, THREE.FloatType);
    t.minFilter = t.magFilter = THREE.NearestFilter;
    t.needsUpdate = true;
    return t;
  }
  const centerTex   = makeTex(centerData);
  const stateTex    = makeTex(stateData);
  const regatherTex = makeTex(regatherData);

  // Build particle geometry
  let totalParticles = 0;
  nodes.forEach(n => (totalParticles += particleCount(n.degree || 0, n.type === 'Person')));

  const aOffset    = new Float32Array(totalParticles * 3);
  const aNodeIdx   = new Float32Array(totalParticles);
  const aBrownSeed = new Float32Array(totalParticles);
  const posBuf     = new Float32Array(totalParticles * 3); // dummy, required by THREE

  let pOff = 0;
  nodes.forEach((n, ni) => {
    const isPerson = n.type === 'Person';
    const count  = particleCount(n.degree || 0, isPerson);
    const radius = nodeRadius(n.degree || 0, isPerson);
    const isOcta = n.type !== 'Person';
    for (let i = 0; i < count; i++) {
      const [dx, dy, dz] = isOcta ? randomL1Dir() : randomDir();
      const r = radius * Math.pow(Math.random(), 1);
      aOffset[pOff * 3]     = dx * r;
      aOffset[pOff * 3 + 1] = dy * r;
      aOffset[pOff * 3 + 2] = dz * r;
      aNodeIdx[pOff]         = ni;
      aBrownSeed[pOff]       = Math.random();
      pOff++;
    }
  });

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position',   new THREE.BufferAttribute(posBuf,     3));
  geo.setAttribute('aOffset',    new THREE.BufferAttribute(aOffset,    3));
  geo.setAttribute('aNodeIdx',   new THREE.BufferAttribute(aNodeIdx,   1));
  geo.setAttribute('aBrownSeed', new THREE.BufferAttribute(aBrownSeed, 1));

  const particleMat    = createNodeParticleMaterial(centerTex, stateTex, regatherTex);
  const particlePoints = new THREE.Points(geo, particleMat);
  particlePoints.frustumCulled = false;
  scene.add(particlePoints);

  // Invisible proxy InstancedMesh for raycasting (visible=false but still raycastable)
  const proxyGeo        = new THREE.SphereGeometry(1.0, 5, 3);
  const proxyMat        = new THREE.MeshBasicMaterial({ visible: false });
  const proxyPersonMesh = new THREE.InstancedMesh(proxyGeo, proxyMat, persons.length);
  const proxyEventMesh  = new THREE.InstancedMesh(proxyGeo, proxyMat, events.length);

  const dummy = new THREE.Object3D();
  persons.forEach((n, i) => {
    dummy.position.set(n.x * SPREAD, n.y * SPREAD, n.z * SPREAD);
    dummy.scale.setScalar(nodeRadius(n.degree || 0, true) * NODE_PROXY_SCALE);
    dummy.updateMatrix();
    proxyPersonMesh.setMatrixAt(i, dummy.matrix);
  });
  events.forEach((n, i) => {
    dummy.position.set(n.x * SPREAD, n.y * SPREAD, n.z * SPREAD);
    dummy.scale.setScalar(nodeRadius(n.degree || 0, false) * NODE_PROXY_SCALE);
    dummy.updateMatrix();
    proxyEventMesh.setMatrixAt(i, dummy.matrix);
  });
  proxyPersonMesh.instanceMatrix.needsUpdate = true;
  proxyEventMesh.instanceMatrix.needsUpdate  = true;
  scene.add(proxyPersonMesh);
  scene.add(proxyEventMesh);

  const nodeIdToInstance = new Map();
  const nodeDataMap      = new Map();
  persons.forEach((n, i) => {
    nodeIdToInstance.set(n.id, { index: nodeGlobalIndex.get(n.id), type: 'person', proxyIndex: i });
    nodeDataMap.set(n.id, n);
  });
  events.forEach((n, i) => {
    nodeIdToInstance.set(n.id, { index: nodeGlobalIndex.get(n.id), type: 'event', proxyIndex: i });
    nodeDataMap.set(n.id, n);
  });

  function setNodeColor(id, r, g, b) {
    const inst = nodeIdToInstance.get(id);
    if (!inst) return;
    const i = inst.index;
    stateData[i * 4]     = r;
    stateData[i * 4 + 1] = g;
    stateData[i * 4 + 2] = b;
    stateData[i * 4 + 3] = colorToAlpha(r, g, b);
  }

  function flushColors() {
    stateTex.needsUpdate = true;
  }

  function updateNodeScale(multiplier) {
    particleMat.uniforms.uPointSizeScale.value = multiplier;
  }

  // Set bezier waypoints for regather animation (call after edge data is available)
  function setRegatherWaypoints(edges) {
    const strongCats  = new Set(['skeleton', 'emotion']);
    const neighborOf  = new Map();
    edges.forEach(e => {
      if (!strongCats.has(e.category)) return;
      if (!neighborOf.has(e.source)) neighborOf.set(e.source, e.target);
      if (!neighborOf.has(e.target)) neighborOf.set(e.target, e.source);
    });
    nodes.forEach((n, i) => {
      const nb = nodeDataMap.get(neighborOf.get(n.id));
      if (nb) {
        regatherData[i * 4]     = nb.x * SPREAD;
        regatherData[i * 4 + 1] = nb.y * SPREAD;
        regatherData[i * 4 + 2] = nb.z * SPREAD;
      }
    });
    regatherTex.needsUpdate = true;
  }

  return {
    proxyPersonMesh, proxyEventMesh,
    particlePoints, particleMat,
    nodeIdToInstance, nodeDataMap,
    persons, events,
    centerTex, stateTex, stateData,
    setNodeColor, flushColors, updateNodeScale,
    setRegatherWaypoints,
  };
}
