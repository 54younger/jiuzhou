import * as THREE from 'three';

// Ring brightness levels
const RING_BRIGHTNESS = { core: 1.0, middle: 0.7, outer: 0.45, ambient: 0.15 };
// Base warm-white color
const BASE_COLOR = new THREE.Color(0xfff5e8);

// Race colors (used when race highlight is active)
export const RACE_COLORS = {
  '蛮族': new THREE.Color(0xff6b35),
  '华族': new THREE.Color(0x4fc3f7),
  '羽族': new THREE.Color(0xa5d6a7),
  '人族': new THREE.Color(0xfff176),
  '魅族': new THREE.Color(0xce93d8),
  '龙族': new THREE.Color(0xff8a65),
  '河络': new THREE.Color(0x80cbc4),
  '鲛族': new THREE.Color(0x90caf9),
};

function nodeSize(degree) {
  return 0.8 + Math.sqrt(degree) * 0.35;
}

export function buildNodeMeshes(nodes, scene) {
  const persons = nodes.filter(n => n.type === 'Person');
  const events = nodes.filter(n => n.type === 'Event');

  const sphereGeo = new THREE.SphereGeometry(1, 8, 6);
  const octaGeo = new THREE.OctahedronGeometry(1);

  const personMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.3,
    metalness: 0.1,
    emissive: new THREE.Color(0xfff5e8),
    emissiveIntensity: 0.3,
  });
  const eventMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.3,
    metalness: 0.1,
    emissive: new THREE.Color(0xfff5e8),
    emissiveIntensity: 0.3,
  });

  const personMesh = new THREE.InstancedMesh(sphereGeo, personMat, persons.length);
  personMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);

  const eventMesh = new THREE.InstancedMesh(octaGeo, eventMat, events.length);
  eventMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);

  const dummy = new THREE.Object3D();
  const instanceColorP = new Float32Array(persons.length * 3);
  const instanceColorE = new Float32Array(events.length * 3);
  const nodeIdToInstance = new Map();
  const nodeDataMap = new Map();

  persons.forEach((n, i) => {
    const s = nodeSize(n.degree);
    dummy.position.set(n.x, n.y, n.z);
    dummy.scale.setScalar(s);
    dummy.updateMatrix();
    personMesh.setMatrixAt(i, dummy.matrix);
    const brightness = RING_BRIGHTNESS[n.ring] || 0.15;
    const c = BASE_COLOR.clone().multiplyScalar(brightness);
    instanceColorP[i * 3] = c.r;
    instanceColorP[i * 3 + 1] = c.g;
    instanceColorP[i * 3 + 2] = c.b;
    nodeIdToInstance.set(n.id, { mesh: personMesh, index: i, type: 'person' });
    nodeDataMap.set(n.id, n);
  });
  personMesh.instanceColor = new THREE.InstancedBufferAttribute(instanceColorP, 3);
  personMesh.instanceMatrix.needsUpdate = true;

  events.forEach((n, i) => {
    const s = nodeSize(n.degree);
    dummy.position.set(n.x, n.y, n.z);
    dummy.scale.setScalar(s);
    dummy.updateMatrix();
    eventMesh.setMatrixAt(i, dummy.matrix);
    const brightness = RING_BRIGHTNESS[n.ring] || 0.15;
    const c = BASE_COLOR.clone().multiplyScalar(brightness);
    instanceColorE[i * 3] = c.r;
    instanceColorE[i * 3 + 1] = c.g;
    instanceColorE[i * 3 + 2] = c.b;
    nodeIdToInstance.set(n.id, { mesh: eventMesh, index: i, type: 'event' });
    nodeDataMap.set(n.id, n);
  });
  eventMesh.instanceColor = new THREE.InstancedBufferAttribute(instanceColorE, 3);
  eventMesh.instanceMatrix.needsUpdate = true;

  scene.add(personMesh);
  scene.add(eventMesh);

  return { personMesh, eventMesh, nodeIdToInstance, nodeDataMap, persons, events };
}
