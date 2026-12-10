# Puppet kit v4.1 on the Rig Creator light biped (962 bones)

Date of the runs: 8 December 2026. All paths below are relative to this folder.

## What was run

- Rig: a byte copy of the Rig Creator light biped (`rig\`; sha256 starts `410b9cf0`, same as the source). Never saved. The Rig Creator add-on was never loaded or run. The rig is tested as the file stores it (constraint state as stored, which behaves as FK; the add-on's IK/FK property group does not exist without the add-on).
- Kit: `v4_1\code` (23 lines of `FREEZE.txt`, all OK before and after) and the v3 kit `v3\code` (20 lines, all OK). Nothing in either was edited.
- Maps (`maps\`):
  - `rigcreator__biped_light__tester.json`: the v3 tester's map (the "tester column").
  - `rigcreator__biped_light__spine1.json`: tester's map plus one line, `spine1` written by `rot_spine_DOWN.001` (the review's best map, the "best column").
  - `rigcreator__biped_light__spine1_read.json`: best map plus `"read": "cont_spine.002"` on `spine1` (my trial of the new `read` field).
- Headless only (`-b --factory-startup -t 1`), own user-resources folder per run, no autoexec, no window.
- Whole kits: `kits\v4_1_spine1`, `kits\v4_1_tester`, `kits\v3_spine1`, `kits\v3_tester` (each = `run_kit.sh`, 22 steps). No Traceback in any kit log.
- Before/after on the same starts: the 4.1 `rig_tests.py` run with the v3 puppet code (`PUPPET_CODE`, as the 4.1 report did), folders `results\rt_v3p_*` (v3 code) against `kits\v4_1_*\results` (v4.1 code). So "v3" and "v4.1" columns below have identical starts. The v3 kit's own `rig_tests.py` has fewer starts (78 / 81); it is kept in `kits\v3_*` and is not used for before/after.
- My own harness (`scripts\rv4.py`, `cases.py`, `keys.py`, `diag_bodyspin.py`) builds the review's kinds of starts again and runs touch plus real drags of hand, hips, chest and foot, with time per step. It uses the same measuring rules as the v3 review's scripts, written new for this run.
- One patched copy of the kit's `rig_tests.py` (`scripts\patched\rig_tests.py`, one block, marked `RC HARNESS PATCH`): see "What failed" below.
- Every v3 number in this report was re-measured in this run. None is copied from the old review. Where I compare with the old review I say so.

Units: mm on the evaluated mesh or on the rig's deform bones, degrees for turns. Character height 1788 mm. Hand drag 107 mm forward, hips drag 89 mm down, chest drag 89 mm forward and 36 mm down, foot drag 107 mm forward and 36 mm up (the kit's drift jobs, as fractions of height).

## Summary table (best map unless stated)

"touch" = press and release with no movement; the pose and mesh must not change. "pins" = how far the pinned feet move (first joint, mm) in a real drag. "miss" = distance of the dragged joint from its target.

| # | Case | v3 | v4.1 | Result file |
|---|---|---|---|---|
| 1 | Touch after a written control's location moved 30 mm (shoulder L/R, neck, head, up and forward; 8 starts affected of 32) | mesh 30.8 to 33.3, rig 30.0, control 30.0 mm | mesh 0.000, rig 0.000, control 0.000 | `results\cases_v3_spine1`, `cases_v41_spine1` (group `loc`) |
| 1b | Same, kit starts (30, 40, 50 mm; 16 starts) | mesh 52.7 mm, control 50.0 mm | 0.000 / 0.000 | `results\rt_v3p_touch_s1`, `kits\v4_1_spine1\results\touch_rig_touch.json` (group `fk_loc`) |
| 1c | Right hand drag after right shoulder moved 30 mm: miss | 30.0 mm | 2.2 (up), 4.3 (forward) | cases files, group `loc` |
| 2 | Touch after body control turned 30 deg X / Y / Z: mesh | 0.004, 0.004, 0.004 | 0.000 | cases, group `bodyturn` |
| 2b | Same: body control's own move / turn caused by the touch | 129.5 / 4.1 / 129.4 mm; 30.0 deg | 0.0 mm, 0.0 deg | same |
| 2c | Turned Z 45 deg (plus 50 mm move in the second start): body control move | 191.3 mm, 45 deg | 0.0, 0.0 | same |
| 2d | Turned 90 deg X / Y / Z: body control move | 353.7 / 11.3 / 353.6 mm, 90 deg | 0.0, 0.0 | same |
| 2e | Same, tester's map (no `spine1` control): mesh after touch, 30 deg / Z 45 / 90 deg | 25.6 to 69.3 / 96.1 / 76.4 to 204.8 mm | 0.000 | `results\cases_v3_tester`, `cases_v41_tester` |
| 2f | Hand drag after the turn, tester's map: miss | X/Y/Z: 64.4 / 10.7 / 63.4 mm at 30 deg; 169.6 / 20.8 / 170.6 at 90 deg | X/Y/Z: 2.6 / 12.0 / 3.0 at 30 deg; 1.2 / 23.7 / 3.0 at 90 deg | same |
| 3 | Keys past 180 deg, touch at a key or between keys, all three modes (Euler, quaternion, axis-angle) x Bezier, linear, constant, 36 cases, frames 1 to 37: worst mesh change | 2227.1 mm (15 of 36 cases over 1 mm) | 0.000 mm (0 of 36) | `results\rt_v3_touchkeys_s1`, `rt_v41_touchkeys_s1` |
| 3b | Same: channel value changed / curves created / keys added / existing key value changed | 6.28 / 226 / 230 / 7.18 | 0 / 0 / 0 / 0 | same |
| 3c | Quaternion, touch between keys: Bezier / linear | 502.9 / 409.4 mm | 0.000 / 0.000 | same |
| 3d | Euler, axis-angle at key or between, Bezier / linear | 2227 / 2227 (Euler); 2163 / 2166 (axis-angle, at key) | 0.000 | same |
| 3e | Constant interpolation, all three modes | 0.007 mm | 0.000 | same |
| 3f | 50 touches through the remembered pose, after 50, worst of 5 starts | 2222 mm (axis-angle) | 0.000 | `results\rt_v3_repeat_s1`, `rt_v41_repeat_s1` |
| 3g | Kit start group `keyed_past180` (92 starts, all quaternion), frames 1 to 21: worst mesh change | 2650.9 mm (4 starts over 1 mm: the body control, both directions, both axes) | 0.000 | `results\rt_v3p_touch_s1`, `kits\v4_1_spine1\results\touch_rig_touch.json` |
| 3h | Same, tester's map | 2309.4 mm (4 starts) | 0.000 | `rt_v3p_touch_t`, `kits\v4_1_tester` |
| 3i | Real hand drag at a key or between keys: largest turn of a written control between neighbouring frames (before the drag: 20.5 deg Euler / axis-angle, 64.9 deg quaternion) | Euler 143.8, axis-angle 176.7, quaternion 64.9 deg | Euler 20.6, axis-angle 24.7, quaternion 65.1 deg | `results\rt_v3_dragkeys_s1`, `rt_v41_dragkeys_s1` |
| 3j | Real drag at frame 11, arm keyed 160 to 240 deg (quaternion, Euler, axis-angle): mesh at other frames, arm turn change at other frames | 1449 / 1449 / 1418 mm; 172 deg | 236 / 236 / 236 mm (the drag's own effect, baseline 104.5 plus 23 mm miss); 0.0 deg | `results\keys_v3_spine1`, `keys_v41_spine1` |
| 3k | Real drag, body control spun 0 to 400 deg: legs at other frames (quaternion / Euler / axis-angle) | 1883 / 2055 / 2055 mm | 1271 / 1.6 / 1.6 mm | same |
| 3l | Real drag, body control keyed 0 to 60 deg: legs at other frames | 114.2 mm | 0.4 mm | same |
| 4 | Scaled written controls (19, scale 1.15, body 1.10), `live_lengths` off: pins hips drag / chest drag; hand miss max; foot miss max | 26.2 / 19.1 mm; 12.0; 16.8 | 26.2 / 19.1; 12.0; 16.8 (unchanged) | `cases_*_spine1` group `scale` |
| 4b | Same, `live_lengths` on | not applicable (v3 has no such switch) | pins 0.0 / 0.0; hand miss 0.03; foot miss 0.54 | `results\cases_v41_spine1_live` |
| 4c | Kit start `scale_length` (thigh or shin scaled 1.08 along its bone, 18 starts): hips drag pins, off / on | 29.0 mm | 29.0 off, 23.9 on | `results\rt_v3p_pinned_scalelen`, `rt_v41_pinned_scalelen_off`, `_on` |
| 4d | Same starts: hand drag miss, off / on | 6.95 mm | 6.95 off, 1.00 on | same |
| 4e | Touch on scale and `scale_length` starts | 0.19 / 0.37 mm | 0.000 / 0.000, both off and on | `rt_v3p_touch_scalelen`, `rt_v41_touch_scalelen_off`, `_on` |
| 4f | Unwritten tweak-control starts (12), `live_lengths` on against off: hand drag miss | not applicable | 0.69 off, 3.61 on (worse with on); touch 0.000 both | `rt_v41_pinned_unwr_live0`, `_live1` |
| 5 | Straight-knee lock: hips drag with both knee controls turned -10 deg (4.5 deg past straight): miss | 89.1 mm | 89.1 mm (not fixed) | cases, group `knee` |
| 5b | Same, knee turned -5 / -2 / 0 / +5 / +10 deg | 1.47 / 1.38 / 1.33 / 1.19 / 1.07 | identical | same |
| 6 | Foot pitched 32.6 deg (a foot tweak control moved up 0.05 H) or the foot control turned -33 deg: hips drag miss, pins | 56.8 mm, 0.27 | 56.8 mm, 0.27 (not fixed) | cases, groups `feet`, `pitch` |
| 7 | Pinned feet in real drags, kit starts, hand drags within the puppet's limits (124 starts) | pins 0.15 mm, miss up to 40.0 | pins 0.14, miss up to 6.95 | `rt_v3p_pinned_s1`, `kits\v4_1_spine1\results\pinned_rig_pinned.json` |
| 7b | Hand drags beyond the limits (123 starts) | pins 0.31, miss 173.5 | pins 0.31, miss 173.5 | same |
| 7c | Hips drags within / beyond limits | pins 29.0 / 126.6, miss 83.9 / 88.8 | pins 29.0 / 126.6, miss 83.9 / 88.8 | same |
| 8 | FK fit (15 poses, joint max / angle max / worst) | 0.015 mm / 12.2 deg / spine1 twist | 0.017 mm / 12.2 deg / spine1 twist | `kits\v3_spine1\results\t1_t2_fit_shift_mesh.json`, `kits\v4_1_spine1\...` |
| 8b | Skinned mesh, puppet against rig (max / p95) | 36.5 / 8.6 mm | 36.5 / 8.6 mm | same |
| 9 | Foot hold slip, FK (foot / toe) | 18.99 / 18.00 mm | 18.99 / 18.00 mm | `t4_foot_hold.json` in both kits |
| 10 | Hips drag from keyed-200-deg body control (kit group `keyed_past180`) | pins 126.6, miss 88.8 | pins 126.6, miss 88.8 (limit clamp, not fixed) | pinned files above |
| 11 | IK-state touch and pinned feet | not tested | not tested | see "Not tested" |

## Real drags from the same starts (task D)

From each start of the groups loc, bodyturn, scale, knee, feet, pitch (`scripts\cases.py`), a touch and four real drags (20 moves each). Worst over all starts of a group, best map. First number = target miss in mm, second = how far pinned feet move in mm. v3 and v4.1 are equal unless two numbers are given.

| Group (n) | Hand | Hips | Chest | Foot |
|---|---|---|---|---|
| rest (1) | 0.03 / 0.01 | 1.33 / 0.00 | 9.12 / 0.00 | 0.59 / 0.02 |
| loc, 30 mm (32) | v3 30.0 / 0.00; v4.1 4.3 / 0.01 | 1.33 / 0.00 | 9.12 / 0.00 | 0.59 / 0.02 |
| bodyturn (8) | 1.29 / 0.01 | 5.50 / 0.02 | 89.5 / 0.23 | 0.80 / 0.01 |
| scale, off (19) | 12.0 / 0.04 | 1.33 / 26.2 | 9.12 / 19.1 | 16.8 / 1.32 |
| scale, `live_lengths` on (19) | 0.03 / 0.01 | 1.33 / 0.00 | 9.12 / 0.00 | 0.59 / 0.02 |
| knee (6) | 0.04 / 0.01 | 89.1 / 0.12 | 34.4 / 3.32 | 16.1 / 1.19 |
| feet (4) | 0.03 / 0.01 | 56.8 / 0.27 | 20.1 / 0.08 | 0.59 / 0.02 |
| pitch (4) | 0.03 / 0.01 | 56.8 / 0.27 | 20.1 / 0.08 | 0.59 / 0.02 |

Files: `results\cases_v3_spine1`, `cases_v41_spine1`, `cases_v41_spine1_live`; tester's map in `cases_v3_tester`, `cases_v41_tester`. The chest drag misses 9.1 mm even at rest (cause not isolated).

Time per step (move = solve, write = write step including the dependency update), median over 20 moves, three alternating runs each, nothing else of mine running (other people's work was on the machine), best map, from rest. `results\TIMING.json`, files `results\timing_*`.

| Role | v3 total step (3 runs) | v4.1 total step (3 runs) |
|---|---|---|
| hand | 15.5, 10.2, 10.3 ms | 12.3, 10.6, 10.6 ms |
| hips | 14.4, 10.8, 11.1 ms | 11.7, 11.6, 12.0 ms |
| chest | 15.9, 12.2, 13.8 ms | 12.2, 12.1, 12.6 ms |
| foot | 17.2, 13.4, 15.5 ms | 13.6, 13.7, 13.6 ms |

Of that, solve is 3.8 to 8.5 ms and write plus update is 5.7 to 10.7 ms. The first run of each version is slower (cold). The two versions are within the spread of the runs. The rule "write only what changed" does not change the step time in a real drag, because a drag changes the controls anyway. The kit's own quality step gave a median of 5.94 ms (v3) and 6.16 ms (v4.1) (`quality_q.json`, both kits). One step costs 10 to 17 ms here; a 60 Hz frame is 16.7 ms.

## Kit-level check (task A)

`check_map.json` in each kit:

| Map | problems | rest vs deform | FK fit worst joint | hinge axis angles |
|---|---|---|---|---|
| best (`spine1`) | none | 0.005 mm | 0.016 mm | elbows 0.0, knees 0.36, toes 0.0 deg; no fixed joint has a control |
| tester | 2 (hips control 35.9 mm off; fit reach 16.5 mm) | 0.005 mm | 16.5 mm | same |
| best plus `read: cont_spine.002` | none | 0.005 mm | 0.016 mm | same (`results\chk_read\check_map.json`) |

The `read` trial for spine1: it made the FK fit angle worse, 12.2 deg to 16.75 deg max over the 15 fit poses (twist 5.98, swing 15.65 at spine1), joints unchanged at 0.017 mm, skinned mesh unchanged 36.5 / 8.6 mm (`results\fit_read\t1_t2_fit_shift_mesh.json`). Quick starts: touch 0.000 and hand-drag miss within limits 0.69 mm with both, over all 17 quick starts the worst hand drag miss is 15.9 mm (read) against 15.3 mm (plain). So I did not keep it. Other read bones were not tried. The spine1 twist (12.2 deg) stays an open rig fact (spine1's twist follows the pelvis control through `cont_spine.002`).

Whole-kit results of v4.1 on the best map (`kits\v4_1_spine1\results`): touch 247 starts, worst mesh 0.000, rig 0.000, control move 0.000 mm, turn 0.000 deg (148 starts where the old absolute write would lose more than 1 mm, worst 1762 mm). Memory: 1 of 9 edits still used the remembered pose (the moved unwritten body control; worst rig move 0.000 mm). Keep over keys made with the rig's controls: 15 of 23 controls changed; pinned limb joints at frames 11 / 5 / 16: 1.24 / 3.24 / 4.60 mm (v3: 1.24 / 4.03 / 7.76). Stretch test: not run (no IK in the map). Drift 200 cycles, rig drift (hand / foot): 64.0 / 16.1 mm remembered, 58.0 / 16.1 mm re-read (v3: 64.0 / 16.1; 58.0 / 16.1). The tester map's kit: touch 240 starts, 0.000; pinned hand within limits miss up to 23.7 mm.

## What is fixed on this rig (measured, same starts)

- Control location zeroed (touch after 30, 40, 50 mm): 52.7 mm down to 0.000 mm. A hand drag after a moved right shoulder: 30.0 mm to 2.2 or 4.3 mm miss.
- Body control reset by a touch (30, 45, 90 deg): body control moved up to 353.7 mm and turned 90 deg in v3, now 0.0. With the tester's map the mesh error of 25.6 to 204.8 mm is gone too.
- Keys past 180 deg, touch: 15 of 36 cases over 1 mm (up to 2227 mm) now 0 of 36, in Euler, quaternion and axis-angle, Bezier and linear, at keys and between keys, also after 50 repeated touches. A touch creates no curve and no key now (226 new curves and 230 keys in v3). Body-control quaternion keys at 200 deg in the kit's `keyed_past180` starts: 2650.9 mm to 0.000.
- Real drags on keyed controls: arm spin 160 to 240 deg: 172 deg of spin at other frames to 0.0; body control keyed 0 to 60 deg: legs 114.2 mm to 0.4 mm; Euler and axis-angle body spin: 2055 mm to 1.6 mm; between-frame control turn after a drag: Euler 143.8 to 20.6 deg, axis-angle 176.7 to 24.7 deg.
- Scaled controls: the touch is clean in v3 already (0.19 to 0.37 mm) and stays clean. A drag from a scaled start is not fixed with `live_lengths` off (see below).

## What is not fixed on this rig

- Straight-knee lock: hips drag 89.1 mm short with both knees turned -10 deg, 56.8 mm short with a foot pitched 32.6 deg. Identical in v3 and v4.1.
- Scale with `live_lengths` off: pinned feet move up to 26.2 mm (hips drag) and 19.1 mm (chest drag), the foot target misses 16.8 mm, a hand target 12.0 mm after a scaled shoulder. Unchanged.
- Thigh scaled 1.08 along its bone, hips drag: pinned feet move 29.0 mm; with `live_lengths` on 23.9 mm (only partly fixed).
- Hips drag from the body control keyed at 200 deg (clamped read): pinned feet move 126.6 mm, target misses 88.8 mm; hand drag from the same starts misses 173.5 mm. Same in v3 and v4.1.
- Body control spun 0 to 400 deg in quaternion keys, real drag at frame 11: other frames still change (mesh 1359 mm, legs 1271 mm, v3 2083 / 1883). Cause measured in `results\diag_bodyspin_v41`: the curve's own value at frame 11 has length 0.174, below the 0.2 floor of the 4.1 rule, so a unit-length key is written and the curve between the keys changes. Spins to 300, 200, 100 deg (curve length 0.26, 0.64, 0.91) leave other frames at the baseline (104.5 mm, the drag's own effect). This is a limit of the 4.1 rule on quaternion curves with a very short length, not tested on other rigs.
- The spine1 twist (12.2 deg, FK fit angle) and the eye error (mesh 36.5 mm) remain.
- Hand drag target miss within limits stays above 1 mm on some starts (up to 6.95 mm on the thigh-scale starts; 4.3 mm after a moved shoulder).

## What got worse in 4.1 on this rig (E)

Compared on identical starts (every common start of the pinned test, kit starts, and all case starts, tolerance 0.5 mm):

1. Tester map only: a hand drag after the body control is turned about Y misses a little more: 10.7 to 12.0 mm (30 deg), 20.8 to 23.7 mm (90 deg); chest drag after 90 deg Y: 7.3 to 9.2 mm (`results\rt_v3p_pinned_t`, `kits\v4_1_tester\results\pinned_rig_pinned.json`; `cases_v3_tester`, `cases_v41_tester`). On the best map: no start is worse (0 of 494 pinned rows; 0 of 74 case starts).
2. `keep` over keys made by the puppet (best map): pinned limb joints at frames 5 and 16 move 3.62 and 5.12 mm in v4.1 against 2.87 and 3.17 mm in v3 (`kits\v3_spine1`, `kits\v4_1_spine1`, `keep_rig_keep.json`). Same direction as the Rigify report's A5.2. Over keys made with the rig's controls it is better (4.03 / 7.76 mm to 3.24 / 4.60 mm). On the tester map both are better (1.93 / 2.58 to 0.09 / 0.13 mm for the puppet's keys).
3. FK fit joint error 0.015 mm to 0.017 mm (best map), 0.002 mm of noise.
4. Nothing else found worse. The `live_lengths` on switch is worse than off for starts with unwritten tweak controls moved (hand miss 0.69 to 3.61 mm); that is a trade of the switch, not a version difference.
5. Time per step: no difference beyond the spread of runs (above).

## What failed

- The kit's own `rig_tests.py touchkeys` crashes on this rig (`kitcrash_touchkeys` log): `StopIteration` in `key_start` (line 663): `next(x for x in FK_CTL if ctl_mode(x) not in ("QUATERNION", "AXIS_ANGLE"))`. Rig fact: every control the map writes is quaternion, so there is no Euler control. `dragkeys` and `repeat` use the same function and fail the same way. For the Euler column I used `scripts\patched\rig_tests.py`, which differs only in this block (the same limb control is switched to XYZ Euler in memory, as the kit already does for axis-angle). `diff` against `v4_1\code\rig_tests.py` shows only that block. The Euler cases are therefore a mode switch of a quaternion control in memory, not a control the rig stores as Euler.
- Nothing else crashed.

## What the map still cannot say

- The IK/FK switch is an add-on property group on the object, not a bone property; IK cannot be written in the map. The stored file behaves as FK without the add-on.
- Spine1's twist follows the pelvis control; there is no "twist follows the parent" kind. A `read` bone (`cont_spine.002`) did not fix it (worse, see above).
- 19 written controls have free scale; the puppet has no scale model; only `live_lengths` (on) helps and not for all starts.
- Gain 1.5 on the `hips` control, the deform tweak layer (about 46 visible controls that are not written), the eyes' aim at a world target, and the two spine chains joined at a stretch segment.
- Keys: a quaternion curve of length below 0.2 between keys (see above).

## Not tested

- IK state (touch, pinned feet, IK-state keys): the reviewer's wrapper reads and sets the add-on's property group, which exists only while the add-on is registered. The test instructions forbids running the add-on, so the wrapper was not reused and the IK-state touch and pinned-feet cases were not run. I did not set the constraint influences by script either.
- Straight-knee lock, foot pitch, scale and keys were run in the stored (FK-like) state only.
- `touchkeys`, `dragkeys`, `repeat` and `keys.py` were run on the best map only (Euler through the in-memory mode switch). The kit's `keyed_past180` starts ran on both maps.
- The 39 unwritten tweak-control starts of the review (`cont_*` moved or turned) were run only as the kit's 12 `unwritten_control` starts, not the review's 69.
- Windowed operator, undo, auto key through the operator, NLA, drivers on written channels, the other six Rig Creator bodies, fingers and face controls.
- Timing is indicative: other people's work was running on the machine.
- Only one `read` candidate (`cont_spine.002`) for spine1 was tried.

## Files

- `maps\`, `rig\` (copy), `scripts\` (`run_kits.sh`, `run_one.sh`, `run_rt.sh`, queues, `rv4.py`, `cases.py`, `keys.py`, `diag_bodyspin.py`, `analyze.py`, `summarize.py`, `patched\rig_tests.py`).
- `results\*\*.json` (one folder per run), `results\SUMMARY.json` (whole-kit numbers), `results\TABLE_NUMBERS.json` (extra runs), `results\TIMING.json`.
- `kits\<kit>\results` and `kits\<kit>\logs`: the four whole kits. `logs\`: log of every other run.
- Per-run folders named `userres_*` hold the Bforartists user-resources of each run (can be deleted).
