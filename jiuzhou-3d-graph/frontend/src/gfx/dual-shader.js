import * as THREE from 'three';
import {
  NODE_POINT_SIZE_BASE, EDGE_PARTICLE_POINT_BASE,
  NODE_BROWNIAN_AMP, EDGE_BROWNIAN_AMP, EDGE_RADIAL_MAX, EDGE_PARTICLE_ALPHA,
} from '../constants.js';

// DataTexture width for per-node state (must be >= max node count, power of 2)
export const TEX_W = 1024;

// Shared vertex shader for node particles.
// Reads node center + color state from DataTextures, supports dispersion animation.
export const DUAL_VERT = /* glsl */`
uniform sampler2D centerTex;    // RGBA float: xyz center per node
uniform sampler2D stateTex;     // RGBA float: rgb color, a alpha
uniform sampler2D regatherTex;  // RGBA float: xyz bezier waypoint per node
uniform float uTime;
uniform float uPointSizeScale;
uniform float uDispersion;
uniform float uRegather;
uniform float uAnimMode;        // 0=normal, 1=dispersing, 2=regathering

attribute vec3  aOffset;
attribute float aNodeIdx;
attribute float aBrownSeed;

varying vec3  vColor;
varying float vAlpha;

vec3 bezier2(vec3 p0, vec3 p1, vec3 p2, float t) {
  float t1 = 1.0 - t;
  return t1*t1*p0 + 2.0*t1*t*p1 + t*t*p2;
}

void main() {
  float u = (aNodeIdx + 0.5) / 1024.0;
  vec3  center = texture2D(centerTex, vec2(u, 0.5)).rgb;
  vec4  state  = texture2D(stateTex,  vec2(u, 0.5));
  vColor = state.rgb;
  vAlpha = state.a;

  vec3 brown = vec3(
    sin(uTime * 0.43 + aBrownSeed * 6.28) * ${NODE_BROWNIAN_AMP},
    cos(uTime * 0.37 + aBrownSeed * 4.19) * ${NODE_BROWNIAN_AMP},
    sin(uTime * 0.31 + aBrownSeed * 2.71) * ${NODE_BROWNIAN_AMP}
  );

  vec3 outDir = normalize(aOffset + vec3(
    aBrownSeed * 0.50,
    aBrownSeed * 0.31 - 0.15,
    aBrownSeed * 0.70 - 0.35
  ));

  vec3 pos;
  if (uAnimMode > 0.5 && uAnimMode < 1.5) {
    // dispersing
    pos = center + aOffset + outDir * uDispersion * 80.0 + brown;
    vAlpha *= max(0.0, 1.0 - uDispersion * uDispersion);
  } else if (uAnimMode > 1.5) {
    // regathering
    vec3 scattered = center + outDir * 80.0;
    vec3 waypoint  = texture2D(regatherTex, vec2(u, 0.5)).rgb;
    vec3 home      = center + aOffset + brown;
    pos = bezier2(scattered, waypoint, home, uRegather);
    vAlpha *= uRegather * uRegather;
  } else {
    pos = center + aOffset + brown;
  }

  vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
  gl_Position = projectionMatrix * mvPos;
  float dist = -mvPos.z;
  gl_PointSize = clamp(uPointSizeScale * ${NODE_POINT_SIZE_BASE}.0 / max(dist, 1.0), 0.8, 14.0);
}
`;

export const DUAL_FRAG = /* glsl */`
precision mediump float;
varying vec3  vColor;
varying float vAlpha;

void main() {
  vec2  uv = gl_PointCoord - 0.5;
  float r  = length(uv);
  if (r > 0.5) discard;
  float core  = 1.0 - smoothstep(0.0, 0.20, r);
  float glow  = exp(-r * r * 10.0);
  float shape = core * 0.085 + glow * 0.065;
  gl_FragColor = vec4(vColor * (0.3 + core * 0.3), shape * vAlpha);
}
`;

