### Verification: C++ (double) against the recorded Python result, every instance

| rig | kind | instances | max position diff mm | 99th pct mm | max rotation diff deg | instances over 0.01 mm / 0.01 deg | iteration count differs | of which pose differs more than 0.01 mm |
|---|---|---|---|---|---|---|---|---|
| plain | drag | 1743 | 4.82e-09 | 2.47e-11 | 3.93e-10 | 0 | 176 | 0 |
| plain | hold | 124 | 6.63e-12 | 4.11e-12 | 9.38e-13 | 0 | 0 | 0 |
| plain | holdfine | 480 | 1.07e-11 | 4.27e-12 | 1.51e-12 | 0 | 0 | 0 |
| plain | extra | 956 | 1.08e-10 | 2.75e-11 | 1.49e-11 | 0 | 225 | 0 |
| rigify | drag | 1745 | 2.39e-10 | 3.17e-11 | 4.31e-11 | 0 | 200 | 0 |
| rigify | hold | 180 | 2.66e-09 | 1.50e-10 | 6.84e-10 | 0 | 0 | 0 |
| rigify | holdfine | 360 | 2.66e-09 | 6.24e-12 | 6.84e-10 | 0 | 0 | 0 |
| rigify | extra | 950 | 1.19e-10 | 3.91e-11 | 1.68e-11 | 0 | 225 | 0 |
| tentacle | drag | 1578 | 1.33e-12 | 6.66e-13 | 1.36e-13 | 0 | 0 | 0 |
| tentacle | hold | 374 | 1.33e-12 | 1.06e-12 | 4.02e-13 | 0 | 0 | 0 |
| tentacle | extra | 356 | 7.13e-11 | 4.64e-12 | 7.71e-12 | 0 | 0 | 0 |

### Python replay (outside Bforartists, from the neutral arrays only) against the result recorded inside Bforartists

| rig | kind | instances | max position diff mm | max rotation diff deg | iteration count differs |
|---|---|---|---|---|---|
| plain | drag | 1743 | 0.00e+00 | 0.00e+00 | 0 |
| plain | hold | 124 | 0.00e+00 | 0.00e+00 | 0 |
| plain | holdfine | 480 | 0.00e+00 | 0.00e+00 | 0 |
| plain | extra | 956 | 0.00e+00 | 0.00e+00 | 0 |
| rigify | drag | 1745 | 0.00e+00 | 0.00e+00 | 0 |
| rigify | hold | 180 | 0.00e+00 | 0.00e+00 | 0 |
| rigify | holdfine | 360 | 0.00e+00 | 0.00e+00 | 0 |
| rigify | extra | 950 | 0.00e+00 | 0.00e+00 | 0 |
| tentacle | drag | 1578 | 0.00e+00 | 0.00e+00 | 0 |
| tentacle | hold | 374 | 0.00e+00 | 0.00e+00 | 0 |
| tentacle | extra | 356 | 0.00e+00 | 0.00e+00 | 0 |

### Timing per inner solve call (PuppetSolver.solve), microseconds, single thread. Median and 95th percentile over the calls; spread = min..max over repeats

| rig | kind | calls | Python+numpy median | Python p95 | C++ double median | C++ double p95 | C++ float median | speed-up (median, double) | speed-up range | speed-up p95/p95 | speed-up float |
|---|---|---|---|---|---|---|---|---|---|---|---|
| plain | drag | 1743 | 3028 (3026..3103) | 4928 (4816..5173) | 196 (194..196) | 320 (317..320) | 149 (147..150) | **15.6x** | 15.5..15.9 | 15.6x | 20.5x |
| plain | hold | 124 | 2090 (2051..2189) | 4811 (4759..4837) | 111 (111..115) | 283 (283..284) | 115 (114..116) | **18.8x** | 18.5..19.1 | 17.0x | 18.2x |
| plain | holdfine | 480 | 2359 (2148..2545) | 5209 (4781..5835) | 121 (112..127) | 286 (285..290) | 118 (115..118) | **19.2x** | 18.5..21.1 | 18.2x | 20.5x |
| plain | extra | 956 | 2861 (2861..2861) | 4848 (4848..4848) | 243 (243..243) | 348 (348..348) | 190 (190..190) | **11.8x** | 11.8..11.8 | 13.9x | 15.0x |
| rigify | drag | 1745 | 3365 (3314..3447) | 6400 (6289..6569) | 175 (175..177) | 364 (363..366) | 134 (134..136) | **19.2x** | 19.0..19.5 | 17.6x | 25.2x |
| rigify | hold | 180 | 2098 (2087..2170) | 5175 (5130..5533) | 103 (103..104) | 220 (220..220) | 146 (146..148) | **20.2x** | 20.1..21.1 | 23.5x | 14.4x |
| rigify | holdfine | 360 | 2423 (2143..2619) | 5547 (5293..5884) | 104 (104..106) | 221 (221..222) | 148 (148..149) | **23.3x** | 20.7..24.7 | 25.1x | 16.3x |
| rigify | extra | 950 | 3105 (3105..3105) | 5231 (5231..5231) | 196 (196..196) | 290 (290..290) | 153 (153..153) | **15.9x** | 15.9..15.9 | 18.1x | 20.2x |
| tentacle | drag | 1578 | 1390 (1294..1411) | 2116 (2094..2172) | 24 (24..25) | 47 (46..47) | 24 (23..24) | **56.6x** | 53.5..57.6 | 45.6x | 58.7x |
| tentacle | hold | 374 | 1739 (1710..1772) | 2120 (1998..2276) | 43 (41..43) | 46 (44..47) | 42 (41..43) | **41.4x** | 40.7..41.5 | 46.2x | 41.1x |
| tentacle | extra | 356 | 1691 (1691..1691) | 3195 (3195..3195) | 29 (29..29) | 69 (69..69) | 25 (25..25) | **58.4x** | 58.4..58.4 | 46.1x | 67.4x |

