# Volume Weights, first prototype (#7356, step 3)

> **Read with [the review](review/REVIEW.md).** Where the two differ, the review's number counts. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

🔥 **What and why.** Today's automatic weights only know the skin and the bones. This prototype fills the body with small cubes, holds each bone's cubes at 1 (all other bones at 0), lets the heat settle through the inside and reads the weights back onto the mesh. It is the bare core: no spheres, no walls, no joint ring yet. It is written in Python with numpy and tested in Bforartists 5.3.0 (Blender 5.4.0 Alpha core).

**Verdict.** The core works and nothing came out without weights. On clean characters it is not yet better than today's method. Three things stand out: touching parts fuse (fingers most), joints blend much wider than today, and it takes seconds to more than a minute where today takes a fraction of a second.

## 🎨 For artists

### What gets better
- **Every point gets weights.** Loose pieces, open meshes, holed meshes and clothes included, on every case of the test bench. In the loose-pieces test today's method left the whole mesh empty.
- **Where the character stands does not matter.** Moved 8 m the weights stay the same. Today's weights change strongly (measured below).
- **Posed bodies poke through themselves less** on most test characters.
- **Holes are fine.** A window or a missing face changes the result by less than 1 %.
- **Fingers that have a real gap stay apart** (the single hand: 0.02 % of a neighbour finger).

### What does not yet
- ✋ **Fingers close together share weights** on the dressed heavy character: 9 % on average from the neighbour fingers, today 0 %. A different rule for which cubes count as inside removes it (see "Two ways to fill").
- ⭕ **Joints are soft.** The bend spreads about 2.7 times further than today. Elbows and knees squash more. The one sharpness slider set to 2 brings it close to today.
- 🐢 **Slower.** 0.2 s for a hand, 6 s for a light body, 20 to 45 s for a detailed body, about a minute for a head with a face rig.
- 🧱 **No walls yet.** Arm against body or leg against leg is only kept apart if there is at least one empty cube between them.

### How to use it (prototype)
There is no menu entry. A script calls `compute_weights(mesh, armature)`. It makes one vertex group per deform bone and an Armature modifier with vertex groups on and envelopes off.

## 🔧 Technical details

### The method
| Part | File | What it does |
|---|---|---|
| Fill | `methods/vh_cubes.py` | Solid = touches a triangle (exact triangle/box test), or a flood from outside cannot reach it, or 4 of 6 axis rays see a non-zero winding |
| Sources | `methods/vh_graph.py` | Cubes the bone segment passes through. A bone fully outside is clamped to the nearest solid cube and reported. k bones in one cube hold 1/k each. Cubes with no link path to a source are left out before solving |
| Solve | `methods/vh_solve.py` | Six-neighbour Laplace balance. One matrix for all bones, so bones are right-hand sides. Own conjugate gradient with a multigrid V-cycle over 2x2x2 blocks |
| Read back | `methods/vh_transfer.py` | Trilinear from the surrounding cubes that are linked to the point's own cube; else the nearest heated cube. Then sharpness, at most 4 bones, drop below 0.005, renormalise |

Walls later are link weights set to 0. The joint ring is a change of which cubes are held. Neither needs another change to the solver.

**Cube size.** Chosen from the mesh: a ray from points inward gives local thickness, the 5th percentile divided by 3 is the cube size, limited to 64 to 320 cubes along the longest side and rounded to a multiple of 4. A ray from clothes must not measure the air gap to the skin, so each object has its own ray tree (the first version did not, and picked a far too small size).

**Why the ray vote.** With flood only, one missing face on a tube emptied the inside (28 % of the cubes left, ramp off by 0.32). With the vote: 100 %, off by 0.0001. A morphological closing pass was rejected because it joins parts that are merely near each other. The vote needs consistently oriented faces. A large missing area still loses body: half the side of a tube removed gave 82 % of the cubes and a ramp off by 0.39.

