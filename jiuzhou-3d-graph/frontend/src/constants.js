// ─── 全局视觉参数 ──────────────────────────────────────────────────────────
// 修改这里即可统一调整所有视觉效果，无需改其他文件

// ── 布局 ──────────────────────────────────────────────────────────────────
export const SPREAD = 3.5;          // 节点坐标倍率，越大节点间距越大

// ── 节点几何 ──────────────────────────────────────────────────────────────
export const NODE_RADIUS_COEFF     = 1;     // 节点半径 = 1 + sqrt(degree) * COEFF
export const PERSON_RADIUS_MULT    = 1.3;   // 人物节点半径倍率（仅 Person 生效）
export const NODE_PARTICLE_DENSITY = 600;  // 粒子数 ∝ DENSITY × r²，越大越亮/越慢
export const NODE_PROXY_SCALE      = 1.5;  // raycast 代理球半径 = nodeRadius × SCALE
export const NODE_POINT_SIZE_BASE  = 500;  // 节点粒子渲染大小基数
export const NODE_BROWNIAN_AMP     = 0.1; // 节点粒子布朗运动幅度

// ── 节点颜色 ──────────────────────────────────────────────────────────────
export const COLOR_PERSON          = 0xe8b46b;  // 人物节点颜色（琥珀金）
export const COLOR_EVENT           = 0xbcd7e8;  // 事件节点颜色（月白）
export const EVENT_BRIGHTNESS_MULT = 0.4;       // 事件节点亮度倍率（0=不可见，1=等亮）
export const RING_BRIGHTNESS = {
  core:    0.82,
  middle:  0.60,
  outer:   0.38,
  ambient: 0.12,
};

// ── 边（线条）────────────────────────────────────────────────────────────
export const EDGE_WIDTHS  = { skeleton: 4.2, emotion: 3.6, weak: 1.4 };
export const EDGE_OPACITY = { skeleton: 0.75, emotion: 0.70, weak: 0.22 };

// ── 边颜色 ────────────────────────────────────────────────────────────────
export const COLOR_EDGE_SKELETON = 0xbcd7e8;  // 骨架边（月白）
export const COLOR_EDGE_WEAK     = 0x4a5870;  // 弱边聚焦色（烟青）
export const COLOR_EDGE_DIM      = 0x0d0f18;  // 失焦边（近黑）
export const COLOR_EDGE_ALLY     = 0x7ec8a3;  // 情感-盟友（翠青）
export const COLOR_EDGE_HOSTILE  = 0xc44a3d;  // 情感-敌对（朱砂）
export const COLOR_EDGE_WARM     = 0xbcd7e8;  // 情感-其他（月白）

// ── 边（粒子云）──────────────────────────────────────────────────────────
export const EDGE_PARTICLE_POINT_BASE = 1000;   // 边粒子渲染大小基数
export const EDGE_PARTICLE_ALPHA      = 0.5;  // 边粒子透明度（越大越亮）
export const EDGE_BROWNIAN_AMP        = 0.1;  // 边粒子布朗运动幅度
export const EDGE_RADIAL_MAX          = 1.5;   // 边粒子最大径向扩散距离

// ── 场景 ──────────────────────────────────────────────────────────────────
export const SCENE_BG_COLOR        = 0x08101c;  // 背景色（靛青深空）
export const FOG_DENSITY           = 0.002;     // 指数雾浓度，越大遮挡越早
export const TONE_MAPPING_EXPOSURE = 1.1;       // 色调映射曝光

// ── Bloom 后处理 ──────────────────────────────────────────────────────────
export const BLOOM_STRENGTH  = 1.2;   // 发光强度
export const BLOOM_RADIUS    = 0.55;  // 发光扩散半径
export const BLOOM_THRESHOLD = 0.35;  // 发光阈值（越低更多物体发光）

// ── 摄像机 ────────────────────────────────────────────────────────────────
export const CAMERA_FOV      = 60;
export const CAMERA_MIN_DIST = 20;    // OrbitControls 最小缩放距离
export const CAMERA_MAX_DIST = 800;
export const FLY_STOP_DIST   = 25;    // flyToNode 停靠距离（略大于 CAMERA_MIN_DIST）
export const FLY_DURATION    = 1200;  // flyToNode 动画时长（ms）
