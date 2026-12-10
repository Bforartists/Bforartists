### F1 out-and-back, mouse back at the press point, before release: mesh off the press pose (mm), puppet | old
| case | plain v5 | plain v5.1 | Rigify v5 | Rigify v5.1 | old plain v5 / v5.1 | old Rigify v5 / v5.1 |
| --- | --- | --- | --- | --- | --- | --- |
| rest start, RightHandTip, pinned ['hips'] | 216.68 | 0.00 | 123.49 | 0.23 | 0.01 / 0.01 | 0.24 / 0.10 |
| rest start, RightHandTip, pinned nothing | 300.50 | 0.00 | 297.30 | 0.29 | 0.03 / 0.03 | 0.23 / 0.21 |
| rest start, Hips, pinned ['footL', 'footR'] | 5.39 | 0.00 | 5.52 | 0.00 | 0.02 / 0.02 | 0.85 / 0.02 |
| posed start, RightHandTip, pinned ['hips'] | 235.98 | 0.01 | 44.02 | 0.01 | 0.02 / 0.02 | 5.71 / 0.10 |
| posed start, RightHandTip, pinned nothing | 368.84 | 0.00 | 424.19 | 0.00 | 0.04 / 0.04 | 3.25 / 0.09 |
| posed start, Hips, pinned ['footL', 'footR'] | 40.04 | 0.00 | 47.14 | 0.00 | 0.00 / 0.00 | 0.22 / 0.00 |

### F1 released 20 mm from the start: pose against the same 20 mm drag done directly (mm)
| case | plain v5 | plain v5.1 | Rigify v5 | Rigify v5.1 |
| --- | --- | --- | --- | --- |
| rest start, RightHandTip, pinned ['hips'] | 217.24 | 0.11 | 125.81 | 0.10 |
| rest start, RightHandTip, pinned nothing | 301.42 | 0.15 | 297.39 | 0.15 |
| rest start, Hips, pinned ['footL', 'footR'] | 23.68 | 0.07 | 24.31 | 0.08 |
| posed start, RightHandTip, pinned ['hips'] | 226.96 | 0.06 | 31.98 | 0.15 |
| posed start, RightHandTip, pinned nothing | 368.07 | 0.08 | 420.06 | 0.16 |
| posed start, Hips, pinned ['footL', 'footR'] | 42.44 | 0.03 | 52.85 | 0.01 |

### F1 slow paths: joints off at the start point after the path (mm); 480 / 720 / 400 moves
| rig | pins | path | v5 puppet | v5.1 puppet | v5 old | v5.1 old |
| --- | --- | --- | --- | --- | --- | --- |
| plain | none | line | 211.70 | 0.02 | 0.00 | 0.00 |
| plain | none | circle | 153.29 | 0.03 | 0.00 | 0.00 |
| plain | none | past_reach | 475.28 | 0.01 | 0.02 | 0.02 |
| plain | hips pinned | line | 211.70 | 0.00 | 0.00 | 0.00 |
| plain | hips pinned | circle | 153.29 | 0.01 | 0.00 | 0.00 |
| plain | hips pinned | past_reach | 287.58 | 0.00 | 0.02 | 0.02 |
| plain | feet pinned | line | 211.70 | 0.01 | 0.01 | 0.01 |
| plain | feet pinned | circle | 153.29 | 0.01 | 0.01 | 0.01 |
| plain | feet pinned | past_reach | 436.76 | 0.00 | 0.02 | 0.02 |
| rigify | none | line | 149.93 | 0.25 | 1.18 | 0.14 |
| rigify | none | circle | 97.46 | 0.00 | 1.58 | 0.19 |
| rigify | none | past_reach | 391.78 | 0.00 | 3.46 | 0.02 |
| rigify | hips pinned | line | 96.77 | 0.25 | 1.18 | 0.14 |
| rigify | hips pinned | circle | 97.46 | 0.00 | 1.57 | 0.18 |
| rigify | hips pinned | past_reach | 150.65 | 0.00 | 3.46 | 0.02 |
| rigify | feet pinned | line | 148.98 | 0.25 | 1.18 | 0.14 |
| rigify | feet pinned | circle | 97.46 | 0.00 | 1.58 | 0.19 |
| rigify | feet pinned | past_reach | 328.57 | 0.00 | 3.46 | 0.02 |

