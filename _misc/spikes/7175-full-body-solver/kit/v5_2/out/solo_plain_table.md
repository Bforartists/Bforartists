### step times (solo, step() API), plain: median / p95 / worst ms per call; v5.1 (full solve) -> v5.2 (anytime)
| case | path | v5.1 median / p95 / worst | v5.2 median / p95 / worst |
|---|---|---|---|
| chest | 2 pins feet | erratic | 14.7 / 44.2 / 623 | 11.2 / 23.5 / 31 |
| chest | 2 pins feet | flick | 18.7 / 61.4 / 78 | 11.5 / 26.2 / 27 |
| chest | 2 pins feet | jumps | 193.1 / 337.2 / 349 | 21.4 / 27.7 / 31 |
| chest | 2 pins feet | slow | 11.7 / 15.9 / 24 | 8.1 / 13.4 / 14 |
| elbow | 2 pins feet | erratic | 10.1 / 58.1 / 224 | 14.9 / 29.9 / 31 |
| elbow | 2 pins feet | flick | 9.3 / 56.5 / 61 | 12.2 / 21.0 / 22 |
| elbow | 2 pins feet | jumps | 115.3 / 170.6 / 274 | 22.4 / 30.7 / 31 |
| elbow | 2 pins feet | slow | 8.4 / 10.9 / 19 | 8.9 / 9.6 / 10 |
| foot | 1 pin other foot | erratic | 10.9 / 22.2 / 263 | 15.0 / 30.5 / 32 |
| foot | 1 pin other foot | flick | 4.8 / 10.9 / 11 | 6.1 / 17.8 / 20 |
| foot | 1 pin other foot | jumps | 33.1 / 250.6 / 306 | 22.9 / 30.4 / 31 |
| foot | 1 pin other foot | slow | 3.3 / 4.8 / 6 | 4.7 / 5.2 / 6 |
| hand | 2 pins feet | erratic | 6.1 / 20.7 / 317 | 10.4 / 30.6 / 32 |
| hand | 2 pins feet | flick | 3.7 / 37.4 / 64 | 6.9 / 28.4 / 33 |
| hand | 2 pins feet | jumps | 103.4 / 216.9 / 229 | 26.2 / 31.3 / 33 |
| hand | 2 pins feet | slow | 3.3 / 3.8 / 6 | 5.4 / 9.8 / 12 |
| head | 2 pins feet | erratic | 13.9 / 22.9 / 229 | 14.8 / 30.2 / 31 |
| head | 2 pins feet | flick | 10.9 / 69.6 / 75 | 14.9 / 27.7 / 30 |
| head | 2 pins feet | jumps | 165.7 / 272.8 / 328 | 23.1 / 30.2 / 30 |
| head | 2 pins feet | slow | 11.0 / 13.2 / 21 | 12.8 / 13.4 / 14 |
| hips | 2 pins feet | erratic | 16.1 / 167.8 / 1361 | 13.3 / 30.8 / 33 |
| hips | 2 pins feet | flick | 6.1 / 95.6 / 104 | 16.3 / 31.2 / 32 |
| hips | 2 pins feet | jumps | 161.9 / 1012.9 / 1082 | 30.8 / 32.3 / 33 |
| hips | 2 pins feet | slow | 5.0 / 12.6 / 20 | 9.9 / 13.3 / 14 |

### one big move through step(): first call ms (v5.1 = the whole solve)
| case | v5.1 one move ms | v5.2 first call ms | v5.1 40 moves median / max | v5.2 40 moves median / max |
|---|---|---|---|---|
| hand 0 pins 600 fwd | 177 | 29 | 9.0 / 25 | 13.8 / 23 |
| hand hips pinned 600 fwd+up | 275 | 29 | 10.8 / 35 | 15.7 / 25 |
| hand feet pinned 600 up | 294 | 32 | 12.0 / 32 | 21.7 / 31 |
| hips feet pinned 600 down | 357 | 32 | 15.8 / 33 | 13.4 / 31 |
| foot 0 pins 600 fwd+up | 49 | 23 | 4.0 / 5 | 5.1 / 6 |
| hand 0 pins 1200 fwd (flick) | 414 | 27 | 14.0 / 44 | 17.7 / 30 |
