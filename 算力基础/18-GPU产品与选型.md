---
title: 第 18 章 · GPU 规格与选型
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 第 18 章 · GPU 规格与选型

规格覆盖本页列出的板卡形态。显存带宽为单卡本地峰值，互联沿用厂商标称并区分方向，功耗为单卡规格或上限。矩阵算力用密集峰值，单位 TFLOPS。厂商若只列明确含结构化稀疏的数字，按厂商脚注归一化。此参数表为 2026-12-06 核对快照。GPU 的采购验收以订单料号与实机读数为准。

| GPU 形态 | 架构 | 标称容量 / 类型 | 本地带宽 | 互联 / 板卡功耗 |
|---|---|---|---|---|
| L20 HPE PCIe | Ada Lovelace | 48 GB GDDR6 | 864 GB/s | PCIe 4.0 x16 / 275 W |
| L40S PCIe | Ada Lovelace | 48 GB GDDR6 | 864 GB/s | PCIe 4.0 x16，无 NVLink / 350 W |
| A100 80 GB SXM | Ampere | 80 GB HBM2e | 2.039 TB/s | NVLink 600 GB/s / 400 W |
| H20 96 GB SXM5 | Hopper | 96 GB HBM3（类型为公开报道） | 约 4.0 TB/s（报道） | NVLink 约 900 GB/s / 400 W（报道） |
| H100 SXM | Hopper | 80 GB HBM3 | 3.35 TB/s | NVLink 900 GB/s / 最高 700 W |
| H200 SXM | Hopper | 141 GB HBM3e | 4.8 TB/s | NVLink 900 GB/s / 最高 700 W |
| HGX B200 SXM | Blackwell | 180 GB HBM3e | 最高 8 TB/s | NVLink 1.8 TB/s / 最高 1,000 W |
| MI300X OAM | CDNA 3 | 192 GB HBM3 | 5.3 TB/s | Infinity Fabric 8 链路 / 750 W 峰值 |
| MI325X OAM | CDNA 3 | 256 GB HBM3e | 6 TB/s | Infinity Fabric 8 链路 / 1,000 W 峰值 |

| GPU | FP16 / BF16 | FP8 | FP4 | 候选负载 |
|---|---|---|---|---|
| L20 | 119.5（报道） | 待核实密集口径 | 无原生路径 | 单卡可装的量化或较小模型 |
| L40S | 362.05 | 733 | 无原生路径 | 单卡中小模型、批量推理 |
| A100 SXM | 312 | 无原生路径 | 无原生路径 | 已有 BF16 软件栈、存量部署 |
| H20 96 GB | 约 148（报道） | 约 296（报道） | 无原生路径 | 显存带宽敏感的 Decode，先查 Prefill SLO |
| H100 SXM | 989.5 | 1,979 | 无原生路径 | 计算密集 Prefill、矩阵吞吐 |
| H200 SXM | 989.5 | 1,979 | 无原生路径 | 容量或长上下文 KV 吃紧的 Hopper 部署 |
| HGX B200 SXM | 2,250 | 4,500（官网 FP8/FP6 栏） | 9,000 | 支持对应内核的高吞吐低位或 MoE |
| MI300X / MI325X | 约 1,300 | 2,610 | 无原生路径 | 大单卡显存需求，测 ROCm 及 RCCL 路径 |

HGX B200 的密集峰值以 8 卡整板规格换算，显存按参考架构与板卡资料。H20 在 NVIDIA 文档还列有 141 GB SKU，需另核实。AMD 的 Infinity Fabric 链路与 NVLink 统计方式需对比同方向、同路径的测量。L20 的 OEM 表将 239 标为稀疏 FP8，另有报道使用不同口径，因此密集 FP8 暂留待核实。

---

## 数字案例与采购排序

32B BF16 主矩阵近似读取 64 GB。只考虑本地带宽时，H100 SXM 的理想耗时约 `64 GB / (3350 GB/s) ≈ 19.1 ms`，H200 SXM 约 `64 GB / (4800 GB/s) ≈ 13.3 ms`。共享的 BF16 峰值下，按 `64 GFLOP / 989.5 TFLOPS ≈ 0.065 ms` 得到相同的线性层计算下界。64 GB 的权重留给运行时和上下文的字节余量在 H200 SXM 更大。业务长 Prompt、多流和模型换型后应重新测量 TTFT、TPOT、好吞吐、单位 Token 成本及散热。