### F1 one drag split into 1/2/5/10/20/40/100/200 moves: worst difference between any two splits, mesh mm (puppet)
| case | plain v5 | plain v5.1 | Rigify v5 | Rigify v5.1 |
| --- | --- | --- | --- | --- |
| S1T1 hips pinned, hand up+fwd | 1.93 | 0.23 | 88.89 | 16.55 |
| S6T2 nothing pinned, hand out+up+fwd | 5.16 | 1.37 | 24.16 | 1.66 |
| N1 feet pinned, hand low+in | 8.64 | 1.84 | 11.95 | 4.78 |
| E2 feet pinned, hips down120 fwd60 | 0.07 | 0.05 | 0.06 | 0.86 |
| S7 left foot pinned, right foot up+fwd | 0.01 | 0.01 | 0.03 | 0.02 |
| out of reach, nothing pinned, hand fwd 1.0 m | 30.32 | 2.25 | 50.29 | 3.50 |

### F3 pops, puppet, slow paths of the review (480 / 720 / 400 moves); mouse step in mm; largest one-move change of any joint that is not dragged (mm, x mouse step) and largest joint turn in one move (deg)
| rig | pins | path | mouse step | v5 jump | v5.1 jump | v5 deg | v5.1 deg |
| --- | --- | --- | --- | --- | --- | --- | --- |
| plain | none | line | 1.77 | 21.2 mm (12.0x) | 2.0 mm (1.2x) | 6.6 | 0.7 |
| plain | none | circle | 2.62 | 21.2 mm (8.1x) | 2.9 mm (1.1x) | 6.7 | 0.9 |
| plain | none | past_reach | 4.74 | 142.7 mm (30.1x) | 10.7 mm (2.3x) | 44.5 | 2.0 |
| plain | hips pinned | line | 1.77 | 21.2 mm (12.0x) | 2.0 mm (1.2x) | 6.6 | 0.7 |
| plain | hips pinned | circle | 2.62 | 21.2 mm (8.1x) | 2.9 mm (1.1x) | 6.7 | 0.9 |
| plain | hips pinned | past_reach | 4.74 | 17.6 mm (3.7x) | 7.7 mm (1.6x) | 5.6 | 1.9 |
| plain | feet pinned | line | 1.77 | 21.2 mm (12.0x) | 2.0 mm (1.2x) | 6.6 | 0.7 |
| plain | feet pinned | circle | 2.62 | 21.2 mm (8.1x) | 2.9 mm (1.1x) | 6.7 | 0.9 |
| plain | feet pinned | past_reach | 4.74 | 50.3 mm (10.6x) | 11.0 mm (2.3x) | 10.5 | 1.9 |
| rigify | none | line | 1.77 | 211.3 mm (119.4x) | 8.6 mm (4.9x) | 32.4 | 1.8 |
| rigify | none | circle | 2.62 | 81.5 mm (31.1x) | 2.8 mm (1.1x) | 14.7 | 0.9 |
| rigify | none | past_reach | 4.74 | 205.2 mm (43.3x) | 17.5 mm (3.7x) | 35.6 | 3.7 |
| rigify | hips pinned | line | 1.77 | 79.1 mm (44.7x) | 4.8 mm (2.7x) | 14.3 | 2.2 |
| rigify | hips pinned | circle | 2.62 | 81.5 mm (31.1x) | 2.8 mm (1.1x) | 14.7 | 0.9 |
| rigify | hips pinned | past_reach | 4.74 | 148.7 mm (31.4x) | 35.9 mm (7.6x) | 27.0 | 5.9 |
| rigify | feet pinned | line | 1.77 | 209.9 mm (118.6x) | 7.0 mm (4.0x) | 33.3 | 1.7 |
| rigify | feet pinned | circle | 2.62 | 81.5 mm (31.1x) | 2.8 mm (1.1x) | 14.7 | 0.9 |
| rigify | feet pinned | past_reach | 4.74 | 192.9 mm (40.7x) | 15.9 mm (3.4x) | 34.0 | 3.8 |

