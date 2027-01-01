# AGENTS.md — 本仓库的工作约定（给 CodeBuddy 及任何自动化助手）

**项目**：第二篇论文 *Where May an Agent Sit?* 的 E2 时延测试台。测 LLM / 规则代理在
IIoT 控制环里的端到端时延，并用判据 `U = L95 + 3σ ≤ α·T_c` 判定它能落在哪一层（L1–L6）。

**唯一口径**：`protocol.md`（v1.1）。README 只作导航；两者冲突时以 protocol 为准。

## 硬约束（违反任何一条，停下问人，不要继续）

1. **判据与阈值冻结**：`alpha = 0.5`、`delta_crit = 4.0`、`U = L95 + 3σ`。
   `tests/` 已锁定这几项；要改语义必须升协议版本，不能只改代码。
2. **改协议先升版本**：在 `protocol.md` 的修订表加一行（v1.2），写明日期、改了什么、为什么。
3. **`results/` 只读**：`results/e2_latency/<run_id>/{manifest.json,raw.csv,summary.json}`
   既是产物也是证据。不覆盖、不改写、不删除、不重命名已存在的 run 目录（代码有存在性保护，
   不许绕过）。要重跑就换新 run。
4. **不删失败样本**：`n_failed > 0` 是结果的一部分（右删失），照实汇报，不许过滤掉再算分位数。
5. **warmup 丢弃**：`bench.warmup`（cloud / local 各 3 次）只为热缓存，不计入统计。
6. **`inproc` 不进论文**：`--bus-mode inproc` 的 P2 只用于本地验管道；对外数字必须是 `broker`。
7. **`.env` 是禁区**：不打印、不提交、不写进日志 / 输出 / manifest / 提交信息。
   `E2_CLOUD_KEY` 只在进程环境里用。
8. **每个数字都要能追到 run_id**：报告里出现的任何分位数、σ、判定，都必须能回到某个
   `summary.json`。
9. **同组比较在 2 小时窗口内**：参见 protocol §随机化。跨窗口的数据不得拼成一组。
10. **不动 `config/bench.yaml` 的口径字段**：`n`、`warmup`、`send_seed`、`extra_body`。
    确需改时先把理由写进 `--notes`，再跑。

## 每步的工作方式（重要）

- **一次只做 `NEXT_STEPS.md` 里的一步**。动手前先向用户复述：要跑的命令、预期输出、验收标准，
  等确认后再执行。
- 跑完必须回报这几项：`run_id`、`n_ok / n_failed`、`p50 / p95 / p99`、`std`、`p95_ci95`、
  `legs_ms` 三段中位数、本次耗时。
- 出错就贴 stderr 原文，不猜、不自作主张重试超过一次（HTTP 层已有 `max_retries: 2`）。
- 每步结尾一句话：这一步产出了哪几个 run_id、能支撑论文里的哪条结论。

## 命令速查

```bash
# 测试（必须 27 passed）
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp

# 云端探测（key / 模型 / 思考模式 / 基线延迟）
.venv/bin/python scripts/check_cloud.py --n 5

# P1（OPC UA 直连，不经 MQTT）
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200 --seed 0 --notes "A2-P1-L0-r0"

# P2（OPC UA → MQTT → agent → 回写）。先起 broker，再跑：
.venv/bin/python scripts/run_broker.py            # 另一个终端；直到 Ctrl-C
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 0 --bus-mode broker

# 把若干 run 汇成一张表
.venv/bin/python scripts/summarize_runs.py results/e2_latency/<run_id1> results/e2_latency/<run_id2>
```

## 目录地图

```
protocol.md             冻结的口径（v1.1）—— 唯一准绳
config/bench.yaml       bench 与三个 agent 的配置（每次 run 的 manifest 记它的 hash）
src/ebp/core.py         manifest / 分位数 / 判据（设计线 α=0.5、阈值 δ=4.0）
src/ebp/harness.py      三条路径 P0 / P1 / P2、summary、写盘
src/ebp/agents.py       RuleAgent / LocalLLMAgent(Ollama) / CloudLLMAgent(DeepSeek)
src/ebp/opcua_server.py OPC UA 服务端与客户端
src/ebp/bus.py          MQTT 总线与 Spool（零丢失）
scripts/                四个可执行入口 + sync.sh（commit + push）
tests/                  27 项断言
results/e2_latency/     不可变 run 目录（git-ignored，本地保存）
```

## 当前状态（2027-01-01）

- 测试：`27 passed`；规则代理 A0 已有基线 run（P0 500、P1 200、P2 broker 100）。
- 云端：`check_cloud.py --n 5` 已通过 —— `deepseek-flash`、`thinking: disabled`、
  `reasoning_tokens=0`、JSON 解析成功、[4] 中位 443 ms（min 373 / max 611）。
- 端点对 `seed` 返回 HTTP 200（只说明接受参数）：**不改 v1.1 口径**，仍用 3 次独立 replicate
  （`send_seed: false`）。理由见 protocol §注（seed）。
- 待跑：A2 云端 P1 ×3、P2（broker）×3 —— 见 `NEXT_STEPS.md`。
- 之后才轮到：A1 本地 3B、N1/N2 故障注入、X4 企业案例、X3 边界补点。
