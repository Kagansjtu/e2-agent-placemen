# RESULTS — 运行台账（自动生成）

由 `scripts/make_ledger.py` 扫描 `results/` 生成，**不要手改**；重跑脚本即可。
`status`: `formal` = 可进正文；`dirty` = 跑时工作树未提交，不进主表；`superseded` = 保留在盘但已被后续正式 run 取代。

## E2 时延测试台（results/e2_latency）

| run_id | notes | agent | P | bus | load | fault | n | fail | p50 | p95 | σ | Tmin(ms) | bands | git | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `20270101T034320894Z-b4388ae1-s0` |  | A0-rule | P0 | inproc |  |  | 500 | 0 | 0.002 | 0.003 | 0.004 | 0.03 | `AAAAAA` |  | superseded |
| `20270101T034324527Z-a2e73b14-s0` |  | A0-rule | P1 | inproc |  |  | 200 | 0 | 0.512 | 0.704 | 0.093 | 1.97 | `UDAAAA` |  | superseded |
| `20270101T034327389Z-d842ca60-s0` |  | A0-rule | P2 | inproc |  |  | 200 | 0 | 0.792 | 0.853 | 0.067 | 2.11 | `UDAAAA` |  | superseded |
| `20270101T041222672Z-ba97eb64-s0` |  | A0-rule | P2 | broker |  |  | 100 | 0 | 1.841 | 2.136 | 0.198 | 5.46 | `UDAAAA` | aa6c0f6 | superseded |
| `20270101T082657017Z-9e26f812-s0` | A2-P1-L0-r0 | A2-cloud-llm | P1 | inproc |  |  | 200 | 0 | 394.970 | 603.249 | 96.867 | 1787.70 | `UUUDAA` | 01e164a | superseded |
| `20270101T085140458Z-9e26f812-s0` | A2-P1-L0-r0 | A2-cloud-llm | P1 | inproc |  |  | 200 | 0 | 404.081 | 638.771 | 106.696 | 1917.72 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T085353931Z-f8649f79-s1` | A2-P2-L0-r1 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 409.984 | 688.925 | 123.098 | 2116.44 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T085609311Z-e3bdb034-s2` | A2-P1-L0-r2 | A2-cloud-llm | P1 | inproc |  |  | 200 | 0 | 397.270 | 621.171 | 107.819 | 1889.25 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T085914316Z-e49e0185-s0` | A2-P2-L0-r0 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 461.991 | 986.404 | 231.244 | 3360.27 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T090413832Z-d8aed2e5-s1` | A2-P1-L0-r1 | A2-cloud-llm | P1 | inproc |  |  | 200 | 0 | 390.500 | 682.487 | 124.894 | 2114.34 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T090546047Z-5387629c-s2` | A2-P2-L0-r2 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 390.981 | 648.600 | 122.677 | 2033.26 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T091144381Z-fcf6d6a7-s0` | A2-P2-L0-tok64-r0 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 393.778 | 655.729 | 114.597 | 1999.04 | `UUUDAA` | 5b7e20f | superseded |
| `20270101T093323792Z-66fc61ee-s0` | A2-P2-E0-pad1-r0 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 416.153 | 630.148 | 99.988 | 1860.22 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T093503691Z-3fbede77-s1` | A2-P2-E1-pad16-r1 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 503.433 | 713.171 | 96.904 | 2007.77 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T093658295Z-70f4740c-s2` | A2-P2-E2-pad100-r2 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 855.073 | 1090.275 | 153.760 | 3103.11 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T094007229Z-8fc021b2-s1` | A2-P2-E0-pad1-r1 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 425.588 | 637.430 | 100.308 | 1876.71 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T094145401Z-224b3a8d-s2` | A2-P2-E1-pad16-r2 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 483.647 | 685.347 | 98.646 | 1962.57 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T094337945Z-4597df58-s0` | A2-P2-E2-pad100-r0 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 842.013 | 1452.005 | 196.295 | 4081.78 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T094646435Z-5f42e6ba-s2` | A2-P2-E0-pad1-r2 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 416.834 | 664.276 | 112.564 | 2003.93 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T094823461Z-faeb1c05-s0` | A2-P2-E1-pad16-r0 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 480.735 | 728.778 | 105.749 | 2092.05 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T095015314Z-3d4a546e-s1` | A2-P2-E2-pad100-r1 | A2-cloud-llm | P2 | broker |  |  | 200 | 0 | 824.729 | 1299.073 | 168.625 | 3609.90 | `UUUDAA` | 1b66fa5 | formal |
| `20270101T112907682Z-aabd2d17-s0` | A0-P0-L0-N0-n1000 | A0-rule | P0 | inproc | L0 | N0 | 1000 | 0 | 0.002 | 0.004 | 0.003 | 0.03 | `AAAAAA` | 89aeb53 | formal |
| `20270101T112911807Z-449b20f0-s0` | A0-P1-L0-N0-n1000 | A0-rule | P1 | inproc | L0 | N0 | 1000 | 0 | 0.429 | 0.618 | 0.102 | 1.85 | `UDAAAA` | 89aeb53 | formal |
| `20270101T112922243Z-84c936ba-s0` | A0-P1-L1-N0-n200 | A0-rule | P1 | inproc | L1 | N0 | 200 | 0 | 0.687 | 2.421 | 0.765 | 9.43 | `UDAAAA` | 89aeb53 | formal |
| `20270101T112936856Z-537eb793-s0` | A0-P2-L0-N0-n1000 | A0-rule | P2 | broker | L0 | N0 | 1000 | 0 | 1.908 | 3.207 | 0.705 | 10.64 | `UDDAAA` | 89aeb53 | formal |
| `20270101T120613782Z-5be12e39-s0` | A2-P1-L0-N0-r0-clean | A2-cloud-llm | P1 | inproc | L0 | N0 | 200 | 0 | 417.136 | 680.665 | 133.251 | 2160.84 | `UUUDAA` | 6590564 | formal |
| `20270101T120751175Z-956e7013-s1` | A2-P2-L0-N0-r1-clean | A2-cloud-llm | P2 | broker | L0 | N0 | 200 | 0 | 411.553 | 709.972 | 118.554 | 2131.27 | `UUUDAA` | 6590564 | formal |
| `20270101T120927874Z-0f38953e-s2` | A2-P1-L0-N0-r2-clean | A2-cloud-llm | P1 | inproc | L0 | N0 | 200 | 0 | 402.321 | 678.226 | 120.885 | 2081.76 | `UUUDAA` | 6590564 | formal |
| `20270101T121102804Z-892acda0-s0` | A2-P2-L0-N0-r0-clean | A2-cloud-llm | P2 | broker | L0 | N0 | 200 | 0 | 416.471 | 674.316 | 106.107 | 1985.27 | `UUUDAA` | 6590564 | formal |
| `20270101T121239234Z-5c2352fd-s1` | A2-P1-L0-N0-r1-clean | A2-cloud-llm | P1 | inproc | L0 | N0 | 200 | 0 | 409.647 | 673.359 | 146.385 | 2225.03 | `UUUDAA` | 6590564 | formal |
| `20270101T121414718Z-97b0ac54-s2` | A2-P2-L0-N0-r2-clean | A2-cloud-llm | P2 | broker | L0 | N0 | 200 | 0 | 448.839 | 710.812 | 165.831 | 2416.61 | `UUUDAA` | 6590564 | formal |
| `20270101T122505320Z-d073642f-s0` | A2-P2-C0-L0N0-r0 | A2-cloud-llm | P2 | broker | L0 | N0 | 200 | 0 | 393.864 | 648.489 | 123.774 | 2039.62 | `UUUDAA` | f13c547 | formal |
| `20270101T122637648Z-97af8dea-s1` | A2-P2-C2-L2N0-r1 | A2-cloud-llm | P2 | broker | L2 | N0 | 200 | 0 | 417.325 | 656.820 | 112.045 | 1985.91 | `UUUDAA` | f13c547 | formal |
| `20270101T122833974Z-bcb34fb8-s2` | A2-P2-C4-L0N1-r2 | A2-cloud-llm | P2 | broker | L0 | N1 | 200 | 0 | 470.296 | 754.152 | 136.180 | 2325.38 | `UUUDAA` | f13c547 | formal |
| `20270101T123024995Z-6b8a4276-s0` | A2-P2-C1-L1N0-r0 | A2-cloud-llm | P2 | broker | L1 | N0 | 200 | 0 | 443.023 | 701.528 | 126.046 | 2159.33 | `UUUDAA` | f13c547 | formal |
| `20270101T123212265Z-7c3dc181-s1` | A2-P2-C0-L0N0-r1 | A2-cloud-llm | P2 | broker | L0 | N0 | 200 | 0 | 398.910 | 653.201 | 111.114 | 1973.08 | `UUUDAA` | f13c547 | formal |
| `20270101T123344391Z-c3aec610-s2` | A2-P2-C2-L2N0-r2 | A2-cloud-llm | P2 | broker | L2 | N0 | 200 | 0 | 431.349 | 658.440 | 105.467 | 1949.68 | `UUUDAA` | f13c547 | formal |

