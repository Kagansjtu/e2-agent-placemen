# AGENTS.md — 本仓库的工作约定（给 CodeBuddy 及任何自动化助手）

**项目**：第二篇论文 *Where May an Agent Sit?* 的 E2 时延测试台。测 LLM / 规则代理在
IIoT 控制环里的端到端时延，并用判据 `U = L95 + 3σ ≤ α·T_c` 判定它能落在哪一层（L1–L6）。

**唯一口径**：`protocol.md`（v1.3）。README 只作导航；两者冲突时以 protocol 为准。

## 硬约束（违反任何一条，停下问人，不要继续）

1. **判据与阈值冻结**：`alpha = 0.5`、`delta_crit = 4.0`、`U = L95 + 3σ`。
   `tests/` 已锁定这几项；要改语义必须升协议版本，不能只改代码。
2. **改协议先升版本**：在 `protocol.md` 的修订表加一行（v1.3），写明日期、改了什么、为什么。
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
11. **因子 C/D 只走命令行**：`--load L1|L2`、`--fault N1` 由脚本自己起加载进程 / 用户态中继，
    manifest 自动记 `load` / `fault` / `fault_injection`。**不得手改这些字段**，也不得
    在不开 `--load/--fault` 的情况下把场次标成 L2/N1（v1.3 §5.6）。

## 每步的工作方式（重要）

- **一次只做 `NEXT_STEPS.md` 里的一步**。动手前先向用户复述：要跑的命令、预期输出、验收标准，
  等确认后再执行。
- 跑完必须回报这几项：`run_id`、`n_ok / n_failed`、`p50 / p95 / p99`、`std`、`p95_ci95`、
  `legs_ms` 三段中位数、本次耗时。
- 出错就贴 stderr 原文，不猜、不自作主张重试超过一次（HTTP 层已有 `max_retries: 2`）。
- 每步结尾一句话：这一步产出了哪几个 run_id、能支撑论文里的哪条结论。

## 命令速查

```bash
# 测试（必须 36 passed）
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp

# 云端探测（key / 模型 / 思考模式 / 基线延迟）
.venv/bin/python scripts/check_cloud.py --n 5

# P1（OPC UA 直连，不经 MQTT）
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P1 --n 200 --seed 0 --notes "A2-P1-L0-r0"

# P2（OPC UA → MQTT → agent → 回写）。先起 broker，再跑：
.venv/bin/python scripts/run_broker.py            # 另一个终端；直到 Ctrl-C
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 0 --bus-mode broker

# 因子 C：背景负载（L1 遥测 100 Hz；L2 再加 8 个 1 kHz 订阅）
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 1 \
  --bus-mode broker --load L2 --notes "A2-P2-C2-L2N0-r1"

# 因子 D：网络故障（N1 = 50 ms RTT + 1% 丢包，用户态中继；只限 cloud）
.venv/bin/python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --seed 2 \
  --bus-mode broker --fault N1 --notes "A2-P2-C4-L0N1-r2"

# X3 正式扫频（纯本地，免费）
.venv/bin/python scripts/run_plant_sweep.py --tau 3 --seeds 30

# 把若干 run 汇成一张表（带 ld / flt / pad / out 列）
.venv/bin/python scripts/summarize_runs.py results/e2_latency/<run_id1> results/e2_latency/<run_id2>

# 生成论文图 1-5 与表 1-4（读 results/，写 paper/）
# 注意：matplotlib 在 /usr/bin/python3 与 .venv 里都有（uv 装过 3.11.2）；沿用系统 python
PYTHONPATH=src /usr/bin/python3 scripts/make_artifacts.py

# 正文静态自检（无需 LaTeX 工具链）：\input 是否存在、环境配对、ref/label、cite/bib、图文件、页数估计
.venv/bin/python scripts/check_tex.py conf            # 会议精简稿 paper/conf/
.venv/bin/python scripts/check_tex.py                 # SCI 全稿 paper/

# 会议精简稿（7 页，SPIE A4 单栏）—— 投稿用这份
/usr/bin/python3 scripts/build_docx.py conf           # -> paper/word/IWACCE2027_agent_placement.docx
/usr/bin/python3 scripts/proof_docx.py IWACCE2027_agent_placement.docx   # -> paper/word/IWACCE2027_agent_placement_proof.html
node scripts/proof_render.js paper/word/IWACCE2027_agent_placement_proof.html /tmp/conf.pdf

# SCI 全稿（13–14 页，已冻结在 tag sci-full-v1）
/usr/bin/python3 scripts/build_docx.py                # -> paper/word/IWACCE2027_agent_placement_full.docx
```


