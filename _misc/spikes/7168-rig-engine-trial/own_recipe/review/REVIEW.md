# Review of the own recipe, version 2 (option 1, task #7168)

Reviewed: `own_recipe/OWN_RECIPE.md`, `build_rig.py`, `recipes/`, `specs/`, `patches/`, `blend/`, `results/`,
`test_behaviour.py`. Nothing under `own_recipe/` outside this folder was changed. The builder `build_rig.py` was run
unchanged for every part the reviewer added. All numbers below come from the reviewer's own scripts in `scripts/`
(results in `out/`, rigs in `blend/`), run on Bforartists 5.4.0 Alpha (build of the `merge-week49` checkout),
background mode, scripts not auto-run, private user resources. Lengths in mm, rig space (feet on z = 0), angles in degrees.

## Verdict

**Version 2 is a fair option 1 entry for what it covers (one human leg, one arm, a light biped), with four claims
changed and two defects added.** What holds:

- **Size and hops.** Leg 22 bones / 15 constraints / 0 or 4 drivers / 4 hops, biped 74 / 50 / 0 or 14 / 4 hops,
  none over 4. Recomputed with the reviewer's own graph code (it gives 9 and 13 for the Rigify leg and biped, the
  same as the harness review). The slider build adds no hop.
- **Behaviour fixed since version 1.** Knee and elbow stay in the pole plane (0.0 mm) in 15 animator poses, on both
  sides. FK keys do not move the IK pose (0.0 mm, all 14 FK controls, both sides). Toes stay on the floor in a forward
  roll. No pole flip in either rig over 1666 reachable foot targets per leg and 466 hand targets per arm. These include
  targets behind the hip, above the hip, across the body and behind the back.
- **A new part costs a data file, not a builder change, for every part tried.** Seven parts were built: a 4-joint
  tail, a digitigrade leg, clavicles, spine controls, 30 finger bones with curl controls, foot bank pivots, and hand
  and foot parent switches. It needed four workarounds (section 4).

What changes:

1. **"Better than Rigify on IK/FK snapping" is withdrawn.** The 15 to 27 mm Rigify error is caused by one setting.
   Rigify's IK constraint has `use_stretch` on, with `ik_stretch` 0.1 on the chain bones. The legacy solver then
   shrinks the segments to 0.977 even when the target is in reach. Rigify's `IK_Stretch` slider does not change this:
   it only drives a Limit Distance on the target. With `use_stretch` off, the same generic copy leaves 0.051 mm on
   Rigify's leg. With `use_stretch` on, the own leg shows **27.216 mm, the same as Rigify**. The own rig is exact
   only because it has no working stretch.
2. **The right-side rows in the tester's report tested nothing for the arm.** The arm targets were moved outward on
   the right side, which is out of reach: the hand stopped 109 to 168 mm short of the target and the arm was straight.
   The reviewer's mirrored poses restore the claim (0.0 mm on the right side).
3. **"Bendy segments save one hop" is an artefact of the hop rule.** B-Bone handles are not counted as hops, but
   they are a serial dependency. Counted as one step each, the bendy leg is 5 and the bendy leg with a parent switch is 6.
   Blender's own dependency graph agrees: 8 serial constraint/IK steps with or without bendy segments, and 10 with the
   parent switch.
4. **The generic snap operator is data plus 2-bone-limb code.** It also fails (122 mm) when the IK control has an
   active parent switch, because it sets the control's matrix without its constraint. It needs only the copy pairs,
   the "via" bone, the zero list and the pole triple from the recipe. But its pole rule is code for a 2-bone limb with
   a pole, and it assumes no stretch.

Defects the tests did not show:

