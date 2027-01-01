# e2-agent-placement

第二篇论文（*Where May an Agent Sit?*）的**时延放置测试台**：测 LLM/规则智能体在 IIoT 控制环里的
端到端时延，并用可证伪的准入判据判定它能落在哪一层。

- 协议与判据：`protocol.md`（v1.1，改阈值必须先升版本）
- 交付给 CodeBuddy 的工作方式：它负责在本仓库里跑数、扩实验、生成图表；
  **口径以 `protocol.md` 为准，不改判据，不删失败样本**。

## 快速开始

```bash
cd e2-agent-placement
uv pip install --python .venv/bin/python -r requirements.txt   # 或 uv venv 后安装

# 1) 约束检查（36 项，含 OPC UA 往返与 N1 中继）
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp

# 2) 基线：控制器内规则代理（最快，先确认管道通）
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P0 --n 500

# 3) 走 OPC UA 的规则代理
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P1 --n 500

# 4) 完整栈：先起 broker（本机无 mosquitto，用 venv 内的 amqtt），再跑 broker 模式
.venv/bin/python scripts/run_broker.py &          # 127.0.0.1:1883，另开终端或后台
.venv/bin/python scripts/run_latency_bench.py --agent rule --path P2 --n 500 --bus-mode broker
#    仅验管道时可用 --bus-mode inproc，但 manifest 会标 inproc，不可进论文

# 5) 本地模型（先 ollama pull qwen2.5:3b-instruct-q4_K_M）
.venv/bin/python scripts/run_latency_bench.py --agent local --path P2 --n 200 --bus-mode inproc

# 6) 云端模型（路线 A）：先把 key 写进 .env（模板见 .env.example），再探针一次
cp .env.example .env && $EDITOR .env          # 填 E2_CLOUD_KEY=sk-...
.venv/bin/python scripts/check_cloud.py --n 5  # 验 key / 模型名 / 思考模式是否关闭 / 基线延迟
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200   # 不需 broker
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --bus-mode broker

# 7) X3 稳定性扫频
.venv/bin/python scripts/run_plant_sweep.py --seeds 30
```

每次调用在 `results/<experiment>/<run_id>/` 写 `manifest.json` / `raw.csv` / `summary.json`，
**同名目录存在即报错**（不允许覆盖）。

## 结构与口径

| 文件 | 职责 |
|---|---|
| `protocol.md` | 命题 P1–P4、因子、样本量、指标公式、阈值、追溯规则（权威） |
| `src/ebp/core.py` | 时钟、manifest、分位数+bootstrap CI、准入判据 `AdmissibilityRule`、环类表 |
| `src/ebp/plant.py` | 归一化闭环仿真（X3）、热误差 FOPDT（X1 种子） |
| `src/ebp/agents.py` | A0 规则 / A1 本地 Ollama / A2 云端 OpenAI 兼容；`parse_action` 容忍解析 |
| `src/ebp/opcua_server.py` | `BenchServer`（控制器侧变量）+ `BenchClient` |
| `src/ebp/bus.py` | `InProcBus` / `MqttBus`（aiomqtt）/ `Spool`（断连不丢的 SQLite 缓冲） |
| `src/ebp/harness.py` | P0/P1/P2 三条测量路径、四段时间戳、run 落盘与汇总 |
| `scripts/` | 命令行入口（CLI） |
| `tests/` | 26 项断言，含"腿和=总时延"、断连零丢失、不可覆盖 |

## 已实测 / 未实测（截至 2027-01-01，本机 Apple M2 8 GB）

> 协议 v1.3：`manifest.agent_config` 记录生效的 agent 配置；P3 用 `pad_k` 三臂（16/61/313 tokens）驱动实测输出长度；
> 因子 C/D 由 `--load L1|L2`（独立进程加载）与 `--fault N1`（用户态 TCP 中继）实现，manifest 记 `load` / `fault` / `fault_injection`。

| 项 | 状态 | 证据 |
|---|---|---|
| P0 规则代理 | ✅ 已跑 | 500 次，p50 0.0023 ms / p95 0.0035 ms |
| P1 规则代理（OPC UA） | ✅ 已跑 | 200 次，p50 0.512 ms / p95 0.704 ms（腿和既有文献值也吻合） |
| P2 规则代理（inproc） | ✅ 已跑 | 200 次，p50 0.792 ms / p95 0.853 ms（**inproc 标记，不可进论文**） |
| P2 规则代理（**broker**） | ✅ 已跑 | n=100 broker 模式：p50 1.841 / p95 2.136 ms，T_c,min=5.46 ms（`20270101T041222672Z-ba97eb64-s0`）|
| X3 扫频 | ✅ 已跑 | 20 seeds：解析 δ_crit=5.236，经验 4.0 |
| A1 本地 3B | ⚠️ 待 ollama pull | 接口与 prompt 在，未在 8 GB 机器上验证 |
| A2 云端 | ⚠️ 待 `E2_CLOUD_KEY` | 重试/超时/解析失败计数已写 |
| N2 断连 300 s | ⚠️ 待接线 | `Spool` 已通过零丢失断言，桥接层尚未挂上 |

## 这台机器够不够

够。E2 是**单机时延测量**，不要 GPU 集群：OPC UA + MQTT + 本地 3B 模型的峰值内存约 3 GB。
8 GB 的硬约束只有一条——**别在 8 GB 上跑 7B**（4.7 GB 权重 + 系统会走 swap，p99 会失真）；
要对比 7B/70B 时，租一台带 GPU 的按小时计费的机器（或换 16 GB 以上的 Mac）重跑 A1，manifest 会自动区分。

## 硬约束（CodeBuddy 请照此执行）

1. `raw.csv` 只读；改口径 = 改 protocol 版本 + 改代码 + 重跑，不是编辑结果。
2. 论文里每个数字能写成 `run_id + 字段 + 分位`；表由脚本从 `summary.json` 生成，不手抄。
3. `bus_mode=inproc` 的 run、warmup 数据、任何合成代理，不得进入论文数字。
4. 超时/解析失败按右删失保留，报告删失率；不删样本、不重试到"好看"为止。
5. 固定种子（LLM 温度 0.2、seed 固定），每格 3 次 warmup 丢弃；换机器→换 run_id。