## 目录地图

```
protocol.md             冻结的口径（v1.3）—— 唯一准绳
config/bench.yaml       bench 与三个 agent 的配置（每次 run 的 manifest 记它的 hash）
src/ebp/core.py         manifest / 分位数 / 判据（设计线 α=0.5、阈值 δ=4.0）
src/ebp/harness.py      三条路径 P0 / P1 / P2、summary、写盘
src/ebp/agents.py       RuleAgent / LocalLLMAgent(Ollama) / CloudLLMAgent(DeepSeek)
src/ebp/opcua_server.py OPC UA 服务端与客户端
src/ebp/bus.py          MQTT 总线与 Spool（零丢失）
src/ebp/impair.py       N1 的用户态 TCP 中继（延迟 + 扣留式丢包），manifest 标 userspace-tcp-relay
scripts/                可执行入口（run_latency_bench / run_broker / run_bg_load / run_plant_sweep / summarize_runs / make_ledger / make_artifacts / build_docx / proof_docx / proof_render.js / sync.sh）
tests/                  36 项断言
results/e2_latency/     不可变 run 目录（git-ignored，本地保存）
paper/                  SCI 全稿：main.tex + sections/*.tex + tables/*（tag sci-full-v1 冻结，勿动）
paper/conf/             会议精简稿：main.tex + sections/*（7 节）+ tables/table2（Table 1 放置矩阵）
paper/figures/          共享图源 fig0_framework（会议稿 Fig.1）+ fig1..fig5（pdf+png，期刊风重绘）
paper/word/            Word 版：IWACCE2027_agent_placement.docx（会议稿，7 页）、
                        IWACCE2027_agent_placement_full.docx（SCI 全稿）、spie_a4_shell.docx（空白模板壳）
```

## 已知坑（测试）

- `test_p0_in_controller` 原先断言 `p95 < 20 ms`（n=30）。P0 是本地函数调用，p95 实际 ≈ 一次
  被 OS 调度/GC 抢占的样本值，首跑偶发超线（2027-01-01 Step 0 出现过一次 `1 failed, 35 passed`，
  重跑连续 3 次全过）。现改为**中位紧、尾部松**：`p50 < 5 ms` 且 `p95 < 200 ms`。判读时看 `p50`，
  不要因为 `p95` 数值大就以为 P0 退化了。

## 当前状态（2027-01-01，protocol v1.3）

- 测试：`36 passed`。
- 已有正式数据：基础 6 格（A2 P1×3、P2×3；旧 6 格已由块 B 清洁树取代，全部标 superseded）、
  P3 三臂九格（`pad_k` 1/16/100，实测 16/61/313 token）、**块 R**（X3 三条，Δcrit 解析 5.236 与 τ 无关，
  粗网格边界 4.0–5.0 为告警阈值产物）、**块 R2**（细网格长窗边界 τ=1→5.0、τ=3→4.75、τ=10→4.5）、
  **块 A0**（`aabd2d17` P0 / `449b20f0` P1 / `84c936ba` P1+L1 / `537eb793` P2-broker，六带 AAAAAA / UDAAAA /
  UDAAAA / UDDAAA；A0 判读见 protocol §5.7）。
  **块 B 已完**（A2 基础 6 格清洁树，`6590564`，p50 402–449 ms、Tmin 1.99–2.42 s、六带全 `U U U D A A`；
  旧六格全标 superseded；见 protocol §5.8）。
- 运行台账：`RESULTS.md`（`scripts/make_ledger.py` 自动生成，勿手改；`formal` / `dirty` / `superseded` 三态）。
  **块 C 已完**（C/D 因子，`f13c547`：L2 通过（Tmin −1.0%/−2.8%）、L1 通过临界（+7.6%）、
  N1 Δp50=+73.9 ms 生效但 Tmin +15.9% 超 10% 门槛，六带不变；见 protocol §5.9）。
