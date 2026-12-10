# Review of puppet kit 4.1 on the Mixamo control rig, light biped

8 December 2026. Independent check of the 4.1 engine run on this rig (`ENGINE_PUPPET_V4_1.md`, its maps, scripts and results). I did not reuse the tester's test code or start poses. I wrote my own scripts (`scripts/`), imported the frozen kits as the thing under test, and built my own start poses with the rig's own controls.

How it was run:
- Kits: byte copies of the frozen 4.1 kit (`frozen/v41/`, 23 of 23 `FREEZE.txt` lines OK) and the frozen v3 kit (`frozen/v3/`, 20 of 20 OK). The source kit folders were checked again at the end: 23 of 23 and 20 of 20 OK.
- Rig: byte copy of the split file (`rig/mixamo__biped_light.blend`, same sha256 as the source). Never saved. The add-on was not loaded.
- Map: the tester's "best" map (byte copy, sha256 8fcf1e72...). For cause checks only: the v3 review's map with all puppet limits opened (`rig/map_wideall.json`, called "all limits open" below).
- Headless only: `-b --factory-startup -t 1`, own user resources and temp inside `tmp/`, no autoexec. No other process was touched.
- A drag is done as the operator does it: press (pose from the rig, or from memory if the rig is unchanged), moves with a write after each, release (fit), then the key step when the start is keyed (auto key on).
- Drags (sizes as in the kit): hand 111 mm forward, hips 93 mm down, chest 100 mm forward and down, foot 117 mm forward and up. Small drags: 1 mm, 0.1 mm (one move), and 0.01 to 0.001 mm.
- Keyed starts: keys at frames 1, 6, 11, 16, 21. Drags at frame 11 (on a key) and frame 13 (between keys). After each drag all frames 1 to 21 are compared with the same frames before.
- Measured each time: dragged joint miss (rig, mm), pinned feet move (mm), mesh change (largest vertex move, mm) at the drag frame and at every other frame, the location channels of every FK control, the rotation of the body control `Ctrl_Hips`, the second hips control `Ctrl_Hips_Free`, poles, IK targets, every channel of every control the drag must not write, keys added, and "spin": how much more any control turns at another frame than at the drag frame (deg).

Units: mm and degrees. Character height 1854 mm. Control axes on this rig: `Ctrl_Hips` local Y is up (a turn), X tilts forward and back, Z rolls sideways. `Ctrl_Hips_Free` local Y is down (a pelvis turn).

## Verdict

The three write defects of v3 are fixed for real drags, not only for touches. On 796 own drag pairs (v3 and 4.1 from the same start), 4.1 never dropped a moved FK control's location, never changed the body control's rotation, never spun a control keyed past 180 degrees (Euler, quaternion or axis-angle, on a key or between keys), and never changed a channel it must not write, at any frame. Clean starts give the same result in both versions (within 0.05 mm). Small drags (1 mm, 0.1 mm) do not bring the old damage back.

What stops it is what 4.1 did not try to fix, plus some causes the report names wrongly. The planted IK foot still slides on a hips drag whenever the foot hangs short of its IK target (heel roll 84 mm, not in the report). A pelvis turned more than about 26 degrees against the chest makes hand drags miss by 8 to 57 mm (not in the report). In IK, a turned body leaves the hands short of their IK targets and hand drags miss 5 to 29 mm; the report blames the puppet's limits, but opening every limit does not change it. The chest drag stops 9.4 mm short on every start, also with every limit open (the report blames the spine's limit box). The rise of the fit error is caused by the 4.1 "same basis" skip, not by an earlier stop alone.

Version 4.1 is not yet fit for animator use on this rig. Details in section 9.

## 1. Frozen kit and the tester's test copy