5. **No bank: the foot goes 15.7 to 16.1 mm through the floor at 30 degrees and 36.7 to 37.2 mm at 80 degrees.**
   Rigify stays at 0.0. Fixable as data (reviewer's patch: 4 bones, 4 constraints, 0 hops).
6. **The forearm twist breaks when the wrist is bent.** Turning the IK hand about the forearm, the own forearm twist
   runs backwards between 90 and 105 degrees (-3.6), jumps 26 degrees at 120, and flips (-68) at 165. Rigify turns
   evenly up to 180. With a straight wrist both rigs are even up to the 180-degree wrap.

Also found:

- A heel roll of -80 degrees crushes the foot mesh (shortest edge 3.5 % of rest, against 21 % for Rigify).
- The hip and shoulder regions lose more volume (deep crouch -8.8 % against -4.8 %, leg raised high -6.9 % against
  -1.1 %). The own rig has no pelvis or shoulder bones there.
- **The builder cannot rebuild in place and deletes every action.** A wrapper of about 70 lines rebuilds into the same
  object and keeps the action, keys and switch values. It must also re-create the drivers: replacing the constraints
  removes 4 of 4 drivers.
- **The builder's mesh copy keeps the source rig's weight layer.** A vertex group a user adds later on the own biped
  starts with 38 vertices already weighted (up to 0.915).

**Not proven:** speed (no timing run), weight quality, viewport cost, Rigify's own snap operator (it needs its script),
subjects other than leg, biped, tail and digitigrade, and a rebuild after a renamed bone.

## 1. Findings by importance

### F1. Snapping: the "better" result is Rigify's stretch setting (claim withdrawn)

How it was measured: `scripts/snap_probe.py` re-implements the tester's copy rule. IK to FK copies the result bones
into the FK controls. FK to IK sets `M_control = M_src R_via^-1 R_control`, zeroes the roll and places the pole at the
FK knee. The FK pose is thigh 30, shin 40, foot 20, toe 30 degrees on local X. Error = largest deform-bone head
difference.

| rig, setting | FK to IK copy error (mm / deg) | knee off the FK knee (mm) | IK segment scale after the copy |
|---|---|---|---|
| Rigify leg as in the file (`IK_Stretch` 0) | 27.216 / 3.54 | 27.22 | 0.977 / 0.977 |
| Rigify leg, `IK_Stretch` 1 | 27.216 / 3.54 | 27.22 | 0.977 / 0.977 |
| Rigify leg, IK constraint `use_stretch` off | **0.051 / 0** | 0.05 | 1.0 / 1.0 |
| Rigify leg, chain bones `ik_stretch` 0 | **0.051 / 0** | 0.05 | 1.0 / 1.0 |
| Rigify left arm as is / `use_stretch` off | 14.855 / **0.011** | 14.86 / 0.01 | 0.980 / 1.0 |
| own v2 leg as built (stretch off) | 0.051 / 0 | 0.05 | 1.0 |
| **own v2 leg, `use_stretch` on** | **27.216 / 3.54** | 27.22 | 0.977 |
| own leg with parent switch, foot parented to the moved body control | **122.457** / 14.4 | 80.25 | 1.0 |
| reviewer's digitigrade leg (data-only part, below) | 0.001 / 0 | 0.0 | 1.0 |

So the two suspected causes are one cause. The 0.977 scale comes from the IK chain's stretch setting, not from the
`IK_Stretch` slider. The own rig and Rigify behave the same. The own rig has no stretch that keeps lengths: the tester
measured that any non-zero stretch shrinks by 3.7 %. So "exact snapping" and "stretch" cannot both be had with this
design. A non-shrinking stretch (Limit Distance plus Stretch To) is not built.

What the operator needs (read in `test_behaviour.py`, `snap_ik_to_fk` / `snap_fk_to_ik`, about 37 lines):

- IK to FK: the pairs (FK control, result bone), parent first. Pure data.
- FK to IK: (control, source, via) triples. "Via" is the IK target bone that is rigid to the control when the roll
  is zero. Writing it down needs knowledge of how the foot is built. It also needs the zero list (roll controls) and a
  pole entry (control, hip, knee, ankle).
- The pole rule is code: put the pole at the FK knee, along the bend direction, at the rest distance. It holds for any
  2-bone IK with a pole. The digitigrade leg passed (0.001 mm) because the reviewer's design keeps a 2-bone IK and
  hangs the hock from a heel control. A 3-bone IK would need a different rule.
- It sets controls with `pose_bone.matrix`, which ignores a constraint on the control itself. With a parent switch on
  the IK foot this gives 122 mm. The fix is the "measured" method of F6: read the constraint effect from the evaluated
  bone. It needs no extra data.

### F2. Right side: the tester's arm rows were out of reach; mirrored poses pass

In `results/behaviour/own2_biped_arm_R.json` the right hand stops 109 to 168 mm short of the target in all six moves
(`ankle_to_target_mm`). The same world moves as on the left side push it outward, and the arm is straight. "Elbow off
the pole plane 0.0" is then true but empty. The three right-arm sweeps are also beyond reach. The right-leg rows and the
right-side snap rows were valid (targets reached; snap 0.011 and 0.053 mm).

The reviewer ran 15 poses, each left and mirrored, on the own biped and the Rigify biped (`scripts/pose_probe.py`,
`configs/poses_biped.json`). Results:

- Knee and elbow distance from the pole plane: **0.0 mm in every pose, both sides, both rigs**.
- Mirrored results equal the left ones to 0.1 mm.
- FK leak (`scripts/fk_leak.py`): all 14 FK controls, 30 degrees on each local axis, IK on, feet and hands posed:
  deform bones moved **0.0 mm**.

### F3. Pole flip: no flip anywhere, in either rig (the test does not separate them)

`scripts/pole_search.py`: the IK control goes over a grid of 13 x 13 x 14 points at 10 cm spacing around the limb root
(in front, behind, above, below, across). The pole stays at the rig's own default place, then at one common place.
A point counts when the target is between 15 % and 97 % of the limb length away and the pole is more than 15 degrees
off the root-target line.

| | valid targets (leg / arm, per side) | knee on the wrong side (> 5 deg) | neighbour jumps > 30 deg | targets missed by more than |
|---|---|---|---|---|
| own v2 biped, L and R, both pole places | 1666-1668 / 466 | 0 | 0 | 0.09 mm |
| Rigify biped, L and R, both pole places | 1666-1676 / 466-470 | 0 | 0 | 0.19 mm |

The near-line points (pole within 15 degrees of the line, 14 to 64 per limb) also had no knee on the wrong side. With a
pole target, Blender's IK always sets the chain plane from the pole. A flip needs the pole exactly on the root-target
line, and both rigs share that case. The tester's "pole flip equal" holds, but it is not a distinguishing test.

### F4. Animator poses: the own rig against Rigify on the same body

`scripts/pose_probe.py`. The same world-space control moves go into both rigs: torso, IK feet and hands, poles at the
same absolute places, roll, bank. Rigify is set to IK, pole on, `IK_Stretch` 0. The own mesh is the same 666 vertices
in the same order. Each pose is reached over 10 steps to catch pops. Compared with `scripts/compare_poses.py`
(`out/cmp__own2_vs_rigify_biped.json`). Mirrored poses agree with the left ones to 0.1 mm.

| pose | own vs Rigify: largest vertex difference (region) / median | mesh volume change own / Rigify (%) | shortest edge (ratio to rest) own / Rigify | lowest foot vertex own / Rigify (mm) |
|---|---|---|---|---|
| walk, contact | 99.5 (shoulder) / 5.0 | -3.25 / -2.34 | 0.30 / 0.31 | -1.1 / -0.6 |
| walk, passing | 40.1 (pelvis) / 1.1 | -1.12 / -0.49 | 0.43 / 0.41 | 0.0 / 0.0 |
| deep crouch (torso -0.42 m, lean 25) | 85.1 (pelvis) / 7.6 | **-8.75 / -4.75** | 0.32 / 0.17 | 0.0 / 0.0 |
| leg lifted high, turned out 45 | 150.8 (pelvis) / 0.0 | **-6.93 / -1.10** | 0.51 / 0.56 | 0.0 / 0.0 |
| arm overhead | 82.6 (shoulder) / 0.0 | -0.11 / -0.14 | 0.38 / 0.19 | - |
| arm across the chest | 99.1 (shoulder) / 0.0 | -0.85 / -1.40 | 0.29 / 0.31 | - |
| hand behind the back | 109.4 (shoulder) / 0.0 | -1.44 / -1.48 | 0.38 / 0.43 | - |
| foot roll forward 30 / 80 | 30.1 / 48.8 (thigh) | -0.8 / -0.2; -1.7 / -0.7 | 0.30 / 0.40; 0.20 / 0.28 | -1.1 / -0.6; 0.0 / -0.7 |
| heel roll -30 / -80 | 26.3 / 37.0 (foot) | -0.2 / -0.2; -0.7 / -0.5 | 0.64 / 0.69; **0.035 / 0.21** | 0.0 / 0.0 |
| bank +30 / -30 (own: rotate the IK foot; Rigify: heel control Y) | 24.3 (shin) | -0.2 / 0.0 | 0.71 / 0.73 | **-15.7 / -16.1** vs 0.0 / 0.0 |
| bank +80 / -80 | 93.8 (shin) | -0.9 / -0.3 | 0.30 / 0.54 | **-36.7 / -37.2** vs 0.0 / 0.0 |

Reading:

- **Pops: none in either rig.** In both rigs the largest 10 % step is the first one, from the near-straight rest
  limb. In no pose is a middle step more than 3x the median step.
- **Where the rigs differ most: pelvis and shoulder (85 to 151 mm).** The own biped has no pelvis or shoulder bones.
  Those vertices take the nearest thigh, spine or upper-arm bone. This is also where the extra volume loss of the
  crouch and the raised leg comes from: the largest differences sit there, but the volume was not split by region.
- **Part of the 25 to 50 mm leg differences is Rigify's own shrink.** Its IK segments are 2 to 4 % short in reachable
  poses (F1).
- **Bank is missing in v2.** Turning the own IK foot about its long axis pivots on the centre line, so one edge goes
  into the floor.
  - The reviewer's data-only patch (`patches/foot_bank.json`: two nested pivots read from the roll control's Z
    rotation, at the metarig heel edges) gives +1.8 / +2.3 mm at 30 degrees and -0.55 / +0.23 mm at 80 degrees on
    `leg_single`. Rigify there: +2.3 / +1.8 and +4.0 / +3.8.
  - On the production biped (below) the lowest foot vertex is 0.56 mm in all 8 bank cases, both feet.
  - Cost: 2 bones, 2 constraints per foot, 0 hops (the pivots are nested parents).
