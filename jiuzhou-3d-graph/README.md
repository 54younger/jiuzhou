# 九州世界知识图谱 3D 可视化

676 节点 · 997 边 · Three.js 3D 交互图谱

## 快速启动

### 1. 安装依赖

```bash
cd jiuzhou-3d-graph/backend
pip install -r requirements.txt
```

### 2. 启动

```bash
python run.py
```

后端启动时自动预处理图谱数据（ring 层级分配、种族归一化、3D 坐标布局），完成后打开浏览器访问：

```
http://127.0.0.1:8000
```

前端由后端同源托管，无需单独启动静态服务器。

## 配置

### 指定端口

```bash
python run.py --port 8080
```

### 指定数据目录

```bash
python run.py --data-dir /path/to/dir
```

数据目录须包含 `nodes.json` 和 `edges.json`。默认路径为 `gragh_preparation/duild_graph/output/full/`。

### 同时指定

```bash
python run.py --port 8080 --host 0.0.0.0 --data-dir /path/to/dir
```

### 使用环境变量

复制 `.env.example` 为 `.env` 并编辑：

```bash
cp .env.example .env
```

```env
JIUZHOU_PORT=8080
JIUZHOU_HOST=127.0.0.1
JIUZHOU_DATA_DIR=/path/to/dir
```

CLI 参数优先于环境变量。

## 功能

- **同心星图布局**：缥缈录核心圈 → 辐射圈 → 外环 → 氛围层
- **作品焦点**：顶部下拉切换，视觉高亮选中作品节点
- **种族高亮**：左侧边栏选种族 × 作品焦点叠加
- **悬停**：一阶邻居高亮，其余 dim
- **点击**：相机飞行 + 右侧详情面板
- **搜索**：实时模糊匹配
- **路径查询**：最短路径高亮
