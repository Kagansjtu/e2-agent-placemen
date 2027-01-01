**Loop classes and the per-cycle budget $\alpha T_c$ ($\alpha=0.5$).**

| class | $T_c$ (ms) | rate | role | $\alpha T_c$ (ms) |
|---|---|---|---|---|
| L1 | 0.1 | 10 kHz | servo current loop | 0.05 |
| L2 | 1 | 1 kHz | position interpolation | 0.5 |
| L3 | 10 | 100 Hz | spindle thermal guard | 5 |
| L4 | 1000 | 1 Hz | thermal compensation | 500 |
| L5 | 10000 | 0.1 Hz | adaptive process | 5000 |
| L6 | 60000 | 1/min | production scheduling | 30000 |