---

## 规格来源与版本

- L20 的 OEM 料号 S4A92C 见 HPE QuickSpecs v73，2025-07-07。公开报道的 Tensor Core 数字单独标识。 [HPE QuickSpecs](https://www.hpe.com/psnow/downloadDoc/NVIDIA%20Accelerators%20for%20HPE%20QuickSpecs-c04123180.pdf?ver=73) · [Tom’s Hardware 早期规格表，2023](https://www.tomshardware.com/tech-industry/nvidia-readies-new-ai-and-hpc-gpus-for-china-market-report)
- L40S 公告 2023-08-08。 [公告](https://investor.nvidia.com/news/press-release-details/2023/NVIDIA-Global-Data-Center-System-Manufacturers-to-Supercharge-Generative-AI-and-Industrial-Digitalization/default.aspx) · [规格表](https://www.nvidia.com/en-us/data-center/l40s/)
- A100 80 GB SXM 采用 NVIDIA Datasheet R4，2021-06。 [A100 Datasheet](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/a100/pdf/nvidia-a100-datasheet-us-nvidia-1758950-r4-web.pdf)
- H20 仅容量与形态交叉引用 NVIDIA vGPU 产品文档。表内其他数值来自公开报道，采购需由供方按 SKU 出具规格。 [NVIDIA Hopper H20 vGPU Types](https://docs.nvidia.com/ai-enterprise/release-9/latest/infra-software/vgpu/reference/hopper-h20.html) · [Tom’s Hardware 公开报道](https://www.tomshardware.com/cpus/gpus/the-tale-of-nvidias-hgx-h20-how-an-ai-gpu-became-a-political-lightning-rod)
- H100 公告 2022-03-22，H200 公告 2023-11-13。 [H100 公告](https://nvidianews.nvidia.com/news/nvidia-announces-hopper-architecture-the-next-generation-of-accelerated-computing) · [H100 规格](https://www.nvidia.com/en-us/data-center/h100/) · [H200 公告](https://investor.nvidia.com/news/press-release-details/2023/NVIDIA-Supercharges-Hopper-the-Worlds-Leading-AI-Computing-Platform/default.aspx) · [H200 规格](https://www.nvidia.com/en-us/data-center/h200/)
- HGX B200 平台公告 2024-03-18。 [Blackwell 公告](https://nvidianews.nvidia.com/news/nvidia-blackwell-platform-arrives-to-power-a-new-era-of-computing/) · [HGX 规格](https://www.nvidia.com/en-us/data-center/hgx/) · [NVIDIA 参考架构](https://docs.nvidia.com/reference-architectures/hgx-ai-factory-h100-h200-b200/components) · [HGX B200 PCF](https://images.nvidia.com/aem-dam/Solutions/documents/HGX-B200-PCF-Summary.pdf)
- AMD 官方产品页列 MI300X 发布 2023-12-06，MI325X 发布 2024-10-10。 [MI300X 规格](https://www.amd.com/en/products/accelerators/instinct/mi300/mi300x.html) · [MI325X 规格](https://www.amd.com/en/products/accelerators/instinct/mi300/mi325x.html)

---

## 课后题与答案

1. H100 SXM 的官方含稀疏 BF16 数值 1,979，对应多少密集 TFLOPS？**答** 989.5。
2. 180 GB B200 的显存口径适用于所有 Blackwell 设备吗？**答** 该行绑定 HGX B200 SXM，每种整机和 SKU 都应查自己的规格。
3. H200 SXM 的 4.8 TB/s 能直接用于估算 TP 卡间传输时间吗？**答** 跨卡时间应使用实际通信路径和集合操作的速率。4.8 TB/s 是单卡本地显存带宽。

---

← [第 17 章](17-部署资源估算.md) · [目录](总览.md) · [第 19 章 →](19-GPU成本与性能.md)
