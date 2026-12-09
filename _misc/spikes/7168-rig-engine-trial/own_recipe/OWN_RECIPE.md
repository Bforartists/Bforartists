# Own recipe v2 (option 1, "our own light part recipes kept as plain data")

Task #7168, engine table entry "own". Replaces the first recipe (`own_recipe/v1_first_build/`, called v1 here).
Everything below was built and measured in this folder. Timings were not taken (see `TIMING_COMMANDS.txt`).

## Summary

- A part is a JSON file (`recipes/leg.json`, `arm.json`, `spine.json`, `neck_head.json`). One builder (`build_rig.py`, 408 lines) turns recipe + landmarks into an armature and binds the source mesh with automatic weights. The builder has no limb-specific code. It does contain a small expression language (vector helpers) and a few generic steps (pole angle fit, mesh cut, bind). Where the data approach strained is listed in section 7.
- Leg v2: 22 bones (6 deform), 15 constraints, 0 drivers. Arm v2: 14 bones (5 deform), 10 constraints. Whole biped (spine 3 joints, 2 legs, 2 arms, neck, head): 74 bones (27 deform), 50 constraints, 0 drivers (14 with the slider variant). File sizes 61 to 97 kB.
- Constraint/driver hops, parents free (harness_v2 rule, target at most 4): leg 4 (median 3), arm 3 (median 2), biped 4 (median 3). Deform bones over 4 hops: 0 in every file. Rigify for comparison (from the review): leg 9, biped 13. Blender depsgraph serial steps: leg 8, arm 6, biped 8 (Rigify leg 20, biped 30; own v1 leg 5, arm 3).
- Every behaviour defect found in the review is gone, measured with the same moves on both rigs (section 4): knee distance from the pole plane 0.0 mm in all moves (v1: 105 to 161 mm; Rigify 0.0); FK keys do not move the IK pose (0.0 mm; v1 40.0 mm); toes stay on the floor in a forward roll at 30 and 80 degrees (toe tip 22.0 and 20.7 mm; floor is 0; v1 sank to -23.5 and -50.8 mm); IK to FK and FK to IK pops are 0.02 and 0.05 mm when the FK or IK controls are first set from the visual pose using nothing but the pairs listed in the recipe (Rigify: IK to FK 0.0 mm, FK to IK 27 mm with the same generic copy, probably because Rigify's IK shrinks its bones by 2 to 4 percent, not isolated).
- The IK/FK switch: zero-driver build has no slider; the animator keys 4 influences per leg (3 per arm), one per deform bone. One custom property and 4 drivers per leg (3 per arm) make it one slider. The drivers add no hops (a property read is a leaf) and change no behaviour number; they add 1 property and 4 drivers per leg.
- Cost of the features that are still missing (section 5): bendy segments instead of twist bones lower the hop count by 1 and remove 2 bones and 2 constraints per limb; a two-parent switch for the IK foot adds 1 bone, 1 constraint, 1 property, 2 drivers and 1 hop (5, over budget; bendy segments pay for it, 4); knee and ankle tweak controls add 2 bones, 4 constraints and 1 hop (5).
- Not done: timings (commands only), mesh weight quality, anything outside the leg_single / biped_light landmarks.

## 1. Recipe format

Four JSON kinds, all plain data:

- `recipes/<part>.json`: `landmarks` (names the part needs), `derive` (named vectors as one-line expressions), `bones`, `pose` (pose-bone settings such as IK limits), `constraints`, `props`, `drivers`, `fit`, `snap`.
- `specs/<subject>.json`: which parts, which recipe file each uses, how each landmark name maps to a bone of the source rig (`head('DEF-thigh.L')`, `tail(...)`, `mid(...)`, `mhead(...)` for metarig bones), side suffix, sockets, which mesh vertices to bind.
- `patches/*.json`: add, remove or change recipe entries (used for the cost experiments in section 5).
- The builder runs inside Bforartists with the Rigify split file of the subject loaded (it only supplies the landmarks and the mesh; the output holds no Rigify data, no text, no widgets).

Leg landmarks: hip, knee, ankle, ball, toe tip, heel. Arm: shoulder, elbow, wrist, hand tip. Spine: 4 points (3 bones). Neck/head: 3 points. Fitted to the deform bones of `rigify__leg_single` (hip, knee, ankle, ball, toe tip from the DEF bones; heel from the metarig heel bone, a landmark that is not a deform bone) and of the left and right limbs, spine, neck and head of `rigify__biped_light`.

Bones of the leg (names have a side suffix in the biped):

| group | bones | constraints |
|---|---|---|
| FK controls | fk_thigh, fk_shin, fk_foot, fk_toe (a chain, no constraints) | 0 |
| IK chain (not keyed by anyone) | ik_thigh, ik_shin (IK, chain 2, pole, hinge only: IK Y and Z locked, X limit 0 to 160 degrees), ik_foot_m (child of ik_shin, Copy Rotation of ik_ankle) | 2 |
| IK controls | ik_foot (the foot control), foot_roll (child, X rotation = roll), ik_leg_pole, ik_toe | 0 |
| roll pivots | mch_tip, mch_heel, mch_ball nested under ik_foot; each reads foot_roll with one Transformation constraint (tip 60..180 -> 0..120, heel -90..0, ball 0..60); ik_ankle (the IK target) under mch_ball; ik_toe under mch_heel so the toe does not follow the ball pivot | 3 |
| deform / result | DEF-thigh, DEF-shin, DEF-foot, DEF-toe each with Copy Transforms FK (influence 1) then Copy Transforms IK (influence = switch) | 8 |
| twist | DEF-thigh.twist (Copy Rotation of DEF-shin Y, local, 50 %), DEF-shin.twist (Transformation: DEF-foot Z rotation to Y, 50 %) | 2 |

The result of the two blend constraints is a linear mix of the FK and IK matrices, so a half switch value gives a pose between the two.

The arm is the same without roll pivots, toe and the Z twist (the hand continues the forearm axis, so both twists are Copy Rotation of the next bone's Y).

Rest check (built into the builder): every deform bone is at its rest place to 0.001 mm (leg) and 0.004 mm (arm, biped 0.005 mm), with the IK pole angle found by a search (-90 degrees for all limbs here).

Mesh: the engine meshes' own vertices (leg: 138; biped: 666; arm: the 127 vertices of the biped mesh that belong to the left arm), bound with Blender's automatic weights to the deform bones, modifier stack copied from the engine file (Armature with Preserve Volume off, Subdivision with viewport and render off, levels 1/2). Checked by reading both files.

### Snap data (what an operator needs)

`snap` in each recipe lists, with no other knowledge:

- IK to FK: pairs `[FK control, result bone]`: `fk_thigh <- DEF-thigh, fk_shin <- DEF-shin, fk_foot <- DEF-foot, fk_toe <- DEF-toe`. The operator writes each result bone's visual matrix into its FK control, parent first.
- FK to IK: `ik_foot <- fk_foot` (through the IK target `ik_ankle`), `ik_toe <- fk_toe`, roll control set to 0, and the pole control placed at the FK knee, pushed out along the direction from the hip-ankle line by the pole's rest distance. The matrix rule is `M_control = M_source @ R_via^-1 @ R_control` (R = rest matrices).
- Parent switch (section 5): the same idea with the Armature constraint's targets and weights listed.

I wrote this operator as about 40 lines in `test_behaviour.py` (`snap_ik_to_fk`, `snap_fk_to_ik`); it reads only the lists above. So yes: an operator that knows nothing but "which bone copies from which" (plus the zero list and the pole rule) does it. It gives 0.0 mm for IK to FK on all rigs including Rigify. For FK to IK it gives 0.05 mm (leg) and 0.012 mm (arm) on the own rig and 27 mm / 15 mm on Rigify (cause not isolated; see section 4).

## 2. Budget (harness_v2.py, sha256 66dd189c..., sections A, B, D)

`results/h_own2__*.json`, `results/variants/h_*.json`. Rigify and v1 numbers are from the review and the first harness report.

| | Rigify leg | own v1 leg | **own v2 leg (zero / slider)** | Rigify biped | **own v2 biped (zero / slider)** | own v2 arm |
|---|---|---|---|---|---|---|
| bones / deform | 49 / 6 | 16 / 6 | **22 / 6** | 222 / 35 | **74 / 27** | 14 / 5 |
| constraints | 50 | 6 | **15** | 209 | **50** | 10 |
| drivers (custom props) | 19 (9) | 0 | **0 / 4 (1)** | 113 (39) | **0 / 14 (4)** | 0 / 3 (1) |
| hops, parents free, max (median) | 9 (9) | 3 (2) | **4 (3)** | 13 (12) | **4 (3)** | 3 (2) |
| deform bones over 4 hops | 6 of 6 | 0 | **0** | 25 of 35 | **0** | 0 |
| depsgraph serial steps max (median) | 20 (17.5) | 5 (4) | **8 (7)** | 30 (23) | **8 (5)** | 6 (5) |
| text blocks / widgets | 1 / 18 | 0 / 0 | **0 / 0** | 2 / 80 | **0 / 0** | 0 / 0 |
| drivers that work with scripts off | 19 of 19 | - | **4 of 4** | 113 of 113 | **14 of 14** | 3 of 3 |

Constraint types, leg: Copy Transforms 8, Transformation 4, Copy Rotation 2, IK 1. The v2 leg has no constraint that needs Python; the file has no text block.

Which requirement costs which hop (leg; the longest path found by the harness is `DEF-thigh.twist -> DEF-shin -> (parent) DEF-thigh -> ik_thigh -> ik_ankle (IK chain) -> (parents) mch_ball, mch_heel, mch_tip -> foot_roll`):

1. Twist bone reads the next result bone (one twist bone per segment): 1 hop.
2. IK/FK blend (result bone reads the FK and IK bone): 1 hop.
3. The IK solve (chain depends on its target and pole): 1 hop.
4. Foot roll (pivots read the roll control): 1 hop. Parent links in between are free.
5. A drivers-based switch costs 0 hops: the property read is a leaf and sits beside the path, not on it. That is why the zero-driver and the slider builds have the same 4.

Arm: twist, blend, IK solve = 3 (no roll).

Cheapest design that stays at 4 with a parent switch (built, `leg_bendy_parent_switch`): bendy segments replace the twist bones (frees hop 1) and the parent switch takes it back. It gives up discrete twist bones (see section 5 for the twist profile it gives instead). Without bendy segments, a two-parent switch is 5 hops. Another way to stay at 4 would be to rotate the three roll pivots by hand instead of by one roll control (frees hop 4); not built, and it removes the single roll control.

## 3. IK/FK switch: zero-driver build against slider build

| | zero drivers | one property + drivers |
|---|---|---|
| what the animator keys | influence of the IKFK constraint on each of 4 DEF bones per leg (3 per arm); 14 for the biped | one number `ik` (0 = FK, 1 = IK) on the foot control (hand control for an arm) |
| extra file content | none | 1 custom property per limb, 4 drivers per leg (3 per arm), type Sum, one variable, no script |
| hops, depsgraph steps, rest pose, every behaviour number in section 4 | identical | identical |
| where the value lives | Bone Constraints tab of four bones | Bone tab of the foot/hand control |

Both builds are in `blend/`: `own2__*__zero.blend` and `own2__*__drv.blend`. The pop fix (copying the pose first) is the same in both builds.

## 4. Behaviour: Rigify against own v2 (and v1 as a negative control)

Same moves on both, `test_behaviour.py` with an adapter per rig (`configs/adapter_*.json`; bone names are data, the script has none). Results: `results/behaviour/*.json`. The Rigify leg is `rigify__leg_single.blend` (pole on, IK mode, stretch 0); the Rigify arm is the left arm of `rigify__biped_light.blend`. Moves are in world space, applied about the control's own origin. Own v1 leg was run with the same script on the old file: it reproduces the review's numbers (105.3 mm side move, 147.2 mm roll, toe tip -23.5 and -50.8 mm, FK leak 40.0 mm), so the test is sensitive.

Leg (mm unless noted):

| test | Rigify leg | own v1 leg | **own v2 leg** |
|---|---|---|---|
| knee distance from pole plane: up 0.15 / forward 0.15 / sideways 0.10 | 0.0 / 0.0 / 0.0 | 0.8 / 14.3 / 105.3 | **0.0 / 0.0 / 0.0** |
| ... foot turned 30 deg (yaw) / rolled 20 deg / pitched 25 deg | 0.0 / 0.0 / 0.0 | 132.7 / 147.2 / 11.1 | **0.0 / 0.0 / 0.0** |
| foot follows the control orientation (error, deg) | 0.0 | 0.0 | **0.0** |
| forward roll 30 deg: ankle z / ball z / toe tip z (rest 85 / 22 / 22) | 151.9 / 22.0 / 22.0 | 149.1 / 19.0 / -23.5 | **149.1 / 22.0 / 22.0** |
| forward roll 60 deg | 184.2 / 22.0 / 22.0 | - | **173.3 / 22.0 / 22.0** |
| forward roll 80 deg | 181.6 / 22.0 / 22.0 | 192.5 / 32.9 / -50.8 | **192.5 / 49.7 / 20.7** |
| roll back 30 deg (heel rock): ankle / ball / toe tip | 97.9 / 119.1 / 161.6 | - | **98.1 / 119.1 / 161.6** |
| FK key 30 deg on any FK control, IK on: deform bones moved | 0.0 mm, 0.0 deg | 40.0 mm, 30.0 deg | **0.0 mm, 0.0 deg** |
| IK to FK pop, no copy / copy first | 156.2 / 0.0 | 136.4 / 0.7 | **136.6 / 0.02** |
| FK to IK pop, no copy / copy first | 841.2 / 27.2 | 841.3 / 163.6 | **841.3 / 0.05** |
| ... FK pose with extra twist, copy first | 27.2 | 163.6 | **0.05** |
| stretch off, target 0.15 up (reachable): segment scale y | 0.963 | 1.0 | **1.0** |
| stretch off, target 0.10 beyond reach: short of target / scale | 69.8 / 1.034 | 99.1 / 1.0 | **100.0 / 1.0** |
| stretch on, target 0.15 up: scale; 0.30 beyond: short / scale | 0.963; 0.2 / 1.351 | 1.0 (no stretch) | **0.963; 0.2 / 1.353** |
| pole flip, 3 sweeps through and under the hip: largest knee jump per 5 cm step (deg) / largest distance off the pole plane | 0.0 / 0.0 | 59.4, 85.4, 18.2 / up to 252.7 | **0.0 / 0.0** |

Notes on the leg:

- Forward roll: in 30 and 60 deg the ball stays on the floor and the toe stays flat in both rigs. At 80 deg Rigify keeps the ball at 22.0 and rolls no further on the ball; own v2 passes 60 deg to the toe-tip pivot, so the whole foot pivots on the toe tip: ball 49.7 mm, toe tip 20.7 mm (1.3 mm lower than rest, nowhere near the floor). Neither sinks. The two behave differently past 60 deg; which one an animator wants is not decided here.
- Roll back (heel rock): equal to 0.2 mm at -30 deg. At -80 deg own 95.7 mm ankle against Rigify 65.9 (the heel pivot clamps at -90 on the own rig; Rigify's lower ankle at -80 not examined).
- The segment shrink at reachable targets is the solver's own: Blender's built-in IK stretch shrinks the bones to 96.3 % at 0.15 m up (any non-zero IK stretch value gives the same, checked for 0.1 to 0.001, `results/exp_stretch_values.json`). Rigify has the same number (0.963). Rigify with stretch off still shrinks 3.6 % and stretches 3.4 % beyond reach. Own v2 with stretch off does neither (scale 1.0, falls short of an unreachable target by the full overshoot).
- FK to IK with copy on Rigify (27.2 mm leg, 14.9 mm arm) comes from my generic copy, not from the rig: after the copy the Rigify IK segments are at 0.977 scale where the FK chain has 1.0. I did not run Rigify's own snap operator (it lives in the file's text block and scripts are not run here) and did not confirm the shrink as the only cause.

Arm (left arm of the biped; moves pulled in so the target is reachable, as the biped arm is rest-straight):

| test | Rigify arm | **own v2 arm** |
|---|---|---|
| elbow distance from pole plane, 6 moves (in+up, in+forward, in+down, yaw 30, roll 30 about the arm axis, pitch 25) | 0.0 in all | **0.0 in all** |
| FK key 30 deg, IK on: deform bones moved | 0.0 | **0.0** |
| IK to FK pop, no copy / copy first (mm) | 197.2 / 0.0 | **197.2 / 0.0** |
| FK to IK pop, no copy / copy first | 397.2 / 14.9 | **397.2 / 0.012** |
| stretch off, reachable: scale y | 0.965 | **1.0** |
| stretch on, 0.30 beyond: short / scale | 0.12 / 1.543 | **0.12 / 1.546** |
| pole flip, 3 sweeps: largest jump per 5 cm step (deg) | 0.02, 0.04, 0.0 | **0.0, 0.0, 0.0** |

In the biped file the same tests were run on all four limbs (`results/behaviour/own2_biped_*.json`): knee/elbow distance from the pole plane 0.0, FK leak 0.0, IK to FK copy 0.016 mm (leg) and 0.001 mm (arm), FK to IK copy 0.05 and 0.012 mm, pole sweeps 0.0 jump. The moves were not mirrored for the right side.

What the test does not show: pole flip is zero everywhere I swept, so it does not separate the rigs; I did not search for a configuration where the legacy solver does flip (target on the line hip-pole, far beyond reach).

## 5. What it still lacks, and what it costs to add

Measured by building it (patches in `patches/`, files in `blend/variants/`, harness A/B in `results/variants/`). Counts are per limb against the slider build of the same limb (leg 22 bones / 15 constraints / 4 drivers / 1 property / 4 hops; arm 14 / 10 / 3 / 1 / 3).

| feature | built | bones | constraints | drivers | properties | max hops | what was measured |
|---|---|---|---|---|---|---|---|
| Bendy segments instead of twist bones (leg) | yes | -2 | -2 | 0 | 0 | 3 (-1) | 4 vertex groups instead of 6; twist along the shin for a 30 deg foot turn: 0 to 22.4 deg across 8 segments (twist-bone version: 0 then 15 in two steps) |
| Bendy segments (arm) | yes | -2 | -2 | 0 | 0 | 2 (-1) | forearm: 0 to 26.3 deg across 8 segments for a 30 deg hand turn; upper arm 0 to 26.3 for a 30 deg forearm turn (twist bones: 0 then 15). Handle type Tangent and Relative gave identical numbers |
| Parent switch for the IK foot, two parents (leg) | yes | +1 (a body control) | +1 (Armature, 2 targets) | +2 | +1 | 5 (+1); 2 of 6 deform bones over 4 | foot follows the second parent (0.0 mm when parent 0, full move when 1); at weights 0.5 each target weighs 0.5. Without keeping the transform the foot pops 141.4 mm when the body control is 141 mm away. Copying the foot control's matrix after the switch does not help (141.4 mm), because the Armature constraint is applied on top of it. A copy that knows the constraint's targets and weights (`basis = rest^-1 * T^-1 * wanted`, T = weighted sum of target matrices) leaves 0.001 mm |
| Same, with bendy segments | yes | -1 | -1 | +2 | +1 | 4 | within budget: 21 bones, 14 constraints, 6 drivers |
| Tweak control at knee and ankle (leg) | yes | +2 | +4 (Stretch To x3, Copy Location x1) | 0 | 0 | 5 (+1); 1 of 6 over 4 | moving the knee tweak 50 mm moves the shin head 50.0 mm, the shin's twist half 25 mm, the foot and toe 0.0; nearest mesh vertex 50.05 mm. Ankle tweak: shin twist tail 50 mm, everything else 0.0. Needed one data change: DEF-foot is parented to root (it was a child of DEF-shin, which would form a cycle with the tweak). No hip tweak built |
| Stretch switch | tested with the constraint boolean | 0 | 0 | 0 (1 driver + 1 property for a slider; not built) | 0 | 0 | one value per limb (`use_stretch` on the IK constraint); no usable on/off blend: any non-zero stretch shrinks 3.7 % when the target is reachable (same as Rigify) |
| IK/FK snapping | data in the recipe | 0 | 0 | 0 | 0 | 0 | needs an operator (about 40 lines); see section 1 |

Not built, estimates are mine and are not measured:

- Foot rock (side tilt) and heel spin: about +3 bones and +2 constraints, 0 drivers, +0 hops if nested like the roll pivots.
- Hip tweak, FK limb follow, hiding the controls of the inactive mode (collection visibility keyed, or 1 driver per collection), custom shapes (widgets: 1 object per control), 10-segment B-Bone tuning (ease, curve in/out), toe IK/roll beyond 60 deg to match Rigify, other limb types (digitigrade, paw, wing), clavicle and shoulder bone in the body, pelvis and breast deform bones, fingers, face.
- The body's spine is 3 plain FK joints, neck and head FK: no IK, no stretch, no follow settings, no hip or chest controls other than the spine bones.

## 6. Whole body from parts

`specs/biped_light.json` assembles: spine (3 FK joints) + neck/head + leg x2 + arm x2 for the landmarks of `rigify__biped_light`. File `blend/own2__biped__drv.blend` (and `__zero`): 74 bones (27 deform), 50 constraints, 14 drivers (0), 4 custom properties, 666 vertices bound to 27 vertex groups. Max hops 4 (median 3), 0 deform bones over 4, depsgraph steps 8 (median 5). A check run with every control keyed moved the evaluated mesh 492 mm between two poses and the harness found no control without effect (timings of that run discarded). Rest error of all deform bones 0.005 mm. Weights are automatic and were not inspected; the biped mesh has parts with no bone of ours (shoulder/clavicle, pelvis, breasts), so those parts took the nearest bones: quality not checked.

How parts connect: a part names its sockets in the recipe (`"sockets": {"hip": ...}`) and uses `"@hip"` as the parent of the bones that attach there (FK chain root, IK chain root, upper deform bone). The spec fills each socket with a host bone of another part (`leg_L: hip -> spine_1`, `arm_L: shoulder -> spine_3`, `neck_head: base -> spine_3`); an unfilled socket falls back to `root`. A socket needs only three things:

1. a name;
2. the list of part bones that take it as parent (in the recipe, by the `@name` marker);
3. a host bone in the spec.

No positions are needed because every part is built from landmarks of the same body. Other things the assembly needed:

- Part-unique bone names (a side suffix `{s}`, and `ik_leg_pole` against `ik_arm_pole` after a clash in the first build).
- A `shared` flag for bones several parts declare (`root`); the first definition wins.
- Controls that must not follow the body (IK foot, hand, poles) are parented to `root`, not to a socket. In a real body that is the thing a parent switch would change.
- The host bone is a plain parent; hops are not affected (parent links are free). The spine bones are FK deform bones themselves, so a socket on them adds no constraint.
- Limbs of both sides use the same recipe with the landmark mapping changed (`{S}` = L or R). The right side reads the right-side bones of the source rig; there is no mirroring logic.

## 7. Where "a part is data" strained

- Positions are expressions over landmarks (`norm`, `cross`, `mid`, `ground`). That is a small expression language inside the data. It is evaluated by the builder with no limb names in it, but the recipe author must know vector geometry.
- The pole angle is found by a numeric search in the builder (`fit`), because it cannot be written as a closed formula in the recipe. The builder also derives the bend direction and hinge axis from the three limb landmarks and stops on a perfectly straight limb (v1 had the same rule). It is generic code, but it is code, not data.
- Bone axes: every bone's local X is aligned with the hinge, set by the `x` field and `roll_from`; the foot axis is not perpendicular to the hinge, so a roll is fitted, not exact.
- Some knowledge is only in numbers: the 60 degree ball/toe split and the heel clamp of the roll, the 0.55 pole distance, the 8 B-Bone segments, the Z-to-Y twist rule for the shin (the foot does not continue the shin axis). They do not scale with foot size automatically.
- Parts that need another part's bones by name (tweak patch asks `DEF-foot` to change parent) are expressed as patches; the patch format (add, remove, set) is builder logic of about 25 lines.
- Constraint types differ in how targets are written (Armature has a target list); the builder has one special case for it. Drivers needed one special case (`rig.driver_add` with the full path); a driver on a constraint's own path failed in the first build.
- The snap operator is code even though its input is data.
- Subject-specific work stays outside the recipe: landmark mapping, the arm's mesh cut, the metarig heel.

## 8. Not checked

- Any timing. `TIMING_COMMANDS.txt` has the lines; a sequential pass is still to run. Harness sections E (save and reload) and F (plain Blender) were not run on the v2 files either.
- Weight quality, shape of the mesh at the knee, elbow and under the bendy segments (only the segment twist angles were read), viewport drawing.
- Rigify's own snap operator (needs its script).
- Subjects other than `leg_single` and `biped_light` (landmark mapping for digitigrade, quad, wing, hand, foot, head was not written).
- Any search for a pole flip beyond the sweeps in section 4.
- Mirrored moves on the right side (the same world moves were used on both sides).
- A rebuild test (regenerate after a landmark edit): the builder makes a new file from landmarks and keeps no action or settings; the time was not measured and no regenerate-in-place was tested.

## 9. Files

- `recipes/leg.json`, `arm.json`, `spine.json`, `neck_head.json` (parts), `specs/leg_single.json`, `arm.json`, `biped_light.json`, `patches/*.json` (cost experiments).
- `build_rig.py` (builder), `build_all.sh`, `build_variants.sh`, `run.sh`, `run_harness.sh`, `run_behaviour.sh`.
- `blend/own2__{leg_single,arm,biped}__{zero,drv}.blend`, `blend/variants/*.blend` (60 to 97 kB each).
- `test_behaviour.py` (+ `configs/adapter_*.json`), `test_variants.py`, `scripts/` (source dumps, stretch experiment, table helper).
- `configs/h_own2__*.json`, `configs/h_variant_*.json` (harness configs), `harness_v2_copy.py` (byte copy of `method/harness_v2.py`, sha256 66dd189c2e8fdd181565ad74d14bd2468806311134bf383f2a966b68eb09f87f).
- `results/` : `h_own2__*.json` (harness A, B, D), `behaviour/*.json`, `variants/*.json`, `build/*.build.json` (builder reports), `exp_stretch_values.json`, `src_*.json` and `ctrl_*.json` (source rig dumps).
- `TIMING_COMMANDS.txt`.
