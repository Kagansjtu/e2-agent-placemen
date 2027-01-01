# NEXT_STEPS — 云端 A2 的六个正式单元（做完就是论文的第一张实测表）

**为什么是这一步**：判据里 "谁在拖时间" 目前只有 A0 规则代理的基线；要支撑 P2（LLM 时延由推理腿
主导），必须拿到 A2（云端 LLM）走 P1 与 P2 的实测分布。这是第一批正式数据。

**前置**：cwd 在 `e2-agent-placement/`；`.env` 有 `E2_CLOUD_KEY`（git-ignored）。
**规模**：6 个 run × n=200；每个约 2–3 分钟；全组约 15–20 分钟；费用 1 元量级。
**时窗**：协议要求同组比较落在同一 2 小时窗口——本次 6 个 run 必须一口气做完。

**执行顺序（已事先定死，不临场挑）**——协议 §随机化 要求不同格子间交错：

| 序号 | 单元 | 命令要点 |
|---|---|---|
| ① | P1  r0 | `--path P1 --seed 0` |
| ② | P2  r1 | `--path P2 --seed 1 --bus-mode broker` |
| ③ | P1  r2 | `--path P1 --seed 2` |
| ④ | P2  r0 | `--path P2 --seed 0 --bus-mode broker` |
| ⑤ | P1  r1 | `--path P1 --seed 1` |
| ⑥ | P2  r2 | `--path P2 --seed 2 --bus-mode broker` |

（`--seed` 在 v1.1 里只是 replicate 序号，不是采样种子；`send_seed: false` 保持不动。）

---

## Step 0 — 自检（≈1 分钟，不要跳）

```bash
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp        # 期望 31 passed
.venv/bin/python scripts/check_cloud.py --n 5               # 期望 VERDICT: OK；[4] 中位 ~443 ms
git check-ignore -v .env                                    # 期望打印 .gitignore:...:.env
```

**验收**：三条都如注。**做完停，向用户报告三行结果，等确认再进 Step 1。**

---

## Step 1 — 起 broker（整组期间一直开着）

```bash
.venv/bin/python scripts/run_broker.py
```
等到画面出现 `[broker] listening on mqtt://127.0.0.1:1883`。
**另一个终端**接着做 Step 2；broker 窗口不要关。

---

## Step 2 — 按上面的顺序跑六个 run

通用模板（把 `<...>` 换成表里的值）：

```bash
.venv/bin/python scripts/run_latency_bench.py \
  --agent cloud --path <P1|P2> --n 200 --seed <0|1|2> \
  --notes "A2-<P1|P2>-L0-r<0|1|2>" [--bus-mode broker]
```
`--bus-mode broker` 只在 P2 加。

**每条命令跑完，先看这三个地方，再跑下一条**：

1. 屏幕上的 `# warmup discarded: [...] ms`（stderr，3 个数）——出现了才说明 warmup 生效；
2. 末尾 JSON 里的 `run_dir`（形如 `results/e2_latency/20270101T…-…-s0`）和 `manifest_run_id`；
3. `summary.json` 里这几个数：`n_ok`（应 200）、`n_failed`（应 0）、
   `latency_ms.{p50,p95,p99,std,p95_ci95}`、`legs_ms.{detect,infer,commit}.p50`。

**验收（每个 run）**：

- `n_ok == 200`；`n_failed == 0`（若有 >0：照实记，别删；删失率 >5% 的一格 p95 只能作下界报）
- `manifest.json`：`agent == "A2-cloud-llm"`、`bus_mode` 对（P1 应为 `inproc`，P2 必须 `broker`）
  且 `config.path` 是实际跑的路径
- 量级自查：`latency_ms.p50` 应在 400–700 ms；`legs_ms.infer.p50` 应占总时延 90% 以上
  （若 `infer` 占比很低 → 管道接错了，停下报告）

**把这些数贴回来：每个 run 一行**（run_id、n_ok、p50、p95、p99、σ、p95_ci95、legs 三段中位、
耗时）。

**常见故障**：

- 连不上 broker / 1883 被占 → 先 `lsof -i :1883` 看占用的进程，别杀，先报告；
- HTTP 429 / 5xx 大量出现 → 停，把 stderr 贴出来（已配 `max_retries: 2`，别再加）；
- `n_failed > 0` → 仍继续；整组跑完后统一汇报。

