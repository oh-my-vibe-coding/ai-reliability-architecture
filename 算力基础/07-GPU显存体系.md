---
title: 第 7 章 · GPU 显存层级与数据路径
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 第 7 章 · GPU 显存层级与数据路径

显存容量是可驻留的字节数。显存带宽是 GPU 运算单元通过本地存储层级读写显存的速率。**图形双倍数据率存储器（Graphics Double Data Rate，GDDR）**采用独立显存芯片，**高带宽存储器（High Bandwidth Memory，HBM）**用垂直堆叠的动态随机存储器（Dynamic Random-Access Memory，DRAM），经宽总线和先进封装靠近 GPU。堆叠增大封装内可配置容量，宽接口与每引脚速率共同提高带宽。产品的堆叠数、每栈容量和成本也会影响最终取舍。

```mermaid
flowchart LR
    A[CPU 内存 / DRAM] <-->|PCIe 等主机链路| H[本地 GPU 显存 / HBM 或 GDDR]
    H <-->|显存通道| L[L2 Cache / 片上 SRAM]
    L <--> S[SM 内 L1 / 共享内存]
    S <--> R[寄存器 / 运算单元]
    H <-->|NVLink / NVSwitch 或 PCIe P2P| P[其他 GPU]
```

- **静态随机存储器（Static Random-Access Memory，SRAM）**更适合高速片上存储，单位面积容量较低。L1 接近各 SM，L2 在卡内共享，寄存器和共享内存为切块计算提供快速复用。大权重远超过片上缓存容量，低并发 Decode 的连续步通常再次从本地 DRAM 读取用到的权重。
- **外设组件互连高速总线（Peripheral Component Interconnect Express，PCIe）**连接主机及设备。同机 GPU 可由 PCIe 点对点（Peer-to-Peer，P2P）或 NVIDIA NVLink 通信。NVSwitch 连接多个 NVLink 设备，实际通路由主板、设备、驱动及拓扑决定。卸载权重或 KV 到主机内存会把部分关键路径移到主机链路。[CUDA Best Practices，Memory Optimizations](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#memory-optimizations)

| 代际 | 常见工程差异 | 验证口径 |
|---|---|---|
| HBM2e | HBM2 的更高速方案，如 A100 80 GB | 芯片速率和 GPU 堆叠配置 |
| HBM3、HBM3e | HBM3e 提升速率与可选堆叠容量，如 H100 SXM 与 H200 SXM 的对照 | 按 SKU 看容量和 TB/s |
| HBM4 | 总线扩宽到每栈 2,048 位 | 标准版本和实际 GPU 的总带宽 |

来源为 [Micron HBM 产品资料](https://www.micron.com/products/memory/hbm) · [Micron HBM4 接口](https://www.micron.com/products/memory/hbm/hbm4) 与 [GPU SKU 规格和出处](18-GPU产品与选型.md)。

---

## 数字案例

带宽峰值 `B = W × r / 8`。`W` 是接口位宽，`r` 是每引脚有效速率（Gb/s/pin），`8` 将 bit 换成 Byte，结果是 GB/s。假设 `W=1024`、`r=8`，一栈为 `1024 GB/s`。四栈理论合计 `4.096 TB/s`。一次步进需要搬运 64 GB 时理想耗时约 `64 GB / (4096 GB/s) ≈ 15.6 ms`。若另外需经有效 25 GB/s 的主机链路搬运 2 GB，此链路独立耗时约 80 ms，关键路径要结合重叠程度估算。MoE 常驻部署也会同时面对本卡读取专家权重和 GPU 间分发激活两种流量。

---

## 课后题与答案

1. 同一接口速率下把位宽从 1,024 位变为 2,048 位，理论带宽变多少？**答** 两倍。
2. GPU 峰值算力提升一倍，64 GB 权重传输的理想时间如何变？**答** 带宽相同且流量相同则保持约 15.6 ms。
3. 权重卸载到主机后先测哪个路径？**答** 量化卸载字节、PCIe 有效带宽及其与计算重叠的情况。

---

← [第 6 章](06-GPU架构.md) · [目录](总览.md) · [第 8 章 →](08-Roofline.md)