### F3 pops, puppet, the same paths with twice the moves (smaller steps; the past reach path then has 2.4 mm steps); mouse step in mm; largest one-move change of any joint that is not dragged (mm, x mouse step) and largest joint turn in one move (deg)
| rig | pins | path | mouse step | v5 jump | v5.1 jump | v5 deg | v5.1 deg |
| --- | --- | --- | --- | --- | --- | --- | --- |
| plain | none | line | 0.88 | 21.4 mm (24.3x) | 1.0 mm (1.2x) | 6.7 | 0.3 |
| plain | none | circle | 1.31 | 21.8 mm (16.7x) | 1.4 mm (1.1x) | 6.9 | 0.5 |
| plain | none | past_reach | 2.37 | 53.9 mm (22.7x) | 5.5 mm (2.3x) | 12.1 | 1.0 |
| plain | hips pinned | line | 0.88 | 21.4 mm (24.3x) | 1.0 mm (1.2x) | 6.7 | 0.3 |
| plain | hips pinned | circle | 1.31 | 21.8 mm (16.7x) | 1.4 mm (1.1x) | 6.9 | 0.5 |
| plain | hips pinned | past_reach | 2.37 | 18.6 mm (7.9x) | 3.9 mm (1.6x) | 6.1 | 0.9 |
| plain | feet pinned | line | 0.88 | 21.4 mm (24.3x) | 1.0 mm (1.2x) | 6.7 | 0.3 |
| plain | feet pinned | circle | 1.31 | 21.8 mm (16.7x) | 1.4 mm (1.1x) | 6.9 | 0.5 |
| plain | feet pinned | past_reach | 2.37 | 49.6 mm (20.9x) | 5.7 mm (2.4x) | 10.7 | 1.0 |
| rigify | none | line | 0.88 | 215.8 mm (245.2x) | 4.2 mm (4.8x) | 32.7 | 0.9 |
| rigify | none | circle | 1.31 | 80.7 mm (61.6x) | 1.4 mm (1.1x) | 14.3 | 0.4 |
| rigify | none | past_reach | 2.37 | 217.3 mm (91.7x) | 9.2 mm (3.9x) | 36.2 | 2.0 |
| rigify | hips pinned | line | 0.88 | 77.4 mm (87.9x) | 2.1 mm (2.4x) | 13.6 | 0.9 |
| rigify | hips pinned | circle | 1.31 | 80.7 mm (61.6x) | 1.4 mm (1.1x) | 14.3 | 0.4 |
| rigify | hips pinned | past_reach | 2.37 | 137.3 mm (58.0x) | 41.2 mm (17.4x) | 25.6 | 4.5 |
| rigify | feet pinned | line | 0.88 | 214.4 mm (243.6x) | 3.4 mm (3.9x) | 33.6 | 0.8 |
| rigify | feet pinned | circle | 1.31 | 80.7 mm (61.6x) | 1.4 mm (1.1x) | 14.3 | 0.4 |
| rigify | feet pinned | past_reach | 2.37 | 216.5 mm (91.4x) | 8.4 mm (3.6x) | 34.6 | 2.0 |

