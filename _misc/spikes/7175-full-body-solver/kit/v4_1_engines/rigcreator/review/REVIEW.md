# Review of puppet kit 4.1 on the Rig Creator light biped (962 bones)

8 December 2026. Independent check of the 4.1 engine run on this rig (`ENGINE_PUPPET_V4_1.md`, its maps, scripts and results). I did not reuse the tester's test code or start poses. I wrote my own scripts (`scripts/`), imported the frozen kits as the thing under test, and built my own starts with the rig's own controls. The tester's result files were read only to check hashes and which control a test used.

How it was run:
- Kits: byte copies of the frozen 4.1 kit (`frozen/v41/`, 23 of 23 `FREEZE.txt` lines OK) and the frozen v3 kit (`frozen/v3/`, 20 of 20 OK). The source kit folders were checked again at the end: 23 of 23 and 20 of 20 OK. One patched copy for the cause test (`patch/v41_nofloor/`, one line, marked `REVIEW PATCH`).
- Rig: byte copy of the split file (`rig/`, sha256 `410b9cf0...`, same as the source). Never saved. The Rig Creator add-on was never loaded or run. Tested in the state the file stores (FK-like).
- Maps: byte copies of the tester's two maps (`rig/map_spine1.json` = "best map", sha256 `c8c47dff...`; `rig/map_tester.json`, `b26759e5...`; both equal to the v3 review's maps). Test-only variants: `map_hipsgain.json`, `map_hipsgain15.json` (hips joint written by the `hips` control), `map_hipsbox.json` (hips limit box opened to 3.3 rad).
- Headless only: `-b --factory-startup -t 1`, own user resources and temp inside `tmp/`, no autoexec. One other Bforartists process (not mine) was open the whole time; it was not touched.
- A drag is done as the operator does it: press (pose read from the rig), moves with a write after each (20 moves for full drags, 1 move for small ones), release (fit), and on keyed starts the key step (the session's controls keyed at the frame, as auto key does).
- Drag sizes: hand 107 mm forward, hips 89 mm down, chest 89 mm forward and 36 mm down, foot 107 mm forward and 36 mm up (the kit's sizes); hand drags of 1 mm, 0.1 mm and 0 mm (a touch).
- Units: mm on the evaluated mesh (largest vertex move) or on the puppet joints read from the rig, degrees for turns. Character height 1788 mm. "Miss" = distance of the dragged joint from where it should end: its own position on the rig at press plus the drag. "Pins" = largest move of the pinned feet.
- Keyed starts: every written control keyed at frames 1 and 21; then the animated keys. Drags at a key and between keys. After a drag, every frame 1 to 21 is compared two ways: (a) with the same frame before the drag (the drag's own effect plus any damage), and (b) with a careful hand key of the same pose: the same controls keyed at the same frame with the tool's rotations, but each written continuous with the curve (quaternion with the sign and the length the curve had at that frame, Euler turns nearest the curve, axis-angle angle nearest the curve). (b) is zero at the drag frame by construction (checked: at most 0.012 mm), so any difference at other frames is damage caused by how the tool writes the values. That a quaternion rotation applied by hand keeps the stored length is quaternion algebra; whether Blender's own rotate tool does exactly that was not checked.
- Rows: 862 drag pairs (v3 and 4.1 from the same start) on the best map, 855 on the tester's map, 450 more with `live_lengths` on, 64 x 3 extra keyed rows, 54 x 3 spin rows, 370 on the hips-gain map.

Body control axes on this rig: `Root_hip` local Y is world up (a turn), X tilts forward and back, Z is the forward axis (a roll).

## Verdict

The three write defects 4.1 set out to fix are fixed for real drags, not only for touches, with one exception. On 1717 own drag pairs on two maps, 4.1 never moved a written control's location, never turned the body control, never changed a channel of the 46 unwritten controls, and a touch changed nothing and made no key. Keyed animation survives drags of every size (107 mm, 1 mm, 0.1 mm) in quaternion, Euler and axis-angle, at keys and between keys, Bezier, linear and constant, with negative-w keys and with un-normalised keys: every frame within 0.026 mm of a careful hand key.

The exception is real and its cause is the one the tester named. A written quaternion control whose curve value at the drag frame is shorter than 0.2 gets a unit-length key, and the curve on both sides changes by 1.1 to 1.5 m. This needs two neighbouring keys more than 314 degrees apart (and less than 406), and a drag near the middle frame between them. A patched copy with the floor lowered to 1e-6 is clean on every such row. It is rare in finished animation, but a full turn blocked with two keys is enough.

Clean starts give the same result in v3 and 4.1 (final mesh within 0.024 mm). Nothing is worse in 4.1 on the best map except one row whose v3 result is a different pose. 4.1 is 0.1 to 1.0 ms slower per drag step.

4.1 is not yet fit for animator use on this rig. The blockers are no longer the write defects. They are what the puppet cannot read or hold: the chest drag stops about 9 mm short every time, half of the 46 tweak controls make drags fail (feet slide up to 34 mm), scaled controls make feet slide up to 27 mm, and a body turned within about 8 degrees of 180 is read wrongly (hand drag misses up to 186 mm). Section 9.

## 1. Frozen kits and the tester's test copy

| check | result |
|---|---|
| 4.1 kit `FREEZE.txt` | 23 of 23 OK, before and after my runs |
| v3 kit `FREEZE.txt` | 20 of 20 OK, before and after |
| solver | `solve_gen.py`, `skel_gen.py` identical in both kits |
| rig copy | same sha256 as the split file and as the tester's copy |
| hashes recorded in the tester's results | puppet `e52bbbcf` (4.1) and `4c1f254e` (v3) in every file that records one; test file `b5e3ae08` (kit) or `38b86296` (patched copy); v3 kit runs `bbe5a33b`; maps `c8c47dff`, `b26759e5`, `8e38f024` (the read trial). Files of the tester's own scripts record no test hash (`out/hashscan.txt`) |
| patched `rig_tests.py` against the kit's | differs only in the marked block of `key_start`, as stated; line endings kept. But see correction 2: the control it uses is the pelvis control, not a limb control |

## 2. Verdict per claim

| # | tester's claim | verdict | why (mine) |
|---|---|---|---|
| C1 | moved control locations kept: touch 52.7 mm to 0; hand drag after a moved shoulder 30 mm to 2.2 to 4.3 mm | holds with limits | location change 0.000 mm on every 4.1 drag (v3 up to 30.0 mm); touch 0.000 mm. Hand drag after the right shoulder moved: 0.72 to 4.29 mm, and 6.32 mm when the arm is also turned (tester's map 6.18 mm) |
| C2 | body control no longer moved or turned by a touch (up to 353.7 mm and 90 deg before) | holds | body control turn 0.000 deg on all 1717 4.1 drags of every size (v3 up to 180 deg); touch mesh 0.000 mm on 191 touch rows (v3 up to 286 mm). Not part of the claim but found here: a body turned 172 to 188 deg is read wrongly (N2) |
| C3 | keys past 180 deg clean in 36 cases (Euler by switching a control in memory) | holds with limits | 4.1 against a careful hand key: at most 0.026 mm at any frame on 179 of 195 keyed rows (best map) and 181 of 195 (tester's map). The other 16 and 14 are the length-floor rows (C5). Two test faults in the claim's evidence: the kit's quaternion keys were never past 180 deg (correction 1), and the test control is the pelvis control (correction 2) |
| C4 | real drags on keyed controls hold (legs at other frames 114.2 to 0.4 mm) | holds with limits | body turned 0 to 60 deg (my start: about the up axis): legs at other frames 3.2 mm (the drag's own key) against 27.7 mm in v3; against a hand key 0.00 mm (v3 2.8 mm). Arm keyed 160 to 240 deg: 0.01 mm against a hand key (v3 1409 mm). Limit: C5 |
| C5 | STILL BROKEN: quaternion body control spun 0 to 400 deg, legs 1271 mm (v3 1883); cause: curve length 0.174 below the 0.2 floor | holds, cause proven | reproduced to the digit (legs 1271.5 mm, tester's start). Patched copy with the floor at 1e-6: 0.0 mm against the hand key on every failing row. Any written quaternion control, not only the body control (upper arm 0 to 330 deg: 1105 mm). Section 4 |
| C6 | worse on the tester's map only: hand drag after a body turn about Y 10.7 to 12.0 and 20.8 to 23.7 mm | numbers hold, too narrow | 10.66 to 11.99 and 20.79 to 23.66 mm reproduced. On that map 29 rows are worse by more than 0.5 mm, all with the body turned about its up axis (or a chest drag): +0.5 to +6.0 mm. In each, v3 throws the body turn away, so the two versions end in different poses. On the best map the same starts miss 0.2 to 1.3 mm. Section 6 |
| C7 | not fixed: straight-knee lock 89.1 mm | not re-run as such | the same 88.83 mm hips miss appears when a shin tweak control (`cont_subleg_*.003`, `cont_leg_DOWN_*.002`) is moved forward, in both versions; cause not isolated here |
| C8 | not fixed: foot pitched 32.6 deg (56.8 mm) | not checked | |
| C9 | not fixed: scale with live lengths off, 26.2 mm | holds | shin scaled 1.15: pins 26.24 mm in both versions; with the body also turned 30 deg 27.35 mm. `live_lengths` on: 0.10 mm, but it makes tweak starts worse (pins 0.81 to 43.89 mm) |
| C10 | not fixed: clamped reads (126.6 mm) | holds, and wider | upper arm keyed past the puppet's box (read clamped 33.8 deg): hand misses 23 mm. Body turned near 180 deg: new failure N2 (hand 186 mm, feet 32.7 mm) |
| C11 | not fixed: spine1 twist 12.2 deg | not checked | FK fit not re-run |
| C12 | time per step: versions within the spread of runs | does not hold | 4.1 is slower in all 12 start and role pairs of all three runs, by 0.1 to 1.0 ms per step. Section 7 |
| C13 | IK state not tested (needs the add-on) | agreed | not tested here either |

## 3. Tester's numbers against mine

My starts are not the tester's starts except where marked "same start".

| case | tester v3 / 4.1 | mine v3 / 4.1 | file |
|---|---|---|---|
| touch after a written control moved 30 mm: mesh | 30.8-33.3 / 0.000 | 34.7 / 0.000 (all touch rows) | `out/c_*_spine1/rows.json` |
| written control location changed by a drag | 30.0 / 0.000 | 30.0 / 0.000 (862 drags) | same |
| hand drag after right shoulder moved 30 mm up / forward (same start) | 30.0 / 2.2, 4.3 | 30.01, 30.02 / 2.24, 4.29 | same |
| same with the arm turned too | - | 30.04 / 6.32 (tester's map 30.79 / 2.27; shoulder forward 32.74 / 6.18) | same |
| body control turned by a drag | 90 deg / 0.0 | 180 deg / 0.000 deg | same |
| tester's map, hand drag after body turn about Y 30 / 90 deg (same start) | 10.7, 20.8 / 12.0, 23.7 | 10.66, 20.79 / 11.99, 23.66 | `out/c_*_tester` |
| tester's map, body turn X / Z 30 deg, hand drag | 64.4, 63.4 / 2.6, 3.0 | 64.39, 63.39 / 2.58, 3.00 | same |
| keyed rows against a careful hand key, worst outside the floor rows | 2227 (touch) / 0.000 | 2480 / 0.026 mm | `out/c_*_spine1` group `keys` |
| keyed arm 160 to 240 deg, other frames | 1449 / 236 (drag's own) | against the hand key 1409 / 0.01 | same |
| body keyed 0 to 60 deg, hand drag, legs at other frames | 114.2 / 0.4 (roll axis) | 27.7 / 3.2 against before; 2.8 / 0.00 against the hand key (turn axis) | same |
| body 0 to 400 deg about Z, hand drag at 11, legs at other frames (same start) | 1883 / 1271 | 2430 / 1271.5 (mesh 1362.5) | same |
| same, about the up axis (a real spin) | - | - / 249 (mesh 1232) | same |
| quaternion curve length at frame 11, 0 to 400 / 300 / 200 / 100 deg | 0.174, 0.26, 0.64, 0.91 | 0.174, 0.259, 0.643, 0.906 = cos(D/4) | `out/qcurve` |
| scaled shin 1.15, hips drag pins, live off / on | 26.2 / 0.0 | 26.24 / 0.10 | `out/c_v41L_spine1` |
| chest drag at rest, miss | 9.12 | 9.12 (every start 8.9 to 10.9; body tilted 90 deg 89.5) | `out/c_v41_spine1` |
| clean starts, v3 against 4.1 | - | final mesh within 0.023 mm (best map), 0.024 (tester's map) | `out/cmp_*.txt` |
| step time, hand drag from rest | 10.2-15.5 / 10.6-12.3 | 10.0-10.2 / 10.7-11.2 ms | `out/t_*` |

## 4. The quaternion spin failure

Reproduced: body control keyed 0 and 400 deg about its forward axis at frames 1 and 21 (the tester's start), hand drag at frame 11: legs at other frames 1271.5 mm, mesh 1362.5 mm against a careful hand key. About the up axis (a real spin): mesh 1232 mm, legs 249 mm, body control turned up to 84.8 deg differently at other frames. A 1 mm drag does the same (1216 mm) and a 0.1 mm drag too (1216 mm). The per-frame turn of the body becomes smoother (80.6 to 22.1 deg per frame), so the timing of the spin is rewritten.

Cause, confirmed: `Rig._set_basis` keeps the stored quaternion length only when it is between 0.2 and 5. Between two keys Blender interpolates the four numbers one by one, so the stored value is shorter than 1. At frame 11 of a 0 to 400 deg pair it is 0.174; the tool writes length 1; the key at 11 then bends the curve on both sides. Proof: `patch/v41_nofloor/puppet.py` (floor 1e-6, nothing else changed) gives 0.0 mm against the hand key on every row that fails in 4.1 (`out/qdrag_nofloor`, `out/x_nofloor`).

When does it happen (`out/qcurve/qcurve.json`, no tool involved):
- The length of the curve between two neighbouring keys D degrees apart is smallest in the middle and equals |cos(D/4)| there, for linear and for Bezier keys. It is below 0.2 only for D between 313.8 and 406.2 deg.
- At whole frames, for a 20-frame gap: Bezier, frame 11 only for D = 315 to 325 and 395 to 405 deg, frames 10 to 12 for 330 to 390 deg; linear, frames 10 to 12 for 320 to 400 deg. The window is about 10 % of the gap at 400 deg and 20 % at 360 deg, so a short gap may have no whole frame in it.
- Five keys 400 deg apart every 5 frames: no whole frame below 0.2 (the minimum falls between frames).
- A 180 deg turn between two keys gives 0.71, a 270 deg turn 0.38: safe.
- Measured with the tool (`out/qdrag_v41`): body 0 to D deg, drag at 11: clean for D = 180, 270, 300, 310, 360, 420, 440, 480; 1151 to 1517 mm for D = 315, 320, 330, 340, 380, 400. Same keys, drags at frames 8, 9, 10, 12, 13 (length 0.23 to 0.46): clean. FK upper arm 0 to 330 deg: 1105 mm; head and arm cases with the length above 0.2: clean.
- Also triggered, measured (`out/x_v41`): a key Blender itself inserted at frame 11 of a 0 to 400 or 0 to 340 deg pair (it stores the short value, 0.174 or 0.087), drag on that key: 1216 to 1517 mm; and two keys stored with w >= 0 across 180 deg (170 and 190 deg, or an arm at 160 and 200 deg): 937 to 1496 mm. In that last case the animation already turns the long way (340 deg), so the animator would see a fault before using the tool.
- Exactly 360 deg between two keys: length 0 at the middle; the tool and the hand key both must write something there and agree (0.0 mm), but any key there changes the curve (1805 mm against before, linear). Such a curve does not turn at all, so it is not an animation anyone keeps.

How ordinary: it needs a turn of more than 314 deg between two neighbouring keys of one control, and a drag within the middle tenth to fifth of that gap. Blender's own curve then already spins very unevenly (80 to 119 deg per frame in the middle against 20 elsewhere), which an animator usually fixes by adding keys. So: rare in finished animation, possible in blocking of spins, flips and wheels keyed only at start and end (my judgement).

Fix: in `_set_basis`, keep the current length whenever it is above about 1e-6 (proven above). Better still, for controls whose rotation the write keeps on purpose (body control and poles, `Rkeep`), write the location only and leave the rotation channel untouched. For a length near 0 no key can keep the curve; write length 1 and report it.

## 5. Animator poses the tester did not try

All on the best map unless said; v3 equal unless said. File: `out/c_v41_spine1/rows.json` (and `c_v3_*`).

| pose | 4.1 result | v3 |
|---|---|---|
| several changes at once: shoulder moved 30 mm, body turned 45 deg, head turned, left arm turned, spine bent, a tweak moved, knee bent (`multi|a`) | location and body turn kept; hand 8.08 mm, hips 1.08, foot 0.26, feet 0.04 at most; chest 8.98 | hand 29.59; shoulder location and body turn lost |
| same plus body scaled 1.1 and arm 1.15 | hand 25.0, feet 0.36 (hips drag 8.83) | hand 22.9 (different end pose) |
| neck and head moved, body tilted, `hips` turned, foot tweak, elbow and leg bent (`multi|b`) | hand 0.32; chest 14.6 | |
| crouch: shoulders moved, body turned, tilted and lowered 60 mm, knees bent 40 deg, hip tweak (`multi|c`) | any drag, even 0.1 mm, moves a pinned foot 3.05 mm; hips drag 7.2 | same |
| 46 unwritten controls (all body tweaks, roots, `hips`, `shoulders`, eyes): 134 starts, moved 54 mm up and forward, or turned 20 deg | the tool never changed one of their channels (0 of 268 drags). 23 controls (35 starts) give a failing drag: feet slide up to 34.2 mm (`cont_leg_UP_*.002` forward), 32.6 (`cont_subleg_*.002`), 22.3 (hip tweaks up); hips drag stops 88.8 mm short (shin tweaks forward); hand misses up to 19.0 mm (`cont_arm_UP_R.002`) | same to 0.01 mm |
| same with `live_lengths` on | shin tweak up: feet 0.81 to 43.9 mm; shoulder and spine tweaks: hand +1 to +2 mm | |
| scaled controls with a body turn (5 controls, body turned 30 deg about Y or X) | shin 1.15: hips drag feet 26.2 (27.4 with the body tilted); thigh 13.2; shoulder or arm scaled: hand 10.0 to 13.6; body scaled 1.1: feet 8.8, hand 10.7, foot 11.2. Body turn kept, scale kept | same pins, body turn lost |
| `hips` control (gain 1.5) turned 10 or 20 deg about each axis, moved 30 mm, or with the body turned 45 deg | clean: hand 0.03 to 2.18 mm, feet 0.05 at most, `hips` never written | same |
| `hips` control as the map's hips control (gain 0.667 or 1.5) | worse everywhere: feet slide up to 18.4 mm, hand misses up to 23 mm. `hips` is never written in these drags (the hips joint holds its turn), and identical numbers for both gains show the gain is not exercised. The cause is the hierarchy: `rot_spine_DOWN.001` (spine1) and the pelvis control hang below `hips`, so writing spine1 turns the pelvis and nothing corrects it | `out/hg_*` |
| body turned 170 to 190 deg about its up axis | see N2 | same |
| keyed: arm 160 to 240, oblique arm 0 to 480, head 150 to 210, body 0 to 60 (also negated keys), keys of length 0.5 and 2, Blender key of length 0.26, several controls keyed at once, Euler and axis-angle by switching modes, constant keys; drags at keys and between keys; 107, 1 and 0.1 mm | against a careful hand key at most 0.026 mm, every frame. v3: up to 2480 mm | |

## 6. What got worse (v3 against 4.1, same starts, more than 0.5 mm)

- Clean starts (FK rotations only, 7 starts, 49 drags each map): final mesh 4.1 against v3 at most 0.023 mm (median 0.0095) on the best map, 0.024 mm on the tester's map; miss and pins differ by at most 0.004 and 0.014 mm. Equal within noise.
- Best map, 862 pairs: 1 row worse, `multi|a+scale` hand drag 22.91 to 25.02 mm. v3 dropped the shoulder offset and the body turn there, so the end poses differ. 364 rows better.
- Tester's map, 855 pairs: 29 rows worse, 521 better. All 29 have the body control turned about its up axis (30, 45, 60, 90, 180 deg, keyed 0 to 60, 0 to 300, 0 to 400) or are chest drags: hand +0.5 to +6.0 mm (worst `body|Y180` 182.9 to 188.9, `body|Y|90` 20.8 to 23.7), chest +0.5 to +4.4 mm. In every one v3 resets the body control's turn and moves the mesh 25 to 290 mm at the touch; 4.1 keeps the turn. The extra miss is what the tester's map cannot do without a spine1 control (the same starts on the best map miss 0.2 to 1.3 mm). Listed in `out/cmp_tester.txt`.
- Keyed rows against the hand key: no row worse in 4.1 (v3 is worse on 185 of 195).
- Speed: 4.1 slower, section 7.

## 7. Speed

Three alternating runs per version, 3 reps each, 20 moves per drag, nothing else of mine running; one other Bforartists process was open, CPU load about 3 % of 16 threads before the runs. Median ms per move. `out/t_v3_*`, `out/t_v41_*`.

| start, drag | v3 step (3 runs) | 4.1 step (3 runs) | 4.1 solve | 4.1 write (v3) | 4.1 update (v3) |
|---|---|---|---|---|---|
| rest, hand | 10.0 10.2 10.0 | 10.7 11.2 10.8 | 3.8 | 1.59 (1.05) | 5.3 (5.2) |
| rest, hips | 10.6 10.4 10.2 | 11.0 11.2 10.9 | 3.8 | 1.46 (1.05) | 5.3 (5.3) |
| rest, chest | 11.8 11.7 11.8 | 12.4 12.5 12.1 | 4.9 | 1.49 (1.05) | 5.6 (5.5) |
| rest, foot | 13.2 12.9 13.6 | 13.4 13.3 13.8 | 7.6 | 1.45 (1.06) | 4.4 (4.3) |
| several changes, hand | 14.1 14.8 13.9 | 15.1 14.4 14.4 | 6.5 | 1.61 (1.08) | 6.4 (6.4) |
| keyed body, hand | 12.6 13.0 12.6 | 13.5 13.9 13.6 | 5.0 | 1.61 (1.06) | 6.5 (6.5) |
| keyed body, foot | 15.6 15.7 15.4 | 16.0 16.0 16.7 | 7.6 | 1.47 (1.05) | 6.8 (6.5) |

- One step costs 10.0 to 16.7 ms (a 60 Hz frame is 16.7 ms). The dependency update is the largest part (4.3 to 6.8 ms; a bare update after one control change 4.1 ms), then the solve (3.6 to 8.0 ms), then the write (1.0 to 1.6 ms) and the anchor read-back (the rest, 0.1 to 1.5 ms).
- 4.1 is slower in all 12 start and role pairs, by 0.1 to 1.0 ms per step: the write takes 0.4 to 0.55 ms more (the nil-change, dependency and same-basis checks), the press 0.54 ms instead of 0.09. The release is faster in 4.1 (3.5 to 17 ms against 11 to 26 ms) because the fit stops after fewer updates.
- Profile of 3 hand drags (`out/t_v41_a/timing.json`): dependency updates take most of the time; the 4.1 write itself is 0.145 s of 1.42 s.

## 8. New failures

| # | failure | numbers (4.1) | v3 | file |
|---|---|---|---|---|
| N1 | Quaternion length floor (C5) hits any written quaternion control and keys Blender inserted itself | 937 to 1517 mm at other frames; 1 mm and 0.1 mm drags too | fails at every angle except 360 deg (573 to 1922 mm) | `out/qdrag_*`, `out/x_*` |
| N2 | Body control turned 172 to 188 deg about its up axis (a character facing away): the read is wrong | hand drag misses 4.8 mm (175 deg), 11.2 (179), 186.3 (180); hips drag moves a pinned foot 32.7 mm at 180. With the hips box opened to 3.3 rad: clean from 175 to 185 deg except within 0.1 deg of 180 (15.5 and 186.3 mm), so two causes: the hips box of 3.0 rad (171.9 deg) clamps the turn, and the read fails at 180 deg itself | same | `out/d180_*` |
| N3 | Chest drag stops short on every start | 8.9 to 10.9 mm; 21.5 mm with the body tilted 30 deg, 89.5 mm at 90 deg | same | `out/c_*` |
| N4 | Tweak layer: 23 of 46 unwritten controls make a drag fail (section 5) | feet up to 34.2 mm, hips 88.8 mm short, hand 19.0 mm | same | `out/c_*` group `tweak` |
| N5 | A crouch with a hip tweak: every drag, even 0.1 mm, moves a pinned foot 3.05 mm | `multi|c` | same | `out/c_*` |
| N6 | Head keyed 150 to 210 deg (facing backwards at frame 11): a 0.1 mm hand drag moves the mesh 82.4 mm at the drag frame; 1 mm and full drags do not. Cause not isolated (the head is not written; the eyes aim at a world target behind the head, a likely candidate) | 82.4 mm | same | `out/d180_*` |
| N7 | The kit's own `touchkeys` quaternion case never had keys past 180 deg: `mathutils.Quaternion(axis, angle)` wraps the angle to -180..180 (240 deg is stored as -120) | stored keys 0, 120, -120, 0, 120 | same test | `out/qcheck.txt` |
| N8 | Small drags key many controls | 0.1 mm: 8 to 14 controls (90 to 110 keys); 1 mm: up to 16. Harmless in my measurements (every frame within 0.03 mm of a hand key outside N1) | keys all 23 | `out/c_*` |

## 9. Statements that are wrong or too strong, with corrected wording

1. "Keys past 180 deg ... all three modes (Euler, quaternion, axis-angle) ... 36 cases" (rows 3 to 3f).
   Corrected: "The quaternion case of the kit's touchkeys test has no key past 180 deg: the keys are built with `Quaternion(axis, angle)`, which wraps the angle. The quaternion keys past 180 deg of my own starts (built from cos and sin of the half angle) are clean except where the curve's length at the drag frame is below 0.2." The same applies to the quaternion row of the 4.1 report's touchkeys test.
2. "For the Euler column ... the same limb control is switched to XYZ Euler in memory."
   Corrected: "the control is `rot_spine_DOWN.002`, the pelvis control (this rig has no `upper_arm_fk.L`; the kit falls back to the first quaternion control of the map). All touchkeys, dragkeys and repeat rows of this run are on the pelvis control."
3. "Body control spun 0 to 400 deg."
   Corrected: "Body control turned 0 to 400 deg about its forward axis (a roll, `Root_hip` local Z). A real spin about the up axis fails the same way (mesh 1232 mm, legs 249 mm)."
4. "This is a limit of the 4.1 rule on quaternion curves with a very short length."
   Corrected: "Any written quaternion control fails when its curve value at the drag frame is shorter than 0.2. That happens only between two neighbouring keys more than 314 deg and less than 406 deg apart, near the middle frame, on a key Blender inserted there, or between keys stored with opposite signs. Other frames change by 0.9 to 1.5 m. Lowering the floor to 1e-6 removes it (proven on a patched copy)."
5. "A hand drag after a moved right shoulder: 30.0 mm to 2.2 or 4.3 mm miss."
   Corrected: "... to 0.7 to 4.3 mm, and 6.3 mm when the arm is turned as well."
6. "Worse on the tester's map: 10.7 to 12.0 and 20.8 to 23.7 mm ... Nothing else found worse."
   Corrected: "On the tester's map 29 rows are worse by 0.5 to 6.0 mm, all with the body turned about its up axis or chest drags. In each, v3 throws away the body turn, so the versions end in different poses; it is not a write regression. On the best map one such row."
7. "The two versions are within the spread of the runs."
   Corrected: "4.1 is 0.1 to 1.0 ms slower per step in every case measured (write 1.05 to 1.45-1.61 ms); a step is 10 to 17 ms in both."
8. "What is not fixed" lacks the body turned near 180 deg (N2), the tweak controls (N4) and the chest drag (N3), each of which an animator meets more often than the spin (my judgement).

## 10. Is 4.1 fit for animator use on this rig, in the FK state the file stores?

No. It no longer damages what the animator made: offsets, body turns and keys survive real drags of every size, except the rare spin of N1. What stops it now, in the order an animator would meet it (order is my judgement; numbers measured):

1. Chest drags stop about 9 mm short every time, 21 to 90 mm with the body tilted.
2. The tweak layer: after using one of 23 of the 46 tweak and root controls, feet slide up to 34 mm, the hips stop 89 mm short, or the hand misses up to 19 mm.
3. Scale (stretch) on written controls: feet slide 9 to 27 mm. `live_lengths` fixes it (0.1 mm) but makes tweak starts worse (44 mm).
4. A body turned within about 8 deg of 180 (facing away): hand drags miss 5 to 186 mm, a foot slides 33 mm at 180 exactly.
5. A moved shoulder: hand drags miss 0.7 to 6.3 mm.
6. Limbs beyond the puppet's limits (an arm raised past its box): hand misses about 23 mm.
7. Quaternion spins keyed more than 314 deg apart: 0.9 to 1.5 m of damage at other frames.

The IK state (what a user with the add-on gets) is untested.

## 11. Not tested

- The IK state and anything that needs the add-on.
- FK fit, spine1 twist, the eye error, the foot-pitch case, the straight-knee case as a direct start, drift, memory, keep.
- Whether Blender's own rotate tool keeps the quaternion length (the hand-key reference assumes it).
- Drags at frames other than the ones listed; left hand and right foot drags; constant keys with real drags beyond two starts.
- Windowed operator, undo, NLA, drivers on written channels, fingers and face, the other Rig Creator bodies.
- Cause of N5 and N6; why the read fails within 0.1 deg of 180 deg (N2, second cause).

## 12. Files

All inside this review folder.
- `scripts/`: `run.sh` (runner), `rvc.py` (measurement library), `starts.py` (start poses), `cases.py` (drags and the hand-key comparison), `qspin.py` (curve lengths and spin drags), `extra.py` (Blender key, w >= 0 keys, key lengths), `diag180.py` (turns near 180 deg), `timing.py`, `probe.py` (rig facts), `qcheck.py`, `hashscan.py`, `analyse.py`, `worst.py`, `batch_cases.sh`.
- `out/<tag>/rows.json` (+ `meshes.npz`), `out/<tag>.log`. Tags: `c_v41_spine1`, `c_v3_spine1`, `c_v41_tester`, `c_v3_tester`, `c_v41L_spine1`, `c_v41L_tester` (live lengths), `x_v41`, `x_v3`, `x_nofloor`, `qcurve`, `qdrag_v41`, `qdrag_v3`, `qdrag_nofloor`, `d180_v41`, `d180_v3`, `d180_box`, `hg_v41`, `hg15_v41`, `hg_v3`, `t_v3_a..c`, `t_v41_a..c`, `probe`, `smoke_*` (early trials, not cited). `out/cmp_spine1.txt`, `out/cmp_tester.txt`, `out/cmp_c_v41L_spine1_c_v41_spine1.txt` (comparisons), `out/hashscan.txt`, `out/qcheck.txt`.
- `frozen/v41`, `frozen/v3` (hash-checked copies), `patch/v41_nofloor` (the one-line cause test), `rig/` (rig copy, map copies, test maps).
