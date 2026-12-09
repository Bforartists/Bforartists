
# touch

Touch, FK, pose rig_readback (worst skeleton move in mm over a zero-length drag on every joint; feet pinned at press)

| pose | legacy | press | press_a | press_b | press_c | press_bc | press_abc | press_d | press_e | press_de | press_es | press_o | press_eh | press_er |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reach | 279.50 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 40.63 |
| crouch | 503.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 14.75 |
| step | 199.69 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 33.86 |
| twist | 189.31 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 34.20 |
| knee | 214.36 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 29.02 |
| iterations median | 14 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| solve ms median | 15.2 | 5.2 | 5.3 | 5.9 | 5.2 | 6.0 | 5.9 | 6.7 | 6.2 | 7.6 | 13.2 | 6.4 | 7.2 | 6.2 |

Touch, FK, pose puppet_only (worst skeleton move in mm over a zero-length drag on every joint; feet pinned at press)

| pose | legacy | press | press_a | press_b | press_c | press_bc | press_abc | press_d | press_e | press_de | press_es | press_o | press_eh | press_er |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reach | 276.16 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 40.61 |
| crouch | 467.25 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 14.75 |
| step | 199.42 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 33.87 |
| twist | 185.96 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 34.21 |
| knee | 213.39 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 29.03 |
| iterations median | 14 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| solve ms median | 14.8 | 5.1 | 5.3 | 5.9 | 5.2 | 6.0 | 6.0 | 6.6 | 6.1 | 7.4 | 13.5 | 6.3 | 7.0 | 6.5 |

Touch, IK, stretch found (rig read back)

| pose | legacy | press | press_e |
|---|---|---|---|
| reach | 280.98 | 0.00 | 0.00 |
| crouch | 500.47 | 0.00 | 0.00 |
| step | 200.10 | 0.00 | 0.00 |
| twist | 191.77 | 0.00 | 0.00 |
| knee | 214.07 | 0.00 | 0.00 |

Touch, IK, stretch off (rig read back)

| pose | legacy | press | press_e |
|---|---|---|---|
| reach | 278.81 | 0.00 | 0.00 |
| crouch | 501.85 | 0.00 | 0.00 |
| step | 216.50 | 0.00 | 0.00 |
| twist | 189.31 | 0.00 | 0.00 |
| knee | 213.20 | 0.00 | 0.00 |

# quality
| formulation | drag miss max mm | pin error max mm | pinned orientation change max deg | free joints moved: mean / max deg | pelvis tilt max deg | spine unevenness max deg | out and back in one drag max mm | iterations median (max) | ms median (p95) |
|---|---|---|---|---|---|---|---|---|---|
| legacy | 1.1 | 0.0013 | 0.000 | 0.72 / 9.2 | 45.2 | 1.1 | 590.94 | 8 (15) | 8.0 (15.2) |
| press | 1.3 | 0.0034 | 0.000 | 0.00 / 0.0 | 52.1 | 1.4 | 0.31 | 7 (15) | 7.6 (17.5) |
| press_a | 57.7 | 1.6976 | 0.003 | 0.00 / 0.0 | 56.9 | 1.4 | 0.00 | 15 (15) | 14.6 (20.0) |
| press_b | 1.3 | 0.0034 | 0.000 | 0.00 / 0.0 | 52.1 | 0.0 | 0.24 | 8 (15) | 8.7 (17.5) |
| press_c | 1.6 | 0.0039 | 0.000 | 0.00 / 0.0 | 7.0 | 0.7 | 0.16 | 7 (15) | 6.8 (15.1) |
| press_bc | 1.6 | 0.0039 | 0.000 | 0.00 / 0.0 | 7.0 | 0.0 | 0.17 | 7 (15) | 7.7 (17.0) |
| press_abc | 65.8 | 1.8315 | 0.002 | 0.00 / 0.0 | 32.5 | 0.0 | 0.00 | 15 (15) | 16.3 (18.7) |
| press_d | 16.8 | 0.0617 | 0.000 | 1.38 / 16.6 | 13.1 | 6.6 | 0.01 | 6 (15) | 8.6 (19.6) |
| press_e | 30.0 | 0.1064 | 0.001 | 0.00 / 0.0 | 0.0 | 0.0 | 0.03 | 5 (15) | 6.5 (17.1) |
| press_de | 39.5 | 0.1650 | 0.001 | 2.13 / 24.7 | 0.0 | 0.0 | 0.01 | 6 (15) | 9.8 (23.8) |
| press_es | 30.0 | 0.1066 | 0.001 | 0.22 / 6.1 | 0.0 | 0.0 | 38.26 | 6 (15) | 16.8 (43.5) |
| press_o | 5.2 | 0.0144 | 0.000 | 1.75 / 24.0 | 27.2 | 14.9 | 0.03 | 5 (14) | 7.1 (18.0) |
| press_eh | 85.5 | 0.4052 | 0.003 | 4.74 / 45.1 | 0.1 | 0.0 | 0.02 | 8 (15) | 11.5 (22.3) |
| press_er | 75.2 | 0.2713 | 0.002 | 0.00 / 0.0 | 0.1 | 0.0 | 806.85 | 5 (15) | 6.4 (14.0) |

