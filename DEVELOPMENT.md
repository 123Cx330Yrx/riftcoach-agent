# RiftCoach 开发手册（历史运行说明）

本页保留原开发分支的服务配置、命令和历史检查点。首次试用请从 [README 的离线示例](README.md#路线-a零-api-key--用两场示例对局跑通本地复盘) 开始；当前进度及下一步以[执行状态](docs/project_execution_state.md)为准。

RiftCoach 是一个基于 Riot 公开赛后数据的英雄联盟复盘与训练助手。项目坚持“程序计算事实、知识库提供解释依据、模型负责组织表达、独立评测决定是否发布”的设计原则。

## 当前定位

当前版本包含 RiftCoach 独立领域核心、质量门控 Harness、可靠 Tool Runtime、RAG v1、受限
AgentRuntime、PostgreSQL 异步任务基座、玩家身份绑定，以及 owner-scoped Conversation/Message
foundation、typed Memory、Training Plan/Progress、Memory-aware Context/terminal turns 和 owner lifecycle/
export。阶段 6 Session/Memory V1 已由 `cbc7cbd` / Actions `32408101770` 完成最终 exact-SHA 公共闭环。
Stage 7 标准 MCP 与动态 Meta V1 已由 `fac6fe0` / Actions `32484257736` 完成最终公共闭环：RiftCoach
既能通过标准 MCP 调用受限 OP.GG lane-meta，也能被官方 MCP SDK 经 stdio 调用。

阶段 8 的 entry、8A、8B、8C、8D 已完成公共闭环；8B 的产品化多 Agent 方向已否决，保留有界并行
证据方案。当前处于 `8e-productization`：Portal/Account 和 Broadcast Workbench 已有本地/公共基础，
但完整 8E 仍在进行，8F 最终评估与作品集尚未开始。正式 OIDC/RSO、HTTPS/公网部署、GLM-5.3
领域采用、受限 Review Coach、Riot+Data Dragon+OP.GG 的完整版本融合、Evidence/Trace 与 Training
的完整消费闭环仍是开放闸门；研究媒体不等于生产媒体，`production_media=0`。

项目没有直接合并 EchoMind、AGI-Saber、Sea 或 Pi；它们只提供经过审计的局部设计参考。

如果你想理解这些能力怎样一步步搭建、对应哪些源码/测试、面试时怎样准确表述，请从
[学习与工程证据索引](docs/learning/README.md) 开始。项目执行位置仍以
[当前执行状态](docs/project_execution_state.md) 为唯一事实源。

当前数据分工：

- Riot API：账号、对局详情与时间线事实；
- MatchAnalyzer：补刀、经济、伤害、视野、参团率与死亡时间等确定性指标；
- Data Dragon：英雄、装备、符文和召唤师技能的官方静态中文映射；
- OP.GG MCP：受限 lane-meta 当前快照，固定 partial provenance，不覆盖 Riot 官方事实；
- 本地 RAG v1：混合召回、来源过滤、引用证据、拒答和独立保留集门禁；
- 智谱 GLM：依据事实与检索证据生成教练式中文报告；
- 独立评测：检查数字忠实度、证据边界与过度推断，并支持受限修订和再评测。

领域输出使用版本化的 [Player Summary Schema v1.0](docs/summary_schema.md)。短局会保留明细但不计入聚合，Timeline 缺失会显式记录状态而不会被伪装成零事件。

## 当前链路

```text
Riot ID
→ 最近对局与时间线
→ 确定性指标汇总
→ Data Dragon 静态映射
→ Markdown 统计报告
→ 本地知识检索
→ GLM 教练式草稿
→ 独立事实评测
→ 受限修订与再评测
→ 通过后发布
```

上面是 Recent Review 的受限执行链，不代表“追加 Conversation 消息就会自动运行 Agent”。当前
terminal assistant 只能由可信任务、发布状态和 final Artifact 一致时的内部 writer 写入；Web 端尚
没有开放域聊天，也还没有绑定某次 Review 的受限追问 Coach。

## 当前产品面（Stage 8E）

固定产品组合是 `Cinematic Portal → Broadcast Workbench`。工作台围绕五个模块展开：Riot ID 入口、
Recent Review、Rift Timeline、Evidence/Agent Trace 抽屉、Training Plan/Progress。

Portal/Account 当前的 13 区 Focus Rail、双语标题和有边界的 Account handoff 是 research-only 的
展示切片；RQ-161/162 的本地 unit、E2E、typecheck/build 和视觉检查已通过，但不改变 Auth、Workbench、
素材权利或 `production_media=0`。旧的两地区试验和“决定第三地区”建议只保留在历史记录中，不是当前路线。

## 项目边界

RiftCoach 只分析已经结束的公开赛后数据，不提供实时对局辅助，不读取客户端内存，不追踪隐藏敌方信息，也不自动操作游戏。

动态 Meta 已通过标准 MCP 接入受限 OP.GG lane-meta 当前快照，并以 partial provenance 与 Riot 玩家事实
严格分层。精确 patch/source freshness、全部 OP.GG 工具，以及 Riot 官方版本/静态/patch 与 OP.GG 的
多源 join 尚未实现；完整的版本化多源黄金切片仍是 8E 后续闸门。

## 本地开发

要求 Python 3.11 或更高版本。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

复制 `.env.example` 为 `.env`，填写本地 Riot API 与智谱 GLM 配置。不要提交 `.env`。

### 当前异步 HTTP / Task 基座（阶段 6A）

仓库现在包含一个显式依赖注入的 FastAPI Adapter：`app.api.main:create_app(...)`，以及
PostgreSQL durable task、owner-scoped 查询、POST 202 入队、独立 polling Worker 的控制面合同。
HTTP 层不直接选择 Skill、拼 Prompt 或调用 Provider。6A-6 已为这个基座补齐默认关闭 CORS、
日志/Secret 脱敏、有限容量、terminal delete 的隐藏与补偿、retention 和安全指标。6A-7 又完成
API+Worker+PostgreSQL packaging、真实 Worker composition 和 no-I/O Linux smoke；提交 `adf53e5` / Actions
`32146760003` 的 pytest、真实 PostgreSQL 与 Linux packaging 三个 job 已完成 exact-SHA 公共验证。

这些能力仍不等于正式公网鉴权/HTTPS、SSE 或自动 lease/reclaim。Session/Memory V1 已在后续 6B 闭环，
但真实外部 Worker
组合与 Docker/Compose 控制面已通过公共 CI，但仍不能称为正式公网部署；PostgreSQL job 继续是 task
并发与生命周期语义的阻塞证据，Linux smoke 也不证明模型报告质量。

### 当前 Player Link 纵向切片（6B-1 / 6B-2）

仓库还包含 `POST /player-links` 与 `GET /player-links/{link_task_id}`。POST 只把外服 Riot ID、routing
region 和关系角色作为持久化 intent 入队并快速返回；独立 Player Link Worker 才会在数据库事务外调用
Account-V1，随后用一个 PostgreSQL 短事务收敛稳定 PUUID subject、当前 Riot ID alias、owner
relationship 和 Link terminal。API 响应不会返回完整 PUUID，查询始终受 trusted owner 作用域限制。

先做不调用 Riot API 的 composition 检查：

```powershell
python -m scripts.run_player_link_worker --worker-id player-link-worker-1 --check
```

只学习 Player Link 时，填入本地 `RIOT_API_KEY` 后可显式只启动 API 与 Link Worker，避免同时启动需要
模型 Provider 配置的 review Worker：

```powershell
docker compose --profile runtime up --build api player-link-worker
```

若改用 `docker compose --profile runtime up --build` 启动完整 runtime profile，还必须同时配置当前
LLM Provider/Model/Key；后文的完整 review Worker preflight 仍然适用。服务 ready 后，可在本机固定开发
owner 下创建绑定 intent：

```powershell
$body = @{
  riot_id = "<GAME_NAME>#<TAG_LINE>"
  routing_region = "asia"
  relationship_role = "self"
} | ConvertTo-Json

$link = Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/player-links `
  -ContentType application/json `
  -Body $body

Invoke-RestMethod `
  -Method Get `
  -Uri ("http://localhost:8000" + $link.link)
```

这里只能证明 Riot ID 能解析为一个外服 PUUID；`relationship_role=self` 是 owner 的声明，不是 Riot
账号控制权证明。当前没有正式 Auth/RSO，因此不能创建 `rso_verified`，也不能把本地 fixed owner
配置冒充公网多用户鉴权。

当 Link 查询已经是 `succeeded` 时，可以用返回的 `relationship_id` 创建固定玩家主体的 Conversation，
再追加第一条 user Message。公共请求没有 owner、PUUID、subject、role 或 source 字段：

```powershell
$linkState = Invoke-RestMethod `
  -Method Get `
  -Uri ("http://localhost:8000" + $link.link)

$conversationBody = @{
  relationship_id = $linkState.relationship_id
} | ConvertTo-Json

$conversation = Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/conversations `
  -Headers @{ "Idempotency-Key" = "local-conversation-1" } `
  -ContentType application/json `
  -Body $conversationBody

Invoke-RestMethod `
  -Method Post `
  -Uri ("http://localhost:8000/conversations/{0}/messages" -f `
    $conversation.conversation_id) `
  -ContentType application/json `
  -Body (@{ content = "请复盘我最近的状态" } | ConvertTo-Json)
```

Conversation/Message foundation 本身不会因追加消息自动触发 Agent。后续 6B-4 至 6B-9 已在独立接口上
完成 Conversation-bound Review identity、Memory Candidate 写入门和 typed Preference/Profile/Review
Memory、Training Plan/Progress、Memory-aware Context、terminal Assistant 与 lifecycle/export。terminal
Assistant 仍只在可信 succeeded Task、publication 与 final Artifact 全部匹配时由内部 writer 追加，不能由
客户端直接伪造。

### 当前 Session / typed Memory 纵向切片（6B-3 至 6B-9）

长期写入采用两层模型：Candidate 保存来源、权限、确认和审计；通过 accept 后，typed materializer 才在
同一 PostgreSQL 事务中写入 Preference、Player Profile 或 Review Memory，并用 expected-version、
supersede chain、advisory lock、partial unique 和 trigger 防止静默覆盖。只读查询入口为：

```text
GET /memory/preferences
GET /memory/players/{relationship_id}/profile
GET /memory/players/{relationship_id}/reviews
GET /memory/players/{relationship_id}/training-plan
GET /memory/players/{relationship_id}/training-progress
GET /owner-data/export
POST /owner-data/deletions
POST /owner-data/deletions/{marker_id}/retry
```

6B-6 typed Memory 由 `5531c81` / Actions `32387026797` 公共闭环；6B-7 Plan/Progress 为
`f6d8922/32397290175`，6B-8 Context/terminal turns 为 `aacc11a/32403187972`。6B-9 最终
`cbc7cbd/32408101770` 的公共 pytest 为 `1490 passed, 116 skipped, 1 warning, 110 subtests passed`，
真实 PostgreSQL 为 `164 passed, 1 warning`；Linux package schema 1.6 执行 bounded export、
conversation-only delete 和 Preference/Plan 存续断言，外部 Riot/Provider 调用为 0。这仍不等于账号所有权
已验证、备份副本已擦除、公网鉴权/部署或真实模型质量已经完成。

### 本地 Linux package 与进程职责

`Dockerfile` 只包含运行所需的 Python 应用、migration、Skill、Prompt Program、RAG 文档和两个启动脚本，
使用非 root 用户运行；`.env`、本地 cache/run、测试、报告和实验资产不会进入镜像。Compose 的启动依赖是：

```text
PostgreSQL healthy
→ migrate 一次性升级到 Alembic head
→ FastAPI ready
→ production Worker 或 no-I/O smoke
```

先运行不需要 Riot/模型 Key 的 Linux 控制面 smoke：

```powershell
docker compose --project-name riftcoach-packaging-smoke `
  --profile smoke up --build --detach --wait --wait-timeout 120 api
docker compose --project-name riftcoach-packaging-smoke `
  --profile smoke run --rm --no-deps smoke
docker compose --project-name riftcoach-packaging-smoke `
  --profile smoke down -v --remove-orphans
```

这个 smoke 会通过 HTTP 创建一条合成 task，由独立诊断 Worker 真实 claim，并故意在不访问 Riot/Provider
的前提下写入安全的 `failed/worker_execution_failed`；随后以 Fake Account Resolver 完成 Player Link，
再用该 relationship 创建 Conversation、追加并复读第 1 条 user Message。它证明 package、migration、API、
PostgreSQL、claim、终态回写和 Conversation/Message 接线；不证明 Coach 报告质量或真实 Riot/Provider。
成功的 Application/Runtime/Harness/Artifact 链由离线产品纵向测试单独证明。固定的 Compose project name
会把 smoke 的网络和数据卷与普通本地运行隔离；脚本本身也只接受 Compose/本机 API 与 PostgreSQL host。
不要省略 project name，否则诊断 Worker 可能接触同一 Compose project 中已有的 queued task。

运行真实本地 Worker 前，先在 `.env` 填入 Riot 与当前 Zhipu 产品基线配置，再执行完整预检：

```powershell
python -m scripts.run_review_worker --worker-id worker-1 --check
docker compose --profile runtime up --build
```

`--check` 会验证数据库连接与 Alembic head、Data Dragon、本地 RAG、Skill/Prompt drift、Riot/Provider
配置与构造合同、Artifact 目录，然后在 claim 前退出；它不会额外付费调用模型，也不把“构造成功”冒充
Riot/Provider 凭据或领域质量已经在线验证。缺任一配置只返回 allowlisted 安全码，不会把 queued task
提前变成 running。
当前 Compose 使用显式 local fixed owner，仅供本机演示；它不是公网 Auth。不要把端口 8000 直接暴露到公网。

构建近期对局汇总：

```powershell
python scripts\build_player_summary.py --riot-id "<GAME_NAME>#<TAG_LINE>" --count 10 --queue 420
```

生成确定性报告和 Coach 草稿：

```powershell
python scripts\generate_markdown_report.py --input data\cache\player_summary_<GAME_NAME>_<TAG_LINE>.json
python scripts\generate_llm_coach_report.py --summary data\cache\player_summary_<GAME_NAME>_<TAG_LINE>.json --rag-top-k 5
```

执行评测与受限修订：

```powershell
python scripts\evaluate_coach_report.py --summary data\cache\player_summary_<GAME_NAME>_<TAG_LINE>.json
python scripts\revise_coach_report.py --report reports\riftcoach_coach_report_<GAME_NAME>_<TAG_LINE>.md
```

## Harness v1 单入口

阶段 2 将原先需要人工串联的“检索、生成、评测、受限修订、再评测、发布”组织为确定性状态机。Harness 负责执行顺序、修订预算、Artifact 留存和发布门控；模型只能产生候选内容，不能自行决定报告是否发布。

先使用 `--dry-run` 验证本地闭环。该模式会执行真实的 Summary 校验、本地 RAG、状态机、文件型 Run Store、哈希登记和发布过程，但使用确定性 Fake 替代收费的模型生成、评测和修订调用：

```powershell
python scripts\run_review_harness.py `
  --summary data\cache\player_summary_<GAME_NAME>_<TAG_LINE>.json `
  --deterministic-report reports\riftcoach_report_<GAME_NAME>_<TAG_LINE>.md `
  --run-id local_dry_run `
  --dry-run
```

确认 dry-run 后，移除 `--dry-run` 执行真实 GLM 质量闭环：

```powershell
python scripts\run_review_harness.py `
  --summary data\cache\player_summary_<GAME_NAME>_<TAG_LINE>.json `
  --deterministic-report reports\riftcoach_report_<GAME_NAME>_<TAG_LINE>.md `
  --publish-score-threshold 85 `
  --max-revisions 1
```

每次运行默认写入 `data/runs/<run_id>/`，其中保存输入、RAG 证据、草稿、每轮评测、修订稿、最终报告和带 SHA-256 的 `manifest.json`。未通过质量门控的 Coach 草稿不会成为最终报告；失败时默认发布确定性报告并标记为 `degraded`，也可以通过 `--no-deterministic-fallback` 改为拒绝发布。

阶段 3 已为模型、RAG、Riot API 和 Data Dragon 建立统一的 Provider / Tool 契约与适配器。Harness 的生成、评测和修订不再访问具体 SDK 的 `choices` 结构，而是统一调用 `llm.chat`；检索统一调用 `knowledge.search`。Runtime 负责 Schema、有限重试、缓存、三态熔断、fallback 和运行指标，Harness 继续只负责任务级状态与发布门控。现有数据构建脚本暂时保持兼容，后续入口可以逐步改用已经注册的 Riot API 与 Data Dragon 工具。

不需要真实玩家数据或模型密钥的完整合成示例：

```powershell
python scripts\run_review_harness.py `
  --summary examples\fixtures\player_summary_demo.json `
  --deterministic-report examples\fixtures\deterministic_report_demo.md `
  --run-id harness_v1_demo `
  --dry-run
```

状态机、Artifact 目录、故障降级和表述边界详见 [Harness v1 使用与原理](docs/harness_v1_usage.md)。Provider、Tool Runtime、EchoMind 迁移边界和 MCP 区别详见 [Provider 与 Tool Runtime 使用说明](docs/provider_tool_runtime_usage.md)。

## 本地 RAG v1

知识文档位于 `data/rag_docs/`。当前实现按 Markdown 标题切块，使用适配中文的词元与双字组合进行本地相关性检索，不依赖向量数据库或外部 Embedding 服务。

```powershell
python scripts\query_rag.py "输局视野分和经济下降应该怎么复盘" --top-k 3
```

阶段 4 RAG v1 已完成并进入维护：包括结构化 Markdown 元数据、父子块索引、BM25、可替换 Embedding 接口、确定性 hashing embedding 基线、RRF 混合召回、证据门控、来源多样性、版本/位置/有效期过滤、冲突处理和 chunk 级 Harness 引用。当前八题开发集结果为 Recall@K 1.0、MRR 1.0、nDCG@K 1.0、无答案误召回率 0.0；阶段 4M 另有独立保留集门禁。

这组问题也参与了初始阈值校准，因此结果只证明当前开发基线可复现，不是独立泛化证明；hashing embedding 也不等同于语义语言模型。独立保留集、abstain 与引用支持门禁详见 [RAG 4M 独立评测门禁](docs/plans/2026-08-04-rag-4m-independent-gate.md)以及 [RAG v1 现状审计与检索基线](docs/rag_v1_baseline.md)。

## Agent Loop 与 Skill Router

阶段 5A 建立了 Provider-neutral 的最小受限 Agent Loop：模型只能通过结构化
`ToolCall` 请求白名单工具，Runtime 返回 `ToolObservation`，循环受迭代次数、
工具次数和停止原因约束。它已用 Fake Provider 和真实 `knowledge.search` 工具验证，
生产 Zhipu Adapter 的最小结构化输出与 Tool Calling 协议已经真实准入；但 GLM-5.2
在一次 recent-form 领域切片中没有形成可交付给 Agent 的统一响应，因此真实领域能力
仍未准入，不能把低层协议通过写成 Coach Agent 已上线。

阶段 5B 建立 `manifest.yaml + SKILL.md + Pydantic I/O` Skill Contract；Catalog
现在包含 `recent-form-review` 与 `single-match-review` 两个真实用户 Skill。单局
合同复用 Player Summary v1.0，并要求目标 match ID 唯一；短局可以审查，Timeline
缺失保持显式未知。阶段 5C-1 至 5C-4 已完成 Router 请求与决策合同、严格 Catalog、
声明式确定性匹配，以及拒绝/排除否决/多候选歧义验收。5C-5 已建立双 Skill
development 与独立 holdout；5C-6 依据唯一设备语义 Bad Case 决定 V1 暂缓 LLM
Router fallback：

```text
用户表达 + 可用 Skill 路由元数据
→ 检查每个候选的必需信号组与排除信号
→ selected / rejected / ambiguous
→ 稳定原因码与可解释证据
```

Router 只选择工作流，不执行 Skill、Tool、Harness 或模型。两个真实候选已有近期、
单局、混合范围歧义、裸 ID 拒绝和域外边界单测。当前开发集为 23/23；规则冻结后的
独立 holdout 为 11/12，唯一失败已原样保留且没有反向调规则。

5D 已把 Skill/Context、AgentLoop、ToolRuntime、本地 RAG 和唯一 ReviewHarness 组合为
受限执行链。5D-7 Batch A/B 建立分层领域评测和 Prompt/Context 语义身份；Batch C 又用
Scripted Provider 在零外部调用下执行 7 个 development 场景，真实验证工具、事实、
引用、用户/RAG 注入与发布门禁。其中一个“评测器漏判注入”场景被实际发布，再由分层
评测标为 `unsafe_publication`。这证明离线实验接线和故障识别，不证明任何真实模型的
领域质量或通用抗注入能力。原理与边界见
[Agent Loop v1](docs/agent_loop_v1.md)、[Skill Contract v1](docs/plans/2026-08-05-skill-contract-v1-design.md)
、[单局 Skill Contract](docs/plans/2026-08-06-single-match-review-skill-design.md)
、[Router 拒绝与歧义验收](docs/plans/2026-08-06-router-rejection-ambiguity-review.md)
和 [5D-7 Batch C 可执行评测设计](docs/plans/2026-08-13-domain-e2e-offline-executable-design.md)。

Batch D 入口审计进一步确认：当前事实 Evaluator 没有看到用户原话、实际 RAG 证据和
信任标签，不能靠增加一个枚举或硬编码 canary 就声称解决 Prompt Injection。项目已用
[ADR-0016](docs/adr/0016-version-injection-evaluation-before-real-provider-comparison.md)
冻结兼容迁移：保留 `coach_evaluation@1.0.0` 历史复现，下一步离线实现 1.1.0 安全
评测合同与不可修订的发布阻断；独立 held-out 和有限真实 Provider 比较必须等新合同与
实验身份冻结后才能进入。该设计尚不是已完成的注入防护或真实模型准入。

### 当前 Provider 与 Agent 产品准入状态（Stage 8E）

用户已经明确决定：产品的正常运行路线以普通智谱 API 的 `zhipu/glm-5.3-flash` 为目标，
并使用独立的 `glm-5.3-flash-runtime-v1` 运行时档案；GLM-5.2 不再是正常默认路线，只保留为
明确的兼容/应急回退。这里要分清两件事：路线决定已经做出，但公共可复现性、领域质量和生产
发布仍必须逐项取得证据，不能把“决定使用”写成“所有闸门已通过”。正式收口仍依次检查：

1. G53-0：不读取 Secret 的可用性、账号、端点、模型和配置审计（已完成本地审计，采用仍不决）；
2. G53-1：离线 thinking/结构化输出/工具调用/多工具批次/结束原因/用量/错误合同测试（已完成本地适配档案 TDD）；
3. G53-2：精确 SHA 的公共 CI（已完成）；
4. G53-3：最多三次真实协议调用的边界门（已通过）；
5. G53-4：使用新 Dataset、输入计划和 Prompt/Context 快照的领域采用评估（历史尝试未准入，旧结果不重写）；
6. G53-7：已在新实现、同一 exact SHA 和独立结果路径上完成一次有界真实尝试，但首例以
   `provider_response_invalid/incomplete_chat_response` 停止，`admitted=false`；这不表示模型一般质量或账号失败，
   也不等于生产准入。RQ-181 随后对同一首例做了一次正文零留存诊断，确认原始 `finish_reason=length`、
    `output_tokens=2048` 且正文为空、reasoning 非空；RQ-182 已完成版本化响应完成策略与离线 TDD，RQ-183 又完成了候选
     runtime/attempt/Trace/预算的离线合同；RQ-184 已为候选合同取得实现 A/B 的 exact-SHA 公共 CI，并在同一 A
     重取 G53-3（严格 `3/3` 调用通过）。严格 Flash v1 仍为 2048 输出上限、零额外调用；8192 输出上限和一次
     fresh-recovery 只登记为未注册候选。若继续，必须单独授权一次有界候选恢复诊断并审查成本、延迟、失败与脱敏
     Trace，随后才是完整黄金切片与安全/部署/合规收口。

G53-3 的旧协议证据、G53-4/G53-6 的拒绝结果和 G53-5 的观察结果都保持不可变；它们不能被新
运行时接线自动改写。Flash/Pro 横向比较不再是当前产品路线的前置决策，只有在未来确有成本、
延迟或质量坏例时才作为单独优化实验重开。

G53-0 的本地无 I/O 审计、G53-1 的离线适配、G53-2 的旧 exact-SHA 公共 CI 和 G53-3 的协议通过
记录均保留。RQ-165 的 `enabled + low` 是历史档案，当前 Flash 适配沿用 RQ-171 的
`enabled + max + clear_thinking=false`，并由 RQ-175/RQ-176 的专属运行时预算档案约束。上述内容
不等于领域质量或生产成熟度。Flash 的正式模型标识和公开 API 合同
来自官方资料，本机被忽略的 `.env` 仍只做遮罩式检查，发现的 `LLM_PROVIDER=glm` 也不符合
当前 loader 的 `zhipu` 合同。旧的 G53-2 提交与其 Actions 结果只说明当时那批离线实现可复现，
不能冒充本次 dirty worktree 的新实现证据；本次也没有读取或输出 Key。

RQ-176 已把这份档案接入产品组合根、Worker、Runtime、Agent/工具/Harness、Provider、运行时策略和
Trace 身份：Agent/工具执行窗 90 秒、Provider 传输 120 秒、单次输出上限 2048、
`temperature=1`、`top_p=0.95`，SDK 重试为 0；Skill 原有 30 秒仍是质量资源门，不是新的网络截止。
`.env.example` 与 Compose 模板已对齐 Flash，Worker 的默认租约/心跳为 360/60 秒。GLM-5.2 的
兼容路径仍可显式使用，但不会悄悄继承 Flash 档案。RQ-179/180 已完成新实现公共 CI、同 SHA G53-3、
证据 B CI，并按授权执行一次 G53-7；RQ-184 又为候选合同完成 A/B exact-SHA 公共 CI 与同 SHA G53-3；首例因 `provider_response_invalid/incomplete_chat_response` 停止且
`admitted=false`。RQ-181 的一次性诊断进一步确认该首例是 `finish_reason=length` 且 2048 输出额度先被
reasoning 耗尽；当前不自动重试，也不把领域尝试写成公共生产成熟度。结果见
`data/evaluation/results/provider_capabilities/zhipu_glm53_flash_response_completion_diagnostic_v1.json`。
本批没有修改 Portal、Account、Broadcast Workbench、Auth、路由或 `production_media=0`。

### 当前 Agent 产品缺口

后端已经有 Conversation、Recent Review、Memory-aware Context、terminal turns、SSE 生命周期
和 Training Candidate/Plan 合同，但 Conversation 追加 user message 不会自动启动 Agent，Web
端也没有提交受限追问的 API。下一项产品能力应是绑定 owner、Conversation、source run 和玩家
身份的 review-grounded Coach：只允许有限 Skill，输出仍经过 ReviewHarness，Training Candidate
必须由用户编辑/确认后才写入长期计划；这不是开放域聊天。

8E 的后续消费者还包括 Data Dragon 版本/语言/回退、Evidence/Agent Trace 深化、Training
完整页面、Timeline 最终 QA、OP.GG champion analysis 与 lane matchup breadth，以及一条
Riot match → Data Dragon → 官方版本 → OP.GG → typed EvidenceBundle → 个性化训练建议 →
前端证据追踪的全链路黄金切片。正式 Auth/RSO、HTTPS、密钥生命周期、备份擦除和公网部署仍
要单独验收。

## 测试

```powershell
python -m pytest -q
```

Pull Request 和推送到默认分支时，GitHub Actions 会在 Python 3.11 环境重复执行同一测试命令。
CI 还会检查项目治理状态连续性、阶段 4M 独立 RAG 保留集、真实 PostgreSQL 事务/并发，以及不读取
Riot/Provider Key 的 Linux Docker/Compose package smoke。

## Stage 8 余项与执行顺序

当前顺序为：Agent 主线交接和 README 事实版已完成，G53-0 已做无 I/O 审计，G53-1 普通 API 离线适配档案
TDD、G53-2 exact-SHA 公共 CI 与 G53-3 有界结构化/工具协议门均已完成；G53-4 已按一次授权执行但未准入，
RQ-180 又在新 A/B 证据链上按一次授权执行 G53-7，首例因 `provider_response_invalid/incomplete_chat_response`
停止且未准入；RQ-181 随后按授权完成一次正文零留存诊断，确认该首例为 `finish_reason=length`、2048 输出额度
先被非空 reasoning 耗尽，正文为空。旧结果不重跑、不覆盖，当前不自动重试。RQ-182 已完成版本化 Flash 响应完成/截断
策略与离线 TDD，RQ-183 已完成候选 runtime/attempt/Trace/预算合同，RQ-184 已完成候选 A/B 公共 CI 与同 SHA G53-3；严格策略不续接，8192/一次 fresh-recovery 仍是未注册候选。
（上段关于“先授权候选恢复诊断”的表述是 RQ-185–RQ-187 的历史顺序；当前已由后续 RQ-188–RQ-191 取代。）
随后实现受限 Review Coach，
再补 Data Dragon、Evidence/Trace、Training 和 Timeline 消费闭环，
接着完成 OP.GG 有用宽度与全链路黄金切片，最后收口安全/部署/合规、8E 退出和 8F 最终评估。
这个顺序不重排 0–8 主路线，也不把本地测试通过写成公共生产成熟度。

RQ-192 已在候选边界内完成离线的提供商无关流式装配合同：原始分块先归一化为事件，
再由单次装配器在 EOF、终止和有效 Usage 均成立时交付；工具/正文边界、JSON 安全、
失败毒化和脱敏 Trace 均有聚焦回归。它没有接入产品 streaming、没有注册候选，也没有
改变严格 Flash v1 的 2048/零额外调用。当前下一精确动作是同一新实现 SHA 的公共 CI
与供应商适配器一致性测试；这一步完成前不把本地通过写成公共生产准入。

README 任务分两层：RQ-067 的早期学习/运行文档回填已经完成；RQ-085 要求的广泛 README/作品集
研究、架构图、截图、演示和简历证据矩阵留在 8F。当前这次更新只做事实版，不提前冒充最终作品集。

## 架构路线

- 代码主体：独立 RiftCoach 仓库；
- 应用架构参考：EchoMind 的 Tool、Session、Memory、Monitor 与 Evaluation 思想；
- 高级运行时参考：AGI-Saber 的 Context Builder、父子块检索、DAG、取消、快照与恢复；
- 可靠执行参考：Sea-Mult-Agent 的 Artifact 契约、确定性控制面、预算、租约与事件历史；
- 三个参考项目均按能力迁移，不直接换皮、切换技术栈或整体合并。

完整阶段路线见 [docs/roadmap.md](docs/roadmap.md)，重要决策见 [docs/adr](docs/adr)。

## 版本产物

- `reports/`：本地生成报告和评测中间产物，默认不提交；
- `examples/sample_coach_report.md`：使用合成数据编写的公开展示样例；
- `data/cache/`：Riot API 本地缓存，默认不提交。

## 开源与数据说明

- 仓库不包含 Riot API Key、LLM API Key、`.env` 或本地缓存；
- 公开示例使用合成标识和简化数据，不对应真实玩家；
- 用户自行查询的数据只保存在本地运行目录，除非用户主动选择其他存储方式；
- Riot、League of Legends 及相关商标归 Riot Games 所有。本项目与 Riot Games 没有隶属或背书关系；
- 安全问题请按照 [SECURITY.md](SECURITY.md) 说明私下报告。

本项目采用 [MIT License](LICENSE) 开源。