### Simple shapes
| Test | Result |
|---|---|
| Tube, two bones, radius 0.25 | Smooth, monotonic, 0.500 at the joint. Blend width (10 to 90 %) 1.06 / 1.09 / 1.14 at 32 / 64 / 128 cubes. Today: 0.41 |
| Same, radius 0.125 / 0.5 | 0.55 / 2.50: the blend is about 4.4 times the radius |
| Y shape | Tips 97 to 98 % own bone, left/right difference 0.0003 |
| Loose pieces (button, far box, box inside, tiny box) | All weighted by the nearer bone. Today: every point of the mesh empty |
| Holes (flood + ray vote) | one face 0.0001, window 0.008, open ends 0.0001, open ends + window 0.21, half a side 0.39 (ramp difference to the closed tube) |

### Sharpness (w to the power p, renormalised)
| p | 0.5 | 1 | 2 | 4 | today |
|---|---|---|---|---|---|
| Blend width on the tube | 2.48 | 1.10 | 0.49 | 0.26 | 0.41 |
| Volume kept, 90 degree bend | 0.88 | 0.94 | 0.97 | 0.98 | 0.98 |

Below 1 it also lifts small unwanted values. The default stays 1; whether 2 is the better default is a choice to make.

### Two tubes side by side, weight leaking into the other tube (mean %, default rule / "centre" rule)
| Gap (radius 0.1) | 64 cubes | 192 cubes | today |
|---|---|---|---|
| touching | 25 / 13 | 26 / 14 | 0 |
| 0.005 | 25 / 0 | 14 / 0 | 0 |
| 0.01 | 21 / 0 | 0 / 0 | 0 |
| 0.02 and more | 0 / 0 | 0 / 0 | 0 |

With the default rule a gap needs to be about 1 to 2 cubes to separate. With "centre" about one third of a cube was enough here, but it depends on how the grid falls.

### Two ways to fill
The design says cubes that touch the surface count as solid. The test option `solid_rule="centre"` counts a cube when its centre is inside, and keeps surface cubes only where nothing inside is next to them (thin parts). On the dressed heavy character:

| Cube size | Cubes, default | Finger leak mean / points over 10 % | Finger leak, "centre" | Time, default | Peak memory, default |
|---|---|---|---|---|---|
| 9.4 mm | 97k | 11.2 % / 41 % | not measured | 6 s | 0.46 GB |
| 7.1 mm | 221k | 12.2 % / 47 % | not measured | 14 s | 0.68 GB |
| 5.7 mm | 421k | 9.3 % / 35 % | **0 % / 0 %** | 29 s | 1.1 GB |
| 4.3 mm | 930k | 3.4 % / 10 % | 0 % / 0 % | 62 s | 2.0 GB |
| 3.5 mm | 1.74M | 0.8 % / 0.9 % | not measured | 186 s | 2.5 GB |

With "centre" about 2,600 of the 6,388 points found no usable cube around them and read the nearest one. The design default was not changed. **This is the main decision for the next step.**

### Real characters (placed at the origin: bounding box centred in X and Y, on Z = 0, applied to the data)
Finger and leg leak: weight from the neighbour finger or the other leg on points close to a finger or leg bone.

| Character | Method | Finger leak | Leg leak | Joint 1: edge change p95 / volume | Joint 2 |
|---|---|---|---|---|---|
| Hand | today / volume / sharp 2 | 0 / 0.02 / 0 % | - | knuckle 1.61 / 1.41 / 1.59 | middle 1.43 / 1.53 / 1.37 |
| Light body | today / volume / sharp 2 | - | 0.6 / 1.1 / 0.7 % | elbow 1.45, -0.11 l / 1.83, -0.24 l / 1.61, -0.14 l | knee 1.47, -0.28 l / 1.78, -0.62 l / 1.53, -0.37 l |
| Heavy dressed body | today / volume / sharp 2 / centre | 0 / 9.3 / 3.1 / 0 % | 0.4 / 0.9 / 0.6 / 0.8 % | elbow 1.56 / 1.83 / 1.88 / 1.90 | knee 1.58 / 1.80 / 1.96 / 1.82 |
| Dog | today / volume / sharp 2 | - | 0.2 / 0 / 0 % | front knee 1.68 / 1.41 / 1.44 | hock 1.20 / 1.32 / 1.16 |
| Head, face rig | today / volume | - | - | neck, worst edge 17.8 / 3.8 | |

