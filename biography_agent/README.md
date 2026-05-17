# 九州缥缈录·人物传记生成系统

基于知识图谱 + 异构 RAG + Multi-Agent 的自动传记生成器，以二十四史列传体裁为骨架，融合《九州缥缈录》原著场景与作者内嵌的拟史书段落，为九州世界的人物生成有文学质感的传记。

---

## 系统亮点

| 特性 | 说明 |
|------|------|
| **异构 RAG** | 四类检索索引各司其职：图谱索引（事实）、风格索引（A+ 拟史书段落）、场景索引（原著白话场景）、知识索引（节点摘要） |
| **Multi-Agent 流水线** | Researcher → Planner → Writer → Critic 四智能体协作，职责分离 |
| **图谱双用** | Researcher 用图谱**构建** CaseFile，Critic 用图谱**验证**生成文本 |
| **分段中途检索** | Writer 每段独立检索风格范本与场景片段，不预先塞满上下文 |
| **Section-Level Reflection Loop** | 每段经 Critic Mode F（事实校验）→ 修订 → Critic Mode S（风格检查）→ 提交，最多 N 轮迭代 |
| **Blackboard 持久化** | 全程共享状态，生成 Generation Report（revision counts / hallucination flags / style warnings） |

---

## 文风设计

传记分四段，风格各异：

| 段落 | 风格 | 字数参考 |
|------|------|---------|
| **起首** | 凝练古文，史家俯瞰视角，可直引虚构史书（《大燮河汉书》等） | 200–400 字 |
| **家世** | 二十四史列传家世写法，追溯血脉门第 | 200–350 字 |
| **生平** | 混合体：古文骨架串联 + 缥缈录白话场景嵌入 | 400–800 字 |
| **评价** | 议论性古文，后世史家口吻，盖棺论定 | 150–300 字 |

A+ 风格范本来源：缥缈录作者亲笔嵌入的 `【历史】` 拟史书段落（全书共 13 处，已提取 11 段）。

---

## 项目结构

```
biography_agent/
├── biography_agent/
│   ├── config.py                  # 路径常量，自动创建 data/output 目录
│   ├── tools/
│   │   ├── graph.py               # GraphStore：图谱加载、拓扑排序、事实查询
│   │   └── ner.py                 # EntityExtractor：最长匹配贪心 NER
│   ├── llm/
│   │   └── deepseek.py            # DeepSeekClient：OpenAI 兼容 API，prompt-based JSON
│   ├── retrieval/
│   │   ├── chunker.py             # 书籍切片 + 【历史】块检测
│   │   ├── scene_index.py         # BM25 场景检索（人物倒排索引）
│   │   └── style_index.py         # 风格范本检索（A+ 优先级打分）
│   ├── agents/
│   │   ├── base.py                # BaseAgent（prompt 加载工具）
│   │   ├── researcher.py          # ResearcherAgent：纯检索，输出 CaseFile
│   │   ├── planner.py             # PlannerAgent：LLM 规划 Outline
│   │   ├── writer.py              # WriterAgent：分段生成，mid-gen 检索
│   │   └── critic.py              # CriticAgent：Mode F 事实校验 / Mode S 风格检查
│   └── orchestration/
│       ├── blackboard.py          # Blackboard：共享状态 + 输出保存
│       └── pipeline.py            # BiographyPipeline：reflection loop 编排
├── prompts/
│   ├── planner.md                 # Planner 系统提示词
│   ├── writer_section.md          # Writer 段落提示词模板
│   └── critic.md                  # Critic Mode F/S 提示词
├── scripts/
│   ├── build_indexes.py           # 构建 book_chunks.jsonl + piaomiao_history.jsonl
│   └── run_biography.py           # CLI 入口：生成指定人物传记
├── tests/
│   ├── conftest.py
│   ├── test_tools_graph.py        # GraphStore 13 项测试
│   ├── test_tools_ner.py          # EntityExtractor 6 项测试
│   ├── test_retrieval.py          # 检索层 15 项测试
│   ├── test_agents.py             # Researcher + Planner 17 项测试
│   ├── test_writer_critic.py      # Writer + Critic 11 项测试
│   └── test_pipeline.py           # Blackboard + Pipeline 11 项测试
├── data/
│   ├── book_chunks.jsonl          # 2707 段场景切片（已构建）
│   └── style_corpus/
│       └── piaomiao_history.jsonl # 11 段 A+ 拟史书风格范本（已构建）
└── pyproject.toml
```