### F2 during the drag (every move), Rigify: rig after the move's write against the same move settled; joint gap rig vs solver; pins off their place (mm)
| case | solver | v5 mesh lag max | v5.1 mesh lag max | v5 joint gap max | v5.1 joint gap max | v5 pin err max | v5.1 pin err max | v5.1 rounds median/max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 hips loc; hand T1 | puppet | 158.682 | 0.334 | 153.453 | 0.276 | 4.705 | 0.017 | 3.0 / 4 |
| B1 hips loc; hand T1 | old | 30.929 | 0.446 | 29.739 | 0.285 | 1.804 | 0.004 | 3.0 / 4 |
| S1 hips both; hand T1 | puppet | 75.456 | 0.325 | 67.022 | 0.196 | 2.368 | 0.468 | 3.5 / 4 |
| S1 hips both; hand T1 | old | 575.732 | 0.678 | 465.889 | 0.297 | 16.96 | 0.408 | 3.0 / 4 |
| S6 nothing; hand T2 | puppet | 160.26 | 0.745 | 141.123 | 0.298 | 0.0 | 0.0 | 3.0 / 4 |
| S6 nothing; hand T2 | old | 293.996 | 0.618 | 237.265 | 0.297 | 0.0 | 0.0 | 3.0 / 4 |
| B4 toe balls loc; hips up80 fwd100 | puppet | 77.736 | 0.295 | 76.641 | 0.283 | 74.268 | 0.195 | 2.0 / 2 |
| B4 toe balls loc; hips up80 fwd100 | old | 0.988 | 0.302 | 0.947 | 0.29 | 0.634 | 0.198 | 2.0 / 2 |
| feet pinned; hand line out and back (slow, 240+240) | puppet | 192.957 | 0.869 | 170.172 | 0.288 | 57.459 | 0.277 | 2.0 / 4 |
| feet pinned; hand line out and back (slow, 240+240) | old | 38.503 | 0.78 | 31.063 | 0.298 | 9.835 | 0.298 | 2.0 / 4 |
| feet pinned; hand past reach 0.95 m and back | puppet | 184.747 | 0.772 | 162.392 | 0.298 | 60.861 | 0.314 | 3.0 / 4 |
| feet pinned; hand past reach 0.95 m and back | old | 928.998 | 0.659 | 754.904 | 0.291 | 256.719 | 0.291 | 3.0 / 4 |

### F2 plain biped during the drag: rig vs solver joint gap max (mm) v5 / v5.1
puppet B1 hips loc;: 0.001 / 0.013, old B1 hips loc;: 0.001 / 0.001, puppet S1 hips both: 0.001 / 0.001, old S1 hips both: 0.002 / 0.002, puppet S6 nothing; : 0.006 / 0.013, old S6 nothing; : 0.0 / 0.0, puppet B4 toe balls: 0.013 / 0.013, old B4 toe balls: 0.008 / 0.008, puppet feet pinned;: 0.012 / 0.017, old feet pinned;: 0.002 / 0.002, puppet feet pinned;: 0.012 / 0.017, old feet pinned;: 0.006 / 0.006