- **数据采集已收尾**：A0×4、A2 基础×6、P3×9、C/D×6、X3×3 + X3b×3，全部落盘。**A1 本地臂与 N2 不做**（v1.3 范围决定）。
- **图表已生成**（`scripts/make_artifacts.py` → `paper/figures/fig1..fig5`、`paper/tables/table1..4`、
  `paper/PROVENANCE.txt` 逐点 run_id、`paper/CAPTIONS.md` 英文图注）：图 1 判据两条带、图 2 时延与腿分解、
  图 3 输出长度斜坡、图 4 稳定边界、图 5 C/D 同窗；表 1 环类、表 2 放置矩阵（逐 run）、表 3 因子块、
  表 4 X4 匿名审计（大脑—小脑—执行）。
- **正文初稿已生成**（`paper/main.tex` + `sections/01..10`，IEEEtran conference 双栏；静态自检通过，
  估计 7.9 页）：I 引言、II 相关工作（14 篇文献，全部实引）、III 判据、IV 测试台与预注册、V 结果、
  VI X4 审计、VII 讨论（结论+设计规则+威胁）、VIII 结论、Compliance and Disclosure、参考文献。
  **待办：作者栏、资助/利益冲突措辞（文件内 TODO 注释）、按 IWACCE 官方模板核对格式、过一遍英文润色。**
- **Word 全稿已生成**（`paper/word/IWACCE2027_agent_placement_full.docx`，SPIE A4 单栏）：546 个行内/行间公式
  为原生 Word 公式（OMML，经 omml2mathml.xsl 往返校验全通过），5 图、4 表；校样 13–14 页（单栏太长，不能投会议）。
- **会议精简稿已生成（2027-01-02）**：原稿封存为 `paper/`（tag `sci-full-v1`，留给 SCI），
  另建 `paper/conf/`（7 节、约 3.7k 词、3 图 1 表）→ `paper/word/IWACCE2027_agent_placement.docx`，
  HTML 校样 **7 页**（末页留白约 40 pt / 3 行）。相对全稿删了图 2（时延 CDF/腿分解）、图 3（输出长度斜坡）、
  图 5（因子对比）、表 3（因子块）、表 4（X4 分层审计）——相应数值全部留在正文；
  合规压成一段；P1–P4 压成一段。构建/检查脚本多了一个可选的「源目录」参数（`conf`）。
- **会议稿第二轮修订（2027-01-02 晚）**：标题的 *Criterion* 改 *Strategy*；摘要 200 词、无任何
  公式/行内数学；引言中的环类表删除，新增 `fig0_framework` 两联框架图（a 环类阶梯 + b 四步流程，
  六环名称与周期改写进正文）；所有图注压成纯图名，面板细节移入正文；图 1–5 统一重绘为期刊风
  （Helvetica/Arial、细轴线、低饱和蓝/绿/赭配色、去装饰；旧配色与文字内容未变，数值均由
  `make_artifacts.py` 从 results/ 读取）；参考文献 15 条（8 条 2025–2026 新文献，删 4 条旧综述/
  提示词文献，刊名用 IEEE 缩写）；段后距 2.4 pt、文献 0 pt 仅对 `conf` 生效；`check_tex.py conf`
  通过，`pytest` 36 passed。全稿 `paper/` 文本未动（图源共享，已重绘）。
- 图表口径注意：图 3 标的是 1800 样本 pooled OLS（a=417, b=1.49, R²=0.691），9 点 run-level 拟合为
  a=399, b=1.41（正文作稳健性检查）；U 拟合 873+2.93N_out，底噪 1.75 s（旧口述 890/1.78 为不同加权）。
- 冒烟已验证（数据入 /tmp，不进论文）：N1 中继 1 条连接 49 块、扣留 1 块；L2 加载 100 Hz 写 + 8 订阅 ≈500–900 通知/s；
  L2 负载下规则代理 P2 3000 次 p50 2.13 ms、p95 4.13 ms、零超时。