Drag miss without the knee drags (target beyond reach of the leg):

| formulation | drag miss max mm (other 4 drags + posed starts, knee excluded) |
|---|---|
| legacy | 1.1 |
| press | 1.3 |
| press_a | 57.7 |
| press_b | 1.3 |
| press_c | 1.6 |
| press_bc | 1.6 |
| press_abc | 65.8 |
| press_d | 16.8 |
| press_e | 5.5 |
| press_de | 16.9 |
| press_es | 12.1 |
| press_o | 5.2 |
| press_eh | 34.1 |
| press_er | 75.2 |

# driftc

Start pose `rest`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 3.2 / 4.2 / 7.9 / 0.5 | 16.9 / 4.5 / 10.5 / 0.6 | 17.0 / 5.3 / 10.6 / 0.8 | 17.0 | 13.2 | 12 |
| press | 2.5 / 32.7 / 119.9 / 53.1 | 75.2 / 343.8 / 430.3 / 60.1 | 114.4 / 341.7 / 439.2 / 62.4 | 439.2 | 4.5 | 4 |
| press_a | 2.4 / 34.2 / 109.8 / 49.6 | 72.7 / 329.6 / 428.8 / 59.9 | 108.3 / 334.4 / 431.3 / 62.1 | 431.3 | 7.8 | 8 |
| press_b | 1.3 / 32.7 / 163.1 / 87.7 | 51.2 / 343.8 / 271.3 / 100.6 | 127.0 / 341.7 / 270.5 / 106.1 | 341.7 | 5.2 | 4 |
| press_c | 0.9 / 25.9 / 199.5 / 32.1 | 30.9 / 348.6 / 289.7 / 83.0 | 54.5 / 421.5 / 287.7 / 86.0 | 421.5 | 8.3 | 8 |
| press_bc | 0.9 / 25.9 / 163.1 / 21.4 | 30.9 / 348.6 / 271.3 / 70.8 | 55.7 / 421.5 / 270.5 / 75.5 | 421.5 | 9.1 | 8 |
| press_abc | 0.9 / 164.9 / 68.3 / 21.0 | 30.7 / 646.4 / 276.2 / 97.5 | 55.1 / 624.9 / 274.2 / 107.4 | 624.9 | 14.5 | 12 |
| press_d | 1.0 / 61.8 / 37.5 / 42.6 | 5.7 / 66.3 / 281.8 / 52.6 | 17.3 / 75.9 / 290.5 / 68.5 | 290.5 | 6.3 | 5 |
| press_e | 3.3 / 25.7 / 27.9 / 30.8 | 122.4 / 26.8 / 103.7 / 31.6 | 271.8 / 29.9 / 128.6 / 32.9 | 271.8 | 5.5 | 4 |
| press_de | 2.0 / 62.7 / 36.3 / 44.0 | 10.6 / 66.4 / 95.6 / 52.5 | 19.3 / 70.5 / 195.2 / 54.6 | 195.2 | 5.7 | 4 |