### F4 pins switched in the middle of a drag (puppet | old), jump at the switch (mm; the mouse moved 15.9 mm) and how far the pinned joint moves afterwards
| rig | test | solver | v5 jump | v5.1 jump | v5 hips move after | v5.1 hips move after |
| --- | --- | --- | --- | --- | --- | --- |
| plain | a: pin between drags on a posed start, hips both | puppet | hips moved 0.00 mm, turned 0.00 deg | hips moved 0.00 mm, turned 0.00 deg |  |  |
| plain | b: hips PIN loc switched ON at move 20 | puppet | 14.67 | 15.77 | 0.07 | 0.06 |
| plain | c: hips PIN loc switched OFF at move 20 | puppet | 14.67 | 15.77 | 100.17 | 81.15 |
| plain | a: pin between drags on a posed start, hips both | old | hips moved 0.00 mm, turned 0.00 deg | hips moved 0.00 mm, turned 0.00 deg |  |  |
| plain | b: hips PIN loc switched ON at move 20 | old | 24.99 | 21.34 | 1.21 | 0.01 |
| plain | c: hips PIN loc switched OFF at move 20 | old | 18.78 | 21.08 | 10.37 | 8.09 |
| rigify | a: pin between drags on a posed start, hips both | puppet | hips moved 0.10 mm, turned 0.00 deg | hips moved 0.10 mm, turned 0.00 deg |  |  |
| rigify | b: hips PIN loc switched ON at move 20 | puppet | 514.55 | 23.67 | 87.56 | 0.07 |
| rigify | c: hips PIN loc switched OFF at move 20 | puppet | 527.48 | 26.26 | 216.71 | 153.33 |
| rigify | a: pin between drags on a posed start, hips both | old | hips moved 0.06 mm, turned 0.00 deg | hips moved 0.06 mm, turned 0.00 deg |  |  |
| rigify | b: hips PIN loc switched ON at move 20 | old | 738.51 | 57.85 | 31.46 | 0.23 |
| rigify | c: hips PIN loc switched OFF at move 20 | old | 744.36 | 43.24 | 166.9 | 112.3 |

### F5 rotation-only keys, drag keyed at frame 16 (mm changed at frames 1/11/21/31 and 32..40)
| rig | drag | v5 puppet | v5.1 puppet | v5 old | v5.1 old |
| --- | --- | --- | --- | --- | --- |
| plain | RightHandTip | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 |
| plain | Hips | 107.954 / 107.954 / 107.954 / 107.955 ; 107.955 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 110.852 / 110.852 / 110.852 / 110.852 ; 110.852 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 |
| rigify | RightHandTip | 19.686 / 19.686 / 19.686 / 19.686 ; 19.686 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 21.451 / 21.452 / 21.451 / 21.450 ; 21.450 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 |
| rigify | Hips | 42.314 / 42.313 / 42.314 / 42.313 ; 42.313 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 | 49.140 / 49.140 / 49.140 / 49.140 ; 49.140 | 0.000 / 0.000 / 0.000 / 0.000 ; 0.000 |

