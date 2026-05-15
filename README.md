# 九州奇幻世界百科 知识图谱爬虫

## 文件说明

```
jiuzhou_wiki_crawler/
├── crawler.py      ← 第一步：爬取 wiki 数据
├── build_kg.py     ← 第二步：构建知识图谱
└── README.md       ← 本文件
```

---

## 快速开始

### 环境要求

- Python 3.9+
- 安装依赖（只有一个）：

```bash
pip install requests
```

---

### 第一步：运行爬虫

```bash
python crawler.py
```

爬虫会自动创建 `data/` 目录并输出以下文件：

| 文件 | 内容 |
|---|---|
| `data/pages_list.json` | 所有页面 ID + 标题（默认包含正文页和分类页） |
| `data/pages_content.json` | 每页 wikitext 原文（最完整） |
| `data/pages_parsed.json` | 每页摘要 + 分类 + 内部链接 |
| `data/categories.json` | 全站分类体系 |
| `data/summary.json` | 爬取统计 |

**预计耗时**：全站约 3000-5000 个词条，大约需要 **10~30 分钟**（受网络和 delay 设置影响）。

**仅测试（只爬前100页）**：修改 `crawler.py` 第29行：
```python
MAX_PAGES = 100   # None 改为具体数字
```

---

### 第二步：构建知识图谱

爬虫完成后运行：

```bash
python build_kg.py
```

输出 `kg/` 目录：

| 文件 | 用途 |
|---|---|
| `kg/nodes.json` | 图谱节点（实体） |
| `kg/edges.json` | 图谱边（关系） |
| `kg/kg.graphml` | 导入 Gephi / Cytoscape 可视化 |
| `kg/kg_neo4j.cypher` | 导入 Neo4j 图数据库 |

---

## 节点类型

系统根据 wiki 分类自动推断每个词条的类型：

| 类型 | 说明 | 示例 |
|---|---|---|
| `Person` | 人物角色 | 姬野、吕归尘、息衍 |
| `Kingdom` | 王朝/国家 | 大胤朝、下唐国、大燮朝 |
| `Faction` | 势力/阵营 | 天驱武士团 |
| `Place` | 地点/地理 | 东陆、北陆 |
| `Tribe` | 种族/族群 | 羽族、蛮族 |
| `Artifact` | 器物/武器 | 静都（古剑） |
| `Skill` | 武技/法术 | 屠龙令 |
| `Organization` | 组织/门派 | |
| `Work` | 作品/书籍 | 缥缈录·蛮荒 |
| `Event` | 事件/战役 | |
| `Concept` | 其他概念 | |

---

## 后续步骤

拿到数据之后，可以把 `data/pages_parsed.json` 上传给 Claude，进行：
1. **实体抽取**：从 wikitext 中识别更细粒度的关系（师徒、君臣、婚姻等）
2. **关系分类**：把 `links_to` 细化为具名关系
3. **知识问答**：基于图谱做 RAG 检索

---

## 关于 MediaWiki API

本爬虫使用的 API 端点：
```
https://jiuzhou.huijiwiki.com/api.php
```

主要用到的参数：
- `action=query&list=allpages` — 获取页面列表（默认抓取正文页与分类页）
- `action=query&prop=revisions&rvslots=main` — 获取 wikitext
- `action=query&prop=extracts|categories|links` — 获取摘要/分类/链接
- `action=query&list=allcategories` — 获取分类体系
