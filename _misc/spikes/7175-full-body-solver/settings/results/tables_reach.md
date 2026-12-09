D5 (four pins, hips dragged), weights 3000 / 30, ankle 69. Mean over rigs of per-rig mean; (worst rig).

| scheme | D5 drag miss mm | hand slip mean mm (worst max) | foot slip max mm | D2 foot slip max mm | D2 max joint step deg |
|---|---|---|---|---|---|
| baseline | 5.3 (22.8) | 0.24 (2.2) | 0.01 | 1.5 | 6.6 |
| margin 1% | 7.8 (63.9) | 57.70 (741.4) | 11.14 | 124.6 | 9.6 |
| margin 3% | 14.8 (74.3) | 101.51 (1003.1) | 28.28 | 173.1 | 10.8 |
| margin 5% | 15.8 (85.9) | 84.95 (242.4) | 42.43 | 205.0 | 11.7 |
| relax pin w x0.05 within 3% of full | 1.7 (6.5) | 0.80 (7.3) | 0.21 | 29.4 | 7.1 |
| relax pin w x0.2 within 3% | 3.2 (13.3) | 0.52 (4.7) | 0.07 | 7.6 | 18.9 |
| clavicle +-40 deg | 5.3 (22.8) | 0.24 (2.2) | 0.01 | 1.6 | 9.2 |
| prio pins>drag | 11.0 (42.9) | 0.86 (14.8) | 0.64 | 15.2 | 3.4 |
| prio + clavicle 40 | 11.0 (42.9) | 0.86 (14.8) | 0.64 | 15.2 | 4.5 |
| oracle (prio, 100 it, clav 40) | 5.4 (21.0) | 0.32 (5.4) | 1.41 | 8.1 | 8.6 |

Per rig D5 drag miss mean mm: baseline / relax x0.05 / converged pins-first oracle; rest-pose arm reach ratio (hand to shoulder distance over arm length); flagged steps of 300

| rig | baseline | relax x0.05 | oracle | rest arm reach ratio | steps ratio>=0.98 | steps ratio>=0.995 and elbow within 2 deg of straight | steps drag miss > 5 mm | of those flagged by the second rule |
|---|---|---|---|---|---|---|---|---|
| Rigify | 0.2 | 0.2 | 0.1 | 0.983 | 228 | 0 | 0 | 0 |
| sky | 8.0 | 2.3 | 9.3 | 1.000 | 300 | 300 | 134 | 134 |
| cartoon | 0.3 | 0.4 | 0.2 | 0.990 | 279 | 0 | 0 | 0 |
| Rain | 0.8 | 0.7 | 0.4 | 0.996 | 300 | 120 | 0 | 0 |
| MrBHead | 3.7 | 1.7 | 2.6 | 0.991 | 300 | 177 | 82 | 82 |
| Mixamo | 16.2 | 3.8 | 19.7 | 1.000 | 300 | 291 | 167 | 167 |
| BM metarig | 0.3 | 0.3 | 0.2 | 0.996 | 300 | 65 | 0 | 0 |
| BM Jack | 0.3 | 0.3 | 0.2 | 0.996 | 300 | 65 | 0 | 0 |
| BM Jill | 0.3 | 0.3 | 0.2 | 0.997 | 300 | 75 | 0 | 0 |
| doll | 22.8 | 6.5 | 21.0 | 1.000 | 300 | 300 | 214 | 214 |