### F8 step time per mouse move (move + write + updates), ms median / p95 / worst, run alone (no other process): puppet | old
| rig | pins | path | v5 puppet | v5.1 puppet | v5 old | v5.1 old |
| --- | --- | --- | --- | --- | --- | --- |
| plain | none | line | 15.5 / 24.2 / 30.9 | 6.8 / 8.9 / 19.8 | 3.1 / 4.6 / 5.3 | 2.7 / 3.6 / 4.2 |
| plain | none | circle | 16.5 / 17.8 / 30.4 | 6.8 / 8.9 / 20.4 | 3.1 / 3.9 / 4.5 | 2.7 / 3.2 / 3.9 |
| plain | none | past_reach | 17.0 / 61.5 / 67.0 | 8.7 / 13.3 / 21.7 | 6.5 / 13.1 / 14.5 | 4.7 / 8.8 / 9.3 |
| plain | hips pinned | line | 16.4 / 24.9 / 32.5 | 7.4 / 9.8 / 21.5 | 3.5 / 5.8 / 7.2 | 3.1 / 4.6 / 5.7 |
| plain | hips pinned | circle | 17.5 / 18.7 / 31.9 | 7.4 / 9.9 / 20.0 | 3.4 / 4.9 / 5.8 | 3.0 / 3.9 / 4.4 |
| plain | hips pinned | past_reach | 30.3 / 64.5 / 69.3 | 9.7 / 18.7 / 27.1 | 8.1 / 14.4 / 15.1 | 6.0 / 10.0 / 10.9 |
| plain | feet pinned | line | 17.3 / 27.2 / 34.5 | 8.0 / 10.5 / 23.3 | 3.7 / 6.5 / 7.6 | 3.6 / 5.3 / 6.1 |
| plain | feet pinned | circle | 18.4 / 19.9 / 33.7 | 8.0 / 10.5 / 22.6 | 3.6 / 4.6 / 5.4 | 3.3 / 4.2 / 6.8 |
| plain | feet pinned | past_reach | 19.5 / 68.2 / 74.0 | 10.4 / 16.3 / 25.2 | 9.8 / 16.3 / 16.7 | 7.3 / 12.2 / 14.1 |
| rigify | none | line | 10.7 / 26.1 / 41.5 | 14.4 / 21.1 / 36.1 | 5.6 / 17.8 / 19.0 | 8.4 / 21.3 / 26.5 |
| rigify | none | circle | 10.9 / 19.2 / 35.3 | 13.4 / 17.1 / 29.1 | 5.4 / 6.1 / 7.2 | 8.2 / 8.8 / 10.7 |
| rigify | none | past_reach | 23.0 / 62.4 / 80.4 | 19.2 / 25.2 / 46.7 | 11.6 / 18.2 / 19.4 | 13.7 / 22.0 / 26.7 |
| rigify | hips pinned | line | 11.4 / 76.4 / 80.9 | 15.8 / 30.5 / 49.4 | 5.5 / 17.9 / 19.2 | 8.2 / 23.7 / 26.0 |
| rigify | hips pinned | circle | 10.9 / 19.7 / 34.3 | 14.1 / 17.7 / 26.9 | 4.7 / 5.9 / 7.0 | 7.7 / 8.8 / 10.0 |
| rigify | hips pinned | past_reach | 44.2 / 79.0 / 82.1 | 21.3 / 43.8 / 64.0 | 15.8 / 18.5 / 19.5 | 16.4 / 23.5 / 25.9 |
| rigify | feet pinned | line | 11.8 / 30.2 / 44.9 | 15.9 / 22.4 / 40.1 | 6.1 / 20.6 / 21.9 | 8.8 / 23.9 / 28.4 |
| rigify | feet pinned | circle | 11.8 / 20.4 / 37.6 | 14.2 / 17.9 / 30.6 | 5.9 / 6.6 / 7.9 | 8.6 / 9.4 / 11.4 |
| rigify | feet pinned | past_reach | 26.8 / 84.1 / 89.9 | 21.8 / 27.5 / 51.0 | 16.7 / 21.2 / 22.3 | 18.8 / 27.0 / 29.8 |