---

## 数据依赖

| 路径 | 内容 | 来源 |
|------|------|------|
| `../gragh_preparation/duild_graph/output/full/nodes.json` | 676 节点（193 人物 + 483 事件） | 已有 |
| `../gragh_preparation/duild_graph/output/full/edges.json` | 997 条边 | 已有 |
| `../books/*.txt` | 缥缈录全 6 卷（19k 行） | 已有 |
| `data/book_chunks.jsonl` | 2707 段场景切片 | `build_indexes.py` 生成 |
| `data/style_corpus/piaomiao_history.jsonl` | 11 段风格范本 | `build_indexes.py` 生成 |

---

## 快速开始

### 1. 安装

```bash
cd biography_agent
pip install -e ".[retrieval,dev]"
```

### 2. 构建索引（首次运行）

```bash
python scripts/build_indexes.py
```

输出：
```
Total: 2707 scene chunks, 11 style shots
```

### 3. 生成传记

```bash
export DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
python scripts/run_biography.py 吕归尘
```

输出文件：
- `output/吕归尘_biography.md` — 传记正文
- `output/吕归尘_report.json` — 生成报告（token 用量、修订次数、幻觉标记数）

可选参数：

```bash
python scripts/run_biography.py 姬野 --max-revisions 3
python scripts/run_biography.py 吕归尘 --no-verbose
```

### 4. 运行测试

```bash
pytest tests/ -v
# 73 passed
```

---

## Agent 架构

```
用户输入：人物名
        │
        ▼
┌─────────────────┐
│  ResearcherAgent│  GraphStore + SceneIndex + StyleIndex
│  (纯检索，无LLM) │  → CaseFile JSON
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   PlannerAgent  │  DeepSeek LLM
│                 │  → Outline JSON（四段 key_points + tone_notes）
└────────┬────────┘
         │
         ▼  ── 逐段执行 ──────────────────────────────────────────┐
┌─────────────────┐                                              │
│   WriterAgent   │  mid-gen 检索 StyleIndex + SceneIndex         │
│                 │  → draft text                                 │
└────────┬────────┘                                              │
         │                                                        │
         ▼                                                        │
┌─────────────────┐                                              │
│  CriticAgent    │  Mode F：图谱事实校验                           │
│  (Mode F)       │  → {pass, issues, overall_feedback}          │
└────────┬────────┘                                              │
         │ critical issue?                                        │
         ├──Yes──► WriterAgent 修订（最多 max_revisions 次）───────┘
         │
         ▼
┌─────────────────┐
│  CriticAgent    │  Mode S：风格一致性（仅信息，不触发重写）
│  (Mode S)       │
└────────┬────────┘
         │
         ▼
   Blackboard.commit_section()
         │
   （四段全部完成）
         ▼
   output/{人物}_biography.md
   output/{人物}_report.json
```

---

## 当前进度

| 阶段 | 状态 | 内容 | 测试 |
|------|------|------|------|
| D1：工具层 | ✅ 完成 | `graph.py` / `ner.py` / `deepseek.py` | 19 passed |
| D2：检索层 | ✅ 完成 | `chunker.py` / `scene_index.py` / `style_index.py`，索引已构建 | 15 passed |
| D3：Researcher + Planner | ✅ 完成 | CaseFile + Outline 生成 | 17 passed |
| D4–5：Writer + Critic | ✅ 完成 | 四段生成 + 双模式校验（Mock LLM） | 11 passed |
| D6：端到端 Pipeline | ✅ 完成 | Reflection loop + Blackboard + CLI | 11 passed |
| D7：Prompt 调优 + 输出吕归尘传 | 待执行 | 填入 `DEEPSEEK_API_KEY` 后运行 `run_biography.py` | — |

**测试总计：73 passed，0 failed**

---

## 环境变量

| 变量 | 说明 | 必填 |
|------|------|------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | 是（生成时） |

未设置时默认占位符 `PLACEHOLDER`，工具层与检索层测试均可在无 API Key 的情况下通过。