## X3 稳定性扫频（results/x3_boundary）

| run_id | tau | n_tc | deltas | δ_crit (PM=0) | δ_crit (grid) | git | status |
|---|---|---|---|---|---|---|---|
| `20270101T034333352Z-871b14f8-s0` | 3 | 160 | `0,0.25,0.5,1,1.5,2,2.5,3,4,5,6` | 5.236 | 4.0 |  | superseded |
| `20270101T105003474Z-4eae0113-s0` | 1 | 160 | `0,0.25,0.5,1,1.5,2,2.5,3,4,5,6` | 5.236 | 5.0 | db6cd50 | formal |
| `20270101T105005459Z-62ecc0f6-s0` | 3 | 160 | `0,0.25,0.5,1,1.5,2,2.5,3,4,5,6` | 5.236 | 4.0 | db6cd50 | formal |
| `20270101T105007206Z-929fddab-s0` | 10 | 160 | `0,0.25,0.5,1,1.5,2,2.5,3,4,5,6` | 5.236 | 5.0 | db6cd50 | formal |
| `20270101T112946578Z-c869842f-s0` | 1 | 400 | `3.5,3.75,4,4.25,4.5,4.75,5,5.25` | 5.236 | 5.0 | 89aeb53 | formal |
| `20270101T112949693Z-14096f65-s0` | 3 | 400 | `3.5,3.75,4,4.25,4.5,4.75,5,5.25` | 5.236 | 4.75 | 89aeb53 | formal |
| `20270101T112952701Z-9e918b40-s0` | 10 | 400 | `3.5,3.75,4,4.25,4.5,4.75,5,5.25` | 5.236 | 4.5 | 89aeb53 | formal |

