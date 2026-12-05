---
title: 附录 C · 术语表
updated: 2026-12-04
tags: [appendix]
---

# 附录 C · 术语表

> [← 返回目录](../README.md)

> [!IMPORTANT]
> **这张表分两层，用法不同。**
>
> - **第一性术语（下面 5 个分区，建议背下来）**：跨工具、跨厂商、跨年份长寿的概念——致命三角、Blast Radius、Reversibility、Step Budget 这类是基石，工具换代它们也不变，值得真正记进脑子。
> - **当前产品 / 参数名词（文末单列，查用即可）**：具体模型名、档位、默认参数行为——随厂商版本月度漂移，**不要背**，用到时查、并以厂商官方文档为准。这一层带 🕒 快照标记，标注的数字只是当期量级。

## 大模型基础

| 术语 | 含义 |
|---|---|
| Token | 模型的最小处理单位。英文约 0.75 词/token；中文通常每字 1-2 个 token——tokenizer 差异大，中文友好的 tokenizer 可低至 1 token/字以下，分厂商数字见 [科学 04](../科学/04-Tokenization的坑.md) |
| Tokenizer 代际差异 | 同一厂商不同代模型可能换 tokenizer，相同字符的 token 数会变，按 token 计账时要对每代单独估。例（2026-07 快照 🕒，详见 [科学 04 · §5](../科学/04-Tokenization的坑.md)）：Claude Opus 4.7 起换了新 tokenizer，1M context 对应 ~555k 词，而同 1M context 的 Sonnet 4.6 对应 ~750k 词——意味着该历史算例中 Opus 4.7 / 4.8 的 token 体积比 Sonnet 4.6 大约 1.35× |
| Context Window | 一次对话能容纳的最大 token 数 |
| System Prompt | 贯穿整个对话的指令 / 规则 |
| Temperature / top-p | 控制输出随机性的采样参数 |
| Tool Use / Function Calling | LLM 返回结构化"工具调用"请求，由宿主代码执行并回灌结果 |
| Streaming | Token 逐个返回的输出模式 |
| Reasoning / Thinking Budget | 推理时让模型"多想一会"的预算控制，通常会增加延迟和 token 成本 |
| QAD（Quantization-Aware Distillation）| 在量化条件下用高精度教师训练学生，以恢复部分损失；仍需检查弃答、停止与完整成本，不等于 QLoRA。见[科学 03 §4.6](../科学/03-Quantization为什么有时坏.md#46-qad恢复任务分数还要检查行为) |
| 块扩散草稿（Block Diffusion Drafting）| 并行提出一块候选 token，再由目标模型验证的投机解码路径。正确实现的精确采样保持目标分布，不保证答案正确；代表机制见[深入 01 §4.6](../深入/01-首包延迟与吞吐的影响因素.md#block-diffusion-drafting) |
| 精度（精度位数 / Precision） | 每个模型参数占多少字节，直接决定显存占用和带宽需求：**fp32 = 4 / bf16 = 2 / fp16 = 2 / int8 = 1 / int4 = 0.5** 字节。例：70B bf16 ≈ 140GB；70B int4 ≈ 35GB |
| 开放权重（Open-Weight） | **权重文件可下载、可自托管、可微调，但训练数据与训练代码通常不公开——所以它不等于"开源"**。模型可得性是一条三段光谱：**闭源 API**（只给一个 endpoint）→ **开放权重**（给权重文件，多附厂商自有许可证）→ **完全开源**（权重 + 数据 + 训练代码齐备、OSI 认可的许可证，实际极少）。日常说的"开源模型"绝大多数落在中间这段，本书统一用**开放权重**指它。对 SRE 有两个直接后果：① **许可证是注册表字段，不是法务细节**——同样叫"开源"，能否商用、能否用输出训别的模型、派生模型是否必须改名，差别很大（分级见 [深入 15 · §2.1](../深入/15-模型注册表与上线流程.md)）；② **权重开放 ≠ 可复现可审计**——拿不到训练数据，合规审计只能答到"线上跑的是哪个权重版本"，答不到"这条用户数据训练过吗"（对照 [深入 14 · §3](../深入/14-微调作为运维对象.md) 自训模型的责任边界）|

## 检索与记忆

| 术语 | 含义 |
|---|---|
| Embedding | 把文本映射为向量，用向量距离衡量语义相似度 |
| RAG | Retrieval-Augmented Generation，检索后生成 |
| Context Engineering | 将上下文窗口当作有限资源进行设计的学科 |
| Memory Representation（记忆表示） | 持久记忆四组件之一：把笔记与源文档整理成相互链接的知识页（项目 Wiki、架构与决策记录），承担跨文档的定位与关联。它是**有损派生视图**，会与原始文档漂移；单独使用时检索得分可能低于纯搜索，价值来自与搜索组合。四组件的分工见 [深入 08 · §1](../深入/08-大模型的记忆是怎么回事.md) |
| Dreaming（离线整合） | 把记忆整理从任务执行期挪到空闲期的批处理作业：回看 transcripts 与笔记，提炼规则、纠正错误、维护结构化知识，并把要点提升进下次注入上下文。工程上先当批处理管——算力预算、重跑幂等、版本回滚、变更可见、触发条件。见 [深入 08 · §4.7](../深入/08-大模型的记忆是怎么回事.md) |

## 可靠性与可观测性

| 术语 | 含义 |
|---|---|
| TTFT | Time To First Token，推理服务延迟的关键 SLI |
| Prefix Caching（前缀缓存） | 推理引擎按 token 前缀哈希匹配，命中即复用已算好的 KV cache、跳过重复 prefill。自建侧 vLLM（block 级哈希）与 SGLang（RadixAttention）默认开启；托管 API 侧是同一机制的另两层产品化，失效七形态见 [深入 02](../深入/02-Prompt-Caching原理.md)。可观测信号：同前缀二次请求 TTFT 断崖下降、`prefix_cache_hit_rate` 上升。亲手实验见 [贯穿部署线 · Stage 4](../练习/贯穿部署-H20推理服务.md) |
| Silent Degradation | 指标全绿但系统已经数学出错的静默故障 |
| Environment Drift（环境漂移）| 同一套系统换个环境（客户内网 / 区域 / 租户）行为就变、症状同样"全绿却偷偷掉"的故障。它是"行为漂移"的**空间维**，与 Silent Degradation 的**时间维**互为孪生；根因是两个环境的配置从一开始就分叉，靠跨环境黄金脚本回放（parity）而非 canary 抓。详见 [深入 30](../深入/30-环境漂移与配置可移植.md) |
| Judge Model | 用模型评估另一个模型输出质量的评估方法 |
| Data Flywheel | 生产 trace → 标注 → eval → 改进 → rollout 的反馈回路 |
| Outcome（业务结果事件）| 来自业务系统或获准反馈的结果，可延迟出现并关联多个运行；按业务对象去重，保留来源、窗口与修订。模型 judge 标签只是代理信号。见[第 8 章](../知识/07-质量可观测性与DataFlywheel.md#trace-outcome-contract) |
| Assertion Battery | 任务专属的硬规则校验集（替代"全局幻觉率"这类不可操作指标） |

## 自治与安全

| 术语 | 含义 |
|---|---|
| Lethal Trifecta | 私有数据访问 + 不受信输入 + 外泄通道三者共存的危险组合（Simon Willison 原版三条腿）。工具访问不是独立的一条腿，而是放大器——同时加宽不受信输入的入口和外泄通道的出口。详见 [第 6 章](../知识/06-AI自治与上下文架构约束.md) |
| Capability-scoped Credentials | 权限按操作范围细分、最小化的凭证 |
| Proactive Agent（主动 Agent）| 由事件或获准日程唤醒，并判断是否需要进一步工作的 Agent；唤醒、行动与通知分别受契约约束，正确沉默也需证据。见[第 6 章](../知识/06-AI自治与上下文架构约束.md#proactive-agent-contract) |
| Blast Radius | 一个操作失败时可能影响的范围 |
| Reversibility | 操作可回滚的程度，自治分级的核心判据 |
| Agent | 带工具的模型泡在"提出动作 → 执行 → 回灌结果"的循环里，直到任务完成或触达预算/轮数上限。构成上 **Agent = 模型 + Harness**（见下一条 / [第 6 章](../知识/06-AI自治与上下文架构约束.md)）——能力与边界由 Harness 决定，不由 prompt 决定 |
| Harness（宿主运行时） | 包在模型外面、把工具调用意图变成受控系统动作的那层：负责工具注册、权限执行、沙箱/egress、上下文管理、审计与预算/中断。模型负责"提出下一步"，harness 负责"决定下一步是否被允许"。Agent 的真实安全边界在这里，不在 prompt 里。此为运行时/执行边界视角；从组装视角看，harness = 系统提示 + 工具与权限 + 记忆 + 子 Agent + 验证回路，即 **Agent = 模型 + Harness**，两视角的调和见 [第 6 章](../知识/06-AI自治与上下文架构约束.md) |
| Canonical Schema（内部规范协议） | 多上游网关自定义的统一请求/响应结构。各厂商协议先经 provider adapter 翻译成它，再对外暴露。原则是字段取"所有上游的并集，不是交集"。作用是把"调用方 × 模型厂商"的 M×N 份适配胶水塌成 M+N（同 MCP 之于"应用 × 工具"），详见 [深入 17 · §3.1](../深入/17-LLM网关的SRE视角.md) |
| Async Subagent / 在途任务句柄 | 把子任务放到编排器之外的后台运行，编排器立即拿回一个可寻址的句柄（ID），再通过 start / check / update / cancel / list 管理。关键变化是"等待"从一次阻塞调用变成需要持久化的状态：句柄要跨编排器重启有效，汇报要幂等，恢复要先核对外部副作用再决定是否重跑。见 [第 7 章 · 异步委派](../知识/从链到图-多智能体系统的可靠性.md#async-delegation) 与 [事故模式 17](../深入/10-AI系统事故模式库.md#pattern-17--async-delegation-replay异步委派重复执行) |

## 架构

| 术语 | 含义 |
|---|---|
| MCP（Model Context Protocol） | Anthropic 开源的上下文接入标准协议：写一次 MCP Server，任意支持 MCP 的客户端都能用它暴露的工具 / 资源 / 提示。把"应用 × 工具"的 M×N 份集成胶水塌成 M+N——和网关 canonical schema 是同一形状的两层（工具层 vs 模型厂商层，见 [深入 17 · §3.1](../深入/17-LLM网关的SRE视角.md)）。也是供应链攻击面，见 [深入 07](../深入/07-Agent-Prompt-Injection红队实战.md) |
| Compound AI System | 由多步推理、工具调用、检索组成的复合系统 |
| Step Budget | 工作流可观察步骤、循环、总调用与耗时等执行预算；不是模型内部思考 token 的统一换算 |
| Verifier / Gate | 在链路中插入的校验节点，用于截断错误累积 |
| 能力脚手架 vs 可靠性脚手架 | 前者补任务能力，后者落实权限、预算、审计等控制。<br>同一组件可兼具两种职责；模型改进后，删除前仍需分别验证收益与控制，见[第 13 章 · §1](../架构/03-架构师的决策框架.md) |
| 并行维度（TP / PP / EP / DP） | 把单卡装不下的大模型摊到多卡的四种切法：**TP**（张量并行，切层内权重、降单请求延迟、每 token 多次 all-reduce、只能待 NVLink 域内）、**PP**（流水线并行，按层分段、跨节点装大模型、有流水线气泡）、**EP**（专家并行，MoE 专用、把专家摊到多卡、每 MoE 层 all-to-all）、**DP**（数据并行，整个单元复制、加吞吐但不省显存）。铁律：`总卡数 = TP×PP×DP`；EP 不是再乘的第五维——MoE 的专家在既有 DP×TP 的同一批卡上重新摊开（如 DeepSeek decode 的 144 卡：attention 走 DP144、路由专家走 EP144）。TP 在节点内、PP/DP/EP 跨节点。详见 [深入 20](../深入/20-单卡装不下的大模型分布式推理.md) |
| PD 解耦（Prefill/Decode Disaggregation） | 把 prefill（吃算力、容忍延迟）和 decode（吃带宽、延迟敏感）放到两个独立 GPU 池，各用最合适的硬件与并行度，中间传 KV cache。目标是 **goodput**（同时满足 TTFT 与 TPOT 两个 SLO 前提下的每卡有效请求数），而非裸吞吐。详见 [深入 20 · §4](../深入/20-单卡装不下的大模型分布式推理.md) |
| 互联带宽层级 | 多卡推理的物理地基：**HBM（卡内，TB/s）≫ NVLink/NVSwitch（节点内，百 GB/s 级）≫ InfiniBand/RoCE（跨节点，~50 GB/s/卡）≫ 以太网**。每降一层掉约一个数量级，决定了每种并行"能跨多远"。数字快照见 [深入 20 · §1](../深入/20-单卡装不下的大模型分布式推理.md) |
| Prompt Registry | 管理 prompt 工件生命周期的"包管理器"：**稳定标识符 + 不可变版本 + 可移动指针（label）**——发布 = 移动指针、回滚 = 指针移回。发布单元是"模板 + 模型版本 + 采样参数 + 工具 schema"（四联版本绑定 Prompt/Model/Embedding/Judge 的 prompt 侧）。详见 [深入 21](../深入/21-Prompt作为运维对象.md) |
| 回放评审（Backtest） | 从生产 trace 采样真实请求，用候选 prompt / 模型版本重跑并与当前版本成对比较的发布前评审——"用昨天的真实流量预演明天的行为"。详见 [深入 21 · §4](../深入/21-Prompt作为运维对象.md) |

---

## 当前产品 / 参数名词（2026-08 快照 🕒）

> [!WARNING]
> 这一层是**查用即可、不要背**的快变信息：模型名、档位、默认参数行为随厂商版本月度漂移。下表是 **2026-08-23 快照**，实际选型 / 调用前以厂商官方文档为准。完整选型口径见 [深入 12 · 三大模型系列使用指南](../深入/12-Claude-GPT-Gemini三大模型系列使用指南.md)。

| 术语 | 含义 |
|---|---|
| Claude Opus / Sonnet / Haiku | 复杂工作 / 平衡主力 / 高频轻量的模型线。当前型号、默认 effort 和价格查 [深入 03 §3.1](../深入/03-模型与工具场景化最佳实践.md)，不要将旧型号默认值套给新型号。 |
| Claude Fable / Mythos | Fable 是高难推理与长程 Agent 模型线；Mythos 的可用性需按官方授权核验。具体代际见 [深入 03](../深入/03-模型与工具场景化最佳实践.md)，不把旧研究分支状态泛化到所有新版本。 |
| GPT flagship / mini / nano / reasoning | OpenAI 的能力 / 成本分层；当前 Astra / Sol / Luna 与历史 mini / nano 命名并存。型号与支持的 effort 档查 [深入 03 §3.2](../深入/03-模型与工具场景化最佳实践.md)。 |
| Gemini Carbon / Neon / Hydrogen / Flash-Lite | Google 当前任务档位名称；旧 Pro / Flash 和已弃用 Argon 要分别核验生命周期。名称不保证参数或缓存兼容。具体型号、窗口、弃用路由与价格查 [深入 03 §3.3](../深入/03-模型与工具场景化最佳实践.md)。 |
| Computer Use Preview | 模型通过工具操作浏览器 / 桌面的能力，具体型号与 Preview 生命周期分别核验。旧 Gemini 2.5 Computer Use Preview 已关停（见深入 03）。必须防御私有数据、不受信输入和外泄通道组成的致命三角。 |
| `effort` 参数（reasoning effort） | 控制推理投入的参数概念；各厂商字段、可用档位和默认值不同，不能统一硬编码。换型时重新测质量、延迟、token 与缓存；当前契约见 [深入 12](../深入/12-Claude-GPT-Gemini三大模型系列使用指南.md)。 |
| Messages API / Responses API / Chat Completions | 当前三种主流 LLM 调用协议：Anthropic **Messages API**（block-structured、默认无状态、`tool_use`/`tool_result`、`stop_reason`）；OpenAI **Responses API**（OpenAI 新项目推荐的统一 agentic 面，input/output item、内置工具、remote MCP、可选状态延续）；OpenAI **Chat Completions**（经典兼容层，`messages`/`choices[]`/`finish_reason`/`tool_calls`）。差异不只在字段名，更在状态、工具循环、流式与计费语义，详见 [深入 17](../深入/17-LLM网关的SRE视角.md) |