| Character | Points / bones | Cube | Cubes | Time today / volume | Peak memory of the process, volume |
|---|---|---|---|---|---|
| Hand | 831 / 21 | 4.2 mm | 10k | 0.03 / 0.17 s | 0.26 GB |
| Light body | 666 / 35 | 7.3 mm | 185k | 0.01 / 5.6 s | 0.59 GB |
| Heavy dressed body | 6,388 / 73 | 5.7 mm | 421k | 0.14 / 23 s | 1.1 GB |
| Dog | 590 / 46 | 11.2 mm | 38k | 0.01 / 1.4 s | 0.30 GB |
| Head | 4,118 / 91 | 2.2 mm | 937k | 0.15 / 56 s | 1.9 GB |

Peak memory includes about 0.23 GB that the program uses before the method starts.

### Position and size
Largest change of any weight against the same character at the origin.

| Case | Volume: hand / dog / light / heavy | Today: hand / light |
|---|---|---|
| moved 8 m, one axis | 0.00003 / 0.00002 / 0.00001 / 0.0003 | 0.34 / 0.53 |
| moved 8 m, all axes | 0.00003 / 0.00002 / 0.00001 / 0.0007 | 1.0 / 0.99 |
| moved 100 m, data applied | 0.09 / 0.002 / 0.007 / 0.05 | 1.0 / 1.0 |
| objects moved 100 m, not applied | 0 / 0 / 0 / 0 | 1.0 / 1.0 |
| scaled 0.01 | 0 / 0 / 0 / 0.00001 | 1.0 / 1.0 |
| scaled 100 | 0 / 0 / 0 / 0.0003 | 0.01 / 0 |

The first version was not stable (up to 0.28): the cube size came from a single precision ray test at the character's own position. It now works around the middle of the bounding box. What is left at 100 m comes from the mesh itself, stored in single precision (at most 1 point over 0.05).

### Resolution
| Case | Cubes along longest side | Cubes | Time | Mean change per point against 256 (sum over bones) | Largest single change |
|---|---|---|---|---|---|
| Hand | 64 / 128 / 192 | 9k / 59k / 188k | 2.0 / 2.6 / 3.2 s | 0.12 / 0.07 / 0.04 | 0.21 to 0.25 |
| Light body | 128 / 192 / 248 | 29k / 89k / 185k | 1.3 / 3.4 / 7.4 s | 0.08 / 0.04 / 0.03 | 0.28 to 0.47 |

(Times from a machine shared with other work; small cases vary by a factor of 3 or more.)

The weights do not settle quickly. A held bone is a line one cube thick, so its pull depends on the cube size where several bones share a volume, and parts near each other fuse or separate as the grid changes. A held body of real thickness (the planned spheres) should reduce this. Not tested.

A hand on a full body needs about 6 mm cubes to have two cubes across a finger, and about 3.5 mm to keep the fingers apart with the default rule. A finer grid only where the body is thin was not built.

### Solver
- Checked against a direct sparse solve on 15,477 unknowns (outside the method): largest error 0.0004 at the default tolerance 1e-4, 0.00005 at 1e-5. The direct solution sums to 1 within 2e-8 and stays in 0 to 1.
- Stopping rule: largest residual divided by the diagonal below the tolerance. At 1e-4 the worst cube sum error was 0.0005 to 0.004 over all cases. Values can leave 0 to 1 by about 0.0003; they are clipped.
- Multigrid needs 5 to 10 iterations at every size. The diagonal preconditioner needs 135 to 170 and is 2.5 to 3 times slower.

