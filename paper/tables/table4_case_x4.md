**X4 audit of one machine-tool builder's three-tier hierarchy (brain--cerebellum--execution), anonymised. Columns A2/A0 give the verdict of each measured agent class on that tier's period (A admissible, D degraded, U unstable); cloud $T_{c,\min}=1985$ ms, rule $T_{c,\min}=10.6$ ms.**

| tier (anonymised) | class | $T_c$ (ms) | decision | A2 cloud | A0 rule |
|---|---|---|---|---|---|
| cloud planning (brain) | L6 | 60000 | re-plan, quote, diagnose | A | A |
| edge gateway (cerebellum) | L5 | 10000 | adaptive feed / thermal strategy | A | A |
| station controller | L4 | 1000 | compensation update | D | A |
| station controller | L3 | 10 | thermal guard reaction | U | D |
| motion controller | L2 | 1 | trajectory interpolation | U | D |
| drive | L1 | 0.1 | current / torque loop | U | U |