Start pose `crouch:0.4`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 483.2 / 81.2 / 543.8 / 79.5 | 484.8 / 81.3 / 548.7 / 98.8 | 485.1 / 81.4 / 548.6 / 98.2 | 548.6 | 9.8 | 8 |
| press | 0.7 / 1.3 / 28.7 / 14.9 | 27.6 / 75.7 / 407.7 / 315.7 | 73.9 / 217.6 / 389.5 / 377.4 | 389.5 | 4.0 | 4 |
| press_a | 0.8 / 1.3 / 27.0 / 10.9 | 31.2 / 75.3 / 403.7 / 302.1 | 62.5 / 211.0 / 384.8 / 371.5 | 384.8 | 5.3 | 5 |
| press_b | 0.4 / 1.3 / 11.0 / 14.3 | 19.5 / 75.7 / 230.2 / 426.4 | 74.9 / 217.6 / 241.7 / 528.0 | 528.0 | 4.6 | 4 |
| press_c | 0.6 / 0.6 / 12.6 / 2.9 | 22.8 / 33.3 / 251.8 / 124.7 | 48.6 / 125.1 / 255.1 / 283.2 | 283.2 | 7.2 | 7 |
| press_bc | 0.8 / 0.6 / 11.0 / 2.7 | 27.6 / 33.3 / 230.2 / 125.4 | 55.1 / 125.1 / 241.7 / 365.3 | 365.3 | 7.2 | 6 |
| press_abc | 0.8 / 0.6 / 10.6 / 2.9 | 27.9 / 33.1 / 229.3 / 130.5 | 55.1 / 124.5 / 241.8 / 374.8 | 374.8 | 11.1 | 10 |
| press_d | 1.5 / 3.8 / 1.7 / 3.4 | 42.4 / 19.4 / 84.1 / 23.2 | 126.5 / 62.2 / 245.6 / 163.4 | 245.6 | 5.9 | 4 |
| press_e | 0.1 / 0.4 / 0.1 / 8.1 | 3.0 / 0.4 / 4.1 / 8.1 | 8.7 / 0.4 / 16.1 / 8.1 | 16.1 | 3.7 | 3 |
| press_de | 2.2 / 3.8 / 1.5 / 10.0 | 26.1 / 3.8 / 50.2 / 10.2 | 55.6 / 3.8 / 174.7 / 16.5 | 174.7 | 4.6 | 3 |

Start pose `reach:0.4+crouch:0.3`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 409.8 / 188.3 / 454.7 / 301.9 | 542.2 / 188.3 / 459.0 / 304.2 | 542.2 / 188.4 / 458.6 / 303.9 | 542.2 | 10.9 | 10 |
| press | 4.1 / 2.3 / 38.6 / 17.4 | 164.6 / 120.6 / 430.4 / 306.7 | 333.4 / 293.1 / 411.0 / 429.6 | 429.6 | 4.1 | 4 |
| press_a | 3.9 / 2.3 / 35.9 / 12.6 | 156.0 / 120.3 / 427.9 / 291.8 | 329.1 / 288.5 / 406.7 / 698.5 | 698.5 | 6.8 | 6 |
| press_b | 4.9 / 2.3 / 15.3 / 17.5 | 170.2 / 120.6 / 246.6 / 400.7 | 323.9 / 293.1 / 248.7 / 519.0 | 519.0 | 3.9 | 3 |
| press_c | 3.8 / 0.9 / 17.5 / 3.3 | 137.2 / 50.2 / 269.9 / 129.3 | 242.8 / 179.5 / 264.8 / 257.0 | 264.8 | 7.5 | 8 |
| press_bc | 4.1 / 0.9 / 15.3 / 3.0 | 138.9 / 50.2 / 246.6 / 130.4 | 234.2 / 179.5 / 248.7 / 331.6 | 331.6 | 7.6 | 6 |
| press_abc | 4.1 / 0.9 / 14.7 / 3.1 | 138.7 / 49.9 / 246.2 / 133.0 | 234.9 / 178.4 / 248.8 / 347.6 | 347.6 | 12.2 | 10 |
| press_d | 2.1 / 4.8 / 2.2 / 3.9 | 58.1 / 27.1 / 105.2 / 25.1 | 152.3 / 78.2 / 239.0 / 141.9 | 239.0 | 5.8 | 4 |
| press_e | 10.9 / 0.5 / 0.1 / 8.1 | 434.7 / 0.5 / 4.9 / 8.1 | 750.3 / 0.7 / 18.8 / 8.1 | 750.3 | 3.8 | 3 |
| press_de | 4.5 / 4.8 / 1.4 / 10.0 | 98.1 / 4.9 / 43.2 / 10.4 | 183.8 / 5.3 / 184.0 / 30.4 | 184.0 | 4.6 | 3 |

