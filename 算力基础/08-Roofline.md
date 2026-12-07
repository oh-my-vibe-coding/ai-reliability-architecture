---
title: 第 8 章 · 算术强度与 Roofline
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 第 8 章 · 算术强度与 Roofline

**算术强度（Arithmetic Intensity，AI）**是工作量 `F`（FLOP）除以所选层级流量 `D`（B）。先选 HBM 或 L2 层级，再用相应的带宽。**屋顶线模型（Roofline Model）**给出 `P ≤ min(P_peak, B_mem × AI)`。`P_peak` 为当前精度与路径的密集或稀疏峰值（FLOP/s），`B_mem` 是所选层级的带宽（B/s）。拐点 `AI* = P_peak / B_mem`（FLOP/B）。同一简化模型也可给耗时下界 `t ≥ max(F/P_peak, D/B_mem)`。[Roofline 原论文，2009](https://doi.org/10.1145/1498765.1498785) · [Nsight Compute Profiling Guide](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html#roofline-charts)

| 瓶颈 | 典型信号 | 试验变量 |
|---|---|---|
| 计算受限（Compute Bound） | 实测速率逼近同精度计算屋顶 | 改精度、矩阵形状或算子融合 |
| 内存受限（Memory Bound） | 时间主要花在数据路径上 | 看带宽与等待各自的占比 |
| 带宽受限（Bandwidth Bound） | 逼近相应存储或互联的可持续带宽 | 改读写字节数、复用、布局 |
| 延迟受限（Latency Bound） | 算力和带宽都低，等待或启动耗时高 | 测依赖链、小报文、kernel 发射与同步 |

---

## 数字案例

H100 SXM 的 BF16 密集理论峰值约 `989.5 × 10¹² FLOP/s`，本地显存峰值 `3.35 × 10¹² B/s`，拐点约 `295 FLOP/B`。假设 32B Dense 的主要矩阵每个 Token 单次冷流式读取 BF16 权重，载荷 64 GB、线性层近似 `64 × 10⁹ FLOP`。批大小 1 且忽略其他数据时，算术强度约 `1 FLOP/B`。计算下界约 `0.065 ms/Token`，搬运下界约 `19.1 ms/Token`。按此假设的理想约 `52.3 Token/s`，端到端要计入历史 KV、同步、采样和等待。 [H100 SXM 规格](18-GPU产品与选型.md)

若同批 128 个 Token 理想共享权重读，权重部分强度约 `128 FLOP/B`。批为 512 时权重部分约 `512 FLOP/B`，高过拐点。此时应按实际流量加回激活和注意力，按每个内核分别找瓶颈。对于 DeepSeek-V3，低批可用激活参数近似权重触达，高批的专家并集和按卡通信改变每步分母。多卡还要按最忙 rank 的字节、计算和集合通信建时间线。[MoE 路由](04-Dense与MoE.md) · [GPU 互联与集群](15-GPU互联与集群.md)

复现时固定请求与版本，先用时间线确认关键 kernel，再用 Nsight Compute 记录 DRAM/L2 字节、算子形状与同精度 FLOPS。对照同卡微基准的可持续带宽。单改 batch、上下文或并行度复跑，验证瓶颈是否随假设变化。

---

## 课后题与答案

1. `200 TFLOPS`、`2 TB/s` 的拐点是多少？**答** `100 FLOP/B`。
2. 原算例只把峰值算力加倍，权重搬运下界多少？**答** 仍约 `19.1 ms`。
3. 两个屋顶都远未达到，应查什么？**答** 检查依赖等待、通信延迟、小矩阵、内核发射和并行度。

---

← [第 7 章](07-GPU显存体系.md) · [目录](总览.md) · [第 9 章 →](09-数据精度.md)