| check | result |
|---|---|
| 4.1 kit, `FREEZE.txt` | 23 of 23 OK, before and after my runs |
| v3 kit, `FREEZE.txt` | 20 of 20 OK; identical to the `FREEZE.txt` of the v3 engine run |
| solver in both kits | same sha256 (`skel_gen.py`, `solve_gen.py`, `ORIGIN.txt`) |
| hashes recorded in the tester's result files | puppet `e52bbbcf` (4.1) and `4c1f254e` (v3) as frozen; test file `b5e3ae08` (kit) or `e7d1f66d` (patched copy); v3 kit runs use the v3 test file `bbe5a33b` |
| maps | `mixamo_tester.json` is a byte copy of the v3 run's map; `mixamo_best.json` differs from it only in the two ankle limits (box x 1.6 rad, rule 85 deg), as stated |
| patched copy `rig_tests_mx.py` against the kit's `rig_tests.py` | the two marked patches, as stated. Also changed, not stated: (a) the recorded test-file hash now hashes the copy itself (needed, harmless); (b) one docstring line; (c) line endings CRLF to LF. The report numbers the patches the other way round from the code (`MX PATCH 1` in the code is the rotation-mode switch). Nothing else differs (`diff --strip-trailing-cr`). |

## 2. Verdict per claim

| # | tester's claim | verdict | why |
|---|---|---|---|
| C1 | moved FK control locations no longer dropped (touch 30 to 50 mm to 0; hand drag miss afterwards at most 4.06 mm) | holds with limits | location channels unchanged on all 267 drags from 35 moved-location starts (v3: up to 50.0 mm). Hand drag miss up to 5.25 mm, not 4.06 (section 3) |
| C2 | a turned body control no longer reset (control 184 mm, poles 779 mm to 0) | holds | rotation of `Ctrl_Hips` changed 0.000 deg on every 4.1 drag (137 drags from turned starts; v3: 20 to 90 deg). Arm poles move at most 8.2 mm on hand and foot drags in FK (v3: up to 807 mm). They still follow `Ctrl_Hips` when a hips or chest drag moves it, as its children should |
| C3 | keys past 180 deg no longer spin, at and between keys | holds | spin 0.0 deg on 224 keyed drag rows (Euler, quaternion, axis-angle; Bezier, linear, constant; frames 11 and 13; hand, hips and small drags). v3: up to 180 deg and 2.4 m of mesh at other frames. Limit: see C4 |
| C4 | real drags on keyed starts hold (legs at other frames 72 to 88 mm to 0.4 to 0.6 mm) | holds with limits | body roll keyed 0 to 400 deg: 0.32 / 0.41 mm (FK), 0.03 / 0.05 mm (IK). Body turned and tilted together (0 to 60 deg and 0 to 20 deg): 2.84 / 2.61 mm (FK), 1.13 / 1.08 mm (IK). Pelvis `Ctrl_Hips_Free` keyed past the spine's limit: legs 146 to 214 mm at other frames, hand misses 30 to 139 mm (v3 the same or worse). No spin; the cause is the clamped read (N1) |
| C5 | a touch creates no key | holds with limits | an exact touch: 0 keys, 0 channels, every start. A press that moves 0.001 mm (below the 4.1 touch threshold of 0.0019 mm) wrote and keyed `Ctrl_ArmPole_IK_Left` (9 keys, mesh 0.003 mm), 10 times out of 10, on the IK start with a keyed quaternion body (N6). From 0.1 mm on, a drag keys 8 to 9 controls (69 to 81 keys) |
| C6 | not fixed: pinned foot short of its IK target, 91.28 mm; cause: the tool keeps the target's offset | holds | own start, target down 148 mm: gap 147.0 mm, foot moves 91.28 mm; rig alone (`Ctrl_Hips` down 93 mm by hand) 92.68 mm. Same cause found for heel roll (84.24 mm), pelvis moved in IK (30.01 mm), body rolled in IK (49.63 mm) |
| C7 | not fixed: knee beyond the puppet's limits (82.58 / 23.9 mm, "puppet limit clamps") | numbers hold, cause wording does not | with all limits open the result is the same (82.58 / 23.90 mm, read loss 24.5 / 30.0 deg). The puppet's knee is a hinge that bends one way about one axis. A back-bent or off-axis knee cannot be read whatever the limit numbers |
| C8 | not fixed: in-between IK/FK switch, 21.7 to 58.1 mm | holds | own starts: 36.6 / 65.3 / 41.5 mm at 0.3 / 0.5 / 0.7. The chain that is not written keeps its share: expected 33.4 / 55.6 / 33.4 mm from the blend alone |
| C9 | not fixed: flipped limbs, 166 / 272 mm | holds | also with real drags: FK elbow back-bent 25 deg dragged in IK, hand misses 74.8 mm; FK knee back-bent 20 deg dragged in IK, pinned foot moves 124.5 mm; twisted elbow 15.2 mm. Natural poses flip cleanly (0.06 to 0.11 mm) |
| C10 | not fixed: drift | not checked | |
| C11 | slightly worse: FK fit 0.0036 to 0.0268 mm, IK fit 1.00 to 1.09 mm; IK rise perhaps from an earlier stop | holds, cause found | own 15 poses: FK 0.0049 to 0.0155 mm, IK 0.558 to 0.871 mm. FK: caused by the 4.1 same-basis skip, not by stopping early (section 6). IK: the earlier stop, which the same skip sets off |
| C12 | nothing else worse (0 of 570 pinned rows, 0 of 285 touch starts) | holds | 796 own drag pairs: 0 rows where 4.1 misses or moves a pinned part more than v3 by over 0.5 mm. Section 6 |
| C13 | body control turned in IK, hand drag 4.71 / 29.34 mm: puppet limits | does not hold | at 30 deg nothing is clamped (read loss 0.0 deg); at 90 deg all limits open give 27.62 mm. In IK the hands do not turn with the body; each hand hangs 34.8 mm (30 deg) to 221.8 mm (90 deg) short of its IK target. Same cause as C6, on the arm (N3) |
| C14 | chest drag misses 9.44 mm: "the spine's limit box stops it" | does not hold | all limits open: 9.44 mm. The puppet skeleton itself stops 9.4 mm short (skeleton miss 9.4). The cause is in the solver, not isolated |
| C15 | section D: "In every one of those starts the foot hangs short of its IK target" | does not hold for two of them | 82.58 and 49.1 mm are FK knee starts (hinge read, C7), not IK gaps |

