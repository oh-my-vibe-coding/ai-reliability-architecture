---
title: 第 15 章 · GPU 互联与集群
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 第 15 章 · GPU 互联与集群

```mermaid
flowchart LR
    subgraph A[节点 A]
        A0[GPU 0 / 本地显存] <--> AS[NVSwitch 或 PCIe 路径]
        A1[GPU 1 / 本地显存] <--> AS
        AS <--> AN[NIC / HCA]
    end
    subgraph B[节点 B]
        BN[NIC / HCA] <--> BS[PCIe / 节点内交换]
        BS <--> B0[GPU 2 / 本地显存]
    end
    AN <-->|InfiniBand 或 RoCE| BN
```

| 路径 | 解决的问题 | 查验点 |
|---|---|---|
| PCIe Gen4 / Gen5 | CPU 到设备及部分同机 P2P | 实际速率、x16 或降速、交换机、NUMA 和 P2P |
| NVLink / NVSwitch | 同组 GPU 高速直连和交换 | 链路活跃数、全互联域、瓶颈卡、双向口径 |
| InfiniBand（IB） | 提供集群低延迟互联与 RDMA | HCA 速率、拓扑、拥塞和通信库选择 |
| 基于融合以太网的 RDMA（RDMA over Converged Ethernet，RoCE） | 在以太网上提供 RDMA | 路由、拥塞策略、丢包、重传和尾延迟 |

**远程直接内存访问（Remote Direct Memory Access，RDMA）**让网卡在对端直接读写注册的内存。**GPUDirect RDMA（GDR）**在支持的设备、驱动与拓扑下允许网卡直接访问 GPU 显存，节省经主机内存中转。跨机仍有网卡、PCIe、交换网络、集合算法及同步开销。以卡间 `nvidia-smi topo -m`、实际 GPU P2P 和 NCCL 测试为验收依据，测 TP 的 All-Reduce 和 EP 实际消息分布的 All-to-All。[GPUDirect RDMA Guide](https://docs.nvidia.com/cuda/gpudirect-rdma/) · [nccl-tests](https://github.com/NVIDIA/nccl-tests)

---

## 数字案例

PCIe 4.0 x16 的编码后单向链路上界约 `16 GT/s/lane × 16 lane × (128/130) / 8 ≈ 31.5 GB/s`。PCIe 5.0 把每 lane 传输率翻倍，约 `63 GB/s`。两者还要扣除事务开销。单方向传 64 MiB 若测得 `25 GB/s` 有效带宽，数据传输时间约 `2.68 ms`。若同一条路径独立启动延迟约 `5 μs`，小至 4 KiB 的报文按此带宽搬运仅约 `0.16 μs`，等待占主导。400 Gb/s 网卡理论线速约 `50 GB/s` 单向，并受协议和跨节点共享链路限制。多卡布局时优先将每层同步频繁的 rank 置于实测延迟最低的通信域。

---

## 课后题与答案

1. Gen4 x16 的约 64 GB/s 常见宣传数是什么口径？**答** 两个方向上界之和。
2. 为什么 HBM 4 TB/s 不能代入跨卡传输？**答** HBM 峰值约束本地存储通道，跨卡由下一跳互联和集合算法约束。
3. 大消息 All-Reduce 满速，MoE 为什么仍可能慢？**答** All-to-All 路径、报文粒度和热点分布不同，应分别测量。

---

← [第 14 章](14-模型并行.md) · [目录](总览.md) · [第 16 章 →](16-推理框架.md)