### Same work only: calls where C++ and Python did the same number of iterations and rejected steps (repeat 1)

| rig | kind | matched calls | Python median us | C++ median us | speed-up |
|---|---|---|---|---|---|
| plain | drag | 1567 of 1743 | 3122 | 186 | 16.8x |
| plain | hold | 124 of 124 | 2090 | 111 | 18.8x |
| plain | holdfine | 480 of 480 | 2359 | 127 | 18.5x |
| plain | extra | 731 of 956 | 3173 | 205 | 15.5x |
| rigify | drag | 1545 of 1745 | 3469 | 158 | 22.0x |
| rigify | hold | 180 of 180 | 2087 | 103 | 20.2x |
| rigify | holdfine | 360 of 360 | 2619 | 106 | 24.7x |
| rigify | extra | 725 of 950 | 3563 | 175 | 20.4x |
| tentacle | drag | 1578 of 1578 | 1390 | 25 | 56.6x |
| tentacle | hold | 374 of 374 | 1772 | 43 | 41.4x |
| tentacle | extra | 356 of 356 | 1691 | 29 | 58.4x |

### Same Python solve call, inside Bforartists (when recorded) against outside (replay, Bforartists' own Python): mean microseconds per call

| rig | kind | inside Bforartists (recording run) | outside (replay, repeat 1) | ratio |
|---|---|---|---|---|
| plain | drag | 3241 | 3152 | 1.03 |
| plain | hold | 2650 | 2484 | 1.07 |
| plain | holdfine | 2565 | 2729 | 0.94 |
| plain | extra | 2974 | 2915 | 1.02 |
| rigify | drag | 3860 | 3783 | 1.02 |
| rigify | hold | 3095 | 2815 | 1.10 |
| rigify | holdfine | 2995 | 3100 | 0.97 |
| rigify | extra | 3363 | 3186 | 1.06 |
| tentacle | drag | 1516 | 1456 | 1.04 |
| tentacle | hold | 1582 | 1568 | 1.01 |
| tentacle | extra | 1742 | 1811 | 0.96 |

### C++ with float: difference to the recorded Python (double) result, repeat 1

| rig | kind | max position diff mm | median position diff mm | max rotation diff deg | iteration count differs |
|---|---|---|---|---|---|
| plain | drag | 1.3 | 0.000456 | 0.277 | 271 of 1743 |
| plain | hold | 0.0231 | 0.000176 | 0.00529 | 14 of 124 |
| plain | holdfine | 0.0231 | 0.000185 | 0.00528 | 41 of 480 |
| plain | extra | 3.28 | 0.000495 | 0.473 | 308 of 956 |
| rigify | drag | 5.81 | 0.00132 | 0.847 | 422 of 1745 |
| rigify | hold | 6 | 0.000811 | 0.834 | 71 of 180 |
| rigify | holdfine | 6 | 0.000981 | 0.834 | 147 of 360 |
| rigify | extra | 11.7 | 0.00113 | 0.934 | 327 of 950 |
| tentacle | drag | 0.756 | 4.44e-13 | 0.115 | 115 of 1578 |
| tentacle | hold | 0.177 | 0.000211 | 0.00873 | 148 of 374 |
| tentacle | extra | 0.891 | 4.44e-13 | 0.249 | 24 of 356 |