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
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp        # 期望 27 passed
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
