# Puppet mode test, version 3: reference run on the Rigify light biped (#7175)

8 December 2026. Rig: `rigify__biped_light.blend` (Rigify, 35 deform bones, 666 mesh vertices, character height 1788 mm). Opened read-only; the runs never save it. Build: Bforartists 5.3.0 on the Blender 5.4.0 Alpha core. Headless only: `-b --factory-startup -t 1`, fresh user resources inside `v3/`, no autoexec. No other process was touched.

## What v3 is

The v2 code with the review's two fixes, plus the kit parts the review asked for. The solver and the writer are not redesigned.

| part | what | where |
|---|---|---|
| F1 | relative write: a control keeps what the puppet cannot hold; only what the drag changes is composed onto the press matrix | `code/puppet.py`, `code/drag_op.py` (from the review's copy, markers renamed) |
| F2 | the remembered pose is dropped when the rig's own joints or the object transform change | `code/puppet.py` |
| C3 | an explicit hinge axis is made unit length (found while correcting the knee axis, see "Differences") | `code/puppet.py` |
| check | `check_map.py` reports each hinge axis against the axis the rig's own control turns the joint about, and any `fixed` joint whose control turns it | `code/check_map.py` |
| map tool | `map_fix.py` applies the corrections `check` asks for and logs them | `code/map_fix.py` |
| rig-level tests | `rig_tests.py` + `rigtools.py`: touch, pinned, memory, keep, stretch, drift, magnet, rigdrift. They read only the map. No bone or joint names in the code (grep below) | `code/` |
| runner | `run_kit.sh`: every headless step, one command | `code/run_kit.sh` |
| docs | `MAP_GUIDE.md`, `TEST_INSTRUCTIONS.md` (v3) | `v3/` |
| map | v3 Rigify map (hands ball, knee axes explicit); the v2 map is kept as `rigify__biped_light__v2map.json` | `code/maps/` |

Map corrections (each found by `check`, logged in `results/map_corrections.txt`; first check in `results/check_map_first.json`, 4 problems; final check `results/check_map.json`, 0 problems):

- `hand_L`, `hand_R`: `fixed` to `ball`, box 1.2 rad (the hand control turns the joint by 11.5 deg for 0.2 rad).
- `shin_L`, `shin_R`: hinge axis from `chain_normal` to the explicit axis of the shin control (5.7 deg away). Elbows 0.0 deg, toes 0.0 deg.

Code check: no bone or joint names in `puppet.py`, `solver/`, `drag_op.py`, `check_map.py`, `rig_tests.py`, `rigtools.py`: grep for the Rigify names (`DEF-`, `thigh`, `hand_ik`, `torso`, `shin`, `forearm`, `upper_arm`) finds nothing; the words `spine` and `pelvis` appear only in comments of `solver/solve_gen.py`. `rig_tests.py` reaches joints only through the map (`R.role(...)`, the map's own lists).

## Three configurations

Every rig-level test ran three times with the same test code: `v2 frozen` (the tester's v2 code and v2 map, run through `rig_tests.py` with `PUPPET_CODE`), `v3 code, v2 map` (isolates the code fixes) and `v3 code, v3 map` (the kit as shipped). The v2 steps (fit, round trip, hold, touch, quality, drift, writer, heavy) ran once, on v3 code with the v3 map, against the tester's v2 result files.

## Reference table: rig-level tests

Starts: 171 poses made with the rig's own controls (every FK control turned 30 deg on each free axis, 66; the body control moved, 6; every IK target and pole moved and turned, 72; the unwritten body controls that move the joints, 12; 5 combined asymmetric poses; 2 keyed animations sampled between keys at frame 11; 2 rest starts). A zero-length drag on all 22 draggable joints of each. Measured on the rig's deform bones and the evaluated mesh, not on the puppet.

### Zero-length drag (touch)

| start group | n | v2 frozen mesh mm | v3 code, v2 map mm | v3 code, v3 map mm | expected (review, code_fixed) |
|---|---|---|---|---|---|
| rest | 2 | 0.00 | 0.00 | 0.00 | 0.00 |
| FK control turned 30 deg | 66 | 258.21 | 8.83 | 8.83 | 0.00 |
| body control moved | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| IK target moved | 24 | 146.35 | 0.00 | 0.00 | 0.00 |
| IK target turned | 12 | 104.01 | 0.00 | 0.00 | 0.00 |
| pole moved | 24 | 34.14 | 0.00 | 0.00 | 0.00 |
| pole turned | 12 | 0.00 | 0.00 | 0.00 | 0.00 |
| IK toe control turned | 6 | 49.58 | 0.00 | 0.00 | 0.00 |
| combined asymmetric | 5 | 324.65 | 0.00 | 0.00 | 0.00 |
| keyed, between keys | 2 | 203.84 | 0.00 | 0.00 | 0.00 |
| unwritten body controls moved | 12 | 102.20 | 89.19 | 89.19 | not tested by the review |
| all 171 starts | | 324.65 | 89.19 | 89.19 | 0.00 |

Other numbers: worst control move 542.71 / 89.19 / 89.19 mm; starts where the old absolute write would lose more than 1 mm: 109 / 109 / 95 (worst loss 324.6 / 324.6 / 386.0 mm). In every 0.00 row the rig and the mesh are within 0.002 mm (float noise); the pole control's own rotation is reset to its base (a 30 deg turn of a pole is undone, no effect on any bone).

What is not 0.00 (v3 map):

| start | mesh mm | what moved |
|---|---|---|
| spine control turned 30 deg on X or Z (2 starts) | 8.83 | the torso control; the puppet clamps the spine at 26 deg and reads 4.2 deg less |
| unwritten control `hips` moved up | 67.00 | torso control |
| unwritten control `chest` moved up | 22.34 | torso control |
| unwritten control `tweak_spine` moved up | 89.19 | torso control |

The review tested 18 starts, all with controls the map writes. It found no failure after F1 and F2; the rig-level tests find the two cases above, which it could not see: a spine turned past the puppet's limit, and body controls the map does not list. Where it happens: after the first write the torso control is unchanged, then the settle loop in `release()` moves it by the displacement of the unwritten control (seen with a print, not fixed). The old absolute write loses the same amount there.

### Pinned parts and target miss during a real drag (hand 0.06 and hips 0.05 of height, 20 moves, feet pinned)

Starts made with controls the map writes (159 starts; 318 drags), split by whether the puppet's joint limits change the pose it reads (`limit_clamp_deg`, 2 deg).

| set | config | n | pinned first joint moved, max mm | dragged joint miss, median / max mm | rows missing by more than 5 mm |
|---|---|---|---|---|---|
| hand, within limits | v2 frozen | 90 | 142.11 | 0.02 / 142.3 | 3 |
| hand, within limits | v3 code, v2 map | 90 | 0.00 | 0.02 / 22.5 | 1 |
| hand, within limits | v3 | 94 | 0.01 | 0.13 / 0.1 | 0 |
| hips, within limits | v2 frozen | 90 | 141.83 | 1.33 / 1.4 | 0 |
| hips, within limits | v3 code, v2 map | 90 | 0.30 | 1.33 / 1.4 | 0 |
| hips, within limits | v3 | 94 | 0.45 | 1.33 / 88.8 | 1 |
| hand, beyond limits | v2 frozen | 69 | 214.19 | 0.02 / 158.3 | 26 |
| hand, beyond limits | v3 code, v2 map | 69 | 8.83 | 0.02 / 24.9 | 10 |
| hand, beyond limits | v3 | 65 | 8.83 | 0.13 / 11.0 | 7 |
| hips, beyond limits | v2 frozen | 69 | 214.19 | 1.33 / 88.8 | 4 |
| hips, beyond limits | v3 code, v2 map | 69 | 24.78 | 1.33 / 88.8 | 6 |
| hips, beyond limits | v3 | 65 | 30.02 | 1.33 / 88.8 | 4 |

Expected (review): pinned feet 0.04 to 0.44 mm, miss 0.1 to 4.1 mm. Within the puppet's limits, v3 gives 0.00 to 0.45 mm, as expected. The single within-limits failure: hips drag from a start with the foot control turned 30 deg about its long axis (`foot_fk` Y): the hips do not move (miss 88.8 mm; the solver holds the foot orientation pin). Beyond the limits (random combined poses, a knee past its range, a forearm turned off its hinge axis), the pinned feet move up to 30 mm: the puppet's clamped read pose differs from the rig, so the same change gives a different foot. That is a result, not tuned. The unwritten-control starts give 22 to 89 mm (same cause as in touch).

### Remembered pose after edits it cannot see (zero-length drag after the edit)

| edit | v2 frozen: used / rig mm | v3 code, v2 map | v3 |
|---|---|---|---|
| none | yes / 0.00 | yes / 0.00 | yes / 0.00 |
| unwritten body control #0 (`root`) moved 0.2 m | yes / 357.60 | no / 0.00 | no / 0.00 |
| #0 turned 30 deg | yes / 410.81 | no / 0.00 | no / 0.00 |
| #1 (`hips`) moved 0.2 m | yes / 89.40 | no / 214.66 | no / 213.44 |
| #1 turned 30 deg | yes / 133.81 | no / 0.00 | no / 0.00 |
| #2 (`chest`) moved 0.2 m | yes / 89.40 | no / 41.05 | no / 42.24 |
| #2 turned 30 deg | yes / 409.50 | no / 0.00 | no / 0.00 |
| armature object moved 0.3 m | yes / 300.00 | no / 0.00 | no / 0.00 |
| armature object turned 30 deg | yes / 4755.66 | no / 4.90 | no / 5.54 |
| follow slider `neck_follow`, `head_follow`, `torso_parent` min to max | yes / 0.00 | yes / 0.00 | yes / 0.00 |

Review (frozen): root moved 200 mm gave 200.0, object moved 300 gave 300.0, root turned 30 deg gave 4 987; with F2: 0.0 and 0.0. Reproduced exactly by the review's scripts on v3 code (`results/ref`): root moved 0.0, object moved 0.0, root turned 0.0. New in the rig-level run: the same F2 key does not make a touch safe after an unwritten body control moved (213 mm, same cause as in touch), the object turned 30 deg still gives 5.5 mm after the pose is re-read (not found; the rotation part of the object matrix that `rebind` leaves alone was tested and is not the cause), and the remembered pose is still used after a follow slider changes (head_follow: 2.2 mm of mesh, as the review found 1.8 mm).

### Keep write mode over existing keys (hand drag 0.06 of height at frame 11, keys at 1 and 21, auto-key)

Pinned limbs = the two legs.

| keys made by | config | controls written / changed | pinned limbs frame 11 mm | frame 5 | frame 16 |
|---|---|---|---|---|---|
| the rig's controls, FK | v2 frozen | 23 / 20 | 151.1 | 54.9 | 82.5 |
| the rig's controls, FK | v3 code, v2 map | 23 / 10 | 0.1 | 1.2 | 1.7 |
| the rig's controls, FK | v3 | 23 / 11 | 0.2 | 3.4 | 3.9 |
| the rig's controls, IK | v2 frozen | 19 / 18 | 34.7 | 12.5 | 17.2 |
| the rig's controls, IK | v3 | 19 / 14 | 0.3 | 0.6 | 0.5 |
| the puppet, FK | v2 frozen | 23 / 12 | 1.0 | 2.3 | 2.8 |
| the puppet, FK | v3 | 23 / 11 | 0.2 | 2.7 | 3.1 |
| keys only at frame 11, no drag | all | 33 / 0 | 0.0 | 0.0 | 0.0 |

Review's own script on v3 code (`results/ref`): v2 map 23 / 19, v3 map 23 / 20, legs 2.6 / 28.4 / 38.2 mm and 2.6 / 28.1 / 38.0 mm (review, frozen: 23 / 20, 50.2 / 32.3 / 45.2). The drag frame is fixed by F1. The other frames still move (28 and 38 mm in the review's animation): the drag adds keys for the controls it changed (hand, arm, spine), so the curves between the keys change by design, and the pelvis and legs follow the spine. With keys only (no drag) nothing moves, so adding a key does not change the curves.

### Switching IK stretch off against an existing IK animation (30 frames, the rig's own IK controls, seed 31)

| animation | joints max mm (frame) | mesh max mm | frames changed over 1 mm | state after restore |
|---|---|---|---|---|
| moderate (targets up to 0.04 of height) | 96.8 (30) | 98.1 | 30 of 30 | 0.00 mm |
| large (up to 0.08) | 150.3 (1) | 152.7 | 30 of 30 | 0.00 mm |

Identical in the three configurations (it does not depend on the code fixes). Review's animation (crouch, reach, lunge) on v3 code: 115.9 mm joints, 117.5 mm mesh, 29 of 30 frames, as the review found. The tool never calls the switch-off; the IK number the tool gives is the as-found number (IK fit 28.29 mm, below).

### Drift, 200 out-and-back cycles, puppet only, no return magnet (mm from the start pose; any joint, including the hand tip)

| start | role | v2 frozen, v2 map | v3 code, v2 map | v3 code, v3 map | expected (review, v2 map) |
|---|---|---|---|---|---|
| rest | hand | 271.8 | 271.8 | 97.7 | 271.8 |
| rest | hips | 29.9 | 29.9 | 29.8 | 29.9 |
| rest | foot | 128.6 | 128.6 | 128.6 | 128.6 |
| rest | chest | 32.9 | 32.9 | 32.8 | 32.9 |
| crouch:0.4 | hand | 8.7 | 8.7 | 83.5 | 8.7 |
| crouch:0.4 | hips | 0.4 | 0.4 | 0.4 | 0.4 |
| crouch:0.4 | foot | 16.1 | 16.1 | 16.1 | 16.1 |
| crouch:0.4 | chest | 8.1 | 8.1 | 8.1 | 8.1 |
| reach:0.4+crouch:0.3 | hand | 750.3 | 750.3 | 366.8 | 750.3 |
| reach:0.4+crouch:0.3 | hips | 0.7 | 0.7 | 0.7 | 0.7 |
| reach:0.4+crouch:0.3 | foot | 18.8 | 18.8 | 18.8 | 18.8 |
| reach:0.4+crouch:0.3 | chest | 8.1 | 8.1 | 8.1 | 8.1 |

Through the rig, from crouch:0.4, 200 cycles, remembered pose (v3 map): hand 83.5 mm, foot 16.1 mm, 1 re-read; with a re-read at every press: hand 94.5, foot 60.0 mm (400 re-reads). With the v2 map and the review's script: 8.6 and 16.1 mm (expected 8.6 and 16.1).

### Return magnet (v3 code, v3 map): a cache, not a solve

| start | role | drift with magnet mm | bit for bit the stored start | solver alone on the same leg mm | back target miss, magnet max / alone mm |
|---|---|---|---|---|---|
| rest | hand / hips / foot / chest | 0.00 each | yes (4 of 4) | 0.8 / 25.6 / 27.8 / 30.7 | 0.00 / 0.03, 4.01, 0.96, 8.64 |
| crouch:0.4 | hand / hips / foot / chest | 0.00 each | yes (4 of 4) | 0.6 / 0.4 / 0.1 / 8.1 | 0.00 / 0.02, 0.35, 0.07, 8.05 |
| reach:0.4+crouch:0.3 | hand / hips / foot / chest | 0.00 each | yes (4 of 4) | 3.3 / 0.5 / 0.1 / 8.1 | 0.00 / 0.05, 0.45, 0.09, 8.05 |

Off-path returns (hand, back target beside the stored place, 200 cycles): 3 mm: drift 0.0, target miss 3.00; 10 mm: 0.0, 8.81; 15 mm: 0.0, 8.68; 20 mm: 52.3, 4.84; 30 mm: 102.8 mm from the start, miss 0.08 (crouch start: 52.4 and 102.9). Review: 3.0 / 8.8 / 8.7 mm miss, 52.5 and 103.1 mm. Trail eviction (tour, 100 returns): cap 24: hand 2.58 mm (rest), 2.21 (crouch), chest 6.53 and 5.37, first return off the start at 27 or 28; unlimited trail: 0.00 mm. Review: hand 2.2, chest 5.4, return 27 and 28.

### Magnet with the v2 map

Exact returns with the v2 map give the same bit-for-bit 0.00 and solver-alone values of 3.3 / 25.7 / 27.9 / 30.8 mm (rest) as the v2 report's solver numbers.

## Reference table: the v2 steps (v3 code and v3 map against the tester's v2 result files)

| item | v2 frozen (tester) | v3 | note |
|---|---|---|---|
| FK fit joint max mm | 0.00 | 0.00 | |
| FK skinned mesh, puppet vs rig max mm | 14.79 | 18.12 | hands are ball joints in v3 |
| FK lag during drag, mesh max mm | 25.55 | 29.46 | same cause |
| IK fit as found, joint max mm (the tool's number) | 28.29 | 28.29 | review: 28.29 |
| IK fit stretch off, joint max mm | 2.12 | 0.52 | explicit knee axes; review: 2.11 on the v2 map |
| IK skinned mesh max mm | 33.17 | 30.90 | review 33.2 / 32.8 |
| round trip, frame 1 vs rest, read-back, reload (FK, IK found) mm | 0.001, 0.001, 0.000; IK found read-back 28.289 | same; IK found read-back 28.290 | |
| round trip IK stretch off, read-back vs solved mm | 2.034 | 0.518 | |
| foot hold slip FK / FK retimed / IK found / IK off mm | 18.99 / 19.05 / 0.15 / 0.06 | 18.99 / 19.05 / 0.15 / 0.06 | identical |
| v2 touch, default form, FK / IK found / IK off worst skeleton move mm | 0.00 | 0.00 | the puppet's own poses |
| v2 touch, `legacy` form, FK worst mm | 503.00 | 508.29 | |
| quality `press_e`: drag miss max (knee excluded) / pin error max mm | 5.539 / 0.004 | 5.538 / 0.004 | |
| writer: parented / v2 writer on Child Of / v1 writer on Child Of mm | 28.29 / 28.29 / 3244.64 | 28.29 / 28.29 / 3275.79 | |
| update cost 666 / 170k / 680k vertices, ms median | 1.0 / 12.2 / 45.2 | 1.1 / 12.3 / 45.4 | timing, other processes ran |
| kit drift `press_e`, rest, hand / hips / foot / chest | 271.8 / 29.9 / 128.6 / 32.9 | 97.7 / 29.8 / 128.6 / 32.8 | |
| kit drift `press_e`, crouch:0.4, hand / hips / foot / chest | 8.7 / 0.4 / 16.1 / 8.1 | 83.5 / 0.4 / 16.1 / 8.1 | |

Not run (windowed, not part of the engine runs): the window clock, undo and write-mode window checks, heavy-mesh window rows. The v2 numbers for them are in `PUPPET_REPORT_V2.md` and were not re-measured.

## The review's own scripts on v3 code (reproduction, `results/ref`)

Run with the v2 map (the map the review used) and with the v3 map. Source: copies of the review scripts in `ref_scripts/` (path constants changed, nothing else).

| review value | v3 code, v2 map | v3 code, v3 map |
|---|---|---|
| zero-length drag 0.00 on its 18 starts (code_fixed) | 0.00 on 18 of 18 | 0.00 on 18 of 18 |
| pinned feet 0.04 to 0.44 mm on real drags from user poses | 0.00 to 0.44 | 0.00 to 0.10 |
| dragged joint miss 0.1 to 4.1 mm | 0.0 to 4.1 | 0.0 to 1.3 |
| memory after root or object moved: 0.0 | 0.0 and 0.0 | 0.0 and 0.0 |
| drift through the rig: hand 8.6, foot 16.1 | 8.6, 16.1 | 83.5, 16.1 |
| drift puppet only (12 values) | identical to 0.1 mm | hand values differ (ball hands) |
| IK stretch off against the review's animation | 115.9 / 117.5 mm, 29 of 30 | same |
| 52 mm knee jump at move 0 of the second drag | not repeated here | not repeated here |

## Differences from the review, and why

1. **The explicit knee axis broke the hips drag until the code normalised it.** With the review's fix (the shin control's axis) in the map, a hips drag with both feet pinned moved the hips 1.9 mm of 89 mm. The axis I first wrote had 4 decimals and was 1e-5 off unit length; v2 used it as given. Any rounded axis failed; an axis of unit length worked at any tilt from 0 to 5.7 deg. Fix C3: the code normalises an explicit axis. With it, the hips drag from rest misses by 1.33 mm, the same as with `chain_normal`. The review's map variants used exact vectors, which is why it did not see this.
2. **Hand drift changed with ball hands.** On the v2 map the drift numbers reproduce the review to 0.1 mm. With the v3 map the hand drift is 97.7 (rest), 83.5 (crouch) and 366.8 (reach+crouch) instead of 271.8, 8.7 and 750.3. The knee axis has no effect (9.0 and 271.8 with only the knee fixed); the hand being a ball joint does (with only the hand fixed: 97.7 and 83.5). The hand joint now has its own rotation, which nothing holds; the drift metric includes the hand tip. This is a cost of the correct kind, measured, not tuned.
3. **Touch is not 0.00 on every start.** 169 of 171 starts are 0.00 (within 0.002 mm). Two starts (spine turned 30 deg) give 8.83 mm, and the unwritten body controls give 22 to 89 mm. The review's 18 starts did not contain them.
4. **Pinned feet 0.04 to 0.44 mm holds only within the puppet's limits.** Beyond them: up to 30 mm.
5. **Keep mode:** drag frame fixed (0.2 mm against 50 to 151 mm), other frames still move 1 to 4 mm in my animations and 28 to 38 mm in the review's, because of the keys the drag adds.
6. **Stretch off:** 97 to 150 mm on my animations, 115.9 mm on the review's. The numbers depend on how far the targets are moved; both say the same: it is not neutral.
7. **Keep: controls changed.** The review's keys give 23 written and 19 to 20 changed; my generic keys give 23 and 11. Both are the same finding: the drag rewrites most controls of the body, but now by their own value plus the change.
8. **Freeze time sentence:** the v2 report said every result came after the last edit of the file that made it; the review found this false for `run_headless.py`. In v3 the times are recorded (next section).

## Record: file times against result times

| what | time (8 December 2026) |
|---|---|
| last change to any file under `code/` (the maps' note field) | 15:51:51 |
| first result of the reference run | 15:52:06 (`results/rig_inspect.txt`) |
| last result of the reference run | 16:01:22 (`results/magnet_rig_magnet.json`), reproductions in `results/ref` 15:52 to 15:56 |
| `code/FREEZE.txt` written | 16:02:05 |

The review's scripts (`ref_scripts/`) were edited (output path) before their runs. The open-item scripts ran after the freeze and changed nothing under `code/`. `sha256sum -c FREEZE.txt` on the 20 files: all OK (run after the last report edit; see the final message). Every result file has the sha256 of `puppet.py`, `rig_tests.py` and the map in its `info`, so a result can be matched to its code.

## Open items, as they stand on the reference rig (not solved)

1. **Targets beyond a limb's reach; jumps inside one drag.** v3 map: a hand dragged forward 0.5 of height (target 1.54 of the arm's reach) gives a largest step of 46.6 mm in one move and ends 36.8 mm from the cursor; knee drag 0.5: largest step 6.1 mm, ends 30.0 mm short. With the v2 map: 76.4 mm and 37.5 mm (review: 76.4 and 37.5). The pelvis moves 287 to 292 mm. Not touched.
2. **Limbs whose mode the tool flips still use the absolute write.** Zero-length drag with write mode `ik` from a user FK start, or `fk` from a user IK start (flips the switches; rig moved against the start): asymmetric FK 75.6 mm (mesh 103.2), same with wrists 75.0 (102.5), keyed FK 28.5 (35.3), IK user pose to FK 49.0 (54.7), same with a wrist 48.1 (48.7); rest and a wrist-only pose: 0.0. This is the v2 behaviour; F1 does not cover it. Files: `results/ref/open_flip.log`, `open_reach.log`, `open_reach_v2map.log`.

## What is still not data-driven

- Test roles `hips`, `chest`, `hand`, `foot`, five scenario names and the starts `rest`, `crouch:0.4`, `reach:0.4+crouch:0.3` are biped-shaped. The drift directions are data (`drift_jobs`, optional) but the pinned test drags hand and hips by fixed fractions (0.06 and 0.05 of height).
- The memory test finds "unwritten body controls" by probing, not by name; its list depends on the rig's collections being visible.
- The format limits are in `MAP_GUIDE.md` ("What the format cannot express").
- Not checked: Euler flips in keys, NLA, interpolation other than Bezier, the window, GPU time, any other engine, quadruped maps.
