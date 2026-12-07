---
title: 深入 05 · LLM 推理服务的容量规划
updated: 2026-12-06
tags: [deep-dive, capacity-planning, inference, gpu]
---

# 深入 05 · LLM 推理服务的容量规划

> [← 返回目录](../README.md)  ·  相关：[深入 01 · TTFT 与吞吐](01-首包延迟与吞吐的影响因素.md)  ·  [深入 02 · Prompt Caching](02-Prompt-Caching原理.md)

给 SRE 架构师用的工程手册。传统 web service 的容量规划（QPS × 平均处理时间 = 核数）在 LLM 推理上**完全不够用**。这篇告诉你为什么，以及怎么算。

---

## 0. 先看三个翻车现场：传统办法为什么不灵

如果你第一次给 LLM 推理做容量规划，**有八成概率会踩到下面至少一个坑**。先看三个真实事故的简化版，再讲为什么。

### 现场 1：用传统并发公式算 GPU

团队要上线一个 70B 模型的客服助手。SRE 拿出传统容量公式：

> `并发数 = QPS × 平均处理时间 = 20 × 3s = 60`

按 60 并发买了 4 张 H100。**上线第一天就崩**。

**真相**：60 个并发在 LLM 里**根本装不下**。每个用户的对话历史要占 KV cache（4k context 约 1.3 GB），60 并发 = 78 GB——单张 H100 总共 80 GB HBM，**全部拿来装用户 cache 还差点**，更别说还要塞下 140 GB 的模型权重（要分 2 张卡才跑得动）。

实际能服务的并发是 **8–12**——按 60 规划，多买了 5 倍硬件，能跑的只有 1/5。

### 现场 2：按"平均输入"做容量

监控显示"平均输入 5k token"。SRE 按这个数算：每张 H100 跑 70B 能服务 8 个并发——够用了。

**上线两周风平浪静，第三周下午突然全部超时**。

**真相**：平均 5k 来自一个 U 形分布——95% 的请求是 1k–3k 的短问答，**5% 是 50k+ 的长文档分析**。这 5% 长请求每个独占 17 GB KV cache，**把 GPU 显存挤爆触发 preemption（抢占）**——短请求被驱逐重算，整个服务雪崩。

**按平均值做规划 → p99 必爆**。

### 现场 3：用 QPS 做限流

网关限流设了"每用户 100 RPM"。一个用户从平时发 200 token 的小问题，突然开始上传 200k 的合同做摘要。

QPS 没变（还是每分钟 100 次），**但每分钟的 token 流量翻了 1000 倍**。上游 KV cache 30 秒内打满，所有用户的请求开始 5xx——而**网关上的限流指示灯还是绿色**，因为 RPM 没破。

**真相**：QPS 在 LLM 里是个**误导性极强**的指标。同样的 QPS，token 流量可以差 1000 倍。光盯 QPS 等于蒙眼开车（限流抽象的正解见 §6 陷阱 5 · inflight token budget）。

### 三件事的共同根因：LLM 容量规划是个新学科

三个翻车都指向同一件事：**LLM 推理的资源约束和传统 Web 服务不是一回事**。

传统服务：**QPS 是主变量，CPU 和内存是资源**——`并发 = QPS × 处理时间` 是它的核心公式。

LLM 推理：**显存、带宽、算力三者共同约束，并且 prefill 和 decode 两阶段完全不同**——一个公式覆盖不了。

| 维度 | 传统 Web Service | LLM 推理服务 |
|---|---|---|
| 主要资源 | CPU / 内存 | GPU 算力 + HBM + HBM 带宽 |
| 处理时间 | 稳定（ms 级） | 变化 10–1000×（prefill 3s vs decode 300ms）|
| 请求形态 | 固定大小 payload | Token 数可以差 1000× |
| 批处理 | 没必要 | **必须**（continuous batching）|
| 容量建模 | `concurrency = QPS × avg_latency` | 三角约束（见 §1） |

> [!WARNING]
> 只用传统 Web 容量模型算 GPU 集群容易产生数量级误差，因为它忽略了 token 长度、prefill/decode 分工和 KV cache。误差幅度取决于 workload，不能预设固定的 3–10 倍。

剩下的内容回答三个问题：

