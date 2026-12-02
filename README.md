<div align="center">

# RiftCoach Agent

**基于公开赛后数据的质量门控 Python 复盘 Agent 引擎**

> **核心工程原则**：程序计算事实 · 知识库提供依据 · 模型组织表达 · 独立评测控制发布

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white&style=flat-square)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async%20Control%20Plane-009688?logo=fastapi&logoColor=white&style=flat-square)](pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-2025--06--18%20Interop-6366F1?style=flat-square)](docs/learning/7-5-mcp-interoperability-exit-review-walkthrough.md)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Migrations%20%26%20Locks-336791?logo=postgresql&logoColor=white&style=flat-square)](docs/learning/8c-reliable-runtime-core-walkthrough.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=flat-square)](LICENSE)

[系统架构](#-系统架构与数据流) · [四大核心能力](#-四大核心引擎能力已公共-ci-闭环) · [否决 Multi-Agent 实测](#-为什么用实验否决-multi-agentadr-0053) · [快速运行](#-快速开始与离线验证) · [工程边界](#-工程边界与诚实声明) · [完整学习索引](docs/learning/README.md)

</div>

---

## 为什么做 RiftCoach？

直接把原始对局 JSON 塞给大模型做复盘，通常会同时踩中三个工程坑：

1. **数值与边界幻觉**：模型自己心算 KDA、补刀效率或死亡时间线极易算错，还会把缺失的 Timeline 静默当成 `0`；
2. **多源版本污染**：外部动态版本 Meta（如 OP.GG）若直接 `dict.update()` 拼进官方赛后事实，缺失版本字段会被静默继承成比赛版本；
3. **盲目上复杂架构**：很多项目在缺乏独立保留集（held-out）对照的前提下盲目堆重型向量库或 Multi-Agent，引入高 Token 开销与调试复杂度却没有净收益。

RiftCoach 围绕 **确定性分层 + 可复现离线评测 + 严格证据门禁** 从零演进，所有核心引擎模块均具备可重复单测与 exact-SHA 公共 CI 闭环证据。

---

## 系统架构与数据流

```mermaid
flowchart LR
    subgraph Sources["1. 多源事实与静态层"]
        Riot["Riot 赛后对局 & Timeline"]
        DD["Data Dragon 静态中文映射"]
        OPGG["OP.GG MCP (Streamable HTTP · partial Meta)"]
    end

    subgraph Core["2. 确定性核心与证据层"]
        MA["MatchAnalyzer 纯函数统计<br/>(Schema v1.0 · 短局&lt;300s不聚合)"]
        RAG["本地父子块混合 RAG<br/>(BM25 + 可替换向量基线 + RRF + 拒答门)"]
        Fusion["EvidenceBundle 纯函数融合<br/>(provenance / freshness / conflict / gap)"]
    end

    subgraph Harness["3. 受限生成与独立发布门禁"]
        Coach["受限 Agent 生成草稿<br/>(仅组织表达 · [K1] 引用绑定)"]
        Gate["ReviewHarness 显式状态机<br/>(数字/引用核验 · attempt_id 受限修订)"]
        Pub["PUBLISHED 产物<br/>(不可覆盖 Artifact + Manifest SHA-256)"]
        Deg["DEGRADED / REJECTED<br/>(超预算或失败降级回确定性报告)"]
    end

    Riot --> MA
    DD --> MA
    MA --> Fusion
    OPGG --> Fusion
    MA --> RAG
    Fusion --> Coach
    RAG --> Coach
    Coach --> Gate
    Gate -->|"通过发布门"| Pub
    Gate -->|"预算耗尽/评测拒绝"| Deg
```

---

## 四大核心引擎能力（已公共 CI 闭环）

| 引擎能力 | 核心机制与关键取舍 | 源码 / ADR / 公共闭环证据 |
| :--- | :--- | :--- |
| **1. 确定性解耦与 `ReviewHarness` 发布门禁** | 纯函数计算 KDA、补刀、经济、视野与死亡时间线（短局 `<300s` 保留明细不污染均值，Timeline 缺失显式标 `unavailable`）；独立显式状态机 **ReviewHarness** 独占发布权，支持带 `attempt_id` 防覆盖的受限修订、超预算自动降级回确定性报告，并以不可覆盖 **Artifact + Manifest SHA-256** 存证。 | [match_analyzer.py](app/lol/match_analyzer.py) · [summary_schema.md](docs/summary_schema.md) · [Harness V1 原理](docs/harness_v1_usage.md) |
| **2. 轻量父子块混合 RAG 与独立保留集** | 拒绝小规模知识库过早堆砌重型向量库（[ADR-0004](docs/adr/0004-lightweight-rag-before-heavy-infrastructure.md)）；基于 Markdown H2 父块与小子块实现 **BM25 + 可替换哈希向量基线 + RRF 融合**；`Evidence Policy` 过滤版本、位置与时效冲突并显式 `abstained=true` 拒答，Harness 分配 `[K1]` 拦截假引用；拆分阈值校准开发集与防污染 **独立保留集（held-out）** 接入 CI，无答案误召回率为 `0`。 | [RAG v1 基线](docs/rag_v1_baseline.md) · [4M 独立保留集门禁](docs/plans/2026-08-04-rag-4m-independent-gate.md) · [阶段 4 复盘](docs/learning/stage-4-rag-v1-implementation-review.md) |
| **3. 双向标准 MCP 互操作与多源 `EvidenceBundle` 融合** | 实现 Streamable HTTP **MCP Client**（接入受限 OP.GG lane-meta 并固定 `partial` 血缘）与 Python stdio **MCP Server**（服务端注入 Actor 身份防伪造），经官方 TypeScript **MCP SDK 1.30.0** 跨进程实测定位并修复协议版本协商缺陷（支持 `2025-11-25` 协商至 `2025-06-18`）；用纯函数 **`EvidenceBundle`** 融合 Riot / Data Dragon / 官方 Patch / OP.GG，显式追踪新鲜度与冲突摘要，阻断缺失版本字段静默继承官方版本。 | [server.py](app/mcp/server.py) · [stdio.py](app/mcp/stdio.py) · [fusion.py](app/evidence/fusion.py) · [Stage 7 复盘](docs/learning/7-5-mcp-interoperability-exit-review-walkthrough.md) · [Stage 8D 复盘](docs/learning/8d-riot-opgg-evidence-fusion-core-walkthrough.md) · [ADR-0050](docs/adr/0050-adopt-pinned-official-mcp-client-over-stdio-for-interoperability.md) · [ADR-0055](docs/adr/0055-adopt-typed-evidence-bundle-fusion.md) |
| **4. 独立保留集对照实验否决 Multi-Agent** | 围绕“是否值得引入多智能体”在固定夹具与预算下对比串行、普通受限并行与角色隔离 Multi-Agent；开发集曾达 `27.05%`，但独立保留集关键路径改善仅 **`18.95%`（低于 `20%` 门槛）**、Token 增至 `1.45x`、每例多 `2` 次调用且故障隔离率无额外增益（`1.0`），据此沉淀 ADR 否决 Multi-Agent，采用改善 **`22.88%`**（Token `1.05x`）的普通受限并行。 | [ADR-0053](docs/adr/0053-reject-role-isolated-multi-agent-and-prefer-bounded-parallel-evidence.md) · [不可覆盖 Holdout 结果 JSON](data/evaluation/results/stage8/role_isolated_multi_agent_holdout_v1.json) |

---

## 为什么用实验否决 Multi-Agent？（ADR-0053）

在冻结的离线 Scripted/fixture 架构对照实验（同一上下文上限、零重试、严格门禁）中，独立保留集（holdout）实测对比如下：

| 策略 | 匹配度 | 安全降级率 | 故障隔离率 | 关键路径耗时单元 | 相对串行改善 | Token 倍率 | 每例额外调用 | 最终裁决 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 串行基线 (`Serial`) | `1.0` | `1.0` | `1.0` | `765` | `0%` | `1.00x` | `0` | 基线 |
| **普通受限并行 (`Bounded parallel`)** | **`1.0`** | **`1.0`** | **`1.0`** | **`590`** | **`22.88%`** | **`1.05x`** | **`0`** | ✅ **采纳作为 8D 设计输入** |
| 角色隔离 Multi-Agent | `1.0` | `1.0` | `1.0` | `620` | `18.95%` (< 20%) | `1.45x` | `+2` | ❌ **`reject_multi_agent`** |

> [!NOTE]
> 上表明确属于**冻结离线 Scripted/fixture 架构对照实验**（结果 SHA-256 已固化于 `data/evaluation/results/stage8/role_isolated_multi_agent_holdout_v1.json`），用于裁决架构复杂度与成本取舍，不冒充线上真实流量 p95 延迟或真实 API 账单。

---

## 工程边界与诚实声明

> [!IMPORTANT]
> 本项目坚持严格的**证据分级与诚实边界**，以下未完成或受限项在仓库内均显式记录、绝不夸大：
> - **合规与数据边界**：仅分析已结束的公开赛后数据，不提供实时对局辅助、不读取客户端内存、不自动操作游戏。
> - **RAG 基线口径**：默认 `HashingEmbeddingProvider` 为可替换的本地确定性基线，不等同于大模型语义向量；当前开发集（8 题）与独立保留集（7 题）为小样本防回归门禁，非大规模语义泛化证明。
> - **外部 Meta 血缘**：OP.GG 接入固定为 `partial provenance`，仅支持当前快照建议，在缺少精确版本校验前阻断 `exact_patch_meta_comparison`。
> - **产品化与公网边界**：本分支核心聚焦于离线确定性引擎、RAG、双向 MCP、多源融合与控制面内核；正式公网 OIDC/RSO 多用户鉴权、公网 Web 部署与实时外部刷新尚未纳入本分支生产准入。

---

## 快速开始与离线验证

要求 **Python 3.11+**，全套离线回归、RAG 门禁与治理检查均**无需 Riot API Key 或付费大模型 Key**。

```powershell
# 1. 创建虚拟环境并安装开发依赖
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# 2. 运行全量离线单测
python -m pytest -q

# 3. 运行 RAG v1 独立保留集门禁（held-out）
python scripts\evaluate_rag_retrieval.py `
  --provider hybrid `
  --cases data\evaluation\rag_v1_holdout_cases.json `
  --require-independent `
  --min-recall 1.0 --min-mrr 1.0 --min-ndcg 1.0 `
  --max-no-answer-fpr 0.0 --min-abstention-accuracy 1.0 --min-citation-support 1.0

# 4. 运行项目治理与证据链连续性校验
python scripts\check_project_governance.py
```

---

<details>
<summary><strong>展开查看：进阶模块索引（Skill Contract、PostgreSQL 异步控制面 / Lease 租约、Docker Smoke 与学习路线）</strong></summary>

除上述四大核心引擎外，本仓库 `main` 分支亦包含以下已通过公共 CI 的支撑层实现与完整复盘文档：

- **声明式 Skill Contract 与确定性 Router（Stage 5B–5E）**：`manifest.yaml + SKILL.md + Pydantic I/O` 三源分离与最小权限约束，以及隔离 sidecar 实测 `Pi v0.84.2` 后拒绝产品采用的 [5F 退出审查](docs/plans/2026-08-17-5f-pi-adoption-exit-review.md)。
- **FastAPI + PostgreSQL 异步控制面与 Lease / Fencing 租约（Stage 6A/6B/8C）**：包含 `POST 202` 持久任务入队、Alembic 迁移、owner-scoped Session/Memory 切片，以及 [Stage 8C 可靠运行时内核](docs/learning/8c-reliable-runtime-core-walkthrough.md)（租约心跳、64 位 Fencing Token 防迟到脏写、`claimed_safe` / `execution_started` 安全检查点与 `recovery_required` 事件流）。
- **无外部 I/O 的 Linux Docker/Compose 控制面 Smoke**：
  ```powershell
  docker compose --project-name riftcoach-packaging-smoke --profile smoke up --build --detach --wait --wait-timeout 120 api
  docker compose --project-name riftcoach-packaging-smoke --profile smoke run --rm --no-deps smoke
  docker compose --project-name riftcoach-packaging-smoke --profile smoke down -v --remove-orphans
  ```
- **完整文档导航**：
  - [学习与工程证据索引](docs/learning/README.md)（按阶段组织的八维工程复盘）
  - [当前执行状态](docs/project_execution_state.md)（项目唯一事实源）
  - [阶段路线图](docs/roadmap.md) · [ADR 决策记录目录](docs/adr) · [公开合成报告样例](examples/sample_coach_report.md)

</details>

---

## 开源与免责说明

- 仓库不含 Riot API Key、LLM API Key、`.env` 或本地缓存数据；公开样例使用合成标识，不对应真实玩家。
- Riot、League of Legends 及相关商标归 Riot Games 所有，本项目与 Riot Games 无隶属或背书关系。
- 安全问题请遵循 [SECURITY.md](SECURITY.md) 私下报告；本项目基于 [MIT License](LICENSE) 开源。