## 3. Tester's numbers against mine

My starts are not the tester's starts, so equal numbers are not expected except where I rebuilt the same start (marked "same start").

| case | tester v3 / 4.1 | mine v3 / 4.1 | files |
|---|---|---|---|
| rest drags: hand / hips / chest / foot miss | - / 0.03, 1.33, 9.44, 0.60 | 0.03, 1.33, 9.44, 0.59 / 0.03, 1.33, 9.44, 0.59 to 0.60 | `out/v41_a/clean.json` |
| FK control location moved: location channel change on drags | (touch) 30 to 50 / 0.000 | 50.0 / 0.000 (267 drags) | `out/*_a/fkloc.json` |
| same, press of 0.001 mm (a touch by the 4.1 rule): mesh | 30 to 50 / 0.000 | 43.88 / 0.000 | same |
| same, hand drag miss, worst | 49.98 / 4.06 | 50.01 / 5.25 FK (`Ctrl_Shoulder_Right` moved 50 mm), 3.56 IK. Per control: shoulder R 5.25, `Ctrl_Spine2` 3.26, `Ctrl_Spine1` 1.64, others 0.03 | same |
| same, 1 mm and 0.1 mm hand drags: miss | - | 50.0 / 0.05 and 0.005 | same |
| body control turned: rotation change on drags | (touch) 90 deg / 0.000 | 90 / 0.000 deg | `out/*_a/body.json`, `hips2.json` |
| body turned, FK: arm poles on hand and foot drags | (touch) 779 / 0.000 | 807 / 8.2 | same |
| Euler keyed past 180, real hand drag: largest step between frames, before 29.6 | 77.0 (row 3c touch) / 29.6 | 77.0 / 29.6 (head keyed 0-100-200-100-0) | `out/*_b/keyed.json` |
| keyed past 180, all modes, spin at other frames | - | up to 180 deg / 0.0 deg (224 rows) | `keyed`, `partial`, `rotmodes` |
| keyed body control, hand drag, legs at other frames | 71.5, 87.8 / 0.42, 0.59 | roll 0-400: 2200 / 0.32, 0.41; turn+tilt: 445, 421 / 2.84, 2.61 (FK); 106, 100 / 1.13, 1.08 (IK) | `out/*_b/keyed.json` |
| pelvis keyed past the spine limit, hand drag, legs at other frames | 1609, 2018 / 0.43, 0.61 (pelvis rolled) | Euler turn 758, 822 / 146, 192; quaternion 190, 214 / 190, 214; axis-angle 850, 1910 / 190, 214 | `keyed.json`, `out/*_rm/rotmodes.json` |
| touch keys | 207 / 0 | 168 to 207 / 0 | `out/small_*/smallest.json` |
| foot target down 148 mm, hips drag, foot moved (same start) | 91.28 / 91.28 | 91.28 / 91.28; gap 147.0; rig alone 92.68 | `out/attrib_*/attrib.json` |
| knee 30 deg back-bent / off hinge, hips drag (same start) | 82.58, 23.9 | 82.58, 23.91 / 82.58, 23.90; all limits open: 82.58, 23.90 | same |
| switch 0.3 / 0.5 / 0.7, hand miss | 21.7, 58.1, 35.9 (both) | 36.6, 65.3, 41.5 (both, own pose) | same |
| IK body turned 30 / 90 deg, hand miss (same start) | 4.71, 29.34 | 4.71, 29.34; at 30 deg nothing is clamped (read loss 0.0 deg); at 90 deg all limits open 27.62; arm gap 34.8, 221.8 | `attrib`, `out/armgap/armgap.json` |
| IK body rolled 90 deg, hand miss (same start) | 19.4 | 19.44; all limits open 20.48 | `attrib` |
| FK fit, joint max | 0.0036 / 0.0268 | 0.0049 / 0.0155 (own 15 poses); 4.1 with the skip off: 0.0049 | `out/fit_*/fit.json` |
| IK fit, joint max | 1.00 / 1.09 | 0.558 / 0.871; 4.1 forced to 10+ updates: 0.558; skip off: 0.558 | same |
| rows where 4.1 is worse than v3 | 0 of 570 (over 0.05 mm) | 0 of 796 (miss or pinned, over 0.5 mm) | `out/cmp_*.txt` |