# drift
Traceback (most recent call last):
  File "<work>\v2\code\make_tables.py", line 47, in <module>
    if k != "info": res.setdefault(v["form"], {})[(v["role"], v["start"])] = v
                                   ~^^^^^^^^
KeyError: 'form'

# tour

Tour: 200 drags, every second one to a random place near the base, the others back to the base place. Deviation from the start pose after the 1st / 10th / 50th / 100th return (mm), start pose crouch 0.4

| formulation | magnet | role | r1 | r10 | r50 | r100 |
|---|---|---|---|---|---|---|
| legacy | off | hand | 475.8 | 468.6 | 468.4 | 468.8 |
| legacy | off | hips | 81.2 | 81.2 | 81.3 | 80.9 |
| legacy | off | foot | 545.3 | 544.6 | 540.3 | 545.4 |
| legacy | off | chest | 82.6 | 84.4 | 91.8 | 90.1 |
| press | off | hand | 0.5 | 8.2 | 15.8 | 27.2 |
| press | off | hips | 0.4 | 1.7 | 41.5 | 72.3 |
| press | off | foot | 4.2 | 13.2 | 96.7 | 119.7 |
| press | off | chest | 4.0 | 33.2 | 277.5 | 317.9 |
| press_d | off | hand | 0.8 | 1.3 | 6.2 | 12.1 |
| press_d | off | hips | 1.3 | 2.9 | 6.9 | 15.7 |
| press_d | off | foot | 0.8 | 2.6 | 28.1 | 46.1 |
| press_d | off | chest | 1.2 | 2.1 | 10.9 | 19.1 |
| press_e | off | hand | 2.3 | 28.5 | 35.6 | 50.9 |
| press_e | off | hips | 0.1 | 0.1 | 0.2 | 0.0 |
| press_e | off | foot | 0.1 | 0.3 | 4.1 | 7.4 |
| press_e | off | chest | 4.3 | 3.1 | 5.5 | 2.4 |
| press_de | off | hand | 3.0 | 7.0 | 21.5 | 59.4 |
| press_de | off | hips | 1.3 | 2.9 | 2.6 | 2.9 |
| press_de | off | foot | 0.6 | 2.5 | 15.5 | 26.9 |
| press_de | off | chest | 5.1 | 3.9 | 7.0 | 2.9 |
| legacy | on | hand | 0.0 | 468.1 | 468.5 | 473.1 |
| legacy | on | hips | 0.0 | 80.3 | 72.1 | 81.5 |
| legacy | on | foot | 0.0 | 543.3 | 538.8 | 544.3 |
| legacy | on | chest | 0.0 | 91.7 | 146.9 | 106.2 |
| press | on | hand | 0.0 | 1.3 | 3.8 | 4.2 |
| press | on | hips | 0.0 | 0.2 | 8.2 | 9.4 |
| press | on | foot | 0.0 | 0.7 | 15.7 | 15.3 |
| press | on | chest | 0.0 | 1.5 | 94.3 | 117.1 |
| press_d | on | hand | 0.0 | 0.6 | 1.7 | 2.1 |
| press_d | on | hips | 0.0 | 1.2 | 6.1 | 2.0 |
| press_d | on | foot | 0.0 | 0.3 | 3.8 | 6.3 |
| press_d | on | chest | 0.0 | 1.1 | 5.0 | 2.9 |
| press_e | on | hand | 0.0 | 3.3 | 7.2 | 7.5 |
| press_e | on | hips | 0.0 | 0.1 | 0.5 | 0.3 |
| press_e | on | foot | 0.0 | 0.0 | 0.4 | 0.5 |
| press_e | on | chest | 0.0 | 3.8 | 5.7 | 5.6 |
| press_de | on | hand | 0.0 | 1.8 | 2.9 | 3.9 |
| press_de | on | hips | 0.0 | 1.2 | 5.3 | 1.4 |
| press_de | on | foot | 0.0 | 0.5 | 2.3 | 2.9 |
| press_de | on | chest | 0.0 | 4.5 | 7.4 | 5.8 |