| Heavy body, 421k cubes, 73 bones | Solve time | Largest cube error |
|---|---|---|
| default: batch of 16 bones, one thread | 23 s | 0.0006 |
| batch 1 / 4 / 32 / all 73 | 35 / 36 / 19 / 29 s | 0.0006 |
| 4 / 8 threads | 13.5 / 12.7 s | 0.0006 |
| tolerance 1e-3 / 1e-2 | 16.5 / 10 s | 0.003 / 0.033 |
| start from a solve on 2x2x2 blocks | 18 s | 0.0008 |
| diagonal preconditioner | 60 s | 0.0055 |
| each bone only where its heat is above 0.01 / 0.001 | about 0.9 / 2 times the default | 0.0064 / 0.0007 |

(The last row was measured in a separate, slower run and is given as a ratio to the default of that run.) Restricting each bone to its own region does not pay in this form: a bone is solved alone with its own preconditioner, which costs what the smaller region saves. It would reach 17 % to 54 % of the cubes.

### Cost model
With C solid cubes, B bones, P points, one thread:
- Solve: about **0.65 µs x C x B** up to 1 million cubes (checked linear in B: 35 / 70 / 140 bones = 3.8 / 7.7 / 16 s). At 1.7 million cubes about 1.3 µs.
- Fill: about 5 to 11 µs x C.
- Memory: about 0.23 GB + **1.3 to 2 KB x C** (batch of 16) + about 20 bytes x P x B. Bones are solved in batches and read back at once, so cube memory does not grow with the number of bones.

### Test bench
All 32 cases of the bench, both fill rules. **No point without weight and no broken rule of the method contract on any case.** Each cell is *today / volume, default rule / volume, "centre" rule*. Today's numbers are the bench's own run of the same day. The two volume runs ran side by side, so their seconds are higher than in the tables above.

"Wrong part" is the share of weight on a body part the point may not follow. "Limb follows" is better when higher; all other columns are better when lower.

