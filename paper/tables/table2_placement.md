**Placement matrix. $L$ in ms; $T_{c,\min}=(L_{95}+3\sigma)/\alpha$; bands follow the rule ($\alpha=0.5$, $\delta_{crit}=4$) over classes L1--L6 (A admissible, D degraded, U unstable).**

| agent | path | bus | run | $n$ | $L_{50}$ | $L_{95}$ | $\sigma$ | $T_{c,\min}$ (ms) | bands |
|---|---|---|---|---|---|---|---|---|---|
| A0 rule | P0 | inproc | aabd2d17-s0 | 1000 | 0.0022 | 0.0035 | 0.0030 | 0.025 | AAAAAA |
| A0 rule | P1 | inproc | 449b20f0-s0 | 1000 | 0.4291 | 0.6182 | 0.1018 | 1.85 | UDAAAA |
| A0 rule | P1+L1 | inproc | 84c936ba-s0 | 200 | 0.6872 | 2.421 | 0.7646 | 9.43 | UDAAAA |
| A0 rule | P2 | broker | 537eb793-s0 | 1000 | 1.908 | 3.207 | 0.7049 | 10.6 | UDDAAA |
| A2 cloud | P1 | inproc | 5be12e39-s0 | 200 | 417.1 | 680.7 | 133.3 | 2161 | UUUDAA |
| A2 cloud | P1 | inproc | 0f38953e-s2 | 200 | 402.3 | 678.2 | 120.9 | 2082 | UUUDAA |
| A2 cloud | P1 | inproc | 5c2352fd-s1 | 200 | 409.6 | 673.4 | 146.4 | 2225 | UUUDAA |
| A2 cloud | P2 | broker | 956e7013-s1 | 200 | 411.6 | 710.0 | 118.6 | 2131 | UUUDAA |
| A2 cloud | P2 | broker | 892acda0-s0 | 200 | 416.5 | 674.3 | 106.1 | 1985 | UUUDAA |
| A2 cloud | P2 | broker | 97b0ac54-s2 | 200 | 448.8 | 710.8 | 165.8 | 2417 | UUUDAA |