# smooth

solver/smooth_nomagnet.json (200 moves out and 200 back, 3 drags)

| formulation | pose | step median mm | step p95 mm | step max mm | max / median | iterations median (max) | ms median (p95) |
|---|---|---|---|---|---|---|---|
| legacy | reach | 1.95 | 2.48 | 2.54 | 1.3 | 6 (15) | 7.8 (16.7) |
| legacy | crouch | 3.36 | 3.75 | 5.09 | 1.5 | 7 (14) | 8.0 (12.5) |
| legacy | knee | 3.92 | 5.47 | 5.57 | 1.4 | 7 (12) | 7.3 (10.3) |
| press | reach | 1.62 | 2.17 | 2.20 | 1.4 | 2 (6) | 2.4 (3.4) |
| press | crouch | 3.89 | 5.25 | 5.37 | 1.4 | 4 (8) | 4.2 (8.5) |
| press | knee | 3.30 | 5.33 | 5.46 | 1.7 | 4 (7) | 3.9 (7.1) |
| press_a | reach | 1.62 | 2.16 | 2.19 | 1.4 | 14 (15) | 14.1 (15.5) |
| press_a | crouch | 4.14 | 5.97 | 173.79 | 42.0 | 15 (15) | 14.6 (18.2) |
| press_a | knee | 3.36 | 5.33 | 15.16 | 4.5 | 15 (15) | 13.9 (15.3) |
| press_e | reach | 1.95 | 2.88 | 2.92 | 1.5 | 2 (3) | 3.0 (4.0) |
| press_e | crouch | 1.50 | 2.03 | 2.13 | 1.4 | 3 (7) | 3.6 (6.3) |
| press_e | knee | 2.66 | 5.88 | 52.17 | 19.6 | 3 (15) | 4.0 (9.5) |
| press_de | reach | 1.52 | 2.01 | 8.21 | 5.4 | 3 (9) | 5.0 (7.6) |
| press_de | crouch | 1.20 | 2.13 | 15.48 | 12.9 | 3 (7) | 4.5 (8.6) |
| press_de | knee | 1.22 | 2.13 | 46.96 | 38.6 | 6 (15) | 8.1 (19.9) |

solver/smooth_magnet.json (200 moves out and 200 back, 3 drags)

