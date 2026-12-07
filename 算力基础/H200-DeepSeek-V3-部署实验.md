---
title: 在 HGX H200 上部署 DeepSeek-V3
updated: 2026-12-06
tags: [ai-infra, gpu-foundations]
---

# 在 HGX H200 上部署 DeepSeek-V3

用一台 **HGX H200（8 × H200 SXM，单卡标称 141 GB）** 装载首发 DeepSeek-V3 的官方 FP8 权重。NVIDIA 参考架构给出整板 1,128 GB 标称显存。vLLM 官方配方提供了 H200 单节点路径，DeepSeek 的 H800 线上报告提供了另一套规模与吞吐的实测参照。本页提供 H200 的计算预算和可执行验证步骤，运行结果由实验机器采集。[NVIDIA 参考架构](https://docs.nvidia.com/reference-architectures/hgx-ai-factory-h100-h200-b200/components) · [vLLM DeepSeek-V3 配方](https://recipes.vllm.ai/deepseek-ai/DeepSeek-V3) · [DeepSeek 线上案例](../深入/20-单卡装不下的大模型分布式推理.md)

---

## 1. 核对设备和通信路径

记录厂商料号、GPU 型号、设备数量、显存 MiB、驱动版本和卡间矩阵。用 `memory.total` 换算字节，记录与起服前空闲容量的差额。将同一组的设备索引、UUID 与 rank 顺序写入实验记录。在单节点 8 卡 HGX 的预期拓扑下，应看到 NVLink 路径，实际速率以微基准和链路状态为准。[NVIDIA SMI 文档](https://docs.nvidia.com/deploy/nvidia-smi/)

```bash
nvidia-smi -L
nvidia-smi --query-gpu=index,name,uuid,pci.bus_id,memory.total,memory.free,driver_version --format=csv
nvidia-smi topo -m
nvidia-smi topo -p2p r
nvidia-smi nvlink -s
```

在已编译 `nccl-tests` 的实验环境下验证 8 卡集合通信。同样的 4 KiB 到 64 MiB 消息范围可用来对照小包延迟与大包带宽。记录输出的 `algbw`、`busbw` 与延迟，按集合操作和消息大小对比。评估 EP 时额外看服务实际采用的派发、合并后端与专家负载。[NCCL Tests](https://github.com/NVIDIA/nccl-tests)

```bash
./build/all_reduce_perf -b 4K -e 64M -f 2 -g 8
./build/alltoall_perf -b 4K -e 64M -f 2 -g 8
```

---

## 2. 逐卡算显存

统一以十进制 GB 估算。每卡标称容量 141 GB，预留 10% 容量和 5 GB 固定开销后，`权重 + KV` 可占 `141 × 0.90 − 5 = 121.9 GB/卡`。为演示留出整数预算，按 **700 GB 权重工程假设**，若均分为 `700 / 8 = 87.5 GB/卡`。700 GB 是规划输入，下载仓库约 689 GB，装载后的逐卡驻留量需用引擎日志和设备数据替换。[固定权重版本与文件规模](参数快照.md) · [逐卡预算公式](17-部署资源估算.md)

压缩 MLA 缓存用 BF16，每 Token 逻辑载荷 70,272 B，长度包含输入与预留输出。表中使用同一个 TP8 模型实例，KV 页取 16 Token，输入长度均可整除页大小。常规 MLA 在纯 TP 中可能逐卡复制逻辑 KV，先按这个条件预算。若后端支持解码上下文并行（Decode Context Parallelism，DCP），可单独测量按 Token 维度分片的方案和额外通信。[MLA 公式](13-KV-Cache.md) · [vLLM v0.19.0 上下文并行说明](https://docs.vllm.ai/en/v0.19.0/serving/context_parallel_deployment/)

| 条件 | 逻辑 KV | 逐卡 KV | 每卡预算差额 |
|---|---:|---:|---:|
| 8,192 Token × 16 流，逐卡复制 | 9.211 GB | 9.211 GB | 余 25.189 GB |
| 16,384 Token × 32 流，逐卡复制 | 36.843 GB | 36.843 GB | 缺 2.443 GB |
| 16,384 Token × 32 流，均匀分为 8 份 | 36.843 GB | 4.605 GB | 余 29.795 GB |

最后一行用于估算缓存分片的收益。实际切分要确认后端、页对齐、通信消耗与最满 rank。若启动时的逐卡权重已超过 87.5 GB，差额需要扣去该 rank 多占的字节。用 [CPU 估算命令](公式索引与工具.md) 复算。

---

## 3. 装载模型并验证 API

在兼容 H200 的 Linux CUDA 环境固定 vLLM v0.19.0。保存镜像 digest、CUDA 和 vLLM 版本、模型 revision、权重文件清单。磁盘可用空间按下载和缓存布局预留。以下取 TP8 为基线，保留官方 FP8 权重，模型计算 dtype 指定 BF16，KV dtype 用 `auto` 并核对日志。启动时给出 8,192 Token 的输入加输出上限，16 条序列的调度上限，及 8,192 Token 的单步处理上限。`--gpu-memory-utilization 0.90` 由引擎预算显存，实际缓存池可能预分配到高于当前请求载荷。预算中预留的 5 GB 通过逐卡实际峰值检查。[vLLM v0.19.0](https://github.com/vllm-project/vllm/releases/tag/v0.19.0) · [引擎参数](https://docs.vllm.ai/en/v0.19.0/configuration/engine_args/)

```bash
hf download deepseek-ai/DeepSeek-V3 \
  --revision 9426680c6f46cb3b93daa8559deb6e3f81fafa3c \
  --local-dir ./weights/deepseek-v3

CUDA_VISIBLE_DEVICES=0,1,2,3,4,5,6,7 vllm serve ./weights/deepseek-v3 \
  --host 127.0.0.1 --port 8000 --served-model-name deepseek-v3 \
  --model-impl vllm --tensor-parallel-size 8 --dtype bfloat16 --kv-cache-dtype auto \
  --max-model-len 8192 --max-num-seqs 16 --max-num-batched-tokens 8192 \
  --gpu-memory-utilization 0.90 --no-enable-prefix-caching
```

在另一终端发起一次流式请求，检查模型 ID、文本片段和结束状态。准备第二轮时停止基线服务，在同一设备组加入 `--enable-expert-parallel --all2all-backend allgather_reducescatter`，保留其他输入。启动日志应记录 FP8 路径、KV dtype、分配的 KV 槽位、TP 或 EP 组、通信后端和各 rank 的权重及显存峰值。[vLLM 专家并行说明](https://docs.vllm.ai/en/v0.19.0/serving/expert_parallel_deployment/)

```bash
curl -fsSN http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v3","messages":[{"role":"user","content":"Which is larger, 7 or 2?"}],"max_tokens":64,"temperature":0,"stream":true}'
```

---

## 4. 压测并计算合格输出成本

先跑 1、4、16 三档并发，记录启动后、预热后和稳态峰值。以下命令以短输入、较长输出为起点，示例门槛是 TTFT 1,500 ms、TPOT 80 ms。用同样的命令将输入长度改为 7,680、输出改为 256，覆盖长输入。可重复固定到达率的测试，随后使用已获准的代表性业务样本校验质量、长度分布和真实到达率。比较 TP 与 EP 时保存相同请求条件。[压测 CLI](https://docs.vllm.ai/en/v0.19.0/cli/bench/serve/)

```bash
mkdir -p ./bench-results
for concurrency in 1 4 16; do
  vllm bench serve --backend openai --endpoint /v1/completions \
    --base-url http://127.0.0.1:8000 --model deepseek-v3 \
    --tokenizer ./weights/deepseek-v3 --dataset-name random --seed 42 \
    --random-input-len 1024 --random-output-len 512 --ignore-eos \
    --num-prompts 128 --max-concurrency "$concurrency" --num-warmups 4 \
    --percentile-metrics ttft,tpot --metric-percentiles 50,95,99 \
    --goodput ttft:1500 tpot:80 --save-result --save-detailed \
    --result-dir ./bench-results --result-filename "tp8-short-c${concurrency}.json"
done
```

`--goodput` 汇总的是合格请求速率。成本计算使用同一窗口内合格请求的实际输出 Token 数。按详细结果筛出成功且满足两个时延门槛的请求，把它们的输出 Token 数相加，除以窗口秒数得到 `G`（Token/s）。用节点、网络和其他配套的总小时成本 `C_h` 计算 `10⁶ × C_h / (3600 × G)`。将实测质量、拒绝率和同一窗口的平均节点功耗一起写入评审记录。[成本公式](19-GPU成本与性能.md)

| 阶段 | 通过所需证据 |
|---|---|
| 装载与预热 | 权重 revision、实际精度、逐卡峰值、可用 KV 槽位，以及正确的 API 响应 |
| 稳态与压力 | 记录输入输出长度、实际并发、TTFT/TPOT 分位数、失败率和每秒合格输出 Token |
| 拓扑与故障 | 核对最慢通信 rank、整实例重启及流量切走期间的剩余服务能力 |
| 采购评审 | 提交可复验的启动与压测记录、峰值和平均功耗、报价及每百万合格输出 Token 成本 |

---

← [部署资源估算](17-部署资源估算.md) · [目录](总览.md) · [成本核算 →](19-GPU成本与性能.md)
