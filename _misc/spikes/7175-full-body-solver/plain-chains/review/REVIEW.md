# Review of "Plain chains: can a user drag-pose a rig that has no control rig?"

8 December 2026. Independent review of `PLAINCHAIN_REPORT.md`. All numbers here come from my own scripts in `review\scripts\`, run headless
(`-b --factory-startup -t 1`, fresh user resources under `review\`, no autoexec, no window) with `review\run.sh`. They import the frozen kit
(`code\puppet.py`, solver), the tester's `auto_map` and `PlainRig` (the objects under review) and open the tester's subject files read-only.
Joints are read straight from the pose bones, the mesh from the evaluated depsgraph. Results are in `review\out\`, logs in `review\logs\`.
"Miss" = distance of the dragged joint from the cursor target on the rig after release. All distances in mm, world space.

## 1. Verdict

**The headline answer "yes, with three failures" does not hold as stated.** The measurements behind it reproduce: the dragged joint lands
within 0.6 mm, the rig matches the solved puppet within 0.003 mm, keys survive save and reload exactly. But:

1. Those numbers need a change to the kit's write path (the tester's `PlainRig`). With the frozen kit the same drags miss by up to 80 mm (A), 580 mm (C1), 227 mm (C2).
2. The test measured only the dragged joint. On the biped, every hand drag bends the spine and hips: with both feet pinned the head moves 20 to 929 mm (median 402 mm) on my 14 targets and 202 to 772 mm (median 586 mm) on the tester's own 12 targets. With nothing pinned the body does not slide; it pivots about the held hips and the feet swing 107 to 1008 mm.
3. There are more failures than three: repeated drags do not come back (head top 354 to 1163 mm off after one out-and-back, 1065 to 1508 mm after 50), quaternion bones spin between keys as well (1402 to 1802 mm), non-uniform object scale breaks every touch (100 to 564 mm), a second root bone cannot be dragged, a 0.01-scaled character misses by 8 to 31 % of its height.
4. "No hand input" is true for the map only. The pins that keep the feet still were named by hand. The pins generated from the bones let the feet move 3.9 to 31 mm during hand drags.

For simple chains (C1 arm, C2 tail) the answer holds with changes: fit within 0.2 to 3.3 mm inside reach, touch 0.000 mm, exact keys, plus the
key spin (now also on quaternion bones) and the lost location offset. For the biped it does not hold without body rules that are not in the bones
(and the one set of hand-typed rules I tried did not fix it, section 4.1).

## 2. Tester's number against mine

| Cell | Tester | Review | Review file (`out\`) |
|---|---|---|---|
| A drag fit, 12 targets, feet pinned, miss max (median) | 0.45 (0.33) | Same 12 targets regenerated with the tester's seed: 0.45 (0.33). My 14 targets (far side, 97 to 110 % reach, behind back and head, floor, knee, mouth, hip): 0.61 (0.24) | `s1_drag_A_base-tester12_feet.json`, `s1_drag_A_base_feet.json` |
| A, head moved during those drags (not reported) | not measured | Tester targets 202 to 772 (median 586). My targets 20 to 929 (median 402) | same |
| A drag fit, nothing pinned, miss max | 0.37 | 0.37 (tester targets), 0.41 (mine). Feet moved 237 to 902 (tester targets), 107 to 1008 (mine) | `s1_drag_A_base*_none.json` |
| A drag fit with generated pins (no hand input) | not run | Miss 0.62 max; feet moved 3.9 to 31.3 (median 14.7) | `s1_drag_A_base_gen.json` |
| C1 drag fit, base pinned, max (median) | 0.80 (0.61) | Inside reach: 0.21 to 2.39 (median 0.80), 2.39 at exactly 100 % reach. 105 % reach: 34.7 (geometry). Swing 180 deg round the base: 0.62 | `s1_drag_C1_base_base.json` |
| C2 drag fit, base pinned, max (median) | 0.38 (0.23) | 0.19 to 3.33 (median 0.42), 3.33 at exactly 100 % reach; curl to the base 0.36; swing 180 deg 0.47 | `s1_drag_C2_base_base.json` |
| Puppet vs bones after write, max | A 0.0021, C1 0.0001, C2 0.0002 | A 0.0028, C1 0.0003, C2 0.0002 | `s1_drag_*_base_*.json` |
| Frozen format ("strict"), drag miss max | A 56.4, C1 490.7, C2 not run | A 80.2 (median 16.2), C1 579.9 (median 253), C2 226.8 (median 73) | `s1_drag_*_strict_*.json` |
| Touch, A, starts without a moved location | 0.0003 | 0.000 to 0.001 on 9 starts: arm and spine turned, root turned 45 and 170 deg and moved 269 / 424 mm, root leaned 30 deg and lowered 200 mm, kneel, bones scaled 1.15 / 1.3, arm 100 deg on two axes | `s2_touch_A_base.json` |
| Touch, A, location moved with G | 22 to 49 (the moved distance) | 40.0 and 30.0: exactly the moved distance; the location channel is set to 0 | same |
| Touch, C1 / C2 | 0.0004 / 0.0002 | 0.000 / 0.000 (C1 root turned 50 deg and moved 50 mm, root 200 deg, twist 120; C2 curl, root moved) | `s2_touch_C1_base.json`, `s2_touch_C2_base.json` |
| Touch, strict | A 78.7, C1 597.2 | A 67.7 to 191.2 (root turned 30 to 170 deg), C1 69.3 to 597.2, C2 66.4 to 302.1 | `s2_touch_*_strict.json` |
| Keys after save and reload, joints / mesh | 0.000000 | 0.000000 / 0.000000 on A, C1, C2, quaternion and all-Euler (3 drag poses keyed at frames 1, 11, 21; new process, factory startup, no tool code) | `s3_keys_reload_*.json` |
| Pin slip between 2 keyed poses, one foot pinned, small hips move | 12.3 (poses differ 159) | 15.1 (poses differ 180) | `s7_slip_base.json` |
| Same, hips down 287 mm | 44.3 | 50.8 (Euler bones 54.3) | `s7_slip_base.json`, `s7_slip_eul.json` |
| Keys past 180 deg, in-between error | Euler 70 to 1760; quaternion 0.0 | User turns a bone 150 then 210 deg with R, keys, the tool touches, re-key: Euler 1402 to 1802; **quaternion also 1402 to 1802** | `s4_cross_*_user.json` |
| Straight chain dragged along its axis, base pinned | stall: 209.6 (C1), 269.5 (C2) | Reproduced exactly on the axis (209.62, 269.51). With the cursor 1e-10 m off the axis: 0.81 | `s1b_axis_*.json`, `s1d_axis_offset_C1.json` |
| C4 root drag, limb B pinned, reachable targets | 34.8 max; "5.12 likely" | Default solver 1.4 to 80.3 (median 52.4) on 12 reachable targets; same drags with the rule `hold_dragged` off: 0.14 to 0.74 | `s8_holddrag_c4.json` |

## 3. Statements that are wrong or too strong, with corrected wording

1. Short answer, "the solver and the write-back work on plain bones (sub-millimetre drag fit ...)". Correct to: "With a change to the kit's write plan (the root bone written once, rotation and location together), the dragged joint reaches its target within 0.6 mm and keys round-trip exactly. With the frozen kit the same drags miss by up to 80 mm on the biped and 580 mm on the arm chain. The fit numbers say nothing about the rest of the body: on the biped a hand drag moves the head 20 to 929 mm with both feet pinned."
2. Short answer, "Three things do not work". Correct to: "At least eight things do not work" and add the new failures of section 4.
3. Table row 1, "hand input: none". Correct to: "none for the map. The test named the foot pins by hand (ankle, toes, tip, plus ankle orientation). The pins the generator makes (leaf bone, its parent, tip) leave out the ankle; with them the feet move 3.9 to 31 mm during hand drags."
4. Section 4, "12 random targets inside reach (25 to 92 % of the chain ...)". Correct to: "12 targets drawn at 25 to 92 %; the drawn ones are 26 to 79 % of reach (154 to 465 mm from the shoulder), all from the T-pose. None is near full reach. One lies inside the neck of the rest mesh, two more within 15 and 39 mm of the surface."
5. Row "Drag root, nothing pinned: all joints move 80" is true for a root drag only. Add: "A hand drag with nothing pinned does not slide the body: the hips stay within 0.4 to 4 mm and the body pivots about them, the feet swing 107 to 1008 mm."
6. Section 8, "Quaternion bones (A, B, C): 0.0 mm". Correct to: "0.0 mm only because the test's quaternions had w >= 0. When the user turns a bone past 180 deg with R, Blender keeps the quaternion continuous (w < 0 here). A touch rewrites it with the opposite sign, and the keys then spin the long way: 1402 mm (C1), 1801 mm (C2, A hips)." This is the second half of defect 5.3 (quaternion sign).
7. Section 10, "Keys on Euler bones past 180 deg spin between keys: 70 to 1760 mm". Correct to: "Keys on any bone turned past 180 deg spin after a touch, Euler or quaternion: 70 to 1802 mm." Add: "Euler values within -180..180 are kept: a middle-axis angle of 91 to 135 deg is written back unchanged (0.0 mm in-between change, `s4b_euler_mid_*.json`). A drag that swings a chain from 150 to 210 deg did not cross 180 on any single bone (the solver split the turn) and gave 0.0 mm (`s4_cross_*_drag.json`)."
8. Short answer and section 9.3, "a perfectly straight chain dragged exactly along its own axis does not move at all". Correct to: "... does not move only when the cursor lies on the axis to the last bit. 1e-10 m off the axis the drag reaches the target (0.81 mm). In a viewport this needs a view aligned with the chain and a mouse move along one pixel row (not checked in a window)."
9. Sections 6.1 and 10, C4 root drag: "Section 5.12 of the findings (targets near or beyond reach) is the likely explanation". Wrong. Correct to: "The cause is the solver rule that a dragged ball joint keeps its press orientation (`hold_dragged`, preset `press_e`). It stops the root bone from turning, so the root head can only move on a sphere round the pinned limb. With the rule off, the 12 reachable targets miss by 0.14 to 0.74 mm instead of 1.4 to 80 mm."
10. Section 10, "Section-5 defects that did not apply ... 5.13 (drift)". Wrong: it was not run. Correct to: "5.13 applies and is larger on the plain map: one hand drag out and back leaves the head top 354 mm (in front) or 1163 mm (across the body) from where it was; after 50 cycles 1065 and 1508 mm. Hips down and back: 32 to 34 mm. Tail tip out and back: 26 to 37 mm."
11. Section 6.2 / 10, "A pin does not hold between keys: 12 to 45 mm". Correct to: "12 to 51 mm with one foot pinned; 31 mm for a two-foot crouch of 158 mm and 65 mm for one of 310 mm. It drops to 10 / 22 mm with keys every 10 frames, 5 / 12 mm every 5, 1.5 / 3.7 mm every 2, and 0.01 mm with a key on every frame."
12. Section 10, "Location offsets ... 22 to 49 mm". Fine as numbers. Add: "The same loss on any unconnected bone, also a child placed 50 mm off its parent's tail (30 mm loss for a 30 mm move, `s5_struct_off.json`)."
13. Section 2 item 2 ("size ... a guess") is harmless at world scale 1 and 2 (my runs), but the solver works in absolute metres: at object scale 0.01 it misses 1.5 to 5.8 mm on an 18.5 mm character (section 4). State the guess and this limit together.

Attributions I checked and that hold: the lost location is 5.1 (the location channel of every rotation-written bone is set to 0; the loss equals the move exactly). The strict-map root loss is 5.2 (the root's quaternion goes back to identity; change = sin(angle/2), e.g. 0.383 for 45 deg). The Euler spin is 5.3 (the value is rewritten into -180..180, e.g. 210 deg becomes -150 deg).

## 4. New failures found

### 4.1 The body follows every hand drag (A)
Both feet pinned (ankle, toes, tip and ankle orientation), hand tip dragged from the T-pose, measured on the rig.
- My 14 targets: hand miss 0.12 to 0.61 mm; head moved 20 to 929 mm, median 402 mm; single spine joints bend up to 70 deg; joints outside the dragged arm move up to 1444 mm. Only "arm out and down at 100 %" stays calm (head 20 mm).
- Tester's 12 targets: head 202 to 772 mm, median 586 mm. A 300 mm hand move bends the spine 19 deg and moves the head 202 mm.
- Nothing pinned: the hips stay (0.4 to 4 mm), the body pivots, feet swing 107 to 1008 mm (median 451 mm).
- Hand-typed body rules copied from the reviewed Auto-Rig Pro map (hips stiffness 20, spine 8, neck and clavicles 3, hips orientation hold, spine share group): head median 518 mm on the tester's targets instead of 586; one drag (floor) then misses 11 mm. Cause not isolated.
- Files: `s1_drag_A_base_feet.json`, `s1_drag_A_base-tester12_feet.json`, `s1_drag_A_base_none.json`, `s1_drag_A_base-*rules_feet.json`.

### 4.2 Repeated drags do not return (A, C2)
Each cycle = two separate drags (out, back to the start place), pose re-read from the rig at each press. The dragged joint comes back within 0.2 mm (hand) or 2.6 mm (tail), the rest does not.
- A hand out in front and back: largest joint drift after 1 / 5 / 10 / 25 / 50 cycles: 354 / 796 / 933 / 1029 / 1065 mm (head top).
- A hand across the body and back: 1163 / 1373 / 1447 / 1509 / 1508 mm.
- A hips down 160 mm and back: 32 to 34 mm (knee). C2 tail: 26 to 37 mm (tail4).
- File: `s6_drift_A.json`, `s6_drift_C2.json`.

### 4.3 Chest drag with both feet pinned (A)
Spine2 joint dragged. Misses 1.6 mm (bow 250 mm), 2.7 (down 200), 8.1 (back 100), 12.2 (side 120), 15.1 (forward 150), 48.0 (up 50: the straight legs cannot rise; likely geometry). Feet hold (0.002 to 0.12 mm). The hips move 10 to 39 mm. "Chest down 200 mm" is made by folding the spine (104 and 90 deg at two spine joints), the knees move 42 mm. Turning `hold_dragged` off does not change these misses (`s8_holddrag_chest.json`). Cause not isolated. File: `s6_chest_A.json`.

### 4.4 Quaternion bones spin between keys too
See section 3 item 6. C1 1402 mm, C2 1801 mm, A hips 1802 mm in-between error; the mesh at the touched frame changes 0.0 mm. Files: `s4_cross_C1_base_user.json`, `s4_cross_C2_base_user.json`, `s4_cross_A_base_user.json` (and `_eul_` for Euler, same sizes).

### 4.5 Non-uniform object scale breaks everything (A)
Armature object scaled (1, 1, 1.3) or (1.3, 1, 1), mesh parented. A touch from the rest pose moves the mesh 112 / 100 mm; the worst start 230 / 564 mm. Drags miss 40 to 421 mm (median 220 / 225 mm); the rig is 199 to 486 mm from the solved puppet; pinned feet move up to 55 mm. Likely cause (from reading the code, not isolated): the kit divides the object matrix by the cube root of its determinant and treats the result as a rotation, which is only true for uniform scale. This is not defect 5.7 (bone scale). Files: `s2_touch_A_nuz.json`, `s2_touch_A_nux.json`, `s1_drag_A_nuz_feet.json`, `s1_drag_A_nux_feet.json`.

### 4.6 Object scale 0.01 (A)
The whole character 18.5 mm tall. Drags miss 1.5 to 5.8 mm (median 4.0 mm), 8 to 31 % of the height; the solved puppet misses by the same amount, so it is the solver. Fits the earlier finding that solver weights must be relative to size (not isolated here). Scale 2 works (miss 0.3 mm max, touch 0.001 mm). An import-style rig (bones 100 times longer, object scale 0.01, same world size) works like the base subject. Files: `s1_drag_A_s001_feet.json`, `s1_drag_A_s2_feet.json`, `s1_drag_A_imp_feet.json`, `s2_touch_A_*.json`.

### 4.7 A second root bone cannot be dragged (A plus an unparented deform "Prop" bone)
No crash. The map lists two roots; the puppet places the second one 1795 mm from the real bone. Hand drags are not affected (0.17 to 0.32 mm). Dragging the prop's tip does nothing on the rig: miss 112 and 261 mm, the full drag distance. File: `s5_struct_tworoot.json`.

### 4.8 Generated pins do not hold a foot
See section 3 item 3. Feet move 3.9 to 31.3 mm (median 14.7 mm). File: `s1_drag_A_base_gen.json`.

### Cases that passed
- Non-deform parent above the root and a non-deform helper bone between forearm and hand (C1), user-posed: touch 0.000 mm, drags 0.35 to 0.61 mm (`s5_struct_nd.json`).
- Child bone unconnected, head 50 mm off its parent's tail (C1): drags 0.37 to 0.64 mm; only the G move is lost (`s5_struct_off.json`).
- All bones in XYZ Euler (A, C1, C2): drag, touch and key round trip identical to quaternion; no flip for a middle-axis angle past 90 deg.
- Bones scaled with S: kept, touch 0.000 mm.

## 5. What a pin slip between keys means for animating without IK

Measured on A with the tool's own keys (Bezier, default), both feet pinned while each pose is made (`s7_slip_*.json`):

| Hips move between the two keys | Keys every 20 frames | every 10 | every 5 | every 2 | every frame |
|---|---|---|---|---|---|
| 158 mm crouch | 30.8 mm | 10.2 | 5.2 | 1.5 | 0.01 |
| 310 mm deep crouch | 64.5 mm | 21.6 | 11.8 | 3.7 | not run |

On the keyed frames the feet hold to 0.003 to 0.009 mm. Between them nothing holds them. In plain words: on a rig with no IK, a foot that must stay on the floor stays there only on the frames the tool keyed. To keep the slide under about 2 mm the animator needs a key every second frame, which is baked animation: any later change of timing or of one key brings the slide back (the earlier round measured 103 mm after a retime). Euler bones give the same slip (within 4 mm). So plain-bone posing suits poses and key poses, not contact-heavy motion (walks, crouches, hands on props) unless the tool keys densely or the file gets IK.

## 6. Not tested

- B (Rigify meta rig), C3 (lamp) and C4 beyond the root drag were not re-measured.
- No window, no real mouse drag, no undo. The axis stall in a real viewport is not checked.
- Pole direction, hinge typing, joint limits, the bell-shaped tail bend: not re-checked.
- Causes not isolated: the body sway of 4.1, the chest misses of 4.3, the non-uniform scale of 4.5 (code reading only), the 0.01-scale miss of 4.6.
- Body penetration (hand through torso) was not measured; only the target positions were checked against the rest mesh.
- Real imported game skeletons (FBX/BVH with their own rest poses and roll), rigs with IK constraints, shear, negative scale.
- Speed was only logged: 12 ms per move on A, 6 ms on C1 and C2 (headless, solver only).
- Noise between repeated runs: each script was run once; the solver is deterministic for a given start.

Faults in my own scripts, found and set aside: the "root bone turned" column in `s8_holddrag_c4.json` measures the rest orientation and means nothing; the "worst joint" in `s2_touch_*.json` is the first joint that reached the maximum, not a cause.

## 7. Files

- `review\run.sh` runner; `review\scripts\`: `rvlib.py` (measuring and drag helpers), `variants.py` (scale, Euler, import-style variants made in memory), `s1_drag.py`, `s1b_axis.py`, `s1c_axis_after.py`, `s1d_axis_offset.py`, `s2_touch.py`, `s3_keys_make.py`, `s3_keys_check.py`, `s4_cross.py`, `s4b_euler_mid.py`, `s5_struct.py`, `s6_drift_chest.py`, `s7_slip.py`, `s8_holddrag.py`, `s9_inside.py`, `probe.py`.
- `review\out\`: result json per test (names in the tables), generated maps in `out\maps\`, key reference positions `s3_keys_*.npz`.
- `review\blends\rt_*.blend`: the keyed files used for the reload check (small).
- `review\logs\`: one log per run.
