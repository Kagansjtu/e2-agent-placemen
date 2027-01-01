**On-loop classes used throughout the paper. An agent retained in a loop may spend at most $\alpha T_c$ of it, $\alpha=0.5$.**

| class | $T_c$ (ms) | rate | role | example decision | $\alpha T_c$ (ms) |
|---|---|---|---|---|---|
| L1 | 0.1 | 10 kHz | current / velocity servo | drive current loop | 0.1 |
| L2 | 1 | 1 kHz | position interpolation | servo following error | 0.5 |
| L3 | 10 | 100 Hz | spindle thermal guard | thermal safety pause | 5 |
| L4 | 1000 | 1 Hz | thermal compensation | compensation update | 500 |
| L5 | 10000 | 0.1 Hz | adaptive process | feed override / tool wear | 5000 |
| L6 | 60000 | 1/min | production scheduling | re-planning | 30000 |