- **Heel roll -80 crushes the foot**: one edge at 3.5 % of its rest length (Rigify 21 %). The toe hangs from the heel
  pivot and does not rotate with the foot.

Forward roll past 60 degrees (the tester's open point): both rigs keep the toe on the floor. Rigify stops rolling on
the ball; the own rig pivots on the toe tip. Heel roll at -30 is equal.

### F5. Twist through 180 degrees: the own twist bones fail with a bent wrist

`scripts/pose_probe.py` sweeps. A ring vertex at mid-forearm is tracked around the posed elbow-wrist axis.
Steps are 15 degrees; an even half-twist gives about +7.5 degrees per step.

| sweep | own v2 | Rigify |
|---|---|---|
| IK hand turned about the forearm, elbow bent ~90 deg (wrist bent relative to the forearm) | 7.3 per step up to 75; then 3.2, **-3.6** (runs backwards), **+26.2** (jump) at 90-120; **flip -68.2 at 150 to 165**; again -80.5 at 195 | 5.8-6.6 per step, steady from -165 to 180; flip only at the 180 wrap (-146) |
| FK hand turned, wrist straight | 7.4-7.5 per step; flip at the 180 wrap | 7.8 per step; flip at the 180 wrap |
| FK forearm turned (upper-arm twist) | even; flip at 180 | even; flip at 180 |
| IK foot turned about the shin, -150 to 150 | shin quarter 0.0, half 0.3, three-quarter 7.3 per step (a two-step profile) | 1.4 / 4.8 / 8.7 per step (graded) |

The cause is the twist recipe. `DEF-forearm.twist` copies the hand's local Y rotation with Copy Rotation, which reads
an Euler angle. When the hand is also bent, the Y angle of that Euler set is not the twist. A swing-twist safe recipe
would fix this: Damped Track to the hand, then Copy Rotation, or bendy segments driven by the hand's handle. It would
add one constraint per twist bone; whether it adds a hop was not checked.

### F6. Keep-transform parent switch: confirmed, and a generic operator needs almost nothing

`scripts/parent_switch_probe.py` on the tester's `leg_parent_switch.blend`. The body control is moved 0.1 / -0.05 /
0.05 m and turned 0 or 30 degrees about Z and 15 about X; the foot is posed. Error = foot position mm / rotation deg /
scale.

| switch | no fix | set the matrix after the switch | basis from the constraint's targets and weights | basis from the measured effect (no rig knowledge) |
|---|---|---|---|---|
| root to body, body not turned | 122.5 mm | 122.5 | 0.0005 | 0.0005 |
| body to root | 122.5 | 0.0 | 0.0 | 0.0 |
| root to body, body turned 30 | 231.5 mm / 33.5 deg | 231.5 / 33.5 | 0.0005 / 0 | 0.0005 / 0 |
| root to half-half, body turned 30 | 115.7 / 16.4 | 115.7 / 16.4 | 0.0001 mm / **1.04 deg** / 0.13 % scale | same |

The tester's "0.001 mm" holds (0.0005). The "measured" method takes the bone's evaluated matrix after the switch,
divided by its own channels: `A = M_final M_basis^-1`, then `basis = A^-1 M_wanted`. It gives the same result and needs
to know only **which property switches which bone**. It works for any constraint stack that multiplies from the left
(Armature, Child Of, plain parents), not for IK. So the rig description must hold the property-to-bone link and nothing
more. Constraint targets and weights are optional.

Half weights with a turned target leave about 1 degree: a linear blend of two matrices is not a rotation, and no channel
values can show it. Animators switch 0 to 1, so this matters little. The same method fixes the snap operator's 122 mm (F1).

### F7. Hops: the 4 holds for what was built; a production body lands at 5

The reviewer's own graph code is `scripts/hops.py`. A parent link counts 0. A constraint, an IK chain or a driver
reading a bone counts 1. A driver reading a custom property counts 1 to a leaf. Muted constraints count, because
Rigify mutes its pole IK with a driver. Blender's dependency graph was read with the harness review's
`depth_probe.py` (D1 = serial constraint/IK/driver steps).

- **Slider build:** zero-driver and slider leg are both 4, D1 8. The property read sits beside the path. Counting it
  as a dependency on the property's bone (`ik_foot`, which has no constraints) would still give 1.
- **Cheapest clavicle:** one FK deform bone per side, in the shoulder socket: **+0 hops** (biped stays 4).
- **Hand parent switch:** an Armature constraint on `ik_hand`, root or `spine_3`: arms 3 to **4**, biped stays 4,
  D1 8.
- **Spine with controls:** torso, hips and chest controls; `spine_2` Stretch To chest, `spine_3` copies chest.
  - With the hand switch targeting the chest **control**, arms and fingers stay at 4.
  - With the switch targeting the deforming `spine_3`, the arms and **all 30 finger bones go to 5** (38 of 59 deform
    bones over 4). The hop budget depends on design rules like "attach to controls, not to driven bones". The builder
    does not check them.
- **Foot parent switch:** the legs go to **5** in every body that has it (the tester measured the same on the single leg).
- **Bendy segments:** see "What changes" 3; with handle links counted they save nothing.

### F8. Rebuild: the builder cannot do it; a wrapper can, if it re-creates drivers

`scripts/rebuild_probe.py`.

Setup:
- Keys were made the way a user makes them (`keyframe_insert`) on the own leg (slider build) at frames 1, 10 and 20:
  IK foot, roll, pole, an FK key, and the IK/FK slider. In one copy the slider is keyed (1, 1, 0); in the other it is
  set by hand to 0 and not keyed.
- The edit: the knee landmark moved 10 % along the thigh (`specs/leg_single_knee10.json`), rebuilt with the unchanged
  builder.

| | result |
|---|---|
| the builder itself | always makes a **new** armature and object from the source file, deletes every other object and **every action** (`bpy.data.actions.remove`), and saves a new file. The rebuilt file has 0 actions. "Rebuild keeps animation" is **no** for the builder as written |
| wrapper, in place (same object): swap the armature data, replace the pose constraints and pose settings with the rebuilt ones (retargeted), keep the custom properties | same object; action still assigned; 25 of 25 F-curves resolve; slider value kept (keyed and set-only) |
| ... but | replacing the constraints **deletes the drivers on them: 4 of 4 drivers gone**. At frame 20 (slider 0 = FK) the foot is then 318 mm off, because the slider no longer drives anything |
| wrapper that also re-creates the drivers from the rebuilt rig | 4 of 4 drivers back. IK frames: foot control and foot/toe deform bones 0.0 mm from before; knee 42.5 mm (the edit itself, 10 % of a 0.425 m thigh). FK frame: foot 29 mm (FK rotations kept, thigh longer: expected) |
| weights | kept as they were (fitted to the old proportions) or rebound with automatic weights, which loses any hand painting. Quality not measured |

What "Rebuild keeps animation" needs, built on option 1:

- An in-place rebuild operator (about 70 lines in this probe) that swaps the armature data, replaces constraints,
  re-creates drivers, keeps custom-property values and maps renamed bones. Renamed bones were not tested; F-curves of a
  renamed bone would stop resolving.
- A weight policy.

None of this is in the recipe or the builder now.

### F9. Builder defect: stale weights in the bound mesh

The builder copies the source mesh with bmesh, which keeps the Rigify mesh's deform-weight layer. Automatic weights
overwrite the group indices they create; the rest stay.

- 188 of 666 biped vertices keep 318 entries at group indices 27 to 34, which have no vertex group. In those vertices
  about half of the stored weight sits in these entries.
- The Armature modifier ignores them, so the current poses are not affected (`out/dv__*.json`).
- **A vertex group added later starts non-empty:** a new group on the own biped mesh has 38 vertices weighted, up to
  0.915 (Rigify's `DEF-shoulder.R`). Weight transfer or corrective groups would inherit this.
- Fix: clear the deform layer after the copy (one line).

## 2. "A part is data": the test of option 1

Builder content (`build_rig.py`, 408 lines). Limb knowledge in it:

- The default bone X axis is a derived vector called `hinge`. If a recipe has no `hinge`, the builder silently uses
  world X.
- The only fit is `pole_angle`: a numeric search that matches bone points to landmarks. It is generic enough that the
  digitigrade leg used it unchanged.

Everything else is format handling:

- the expression language (8 vector helpers);
- `{s}`/`{S}` substitution and sockets;
- `shared` bones;
- one special case for Armature constraint targets;
- drivers only of the form "one constraint property reads one custom property";
- patches (add, remove, set);
- the mesh cut and bind, and the clean-up.

The snapping knowledge is outside the builder, in the test file (F1).

Parts the reviewer wrote as data only, with the builder unchanged (`recipes/`, `specs/`, `patches/`):

| part | files | result |
|---|---|---|
| tail, 4 FK joints (`rigify__biped_tail` landmarks) | `recipes/tail.json` + spec | built: 78 bones (31 deform), tail 0 hops, biped still 4 |
| digitigrade leg (`rigify__leg_digitigrade` landmarks: hip, knee, hock, paw, toe tip) | `recipes/dleg.json` + spec | built: 17 bones, 4 deform, 10 constraints, 4 drivers, **2 hops**, D1 6 (Rigify digitigrade: 52 / 7 / 55 / 26 / 10 hops). Rest error 0.0004 mm; knee in the pole plane 0.0 mm in 7 moves; paw on its control 0.0 mm; hock on its target 0.0 mm except when the heel control pushes it out of reach (65 mm); generic snap 0.001 mm |
| clavicle | `recipes/clavicle.json` | built after reordering the spec (below) |
| spine with torso / hips / chest controls | `recipes/spine_ctrl.json` | built |
| fingers: 3 FK joints, and 3 joints + curl control | `recipes/finger.json`, `finger_curl.json` | built, 10 part entries per body |
| foot bank pivots | `patches/foot_bank.json` + 2 extra landmarks per side in the spec | built, works (F4) |
| hand and foot parent switches | `patches/hand_switch*.json`, `foot_switch_torso.json` | built; the switch driver `1 - v` works with scripts off |

What had to be worked around (no builder change, but each is a rule a part author must know):

1. **Part order matters.** A part whose socket names a bone of a later part fails (`KeyError: shoulder.L`). The
   builder parents bones inside the per-part loop. The clavicle spec had to list clavicles before arms.
2. **No mirroring concept.** Both sides use the same recipe with world-fixed axes. The bank patch maps the same
   positive roll-Z to "lift the +X edge", so it banks the left foot outward and the right foot inward. Making it mirror
   needs swapped landmarks plus a side-specific patch that negates the ranges. (This follows from the axes; the
   direction per side was not measured.)
3. **Drivers can drive only constraint properties, with one variable.** Hiding the inactive chain (bone or
   bone-collection visibility), B-Bone properties, or a driver reading two properties cannot be written. Each needs a
   builder change.
4. **New landmarks come from the spec, not the patch.** A patch cannot add derived vectors, so the bank edges and the
   finger hinge had to be written as landmarks or inline expressions.

Other fixed behaviour of the builder:

- every pose bone gets rotation mode XYZ (no quaternion controls);
- constraint targets must be bones of the rig itself (no curve for Spline IK, no external object);
- one finger is one part instance (no repeat);
- no widgets and no collection visibility rules beyond Deform and Mechanism hidden.

Conclusion: for chains, limbs, switches and pivots, **a new part costs a data file**. It costs code for visibility
drivers, mirrored conventions, non-bone targets, widgets, and any snapping rule beyond "2-bone IK with a pole".

## 3. Corrected size and hop table

Hops = the reviewer's `hops.py` (max, median, deform bones over 4). D1 = the harness review's depsgraph count
(serial constraint, IK and driver steps). "+handles" = hops with B-Bone custom handles counted as 1.

| rig | bones / deform | constraints | drivers | hops max (median) | over 4 | +handles | D1 |
|---|---|---|---|---|---|---|---|
| own v2 leg, zero / slider | 22 / 6 | 15 | 0 / 4 | 4 (3) | 0 | 4 | 8 |
| own v2 leg + foot parent switch (tester) | 23 / 6 | 16 | 6 | 5 (4) | 2 | 5 | - |
| own v2 leg, bendy segments (tester) | 20 / 4 | 13 | 4 | 3 (3) | 0 | **5** | **8** |
| own v2 leg, bendy + parent switch (tester) | 21 / 4 | 14 | 6 | 4 (4) | 0 | **6** | **10** |
| own v2 leg + knee/ankle tweaks (tester) | 24 / 6 | 19 | 4 | 5 (3.5) | 1 | 5 | - |
| own v2 biped, zero / slider | 74 / 27 | 50 | 0 / 14 | 4 (3) | 0 | 4 | 8 |
| + clavicles (reviewer) | 76 / 29 | 50 | 14 | 4 (3) | 0 | 4 | - |
| + clavicles + hand parent switch (reviewer) | 76 / 29 | 52 | 18 | **4 (3)** | 0 | 4 | 8 |
| own v2 biped + 4-joint tail (reviewer) | 78 / 31 | 50 | 14 | 4 (3) | 0 | 4 | - |
| reviewer's digitigrade leg | 17 / 4 | 10 | 4 | 2 (2) | 0 | 2 | 6 |
| heavy body: spine controls, clavicles, legs, arms, 30 FK finger bones, no switches | 109 / 59 | 52 | 14 | 4 (2) | 0 | 4 | - |
| ... + foot bank + foot switch + hand switch (to chest) | 113 / 59 | 60 | 22 | **5 (3)** | 4 | 5 | - |
| ... + finger curl controls | **123 / 59** | **90** | **22** | **5 (4)** | 4 | 5 | **12** |
| ... same, hand switch to the deforming `spine_3` | 123 / 59 | 90 | 22 | 5 (5) | **38** | 5 | - |
| Rigify leg | 49 / 6 | 50 | 19 | 9 (9) | 6 | 9 | 20 |
| Rigify digitigrade leg | 52 / 7 | 55 | 26 | 10 (10) | 7 | 10 | - |
| Rigify biped light (no fingers) | 222 / 35 | 209 | 113 | 13 (12) | 25 | 13 | 30 |
| Rigify biped tail | 245 / 40 | 230 | 114 | 13 (12) | 30 | 13 | - |
| Rigify human with fingers (`biped_heavy`) | 410 / 73 | 357 | 193 | 17 (13) | 63 | 17 | - |

The production-like own biped has 30 finger bones, no palm, pelvis or breast bones, and no face. Rigify's human has
palms, pelvis and breasts (73 deform bones).

## 4. What option 1 would cost us to make production-ready

Measured above, for a human with fingers:

- **Size:** 123 bones, 59 deform, 90 constraints, 22 drivers, 8 custom properties.
- **Depth:** hops 5 (the foot parent switch); arms and fingers 4 if every switch targets controls; D1 12.
- **Against Rigify's human:** 0.30x the bones, 0.25x the constraints, 0.11x the drivers, 5 hops against 17.

Still missing; estimates, not built:

| feature | bones | constraints | drivers | hops | note |
|---|---|---|---|---|---|
| swing-twist-safe twist (F5) | 0 | +1 per twist bone (8) | 0 | +0 to 1 | needed: the current twist breaks with a bent wrist |
| hide the inactive chain | 0 | 0 | +8 (collection visibility) | 0 | **needs a builder change** (drivers only on constraints now) |
| FK limb follow (FK root follows chest or world) | +4 | +4 | +4 | FK paths +1 (not the max) | - |
| neck/head rotation follow | 0 | +2 | +2 | head 1 to 2 | - |
| knee/elbow/ankle/wrist tweak controls | +8 | +16 | 0 | +1 (legs 6 with the foot switch) | tester measured +1 on the leg |
| stretch that keeps length when in reach | +4 to 8 | +8 | +4 | about +1 | the built-in stretch breaks snapping (F1) |
| heel spin, toe roll past 60 | +4 | +4 | 0 | 0 | nested pivots |
| pelvis, breast deform bones | +4 | 0 to 4 | 0 | 0 to 1 | the hip/shoulder volume loss (F4) points here |
| widgets | 0 (about 25 shape objects) | 0 | 0 | 0 | builder change |

Realistic production own biped, without a face:

- about **150 to 165 bones, 125 to 150 constraints, 35 to 45 drivers**;
- **5 to 6 hops**, unless something is given up:
  - no foot parent switch, or
  - no tweak controls, or
  - bendy segments, accepting that handle links are not counted.
- That is roughly 0.4x Rigify's human in bones and constraints and 0.2x in drivers, at a third of its depth.
- The "at most 4 hops" goal does not survive the features animators usually keep (parent switches plus tweaks). It does
  survive for the light body.

Code option 1 needs besides recipes (measured or read here):

1. Builder fixes:
   - clear the mesh deform layer (F9);
   - resolve sockets after all parts exist;
   - drivers on any path;
   - per-bone rotation modes;
   - a mirroring rule;
   - widgets and collections.
2. Operators that are code, not data:
   - IK/FK snap: about 40 lines, plus the measured-matrix fix for constrained controls;
   - keep-transform parent switch: about 15 lines, needs only "property X switches bone Y";
   - in-place rebuild: about 70 lines; must re-create drivers and keep property values; renamed-bone mapping not built.
3. A design-rule check in the builder (hop count, switch targets on controls), because the budget breaks silently
   (F7: one target choice moved 38 deform bones to 5 hops).

## 5. Not checked

- Timing.
- Harness sections E and F on the new files.
- Weight quality and mesh shape beyond the volume and edge numbers above; viewport cost.
- Rigify's own snap operator (needs its script).
- Bank direction per side (reasoned, not measured).
- Renamed or removed bones in a rebuild; weight rebind quality after a rebuild.
- Quadruped, wing, hand, foot and head subjects.
- Splitting the volume loss by region.

## 6. Files (all in `<work>/own_recipe/review/`)

- `REVIEW.md` (this file), `run.sh` (runner: private user resources, temp in this folder).
- `scripts/`:
  - `hops.py` (own hop count);
  - `pose_probe.py` + `compare_poses.py` (animator poses, sweeps, mesh comparison);
  - `pole_search.py`, `snap_probe.py`, `parent_switch_probe.py`, `fk_leak.py`, `dleg_probe.py`, `rebuild_probe.py`;
  - `rr.py` (helpers);
  - `dump_bones.py`, `dump_vgroups.py`, `dump_dverts.py`, `new_group_probe.py`, `dbg_*.py`, `count_actions.py`.
- `recipes/`: `tail.json`, `dleg.json`, `clavicle.json`, `spine_ctrl.json`, `finger.json`, `finger_curl.json`.
- `specs/`: `biped_tail.json`, `leg_digitigrade.json`, `biped_light_clav.json`, `biped_heavy_prod*.json`,
  `leg_single_bank.json`, `leg_single_knee10.json`.
- `patches/`: `foot_bank.json`, `foot_switch_torso.json`, `hand_switch.json`, `hand_switch_chest.json`.
- `configs/`: pose adapters and pose lists, snap variants, snap adapters.
- `blend/`: every rig built here (small files) and the rebuild test files.
- `out/`:
  - `hops__*.json`, `depsgraph__*.json`;
  - `pose__*.json`, `cmp__own2_vs_rigify_biped.json`, `pole__*.json`;
  - `snap__*.json`, `parent_switch.json`, `dleg_probe.json`, `rebuild__*.json`;
  - `dv__*.json`, `vg__*.json`, build logs.