- 三个资源是怎么互相挤占的？（§1 三角约束 + §2 KV cache 公式）
- 怎么精确算 prefill 和 decode 各自的极限？（§3 worked example + §4 prefill/decode 分开算）
- 怎么把这些数字落到 autoscale 和限流里不踩坑？（§6 autoscaling 陷阱）

§7 给一个完整 worked example，把所有公式串起来。

---

## 1. 三角约束：HBM × Context × 并发

GPU 推理的三个主要资源互相约束：

```mermaid
flowchart TD
    H[HBM 显存<br/>装模型权重 + KV cache + activation]
    C[Context 长度<br/>KV cache 按 token 线性增长]
    Q[并发<br/>同时活跃的请求数]

    H <-.任二增 第三必减.-> C
    C <-.任二增 第三必减.-> Q
    Q <-.任二增 第三必减.-> H

    style H fill:#fef
    style C fill:#fef
    style Q fill:#fef
```

- **HBM 显存**：装模型权重 + KV cache + activation buffer
- **Context 长度**：每个活跃请求占的 KV cache 随输入 token 数线性增长
- **并发**：同时活跃的请求数

**三角规则**：在硬件和 SLO 固定时，提高 context 或并发会挤占同一显存预算；具体能否同时增加，要由 KV cache、调度和实测吞吐共同确定。

### 举个直观例子

- 在 H100 上跑 70B bf16，模型权重占 140GB
- H100 有 80GB HBM → **单卡装不下**，需要 TP=2（两卡共享 140GB 权重，剩余显存放 KV cache）
- 假设每请求 context 为 2,048 Token，KV Cache 约 0.671 GB/请求（用 §2 的公式可复算）
- 两卡剩余显存扣掉 activation 等预留后约 12 GB（逐项账见 §3）÷ 0.671 GB，向下取整为 **17 个并发请求**
- 如果 context 升到 32k，KV Cache 约 10.737 GB/请求 → **并发跌到 1**

这就是为什么**"1M context"在实际部署中基本用不满**——显存扛不住。

---

## 2. KV Cache 占用：精确公式

同一 K/V 头维和精度贯穿各层时，使用以下逻辑载荷：

```
KV cache size per token
  = 2 (K + V)
  × num_layers
  × num_kv_heads
  × head_dim
  × bytes_per_element
```

注意是 `num_kv_heads` 不是 attention heads：MHA 模型两者相等；GQA 模型（Llama 3 等）的 KV heads 远少于 Q heads——这正是下面 TIP 讲的省钱秘诀。

### 典型模型的 KV cache 大小

| 模型 | 层数 | Q Heads | KV Heads | Head Dim | 每 token (bf16) |
|---|---|---|---|---|---|
| Llama 3 8B | 32 | 32 | 8 (GQA) | 128 | ~0.13 MB |
| Llama 3 70B | 80 | 64 | 8 (GQA) | 128 | 0.327680 MB |
| Llama 3 405B | 126 | 128 | 8 (GQA) | 128 | 0.516096 MB |
| GPT-NeoX 20B | 44 | 64 | 64 (MHA) | 96 | ~1.1 MB |

> [!TIP]
> **GQA（Grouped Query Attention）是 KV cache 省钱的秘诀**。Llama 3 用 `KV heads = 8`（不是 64/128），KV cache 立即缩 8-16×。其他模型可能使用 MQA、压缩 MLA 或混合布局。逐 rank 预算还需要核查分片、复制和物理分页。 [算力基础 · GQA、MLA 算例](../算力基础/13-KV-Cache.md)

### 一个 context 要多少显存

```
context KV = tokens × per-token size
```

以 Llama 3 70B、BF16 的 `327,680 B/Token` 直接计算，下列长度为 Token 个数。每个结果使用十进制 GB。

| Context 长度 | 每个请求的逻辑 KV |
|---:|---:|
| 2,048 | 0.67108864 GB |
| 4,096 | 1.34217728 GB |
| 32,768 | 10.73741824 GB |
| 131,072 | 42.94967296 GB |

---

## 3. 单实例极限（Worked Example）

### 场景设定

- 硬件：2× H100（TP=2，共 160GB HBM）
- 模型：Llama 3 70B bf16（140GB 权重）
- 目标：找到单实例最大并发

### 逐项计算