## 4. The headline fixes, re-measured with drags

FK control location moved (`fkloc`, 35 starts: 8 controls with free location, 4 offsets of 30 to 50 mm, 3 more in IK; 267 drags each version):
- 4.1 keeps every FK control's location on every drag: change 0.000 mm (v3 50.0 mm).
- Hand drag miss 0.03 mm for 5 of the 8 controls; 1.64, 3.26 and 5.25 mm for `Ctrl_Spine1`, `Ctrl_Spine2`, `Ctrl_Shoulder_Right` (the offset sits between the puppet's pivots). Hips, chest and foot drags equal the rest pose (1.33, 9.44, 0.60 mm).
- One IK start fails: `Ctrl_Hips_Free` moved 30 mm up in IK. Feet hang 30.0 mm short of their targets; hips drag moves a pinned foot 30.01 mm; foot drag misses 29.2 mm. The rig alone does the same (30.01 mm). Gap cause (C6), same in v3.

Body control turned and tilted (`body`, 13 starts; `hips2`, 6 starts with both hips controls turned):
- 4.1: `Ctrl_Hips` rotation change 0.000 deg on all 137 drags. v3: 20 to 90 deg.
- Mesh v3 against 4.1 differs by less than 0.04 mm except where v3 also drops a location (`hips2|body tilt+free tilt+free loc`: 36 to 65 mm).
- IK starts: hand drags miss up to 19.4 mm (29.3 mm at a 90 deg turn, section 7) and hips drags move a foot up to 91.5 mm, in both versions. Causes: arm gap (N3) and leg gap (C6).

Keyed animation (`keyed` 12 starts, `partial` 6, `combo` 3, `rotmodes` 10; drags at frames 11 and 13):
- Spin: 0.0 deg in all 4.1 rows, except one quaternion arm row at 4.7 deg, the same in v3 (the dragged arm's own new key).
- Channels the drag must not write: unchanged at every frame, every row, both versions (0.0).
- `Ctrl_Hips_Free` and `Ctrl_Hips` rotation at every frame: unchanged on 4.1 hand drags (v3: up to 180 and 175 deg).
- IK targets of pinned feet: at most 0.31 mm at the drag frame.
- Largest step of a control between neighbouring frames: unchanged by 4.1 except on hips drags with a keyed leg (5.9 to 11.8 and 17.5 deg), equal in v3. That is the drag's own new key on the bent leg.
- Constant interpolation: no change at other frames in 4.1 (hand drag).

Small drags (1 mm, 0.1 mm, and 0.001 to 0.01 mm; `smallest.py`, plus 1 mm and 0.1 mm rows in every group):
- No old damage comes back: location kept, body rotation kept, spin 0, unwritten channels 0.
- Up to 0.003 mm, 4.1 writes nothing on FK starts (the change is under its skip tolerance). At 0.01 mm it writes 0 to 5 controls (0 to 45 keys), at 0.1 mm 8 to 9 controls (69 to 81 keys), at 1 mm 8 to 15 controls (72 to 135 keys). v3 keys every control (168 to 207 keys) on any press.
- Mesh change follows the drag: 0.1 mm drag, 0.10 to 0.33 mm. Exceptions: a 0.1 mm hips drag moves the mesh 0.58 mm at rest (both versions; the free arms swing). A 1 mm hand drag on the IK start with a keyed quaternion body moves the mesh 2.3 mm at the drag frame and 13.2 mm at other frames (v3 712 mm). The controls move 2.1 mm at most; the over-stretched IK arms amplify it.

## 5. Animator poses the tester did not try

| pose | result in 4.1 (v3 the same unless said) | file |
|---|---|---|
| several controls at once: `Ctrl_Spine1` moved 30 mm, head turned, body turned and moved, left FK arm keyed, legs IK, right arm IK | hand 0.19, hips 0.60, foot 0.12 mm miss; feet 0.02 mm; chest 9.18 (v3 37.8); legs at other frames 1.84 mm; no spin | `combo` |
| same with the body turn keyed | legs at other frames 1.84 / 1.59 mm (v3 69.5 / 76.5) | `combo` |
| same, all FK | hand miss 1.13 mm (v3 30.0) | `combo` |
| FK and IK limbs mixed (3 mixes) | hand 0.03 to 0.12 mm, feet at most 0.04 mm, as pure modes | `mixed` |
| both hips controls turned (3 combinations, FK and IK) | FK: clean except hand 3.6 mm with the pelvis rolled 30 and turned 10 deg (spine read loss 4.3 deg). IK: hips drag moves a foot 4.7 and 71.6 mm (cause not isolated; same in v3) | `hips2` |
| toe roll (cursor up 25, 40, 50 mm, both feet) and pivot forward 20 deg | clean: pinned feet 0.02 mm, all drags | `roll` |
| heel roll (cursor down 50 mm) | foot hangs 84.2 mm short; hips drag moves it 84.24 mm; rig alone 84.24 mm. Side roll 36.5, pivot back 54.8 | `roll`, `attrib` |
| pose made in IK, dragged in FK (write mode `fk`) | clean: hand 0.06, feet 0.06 mm | `flip` |
| FK pose dragged in IK | natural pose: hand 0.11 mm, feet 0.06 mm. Back-bent or twisted limbs: 15 to 125 mm (C9) | `flip`, `attrib` |
| keyed on some channels only (rotation Z only, location Y only, location X only on an IK hand) | no spin, unwritten channels 0. New keys on the other channels of a written control (the key step keys whole channels) | `partial` |
| pelvis `Ctrl_Hips_Free` turned 30 / 45 / 60 deg, FK and IK | hand drag misses 8.1 / 35.2 / 57.4 mm (FK), 7.8 mm (IK, 30 deg). All limits open: 0.03 mm. New failure N1 | `attrib` |
| body control turned in IK, quaternion or axis-angle keyed | hand misses 45 to 79 mm (arm gap), no spin | `rotmodes` |

## 6. What got worse

v3 against 4.1, same starts, same drags (796 pairs; `out/cmp_*.txt`):
- Dragged-joint miss or pinned-part move worse in 4.1 by more than 0.5 mm: 0 rows.
- Clean starts (rotations only, FK, IK, mixed, toe roll, natural flips): final mesh differs by at most 0.050 mm (median 0.008 mm). Equal within noise.
- Mesh change at other frames larger in 4.1 by more than 0.5 mm: 5 rows (`combo` 4, `keyed|spine loc 0-40 mm + rot` 1; 7.0 to 21.4 mm more). In each, v3 dropped a moved location (30 to 40 mm) at the drag frame, so the two results are different poses. I do not count them as a regression. Not proven either way.
- Attribution starts (49 drags, `attrib`): v3 and 4.1 within 0.01 mm.

Fit error (own fit of 15 solved poses from the map's scenarios, absolute write; `fitcheck.py`, `out/fit_*`):

| run | FK joint max | IK joint max | IK updates |
|---|---|---|---|
| v3 | 0.0049 mm | 0.558 mm | up to 10, 13 of 15 settled |
| 4.1 | 0.0155 mm | 0.871 mm | at most 4, 15 of 15 "settled" |
| 4.1, forced to at least 10 updates | 0.0155 mm | 0.558 mm | 10 to 12 |
| 4.1, same-basis skip off (`PUPPET_SAMEB=0`, the kit's own switch) | 0.0049 mm | 0.558 mm | as v3 |
| v3, forced to at least 10 updates | 0.0056 mm | 0.558 mm | |

- FK: the rise is not an earlier stop. More updates do not help. Switching off the 4.1 skip (a basis within 2e-5 rad and 2e-6 m is not rewritten) gives the v3 number to the digit. The last corrections are smaller than the skip tolerance, so they are never written.
- IK: the rise is the earlier stop, as the tester guessed. The skip sets it off: skipped writes make the joints stop changing, the loop ends after 2 to 4 updates. Forced to 10 updates, or with the skip off, 4.1 gives the v3 number.
- Both rises are below 1 mm.

## 7. The "not fixed" attributions

- Foot short of its IK target (C6): holds. Gap = foot move = rig-alone move in 5 own starts (target down 148 and 37 mm, heel roll, pelvis moved in IK, body rolled in IK): 91.28 / 36.04 / 84.24 / 30.01 / 49.63 mm, rig alone 92.68 / 36.04 / 84.24 / 30.01 / 49.63 mm. Opening all limits changes nothing.
- Knee (C7): numbers hold. The cause is the puppet's one-way hinge, not the limit values (all limits open: same 82.58 / 23.90 mm).
- In-between switch (C8): holds. 4.1 writes the nearest mode; the other chain keeps its share of the blend.
- Flipped limbs (C9): holds; real drags too (74.8 mm hand miss, 124.5 mm pinned foot).
- Body turned in IK, hand drag (C13): wrong cause. Not the limits; the hands hang 35 to 273 mm short of their IK targets once the body turns or tilts (N3).
- Chest drag (C14): wrong cause. Not the spine's limit box (9.44 mm with all limits open); the solver stops short.
- Drift: not checked.

## 8. New failures

| # | failure | numbers | v3 | file |
|---|---|---|---|---|
| N1 | Pelvis `Ctrl_Hips_Free` turned against the chest beyond the puppet's spine box (0.45 rad, 26 deg, copied from Rigify). This rig turns the pelvis without the spine, so the puppet reads the spine clamped | hand drag miss 8.1 / 35.2 / 57.4 mm at 30 / 45 / 60 deg (spine read loss 4.2 / 19.2 / 34.2 deg); all limits open 0.03 mm. Keyed past it: hand miss 30 to 139 mm, legs at other frames 146 to 214 mm | same | `attrib`, `keyed`, `rotmodes` |
| N2 | Heel roll (foot roll cursor down) leaves the foot short of its IK target | hips drag moves the pinned foot 84.24 mm (gap 84.2); foot drag misses 35.0 mm | same | `roll`, `attrib` |
| N3 | Arm gap in IK: with the body control turned or tilted, each hand hangs short of its IK target and the relative target write keeps the gap | hand drag miss 4.7 to 29.3 mm on static starts, 20 to 79 mm on keyed ones; gap 34.8 to 272.7 mm | same | `body`, `attrib`, `armgap` |
| N4 | Hips drag does nothing in IK with the body tilted 20 and turned 60 deg | hips miss 92.4 mm (puppet skeleton 92.4); all limits open 1.33 mm. Which limit: not isolated | same | `attrib`, `keyed` |
| N5 | Flipped limbs with real drags (not only zero-length) | FK elbow back-bent 25 deg dragged in IK: hand 74.8 mm; FK knee back-bent 20 deg dragged in IK: pinned foot 124.5 mm | same | `attrib` |
| N6 | A press that moves less than the 4.1 touch threshold (0.0019 mm) can still write and key a control | 0.001 mm on the IK start with a keyed quaternion body: `Ctrl_ArmPole_IK_Left` written, 9 keys, mesh 0.003 mm, 10 of 10 presses. An exact touch wrote nothing. Cause not isolated (likely evaluation noise in the body control's correction) | v3 keys 168 | `diag_touchik` |
| N7 | Chest drag stops short on every start I ran | 9.2 to 9.6 mm (22.5 and 92.9 mm with the body tilted 30 and 90 deg in FK); rest and posed starts with all limits open: the same | same | `clean`, `v41_wide_clean` |
| N8 | Small drags key many controls | 0.1 mm: 8 to 9 controls (69 to 81 keys); 1 mm: up to 15 controls (135 keys). Harmless in my measurements: other frames change no more than the drag frame, except on the over-stretched IK arm (1 mm drag, 13.2 mm at other frames) | keys all (204 to 207) | `smallest`, `diag_tiny` |

N1 to N5 and N7 are the same in v3: not regressions, but the report does not list N1, N2, N4, and gives wrong causes for N3 and N7.

## 9. Statements that are wrong or too strong, with corrected wording

1. "Hand drags from starts with a moved control miss less: 30 to 50 mm to at most 4.06 mm (row 1c)."
   Corrected: "Hand drags from starts with a moved FK control miss 0.03 mm for most controls and up to 5.25 mm when a shoulder control is moved 50 mm (3.26 mm `Ctrl_Spine2`, 1.64 mm `Ctrl_Spine1`)."
2. "Real drags keep the turn: legs at other frames 71.5 / 87.8 mm to 0.42 / 0.59 mm (row 17)."
   Corrected: "Real drags keep the turn: legs at other frames 0.3 to 2.8 mm (turn, roll and tilt keyed on `Ctrl_Hips`). Not when the pelvis `Ctrl_Hips_Free` is turned more than about 26 deg against the chest: then 146 to 214 mm, in v3 and 4.1."
3. "Keys past 180 deg: ... no longer jump, at keys and between keys ... over every frame of the keyed range."
   Corrected: "Keys past 180 deg no longer make a control spin, at keys and between keys, with real drags too. Other frames can still change a lot when the keyed pose is beyond a puppet limit (pelvis case above)."
4. "A touch creates no key and changes no channel (row 5e)."
   Corrected: "An exact touch creates no key and changes no channel. A press that moves less than the touch threshold wrote and keyed one pole (9 keys, 0.003 mm) on one IK start. A drag of 0.1 mm keys 8 to 9 controls."
5. "Body control turned 30 or 90 deg in IK, hand drag: 4.71 and 29.34 mm ... (puppet limits)."
   Corrected: "In IK the hands do not turn with the body control. Turned 30 or 90 deg, each hand hangs 35 or 222 mm short of its IK target, and a hand drag misses 4.71 or 29.34 mm. Opening all puppet limits does not change it (27.62 mm). Same cause as the foot gap."
6. "Chest drag ... miss median 9.44 mm (the spine's limit box stops it; same at rest)."
   Corrected: "Chest drag misses 9.4 mm on every start. The puppet skeleton itself stops short; opening every limit leaves 9.44 mm. Cause in the solver, not isolated."
7. "Knee turned 30 deg on X (back-bent) or Z ... Both are puppet limit clamps."
   Corrected: "The puppet's knee is a one-way hinge. A back-bent or off-axis knee cannot be read; the result is the same with every limit opened (82.58 / 23.90 mm)."
8. Section D: "In every one of those starts the foot hangs short of its IK target, and the rig alone moves it by the same amount."
   Corrected: "In the IK starts among them ... The 82.58 and 49.1 mm rows are FK knee starts (hinge read), not gaps."
9. "FK fit ... Cause not isolated." and "Part of the rise may be that earlier stop. Not isolated."
   Corrected: "FK fit: caused by the 4.1 same-basis skip; with it off the v3 number returns, more updates do not help. IK fit: caused by the earlier stop, which the same skip sets off; with 10 updates or with the skip off the v3 number returns."
10. Method text: the patches are numbered the other way round in the code; the copy also changes the recorded test-file hash and line endings (harmless).

## 10. Is version 4.1 fit for animator use on this rig?

No. It no longer damages what the animator made: offsets, body turns and keys past 180 degrees survive real drags, on every frame. That was the v3 blocker, and it is gone. What stops it now, in the order an animator would meet it (the order is my judgement from how common the pose is; the numbers are measured):

1. A planted IK foot slides on a hips or chest drag whenever the foot is not exactly on its IK target: heel roll 84 mm, toe pivot back 55 mm, side roll 36.5 mm, body rolled or tilted in IK 13 to 50 mm, pelvis moved up in IK 30 mm, target out of reach up to 91 mm. Heel contact happens in every walk. The rig alone does the same, but a puppet tool that pins feet must not let them slide.
2. The chest drag stops 9.4 mm short on every start I ran.
3. A pelvis turned more than about 26 deg against the chest: hand drags miss 8 to 57 mm; with such keys, other frames move 146 to 214 mm.
4. IK arms with the body turned or tilted: hands hang short of their targets; hand drags miss 5 to 29 mm (more on keyed shots).
5. An IK/FK switch between 0 and 1: hand drags miss 22 to 65 mm.
6. Back-bent or off-axis knees and elbows: a hips drag moves a planted foot 24 to 83 mm; dragging such a limb in the other mode, 15 to 125 mm. Some body tilts in IK block the hips drag entirely.
7. Drift over many drags: not checked here; the report gives 92 to 395 mm.

## 11. Not tested

- Drift, the magnet and the rest of the kit's solver-only rows.
- The modal operator with real mouse events, undo, a window, GPU, timings.
- NLA, drivers on written channels, slotted actions shared by several objects.
- Scale on controls, gained controls (the rig has none), `live_lengths`.
- Real quaternion or axis-angle controls: this rig has none; I switched modes in memory, as the tester did.
- Hand drags with the left hand and foot drags with the right foot; drags at frames other than 11 and 13.
- Which limit blocks the hips drag in N4; why the sub-threshold press in N6 writes a pole; why the chest drag stops 9.4 mm short.
- Other subjects or rigs.

## 12. Files

All inside this review folder.
- `scripts/`: `run.sh` (runner), `rvlib.py` (measurement library), `cases.py` (starts and drags by group), `attrib.py` (cause checks), `fitcheck.py`, `smallest.py`, `armgap.py`, `diag_tiny.py`, `diag_touchik.py`, `probe_axes.py`, `analyse.py` and `agg.py` (compare v3 and 4.1 outside Bforartists).
- `out/<tag>/`: results as JSON (and `.npz` arrays of the final mesh and joints for the v3 / 4.1 comparison); `out/<tag>.log`. Tags: `v3_a`, `v41_a` (groups clean, fkloc, body, hips2, roll), `v3_b`, `v41_b` (mixed, combo, keyed, partial, flip), `v3_rm`, `v41_rm` (rotmodes), `attrib_v3`, `attrib_v41`, `attrib_v41_wide`, `v41_wide_clean`, `armgap`, `small_v3`, `small_v41`, `diag_tiny`, `diag_touchik`, `fit_*`, `probe_axes`.
- `out/cmp_<group>.txt`: every pair, v3 against 4.1, and the rows where 4.1 is worse. `out/agg_*.txt`: per-start summaries.
- `frozen/v41/`, `frozen/v3/`: byte copies of the frozen kits (hash-checked). `rig/`: rig copy, map copies.
