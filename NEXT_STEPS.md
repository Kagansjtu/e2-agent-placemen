# NEXT_STEPS — 第三轮：收尾四块（R / A0 / B / C）—— 已全部完成（2027-01-01 20:35）

> **状态：四块 + 附带块 R2 已跑完并判读**（protocol §5.7 A0、§5.8 B、§5.9 C、§6.5 R/R2）。
> 本文件保留为当时的执行单与口径留档，不再有新块；后续工作（图表脚本、X4 匿名审计表、正文）由 WorkBuddy 侧做。
> 台账见 `RESULTS.md`（`scripts/make_ledger.py` 生成）。
>
> 前两轮已完成：① 基础 6 格（A2 P1/P2，已被块 B 取代）；② P3 输出长度九格（v1.2）。

**统一前置**：cwd 在 `e2-agent-placement/`；`.env` 里有 `E2_CLOUD_KEY`（git-ignored）；
broker 在 1883 上听着（`lsof -i :1883` 应有进程；没起就 `scripts/run_broker.py`）。
**统一交付**：每块跑完，把 `summarize_runs` 那张表 + 首末 `created_utc` 原样贴回。

| 块 | 内容 | 花不花钱 | 预计 | 独占 2 h 窗口？ |
|---|---|---|---|---|
| R | X3 正式扫频（3 条 τ 曲线 × 30 seeds） | 否 | < 1 min | 否（纯本地确定性仿真） |
| A0 | 规则代理基线补到 n=1000（4 格） | 否 | 3–5 min | 否 |
| B | 基础 6 格**清洁树重跑**（P1×3 + P2×3） | 是（≈1.2 元） | 12–14 min | **是** |
| C | C/D 因子块（L0×2、L1、L2×2、N1） | 是（≈1.5 元） | 13–16 min | **是** |

---

## Step 0 — 自检（不要跳）

```bash
git status --short        # 必须为空（干净树）；有改动先问用户，不要自己提交
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp     # 期望 36 passed
lsof -i :1883 | head -3   # 有 LISTEN 才算 broker 活着
```

**验收**：36 passed、树干净、1883 有进程。三条都过才进块 R；不过就把原文贴回去停住。

---

## 块 R — X3 正式扫频（3 条命令，< 1 分钟）

```bash
.venv/bin/python scripts/run_plant_sweep.py --tau 1  --seeds 30
.venv/bin/python scripts/run_plant_sweep.py --tau 3  --seeds 30
.venv/bin/python scripts/run_plant_sweep.py --tau 10 --seeds 30
```

每条命令打印 `run_dir: results/x3_boundary/<run_id>`、`delta_crit (PM=0, analytic)`、
`empirical 50% failure` 和一张 δ 表。

**验收/回报**（每条一行）：`run_dir` 尾号、`delta_crit_pm0`、`delta_crit_empirical`、
δ=0.5 / 1 / 2 / 4 的失稳率（`fail%` 列）。

**预期量级**：τ=3 时解析 5.24、经验 4.0（与 20 种子预检一致）；τ=1 / τ=10 的解析值不同，
经验值允许不同——**不要因为数值不一样就重跑**，那正是敏感性曲线本身的结果。

---

## 块 A0 — 规则代理基线补到 n=1000（4 条命令，3–5 分钟）

```bash
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P0 --n 1000 --seed 0 --notes "A0-P0-L0-N0-n1000"
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P1 --n 1000 --seed 0 --notes "A0-P1-L0-N0-n1000"
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P1 --n 200  --seed 0 --load L1 --notes "A0-P1-L1-N0-n200"
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P2 --n 1000 --seed 0 --bus-mode broker --notes "A0-P2-L0-N0-n1000"
```

**验收/回报**：四条各一行 `run_id / n_ok / n_failed / p50 / p95 / σ / Tmin_ms / 六带`，
外加第 3 条的 `summary.load.observed`（**非空即可**；该格只跑 ~0.3 s，短于 1–2 s 的统计窗口，
所以 `telemetry_hz` 可能是 `null`——实测频率以块 C 的云端 L1/L2 格为准）。

**预期**：P0 的 p50 仍是 0.002–0.003 ms 量级；P1 ≈0.5 ms；P2(broker) ≈1.8 ms、σ≈0.2 ms；
六带为 `U D A A A A` 附近（P1/P2 的 T_c,min ≈ 2 ms / 5.5 ms → 只有 L1 失稳、L2 退化）。

---

## 块 R2 — X3 细化补充（3 条命令，< 1 分钟，免费，仅稳健性附注）

块 R 的粗网格在 δ=4 处被"尾段 RMS>0.10、扰动后仅 18 T_c"的告警线跨过，导致 τ=3 记为 4.0、τ=1/10 记为 5.0
（protocol §6.5）。本块用细网格 + 长窗（400 T_c）把真实崩溃边界测出来，**不替换正式 X3**。

