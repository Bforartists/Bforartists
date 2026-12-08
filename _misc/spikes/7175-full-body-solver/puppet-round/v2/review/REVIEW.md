# Review of the puppet mode test, version 2 (#7175)

8 December 2026. Independent check of `PUPPET_REPORT_V2.md` with my own scripts (`review/scripts/`). The frozen code was used only as the thing under test, from a byte copy (`review/frozen/`, all 15 sha256 lines of `FREEZE.txt` OK; the tester's `code/` folder was not touched and still checks OK). Rig: a copy of `rigify__biped_light.blend`. Headless runs: `-b --factory-startup -t 1`, own user resources under `review/tmp/`. One window run: own process, `--factory-startup --enable-event-simulate -p 100 100 1280 800 -t 1`, PID recorded (`out/w_clock.pid`), watchdog 540 s; it quit by itself after 39 s. No other process was touched. Build: Bforartists 5.3.0 on the Blender 5.4.0 Alpha core, Vulkan, RTX 4090.

Terms. **Skeleton move**: how far the puppet skeleton moves (what the tester measured). **Rig move**: how far the rig's deform bones (every head and tail) move. **Mesh move**: how far the evaluated mesh vertices move. **User-made pose**: a pose set with the rig's own controls (as an animator would), not by the solver.

## Verdict

The solver side of v2 holds: the numbers reproduce exactly (drift 12 of 12 values, IK stretch 28.3 / 2.1 mm, R3 fit, clock within 1 to 4 % on heavy meshes). The tool side does not. The tester's touch test only used poses the puppet itself had written. On poses made with the rig's own controls, a zero-length drag on any joint moves the mesh by 17 to 174 mm, and a real hand drag moves the "pinned" feet by 31 to 35 mm. Reloading the file does not change this. The cause is that every control is rewritten from the puppet pose, and the puppet cannot hold a wrist bend, twist, an off-axis knee or an IK pose. The remembered pose ignores edits it cannot see (root or object moved: the next touch moves the body back by the full amount; a turned root: 5 m). Switching IK stretch off changes the user's existing IK animation by up to 116 mm. The return magnet is a cache of stored poses, not a fix for drift. As frozen, v2 is **not fit** to be run on the other four engines: the touch test would pass on every engine while the tool damages user poses. Two small code fixes (F1, F2, applied in `review/code_fixed/`) remove the touch and memory defects in my tests: 0.00 mm, pins held within 0.44 mm, and drift unchanged. With those fixes and the test instructions changes below, it is fit for the engine runs.

## What holds

| claim | tester | mine | how |
|---|---|---|---|
| zero-length drag, puppet skeleton | 0.00 mm | 0.000 mm on all 18 of my starts (also after save and reload) | `t_touch.py` |
| no bone or joint names in the code | yes | yes: grep of `puppet.py`, `solver/`, `drag_op.py`, `check_map.py` finds none | grep |
| R3 writer, fit after updates | 4.30 / 28.29 / 0.04 mm (synthetic) | 0.00 to 0.06 mm, all settled in 2 to 6 updates, on the rig's real switches: `IK_parent` 0 to 6, `pole_parent` 0 to 6, `FK_limb_follow` 1, `neck_follow`, `head_follow`, `torso_parent` 0, FK and IK (stretch off to isolate the writer) | `t_writer.py` |
| writer with a turned or moved root (fresh read) | | 0.0 mm touch, 0.0 to 1.8 mm on a 100 mm hand drag (root turned 5, 30, 90 deg) | `t_rootturn.py` |
| R4 IK fit error, max over 15 drags | 28.3 as found, 2.12 off | 28.29 as found, 2.11 off | `t_stretch.py` |
| drift, default, 200 cycles, puppet only | see report tables | identical to 0.1 mm in all 12 cases (rest: hand 271.8, hips 29.9, foot 128.6, chest 32.9; crouch:0.4: 8.7 / 0.4 / 16.1 / 8.1; reach+crouch: 750.3 / 0.7 / 18.8 / 8.1) | `t_drift.py repro`, own loop |
| drift through the rig, remembered pose | hand 8.7, foot 16.1 | 8.7, 16.1 | `t_fixed.py` |
| 52 mm knee jump | 52.17 mm | 52.2 mm | `t_reach2.py` |
| clock method (handler start to first draw callback) | | sound; heavy meshes reproduce (table below) | `w_clock.py` |
| skeleton-only drawing is flat with mesh size | 14 to 16 ms | 21.0 / 20.9 / 21.1 ms at 666 / 170k / 680k vertices | `w_clock.py` |
| report numbers come from the final batch | yes | yes: R3, fit and hold numbers exist only in the final files; `press_e` drift is identical in both batches (the preset did not change, only the default `full` did) | file comparison |

## What changes (my number against the tester's)

### 1. R1 / R2: zero-length drag measured on the rig, user-made poses

Frozen code, write mode `keep`. Each start: a zero-length drag on 8 joints (hips, spine2, head, uarm_L, hand_R, shin_L, foot_L, thigh_R); the result is the same for every joint because every control is rewritten.

| start (made with the rig's controls) | skeleton | rig move | mesh move |
|---|---|---|---|
| rest FK, rest IK, straight arm, elbow only 30 / 70 deg, head turn 30 deg | 0.000 | 0.00 | 0.00 |
| thigh 30 + knee 50 deg (FK) | 0.000 | 43.6 | 45.2 |
| wrist 30 deg only (FK) | 0.000 | 44.0 | 104.0 |
| asymmetric FK pose (spine, neck, both arms, both legs) | 0.000 | 75.6 | 103.2 |
| same + wrists | 0.000 | 96.5 | 173.7 |
| near the limits | 0.000 | 68.7 | 70.6 |
| spine and head beyond the box limits | 0.000 | 0.00 | 17.4 (twist about the bone) |
| IK hand control moved 100 mm | 0.000 | 14.6 | 29.8 |
| IK foot control raised 80 mm | 0.000 | 35.2 | 37.6 |
| IK user pose | 0.000 | 69.0 | 170.1 |
| keyed animation, frame 11 between keys at 1 and 21 | 0.000 | 55.8 | 57.4 |
| the same after save and reload | 0.000 | 55.8 | 57.4 |
| tester: posed starts made by the solver | 0.00 | | |

Causes (per joint, `t_touch_diag.py`): the hand is a `fixed` joint, so any wrist pose is dropped (30 deg wrist: 30.0 deg lost). The knee hinge axis comes from the rest chain normal and is 5.68 deg off Rigify's own knee axis (50 deg knee: 4.8 deg lost, foot 31 mm off). The first DEF segment of the upper arm and thigh carries no twist, so a raised arm reads as an off-axis elbow (14.2 deg lost). Box limits clamp. In IK, the hand orientation is independent of the forearm and the pole is re-placed.

Map-only fixes (hand as ball joint, explicit knee axis, ORG bones; `code_fixed/maps/*__fix_all.json`) reduce but do not remove it: asymmetric FK 103.2 to 19.2 mm mesh, keyed 57.4 to 9.7 mm, IK user pose 170.1 to 45.8 mm, IK foot raised 37.6 to 26.3 mm.

**Real drags from user poses** (`t_fixed.py`, frozen code): a 100 mm hand drag or a 89 mm hips drag moves the pinned feet on the rig by 30.9 mm (asymmetric FK), 32.3 mm (IK user pose), 34.8 mm (keyed). From rest: 0.00 to 0.09 mm.

### 2. R4: switching stretch off is not neutral

An animation keyed with Rigify's own IK controls (crouch with a foot lifted, a reach, a lunge; 30 frames). `stretch_off()` as the map says it: joints change by up to **115.9 mm**, mesh 117.5 mm, 29 of 30 frames by more than 1 mm. The operator never calls `stretch_off()`, so in the tool the IK result is the 28 mm one. "About 2 mm with stretch off" is only true if the tool changes the user's rig settings.

### 3. R5: skinned preview, my own skinning, my own drags

7 drags not in the tester's set (hand sideways, hand up, hand across the body, foot sideways, hips sideways, head forward, chest back).

| | tester max (p95) | mine max | mine p95 range |
|---|---|---|---|
| FK | 14.8 (5.6) | 27.0 (hand across the body) | 0.6 to 5.5 |
| IK as found | 33.2 | 32.8 | 11.5 to 15.8 |
| IK stretch off | 14.8 | 27.0 | 1.9 to 12.5 |

No vertex weight was on unmapped deform bones.

### 4. R6: clock, light and heavy, window, `-t 1`

My harness: a timer does one move (solve; in (a) also write and one update), tags the views, and the first `POST_PIXEL` callback after the move closes the clock. 35 moves per row after 5 warm-up moves. Second clock: the same move followed by a synchronous redraw with buffer swap (`wm.redraw_timer DRAW_WIN_SWAP`).

| row | tester median / p95 ms | mine median / p95 ms | mine with synchronous swap |
|---|---|---|---|
| light (a) FK | 16.8 / 21.0 | 24.1 / 25.3 | 27.6 / 29.0 |
| light (b) skeleton | 13.7 / 17.5 | 21.0 / 21.6 | 26.0 / 36.8 |
| 170k (a) | 55.3 / 58.1 | 54.6 / 65.9 | 58.0 / 65.7 |
| 170k (b) | 15.6 / 18.6 | 20.9 / 22.1 | 23.2 / 24.5 |
| 680k (a) | 132.2 / 142.7 | 127.8 / 136.9 | 136.3 / 143.2 |
| 680k (b) | 15.6 / 18.8 | 21.1 / 22.0 | 23.7 / 25.1 |

My light rows are higher because my drag path costs more solver time (handler 17 to 20 ms against 10.8 to 13.4 ms). The heavy (a) rows agree within 1 to 4 %. The draw-callback clock misses 3 to 9 ms that a synchronous swap shows. It is a fair CPU clock, not input-to-screen. Skeleton-only (b) is flat because nothing is evaluated. It leaves out the mesh, the rig's own behaviour (IK stretch 28 mm, constraints, limits, the lag of 18 to 32 mm per move) and the whole fit, which moves to the release.

### 5. R7: `keep` mode on existing keys (headless)

Hand drag at frame 11 between keys at 1 and 21, auto-key as the operator does it.

| keys made by | controls written / changed | leg joints at frame 11 (feet pinned, pelvis held) | frame 5 | frame 16 |
|---|---|---|---|---|
| the rig's own controls | 23 / 20 | 50.2 mm | 32.3 mm | 45.2 mm |
| the puppet | 23 / 18 | 1.0 mm | 2.3 mm | 2.8 mm |

"Nothing changes but the controls and their keys" is true for properties. But "the controls" includes every control of the body, and on user keys it changes the legs at the drag frame and at other frames. Undo steps and selection in the window: not checked.

### 6. Return magnet

Posed start `crouch:0.4`, default formulation (`t_drift.py magnet`).

| test | result |
|---|---|
| 0.0 mm after exact returns | the returned pose is **bit for bit the stored start pose**; the solver's own answer on that leg is 0.1 mm away. The 0.0 is the cache, not the solve. |
| back target 3 / 10 / 15 mm beside the stored place | the hand stops 3.0 / 8.8 / 8.7 mm short of the cursor (dead zone); pins held (0.000 mm) |
| back target 20 mm beside | 52.5 mm from the start after 200 cycles |
| back target 30 mm beside (magnet not engaged) | 103.1 mm from the start (30 mm of it on purpose) against 8.7 mm for the exact return: drift depends on the path, and the report's 8.7 mm is for one path |
| tour, trail of 24 (as frozen) | hand 2.2, chest 5.4 mm after 100 returns; first return off the start at return 27 / 28 = the start place evicted from the trail |
| tour, unlimited trail | 0.00 mm (cache again) |
| engaging over 200 moves onto a stored place | largest step 1.2 mm (hand), 1.1 mm (chest); no jump in my case; pins 0.14 mm |
| the tester's tour (press_e, magnet) | hand 7.5 mm; mine 2.2 mm with the same seed. The tester's loop starts the next drag from the blended pose rather than the committed one, which clears the trail. |

### 7. Remembered pose after edits the state check cannot see

Drag, then edit, then a zero-length drag through the memory path (`t_keep.py`, `t_fixed.py`).

| edit | frozen: remembered pose used / rig move | with F2 |
|---|---|---|
| none | yes / 0.0 mm | yes / 0.0 mm |
| `root` control moved 200 mm | yes / **200.0 mm** | no / 0.0 mm |
| armature object moved 300 mm | yes / **300.0 mm** | no / 0.0 mm |
| `root` turned 30 deg | yes / **4 987 mm** | (covered by the same key) |
| `head_follow` 0 to 1 | yes / 0.0 mm (1.8 mm mesh) | |

### 8. Unreachable targets and the knee jump

The 52.2 mm knee step reproduces, but it is at **move 0 of the second drag**: the back drag starts with the target the first drag did not reach (30 mm from the knee). The tool sets the first target at the joint, so it would not do this. The report's reason ("when the target becomes unreachable") is wrong. Out-only, the knee drag has a largest step of 6.1 mm and misses by 30.0 mm.

Real jumps inside one drag (200 moves, `t_reach*.py`):

| drag | default: largest step / miss at end | pelvis free (`root_w` 0) | pelvis released beyond reach (fade 0.95 to 1.05) | 5 or 20 sub-steps, 60 iterations |
|---|---|---|---|---|
| hand forward 0.5 of height | **76.4** / 37.5 mm | 7.2 / 0.3 | 36.8 / 9.8 | 76.5 (no change) |
| hand up 0.35 of height | **141.2** / 157.2 mm | | 73.2 / 129.3 | 151.7 to 180.2 (no change) |
| knee 0.5 (out only) | 6.1 / 30.0 | 5.3 / 0.4 | | |

Freeing the pelvis removes the jumps but raises drift (crouch start, 200 cycles: hand 8.7 to 74.9 mm, foot 16.1 to 217.7 mm). Sub-steps do not help, so the jumps are breaks in the solution itself, not step size. The rule that is needed has two parts. (1) An explicit body-follow rule: hold the pelvis position while the target is reachable and release it with a fade beyond reach (this keeps the drift results). (2) A continuity guard: when the skeleton step exceeds a multiple of the cursor step, keep the previous solution of the redundant joints and project the target onto what the limb can reach. Neither part is built or tested here beyond the rows above.

### 9. What is still hard-coded for a two-armed, two-legged body

- One root, at index 0, is the pelvis: the pelvis rules and the root position hold use index 0. `SkelGen` computes depth through `parent[-1]` and breaks with more than one root.
- A limb is root, middle, end (`joints[:3]`) with one pole. The pole is placed from its rest offset in the limb's bend frame, and the swivel and reach rules use the same first three joints. An IK chain of three segments (hind legs) can only be written in FK.
- Hinge axes: `chain_normal` (its fallback for a straight rest limb uses the forward direction), `bone_x`, or a vector. `bone_x` is built from the lateral direction, not from the bone's roll, although the guide says "the bone's own x axis". There is no option to take the axis from the control or deform bone.
- The `fixed` kind drops any user rotation on read.
- Size normalisation defaults to 1.75 m with an accepted range of 1.0 to 2.6 m. A dog is rescaled, so its mm numbers are in scaled units.
- The test code is biped-specific: `drift_job` roles hand, hips, foot and chest with fixed directions (hand forward 0.06 of height, hips down 0.04, chest forward and down, foot forward and up); the scenario names; the roles table.

Judgement: a map for another engine's biped can be written without code changes when the engine has one control per joint (ARP, CloudRig, the Mixamo control rig as far as their notes go). A quadruped map can be written for FK only and was not run. The test code would need new roles and drags.

### 10. Record keeping

The report says every result was produced after the last edit of the file that made it. By file times this is not so for `run_headless.py`: modified at 11:35:35, while touch (11:27), quality (11:29), drift (11:29 to 11:30), tour (11:31), check, R3, round trip and hold (11:31) and the rig drift (11:32 to 11:35:07) were written earlier. `solve_gen.py` has a time of 11:41:40, after every result. Its content equals the copy taken at 11:39:53. My exact reproductions show no numeric effect, but the sentence in the report is wrong.

### 11. `TEST_INSTRUCTIONS.md` and `MAP_GUIDE.md`: what is missing or biases the engine runs

1. The touch test (rows 12 and 16) starts only from poses the solver wrote, so it reports 0.00 on any engine. It must also start from poses made with the engine's own controls (wrist, forearm twist, a knee bent with the FK control, IK targets moved and turned, keyed mid-curve), and measure the rig and mesh, not the skeleton.
2. The worked Rigify map teaches `fixed` hands and `chain_normal` knees. Testers will copy both, and "do not tune the map" discourages fixing them. The guide must say: hands and feet are ball joints, and the hinge axis must be checked against the FK control's own bend axis (`check` should report the angle; Rigify: 5.7 deg).
3. `bone_x` is described wrongly (see 9).
4. The `ik_stretch` step lets testers report the "stretch off" number as if usable. Add: measure what switching off does to an existing IK animation, and report the as-found number as the tool's number.
5. Nothing tests controls the map does not write (root or trajectory controls such as ARP's `c_traj`, follow sliders, parent switches). Add the memory edit test and the real parent switch test (`IK_parent` and similar) with per-move lag.
6. Drift and magnet rows invite "0.0 with the magnet" as a result. The test instructions should say the magnet returns stored poses, and ask for an off-path return (back target 30 mm beside) and the trail eviction count.
7. The "Rigify value" column next to every row pushes testers to explain differences away. Keep it, but ask for the rig-level touch, the stretch change and the memory edit first.
8. The writer converts quaternions to Euler without `compatible` (`_set_basis`). Engines with Euler controls (ARP uses Euler on many) may key 180 deg flips between keys. Ask testers to check the keyed curves. Not checked here.
9. Engine-specific facts the test instructions should ask for: shared or double controls (ARP spine), controls with gains or limits, locked channels, scale on controls, and child-of setups in the Mixamo control rig with their real targets.

## New defects (not in the report)

| # | defect | number | fix |
|---|---|---|---|
| D1 | every control is rewritten from the puppet pose; what the puppet cannot hold is lost on any touch or drag | 17 to 174 mm mesh on a zero-length drag from user poses; pinned feet 31 to 35 mm on a real drag | F1 (below) |
| D2 | the remembered pose ignores the root control, the object transform and any other unwritten change | 200, 300 and 4 987 mm | F2 (below) |
| D3 | the puppet knee axis differs from the rig's knee axis | 5.7 deg on Rigify | map: explicit axis; code option "axis from control" |
| D4 | `fixed` hand: wrist poses dropped | 104 mm mesh for 30 deg | map: hand as ball joint |
| D5 | switching IK stretch off changes existing animation | 116 mm | never switch it off in the tool; report as found |
| D6 | the magnet's 0.0 is a pose cache; the trail of 24 evicts the start place | 0.0 bit for bit; residual from return 27 | keep it off; if kept, say it is a cache and drop the cap or pin the press place |
| D7 | real jumps for targets beyond reach (hand) | 76 and 141 mm in one move | body-follow rule with fade plus a continuity guard |
| D8 | the knee jump explanation is a test artefact | 52 mm at move 0 of a new drag | correct the report |
| D9 | the report's freeze-time claim is wrong for `run_headless.py` | file times | correct the sentence |

## Fixes applied to a copy (`review/code_fixed/`, hashes in `FIX_HASHES.txt`)

- **F1, relative write** (`puppet.py`: `Rig.capture_base`, `Rig.clear_base`, `Rig.write`, `DragSession.press` / `release`; `drag_op.py` cancel). At press the evaluated matrix of every control is stored, except controls of a limb whose mode the tool flips. While dragging, a control gets its press matrix composed with the puppet's change of its joint. IK targets and poles move by the change of their joint or pole point, and the body control by the change of its anchor. With no session (the tester's `fit` tests) the old absolute write is used, so the tester's tests behave as before.
- **F2, state key** (`puppet.py`: `Rig.state_key`): the rig's evaluated puppet joints and the object matrix are added to the key.

| test | frozen | code_fixed |
|---|---|---|
| zero-length drag, 18 starts (rig and mesh) | 0 to 174 mm | **0.00 mm on all 18** (original map and fixed map) |
| real hand / hips drag from user poses: pinned feet on the rig | 30.9 to 34.8 mm | 0.04 to 0.44 mm |
| the same: dragged joint misses its target | 0.1 to 32.8 mm | 0.1 to 4.1 mm |
| real drags from rest | 0.0 to 1.3 mm miss, feet 0.00 to 0.09 | identical |
| memory after root / object moved | 200 / 300 mm | 0.0 / 0.0 mm (pose re-read) |
| drift through the rig, 200 cycles (hand / foot) | 8.7 / 16.1 | 8.6 / 16.1 |

Changed hashes: `puppet.py` 8bf75e5b1f11d10d714f9316a205e72bab065acb220c4d7fbc35fd4d0e39697c, `drag_op.py` a9f877ddc561c6574fde5be05e4858f8152445ecffe6b99fea68a3e855fcc3e0 (also in `FIX_HASHES.txt`). Every other file keeps its `FREEZE.txt` hash.

## Fit for the four engine runs?

Not as frozen. Fit after:
1. F1 and F2 (applied in `code_fixed/`; a new freeze is needed).
2. A rig-level touch test from user-made poses added to the test instructions (my `t_touch.py` is Rigify-specific; a map-driven version should turn each FK control and move each IK target).
3. Guide fixes: hands and feet as ball joints, a hinge axis check against the control's own axis, the correct `bone_x` text.
4. Test instructions: report IK as found as the tool's number, measure what stretch off does to an existing animation, the magnet reported as a cache, the memory edit test.

The unreachable-target rule (D7) is open; it should be reported per engine, not blocked on.

## Not checked

- Undo steps per drag, selection and the `fk` / `ik` write modes in the window (the operator was not run in a window). The `keep` check was headless.
- The fixed code in a window, and F1 with limbs whose mode the tool flips (absolute path kept; not measured).
- Other formulations' drift (only `press_e` reproduced); the quality table; the hold-over-time table; the IK through-the-rig drift.
- Window with default threads; GPU time; real mouse input; the magnet in a window.
- Euler flips in keys; NLA; interpolation other than Bezier.
- Any other engine, quadruped maps, production meshes.

## Files

- `review/scripts/`: `rvc.py` (helpers), `t_touch.py`, `t_touch_diag.py`, `make_maps.py`, `t_writer.py`, `t_stretch.py`, `t_skin.py`, `t_drift.py`, `t_keep.py`, `t_rootturn.py`, `t_reach.py`, `t_reach2.py`, `t_reach3.py`, `t_reach4.py`, `t_fixed.py`, `w_clock.py`, `w_launch.ps1`, `run.sh`.
- `review/out/`: logs and JSON for every script (`touch_live*.json`, `touch_reload.json`, `touch_diag.json`, `writer_r3_real.json`, `stretch_r4.json`, `skin_r5.json`, `drift_repro.json`, `magnet.json`, `keep_memory.json`, `root_turn.json`, `reach*.json`, `fixed_checks_*.json`, `w_clock.json`, `w_clock.log`, `w_clock.pid`).
- `review/code_fixed/` (F1, F2, map variants, `FIX_HASHES.txt`); `review/frozen/` (byte copy under test).
