import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  SCENE_BG_COLOR, FOG_DENSITY, TONE_MAPPING_EXPOSURE,
  BLOOM_STRENGTH, BLOOM_RADIUS, BLOOM_THRESHOLD,
  CAMERA_FOV, CAMERA_MIN_DIST, CAMERA_MAX_DIST,
} from './constants.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';

// Three-layer parallax star field: far dust / mid stars / near bright stars
function buildStarField(scene) {
  const layers = [
    { count: 3000, minR: 500, maxR: 800, size: 0.35, opacity: 0.40 },
    { count: 1500, minR: 300, maxR: 600, size: 0.80, opacity: 0.60 },
    { count:  200, minR: 200, maxR: 450, size: 1.40, opacity: 0.75 },
  ];
  return layers.map(l => {
    const pos = new Float32Array(l.count * 3);
    for (let i = 0; i < l.count; i++) {
      const r     = l.minR + Math.random() * (l.maxR - l.minR);
      const theta = Math.random() * Math.PI * 2;
      const phi   = Math.acos(2 * Math.random() - 1);
      pos[i * 3]     = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({
      color: 0xffffff, size: l.size, sizeAttenuation: true,
      transparent: true, opacity: l.opacity, depthWrite: false,
    });
    scene.add(new THREE.Points(geo, mat));
    return { mat, baseOpacity: l.opacity };
  });
}

export function createScene(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = TONE_MAPPING_EXPOSURE;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(SCENE_BG_COLOR);
  scene.fog = new THREE.FogExp2(SCENE_BG_COLOR, FOG_DENSITY);

  const starGroups = buildStarField(scene);

  const camera = new THREE.PerspectiveCamera(CAMERA_FOV, window.innerWidth / window.innerHeight, 0.5, 2000);
  camera.position.set(0, 60, 200);
  camera.lookAt(0, 0, 0);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = CAMERA_MIN_DIST;
  controls.maxDistance = CAMERA_MAX_DIST;
  controls.rotateSpeed = 0.6;
  controls.zoomSpeed = 0.8;

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));

  const bloomPass = new UnrealBloomPass(
    new THREE.Vector2(window.innerWidth, window.innerHeight),
    BLOOM_STRENGTH,
    BLOOM_RADIUS,
    BLOOM_THRESHOLD
  );
  composer.addPass(bloomPass);

  function onResize() {
    const w = window.innerWidth, h = window.innerHeight;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
    composer.setSize(w, h);
    bloomPass.resolution.set(w, h);
  }
  window.addEventListener('resize', onResize);

  return { scene, camera, controls, renderer, composer, starGroups };
}
