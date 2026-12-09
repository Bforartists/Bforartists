# Review of the puppet mode v3 engine run: Rig Creator human template, light biped

8 December 2026. Independent check of `v3_engines\rigcreator\ENGINE_PUPPET.md`, its map and its claims, with my own scripts (`review\scripts\`, output in `review\out\`). The tester's result files were read only to find which start a number came from; every number below is from my own runs.

How it was run:
- Frozen kit: a byte copy in `review\frozen\` (20 of 20 `FREEZE.txt` lines OK before and after). Used only as the thing under test.
- Rig: a byte copy of `split\rigs\rigcreator__biped_light.blend` in `review\rig\` (same sha256 as the source, `410b9cf0...`). Never saved over. Two small saved copies with keys (`review\tmp\cross_*.blend`, 350 KB each) for the cross-open test.
- Maps: a byte copy of the tester's map (`review\rig\map_tester.json`, sha256 `b26759e5...`, the hash in the tester's result files) and two review variants: `map_spine1.json` (the tester's map plus one line: `spine1` written by `rot_spine_DOWN.001`) and `map_ik.json` (that map plus IK limbs, for the add-on state only).
- Headless only: `-b --factory-startup -t 1`, own user resources and temp under `review\tmp\`, no autoexec. No process I did not start was touched.
- Add-on on: enabled with `--addons` from the earlier review's private extension folder (read only, nothing copied, nothing written there). Its property group was read and set from my scripts; no add-on operator was called. The IK runs use a wrapper of my own (`scripts\wrap_kit.py`, `scripts\rcswitch.py`) that runs the frozen kit scripts unchanged and adds one thing: a limb switch read and written through the object's property group.

Units: mm on the rig's deform bones or on the evaluated mesh, unless stated. Character height H = 1788 mm. Hand drag 0.06 H (107 mm) forward, hips drag 0.05 H (89 mm) down, as in the kit.

## Verdict

The tester's numbers reproduce: touch 0.0051 mm over 78 starts, pinned feet 0.004 to 1.23 mm, hand miss median 3.00 / max 17.7, hips max 86.8, memory, keep, drift and rig drift all match to the digit when the frozen kit is rerun on my copy. Two of the four headline conclusions do not hold. First, `spine1` does have a control: `rot_spine_DOWN.001`, a visible Torso control that turns spine1 (and the pelvis below it, which its own control then corrects). With that one line added, `check` has 0 problems, the "hips pivot" error goes from 35.9 to 0.006 mm, the FK fit from 32.7 to 0.015 mm, the hand miss median from 3.0 to 0.03 mm, and the skinned mesh p95 from 35.6 to 8.6 mm. The pivot of the pelvis control is a real rig fact (130 mm, 0.073 H, at the pelvis top), but it costs nothing: the body control corrects it. The 35.9 mm was the unwritten spine1. Second, "with the add-on the same map cannot drive it" is only the default state: the switch is an object property group that a script can read and set; set to FK, the tester's map gives identical numbers with the add-on, and with an IK map and a small wrapper (about 45 lines, outside the kit) the IK state drives as well as Rigify does (touch 0.007 mm on 155 starts, pinned feet 0.45 mm within limits, IK fit 30.3 mm as found against Rigify's 28.3). The cost is portability: a shot keyed in IK with the add-on is 152 to 447 mm off on every frame when opened without it, and a shot keyed in FK without the add-on is 482 to 1108 mm off when opened with it. The "clean damage tests" are clean only because the start generator never uses what this rig's animators use: the location of four FK controls (touch 31 to 33 mm), a turned body control (touch 26 to 96 mm with the tester's map), scale (pinned feet up to 26 mm in a drag), 39 of the 46 visible controls the map does not write, and keys past 180 degrees (a quaternion key written with the wrong sign: 1.4 m of spin between keys). The hips failure (86.8 mm) is a straight-knee lock in the puppet, not the toe clamp the tester named.

## What holds

| claim | tester | mine | how |
|---|---|---|---|
| touch, 78 starts, add-on off | mesh 0.0051, rig 0.0077, control 0.00003 mm / 0 deg; old write loses over 1 mm on 34 | 0.0051 / 0.0077 / 0.00003 / 0.0; 34 (worst 277.9) | kit rerun `out\kit\` |
| pinned, hand / hips, within limits | 0.004 / 0.006 | 0.004 / 0.006 | kit rerun |
| pinned, beyond limits | 0.072 / 1.23 | 0.072 / 1.23 | kit rerun |
| target miss hand / hips (median, max) | 3.00 / 17.7; 1.33 / 86.8 | 3.003 / 17.70; 1.327 / 86.76 | kit rerun |
| memory | 1 of 9 edits used the remembered pose, worst 0.010 mm | same; the one edit (`root_rotation` moved 0.2 m) moves no joint (its location does nothing), so using the remembered pose is right | kit rerun; `audit_off.json` |
| keep | 22 / 7; 0.26 / 2.34 / 2.70 | 22 / 7; 0.26 / 2.34 / 2.70 | kit rerun |
| drift, 200 cycles (hand / hips / foot / chest) | rest 92.0 / 29.9 / 128.6 / 32.9; crouch 64.0 / 0.4 / 16.1 / 8.1; reach+crouch 307.4 / 0.7 / 18.8 / 8.1 | 91.99 / 29.91 / 128.63 / 32.90; 64.03 / 0.35 / 16.10 / 8.13; 307.39 / 0.75 / 18.79 / 8.13 | kit rerun |
| rig drift (remembered / re-read) | hand 51.9 / 52.7, foot 16.1 | 51.88 / 52.71, 16.10 / 16.14 | kit rerun |
| FK fit, tester's map | joint max 32.7, angle 16.7 deg, worst `spine1`; mesh 49.5 / p95 35.6 | 32.69, 16.75 deg (`spine1`, twist 6.0, swing 15.7); 49.46 / 35.57 | kit rerun |
| written controls | 21 FK + `Root_hip`, all quaternion, 3 with Copy Rotation | same (`audit_off.json`) | audit |
| elbow axis correction | 11.0 deg, applied | needed: elbows are straight in T-pose | kit `check` |
| with the add-on, FK controls dead in the stored state | "every fit fails by 100 to 1000 mm" | 14 of the 21 FK controls move no joint (all arm and leg FK controls); the 7 torso, neck and head controls still work | `addon_probe` |
| the hips control pivot | 0.072 H from the joint | 130.1 mm = 0.073 H; the axis passes through the pelvis tail and the control's own head (the waist point) | `audit_off.json`, `PIVOT` |

## What changes (my number against the tester's)

| item | tester | mine |
|---|---|---|
| `spine1` has no control | rig fact, "its rotation is dropped on write" | map fault. `rot_spine_DOWN.001` (collection Torso, shaped, visible) turns `def_spine.002` by 1.0 on all three axes about the spine2 head. It also carries the pelvis and legs, but the writer writes their own controls after it (depth order), so the world rotation of every joint comes out right. Map with that line: `check` 0 problems (tester: 2) |
| hips control 35.9 mm off in `check` | "the rig's own pelvis control turns about a point 130 mm away", rig fact | 0.006 mm with spine1 written. The pivot is real but the body control's correction absorbs it. The 35.9 mm came from the unwritten spine1: the puppet turns the whole upper body with the pelvis, and without spine1 the rig cannot follow |
| FK fit joint max / angle | 32.7 mm / 16.7 deg | 0.015 mm / 12.2 deg (spine1 map). What remains is spine1 twist only (see causes) |
| skinned mesh, max / p95 | 49.5 / 35.6, "caused by the control-less spine joint" | 36.5 / 8.6 (spine1 map). The rest is the eyes: they aim at a target that stays in place when the head moves (up to 36.5 mm in a reach, 17.6 in a crouch with joints 0.006 mm off) |
| hand target miss median / max | 3.0 / 17.7 | 0.033 / 15.3 (spine1 map); within limits max 0.69 (tester's map: 12.2) |
| hips miss 86.8 mm "toe joint clamped by 11 deg" | toe clamp | not the toe: opening the toe changes nothing (86.76 to 86.76). The knees of that start are bent backwards past straight; the puppet's knee range (0 to 150) reads them as exactly straight, and from an exactly straight knee the solver does not bend the leg. Both knee controls turned -10 deg from rest: 89.1 mm; -5 deg: 1.47. Knee range opened: 62.2 |
| "the rig maps for FK only" | true | true for the format; with a switch path the IK state maps too (below) |
| "with the add-on the same map cannot drive it" | dead controls, 100 to 1000 mm | true in the stored state. Set to FK through the property group (what the add-on's panel does), the same map gives the same `check` as add-on off: 2 problems, 35.9 / 16.46 / 0.008 / 0.007 mm, rest 0.005 mm. Touch: see "Add-on on" |
| touch "clean" | 0.005 mm | 0.005 on the kit's starts. On starts the kit never builds: FK control moved 30 mm: 30.8 to 33.3 mm (8 starts); body control turned 30 to 45 deg: 25.6 to 96.1 mm (tester's map); a tweak control moved: up to 22.0 mm |
| pinned feet "0.004 to 1.23 mm" | | on starts the kit never builds: a leg segment scaled 1.15: 13.2 to 26.2 mm; body control scaled 1.1: 8.8; shin stretch tweak moved: 36.9; hip tweak moved: 32.1 |
| touch starts | 78 against 144 to 171 | 78 because no limb has IK (76 IK starts are not built) and the "unwritten controls" probe stops after 12 starts (7 of the 46 visible controls that move a joint). With an IK map: 157 |
| update cost | 7.3 ms, "962 bones and the extra Subsurf modifier" | 4.6 to 5.0 ms (one process of mine running beside, other people's work on the machine); armature alone 5.0 ms, so the mesh costs nothing. The Subsurf modifier is off in the viewport here and on Rigify's light mesh alike. Rigify in the same conditions: 0.83 to 0.89 ms. Ratio 5.5: bones 962 / 222 (4.3), constraints 848 / 209 (4.1), drivers 250 / 89 |
| Euler flips | "not applicable: every written control is quaternion" | the quaternion form of the same defect exists: see N3q |

## Causes of each failure

1. **FK fit 32.7 mm, mesh 49.5 mm, hand miss median 3.0 mm, "hips pivot" 35.9 mm: one cause, the unmapped `spine1`.** On this rig the spine is two chains joined at a stretch segment. The upper body hangs from `Root_hip` through `shoulders` and `rot_spine_UP.*`. The lower body hangs from `Root_hip` through `hips`, `rot_spine_DOWN.001` (pivot at the spine2 head) and `rot_spine_DOWN.002` (pivot at the pelvis top). `def_spine.002` (spine1) copies `cont_spine.002` (a child of the pelvis control) and stretches to `cont_spine.003` (the upper chain). Its direction is set by `rot_spine_DOWN.001`. Written in depth order (`Root_hip`, `rot_spine_DOWN.001`, `rot_spine_DOWN.002`, legs), the world rotation of every joint matches the puppet and the body control puts the pelvis head in place: joints 0.006 to 0.015 mm in `check` and in the FK fit. Measured with the frozen kit and `map_spine1.json` (`out\kit_spine1\`).

   | item (kit, frozen code) | tester's map | spine1 map |
   |---|---|---|
   | `check` problems | 2 | 0 |
   | FK single, hips | 35.88 mm | 0.006 |
   | FK fit reach 0.5 | 16.46 | 0.008 |
   | FK fit joint max (15 poses) | 32.69 | 0.015 |
   | angle max | 16.7 deg (spine1 swing 15.7, twist 6.0) | 12.2 deg (spine1 twist only) |
   | skinned mesh max / p95 | 49.46 / 35.57 | 36.48 / 8.60 |
   | touch, kit starts | 0.0051 (78) | 0.0057 (81) |
   | hand miss median / max; within limits max | 3.00 / 17.7; 12.2 | 0.033 / 15.3; 0.69 |
   | pinned feet within / beyond (hand, hips) | 0.004, 0.006 / 0.072, 1.23 | 0.006, 0.006 / 0.263, 1.80 |
   | body control turned 30 deg, touch mesh | 25.6 to 96.1 | 0.002 to 0.004 (but see N2) |

2. **The spine1 twist that stays (12.2 deg) and part of the mesh error.** spine1's twist comes from `cont_spine.002`, a child of the pelvis control. So spine1 always twists with the pelvis unless the animator uses the `cont_spine.002` tweak, which the map does not write. The puppet's spine1 twists on its own when the solver spreads a reach over the spine. Rig fact (a stretch segment between two chains); the format has no "twist follows the parent" kind. Cost: 10 to 15 mm of mesh around the waist in a full reach.

3. **The rest of the mesh error (17.6 to 36.5 mm) is the eyes.** The deform bones `rot_eye_*` have a Damped Track to `eye_*`, under `subeyes`, which follows `Root_move` in the stored state (its two Copy Transforms are at 0). When the head moves, the eyes keep looking at the same point. The map lists them under the head, so the puppet's skin carries them rigidly. The worst 8 vertices in a crouch with joints 0.006 mm off are all 49 to 69 % weighted to `rot_eye_*`. Rig behaviour, not a fit error (`diag_mesh.log`).

4. **Hips drag that does not move (86.8 and 72.5 mm; also 88.9, 82.7, 80.5 in the IK state).** The puppet's knee is a hinge with a range of 0 to 150 deg of bend. A knee bent backwards past straight is clamped to exactly straight when read. From an exactly straight leg the solver does not start a bend, so the hips stay. Tested: both knee controls turned from rest by -10 / -5 / -2 / 0 / +10 deg: miss 89.1 / 1.47 / 1.38 / 1.33 / 1.07 mm (the rest knee bend is about 5.5 deg, so -10 is 4.5 deg past straight). The kit's `keyed_fk` and `combined_fk_2` starts have knees read straight (shin clamp 4.9 and 7.0 deg). Opening the knee range to -30 deg lowers the miss to 62.2 and 43.1; opening feet, toes or thighs changes nothing (`diag_hips.log`, `diag_knee.log`). Kit cause (read clamp plus a solver that cannot leave a straight hinge). The toe clamp the tester named is a side effect of the same random start.

5. **Hips drag stops at 56.8 mm after a foot tweak (`rot_feet_*` or `cont_feet_*.002` moved up).** The foot is pitched 32.6 deg at press. The ankle rule copied from the Rigify table (-50 to 50 deg) leaves no room for the crouch. With the rule widened to -89..89: 1.33 mm (`diag_feet.log`). The same cause the Mixamo review found; the 2 deg "within limits" split cannot see a start that is near a limit.

6. **Hand misses 14 to 18 mm from a turned clavicle or a keyed start, and 11 to 12 mm from a spine twist (tester's map).** Spine1 again for the twist starts (within limits, 12.2 mm, becomes 0.03 with the spine1 map); the clavicle starts are beyond the puppet's clavicle box (6.6 deg clamp) and stay at 8.6 mm with either map. Read clamp.

## Blind spots of the Mixamo review, probed on this rig (add-on off)

Each start below is made with the rig's own controls, then a zero-length drag on all 22 joints, a hand drag and a hips drag (`scripts\starts.py`, `out\starts_tester.*`, `out\starts_spine1.*`).

| start | n | start's own effect on the mesh | touch mesh, tester / spine1 map | drags (hand miss; pinned feet) | cause |
|---|---|---|---|---|---|
| FK control moved 30 mm: `shoulder_L/R`, `neck`, `head` (up and forward) | 8 | 30.8 to 33.3 | 30.8 to 33.3 / same | hand misses 30.0 to 32.7 after a moved right shoulder | N1: location of every FK control set to zero |
| FK control moved, location has no effect: `rot_spine_DOWN.002`, `rot_spine_UP.002`, `fk_arm_*.002/.003`, `fk_leg_*.002/.003/.004` | 24 | 0.0 | 0.001 | none | free channel that drives nothing |
| body control `Root_hip` turned 30 deg X / Y / Z | 3 | 467 to 520 | 64.9 / 25.6 / 69.3 against 0.004 | hand miss 63.4 / 10.7 / 64.4 against 0.03 to 0.23 | N2, worse without spine1: the turn is reset and nothing can hold it |
| `Root_hip` turned Z 45 and moved 50 mm | 1 | 770 | 96.1 / 0.002 | 93.0 / 0.03 | N2 |
| same, control changes on the spine1 map | | | | `Root_hip` turn reset to 0, its location moves 129 to 191 mm, `rot_spine_UP.001` and `rot_spine_DOWN.001` take the turn | N2 |
| written control scaled 1.15 (19 controls with free scale; `Root_hip` 1.1) | 19 | 14 to 142 | 0.005 max (scale is kept) | pinned feet: shin scaled 26.2, thigh 13.2, body 8.8; hand miss up to 9.5 / 12.0 (shoulder scaled) | scale not in the puppet: segment lengths are the rest lengths, so pins and targets are solved on a different skeleton |
| visible controls the map does not write that move a joint, turned 20 deg or moved 0.05 H | 69 starts, 46 controls | 15 to 628 | over 1 mm on 3: `cont_hip_L/R` moved 22.0, `cont_spine.001` moved 4.0; all others 0.001 to 0.004 | pinned feet: `cont_subleg_*.003` moved (shin stretch) 36.9, `cont_hip_*` 32.1, `cont_spine.001` 18.5, `cont_leg_DOWN_*.002` 8.5; hips miss 56.8 after `rot_feet_*` or `cont_feet_*.002` moved | the puppet has rest offsets and lengths; tweak controls move and stretch joints (cause 5 for the 56.8) |
| keyed (keys at 1 and 21, hand drag at 11, written controls keyed) | see below | | | | |

Keys (`scripts\keep_q.py`, `out\keep_q.log`; tester's map). Baseline: the same drag with all written controls keyed at rest moves other frames by up to 104.8 mm (the drag's own key, by design).

| keys made with the rig's controls | key at 11 against its neighbours | other frames, mesh max | the keyed control's own turn change at other frames |
|---|---|---|---|
| upper arm R spun about X, 160 to 240 deg, quaternion keys continuous (as a turn made in the viewport stores them) | written `(0.174, -0.985, 0, 0)` between `(0.174, 0.985, 0, 0)` and `(-0.5, 0.866, 0, 0)`: opposite sign | 1441.9 | 172 deg at frames 6 and 16 |
| upper arm L spun the same way, the right hand dragged (the left arm only rewritten, not changed) | opposite sign | 1408.7 | 172 deg |
| head turned 150 to 210 deg about Y | `(0, 0, 1, 0)`: w = 0 by chance, no flip | 104.8 (= baseline) | 0.4 deg |
| upper arm 20 to 100 deg (no key past 180) | same sign | 187.5 (the dragged arm) | 11.5 deg (the drag) |
| body control turned Z 0 to 60 deg | rotation set to 0 at 11 | 172.4; legs 114.5 | 33 deg |
| body control spun Z 0 to 400 deg, continuous keys | opposite sign and reset | 2109.3; legs 1853.0 | 160 deg |
| shoulder R keyed moved 0 to 40 mm (a shrug) | location keyed 0 at 11 | 104.8; hand misses 20.1 | |
| `Root_hip` scale 1.0 to 1.1, arm scale 1.0 to 1.2 | scale kept | 110.8, 109.2 | |

With the spine1 map (`out\keep_q_spine1.log`) the same cases give: arm spins 1407.9 and 1448.8 mm (sign flipped), body turn 0 to 60 deg legs 114.2 mm, body spin legs 1882.6 mm, shrug hand miss 20.0 mm. Mapping spine1 cleans the frame of the drag (touch 0.004) but not the keys: the body control's turn is still reset at the drag frame, so the curve on either side changes.

Blender's `Matrix.to_quaternion()` returns w >= 0 (240 deg about X comes back as `(0.5, -0.866, 0, 0)`, a -120 deg turn). The writer's `_set_basis` uses it and does not make the result compatible with the current value. Any written quaternion control whose keyed value is past 180 deg from rest at the drag frame gets the opposite sign, and the curve then turns the long way between keys. The control does not need to be dragged: every control in the plan is rewritten.

## Add-on on

Switch facts (`addon_probe.log`): the limb switches are `RGC_Armature_GrupsProps[0].arm_ik_fk_L/R` and `leg_ik_fk_L/R`, floats, 1.0 IK (the stored value), 0.0 FK. Each drives the influence of the `Copy Transforms.001` constraints on `rot_arm_*` (3) and `rot_leg_*` (4). The property group has 106 properties (follow, stretch, pole, fingers, tongue). From a script it can be read with `getattr` and set with `setattr` while the add-on is registered. Without the add-on the same path does not resolve.

| state | FK controls of the map that move no joint (20 deg turn) |
|---|---|
| stored (IK) | 14 of 21: every arm and leg FK control |
| switch set to 0 through the group | 0 of 21 |
| set back to 1 | 14 of 21 |

Found: after setting the switch from a script and a plain `view_layer.update()`, the armature still shows the old state (0.444 mm at rest, the known rest difference between the two states). An `update_tag()` on the object, or any pose change, brings the new state. Every kit start changes the pose, so only the two rest starts show it (1.40 mm mesh, 0.444 mm rig). A tool that sets this switch must tag the armature.

What an IK map needs (all read from the rig, `map_ik.json`): IK target `ik_arm_*.003` (parent `ik_arm_*.003.001`, which carries the follow Armature constraint), `ik_leg_*` (parent `ik_leg_*.005`); poles `polearm_*`, `poleleg_*`; toe in IK `rot_feet_*` (a toe control that works in both modes). The real IK constraint targets are MCH bones (`ik_subleg_*.001/.002`, two IK constraints per leg), under the foot roll control `rot_ik_leg_*` (Euler, not written). The arm pole switches are named for the other side (earlier review).

Results, frozen kit through the wrapper (`out\kit_on_ik\`, `out\kit_on\`, `out\kit_on_fk\`):

| item | add-on off, tester's map | add-on on, switch set to FK, tester's map | add-on on, IK as stored, IK map (wrapper) | Rigify v3 |
|---|---|---|---|---|
| `check` problems | 2 | 2 (identical numbers: 35.88 / 16.46 / 0.008 / 0.007) | 1: IK crouch with stretch off 8.9 mm | 0 |
| touch starts / worst mesh | 78 / 0.0051 | 78 / 0.0064 (rig 0.0077) | 157 / 0.0074 (155 starts); the 2 rest starts 1.40 (the stale switch above) | 171 / 89.19 |
| pinned feet, hand / hips, within limits | 0.004 / 0.006 | 0.004 / 0.006 (quick starts, 17) | 0.010 / 0.448 | 0.01 / 0.45 |
| pinned feet, beyond limits | 0.072 / 1.23 | 0.072 / 1.023 (quick starts) | 0.263 / 5.248 | 8.83 / 30.02 |
| hand miss median / max | 3.00 / 17.7 | 3.00 / 14.0 (quick starts) | 0.14 / 15.3 (IK starts 0.14 / 0.14) | 0.13 / 11.0 |
| hips miss median / max | 1.33 / 86.8 | 1.33 / 86.8 (quick starts) | 1.33 / 88.9 (IK foot target moved down 143 mm: straight leg, cause 4) | 1.33 / 88.8 |
| IK fit as found (the tool's number), stretch off; chain ratio min | | | 30.28 mm; 13.61 mm; 0.949 | 28.29; 0.52 |
| keep, IK keys: written / changed; legs frame 11 / 5 / 16 | | | 19 / 13; 0.36 / 0.12 / 0.28 | 19 / 14; 0.3 / 0.6 / 0.5 |
| memory | 1 of 9 used (correct) | | foot roll `rot_ik_leg_*` turned: used, 0.006 mm (correct: the test runs in FK, where foot roll does nothing) | |

So: IK targets and poles behave as on Rigify. There is no gap problem as on Mixamo, because the leg IK stretches. The remaining IK fit error with stretch off (13.6 mm at the shins in a crouch) was not isolated (two IK constraints per leg and the pole placement are the candidates).

What the tool would have to support:
- a switch given as an RNA path on the armature object (`RGC_Armature_GrupsProps[0].leg_ik_fk_L`), read and written through `path_resolve`, keyed with `ob.keyframe_insert(<path>)`, and part of the remembered-pose key;
- an update tag after setting it;
- knowing that the path exists only while a third-party add-on is registered, and refusing IK (or warning) when it is not.

What happens to a file driven that way (`scripts\crossopen.py`, `out\cross_*`):

| shot | opened | mesh against the state it was made in, every frame 1..21 |
|---|---|---|
| keyed in IK with the add-on (IK controls, body control, a puppet hand drag at 11 through the IK map, left arm switch keyed IK to FK) | with the add-on | 0.0 |
| same | without the add-on | 152.8 to 446.6 mm on all 21 frames; the switch's F-curve does not resolve |
| keyed in FK without the add-on (FK controls, a puppet hand drag at 11 with the tester's map) | without the add-on | 0.0 |
| same | with the add-on | 482.3 to 1108.0 mm on all 21 frames (the file's stored property values put every limb in IK) |

## Which state each claim applies to

| claim | add-on off (stored constraint state, FK) | add-on on, switch at FK (panel set to FK) | add-on on, IK (what the user gets by default) |
|---|---|---|---|
| touch, pinned, keep, memory numbers above | yes | yes (same `check`, touch 0.0064 on the same 78 starts, pinned identical on the quick starts) | no: the FK map writes dead controls; with an IK map and a switch path, the IK column applies |
| FK fit, hand miss, spine1 cause | yes | yes | spine1 cause yes (the torso is the same) |
| drift, magnet, quality | puppet only, any state | | |
| N1, N2, N3q, scale, tweak controls | yes | yes | N1, N2, N3q apply to the torso, neck, head, body control and (N3q) to IK targets turned past 180 deg (not run) |
| keys made in one state | play right in that state only | | |

A user who has the add-on and works in IK with its panel gets nothing from the add-on-off result unless every limb switch is set to FK, and the FK keys the tool writes are then right only while the switch stays at FK. The add-on-off result is the result for a user without the add-on.

## New defects

| # | defect | number | kit or rig | evidence |
|---|---|---|---|---|
| R1 | Map fault: `spine1` left unmapped although `rot_spine_DOWN.001` turns it. The tester's reading ("no control turns it without the pelvis") is right but does not matter to a writer that writes world rotations in depth order | 32.7 mm FK fit, 35.9 mm `check`, 3.0 mm hand median; with the line: 0.015 / 0.006 / 0.03 | map | `out\kit_spine1\` |
| N1 | FK control locations set to zero by every write (same as Mixamo N1). Here 4 controls carry a location that moves joints: `shoulder_L/R`, `neck`, `head` | touch 30.8 to 33.3 mm; hand miss 30 mm after a shrug; a keyed shrug keyed 0 at the drag frame | kit | `starts_*`, `keep_q` |
| N2 | Body control rotation reset to rest by the translate write (same as Mixamo N2) | tester's map: touch 25.6 to 96.1 mm, hand miss 63 to 93; spine1 map: touch 0.004 but the turn moves into the spine controls and `Root_hip` moves 129 to 191 mm; keyed body turn 0 to 60 deg: legs 114.5 mm at other frames | kit | `starts_*`, `keep_q` |
| N3q | Quaternion keys written with w >= 0 regardless of the curve's sign (the quaternion form of Mixamo N3). A key past 180 deg from rest at the drag frame gets the opposite sign of its neighbours | upper arm keyed 160 to 240 deg: 1409 to 1442 mm at other frames, 172 deg spin; body spin 0 to 400: legs 1853 mm. Also when the control is only rewritten, not dragged | kit (`_set_basis`) | `keep_q` |
| N9 | Scale is kept but not modelled: the puppet uses rest lengths. A scaled segment or body moves the pinned feet during a drag and the target misses | feet 8.8 to 26.2 mm; hand 9.5 to 12.0 mm. 19 written controls have a scale that moves joints (stretch is a normal use of this rig) | kit / format | `starts_*` |
| N10 | Straight-knee lock: a knee read beyond its range is clamped to exactly straight, and the solver does not bend a straight leg | hips drag misses 86.8 / 89.1 mm; the tester's toe attribution is wrong | kit (read clamp + solver) | `diag_hips`, `diag_knee` |
| N11 | `check` measures only joint positions. A twist that moves no joint (upper arm twist in T-pose, spine1 twist) passes | `fk_arm_*.001` passes 0.5 of its twist to the joint bone; spine1 twist 12.2 deg after a fit with 0.015 mm | kit test | `audit_off.json`, fit angles |
| N12 | A switch set from a script needs an update tag before the rig shows it | 0.444 mm at rest; larger in posed states (not measured) | rig plus Blender (registered property group) | `dbg_rest*.log` |
| N7 again | Test generator blind spots, here: no IK starts (76 starts missing, so the add-on default state is never tested), the unwritten-control probe stops at 7 of 46 controls, no location, no body turn, no scale, no keys past 180 deg | the rows above | kit tests | `rig_tests.py` lines 85 to 163 |

## Kit defects against rig-specific ones

| item | kit (any rig) | this rig |
|---|---|---|
| FK control location zeroed (N1) | yes | 4 controls with a working location |
| body control rotation reset (N2) | yes | `Root_hip`; damage without spine1 mapped is much larger because nothing can take the turn |
| quaternion sign (N3q) | yes | every written control is quaternion |
| scale not modelled (N9) | yes | stretch on 19 written controls, tweak controls that stretch limbs |
| straight-knee lock (N10) | yes | rest knee bend only about 5.5 deg |
| copied ankle rule | the Rigify table | foot tweaks pitch the foot 33 deg |
| switch only as a bone property | format | switch in a third-party add-on's object property group; IK impossible in the format |
| spine1 twist coupled to the pelvis | format (no "twist follows the parent" kind) | stretch segment between two spine chains |
| eyes aim at a world target | puppet skin model | `rot_eye_*` Damped Track |
| two stored states, 0.444 mm apart; keys not portable between them | | add-on template |
| stale state after a script sets the switch | | registered property group |
| 46 visible unwritten controls that move joints, 30 of them tweaks (`cont_*`) | format: not described | Rig Creator's deform tweak layer |

## The map, checked by posing

| joint | tester's control | what else an animator could use (visible, turns the joint on its own) | verdict |
|---|---|---|---|
| hips | `rot_spine_DOWN.002` (pivot at the pelvis top) | `hips` (gain 1.5, also turns spine1 by 0.5), `Root_hip` (whole body) | right; gain 1.5 cannot be written relative |
| spine1 | none | `rot_spine_DOWN.001` (bend, carries the pelvis); `cont_spine.002` (twist only, tweak) | wrong: `rot_spine_DOWN.001` should be listed |
| spine2, spine3 | `rot_spine_UP.001`, `.002` | `cont_spine.003/.004` (twist tweaks); `shoulders` (gains) | right |
| neck, head | `neck`, `head` | `cont_spine.006/.007` (twist tweaks) | right; their location moves the head (N1) |
| clavicles | `shoulder_*` | `cont_shoulder_*.001` (twist tweak) | right; their location is a shrug (N1) |
| upper arm, thigh | `fk_arm_*.001`, `fk_leg_*.001` | `root_arm_*`, `root_leg_*` (limb roots, 1.0 on 3 axes) | right for FK; `fk_*.001` passes only 0.5 of its twist to the joint bone |
| elbow, knee | `fk_*.002` (X only) | none | right |
| hand, foot | `fk_*.003` | none | right |
| toe | `fk_leg_*.004` | `rot_feet_*` (works in IK too) | right for FK; `rot_feet_*` is the IK-mode toe |
| body | `Root_hip` | `Root_move` (master), `root_rotation`, `Root_move.001/.002` | right |
| switch, IK | not mapped | `RGC_Armature_GrupsProps[0].*_ik_fk_*`; targets and poles as above | not expressible in the format; a wrapper does it |

## What this rig teaches

What the format could not say on this rig:
- a switch that is an RNA path on the object, owned by an add-on, and that the file stores in two contradicting states;
- that a joint's twist follows its parent (spine1);
- free location on FK controls, the body control's rotation, and scale;
- the deform tweak layer (`cont_*` in the `*_Def` collections): 30 visible controls that move or stretch joints;
- aim constraints on deform bones (eyes);
- that an IK leg has two IK constraints and a foot roll stack between the animator's control and the constraint target.

What a rig description must carry:
- per control: free channels (rotation, location, scale), which joint each channel moves and by how much, in which switch state;
- the hierarchy direction (the lower spine hangs downward from the spine2 head); a writer that works in world rotations and depth order handles it, but the map author must know that the control exists;
- the switch as a path plus the add-on it needs, and the state the file opens in with and without it;
- the eye or aim targets, so the skin check does not count them as error;
- the tweak controls, listed as "not written, moves joints".

Cost of a 962-bone rig: one dependency update is 4.6 to 5.0 ms against 0.83 to 0.89 ms on Rigify (5.5 times), all of it the armature (the mesh adds nothing). The tester's 7.3 ms was measured with more processes running; the cause is the armature, not a Subsurf modifier (it is off in the viewport on both rigs). The write plus update of one drag step in the kit's fit test is 5.4 to 8.0 ms median here (the solve comes on top; the tester's quality run gives 6.6 ms). One step then costs about 12 to 15 ms, under one 60 Hz frame for a single drag, with little room left. It does not change the design, but a 962-bone rig is where a per-step budget starts to matter.

## What an animator would notice

Without the add-on (the tester's map; with `rot_spine_DOWN.001` added where it differs):

| what | number |
|---|---|
| drag a hand: the back and shoulders do not match the puppet | 10 to 33 mm joints, mesh 49 mm; with spine1 mapped 0.015 mm joints, mesh 36 mm (the eyes) |
| a click on a pose with a shrugged shoulder, a moved neck or head | snaps back 31 to 33 mm |
| a click after turning the body control `Root_hip` | the body moves 26 to 96 mm; with spine1 mapped it stays, but the turn jumps into the spine controls and `Root_hip` moves 129 to 191 mm |
| a hand drag on a shot where the body turns (keyed `Root_hip`) | legs 115 mm off at other frames |
| a hand drag on a shot where any control is keyed past 180 deg (an arm windmill, a body spin) | that part spins the wrong way between keys: 1.4 to 2.1 m |
| a drag after stretching a leg or the body with scale | pinned feet slide 9 to 26 mm |
| a drag after using a tweak control (`cont_*`) | usually nothing; hip or shin tweaks: pinned feet slide 32 to 37 mm |
| dragging the hips down with a knee straight or slightly back-bent | the hips do not move (89 mm short) |
| dragging the hips with a foot pitched up 33 deg (foot tweak) | stops 57 mm short |
| a click on poses made with FK rotations only | nothing changes (0.005 mm) |

With the add-on (what a Rig Creator user gets):

| what | number |
|---|---|
| open the file: arms and legs are in IK; the tool (FK map) writes the FK controls and nothing moves | 14 of 21 controls dead, no error |
| set every limb to FK in the panel | the tool then behaves as without the add-on |
| with IK support in the tool (switch path, IK targets, poles) | clicks change nothing (0.007 mm), feet hold 0.45 mm, hand lands 0.14 mm from the cursor; IK fit 30 mm (stretch) |
| send the shot to someone without the add-on | 153 to 447 mm off on every frame |
| open a shot keyed without the add-on | 482 to 1108 mm off on every frame |

## Not checked

- Windowed runs, undo, the operator in a window, GPU.
- The add-on's own operators (IK/FK snap) and update callbacks; only the property values were set. Whether the stale state after a scripted switch change also happens in the UI.
- IK fit with stretch off above 5 mm (13.6 mm): not isolated.
- N3q on IK targets and poles, keys past 180 deg in the IK state, Euler `rot_ik_leg_*` (foot roll) keys.
- Hips miss 88.9 mm from the IK foot target moved down: attributed to a straight (stretched) leg by analogy with cause 4, not isolated.
- The add-on-on FK-state pinned test beyond the quick starts; magnet and quality rows (puppet only, unchanged by the map) were not rerun.
- Fingers and face controls (mapped to hand and head); the other six Rig Creator human bodies.
- Mixed IK/FK limbs and in-between switch values (the switch is a float).
- Timing with no other process on the machine.

## Files

All under `<work>\engines\rigcreator\review\`.

- `REVIEW.md` (this file).
- `frozen\` byte copy of the kit (20 of 20 OK). `rig\` the rig copy, the tester's map copy, `map_spine1.json`, `map_ik.json`, a copy of the Rigify light biped for the timing comparison.
- `scripts\`: `run.sh`, `run_on.sh`, `run_file.sh`, `run_kit_test.sh`, `run_on_kit.sh` (launchers); `rv.py` (helpers); `audit.py` (controls, pivots, what turns each joint); `starts.py` (blind-spot starts); `keep_q.py` (keys, quaternion sign, body turn, location and scale keys); `diag_hips.py`, `diag_knee.py`, `diag_feet.py`, `diag_mesh.py` (causes); `addon_probe.py` (switch, dead controls, IK controls); `wrap_kit.py` and `rcswitch.py` (the switch wrapper); `crossopen.py` (shots opened in the other state); `timing.py`; `dbg_*.py` (small checks).
- `out\`: `kit\` (frozen kit rerun, tester's map), `kit_spine1\` (spine1 map), `kit_on\` (add-on on, checks), `kit_on_fk\` (add-on on, switch FK), `kit_on_ik\` (add-on on, IK map through the wrapper); one log and json per script.