```bash
.venv/bin/python scripts/run_plant_sweep.py --tau 1  --seeds 30 --n-tc 400 --deltas 3.5,3.75,4,4.25,4.5,4.75,5,5.25
.venv/bin/python scripts/run_plant_sweep.py --tau 3  --seeds 30 --n-tc 400 --deltas 3.5,3.75,4,4.25,4.5,4.75,5,5.25
.venv/bin/python scripts/run_plant_sweep.py --tau 10 --seeds 30 --n-tc 400 --deltas 3.5,3.75,4,4.25,4.5,4.75,5,5.25
```

**回报**：每条一行 `run_id 尾号 + delta_crit_empirical + δ=3.5…5.25 的 fail% 行`。
**预期**：τ=1 → 5.0、τ=3 → 4.75、τ=10 → 4.5（与 §6.5(b) 的离散 PM 顺序一致）；不因数值不同而重跑。

---

## 块 B — 基础 6 格在清洁树重跑（6 条命令，12–14 分钟，**同一 2 h 窗口**）

旧六格中 2 格是脏树（`git_dirty: true`）。整组重跑取干净证据；旧六格**不删不进表**（标 superseded）。

**执行顺序（已定死，不临场挑）**——与首轮相同的交错：

```bash
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200 --seed 0 --notes "A2-P1-L0-N0-r0-clean"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 1 --bus-mode broker --notes "A2-P2-L0-N0-r1-clean"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200 --seed 2 --notes "A2-P1-L0-N0-r2-clean"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 0 --bus-mode broker --notes "A2-P2-L0-N0-r0-clean"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200 --seed 1 --notes "A2-P1-L0-N0-r1-clean"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 2 --bus-mode broker --notes "A2-P2-L0-N0-r2-clean"
```

**每条三查**（在 `summary.json` / `manifest.json` 里核）：

1. `manifest.git_dirty == false` 且 `manifest.git_sha == 当前 HEAD`（六条必须同 sha）；
2. `n_ok == 200`、`n_failed == 0`、`legs_ms.infer.p50 / latency_ms.p50 > 0.9`；
3. `manifest.bus_mode`：P1 应 `inproc`，P2 必须 `broker`；`manifest.load == "L0"`、`fault == "N0"`。

**预期量级**：p50 400–700 ms；Tmin 1.9–2.2 s；六带 `U U U D A A`。
**若某条 n_failed > 0**：照实记，不要删、不要重跑超过一次，整块跑完统一报。

---

## 块 C — C/D 因子块（6 条命令，13–16 分钟，**同一 2 h 窗口**，与 B 块**分开**窗口）

预注册执行顺序（交错；`--load L2` 会自动起一个独立加载进程，`--fault N1` 会自动起用户态中继）：

```bash
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 0 --bus-mode broker --notes "A2-P2-C0-L0N0-r0"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 1 --bus-mode broker --load L2 --notes "A2-P2-C2-L2N0-r1"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 2 --bus-mode broker --fault N1 --notes "A2-P2-C4-L0N1-r2"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 0 --bus-mode broker --load L1 --notes "A2-P2-C1-L1N0-r0"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 1 --bus-mode broker --notes "A2-P2-C0-L0N0-r1"
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 2 --bus-mode broker --load L2 --notes "A2-P2-C2-L2N0-r2"
```

**每条三查**：

1. `manifest.load` / `manifest.fault` 与命令一致；N1 那条还要 `manifest.fault_injection == "userspace-tcp-relay"`，
   且 `summary.impair` 里 `connections ≥ 1`、`chunks > 0`（`held` 可以是 0：1% 丢包在 200 次调用里期望只扣几次块）；
2. L1/L2 那条 `summary.load.observed` 非空：`telemetry_hz` ≈ 70–100；L2 另有 `sub_hz`（**8 个订阅合计**，本机实测数百/s）。
   脚本会在开跑前**等加载进程连上**（`t=0` 那行），连不上直接报错不落盘；若 `observed` 仍为空或 `sub_hz` 为 null → 停下报告；
3. `n_ok == 200`、`n_failed == 0`。

**回报**：六行 `summarize_runs` 表（带 `ld` / `flt` 两列）+ 首末 `created_utc` + 三条 `observed` / `impair` 摘要。

**Stop here**：六条跑完贴表即止。判读由用户方（WorkBuddy）做，**CodeBuddy 不要下结论、不要挑格子**。

---

## 常驻纪律（每块都适用）

- **一次只跑一条命令**，上一条结束再起下一条（OPC UA 4841 端口互斥）。
- **不要修改任何 `.py` / `protocol.md` / `config/bench.yaml`**；发现要改的，停下来报告。
- **不要删、不要重命名、不要改 `results/` 下的任何文件**。
- 报错就贴 stderr 原文；同一命令最多重试一次。
- 每块结束时说一句：这一块产出了哪几个 run_id、对应 `protocol.md` 哪一节。
