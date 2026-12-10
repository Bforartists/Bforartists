
### plain: feel (18 cases x 4 paths)
| path | pops (review rule) before -> after | strict-rule bad moves | runs with a pop | worst pop mm | worst jump/mouse | revisits > 2 mm | worst revisit mm |
|---|---|---|---|---|---|---|---|
| erratic | 195 -> 71 | 677 -> 370 of 7005 | 18 -> 12 of 18 | 118.6 -> 162.6 | 63.5 -> 24.8 | 17 -> 3 of 54 | 47.5 -> 59.8 |
| flick | 3 -> 2 | 3 -> 2 of 360 | 3 -> 2 of 18 | 15.3 -> 15.4 | 5.1 -> 5.1 | 1 -> 0 of 36 | 8.4 -> 0.1 |
| jumps | 0 -> 0 | 12 -> 8 of 19 | 0 -> 0 of 18 | 0.0 -> 0.0 | 3.4 -> 3.4 | 16 -> 0 of 72 | 29.1 -> 0.1 |
| slow | 0 -> 0 | 0 -> 0 of 9522 | 0 -> 0 of 18 | 0.0 -> 0.0 | 6.3 -> 9.5 | 0 -> 0 of 18 | 0.5 -> 0.0 |

walk, before (v5.1)
| quantity (walk, 32 runs, 64640 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.991 | 1.834 | 380.518 | 64347 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 3.395 | 16.051 | 204.526 | 64347 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.453 | 2.655 | 56.760 | 55484 |
| revisit error, mm (rig) | 0.494 | 36.707 | 209.838 | 160 |
| pin slip, mm | 0.003 | 1.155 | 1.381 | 64640 |
| rig vs solver gap, mm | 0.002 | 0.022 | 0.060 | 64640 |
| step time, ms | 13.294 | 49.512 | 1434.924 | 64640 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 3132 of 64347 | 4.87 % | | |
| revisits above 2 mm | 46 of 160 | | | |

walk, after (v5.2)
| quantity (walk, 32 runs, 64640 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.979 | 1.808 | 40.699 | 64347 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 3.433 | 15.765 | 147.600 | 64347 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.372 | 2.010 | 38.414 | 55484 |
| revisit error, mm (rig) | 0.041 | 2.726 | 125.064 | 160 |
| pin slip, mm | 0.015 | 1.143 | 1.660 | 64640 |
| rig vs solver gap, mm | 0.002 | 0.026 | 0.069 | 64640 |
| step time, ms | 31.618 | 162.998 | 1874.913 | 64640 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 1844 of 64347 | 2.87 % | | |
| revisits above 2 mm | 11 of 160 | | | |

long, before (v5.1)
| quantity (long, 6 runs, 12120 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.990 | 2.215 | 15.024 | 12078 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 4.300 | 18.055 | 101.976 | 12078 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.526 | 3.085 | 15.126 | 10280 |
| revisit error, mm (rig) | 0.635 | 16.555 | 93.896 | 30 |
| pin slip, mm | 0.000 | 0.154 | 1.156 | 12120 |
| rig vs solver gap, mm | 0.002 | 0.017 | 0.041 | 12120 |
| step time, ms | 10.047 | 35.638 | 451.427 | 12120 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 778 of 12078 | 6.44 % | | |
| revisits above 2 mm | 7 of 30 | | | |

long, after (v5.2)
| quantity (long, 6 runs, 12120 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.965 | 1.767 | 75.777 | 12078 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 4.144 | 16.887 | 100.876 | 12078 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.345 | 1.838 | 46.284 | 10280 |
| revisit error, mm (rig) | 0.018 | 0.087 | 0.091 | 30 |
| pin slip, mm | 0.000 | 0.142 | 0.528 | 12120 |
| rig vs solver gap, mm | 0.001 | 0.012 | 0.032 | 12120 |
| step time, ms | 24.796 | 164.844 | 1178.073 | 12120 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 357 of 12078 | 2.96 % | | |
| revisits above 2 mm | 0 of 30 | | | |

### rigify: feel (18 cases x 4 paths)
| path | pops (review rule) before -> after | strict-rule bad moves | runs with a pop | worst pop mm | worst jump/mouse | revisits > 2 mm | worst revisit mm |
|---|---|---|---|---|---|---|---|
| erratic | 150 -> 57 | 520 -> 321 of 7005 | 15 -> 14 of 18 | 381.0 -> 342.1 | 790.3 -> 112.9 | 11 -> 9 of 54 | 306.2 -> 312.1 |
| flick | 10 -> 2 | 10 -> 2 of 360 | 4 -> 2 of 18 | 29.2 -> 15.4 | 9.7 -> 5.1 | 1 -> 2 of 36 | 3.2 -> 4.3 |
| jumps | 1 -> 0 | 11 -> 10 of 19 | 1 -> 0 of 18 | 123.1 -> 0.0 | 6.2 -> 3.5 | 9 -> 3 of 72 | 12.2 -> 15.7 |
| slow | 30 -> 2 | 0 -> 0 of 9522 | 1 -> 1 of 18 | 2.3 -> 2.4 | 11.6 -> 11.9 | 0 -> 0 of 18 | 0.5 -> 0.5 |

walk, before (v5.1)
| quantity (walk, 32 runs, 64640 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.988 | 2.392 | 126.928 | 64347 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 3.480 | 19.516 | 358.840 | 64347 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.373 | 2.230 | 75.192 | 55484 |
| revisit error, mm (rig) | 0.349 | 15.284 | 137.235 | 160 |
| pin slip, mm | 0.055 | 0.946 | 4.613 | 64640 |
| rig vs solver gap, mm | 0.006 | 0.244 | 0.300 | 64640 |
| step time, ms | 22.428 | 57.975 | 1002.904 | 64640 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 2464 of 64347 | 3.83 % | | |
| revisits above 2 mm | 29 of 160 | | | |

walk, after (v5.2)
| quantity (walk, 32 runs, 64640 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.980 | 2.451 | 70.355 | 64347 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 3.642 | 19.879 | 376.659 | 64347 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.351 | 1.846 | 60.548 | 55484 |
| revisit error, mm (rig) | 0.085 | 1.655 | 197.487 | 160 |
| pin slip, mm | 0.075 | 0.945 | 3.396 | 64640 |
| rig vs solver gap, mm | 0.009 | 0.253 | 0.300 | 64640 |
| step time, ms | 29.993 | 109.062 | 1085.005 | 64640 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 1612 of 64347 | 2.51 % | | |
| revisits above 2 mm | 8 of 160 | | | |

long, before (v5.1)
| quantity (long, 6 runs, 12120 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.987 | 2.160 | 20.630 | 12078 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 4.308 | 18.331 | 246.349 | 12078 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.442 | 2.348 | 24.545 | 10280 |
| revisit error, mm (rig) | 0.380 | 1.016 | 1.135 | 30 |
| pin slip, mm | 0.002 | 0.226 | 0.469 | 12120 |
| rig vs solver gap, mm | 0.004 | 0.252 | 0.300 | 12120 |
| step time, ms | 21.719 | 62.668 | 773.585 | 12120 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 537 of 12078 | 4.45 % | | |
| revisits above 2 mm | 0 of 30 | | | |

long, after (v5.2)
| quantity (long, 6 runs, 12120 moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |
|---|---|---|---|---|
| non-dragged joint change per mouse step, ratio to the mouse step | 0.959 | 1.838 | 17.477 | 12078 |
| non-dragged joint change per move, mm (steps <= 50 mm) | 4.133 | 17.017 | 295.117 | 12078 |
| largest joint turn per move, deg (steps <= 10 mm) | 0.394 | 1.851 | 17.106 | 10280 |
| revisit error, mm (rig) | 0.048 | 0.175 | 0.265 | 30 |
| pin slip, mm | 0.002 | 0.210 | 0.430 | 12120 |
| rig vs solver gap, mm | 0.006 | 0.257 | 0.300 | 12120 |
| step time, ms | 27.568 | 84.224 | 808.838 | 12120 |
| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | 354 of 12078 | 2.93 % | | |
| revisits above 2 mm | 0 of 30 | | | |
