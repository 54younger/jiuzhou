# 九州世界知识图谱 3D 可视化

676 节点 · 997 边 · Three.js GPU 粒子图谱

将《九州缥缈录》等小说中的人物与事件关系，以同心星图的形式在 3D 空间中铺开。核心圈是缥缈录原著人物，向外辐射至相邻作品、外延世界与氛围层；节点用 GPU 粒子云渲染、边用粒子流 + 二段线段双层叠加，配合悬停、聚焦、种族筛选与最短路径查询，提供"漫游九州"的沉浸感。

---

## 目录

1. [快速启动](#快速启动)
2. [架构概览](#架构概览)
3. [数据管线（Backend）](#数据管线backend)
4. [渲染系统（Frontend）](#渲染系统frontend)
5. [交互系统](#交互系统)
6. [视觉系统](#视觉系统)
7. [API 参考](#api-参考)
8. [配置](#配置)
9. [项目结构](#项目结构)

---

## 快速启动

```bash
# 1. 安装依赖
cd jiuzhou-3d-graph/backend
pip install -r requirements.txt

# 2. 启动（默认 127.0.0.1:8000）
python run.py
```

打开浏览器访问 `http://127.0.0.1:8000`。后端启动时会自动预处理图谱数据（ring 分层、种族归一化、3D 力导布局），完成后将前端 `frontend/` 目录以同源静态文件托管，无需单独启动静态服务器。

> 后端依赖：FastAPI 0.115 / uvicorn 0.30 / numpy 1.26 / networkx 3.3 / python-dotenv 1.0。
> 前端依赖：Three.js 0.169（CDN 加载，无构建步骤）。

---

## 架构概览

```
                      ┌──────────────────────────────────────────┐
                      │                Browser                   │
                      │  ┌──────────────────────────────────┐    │
                      │  │  Three.js Scene                  │    │
                      │  │  • 粒子节点云 (GPU)              │    │
                      │  │  • 粒子边流 (GPU)                │    │
                      │  │  • LineSegments2 弱边/骨架边     │    │
                      │  │  • UnrealBloom 后处理            │    │
                      │  └──────────────────────────────────┘    │
                      │  ┌──────────────────────────────────┐    │
                      │  │  UI: 搜索 / 种族 / 边显示 / 密度  │    │
                      │  └──────────────────────────────────┘    │
                      └────────────────┬─────────────────────────┘
                                       │ fetch /api/*  &  GET /
                                       ▼
                      ┌──────────────────────────────────────────┐
                      │             FastAPI Backend              │
                      │  /api/graph   全量节点+边+元数据         │
                      │  /api/node/:id   单节点+一阶邻居         │
                      │  /api/path?source=&target=  最短路径     │
                      │  /api/search?q=  实时模糊搜索            │
                      │  /             StaticFiles → frontend/   │
                      └────────────────┬─────────────────────────┘
                                       │ 启动时一次性预处理
                                       ▼
                          ┌─────────────────────────┐
                          │   data/                 │
                          │  nodes.json  edges.json │
                          └─────────────────────────┘
```

**单进程同源部署**：FastAPI 既提供 JSON API（前缀 `/api`），也通过 `StaticFiles` 在根路径托管 `frontend/` 目录。前端 `config.js` 里 `apiBase = ''`，浏览器请求同源即可命中后端。

**冷启动一次性预处理**：服务器进程启动时调用 `build_graph_data()`，把原始 JSON 加工成带 `ring` / `x` / `y` / `z` / `category` 等字段的最终图谱，缓存在内存 `state.graph_cache` 中。所有 API 读 cache，不再触盘。

---

## 数据管线（Backend）

`backend/api/preprocessing.py` 是整个项目的"数据熔炉"，把粗糙的 NER 输出蒸馏成可直接渲染的几何数据。

### 1. 原始输入

`data/nodes.json`（节点）与 `data/edges.json`（边），由上游知识抽取流水线生成：

```jsonc
// nodes.json 单条
{
  "id": "七海蕊",
  "label": "七海蕊",
  "entity_type": "Person",
  "properties": {
    "来源": ["作品:缥缈录-苍云古齿"],
    "race": "羽人",
    "categories": ["羽族人物"],
    "era": "...",
    "summary": "..."
  }
}

// edges.json 单条
{ "source": "七海蕊", "target": "七海震宇", "relation": "父子" }
```

### 2. 关系归一化（`normalizers.py`）

- **种族归一**：`RACE_MAP` 把原始书写的"羽人/羽民/北陆九煵部人/帕苏尔家族成员"等映射到 8 个规范种族：`羽族 / 人族 / 蛮族 / 华族 / 魅族 / 龙族 / 河络 / 鲛族`。
- **关系分类**：`get_edge_category()` 把 90+ 种细粒度 `relation` 字段聚合到三个视觉类别：
  - `skeleton` — 血缘/师承（父子/兄弟/师徒/君臣…）
  - `emotion` — 情感/敌对（盟友/敌对/挚友/恋人/对手…）
  - `weak` — 弱关系（参与/会面/结识/BELONGS_TO…）

这三类直接决定了边的颜色和渲染管线（粒子流 vs 线段）。

### 3. Ring 分层（`compute_rings`）

把每个节点指派到四个同心圈之一，控制 3D 布局半径和视觉亮度：

| Ring | 半径 | 来源 | 亮度系数 |
|------|------|------|---------|
| `core` | 40 | 缥缈录原著人物（`来源` 含"缥缈录"） | 0.82 |
| `middle` | 80 | core 的一阶邻居 | 0.60 |
| `outer` | 150 | 连通分量 ≥ 3 的其余节点 | 0.38 |
| `ambient` | 220 | 零散的小连通分量 | 0.12 |

这是项目的视觉根本主张：**缥缈录在中心、九州世界向外辐射、孤立小品作为氛围层**。

### 4. 3D 力导布局（`compute_3d_layout`）

约束在球壳上的弹簧布局：

1. 每个节点先随机均匀采样到所在 ring 的球面（用 `arccos(2u−1)` 保证球面均匀分布）。
2. 150 次弹簧迭代：邻接节点之间施加 spring force，但**只对 ring 距离 ≤ 1 的边生效**（防止 ambient 节点被拉到 core 附近）。
3. 每步后用径向力把节点拉回所在 ring 的目标半径，并 clamp 在 `[0.7r, 1.3r]` 区间内，保证圈层不糊在一起。
4. `random.Random(42)` 固定种子 → 同一份数据每次启动布局完全一致，便于截图回归。

输出每个节点的 `(x, y, z)` 三位小数，前端用 `SPREAD = 3.5` 倍率展开。

### 5. 输出契约

```jsonc
// processed_nodes 单条（前端直接消费）
{
  "id": "七海蕊", "label": "七海蕊", "type": "Person",
  "race": "羽族", "race_category": "羽族人物",
  "ring": "core", "degree": 3, "works": ["缥缈录"],
  "x": -22.341, "y": 17.502, "z": 28.114,
  "summary": "...", "era": "...", "faction": "..."
}

// processed_edges 单条
{ "source": "...", "target": "...", "relation": "父子", "category": "skeleton", "confidence": 1.0 }

// metadata
{
  "rings":           { "core": N, "middle": N, "outer": N, "ambient": N },
  "race_categories": ["羽族人物", "华族人物", ...],
  "works":           ["缥缈录", "海上牧云记", ...]
}
```

---

## 渲染系统（Frontend）

前端是纯原生 ES Module，无构建工具。`index.html` 用 importmap 从 jsdelivr 加载 `three@0.169`，业务代码全部在 `src/` 下。

### 入口：`main.js`

启动流程：

```
createScene(canvas)             ← 场景/相机/控制器/Bloom 后处理
   │
fetchGraph()                    ← 向后端拉全量 graph_cache
   │
buildNodeMeshes(nodes, scene)   ← 节点粒子云 + 不可见 raycast 代理球
buildEdgeMeshes(nodes, edges)   ← 弱边的 LineSegments2 几何
buildEdgeParticles(nodes, edges)← 骨架/情感边的 GPU 粒子流
createDispersion(...)           ← 粒子聚散动画状态机
   │
createInteractions(...)         ← 鼠标 hover/click → 焦点 state
initRaceFilter / initSearch / initDensityControl
   │
animate() 循环                  ← requestAnimationFrame
```

### 节点：双系统并存

每个节点同时存在两个 mesh：

1. **粒子云**（`particlePoints`，`THREE.Points` × 自定义 shader）— 视觉显示。每个节点根据 `degree` 决定粒子数（`particleCount = clamp(300, 20000, DENSITY × r²)`），Person 是球形分布、Event 是 L1 模分布（八面体感）。所有节点的位置/颜色/重聚点都存在 3 张 `DataTexture`（`centerTex` / `stateTex` / `regatherTex`，宽度 1024 × RGBA float）里，shader 用 `aNodeIdx` 索引采样。

2. **代理 mesh**（`proxyPersonMesh` / `proxyEventMesh`，`InstancedMesh` 不可见球体）— raycast 命中检测。`MeshBasicMaterial({ visible: false })` 让球体在视觉上消失但仍参与射线相交。粒子云是离散点不可直接 raycast，所以用代理球做命中。

`setNodeColor(id, r, g, b)` 写入 `stateTex` 的 buffer，`flushColors()` 在帧末批量提交 `needsUpdate = true`，避免每次 setColor 都触发上传。

### 边：双系统并存

九州里的边分两套渲染：

| 类别 | 渲染 | 文件 |
|------|------|------|
| `weak` 弱关系 | `LineSegments2`（fat lines，二次贝塞尔曲线） | `edges.js` |
| `skeleton` + `emotion` 强关系 | GPU 粒子流（贝塞尔轨道） | `gfx/edge-particles.js` |

**为什么强关系用粒子？** 几百条主线关系如果全用线段渲染，在 hover 暗淡时仍是僵硬的几何线。粒子流让每条边变成沿曲线"流动"的星尘，既保留方向感，又能通过 alpha 调度做到无感的隐显过渡。Bloom 后处理也会让粒子流自然发光，线段则更朴素。

**粒子边数据结构**：所有粒子塞进一个 `THREE.Points`，每条边在 `edgeTex`（DataTexture 1024×1）里占 4 个 texel — `p0` / `ctrl` / `p2` / `(color, alpha)`。粒子 attribute `aEdgeIdx` 指向所在边的 texel，`aEdgeT∈[0,1]` 是粒子在曲线上的初始参数。Shader 每帧用 `uTime` 推进 `t`，从纹理采贝塞尔三点算位置，按 `alpha` 通道决定可见度。

**Focus / Toggle 控制**：`updateFocus(focusNodeSet, dimmedAlpha, focusBlend, { showSkeleton, showEmotion })` 改写每条边的 alpha：
- 类别被关闭 → α = 0（完全隐藏）
- 在焦点集中（两端都在 set 里） → α = 1
- 否则 → α = `blendedDimmed`（按 `focusBlend` 在 1 ↔ dimmedAlpha 之间过渡）

线段边 `updateEdgeColors()` 同时控制 mesh.visible 与 vertexColor lerp 到 `DIM_EDGE_COLOR`。

### 边颜色语义

`constants.js` 定义 5 种边色，左侧边栏的色标条与之同步（CSS 变量 `--edge-color-*`）：

| 色块 | hex | 含义 |
|------|------|------|
| 月白 | `#bcd7e8` | 骨架边 / 情感-中性 |
| 烟青 | `#4a5870` | 弱关系 |
| 翠青 | `#7ec8a3` | 情感-盟友（盟友/效忠/朋友/战友/同僚）|
| 朱砂 | `#c44a3d` | 情感-敌对（敌对/敌视/对手/弑兄夺位/搏杀/情敌）|

情感边的具体颜色由 `getEmotionColor(relation)` 在两个 Set 里查表决定。

---

## 交互系统

`main.js` 里维护一个全局 `state` 对象：

```js
const state = {
  activeRace:        null,        // 当前种族筛选（仅由侧边栏切换）
  raceMode:          'story',     // 'story'=剧情联动 / 'person'=仅人物
  hoveredId:         null,        // 当前 hover 节点
  selectedId:        null,        // 当前点击节点
  pathNodeIds:       null,        // 路径查询结果
  hoveredNeighbors:  new Set(),
  selectedNeighbors: new Set(),
  showWeak:          true,
  showSkeleton:      true,
  showEmotion:       true,
};
```

每个交互事件改 state → 调 `refreshVisuals()` 一次性重算颜色。

### 优先级：path > race > selected > hovered

`refreshVisuals()` 计算 `focusNodeSet`，优先级从高到低：

```js
if (state.pathNodeIds)        focusNodeSet = state.pathNodeIds;     // 路径查询最优先
else if (raceHighlightSet)    focusNodeSet = raceHighlightSet;       // 种族筛选次之
else if (state.selectedId)    focusNodeSet = [selected + neighbors]; // 单节点焦点
else if (state.hoveredId)     focusNodeSet = [hovered + neighbors];  // hover 高亮
```

不在 `focusNodeSet` 中的节点统一刷成 `DIM_NODE_COLOR`，边按对应的 dim 策略变暗。

### 悬停焦点（hover-focus）的 1 秒延迟

为了防止鼠标"扫过"时图谱不停闪烁，hover 加了 1000ms 防抖：

```
mousemove → hoverCandidateId 立刻更新
            ↓
            setTimeout(1000ms)
            ↓
            如果 candidate 还指向同一个节点 → 真正进入 hover-focus 模式
                  ↓
                  hoverFocusBlend 从 0 → 1 (350ms ease)
                  ↓ 在 animate() 循环里每帧推进
                  非邻居节点 lerp 到 DIM；非邻居边 alpha lerp 到 0.2
```

`hoverFocusBlend` 是个 0–1 标量，作为线性插值系数同时驱动节点颜色、边 alpha、边 vertexColor，呈现连续渐入效果而非生硬切换。

### 种族高亮（`highlight.js`）

`computeRaceHighlightSet(nodeDataMap, edges, activeRace, raceMode)`：

- `person` 模式 → 仅返回该族 Person 集合
- `story` 模式（剧情联动）→ 返回 `{该族 Person} ∪ {与该族 Person 直接相连的 Event}`，并显式过滤掉边遍历中可能误入的跨族 Person（防御性 guard）

`人族` 是超集，会展开为 `{人族, 蛮族, 华族}`（剧情设定上这三族同根）。

种族筛选只能由左侧边栏 `.race-btn` 切换；**点击图谱中的任意 Person 节点不会触发种族筛选**（早期版本有此 bug，会和焦点功能冲突）。

### 点击：相机飞行 + 详情面板

`flyToNode(camera, controls, nodeData)`：
- 计算节点世界坐标 + 当前相机视线方向，得到相机终点 = `target + dir × FLY_STOP_DIST`
- 动画期间禁用 OrbitControls（否则 damping + minDistance 会覆盖 lerp 结果）
- 1200ms 三阶缓出，结束后 `controls.update()` 同步内部 spherical state

详情面板（`detail-panel.js`）显示节点元信息和最多 30 条关系列表，点击关系条目递归调用 `openNode(otherId)` 跳转。

### 路径查询

点击"路径查询"按钮 → 标记 `pathQueryState.active = true` → 在画布上连续点两个节点 → 调 `/api/path` → 后端用 `networkx.shortest_path` 算 ≤ 5 跳路径 → 前端把路径节点集合存入 `state.pathNodeIds`，配色统一刷成 `PATH_COLOR`（朱砂蓝 `#5ab4e8`），其余全部 DIM。

---

## 视觉系统

### 启动聚散动画（`gfx/dispersion.js`）

页面首次加载时，所有粒子从空间散乱位置（`regatherTex` 中的随机点）"聚拢"到节点中心，给人"星图凝结"的入场感：

| 阶段 | 时长 | uniform |
|------|------|---------|
| 散开等待（intro hold） | 350 ms | `uAnimMode = 2` |
| 重聚（regather） | 3200 ms | `uAnimMode = 3`，`uRegather: 0 → 1` |
| 收束 | — | `uAnimMode = 0`（默认聚态） |

`setRegatherWaypoints(edges)` 会把每个节点的 "regather 起点" 设为其某条边的中点，让重聚轨迹沿边骨架收敛，比纯随机起点更有结构感。

### 三层视差星空（`scene.js:buildStarField`）

背景星点分三层球壳，半径递减、点尺寸递增、不透明度递增：

| 层 | 半径范围 | 点数 | size | opacity |
|----|----------|------|------|---------|
| 远尘 | 500–800 | 3000 | 0.35 | 0.40 |
| 中星 | 300–600 | 1500 | 0.80 | 0.60 |
| 近亮 | 200–450 | 200  | 1.40 | 0.75 |

最近层的 opacity 在 animate() 里加了 `0.08 × sin(time × 1.2)` 的呼吸抖动，让星空"活"起来。

### Bloom 后处理

`EffectComposer` 链：`RenderPass → UnrealBloomPass(strength=1.2, radius=0.55, threshold=0.35)`。低阈值让大部分节点粒子和情感边粒子都参与发光，整体呈现银河系的弥散光晕感。

### Density 三档密度

`ui/density.js` 的"疏 / 中 / 密"按钮联动调节：

| 档位 | nodeScale | edgeScale |
|------|-----------|-----------|
| 疏 | 0.6 | 0.65 |
| 中 | 1.0 | 1.0 |
| 密 | 1.5 | 1.5 |

`nodeScale` 改的是 shader 里的 `uPointSizeScale`（粒子点尺寸），`edgeScale` 同时改 `LineMaterial.linewidth` 和粒子边的 `uPointSizeScale`。

---

## API 参考

所有路由前缀 `/api`，返回 JSON。

| 路径 | 用途 | 返回 |
|------|------|------|
| `GET /api/graph` | 全量图谱 | `{ nodes, edges, metadata }` — `state.graph_cache` 直接序列化 |
| `GET /api/node/:id` | 单节点 + 一阶邻居 + 相关边 | `{ center, neighbors, edges }`；找不到返回 404 |
| `GET /api/path?source=&target=&max_hops=5` | NetworkX 最短路径 | `{ found, nodes, edges }`；不可达或超过 max_hops 返回 `found: false` |
| `GET /api/search?q=&limit=20` | label 子串模糊匹配（大小写无关） | `[{ id, label, type }, ...]` |

前端 fetch 封装在 `src/api.js`，所有调用都通过 `window.JIUZHOU_CONFIG?.apiBase` 决定 host（`config.js` 设为 `''` 即同源）。

---

## 配置

### CLI 参数

```bash
python run.py --port 8080 --host 0.0.0.0 --data-dir /abs/path/to/data
```

`--data-dir` 须包含 `nodes.json` 和 `edges.json`。默认路径见 `preprocessing.py:_default_data_dir()`。

### 环境变量

复制 `.env.example` 为 `.env`：

```env
JIUZHOU_PORT=8080
JIUZHOU_HOST=127.0.0.1
JIUZHOU_DATA_DIR=/abs/path/to/data
```

CLI 优先于环境变量。

### 视觉调参

所有视觉参数集中在 `frontend/src/constants.js`，改完刷新页面即生效（浏览器缓存请用 `Ctrl+Shift+R` 硬刷新）：

- 节点：`NODE_RADIUS_COEFF` / `PERSON_RADIUS_MULT` / `NODE_PARTICLE_DENSITY`
- 颜色：`COLOR_PERSON` / `COLOR_EVENT` / `COLOR_EDGE_*` / `RING_BRIGHTNESS`
- Bloom：`BLOOM_STRENGTH` / `BLOOM_RADIUS` / `BLOOM_THRESHOLD`
- 相机：`CAMERA_FOV` / `CAMERA_MIN_DIST` / `CAMERA_MAX_DIST` / `FLY_STOP_DIST` / `FLY_DURATION`

边色调整后记得同步更新 `frontend/styles.css` 顶部的 `--edge-color-*` CSS 变量（侧边栏色标读取它）。

---

## 项目结构

```
jiuzhou-3d-graph/
├── README.md
├── backend/
│   ├── run.py                       # CLI 入口
│   ├── requirements.txt
│   └── api/
│       ├── main.py                  # FastAPI app + 启动钩子 + 静态托管
│       ├── preprocessing.py         # 数据熔炉（ring 分层 + 3D 布局）
│       ├── normalizers.py           # 种族 / 关系归一化表
│       ├── state.py                 # 内存 graph_cache 单例
│       └── routes/
│           ├── graph.py             # GET /api/graph
│           ├── node.py              # GET /api/node/:id
│           ├── path.py              # GET /api/path
│           └── search.py            # GET /api/search
├── data/
│   ├── nodes.json                   # 原始节点（676）
│   ├── edges.json                   # 原始边（997）
│   ├── kg.graphml                   # 备用 GraphML 格式
│   └── kg_neo4j.cypher              # Neo4j 导入脚本
└── frontend/
    ├── index.html
    ├── styles.css                   # 含边色 CSS 变量
    ├── config.js                    # apiBase 配置
    └── src/
        ├── main.js                  # 入口 + state + refreshVisuals
        ├── scene.js                 # 场景/相机/控制器/星空/Bloom
        ├── nodes.js                 # 节点粒子云 + 代理 mesh
        ├── edges.js                 # LineSegments2 弱边
        ├── interactions.js          # raycast + flyToNode
        ├── highlight.js             # 种族高亮集合计算
        ├── focus.js                 # 作品焦点权重（备用）
        ├── constants.js             # 所有视觉参数
        ├── api.js                   # fetch 封装
        ├── gfx/
        │   ├── dual-shader.js       # 节点/边 shader 程序
        │   ├── edge-particles.js    # GPU 粒子边流
        │   └── dispersion.js        # 启动聚散动画状态机
        └── ui/
            ├── search.js            # 顶部搜索 + 防抖
            ├── filter.js            # 种族筛选侧栏
            ├── density.js           # 三档密度切换
            └── detail-panel.js      # 右侧详情面板
```

---

## 已知设计权衡

- **同进程 SSR 风格部署**：FastAPI 同时担任 API 和静态托管，开发部署都只一条 `python run.py`，代价是前端无 HMR；调试时直接刷新浏览器即可，无需 dev server。
- **冷启动一次性预处理**：3D 布局 150 次迭代约 1–2 秒（676 节点）。重启服务才会重新计算，所以调整 `RING_RADII` 或迭代参数后必须重启。
- **粒子边不可 raycast**：所有命中检测走代理 `InstancedMesh`，边本身不响应点击。如未来需要"点击边查看关系详情"，需另建一个边代理几何或改用 `LineSegments` raycast。
- **`graph_cache` 全内存单例**：百级节点/千级边的规模下完全够用，省去了重复加载。若数据扩展到 10 万级，需改成分页 / 流式 API。