### F9 N10 and friends (nothing pinned): where the free parts go, mm moved after release (dragged joint moved / hand tips / feet / head top)
| rig | case | solver | v5 | v5.1 |
| --- | --- | --- | --- | --- |
| plain | hips down 300 | puppet | drag 292 miss 7.9 | hands 66 / 66 | feet 294 / 294 | head 292 | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 |
| plain | hips down 300 | old | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 |
| plain | hips fwd 200 | puppet | drag 198 miss 2.0 | hands 13 / 13 | feet 31 / 31 | head 54 | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 |
| plain | hips fwd 200 | old | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 |
| plain | hips up 100 right 100 | puppet | drag 139 miss 2.7 | hands 19 / 19 | feet 103 / 103 | head 80 | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 |
| plain | hips up 100 right 100 | old | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 |
| plain | chest down 100 | puppet | drag 98 miss 2.2 | hands 20 / 20 | feet 82 / 82 | head 98 | drag 93 miss 7.0 | hands 93 / 93 | feet 5 / 5 | head 93 |
| plain | chest down 100 | old | drag 98 miss 1.7 | hands 98 / 98 | feet 692 / 692 | head 98 | drag 98 miss 1.7 | hands 98 / 98 | feet 692 / 692 | head 98 |
| plain | chest fwd 150 | puppet | drag 148 miss 1.9 | hands 34 / 34 | feet 18 / 18 | head 29 | drag 150 miss 0.5 | hands 150 / 150 | feet 19 / 19 | head 150 |
| plain | chest fwd 150 | old | drag 149 miss 3.0 | hands 149 / 149 | feet 295 / 295 | head 149 | drag 149 miss 3.0 | hands 149 / 149 | feet 295 / 295 | head 149 |
| plain | R hand up300 fwd300 (limb drag, nothing pinned) | puppet | drag 423 miss 1.6 | hands 423 / 95 | feet 0 / 0 | head 43 | drag 423 miss 1.6 | hands 423 / 95 | feet 0 / 0 | head 43 |
| plain | R hand up300 fwd300 (limb drag, nothing pinned) | old | drag 424 miss 0.2 | hands 424 / 112 | feet 220 / 222 | head 196 | drag 424 miss 0.2 | hands 424 / 112 | feet 220 / 222 | head 196 |
| plain | L foot kick fwd300 up300 | puppet | drag 424 miss 0.8 | hands 0 / 0 | feet 0 / 424 | head 0 | drag 424 miss 0.8 | hands 0 / 0 | feet 0 / 424 | head 0 |
| plain | L foot kick fwd300 up300 | old | drag 424 miss 0.6 | hands 438 / 496 | feet 616 / 424 | head 641 | drag 424 miss 0.6 | hands 438 / 496 | feet 616 / 424 | head 641 |
| rigify | hips down 300 | puppet | drag 292 miss 7.8 | hands 69 / 69 | feet 294 / 294 | head 292 | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 |
| rigify | hips down 300 | old | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 | drag 300 miss 0.0 | hands 300 / 300 | feet 300 / 300 | head 300 |
| rigify | hips fwd 200 | puppet | drag 198 miss 2.1 | hands 22 / 22 | feet 34 / 34 | head 67 | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 |
| rigify | hips fwd 200 | old | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 | drag 200 miss 0.0 | hands 200 / 200 | feet 200 / 200 | head 200 |
| rigify | hips up 100 right 100 | puppet | drag 139 miss 2.8 | hands 15 / 42 | feet 104 / 104 | head 92 | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 |
| rigify | hips up 100 right 100 | old | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 | drag 141 miss 0.0 | hands 141 / 141 | feet 141 / 141 | head 141 |
| rigify | chest down 100 | puppet | drag 98 miss 2.5 | hands 24 / 24 | feet 98 / 98 | head 97 | drag 98 miss 1.9 | hands 98 / 98 | feet 98 / 98 | head 98 |
| rigify | chest down 100 | old | drag 91 miss 9.1 | hands 91 / 91 | feet 91 / 91 | head 91 | drag 91 miss 9.1 | hands 91 / 91 | feet 91 / 91 | head 91 |
| rigify | chest fwd 150 | puppet | drag 148 miss 2.3 | hands 33 / 33 | feet 21 / 21 | head 45 | drag 148 miss 1.5 | hands 149 / 149 | feet 21 / 21 | head 149 |
| rigify | chest fwd 150 | old | drag 136 miss 13.6 | hands 136 / 136 | feet 136 / 136 | head 136 | drag 136 miss 13.6 | hands 136 / 136 | feet 136 / 136 | head 136 |
| rigify | R hand up300 fwd300 (limb drag, nothing pinned) | puppet | drag 423 miss 1.8 | hands 423 / 88 | feet 26 / 27 | head 41 | drag 423 miss 1.6 | hands 423 / 86 | feet 28 / 28 | head 39 |
| rigify | R hand up300 fwd300 (limb drag, nothing pinned) | old | drag 422 miss 4.2 | hands 422 / 435 | feet 42 / 42 | head 469 | drag 422 miss 4.2 | hands 422 / 435 | feet 42 / 42 | head 469 |
| rigify | L foot kick fwd300 up300 | puppet | drag 424 miss 0.8 | hands 0 / 0 | feet 0 / 424 | head 0 | drag 424 miss 0.8 | hands 0 / 0 | feet 0 / 424 | head 0 |
| rigify | L foot kick fwd300 up300 | old | drag 424 miss 0.8 | hands 7 / 7 | feet 7 / 424 | head 7 | drag 424 miss 0.8 | hands 7 / 7 | feet 7 / 424 | head 7 |