| case | points / bones | no weight | wrong part % | limb follows | stretch p99 | volume change % | new self hits | seconds | peak MB |
|---|---|---|---|---|---|---|---|---|---|
| biped_heavy | 4466 / 73 | 0 / 0 / 0 | 0.92 / 4.76 / 1.50 | 0.98 / 0.96 / 0.95 | 1.15 / 1.14 / 1.17 | 6.1 / 8.5 / 5.9 | 316 / 56 / 129 | 0.13 / 30.09 / 28.37 | 14 / 697 / 612 |
| biped_heavy_dense200k | 218738 / 73 | 0 / 0 / 0 | 1.02 / 4.80 / 1.57 | 0.98 / 0.95 / 0.95 | 1.16 / 1.11 / 1.13 | 6.8 / 7.7 / 5.9 | - / - / - | 23.71 / 30.40 / 23.32 | 1182 / 767 / 731 |
| biped_heavy_dense500k | 540146 / 73 | 540146 / 0 / 0 | - / 4.80 / 1.57 | 0.00 / 0.95 / 0.95 | 1.00 / 1.11 / 1.12 | 0.0 / 7.6 / 5.8 | - / - / - | 7.52 / 29.25 / 29.46 | 983 / 1595 / 1535 |
| biped_heavy_dressed | 6388 / 73 | 0 / 0 / 0 | 0.80 / 5.07 / 1.48 | 0.98 / 0.95 / 0.95 | 1.15 / 1.17 / 1.17 | 6.1 / 9.5 / 7.8 | 1143 / 110 / 210 | 0.25 / 34.38 / 31.49 | 14 / 838 / 786 |
| biped_light | 666 / 35 | 0 / 0 / 0 | 0.65 / 2.40 / 1.60 | 0.98 / 0.94 / 0.95 | 1.11 / 1.12 / 1.11 | 7.6 / 7.0 / 7.2 | 64 / 4 / 8 | 0.01 / 8.10 / 6.83 | 0 / 357 / 326 |
| biped_light_arm_on_torso | 666 / 35 | 0 / 0 / 0 | 0.72 / 3.18 / 1.93 | 0.98 / 0.99 / 0.95 | 1.12 / 1.20 / 1.13 | 5.5 / 6.3 / 6.1 | 46 / 82 / -15 | 0.01 / 7.54 / 6.40 | 0 / 283 / 258 |
| biped_light_far100 | 666 / 35 | 666 / 0 / 0 | - / 2.40 / 1.60 | 0.00 / 0.94 / 0.95 | 1.00 / 1.12 / 1.11 | 0.0 / 7.0 / 7.2 | 0 / 4 / 8 | 0.01 / 5.82 / 5.83 | 0 / 359 / 326 |
| biped_light_far8 | 666 / 35 | 0 / 0 / 0 | 5.46 / 2.40 / 1.60 | 1.00 / 0.94 / 0.95 | 1.21 / 1.12 / 1.11 | 12.3 / 7.0 / 7.2 | 33 / 4 / 8 | 0.01 / 6.12 / 5.71 | 0 / 359 / 325 |
| biped_light_floating | 682 / 35 | 16 / 0 / 0 | 0.65 / 2.29 / 1.54 | 0.98 / 0.94 / 0.95 | 1.11 / 1.12 / 1.12 | 7.6 / 7.0 / 7.1 | 92 / 6 / 8 | 0.01 / 7.79 / 6.93 | 0 / 366 / 326 |
| biped_light_holes | 649 / 35 | 0 / 0 / 0 | 0.72 / 2.39 / 1.57 | 0.98 / 0.95 / 0.95 | 1.09 / 1.11 / 1.10 | 11.0 / 11.1 / 11.0 | 36 / 2 / 2 | 0.01 / 6.17 / 8.01 | 0 / 346 / 307 |
| biped_light_huge | 666 / 35 | 0 / 0 / 0 | 0.65 / 2.40 / 1.60 | 0.98 / 0.94 / 0.95 | 1.11 / 1.12 / 1.11 | 7.6 / 7.0 / 7.2 | 64 / 4 / 8 | 0.01 / 6.68 / 6.50 | 0 / 359 / 326 |
| biped_light_legs_together | 666 / 35 | 0 / 0 / 0 | 0.66 / 3.17 / 1.82 | 0.98 / 0.92 / 0.92 | 1.11 / 1.14 / 1.12 | 7.7 / 5.4 / 6.9 | 36 / 31 / 34 | 0.01 / 7.93 / 6.90 | 0 / 360 / 323 |
| biped_light_loose | 830 / 35 | 0 / 0 / 0 | 0.52 / 2.43 / 1.81 | 0.98 / 0.94 / 0.94 | 1.07 / 1.10 / 1.10 | 7.6 / 6.9 / 7.0 | 55 / 7 / 4 | 0.02 / 20.13 / 13.80 | 0 / 609 / 521 |
| biped_light_tiny | 666 / 35 | 666 / 0 / 0 | - / 2.40 / 1.60 | 0.00 / 0.94 / 0.95 | 1.00 / 1.12 / 1.11 | 0.0 / 7.0 / 7.2 | 0 / 4 / 8 | 0.01 / 6.59 / 6.42 | 0 / 359 / 326 |
| body_female_stylized | 12502 / 73 | 0 / 0 / 0 | 0.51 / 2.45 / 1.47 | 0.96 / 0.87 / 0.92 | 1.11 / 1.11 / 1.11 | 8.6 / 12.8 / 10.0 | 1859 / 1141 / 1486 | 0.73 / 30.88 / 28.53 | 43 / 664 / 611 |
| body_male_eyes | 11674 / 73 | 0 / 0 / 0 | 0.63 / 4.02 / 3.38 | 0.98 / 0.94 / 0.96 | 1.08 / 1.08 / 1.09 | 7.9 / 11.1 / 8.9 | 912 / 280 / 341 | 0.55 / 46.42 / 49.12 | 0 / 747 / 781 |
| body_male_face | 10582 / 160 | 0 / 0 / 0 | 0.64 / 1.36 / 1.07 | 0.98 / 0.94 / 0.96 | 1.09 / 1.10 / 1.10 | 7.9 / 11.1 / 8.9 | 683 / 378 / 441 | 1.76 / 84.70 / 90.98 | 0 / 853 / 862 |
| body_male_far100 | 10582 / 73 | 0 / 0 / 0 | 53.81 / 3.60 / 3.03 | 0.43 / 0.94 / 0.96 | 1.59 / 1.10 / 1.10 | 32.1 / 11.1 / 8.9 | 892 / 364 / 418 | 0.45 / 43.20 / 37.19 | 0 / 742 / 808 |
| body_male_far8 | 10582 / 73 | 0 / 0 / 0 | 7.72 / 3.60 / 3.03 | 0.63 / 0.94 / 0.96 | 1.13 / 1.10 / 1.10 | 33.2 / 11.1 / 8.9 | 862 / 364 / 417 | 0.62 / 34.45 / 41.45 | 0 / 737 / 803 |
| body_male_huge | 10582 / 73 | 0 / 0 / 0 | 0.69 / 3.60 / 3.03 | 0.98 / 0.94 / 0.96 | 1.09 / 1.10 / 1.10 | 8.0 / 11.1 / 8.9 | 822 / 276 / 338 | 0.48 / 38.98 / 41.80 | 0 / 726 / 781 |
| body_male_neckcut | 7256 / 73 | 0 / 0 / 0 | 0.93 / 1.98 / 1.58 | 0.97 / 0.96 / 0.96 | 1.12 / 1.13 / 1.13 | 7.9 / 10.6 / 9.2 | 613 / 290 / 341 | 0.45 / 60.95 / 64.49 | 0 / 1198 / 1129 |
| body_male_realistic | 10582 / 73 | 0 / 0 / 0 | 0.69 / 3.60 / 3.03 | 0.98 / 0.94 / 0.96 | 1.09 / 1.10 / 1.10 | 7.9 / 11.1 / 8.9 | 821 / 276 / 338 | 0.73 / 51.23 / 52.07 | 0 / 748 / 803 |
| body_male_shell_joined | 11885 / 73 | 0 / 0 / 0 | 0.62 / 3.32 / 2.76 | 0.98 / 0.94 / 0.96 | 1.08 / 1.13 / 1.13 | 7.9 / 11.1 / 8.9 | 2944 / 582 / 856 | 0.61 / 51.02 / 51.05 | 0 / 942 / 976 |
| body_male_shell_sep | 11885 / 73 | 0 / 0 / 0 | 0.62 / 3.32 / 2.76 | 0.98 / 0.94 / 0.96 | 1.10 / 1.13 / 1.13 | 7.9 / 11.1 / 8.9 | 1238 / 582 / 856 | 0.92 / 53.64 / 61.90 | 19 / 943 / 916 |
| body_male_tiny | 10582 / 73 | 10582 / 0 / 0 | - / 3.60 / 3.03 | 0.00 / 0.94 / 0.96 | 1.00 / 1.10 / 1.10 | 0.0 / 11.1 / 8.9 | 0 / 276 / 338 | 0.14 / 39.39 / 41.61 | 0 / 761 / 784 |
| foot_realistic | 1497 / 12 | 0 / 0 / 0 | 5.42 / 12.38 / 7.48 | 0.89 / 0.76 / 0.82 | 1.27 / 1.28 / 1.27 | 6.4 / 7.5 / 6.3 | 0 / 0 / 0 | 0.05 / 0.66 / 0.47 | 0 / 22 / 21 |
| hand_far100 | 831 / 21 | 0 / 0 / 0 | 62.25 / 7.58 / 6.60 | 0.65 / 0.93 / 0.93 | 1.68 / 1.32 / 1.36 | 47.5 / 11.3 / 8.5 | 334 / 208 / 230 | 0.01 / 0.18 / 1.11 | 0 / 8 / 48 |
| hand_far8 | 831 / 21 | 0 / 0 / 0 | 39.46 / 7.58 / 6.59 | 0.60 / 0.93 / 0.93 | 1.71 / 1.32 / 1.36 | 49.3 / 11.3 / 8.5 | 242 / 209 / 230 | 0.02 / 0.19 / 1.20 | 0 / 8 / 49 |
| hand_realistic | 831 / 21 | 0 / 0 / 0 | 3.88 / 7.58 / 6.59 | 0.95 / 0.93 / 0.93 | 1.38 / 1.32 / 1.36 | 7.6 / 11.3 / 8.5 | 302 / 209 / 230 | 0.02 / 0.17 / 1.16 | 0 / 8 / 49 |
| head_stylized | 4118 / 91 | 0 / 0 / 0 | 0.01 / 0.00 / 0.00 | 0.97 / 1.00 / 1.00 | 1.40 / 1.55 / 1.60 | - / - / - | -56 / 45 / 63 | 0.43 / 88.23 / 111.10 | 17 / 1644 / 1815 |
| quad_dog | 590 / 46 | 0 / 0 / 0 | 0.26 / 0.08 / 0.03 | 0.98 / 0.98 / 0.98 | 1.13 / 1.13 / 1.13 | 9.8 / 8.5 / 7.5 | 119 / 106 / 121 | 0.01 / 1.57 / 1.28 | 0 / 84 / 72 |
| wing_bird | 738 / 36 | 0 / 0 / 0 | 1.32 / 1.79 / 1.66 | 0.96 / 0.96 / 0.95 | 1.11 / 1.08 / 1.08 | 9.9 / 5.3 / 4.8 | 119 / 111 / 124 | 0.02 / 7.84 / 6.56 | 1 / 373 / 373 |

