---
title: 第 6 章 · GPU 架构与算力
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 第 6 章 · GPU 架构与算力

**中央处理器（Central Processing Unit，CPU）**用复杂的分支预测、大缓存与乱序执行降低单线程延迟。**图形处理器（Graphics Processing Unit，GPU）**用大量并行执行资源提高规则算子的吞吐。在线推理常由 CPU 负责分词、请求编排和协议处理，由 GPU 负责线性层和注意力。两者之间的数据交接也会进入请求关键路径。

| 层次 | 作用 | 工程代价 |
|---|---|---|
| 网格（Grid）与线程块（Thread Block） | GPU 内核（Kernel）启动一组块，块被分派到 SM | 块太少会闲置部分 SM |
| 流式多处理器（Streaming Multiprocessor，SM） | 协调执行资源、寄存器与共享内存 | 寄存器和共享内存用量限制可同时驻留的块 |
| 线程束（Warp） | NVIDIA GPU 的 32 个线程构成执行组 | 分支发散时路径可能依次执行 |
| CUDA Core | NVIDIA 标量运算通道，用于常规浮点等指令 | 标量峰值与矩阵峰值使用不同口径 |
| Tensor Core | 专用矩阵乘加单元 | 数据类型、布局和矩阵形状必须走匹配的内核 |

**每秒浮点运算次数（Floating-point Operations per Second，FLOPS）**是速率，`1 TFLOPS = 10¹² FLOP/s`，`1 PFLOPS = 10¹⁵ FLOP/s`。FP32、FP16、BF16、FP8、FP4 对应不同精度与指令路径。一张卡可能具备 FP32 标量和 BF16、FP16、FP8 矩阵通路，FP4 需核实具体代际和格式。峰值还受密集或结构化稀疏、累加格式和时钟条件影响。[CUDA Programming Guide](https://docs.nvidia.com/cuda/cuda-programming-guide/) · [GPU 规格快照](18-GPU产品与选型.md)

---

## 数字案例

一个 256 线程的块由 8 个 warp 组成。若一个内核只有 8 个块，并且每块只在一个 SM 上完成，那么同时执行这些块最多使用 8 个 SM。矩阵算例中，一块假设的 GPU 每时钟可做 `4096` 次矩阵融合乘加，时钟 `1.5 × 10⁹ cycle/s`，每次乘加算 2 FLOP。峰值为 `4096 FMA/cycle × 1.5 × 10⁹ cycle/s × 2 FLOP/FMA = 12.288 TFLOPS`。`1.024 GFLOP` 的矩阵核耗时如果是 `0.2 ms`，测得速率为 `5.12 TFLOPS`，相当于该路径峰值的约 42%。DeepSeek-V3 的专家通常执行分组矩阵乘，小专家批形状会拉低实际速率。

---

## 课后题与答案

1. 一个 128 线程块有几个 warp？**答** 4 个。
2. 1 PFLOPS 等于多少 TFLOPS？**答** 1,000 TFLOPS。
3. FP4 峰值可以直接估 BF16 kernel 吗？**答** 应选实际指令及累加路径的峰值，再核对占用率和实际形状。

---

← [第 5 章](05-稀疏与稠密计算.md) · [目录](总览.md) · [第 7 章 →](07-GPU显存体系.md)