---

## Step 3 — 停 broker

Ctrl-C 那个窗口，看到 `[broker] stopped`；确认 1883 已释放（`lsof -i :1883` 为空）。

---

## Step 4 — 六行汇总成一张表

```bash
.venv/bin/python scripts/summarize_runs.py results/e2_latency/<run_id_1> ... results/e2_latency/<run_id_6>
```

**验收**：6 行、`n_ok=200`、P2 三行 `bus_mode=broker`；
记下首末 run 的 `manifest.created_utc` 是否落在 2 小时内。

**把这张表原样贴给用户**，然后停。下一步（A1 本地 / 故障注入 N1·N2）另开单子。


---

# 第二轮：P3 输出长度三臂（v1.2 新增，Step 5）

**为什么**：P3 的 x 轴必须是**实测** out_tokens，不是 `max_tokens`。上一格 `--max-tokens 64`
（run `20270101T091144381Z-fcf6d6a7-s0`）输出仍 10.365 tokens、p50 393.8 ms——**已按 v1.2 作废、不进主表**
（保留不删）。现在改用受控填充指令 `pad_k`：要求回复带 `"pad":[1..K]`，输出长度确定性。
`pad_k<=0` 时 prompt 与基础 6 格逐字节相同，所以那 6 格仍然有效。

**规模**：9 个 run（3 臂 × 3 replicate）× n=200，P2/broker/L0，统一 `max_tokens=384`；
E0≈1.5 min、E1≈2 min、E2≈3.5 min 每条 → 全组约 **20–25 分钟**。**同一 2 小时窗口内做完。**
**前置**：broker 还开着（1883 在听）；cwd 在 `e2-agent-placement/`。

**执行顺序（已定死）**：

| 序号 | 臂 | `--pad-k` | `--seed` | 备注前缀 |
|---|---|---|---|---|
| 1 | E0 | 1 | 0 | A2-P2-E0-pad1-r0 |
| 2 | E1 | 16 | 1 | A2-P2-E1-pad16-r1 |
| 3 | E2 | 100 | 2 | A2-P2-E2-pad100-r2 |
| 4 | E0 | 1 | 1 | A2-P2-E0-pad1-r1 |
| 5 | E1 | 16 | 2 | A2-P2-E1-pad16-r2 |
| 6 | E2 | 100 | 0 | A2-P2-E2-pad100-r0 |
| 7 | E0 | 1 | 2 | A2-P2-E0-pad1-r2 |
| 8 | E1 | 16 | 0 | A2-P2-E1-pad16-r0 |
| 9 | E2 | 100 | 1 | A2-P2-E2-pad100-r1 |

命令模板（逐条复制，改三处）：

```bash
.venv/bin/python scripts/run_latency_bench.py \
  --agent cloud --path P2 --n 200 --seed <0|1|2> --bus-mode broker \
  --max-tokens 384 --pad-k <1|16|100> --notes "A2-P2-E<0|1|2>-pad<K>-r<0|1|2>"
```

**每条跑完必须三查**（在 `summary.json` / `manifest.json` 里核，不在命令行猜）：

1. `manifest.agent_config.pad_k == <传入值>` 且 `agent_config.max_tokens == 384`；
   另应出现 `agent_config_hash`（与 `config_hash` 不同——后者只覆盖 BenchSpec）。
2. `summary.tokens.out_p50`：E0≈**16**、E1≈**61**、E2≈**313**；
   `tokens.prompt_mean` 三臂都应 ≈**154**（若某臂明显不同 → 提示词被改动，停）。
3. `n_ok == 200`、`n_failed == 0`、`legs_ms.infer.p50` 占比 >90%。

**预期量级**（探索性 25 次，不进数据）：E0 ≈ 470 ms、E1 ≈ 580 ms、E2 ≈ 890 ms；
E2/E0 比值 ≈ 1.9（协议阈值 ≥1.5，证伪线 <1.2）。

**把这些贴回来**：9 行 `summarize_runs` 表（现在带 `pad` 与 `out` 两列）+ 首末 `created_utc`。
若有 run 的 `n_failed>0` 或偏离预期，照实贴，别删。

**Stop here**：9 个跑完、表贴回来即止，不再往下走。