Read it honestly:
- **On clean characters today is better** on wrong part (light body 0.65 % against 2.4 / 1.6 %, heavy 0.92 against 4.8 / 1.5 %, realistic body 0.69 against 3.6 / 3.0 %) and usually on how well a limb follows.
- **Volume Weights causes far fewer new self intersections** on most bodies (realistic body 821 against 276 / 338).
- **Where today fails** (tiny size, 500,000 points, far from the origin, hidden pieces) Volume Weights gives the same result as on the clean mesh.
- The "centre" rule is better than the default on wrong part in every body case.

### What a C++ version needs
- The same five steps. New files only, plus the menu entry.
- Sparse cube storage instead of a full box, and 32 bit indices.
- Threads over cubes inside one solve, not only over bones.
- One sparse factorisation for all bones is worth trying, since the matrix never changes. Whether the solver in the source tree copes with millions of unknowns was not checked.
- The ray vote and the triangle/cube test are simple and parallel.
- How much faster C++ would be was not measured.

### Known defects and weak points
1. Touching or near parts fuse (default rule). Arm on torso and legs together depend on the gap being larger than a cube.
2. Joints blend much wider than today at sharpness 1.
3. The limit of 4 bones is a sharp cut: a tiny change in a value can switch which bone is dropped (single weights differ by up to 0.15 between tolerances on the heavy body). Equal values at the cut are both dropped, so that left and right stay alike.
4. Results depend on the cube size.
5. Head with face rig: the jaw bone lies outside the mesh and was clamped (6.5 mm). Lids and lips are not separated.
6. A bone that passes through a piece which is not connected to the body gives that piece only that bone.
7. A large missing area in the mesh loses body volume.
8. Existing vertex groups with the same names are only overwritten where the new weight is above zero. The contract assumed none exist.
9. Restricting bones to a region is slower, not faster.

### Not checked
- No real window, no Weight Paint use, no undo.
- Pictures are orthographic drawings made by the test scripts, not viewport renders.
- Poses: a few single joint bends, plus the bench poses. No animation.
- Only the base mesh is read; subdivision, mirror and solidify are ignored.
- Bendy bones are treated as straight segments. Rest pose only.
- Meshes with inconsistent face directions, mirrored or unevenly scaled objects, objects sharing one mesh.
- Plain Blender, Linux, macOS.
- Spheres, walls, joint ring, loose-piece bridging: not built.
- No comparison with any other weight tool.

### Run again
`run.sh <test> [arguments]` in this folder: `shapes.py`, `characters.py`, `perf.py`, `invariance.py`, `pictures.py`; `tests/tables.py` and `tests/crosscheck.py` run in a system Python. The bench copy is in `bench_copy/`.
