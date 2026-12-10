
### Projection: contact-hold frame (a frame inside a contact, Live on)

| rig | today (Python) ms | native inner solve only ms | + staged logic native ms | + read/write native, other Python stays ms | lower bound: only Blender's evaluation + native solve ms | fps today | fps native inner | fps + staged | fps + read/write | fps lower bound |
|---|---|---|---|---|---|---|---|---|---|---|
| tentacle | 15.2 | 9.3 | 8.5 | 3.0 | 0.66 | 66 | 107 | 117 | 330 | 1505 |
| plain | 22.3 | 17.2 | 16.8 | 5.1 | 0.96 | 45 | 58 | 60 | 195 | 1046 |
| rigify | 47.9 | 41.5 | 40.9 | 23.0 | 8.82 | 21 | 24 | 24 | 44 | 113 |

Parts of today's mean, ms (MEASURED, inside Bforartists, repeats 1 and 2 pooled): solver / staged logic / read / write / Blender update / frame baseline / other Python / inner calls per frame
* tentacle: 6.18 / 0.78 / 3.53 / 2.08 / 0.34 / 0.08 / 2.17 / 4.0; solve speed-up used (mean of inner calls, C++ double): 42.8x
* plain: 5.48 / 0.46 / 8.40 / 3.33 / 0.42 / 0.12 / 4.06 / 2.0; solve speed-up used (mean of inner calls, C++ double): 17.7x
* rigify: 6.81 / 0.55 / 10.39 / 7.64 / 7.72 / 0.70 / 14.04 / 2.4; solve speed-up used (mean of inner calls, C++ double): 23.4x

### Projection: interactive drag step

| rig | today (Python) ms | native inner solve only ms | + staged logic native ms | + read/write native, other Python stays ms | lower bound: only Blender's evaluation + native solve ms | fps today | fps native inner | fps + staged | fps + read/write | fps lower bound |
|---|---|---|---|---|---|---|---|---|---|---|
| tentacle | 4.2 | 1.4 | 1.1 | 0.4 | 0.27 | 241 | 710 | 912 | 2308 | 3672 |
| plain | 7.3 | 2.4 | 2.1 | 0.7 | 0.58 | 136 | 420 | 471 | 1354 | 1720 |
| rigify | 15.9 | 9.4 | 9.1 | 4.9 | 3.87 | 63 | 106 | 110 | 206 | 259 |

Parts of today's mean, ms (MEASURED, inside Bforartists, repeats 1 and 2 pooled): solver / staged logic / read / write / Blender update / frame baseline / other Python / inner calls per frame
* tentacle: 2.92 / 0.31 / 0.18 / 0.58 / 0.10 / 0.00 / 0.06 / 2.0; solve speed-up used (mean of inner calls, C++ double): 43.2x
* plain: 5.38 / 0.26 / 0.39 / 1.09 / 0.13 / 0.00 / 0.07 / 1.7; solve speed-up used (mean of inner calls, C++ double): 15.3x
* rigify: 6.96 / 0.29 / 0.94 / 3.42 / 3.42 / 0.00 / 0.90 / 1.8; solve speed-up used (mean of inner calls, C++ double): 20.0x