### F11 units: drag through the scene-unit API, final miss against the target as a share of the character height (and in mm of a 1.75 m character)
| object scale | K | dragged | solver | v5 miss | v5.1 miss | v5.1 joint positions vs bones (share of height) |
| --- | --- | --- | --- | --- | --- | --- |
| 0.01 | 94.4 | RightHandTip | puppet | 0.9126 (1597.1 mm) | 0.00012 (0.21 mm) | 4.9e-08 |
| 0.01 | 94.4 | Hips | puppet | 0.4575 (800.7 mm) | 0.00000 (0.00 mm) | 4.9e-08 |
| 0.01 | 94.4 | RightHandTip | old | 0.9149 (1601.0 mm) | 0.00002 (0.03 mm) | 4.9e-08 |
| 0.01 | 94.4 | Hips | old | 0.4672 (817.6 mm) | 0.00000 (0.00 mm) | 4.9e-08 |
| 1 | 1 | RightHandTip | puppet | 0.0008 (1.4 mm) | 0.00011 (0.20 mm) | 0 |
| 1 | 1 | Hips | puppet | 0.0012 (2.1 mm) | 0.00000 (0.00 mm) | 0 |
| 1 | 1 | RightHandTip | old | 0.0000 (0.0 mm) | 0.00002 (0.03 mm) | 0 |
| 1 | 1 | Hips | old | 0.0000 (0.0 mm) | 0.00000 (0.00 mm) | 0 |
| 100 | 0.00944 | RightHandTip | puppet | 2.8371 (4964.9 mm) | 0.00012 (0.21 mm) | 3.1e-08 |
| 100 | 0.00944 | Hips | puppet | 2.5935 (4538.7 mm) | 0.00000 (0.00 mm) | 3.1e-08 |
| 100 | 0.00944 | RightHandTip | old | 0.9971 (1745.0 mm) | 0.00002 (0.03 mm) | 3.1e-08 |
| 100 | 0.00944 | Hips | old | 33.9963 (59493.5 mm) | 0.00000 (0.00 mm) | 3.1e-08 |

### F13 touch rule and small press at object scale 0.01 / 1 / 100 (puppet, hand): drag of 1e-6 .. 1e-3 of the height: controls kept (1 = written)
| scale | fraction of height | v5 kept | v5.1 kept | v5 touch | v5.1 touch |
| --- | --- | --- | --- | --- | --- |
| 0.01 | 1e-07 | 0 | 0 | True | True |
| 0.01 | 1e-06 | 0 | 0 | True | True |
| 0.01 | 3e-06 | 0 | 0 | True | False |
| 0.01 | 1e-05 | 0 | 0 | True | False |
| 0.01 | 0.0001 | 0 | 1 | True | False |
| 0.01 | 0.001 | 3 | 3 | False | False |
| 1 | 1e-07 | 0 | 0 | True | True |
| 1 | 1e-06 | 0 | 0 | True | True |
| 1 | 3e-06 | 0 | 0 | False | False |
| 1 | 1e-05 | 0 | 0 | False | False |
| 1 | 0.0001 | 1 | 1 | False | False |
| 1 | 0.001 | 3 | 3 | False | False |
| 100 | 1e-07 | 0 | 0 | False | True |
| 100 | 1e-06 | 0 | 0 | False | True |
| 100 | 3e-06 | 0 | 0 | False | False |
| 100 | 1e-05 | 0 | 0 | False | False |
| 100 | 0.0001 | 1 | 1 | False | False |
| 100 | 0.001 | 3 | 3 | False | False |
