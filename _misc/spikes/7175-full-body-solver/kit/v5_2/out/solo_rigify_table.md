### step times (solo, step() API), rigify: median / p95 / worst ms per call; v5.1 (full solve) -> v5.2 (anytime)
| case | path | v5.1 median / p95 / worst | v5.2 median / p95 / worst |
|---|---|---|---|
| chest | 2 pins feet | erratic | 18.2 / 24.5 / 198 | 15.9 / 32.5 / 46 |
| chest | 2 pins feet | flick | 19.5 / 51.7 / 65 | 16.4 / 38.1 / 46 |
| chest | 2 pins feet | jumps | 138.9 / 211.4 / 251 | 35.8 / 41.9 / 44 |
| chest | 2 pins feet | slow | 14.1 / 20.1 / 22 | 11.4 / 12.7 / 15 |
| elbow | 2 pins feet | erratic | 23.2 / 85.3 / 372 | 18.9 / 44.8 / 52 |
| elbow | 2 pins feet | flick | 17.8 / 78.1 / 84 | 13.2 / 48.4 / 51 |
| elbow | 2 pins feet | jumps | 145.9 / 285.7 / 290 | 39.7 / 50.7 / 53 |
| elbow | 2 pins feet | slow | 10.6 / 15.7 / 23 | 8.3 / 9.3 / 13 |
| foot | 1 pin other foot | erratic | 21.3 / 27.4 / 239 | 15.2 / 22.6 / 50 |
| foot | 1 pin other foot | flick | 8.8 / 16.4 / 17 | 10.8 / 19.0 / 20 |
| foot | 1 pin other foot | jumps | 94.2 / 262.0 / 299 | 39.7 / 50.4 / 51 |
| foot | 1 pin other foot | slow | 5.6 / 8.1 / 10 | 5.7 / 8.3 / 10 |
| hand | 2 pins feet | erratic | 10.6 / 27.9 / 214 | 10.9 / 31.2 / 51 |
| hand | 2 pins feet | flick | 8.3 / 71.4 / 109 | 8.2 / 39.7 / 49 |
| hand | 2 pins feet | jumps | 100.9 / 228.2 / 249 | 39.8 / 47.3 / 51 |
| hand | 2 pins feet | slow | 5.5 / 6.2 / 8 | 5.7 / 8.6 / 14 |
| head | 2 pins feet | erratic | 24.7 / 37.9 / 259 | 22.8 / 41.4 / 53 |
| head | 2 pins feet | flick | 21.3 / 93.9 / 99 | 17.6 / 47.5 / 50 |
| head | 2 pins feet | jumps | 197.4 / 265.6 / 342 | 40.1 / 50.0 / 51 |
| head | 2 pins feet | slow | 13.5 / 16.2 / 23 | 11.3 / 12.4 / 17 |
| hips | 2 pins feet | erratic | 19.7 / 42.0 / 501 | 14.3 / 39.2 / 46 |
| hips | 2 pins feet | flick | 10.3 / 95.6 / 105 | 16.2 / 32.4 / 33 |
| hips | 2 pins feet | jumps | 147.4 / 434.7 / 510 | 34.9 / 46.4 / 47 |
| hips | 2 pins feet | slow | 9.3 / 14.6 / 24 | 9.3 / 14.0 / 16 |

### one big move through step(): first call ms (v5.1 = the whole solve)
| case | v5.1 one move ms | v5.2 first call ms | v5.1 40 moves median / max | v5.2 40 moves median / max |
|---|---|---|---|---|
| hand 0 pins 600 fwd | 304 | 41 | 20.5 / 62 | 19.0 / 31 |
| hand hips pinned 600 fwd+up | 584 | 40 | 29.1 / 71 | 20.4 / 51 |
| hand feet pinned 600 up | 354 | 41 | 23.9 / 43 | 20.5 / 31 |
| hips feet pinned 600 down | 367 | 26 | 18.9 / 39 | 15.2 / 29 |
| foot 0 pins 600 fwd+up | 61 | 39 | 8.8 / 10 | 9.1 / 10 |
| hand 0 pins 1200 fwd (flick) | 573 | 42 | 29.3 / 65 | 30.2 / 46 |