// Edge static vertex shader: particles pre-distributed along bezier as a tube cloud.
export const EDGE_FLOW_VERT = /* glsl */`
uniform sampler2D edgeTex;
uniform float uTime;
uniform float uPointSizeScale;
uniform float uFlowPaused;
uniform float uEdgeVisibility;

attribute float aEdgeIdx;
attribute float aEdgeT;      // pre-assigned position along bezier (0-1)
attribute float aBrownSeed;

varying vec3  vColor;
varying float vAlpha;

vec3 bezier2(vec3 p0, vec3 p1, vec3 p2, float t) {
  float t1 = 1.0 - t;
  return t1*t1*p0 + 2.0*t1*t*p1 + t*t*p2;
}

void main() {
  if (uFlowPaused > 0.5) {
    gl_Position  = vec4(99999.0, 0.0, 0.0, 1.0);
    gl_PointSize = 0.0;
    vColor = vec3(0.0);
    vAlpha = 0.0;
    return;
  }

  float base = aEdgeIdx * 4.0;
  vec4 e0 = texture2D(edgeTex, vec2((base + 0.5) / 1024.0, 0.5));
  vec4 e1 = texture2D(edgeTex, vec2((base + 1.5) / 1024.0, 0.5));
  vec4 e2 = texture2D(edgeTex, vec2((base + 2.5) / 1024.0, 0.5));
  vec4 e3 = texture2D(edgeTex, vec2((base + 3.5) / 1024.0, 0.5));

  vColor = e3.rgb;
  vAlpha = ${EDGE_PARTICLE_ALPHA} * uEdgeVisibility * e3.a;

  vec3 pos = bezier2(e0.rgb, e1.rgb, e2.rgb, aEdgeT);

  // Center-heavy radial spread perpendicular to bezier tangent
  vec3 tangent = normalize(2.0 * (1.0 - aEdgeT) * (e1.rgb - e0.rgb) + 2.0 * aEdgeT * (e2.rgb - e1.rgb));
  vec3 anyUp   = abs(tangent.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
  vec3 side    = normalize(cross(tangent, anyUp));
  vec3 perp    = cross(side, tangent);
  float radAngle = aBrownSeed * 6.2832;
  float radFrac  = fract(sin(aBrownSeed * 43758.5453));
  float radR     = radFrac * radFrac * ${EDGE_RADIAL_MAX};
  pos += (cos(radAngle) * side + sin(radAngle) * perp) * radR;

  // Subtle Brownian shimmer
  pos += vec3(
    sin(uTime * 0.43 + aBrownSeed * 6.28) * ${EDGE_BROWNIAN_AMP},
    cos(uTime * 0.37 + aBrownSeed * 4.19) * ${EDGE_BROWNIAN_AMP},
    sin(uTime * 0.31 + aBrownSeed * 2.71) * ${EDGE_BROWNIAN_AMP}
  );

  vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
  gl_Position = projectionMatrix * mvPos;
  float dist = -mvPos.z;
  gl_PointSize = clamp(uPointSizeScale * ${EDGE_PARTICLE_POINT_BASE}.0 / max(dist, 1.0), 0.5, 8.0);
}
`;

export const EDGE_FLOW_FRAG = DUAL_FRAG;

export function createNodeParticleMaterial(centerTex, stateTex, regatherTex) {
  return new THREE.ShaderMaterial({
    vertexShader:   DUAL_VERT,
    fragmentShader: DUAL_FRAG,
    uniforms: {
      centerTex:      { value: centerTex },
      stateTex:       { value: stateTex },
      regatherTex:    { value: regatherTex },
      uTime:          { value: 0 },
      uPointSizeScale:{ value: 1.0 },
      uDispersion:    { value: 0 },
      uRegather:      { value: 0 },
      uAnimMode:      { value: 0 },
    },
    transparent: true,
    depthWrite:  false,
    blending:    THREE.AdditiveBlending,
  });
}

export function createEdgeFlowMaterial(edgeTex) {
  return new THREE.ShaderMaterial({
    vertexShader:   EDGE_FLOW_VERT,
    fragmentShader: EDGE_FLOW_FRAG,
    uniforms: {
      edgeTex:        { value: edgeTex },
      uTime:          { value: 0 },
      uPointSizeScale:{ value: 1.0 },
      uFlowPaused:    { value: 0 },
      uEdgeVisibility:{ value: 1.0 },
    },
    transparent: true,
    depthWrite:  false,
    blending:    THREE.AdditiveBlending,
  });
}
