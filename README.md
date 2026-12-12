<div align="center">

# RiftCoach Agent

**基于公开赛后数据的质量门控 Python 复盘 Agent 引擎**

> **程序计算事实 · 知识库提供依据 · 模型组织表达 · 独立评测控制发布**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white&style=flat-square)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async%20Control%20Plane-009688?logo=fastapi&logoColor=white&style=flat-square)](app/api/main.py)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2017-186%20PG%20Tests-336791?logo=postgresql&logoColor=white&style=flat-square)](docs/learning/8c-reliable-runtime-core-walkthrough.md)
[![pytest](https://img.shields.io/badge/pytest-1690%2B%20Passed-16A34A?logo=pytest&logoColor=white&style=flat-square)](docs/learning/8d-riot-opgg-evidence-fusion-core-walkthrough.md)
[![MCP](https://img.shields.io/badge/MCP-2025--06--18%20Bidirectional-6366F1?style=flat-square)](docs/learning/7-5-mcp-interoperability-exit-review-walkthrough.md)
[![RAG Held-out](https://img.shields.io/badge/RAG%20Held--out-FPR%200%25-0EA5E9?style=flat-square)](docs/plans/2026-08-04-rag-4m-independent-gate.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

[系统架构](#-一系统架构与-reviewharness-状态机) · [七环闭环能力](#-二七大工程闭环能力全景均已通过公共-ci) · [否决 Multi-Agent 实测](#-三为什么用实验否决-multi-agentadr-0053) · [亲身试用指南](#-四快速开始零-key-验证--外服号-3-步亲测) · [真实产出样例](#-五真实产物长什么样) · [源码地图](#-六源码模块地图) · [诚实边界](#-七工程边界与诚实声明)

</div>

---

## 为什么做 RiftCoach？

把原始对局 JSON 直接塞给大模型写复盘，通常会同时踩中四个真实工程坑：

1. **数值与缺失幻觉**：模型心算 KDA、补刀效率或死亡时间线极易算错，还会把缺失的 Timeline 静默当成 `0`；
2. **多源版本污染**：外部动态版本 Meta（如 OP.GG）若直接 `dict.update()` 拼进官方赛后事实，缺失的版本号会被静默继承成比赛版本；
3. **草稿裸奔无门禁**：缺乏独立评测、受限修订与失败降级状态机，一旦模型编造引用或超出事实边界就直接透出给用户；
4. **盲目堆砌重架构**：缺少独立保留集（held-out）对照实验就过早堆砌重型向量库或 Multi-Agent，引入高 Token 开销却没有净收益。

RiftCoach 从零演进出一套**可独立验证、可离线复现、全流程留痕**的 Python Agent 后端引擎，覆盖从确定性事实统计、轻量混合 RAG、双向标准 MCP、YAML 配置驱动 Skill、异步持久控制面到独立评测门禁的完整 7 环工程闭环。

---

## 一、系统架构与 ReviewHarness 状态机

### 1.1 端到端数据流与分层架构

```mermaid
flowchart LR
    subgraph Sources["1. 多源输入与静态映射"]
        Riot["Riot 赛后对局 & Timeline"]
        DD["Data Dragon 中文静态词典"]
        OPGG["OP.GG MCP (Streamable HTTP · partial Meta)"]
    end

    subgraph Deterministic["2. 确定性核心、知识检索与多源融合"]
        MA["MatchAnalyzer 纯函数统计<br/>(Schema v1.0 · 短局&lt;300s不聚合)"]
        RAG["本地父子块混合 RAG<br/>(BM25 + 向量基线 + RRF + 拒答门)"]
        Fusion["EvidenceBundle 纯函数融合<br/>(provenance / freshness / conflict / gap)"]
    end

    subgraph Runtime["3. YAML 契约、受控循环与异步控制面"]
        Skill["Skill Contract &amp; Router<br/>(manifest.yaml + SKILL.md + Pydantic I/O)"]
        Agent["受限 AgentRuntimeV1<br/>(预算/轮次/结构化输出 · Tool Runtime)"]
        Queue["FastAPI + PostgreSQL 控制面<br/>(POST 202 · Lease 心跳 · 64位 Fencing)"]
    end

    subgraph Gate["4. 独立质量发布门禁"]
        Harness["ReviewHarness 显式状态机<br/>(数字/引用校验 · attempt_id 受限修订)"]
        Pub["PUBLISHED 不可覆盖产物<br/>(final_report.md + Manifest SHA-256)"]
        Deg["DEGRADED / REJECTED<br/>(失败自动降级确定性报告)"]
    end

    Riot --> MA
    DD --> MA
    MA --> Fusion
    OPGG --> Fusion
    MA --> RAG
    Skill --> Agent
    Queue --> Agent
    Fusion --> Agent
    RAG --> Agent
    Agent --> Harness
    Harness -->|"评测通过"| Pub
    Harness -->|"超预算 / 拒绝"| Deg
```

### 1.2 ReviewHarness 发布门禁状态机

模型只负责产出候选草稿，**绝不拥有发布权**；任何过期评测或修订结果均由 `attempt_id` 拦截防覆盖：

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> FACTS_READY: 校验 Summary Schema v1.0
    FACTS_READY --> KNOWLEDGE_READY: 本地混合 RAG + 分配 [K1] 映射
    KNOWLEDGE_READY --> DRAFT_READY: 受限 Agent 生成教练草稿
    DRAFT_READY --> EVALUATING: 独立数字忠实度与引用边界评测

    EVALUATING --> PASSED: 达到发布阈值 &amp; 零硬违规
    EVALUATING --> NEEDS_REVISION: 可修复缺陷 &amp; 修订预算充足
    EVALUATING --> DEGRADED: 超预算 / 评测失败 (允许降级)
    EVALUATING --> REJECTED: 输入无效 / 禁止降级

    NEEDS_REVISION --> REVISING: 携带 attempt_id 受限修订
    REVISING --> RE_EVALUATING: 重新独立评测
    RE_EVALUATING --> PASSED: 复评通过
    RE_EVALUATING --> DEGRADED: 复评仍未通过 (降级确定性报告)

    PASSED --> PUBLISHED: 写入不可覆盖 Artifact + Manifest SHA-256
    PUBLISHED --> [*]
    DEGRADED --> [*]
    REJECTED --> [*]
```

---

## 二、七大工程闭环能力全景（均已通过公共 CI）

### 核心 Agent 引擎（4 大差异化能力）

| 模块 | 解决的痛点与核心工程机制 | 源码 / ADR / 公共 CI 证据 |
| :--- | :--- | :--- |
| **1. 确定性统计核心 & `ReviewHarness` 门禁**<br/>*(Stage 1 & 2)* | `MatchAnalyzer` 纯函数计算 KDA、补刀、经济、视野与死亡时间线（短局 `<300s` 保留明细不污染均值，Timeline 缺失显式标 `unavailable` 而非补零）；独立显式状态机 **ReviewHarness** 独占发布权，支持带 `attempt_id` 的受限修订与失败降级，产物以不可覆盖 **Artifact + Manifest SHA-256** 存证。 | [match_analyzer.py](app/lol/match_analyzer.py) · [state_machine.py](app/harness/state_machine.py) · [summary_schema.md](docs/summary_schema.md) · [Harness V1 原理](docs/harness_v1_usage.md) |
| **2. 轻量父子块混合 RAG & 独立保留集**<br/>*(Stage 4 & 4M)* | 按 [ADR-0004](docs/adr/0004-lightweight-rag-before-heavy-infrastructure.md) 拒绝小语料过早堆砌重型向量库；基于 Markdown H2 父块与小子块实现 **BM25 + 可替换哈希向量基线 + RRF 融合**；`Evidence Policy` 过滤版本、位置与时效冲突并显式 `abstained=true` 拒答，Harness 分配 `[K1]` 拦截编造引用；拆分开发集（8 题）与防污染 **独立保留集（7 题）** 接入 CI，无答案误召回率为 `0`。 | [hybrid.py](app/rag/hybrid.py) · [policy.py](app/rag/policy.py) · [RAG v1 基线](docs/rag_v1_baseline.md) · [4M 保留集门禁](docs/plans/2026-08-04-rag-4m-independent-gate.md) |
| **3. 双向标准 MCP 互操作 & 多源 `EvidenceBundle` 融合**<br/>*(Stage 7 & 8D)* | **Client 侧**：Streamable HTTP 接入受限 OP.GG lane-meta 并固定 `partial` 血缘；**Server 侧**：Python stdio MCP Server（服务端注入 Actor 身份防伪造），经官方 TypeScript **MCP SDK 1.30.0** 跨进程实测定位并修复协议版本协商缺陷（支持 `2025-11-25` 协商回 `2025-06-18`）；**8D 融合核**：纯函数 `fuse_evidence()` 合并 Riot / Data Dragon / 官方 Patch / OP.GG，显式追踪 `provenance / freshness / conflict / gap`，阻断缺失版本静默继承官方事实。 | [server.py](app/mcp/server.py) · [stdio.py](app/mcp/stdio.py) · [fusion.py](app/evidence/fusion.py) · [Stage 7 复盘](docs/learning/7-5-mcp-interoperability-exit-review-walkthrough.md) · [Stage 8D 复盘](docs/learning/8d-riot-opgg-evidence-fusion-core-walkthrough.md) · [ADR-0050](docs/adr/0050-adopt-pinned-official-mcp-client-over-stdio-for-interoperability.md) · [ADR-0055](docs/adr/0055-adopt-typed-evidence-bundle-fusion.md) |
| **4. 对照实验实测否决 Multi-Agent**<br/>*(Stage 8A & 8B)* | 固定夹具与预算下三路对比串行、普通受限并行与角色隔离 Multi-Agent；虽在开发集达 `27.05%`，但独立保留集关键路径改善仅 **`18.95%`（低于 `20%` 门槛）**、Token 升至 `1.45x`、每例多 `2` 次调用且隔离率无增益（`1.0`），据此沉淀 ADR 否决 Multi-Agent，采纳改善 **`22.88%`**（`1.05x`）的普通受限并行。 | [ADR-0053](docs/adr/0053-reject-role-isolated-multi-agent-and-prefer-bounded-parallel-evidence.md) · [不可覆盖 Holdout 结果](data/evaluation/results/stage8/role_isolated_multi_agent_holdout_v1.json) |

### 服务端控制面、配置驱动与工程治理底座（3 大基础设施闭环）

| 基建模块 | 核心实现细节 | 源码与复盘锚点 |
| :--- | :--- | :--- |
| **5. YAML 声明式 Skill 契约 & 第三方 Runtime 审计**<br/>*(Stage 5B–5F)* | 将策略、任务方法与运行时数据拆为 `manifest.yaml + SKILL.md + Pydantic I/O` 三真源（已落地 `recent-form-review` 与 `single-match-review`），配确定性优先 Router（开发集 `23/23`、独立 holdout `11/12`）；并在 **5F 实验** 中通过隔离 Node sidecar 实测 `Pi v0.84.2`，抓出 Context 计量/扩展终态/实时流 3 项硬缺口后理性拒绝产品接入，坚持自建 Python `AgentRuntimeV1`。 | [manifest.yaml](skills/recent-form-review/manifest.yaml) · [router.py](app/skills/router.py) · [5B 复盘](docs/learning/stage-5b-skill-contract-v1-implementation-review.md) · [5F 退出审查](docs/plans/2026-08-17-5f-pi-adoption-exit-review.md) |
| **6. FastAPI + PostgreSQL 异步控制面 & Lease / Fencing**<br/>*(Stage 6A/6B & 8C)* | 显式依赖注入的 FastAPI控制面（`POST 202` 持久任务入队 + 独立 polling Worker + Alembic 可逆迁移）；**8C 可靠运行时内核** 引入租约心跳（`Lease`）、64 位私有 `Fencing Token` 拦截迟到旧 Worker 脏写、`claimed_safe` vs `execution_started` 检查点、`recovery_required` 安全终态及非 root `Dockerfile` Linux 控制面 Smoke。 | [main.py](app/api/main.py) · [reliable_runtime.py](app/tasks/reliable_runtime.py) · [review_worker.py](app/workers/review_worker.py) · [8C 复盘](docs/learning/8c-reliable-runtime-core-walkthrough.md) |
| **7. 全仓 exact-SHA 公共 CI 与治理门禁** | GitHub Actions 强制执行 `pytest` + 真实 `PostgreSQL 17` 迁移/并发测试 + 零外部 I/O `Linux Docker/Compose packaging-smoke` + `RAG 4M held-out`；本地 `check_project_governance.py` 强校验 `coverage.yaml` 顺序与八维工程复盘文档连续性，杜绝“写了代码不留证据”。 | [学习与证据总索引](docs/learning/README.md) · [治理校验脚本](scripts/check_project_governance.py) · [ADR 决策目录](docs/adr) |

---

## 三、为什么用实验否决 Multi-Agent？（ADR-0053）

在冻结的离线 Scripted/fixture 架构对照实验（同上下文上限、零重试、8 项硬门禁全过）中，唯一独立保留集（holdout）实测结果如下：

| 策略 | 匹配度 | 安全降级率 | 故障隔离率 | 关键路径耗时单元 | 相对串行改善 | Token 倍率 | 每例额外调用 | 最终裁决 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 串行基线 (`Serial`) | `1.0` | `1.0` | `1.0` | `765` | `0%` | `1.00x` | `0` | 基线 |
| **普通受限并行 (`Bounded parallel`)** | **`1.0`** | **`1.0`** | **`1.0`** | **`590`** | **`22.88%`** | **`1.05x`** | **`0`** | ✅ **采纳作为 8D 设计输入** |
| 角色隔离 Multi-Agent | `1.0` | `1.0` | `1.0` | `620` | `18.95%` (< 20%) | `1.45x` | `+2` | ❌ **`reject_multi_agent`** |

> [!NOTE]
> 上表明确属于**冻结离线 Scripted/fixture 架构对照实验**（结果 SHA-256 已固化于 [`role_isolated_multi_agent_holdout_v1.json`](data/evaluation/results/stage8/role_isolated_multi_agent_holdout_v1.json)），用于裁决架构复杂度与成本取舍，不冒充线上真实流量 p95 延迟或真实 API 账单。

### 关键阶段 exact-SHA 公共 CI 见证

| 闭环检查点 | 验证提交 / Actions Run | 核心公共验收证据 |
| :--- | :--- | :--- |
| **Stage 6B Session/Memory V1** | `cbc7cbd` / Actions `32408101770` | `pytest 1490 passed` · 真库 PostgreSQL `164 passed` · Linux package smoke 全绿 |
| **Stage 7 双向标准 MCP** | `fac6fe0` / Actions `32484257736` | 官方 SDK `1.30.0` → Python stdio Server 与 Client → OP.GG 双向 7 项矩阵全绿 |
| **Stage 8B Multi-Agent 裁决** | `783a329` / Actions `32572610725` | 唯一 holdout 不可覆盖固化，`reject_multi_agent`，零外部 I/O / 零硬门禁违规 |
| **Stage 8C Reliable Runtime** | `2df5349` / Actions `32587659678` | Lease / Fencing / Recovery 事件表可逆迁移与真库并发三 Job 全绿 |
| **Stage 8D 多源 Evidence 融合** | `a274b7f` / Actions `32598480400` | `pytest 1692 passed` · PostgreSQL 17 `186 passed` · Linux packaging smoke 全绿 |

---

## 四、快速开始：零 Key 验证 & 外服号 3 步亲测

要求 **Python 3.11+**。你可以按需选择 **零成本离线体验** 或 **用自己的外服 Riot 账号亲身跑通真实排位复盘**：

```powershell
# 基础安装（两条路径共用）
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

### 路线 A：零 API Key · 用两场示例对局跑通本地复盘

在仓库根目录运行。这里使用随仓库提供的样例和模拟模型，保留真实的本地检索、状态机和文件发布流程。终端的 `Final report` 是本地报告路径，`published` 表示本地发布成功。

```powershell
python -m scripts.run_review_harness `
  --summary examples/fixtures/player_summary_demo.json `
  --deterministic-report examples/fixtures/deterministic_report_demo.md `
  --dry-run
```

产品开发进度见[当前状态](docs/project_execution_state.md)。本地 CLI 演示不覆盖在线档案绑定、真实模型质量或浏览器交付。服务端和 Worker 的运行说明见[开发手册](DEVELOPMENT.md)。

### 可选：运行项目检查

无需任何 Riot Key 或大模型 Key，即可验证离线单测、独立 RAG 保留集与治理门禁：

```powershell
# 1. 运行全量离线单测
python -m pytest -q

# 2. 运行 RAG v1 独立保留集门禁（held-out，Recall/MRR/nDCG=1.0, 无答案误召回率=0.0）
python scripts\evaluate_rag_retrieval.py `
  --provider hybrid `
  --cases data\evaluation\rag_v1_holdout_cases.json `
  --require-independent `
  --min-recall 1.0 --min-mrr 1.0 --min-ndcg 1.0 `
  --max-no-answer-fpr 0.0 --min-abstention-accuracy 1.0 --min-citation-support 1.0

# 3. 校验项目治理与八维文档证据连续性
python scripts\check_project_governance.py
```

### 路线 B：有外服 Riot 号的同学 · 本机 3 步亲身试用真实战绩复盘

如果你有外服账号（韩服/日服/美服/台服等 Riot 公开接口支持区服），复制 `.env.example` 为 `.env`，填入免费的 **Riot 开发者 API Key**（在 `developer.riotgames.com` 领取）和智谱 **GLM API Key**（不填 GLM Key 也可加 `--dry-run` 跑完确定性报告与状态机全链路）：

```powershell
# 第 1 步：拉取最近 10 场外服单双排（queue=420）与时间线，计算确定性指标汇总
python -m scripts.build_player_summary --riot-id "<GAME_NAME>#<TAG_LINE>" --count 10 --queue 420 --output data/cache/recent.json

# 第 2 步：生成纯确定性统计报告（不调用大模型，100% 数值保真）
python -m scripts.generate_markdown_report --input data/cache/recent.json --output data/cache/recent.md

# 第 3 步：默认模拟模型。仅在已配置模型并准备消耗额度时移除 --dry-run。
python -m scripts.run_review_harness `
  --dry-run `
  --summary data/cache/recent.json `
  --deterministic-report data/cache/recent.md `
  --publish-score-threshold 85 `
  --max-revisions 1
```

<details>
<summary><strong>进阶运行：本地启动 MCP stdio Server & Docker Compose 控制面 Smoke</strong></summary>

```powershell
# 1. 作为标准 stdio MCP Server 被官方 MCP Client / Cursor / Claude Desktop 调用（无外部 I/O）
python scripts\run_riftcoach_mcp_stdio_server.py

# 2. 运行零外部 Key 的 Linux Docker/Compose（PostgreSQL + Alembic + FastAPI + Worker）控制面 Smoke
docker compose --project-name riftcoach-packaging-smoke --profile smoke up --build --detach --wait --wait-timeout 120 api
docker compose --project-name riftcoach-packaging-smoke --profile smoke run --rm --no-deps smoke
docker compose --project-name riftcoach-packaging-smoke --profile smoke down -v --remove-orphans
```

</details>

---

## 五、真实产物长什么样？

### 5.1 不可覆盖的 Harness 运行目录树（`data/runs/<run_id>/`）

每次运行都会固化完整证据链，读取时重算 SHA-256 校验完整性，禁止原地静默覆盖：

```text
data/runs/<run_id>/
├── manifest.json                   # 状态迁移记录、最终发布裁决与全部产物 SHA-256
├── inputs/
│   ├── player_summary.json         # Schema v1.0 确定性指标事实
│   └── deterministic_report.md     # 零模型介入的纯确定性统计基线报告
├── knowledge/
│   └── retrieval_evidence.json     # [K1] 等引用 ID 到 chunk/parent/source/version 的绑定表
├── drafts/
│   ├── coach_draft_attempt_0.md    # 初版教练草稿
│   └── revised_report_attempt_1.md # 触发受限修订后的修订稿（若需修订）
├── evaluations/
│   ├── evaluation_attempt_0.json   # 初评结果与违规诊断码
│   └── evaluation_attempt_1.json   # 复评结果（attempt_id 绑定防覆盖）
└── output/
    └── final_report.md             # 通过发布门禁后的最终产物（失败则降级输出确定性报告）
```

### 5.2 合成复盘报告结构预览（节选自 [`examples/sample_coach_report.md`](examples/sample_coach_report.md)）

> **设计风格**：克制、区分相关与因果、主动交代数据边界，绝不编造“走位/兵线/玩家心理”等赛后 JSON 根本无法证明的结论。
>
> - **当前表现亮点**：两场胜局的经济/分钟和伤害/分钟同时高于本组输局，**但当前数据不能证明二者之间存在直接因果关系**。
> - **主要风险点**：样例包含两个不同位置，不适合直接横向比较；一场输局在 15 分钟前出现两次死亡，**适合作为录像复盘候选，但不能仅凭时间线判断具体失误原因**。
> - **数据边界与知识来源**：RiftCoach 使用 Riot 公开赛后数据和通用复盘知识，无法仅凭统计结果判断换血、走位、技能命中或玩家意图；动态版本 Meta 需独立且带时间信息的数据来源。

---

## 六、源码模块地图

```text
riftcoach-agent/
├── app/
│   ├── lol/            # Stage 1：Riot Client、Data Dragon 中文映射、MatchAnalyzer 纯函数统计与 Schema v1.0
│   ├── harness/        # Stage 2：ReviewHarness 显式状态机、不可覆盖 Artifact Store 与 Manifest SHA-256
│   ├── tools/          # Stage 3：Tool Runtime、Schema 校验、缓存、熔断器与观测指标
│   ├── providers/      # Stage 3/8：Provider 协议适配（Zhipu / DeepSeek）、结构化输出与脱敏错误安全
│   ├── rag/            # Stage 4/4M：父子块切分、BM25、可替换 Embedding 基线、RRF、Evidence Policy 与评测
│   ├── skills/         # Stage 5B/5C：YAML Skill Contract 加载校验与确定性优先 Router
│   ├── agent/          # Stage 5A/5D：Context Compiler、受限 Agent Loop 与结构化草稿生成
│   ├── runtime/        # Stage 5E：自研 AgentRuntimeV1、Trace Recorder 与终态提交合同
│   ├── mcp/ & meta/    # Stage 7：Streamable HTTP Client、Python stdio Server 与 OP.GG partial Meta 适配
│   ├── evidence/       # Stage 8D：EvidenceBundle 纯函数多源融合与防版本污染投影
│   ├── tasks/ & workers/ # Stage 6A/8C：异步任务控制面、Lease 心跳、64 位 Fencing Token 与 Worker 轮询
│   ├── api/ & persistence/ # FastAPI 控制面路由、PostgreSQL Repository 与 Alembic 迁移
│   └── evaluation/     # 离线领域评测、Provider 能力门与实验执行框架
├── skills/             # 声明式 Skill 包（manifest.yaml + SKILL.md）
├── docs/
│   ├── adr/            # 架构决策记录（ADR-0004、ADR-0050、ADR-0053、ADR-0055 等）
│   └── learning/       # 按阶段整理的八维工程复盘与面试边界索引
├── data/evaluation/    # RAG 独立保留集 & 不可覆盖的 Stage 7 / Stage 8 实验结果 JSON
└── scripts/            # CLI 入口、RAG/Multi-Agent 基准测试、MCP 互操作门与治理校验脚本
```

---

## 七、工程边界与诚实声明

> [!IMPORTANT]
> 本项目严格区分 **已实现并公共 CI 闭环** 与 **尚未纳入本分支生产准入** 的能力边界：
> - **合规红线**：只分析已结束的公开赛后数据，不提供实时对局辅助，不读取客户端内存，不追踪隐藏敌方信息，也不自动操作游戏。
> - **RAG 基线口径**：默认 `HashingEmbeddingProvider` 为可替换的本地确定性基线，不等同于大模型语义向量；当前开发集（8 题）与独立保留集（7 题）用于防回归门禁验证，非大规模语义泛化证明。
> - **外部 Meta 血缘**：OP.GG MCP 固定为 `partial provenance`，支持当前快照建议，在缺少精确版本校验前阻断 `exact_patch_meta_comparison`。
> - **本机体验 vs 公网服务**：有外服号的同学可按第四节通过本机 CLI 亲身试用真实战绩复盘；由于 Riot 个人开发者 Key 具 24 小时时效且本分支未做公网 OIDC/RSO 多用户鉴权，暂不作为免配置公网 SaaS 开放。

---

## 开源与免责说明

- 仓库不含 Riot API Key、LLM API Key、`.env` 或本地缓存数据；公开样例使用合成标识，不对应真实玩家。
- Riot、League of Legends 及相关商标归 Riot Games 所有，本项目与 Riot Games 无隶属或背书关系。
- 完整阶段路线见 [docs/roadmap.md](docs/roadmap.md)，唯一进度事实源见 [docs/project_execution_state.md](docs/project_execution_state.md)，安全问题请按 [SECURITY.md](SECURITY.md) 私下报告。
- 本项目基于 [MIT License](LICENSE) 开源。