```
总 HBM          : 160 GB
模型权重        : 140 GB
预留（activation / CUDA context / framework buffer）: 8 GB
----------------------------------------------------
KV cache 可用    : 12 GB
```

**场景 A · 每个请求均已占用 4,096 Token。** 无共享时，`floor(12 / 1.34217728) = 8` 条。分页可以减少分配浪费。比较实测活跃数时，记录同一时刻的实际驻留长度与前缀复用。

**场景 B · 每个请求均已占用 32,768 Token。** 无共享时，`floor(12 / 10.73741824) = 1` 条。

**场景 C · 短长混合。** 若按请求分布假设 80% 为 2,048 Token、20% 为 32,768 Token，期望 KV 为 `0.8 × 0.67108864 + 0.2 × 10.73741824 ≈ 2.684 GB/请求`。`12 / 2.684 ≈ 4.47` 只反映平均负载。一条长请求加一条短请求能共驻，再来一条短请求时约 `10.737 + 2 × 0.671 = 12.080 GB`，已超过预算。

### 引入 Prefix Caching

以共享 14,000 Token 加每流独占 2,000 Token 为例。共享前缀的逻辑 KV 为 4.58752 GB，独占部分为 0.65536 GB/流。若实例内始终只有一份已完整复用的前缀，`floor((12 − 4.58752) / 0.65536) = 11`。实际还需为输出、分页和未命中前缀留空间，详细预算见 §7。

---

## 4. Prefill 和 Decode 容量要分开算

### Prefill 容量（Compute-bound）

4,096 Token 的 BF16 70B Dense 线性层工作量近似 `2 × 70 × 10⁹ × 4096 = 573.44 TFLOP`。用 H100 SXM BF16 单卡 `989.5 TFLOP/s` 归一化得到约 `0.580 s` 的理想时间，仅用于比较计算量。此模型的 BF16 权重需要多卡驻留。按 TP2 的理想算力总和得到约 `0.290 s` 的线性层下界，实测还包含注意力、通信和调度；容量取相同请求形态下符合 SLO 的 Prefill 速率。 [Roofline 算例](../算力基础/08-Roofline.md)

### Decode 容量（Bandwidth-bound）

假定 TP2 权重均分，每步将 140 GB 权重从显存流式读一次，理想带宽总和为 `2 × 3,350 GB/s`。忽略 KV、通信与其他开销，此路径约 `6,700 / 140 ≈ 47.9 步/s`。批内 8 个请求每步各生成一 Token，若又从显存读取 8 条 4,096 Token 的 KV，读取总量约为 `140 + 8 × 1.34217728 ≈ 150.74 GB/步`。理想约 `44.4 Token/s/请求`，全组约 `356 Token/s`。这组数字用于选压测起点，20 Token/s 的实际达标情况由测量确定。 [两阶段 SLI](../算力基础/12-Prefill与Decode.md)

### Prefill ≠ Decode 的意义

服务生命周期有两个阶段，**它们的瓶颈和可服务并发数不同**：

```mermaid
flowchart LR
    R[请求到达] --> P[Prefill 阶段<br/>compute-bound<br/>吃 GPU FLOPs]
    P --> D[Decode 阶段<br/>bandwidth-bound<br/>吃 HBM 带宽]
    D --> OUT[流式输出]

    P -.扩容路径.-> PE[加 FLOPs 大卡<br/>QPS 指标]
    D -.扩容路径.-> DE[加高带宽卡 / spec decode<br/>tokens/s 指标]

    style P fill:#fef
    style D fill:#efe
```

- Prefill 吞吐：QPS 级别
- Decode 吞吐：tokens/s 级别