| formulation | pose | step median mm | step p95 mm | step max mm | max / median | iterations median (max) | ms median (p95) |
|---|---|---|---|---|---|---|---|
| press | reach | 1.75 | 2.27 | 6.37 | 3.6 | 2 (15) | 2.3 (18.0) |
| press | crouch | 3.84 | 5.25 | 8.96 | 2.3 | 4 (15) | 5.2 (17.2) |
| press | knee | 3.53 | 5.69 | 13.57 | 3.8 | 4 (15) | 4.7 (16.3) |
| press_e | reach | 2.12 | 2.92 | 6.02 | 2.8 | 3 (15) | 3.7 (18.4) |
| press_e | crouch | 1.52 | 2.12 | 5.63 | 3.7 | 3 (14) | 3.8 (16.1) |
| press_e | knee | 2.98 | 6.83 | 52.17 | 17.5 | 4 (15) | 4.9 (17.3) |
| press_de | reach | 1.63 | 2.06 | 2.99 | 1.8 | 4 (15) | 5.9 (22.8) |
| press_de | crouch | 1.32 | 2.54 | 7.94 | 6.0 | 3 (15) | 4.9 (22.3) |
| press_de | knee | 1.27 | 4.30 | 46.96 | 37.0 | 7 (15) | 11.2 (22.1) |

# rigdrift

Drift through the rig (FK limbs, start pose crouch 0.4, 200 cycles; deform joints of the rig against the start, mm)

| variant | formulation | role | c1 | c10 | c50 | c100 | c200 | local rot max deg (c200) |
|---|---|---|---|---|---|---|---|---|
| re-read at every press | legacy | hand | 483.2 | 484.6 | 485.8 | 488.6 | 500.6 | 59.3 |
| re-read at every press | legacy | hips | 81.2 | 81.2 | 81.2 | 81.2 | 81.2 | 6.0 |
| re-read at every press | legacy | foot | 543.8 | 548.7 | 548.7 | 548.6 | 548.7 | 64.7 |
| re-read at every press | legacy | chest | 79.5 | 99.0 | 99.2 | 679.7 | 782.5 | 45.2 |
| re-read at every press | press | hand | 1.7 | 6.3 | 27.2 | 46.6 | 73.6 | 2.5 |
| re-read at every press | press | hips | 1.3 | 16.7 | 75.7 | 133.8 | 217.1 | 16.2 |
| re-read at every press | press | foot | 28.8 | 215.2 | 408.8 | 406.6 | 395.3 | 24.4 |
| re-read at every press | press | chest | 14.9 | 135.0 | 315.7 | 348.4 | 377.4 | 48.4 |
| re-read at every press | press_e | hand | 0.1 | 1.1 | 5.2 | 9.5 | 16.8 | 2.2 |
| re-read at every press | press_e | hips | 0.4 | 0.7 | 1.9 | 3.0 | 4.0 | 0.3 |
| re-read at every press | press_e | foot | 0.2 | 0.8 | 4.1 | 8.1 | 16.1 | 2.9 |
| re-read at every press | press_e | chest | 8.1 | 8.1 | 8.2 | 8.2 | 8.1 | 1.1 |
| remembered pose, validated | press | hand | 0.7 | 6.4 | 27.6 | 47.1 | 73.9 | 2.5 |
| remembered pose, validated | press | hips | 1.3 | 16.7 | 75.7 | 134.0 | 217.6 | 16.2 |
| remembered pose, validated | press | foot | 28.7 | 215.3 | 407.7 | 403.5 | 389.6 | 23.7 |
| remembered pose, validated | press | chest | 14.9 | 135.1 | 315.7 | 348.3 | 377.4 | 48.5 |
| remembered pose, validated | press_e | hand | 0.1 | 0.7 | 3.0 | 5.2 | 8.7 | 0.6 |
| remembered pose, validated | press_e | hips | 0.4 | 0.4 | 0.4 | 0.4 | 0.4 | 0.1 |
| remembered pose, validated | press_e | foot | 0.2 | 0.8 | 4.1 | 8.1 | 16.1 | 2.0 |
| remembered pose, validated | press_e | chest | 8.1 | 8.1 | 8.1 | 8.1 | 8.1 | 1.0 |
| remembered pose + return magnet | press_e | hand | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | hips | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | foot | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | chest | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