**这就是为什么 2025-2026 推理服务走向 PD 解耦**（见 [深入 03 · 1.6](03-模型与工具场景化最佳实践.md#16-推理基础设施的三个关键演化) 与 [深入 20 · §4 PD 解耦](20-单卡装不下的大模型分布式推理.md)）：prefill 用大卡堆算力，decode 用高带宽卡堆带宽。

---

## 5. 请求形态的影响（重要但常被忽略）

不同业务场景的 token 分布完全不同：

| 场景 | 输入 token | 输出 token | 瓶颈 |
|---|---|---|---|
| Chat 短对话 | 500 | 300 | 均衡 |
| RAG 文档问答 | 8000 | 500 | **Prefill** |
| 代码生成（Claude Code）| 14000 | 2000 | **Prefill** |
| Agent 长任务 | 50000+ | 10000+ | **Decode + KV cache 压力** |
| 总结一本书 | 500000 | 2000 | **Prefill 极限，可能 OOM** |

**做容量规划前，一定要先搞清楚你的 workload 分布**。

### 实用方法：用 p50/p95/p99 而非平均值

如果用平均值（比如"平均输入 5k token"），你会因为**长尾请求**挤爆显存。

建议监控：

- `input_tokens_p50 / p95 / p99`
- `output_tokens_p50 / p95 / p99`
- `total_tokens_per_request_p99`

按 **p95 规划**，p99 作为 preemption 容忍边界。

---

## 6. Autoscaling 的陷阱

LLM 推理的 autoscaling **比 web 服务难 10 倍**。

### 陷阱 1：冷启动很长

- 70B 模型装载：**30s - 数分钟**（从对象存储）
- CUDA warmup + JIT 编译：**数十秒**
- 第一个请求延迟会被 HPA 的 "probe" 误判为"健康"

> [!WARNING]
> 不要用 HPA default。准备好：
>
> - 最小副本数 ≥ 2（避免 0→1 的超长冷启动影响用户）
> - `minReadySeconds` 和 `initialDelaySeconds` 足够长（>60s）
> - Model weight pin 在本地 SSD / NVMe cache

### 陷阱 2：扩缩容丢缓存

- Scale-down 把实例杀掉 → **prefix cache 全失**
- 新上来的实例 cache 是空的 → **cold period 成本飙升 3-5×**
- 业务高峰后的"凉下来"阶段特别疼

**缓解**：

- Scale-down 要慢（冷却期 10+ 分钟）
- Warm pool / sticky routing

### 陷阱 3：指标滞后

- CPU 利用率在 LLM 场景**没啥意义**（GPU 忙但 CPU 闲）
- 应该看：**GPU utilization、KV cache utilization、queue depth**
- 这些指标从容器内 exporter 拿到 Prometheus 有 30-60s 延迟

**按 queue depth 自动扩容**更有效，因为它直接反映"积压压力"。

### 陷阱 4：按 QPS 扩容很危险

QPS 相同，token 流量可能差 100×。举例：

- 100 QPS × 平均 500 token = 50k token/s
- 100 QPS × 平均 50000 token = 5M token/s（100×）

**按 token 流量规划**，不要按 QPS。

### 陷阱 5：在网关层仅用 RPM 限流，相当于没有实施容量保护

很多 LLM 网关（包括开源的几个流行实现）默认的限流单位是 **RPM/TPM —— 每分钟请求数 / 每分钟 token 数**，按用户、按 API key、按模型分开计数。这种限流**只能防爬虫和滥用**，不能防雪崩，原因有三：

1. **RPM 把不同形态请求当成一回事**——一个 200k context 的请求和一个 200 token 的请求，对上游 KV cache 的占用差三个数量级，但在 RPM 视角下完全等价。
2. **RPM 是"过去 1 分钟"的事后视角**——等 RPM 触发的时候，上游的 KV cache 已经爆了 30 秒。
3. **TPM 看似按 token 算，但用的是"已结束请求的 token 数"**——一个还在跑的、生成到第 5000 token 的长输出请求，根本不在 TPM 的分子里。

**正确的网关位限流抽象：inflight token budget**

把"当前所有还没结束的请求加起来一共占了多少 token"作为唯一的限流维度。它有三个特点：

- **实时**：每个请求开始时按 `len(input) + max_tokens` 预扣，结束时按实际用量结清。
- **可分桶**：每个上游通道维护一个 budget（总值 ≈ 上游侧 KV cache 容量 × 安全系数），通道之间不共享。
- **天然反压**：budget 用尽 → 新请求阻塞或拒绝（429），budget 不会受到"已完成请求的统计窗口"的延迟影响。

最小实现伪代码：

```
budget[channel] = 上游KV预算token数 × 0.8

on request:
  estimated = len(input_tokens) + request.max_tokens
  if budget[channel].try_acquire(estimated):
    forward upstream
    on stream_end:
      actual = input_tokens + completion_tokens
      budget[channel].release(estimated)
      budget[channel].adjust(estimated - actual)  # 还多领的 token
  else:
    return 429 with Retry-After
```

**两层限流的搭配**：

| 层 | 限流单位 | 防什么 | 在哪做 |
|---|---|---|---|
| 入口 | RPM / TPM | 滥用、爬虫、计费保护 | API key 维度 |
| 上游 | inflight tokens | 雪崩、KV cache 抢占、长尾延迟 | channel × 模型维度 |

**判据**：如果你的 LLM 网关只有 RPM/TPM 没有 inflight tokens，那就是没做容量保护。流量稍有形态变化（一个用户突然开始发 100k context 请求）就会冲垮上游，且事故曲线一定是"RPM 还没到限就先 5xx"的形态。

---

## 7. Worked Example：SRE 事故助手的完整容量规划

> 本节用[贯穿项目 · SRE 事故助手](../练习/贯穿项目-SRE事故助手.md)作为完整案例，把前面 §1–§6 的公式串起来。读完这一节你应该能给自己的系统填出同样一张表。

### 场景设定（来自贯穿项目）

- **用户**：公司内部 100 名 SRE，覆盖 3 个时区轮值
- **典型一次交互**：粘贴一段告警 / 日志 → Agent 调 2-4 个只读工具（查 metrics / 查依赖 / 查历史事故） → 给出诊断 + runbook 链接
- **请求形态**（教学输入，以下 `k` 表示 1,000 Token）
    - 输入总长度 ~16k token，由两部分组成：

        - **共享前缀**：14k token（system prompt 2k + 工具描述 3k + runbook 索引 9k）——所有用户、所有工具循环轮次都重复
        - **用户独立部分**：2k token（当前事故上下文 + 历史片段）——每请求独立
    - 输出：1k token（诊断 + 引用）
    - 工具循环：平均 3 轮，每轮触发一次新的 prefill（共享前缀在轮间复用）
- **业务节奏**
    - 平时：~10 并发，0.5 QPS
    - 值班高峰 / 大事故时：100 并发，**5 QPS**（按这个上限做容量规划）
- **SLO**
    - 首次诊断 TTFT p99 < 3s（SRE 心理上限）
    - 流式速度 ≥ 25 tokens/s
    - 月度可用性 99.5%（事故工具不在 critical path，但失效会拖慢 MTTR）
- **模型选择**：Llama 3 70B bf16，TP=2，2× H100 一个实例（沿用 §3 的硬件设定）

> 数字怎么来：输入总 16k 是因为 SRE 场景必须把 runbook / system prompt / tool schema 全部装进去——这是[深入 04 · "你好"消耗数万 token](04-为什么简单你好也消耗数万token.md) 的现实写照。**14k 共享 + 2k 独立**的拆分是后面 prefix cache 收益分析的关键。

### 需求摘要表（先列总账，再分解）

| 维度 | 高峰值 | 来源 |
|---|---|---|
| 同时活跃 SRE | 100 | 业务上限 |
| 顶层 QPS | 5 | 每人 ~0.05 QPS |
| 工具循环后的等效 QPS | **15** | 平均 3 轮 prefill / 顶层请求 |
| 输入长度 | 16k（14k 共享 + 2k 独立） | 教学输入 |
| 输出长度 | 1k | 教学输入 |
| TTFT p99 目标 | 3s | SLO |
| tokens/s 目标 | 25 | SLO |

### 步骤 1：prefill 容量（按 cache-miss 等效计算）

- **工具循环放大**：5 顶层 QPS × 平均 3 轮 = **15 prefill QPS**
- 70B × 16,000 Token 的线性层近似 2,240 TFLOP。TP2 理想算力总和给出约 1.13 s 的线性层下界。为演示规划，假定压测获得 **每实例 0.6 次合格 Prefill/s**，用于无缓存的算例
- 实例数（无 cache）：`15 / 0.6 = 25 个 TP=2 实例` = **50 张 H100**

> 这一步最容易掉的坑：直接用顶层 5 QPS 算，会少买 2/3 的容量。**Agent workload 的真实 QPS = 顶层 QPS × 工具循环深度**。这个数字是"未开 prefix caching"的上限——步骤 3 会用真实命中率修正。

### 步骤 2：decode 容量与 KV 并发

- `100 并发 × 25 Token/s = 2,500 Token/s` 是 100 条流同时解码的压力假设。实际工作负载还需用输出长度、请求率和 Decode 同时活跃的流数校验。
- 如果观测到单实例可持续交付 375 合格输出 Token/s，该吞吐单项需 `ceil(2500 / 375) = 7` 个实例。该观测值为教学假设，须验证对应的 KV、请求并发与输入输出分布。
- 按步骤 4 的严格容量计算，每实例最多接纳 7 条满长且共享前缀的流，100 条流至少需要 `ceil(100 / 7) = 15` 个实例。在这组并发下，测量各实例能否达到 25 Token/s 的单流目标。
- 如果三个估计均来自相同混合负载，取 Prefill、Decode 与 KV 所需实例数的最大值作为起点。分别测得的阶段容量还需用混部回放验证，避免高估两阶段同时运行的容量。

### 步骤 3：Prefix Cache 校验（只压低 prefill 那条腿）

SRE 助手有一个明显的"高重复前缀"特征：

- 14k 共享前缀（system prompt + tools schema + runbook 索引）每次请求都重复
- Agent 工具循环里，**前 N-1 轮的 prefix 也在第 N 轮中复用**

按 [深入 02 · Prompt Caching](02-Prompt-Caching原理.md) 的模型估算：

- 共享前缀长度：14k token
- 用户独立部分：2k token
- 缓存命中率（教学假设）：**~85%**（剩 15% 因 runbook 索引随事故新数据周期性更新而破缓）
- 每请求的等效 prefill token（算的是自建 GPU 的算力消耗）：

    - 共享前缀部分：`14k × 0.15 ≈ 2.1k`——命中的前缀在自建 vLLM 里几乎不消耗 prefill 算力（只是显存读取），按 ≈0 计。注意别把 [深入 02 · §1 Anthropic 价格模型](02-Prompt-Caching原理.md#1-一个具体场景rag-客服的账单为什么差-8-倍) 的"cache 命中按 cache-miss 价格的 ~10% 计费"拿来算算力——那是托管 API 的计费口径，不是物理模型
    - 用户独立部分：`2k`（每次都全 prefill）
    - 合计：~4.1k token 等效，约为原 16k 的 26%

**修正后的 prefill 容量**：

- 按输入线性层工作量近似缩放，`1.55 s × 4100 / 16000 ≈ 0.397 s`。长前缀注意力和调度另测
- 单实例：~2.5 请求/s → 15 QPS 只需 **6 个实例**

### 步骤 4：KV cache 校验（按"用户独立部分 + 输出 + 一份共享前缀"算）

每实例模型与固定开销扣除后，KV 预算为 12 GB。以 `327,680 B/Token` 计算，单份 14,000 Token 共享前缀为 4.58752 GB。每条流的 2,000 Token 独占输入和最多 1,000 Token 输出合计 0.98304 GB，最多 `floor((12 − 4.58752) / 0.98304) = 7` 条。用平均的 500 Token 在途输出代入可得 9 条，这一口径只用于平均占用分析。共享前缀失效时，每条流按最多 17,000 Token 复算，`floor(12 / (17000 × 327680 / 10⁹)) = 2` 条。线上计划应按冷热流量混合和可接受的排队预算再次压测。

### 步骤 5：余量和韧性

假设混合负载压测支持上述 15 个实例的基线，对实例数加 30% 余量并向上取整，得到 `ceil(15 × 1.30) = 20` 个实例，即 40 张 H100。跨可用区的容量另做故障计算。若需在两个 AZ 中任一 AZ 故障后维持同一高峰目标，且每个实例能力相同，则任一幸存 AZ 都需有至少 15 个实例。

### 步骤 6：最终账单 + 自建 vs 托管的决策点

以 40 张 H100 连续计费 720 小时/月为教学条件，单价假设为 3 美元/GPU·小时或 1.25 美元/GPU·小时，对应纯 GPU 月租约 86,400 或 36,000 美元。用实际报价替换单价，再加网络、存储及运维开销。用同一业务输入、输出、缓存命中和重试分布计托管账单，把二者归一到每百万合格输出 Token 或每次成功诊断的成本。 [算力基础 · 成本与性能](../算力基础/19-GPU成本与性能.md)

### 步骤 7：监控指标埋点（与练习 Unit 3 的 SLO 对齐）

| 层级 | 必埋指标 | 用途 |
|---|---|---|
| 实例 | `kv_cache_usage`, `queue_depth`, `gpu_util` | 自动扩缩容触发器 |
| 请求 | `ttft_p99`, `output_tps_p50`, `tool_loop_depth` | SLO 监控 |
| 缓存 | `cache_hit_rate`, `cache_hit_prefix_length` | 验证步骤 3 的假设是否成立 |
| 业务 | `incident_resolution_time_with_agent` | 真正衡量 Agent 是否帮上忙 |

> 这一步对应 [Unit 3 · 推理 SLO 与静默降级](../练习/Unit3-推理SLO与静默降级/总览.md) 的产出。**容量规划做完不埋指标，规划就是纸面工程**。

> [!TIP]
> **用真 H20 复现这套账**：[贯穿部署线 · Stage 6](../练习/贯穿部署-H20推理服务.md) 带你从显存数学算出并发上限、再压测验证——正是本节在纸面上做的事，把纸面工程变成实测工程。

---

## 8. 核心监控指标

### 实例级
- `gpu_utilization` p50/p95
- `kv_cache_usage` / `gpu_memory_usage`
- `preemption_count` 累计和速率
- `queue_depth`（等待调度的请求数）
- `batch_size` 分布

### 请求级
- `ttft_p50 / p95 / p99`
- `output_tokens_per_second_p50 / p95`
- `input_tokens_p50 / p95 / p99`
- `end_to_end_latency_p99`

### 缓存级（如果启用 prefix caching）
- `cache_hit_rate`
- `cache_hit_prefix_length_p50`
- `cache_memory_usage`

### 业务级
- `token_cost_per_user_per_day`
- `failed_request_rate`（timeout / OOM / preemption 被拒）
- `long_tail_request_ratio`（输入 > 50k 的请求占比）

---

## 9. 常见错误

- ❌ **按 QPS 规划**：token 流量才是主变量
- ❌ **用平均值而非 p95**：长尾会爆
- ❌ **忘了 KV cache**：算完权重就以为容量够了
- ❌ **不开 prefix caching**：容量估算虚高 2-3×
- ❌ **只看 GPU 利用率**：HBM 满了但算力闲着，看不出瓶颈
- ❌ **Autoscale 太激进**：冷启动和 cache 丢失惩罚大
- ❌ **单实例而非 TP 配置**：大模型装不下 → OOM
- ❌ **不区分 prefill / decode**：buy too much or too little
- ❌ **忽略长尾输入**：一个 500k 输入的请求能让整个实例卡死

---

## 10. 给 SRE 的一句话总结

> [!IMPORTANT]
> LLM 容量规划 = **三个相互关联的容量模型**（prefill 吞吐 / decode 吞吐 / KV cache 并发），分别求出所需实例数后取约束最紧的一项，再按 SLO 加冗余。
>
> 不要只复用 web 服务的 `QPS × latency` 心智模型：Little's Law 仍然成立，但 LLM 服务还必须把 token 速率、prefill/decode 分离和 KV cache 占用纳入模型。

---

## 11. 参考资料

- vLLM · Scheduler & PagedAttention 设计文档 — https://docs.vllm.ai/en/latest/
- SGLang · RadixAttention 论文 — https://arxiv.org/abs/2312.07104
- NVIDIA · [H100 / H200 / B200 架构白皮书](https://www.nvidia.com/en-us/data-center/h100/)
- 《Efficient Memory Management for LLM Serving with PagedAttention》(vLLM) — https://arxiv.org/abs/2309.06180
- Anyscale · [LLM inference benchmarking 系列博客](https://www.anyscale.com/blog)
- [Character.AI · Optimizing inference (blog)](https://research.character.ai/optimizing-inference/) — 讲如何把单用户成本降到 $0.0001

🔄 复习：[核心概念卡](../复习/核心概念卡.md) · [Active Recall 题库](../复习/Active-Recall题库.md)

---

← [深入 04 · 为什么"你好"消耗数万 Token](04-为什么简单你好也消耗数万token.md)  ·  [📖 目录](../README.md)  ·  [深入 06 · Eval Pipeline 设计 →](06-Eval-Pipeline设计.md)
