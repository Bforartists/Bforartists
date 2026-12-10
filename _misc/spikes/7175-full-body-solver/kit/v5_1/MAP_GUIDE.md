# How to write a rig map (version 5)

A rig map is one JSON file per rig. It is the only place where the test code learns anything about a rig. The frozen code in `code/` contains no bone names and no joint names. The worked example is `code/maps/rigify__biped_light.json` (the Rigify light biped, with the v3 corrections). `code/maps/rigify__biped_light__v2map.json` is the v2 map, kept only for comparison. Name your file `<engine>__<subject>.json` and keep it in your own work folder (do not edit anything in `code/`).

## V51 notes (version 5.1: the drag works during the drag; no map field changed)

- **LOCK stop and LOCK rotation are two different things, and "lock this joint" means both.** Measured on the plain biped and on Rigify, feet pinned, hips swept, `puppet`, neck locked (review finding F7, `FIX_REPORT_V5_1.md` section F7):

  | lock on the neck | neck against the chest | head against the neck | head in the room (deg, plain / Rigify) |
  |---|---|---|---|
  | none | 2.5 / 5.7 | 1.8 / 3.4 | 3.8 / 5.7 |
  | LOCK stop | 3.1 / 6.8 | 0.0 / 0.0 | 4.8 / 7.7 |
  | LOCK rotation | 0.0 / 0.0 | 2.8 / 5.9 | 4.7 / 8.0 |
  | LOCK stop + LOCK rotation | 0.0 / 0.0 | 0.0 / 0.0 | 6.9 / 13.1 |

  What each switch holds: **LOCK stop** = the solve does not reach past the joint: everything that hangs below it (head and what it carries) is carried rigidly, as one piece, and does not take part in the solve. The joint's OWN angle (neck against chest) is still free and still turns with the chest. **LOCK rotation** = this joint's own angle (against its parent) is not solved; what hangs below it can still bend. Both together keep the whole piece rigid against the part above the joint (the head keeps its orientation against the chest and nothing below the neck bends). With the drag BELOW the lock (head top dragged, LOCK stop on the neck) the rest of the body and its position are frozen. The animator's sentence "lock the neck: the head keeps its orientation, IK influence stops there" needs both, so the API has the convenience `DragSession.lock_joint(joint)` = `set_lock(joint, stop=True, rot=True)` and `toggle_lock(joint)`. The behaviour of the two switches is unchanged from V5.
- **Pins switched in the middle of a drag hold where the point is NOW.** `set_pin`, `clear_pin`, `toggle_pin(joint, kind)`, `set_lock`, `clear_lock`, `toggle_lock(joint)`, `lock_joint(joint)`, `toggle_authored(id, on)` take effect from the next move and never move anything by themselves: the pin is placed on the point's present position (orientation: its present orientation), and the solver's reference (springs, posture prior, trunk, orientation holds) becomes the present pose (`DragSession._rebase`). Before the first move "now" is the press pose, so a pin placed between drags (or on at press) holds where the joint stands at that moment.
- **Units.** The puppet works in its own units (world x `K`; `K` = 1 for a character 1.0 to 2.6 m tall, else 1.75 m / height, the map's `size.normalise`). The scene position of a joint = puppet position / `K`, object scale included. A UI uses `R.to_world(pose.P[j])` to pick and project, and `DragSession.step(target_world)` / `move_world(target_world)` to drag; `R.height_world` is the character height in scene units. Thresholds that were absolute are relative to the character height now (touch rule, key tolerance, basis tolerance: the old numbers are the values for 1.75 m).
- **The call per mouse move** is `DragSession.step(target_world)` (= `move_world` + `write_step`). `write_step()` writes the controls and updates until the rig's joints are within 0.05 mm of the solver's pose (environment `PUPPET_DRAG_TOL_MM`, at most `PUPPET_DRAG_UPDATES` = 8 rounds); a plain rig takes one round, a rig whose controls hang under constraint driven bones (Rigify) takes 2 to 5. `write_step(converge=False)` is the old single round.
- **Presets.** `R.make_solver("puppet")` has the V51 behaviour (reference = press pose, smooth trunk participation, carried springs). Keyword arguments: `ramp=(1, 4)` (shortfall, in drag tolerances of 0.0011 x height, over which a trunk group joins: from 0 at the first number to whole at the second), `pin_ramp_hi=3` (the same for a pin's miss, in pin tolerances of 0.00054 x height), `carry=True` (springs of the parts below the dragged joint follow it), `solve_tol`, `max_iter_stage`. `press_e+` and the default solver behave as before.

What changed in version 5 (stage 1 is the write-back, stage 2 is the new solver; the old solver is still the default; fields below are all optional, a v4.1 map runs unchanged):

- `translate.rotates` (true or false, stage 1): the body control is also the rotating control of its anchor joint (a root bone that is both). The tool writes it as ONE item (rotation and location together). Do not list that control in `fk` as well (if you do, the tool skips the `fk` entry). Measured on the plain biped with a root turned 30 degrees and moved (`results/f_root/`): the v3 two-entry form threw the root rotation away (hand miss 67 mm); the 4.1 two-entry form already worked (0.01 mm); `rotates` gives the same numbers as the 4.1 form without the workaround class that the plain-chain test needed.
- `size.scale_m` (stage 2): the character size in metres given directly. The formula (root height above the ground joints / `ratio`) fails for a chain that does not stand up; the plain biped used a subclass for it in the plain-chain test. Optional.
- `pins.authored` (stage 2): a list of authored pins, off by default: `{"id": "ball_R", "joint": <joint id>, "kind": "loc" | "rot" | "both", "along": [<child joint id>, <t 0..1>], "on": false}`. `loc` holds the point (the joint, or the point joint + t (child - joint) along a bone: the ball of the foot is `along` the ankle bone with t = 1, or the toe joint) where it is at press; `rot` holds the joint's world orientation (needs no position pin); `both` is the kit's pin with orientation.
- `locks` (stage 2): a list of authored locks, off by default: `{"id": "neck_stop", "joint": <joint id>, "stop": true | false, "rot": true | false, "on": false}`. `stop`: the solve does not reach past this joint (seen from the dragged joint; the body position too when the drag is below the lock). `rot`: this joint does not bend.
- `solver.stages` (stage 2, only for preset `puppet`): `{"trunk": [...], "g2": [...], "g3": [...], "g4": [...]}` joint ids. Without it the stages are derived from the skeleton (trunk = from the root along the biggest subtree up to the first joint with two or more children; g4 = the root, g3 = the other trunk joints, g2 = the children of the top trunk joint: neck and clavicles).
- Switching the solver: `R.make_solver("puppet", spring=1.0)` (new), `R.make_solver("press_e+")` (the old solver's numbers from the V5 solver file; it also takes locks, PIN rotation and pins along a bone), `R.make_solver()` (the v3 solver, unchanged, default). The tests take `PUPPET_PRESET=puppet`.
- The session API (the same object the operator uses): `DragSession.press(pose, joint, pinned=[...], pin_specs=[{"joint","kind","along"}], locks=[{"joint","stop","rot"}], authored=True)`, and during the drag `set_pin(joint, kind, along)`, `clear_pin(joint | id)`, `set_lock(joint, stop, rot)`, `clear_lock(joint | id)`, `toggle_authored(id, on)`. A pin holds where the point is at press. A solver that cannot take them (the v3 default) raises an error.
- `check_map.py` now (stage 1): warns when a mapped control is overridden by a constraint in the rig's stored state (`warnings`, `overridden_in_stored_state`), tests the map in every state of every switch it names (`switch_states`: the stored state, all limbs FK, all limbs IK, each switch at each of its two values), and for a single-control row where one control turns several joints it writes a note (`control_also_turns`) instead of "wrong control, gain or axis".
- Write-back (stage 1, nothing to set): a control a constraint fully replaces (Copy Transforms, Copy Rotation, Copy Location, Track To, Damped Track, Locked Track, Stretch To, IK; found from the constraint's type, mix mode, axes and influence, not from names) is not written and not keyed; the result lists it (`overridden`). A partly replaced control gets the constraint effect once, at press. Quaternions keep their stored length whenever it is above 1e-6. The body control and poles never get their rotation channel written. A control whose value a drag changed by less than 0.005 mm / 0.002 degrees is put back and not keyed; a drag whose dragged joint ends nearer than 0.005 mm to where it started writes and keys nothing. A control with no curve while the action has curves gets bracket keys (its press value at the neighbouring key frames) before its new key; `PUPPET_NEW_CURVES=single` gives Blender's own one-key behaviour.

What changed in version 4.1: no map field changed. The writer now writes nothing for a control whose joint the solve did not change (a touch changes no channel and keys nothing), axis-angle controls are written and keyed continuous, quaternions keep the channel's length. See TEST_INSTRUCTIONS.md. The anchor offset of v4 only acts when `translate.anchor` is not the root joint (then it is 0). Environment switches for diagnosis only: `PUPPET_NIL=0` (always write), `PUPPET_SAMEB=0` (do not compare the basis before writing).

What changed in version 4 (the write-back fixes; the solver and the map format are the same, two optional fields are new):

- New optional joint field `read`: the name of the bone the joint is READ from (position and orientation), when that bone is not the deform bone. Example: `"uarm_L": {"bone": "DEF-upper_arm.L", "read": "ORG-upper_arm.L", ...}`. `bone` still gives the rest geometry (head or tail, rest frame). The read bone must sit at the same place at rest (`rest_vs_deform_mm` in `check_map.json` checks it) and need not be a deform bone. Use it when the deform bone does not carry the full rotation of the joint (twist split over several deform bones, Rigify DEF bones, Auto-Rig Pro twist bones, CloudRig DEF bones; findings 5.10). Without `read`, a joint bone that is not a deform bone is still reported as a problem by `check`.
- New optional map field `live_lengths` (true or false, default false): read the segment lengths from the rig at every press. It fixes starts where a control changes a bone's length, and it makes starts worse where an unwritten tweak control moves a joint sideways (PUPPET_REPORT_V4.md, section "g"). Leave it off unless a rig has length or scale controls; the environment variable `PUPPET_LIVE_LENGTHS=1` or `0` overrides the field (used for A/B runs).
- The writer: a control written by rotation keeps its location; the body control (`translate`) and pole controls keep their rotation; Euler and quaternion values are written continuous with the value the control has now, and when keys are inserted they are made continuous with the curve that is already there; a control with a gain other than 1 is written relative like any other and its children are predicted from the rotation really written; a limb whose mode is flipped uses the same code (its press matrices are the ones that put the control on the press pose, which is what the old absolute write did). Nothing in the map changes for these.
- `rig_tests.py` has new starts (control location moved 30 to 50 mm, body control turned 30 and 90 degrees, keys past 180 degrees checked over frames 1 to 21, a control scaled by 1.08 across and along the bone). Option `--starts wide` runs only these, `--only "text;text"` runs the starts whose name contains one of the texts.

What changed since version 2 (from the review of v2):

- Hands and feet are **ball joints**. Do not use `fixed` for a joint whose control can turn it.
- Every hinge axis is **checked against the axis the rig's own control turns the joint about**, and `check_map.py` reports the angle.
- The description of `bone_x` is corrected (below).
- An explicit hinge axis is normalised to unit length by the code (v2 used it as given, and a rounded vector broke a pelvis drag).
- A list of what the format cannot express (end of this file).
- New field `drift_jobs` (optional): the drift drag per role as data.
- New tools: `map_fix.py` (applies and logs the corrections `check` asks for), `run_kit.sh` (runs every headless step), `rig_tests.py` (rig-level tests, driven only by the map).

## Terms

- **Puppet skeleton**: a plain skeleton of main joints that lives in memory. The solver poses it. It is not in the user's armature.
- **Deform bone**: a bone that moves the mesh (Deform flag on). Each puppet joint stands for one deform bone.
- **Control**: a bone the animator moves (FK bone, IK target, pole target, body handle).
- **User-made pose**: a pose made with the rig's own controls, not by the solver.
- **Joint id**: a name you choose for a puppet joint. It is not a bone name. Any string works (`hips`, `spine1`, `tail3`).
- **Part**: a group of joints that can be pinned together (a foot is the ankle and the ball joint).
- **Tip**: a joint that only marks an end point (head top, toe tip). It has no rotation of its own.

## Running things

One command runs every headless step for a rig (about 10 to 15 minutes with 3 processes at once):

```
code/run_kit.sh <rig>.blend <map.json> <your work folder> [PAR]
```

Single steps (one process each, background, `--factory-startup`, no autoexec, user resources and temp inside your work folder):

```
WORK=<your work folder> TAG=a code/run_bfa.sh <rig>.blend code/run_headless.py <test> <map.json> <results dir> <tmp dir> [options]
WORK=<your work folder> TAG=a code/run_bfa.sh <rig>.blend code/rig_tests.py <test> <map.json> <results dir> <tmp dir> [options]
```

`run_headless.py` tests (the v2 steps): `check | fit | roundtrip | hold | heavy | writer | touch | drift | tour | smooth | quality`. `rig_tests.py` tests (new in v3): `touch | pinned | memory | keep | stretch | drift | magnet | rigdrift | all`. Windowed runs are not part of the engine runs: headless only.

The option `--forms a,b,c` selects solver formulations; the default is `press_e`. `--stretch found|off|both` runs the v2 IK measurements with IK stretch as found, off in memory, or both.

## Fields

### `format`, `engine`, `subject`, `note`

`"format": 2` is required (v3 uses the same format). The others are labels.

### `armature`

Name of the armature object that carries the control rig. Find it: the armature in the split file whose name starts with the engine's prefix (`RIG ...`, `ARP RIG ...`, `CLOUD RIG ...`, `RC RIG ...`, `MX RIG ...`). Not the metarig.

### `meshes`

List of mesh object names the rig deforms. Each must have vertex groups named like deform bones. Find them with `inspect_rig.py` (lines `MESH`).

### `joints`

One entry per puppet joint, `id: {parent, bone, end, kind, ...}`. Order does not matter (parents are resolved), but the first joint without a parent is the root, and there must be exactly one.

- `parent`: the puppet parent (joint id or `null` for the root). Not the rig's bone parent: deform bones often hang under control bones. The puppet parent is the anatomical one: arm joint under the clavicle (or the last spine joint if there is no clavicle), leg joint under the pelvis.
- `bone` + `end`: where the joint is: the head or the tail of a deform bone in the rest pose (`"head"` or `"tail"`). The joint rotation is the rotation of that bone. For a segment split in an upper and a lower deform bone (twist bones), use the first one. For tips use the last bone of the chain with `"tail"`.
- `kind`:
  - `ball`: three rotation freedoms. **Use it for every joint whose control can be turned about more than one axis, in particular hands and feet (wrists and ankles).**
  - `hinge`: one freedom (elbow, knee, toe).
  - `fixed`: no freedom of its own, it follows the parent. **Any rotation the user gives a fixed joint is dropped when the pose is read.** In v2 the Rigify hands were `fixed`; a 30 degree wrist then cost 104 mm of mesh on any touch. Use `fixed` only for a joint whose control cannot turn it. `check` reports a fixed joint whose control does turn it, as a problem.
  - `tip`: an end point.
- `box_rad` (ball joints): `[[lo x, lo y, lo z], [hi x, hi y, hi z]]` limit on the rotation vector in radians, in the joint's rest frame (the frame of the bone: y along the bone). Default is no limit (3.14). Hands: `[[-1.2, -1.2, -1.2], [1.2, 1.2, 1.2]]` is what the Rigify map uses. The other values in the Rigify map are guesses of the 7175 study; use the same table for a similar joint. A user pose beyond these limits is clamped when read, and the clamp shows up as pinned parts moving during a drag (see `limit_clamp_deg` in the `pinned` test).
- `hinge` (hinge joints): `{"axis": "chain_normal" | "bone_x" | [x, y, z], "child": <joint id>, "bend_deg": [lo, hi]}` or `{"axis": ..., "range_rad": [lo, hi]}`.
  - `chain_normal`: the normal of the plane through the parent joint, this joint and `child`, from the rest pose. If the limb is straight at rest (sine of the bend below 0.10), the normal is the cross product of the limb direction and the character's forward direction instead. The sign is the one that has a positive dot product with the `bone_x` vector below.
  - `bone_x`: **a horizontal axis across the body, not the bone's own x axis.** It is the character's lateral direction made perpendicular to the bone (if the bone lies within about 32 degrees of the lateral direction, the up direction is used instead). It ignores the bone's roll. In v2 the guide said "the bone's own x axis"; that was wrong.
  - `[x, y, z]`: an explicit axis in world space (the armature at rest, character frame). The code makes it unit length. The sign matters for `range_rad` hinges (toe) and not for `bend_deg` hinges (the code finds the bend direction itself).
  - `bend_deg` is the allowed bend angle between the two segments in degrees, 0 = straight (`[0, 150]` for knee and elbow); `range_rad` is a range relative to the rest pose (toe `[-0.8, 0.8]`).
- `rule` (optional, ball joints; one anatomical axis rule, used for the ankle): `{"axis": "lateral", "neutral_dir": "forward", "parent_neutral_dir": "down", "positive_toward": "up", "range_deg": [-50, 50], "rest_deg": 0}`. The component of the joint rotation about `axis` is kept inside `range_deg` (degrees from the anatomical neutral). Direction names are from the character frame: `up down forward back lateral`. `positive_toward` says where the tip of the segment moves for a positive angle (toes up for dorsiflexion). Leave it out for joints without such a rule.

#### Checking each hinge axis against the rig's own control axis

`check` turns each FK control by 0.2 rad about each of its free axes (rest pose, one control at a time), reads the axis the joint's deform bone turns about, and takes the control axis nearest to the map's hinge axis. It reports `axis_angle_deg` per hinge in `check_map.json` (`hinge_axes`), with the measured axis and a `suggested_axis`. Above 2 degrees it lists a problem.

On the Rigify light biped the angles are: elbows 0.0, toes 0.0, **knees 5.7 degrees** (the shin control's axis is tilted 5.7 degrees from the rest chain normal). With v2 code and the rounded suggestion the corrected knee axis made the hips drag fail (1.9 mm of 89 mm); the cause was an axis vector that was not exactly unit length, and v3 normalises it. With v3 code the corrected axis works (hips drag from rest misses its target by 1.3 mm, the same as with `chain_normal`).

Use `code/map_fix.py <map> <check_map.json> <log.txt> --apply` to apply the corrections `check` asks for (hinge axes and fixed hands) and log each one. Every correction, by this tool or by hand, goes in your log. Then run `check` again. After a correction, run the `touch` and `pinned` tests and say what they show; if a corrected axis makes a drag fail, report that, with both numbers, instead of silently undoing it.

### `frame`

`{"up": [0, 0, 1], "forward": {"from_pairs": [[ankle joint, toe tip joint], ...]}}`. `forward` is the horizontal direction of the sum of the listed pairs, or a vector `[x, y, z]`. Find it: the way the character faces in the rest pose (the toes point forward). In the master file the characters face -Y and the up axis is +Z. The up axis must be the world up of the rig's armature space.

### `size`

`{"root": <joint id>, "ground": [joint ids that touch the ground], "ratio": 0.925, "normalise": {"height_m": 1.75, "accept": [1.0, 2.6]}}`. The scale used for solver weights is (height of the root above the lowest ground joint) / `ratio`. `ratio` is 0.925 for the human biped; for another body type keep it unless you know why not. `normalise`: a character whose height is outside `accept` (metres) is scaled to `height_m` for the solver (the rig is not changed); millimetre numbers are then in scaled units.

### `mesh_follow`

Deform bone name to joint id. Used by the skinned mesh test. Every deform bone that has weight on the mesh should be listed; twist and helper deform bones follow the joint of the segment they belong to. Weight on bones that are not listed stays out of the puppet skin; the test reports the share (`skin_unlisted_weight_share`). Fingers, face bones: map them to the hand or head joint, or leave them out and read the share.

### `fk`

Joint id to `{"control": <bone>, "gain": 1.0}`: the control the animator uses to turn that joint in FK. The writer turns the control so that the matching deform bone gets the puppet joint's rotation.

- One control per joint. If two joints share a control, list it for one only. A joint without an entry is not written.
- `gain`: scales the written angle (same axis). It cannot express a control that turns about a different axis than the joint. In v4 a control with a gain other than 1 is written relative like the others.
- Read from the armature, not from the map: the control's rest orientation, rotation mode, parent, constraints, Local Location flag.
- Controls with no parent bone that follow another bone through a constraint (Child Of, Armature, Copy Transforms/Location/Rotation): the writer takes the constraint's effect from the last evaluated matrix, tracks the target when the target is a control the writer moved in the same pass, and fits again until it settles. Nothing in the map is needed. `check` lists them. A control a constraint overrides (Copy Transforms with Replace) cannot be written; `control_residual` shows it.

### `translate`

`{"control": <bone>, "anchor": <joint id>, "rotates": false}`: the control that moves the whole body (torso, root), and the joint it moves. The writer places the control so that the anchor lands on the puppet joint, then corrects the rest after each update. Leave it out if the rig has no such control (the hips will be wrong whenever they move). Body controls the map does not list are not written; see "Not written" below. `rotates: true` (v5): the same bone is also the rotating control of the anchor joint (written as one item; do not list it in `fk`).

### `limbs`

One entry per limb, with any id (`arm_L`, `leg_R`, `foreleg_1`). A limb is a chain written either to FK controls or to IK controls.

- `joints`: the limb's joint ids in order. The first three are root, middle (elbow/knee), end (hand/ankle); a fourth is allowed (toe).
- `switch` (optional): `{"bone": <bone that holds the property>, "prop": <custom property>, "fk": <value for FK>, "ik": <value for IK>}`. The IK/FK switch. Without it the limb is written in FK. The switch may live anywhere the rig keeps it (a bone property, but not an add-on property group: see TEST_INSTRUCTIONS.md for Rig Creator).
- `ik` (optional): `{"target": {"control", "joint"}, "pole": {"control", "enable": {"bone", "prop", "on", "off"}}, "extra": {joint id: {"control", "gain"}}}`. `target.joint` is the joint the IK target follows (hand, ankle). `pole.control` is the pole target; `pole.enable` is optional. `extra` lists joints still written by an FK-like control in IK mode (the toe).
- Not written and left as found: foot roll and heel controls, parent-space switches (`IK_parent`), follow sliders, IK stretch properties, and every control the map does not list.

### `pins`

- `default`: part ids pinned at the start of a drag (both feet for a biped).
- `parts`: part id to the joint ids that hold it. Each listed part is pinnable. Hands can be listed too.
- `orient`: joint ids whose **orientation** is also held when the part is pinned. The orientation held is the one at press (not the rest orientation).

### `solver`

Rules for the redundant joints. All optional; the defaults are written in `solver/solve_gen.py`.

- `hold_orientation`: joints that keep their press orientation (the pelvis). `hold_w` (300), `hold_when_dragged` (true for the default formulation).
- `share_groups`: lists of ball joints (the spine) whose change of bend is shared evenly. `share_w` (300).
- `stiffness`: joint id to weight of the posture prior relative to 1.
- `swivel_w`: weight of the swivel hold (only used by the formulation `press_es`).

### `roles`

`{"hips": ..., "chest": ..., "hand": ..., "foot": ...}`: joint ids used by the drift and rig-level tests (which joint is dragged for each role). The foot role must be a joint of a pinnable part.

### `drift_jobs` (optional, new)

`{"hand": {"fwd": 0.06, "up": 0.0}, "hips": {"fwd": 0.0, "up": -0.04}, "chest": {"fwd": 0.05, "up": -0.02}, "foot": {"fwd": 0.06, "up": 0.02}}`: the drag of each role in the drift, magnet and pinned tests, as fractions of the character height in the character frame. Without it the numbers above are used (the v2 values). Change it only if a role's joint cannot make that drag, and log the change.

### `scenarios`

The test drags, in the character frame, as fractions of the character height: `{"joint": <id>, "pins": "default" | [part ids], "fwd": 0.25, "up": 0, "inward": 0.15}`. `inward` is toward the midline of the character. The five used by the tests are `reach` (a hand forward and inward), `crouch` (the root down and back), `step` (a foot forward and up, the other foot pinned), `twist` (a shoulder back), `knee` (a knee up and forward, the other foot pinned). For a rig with a different body, keep the names and change joints and sizes so that each drag is possible. The rig-level drift tests start from `rest`, `crouch:0.4` and `reach:0.4+crouch:0.3`, so `crouch` and `reach` must exist.

### `ik_stretch`

How IK stretch is found and turned off on this engine. If the map has no such field, the rig-level `stretch` test does not run (it reports that).

- `how_off`: one sentence for humans: what the engine's IK stretch setting is and how it is switched off.
- `off`: list of steps applied in memory (never saved): `{"type": "constraints_use_stretch", "value": false}`, `{"type": "ik_chain_bones_ik_stretch", "value": 0}`, `{"type": "bone_ik_stretch", "bones": [...], "value": 0}`, `{"type": "custom_prop", "bones": [...], "prop": <name>, "value": <v>}`. If the field is missing the first two steps are used by the v2 tests.
- `report`: list of `{"bone", "prop"}` custom properties to print in the stretch report. The report always lists every IK constraint, its chain bones, `use_stretch` and `ik_stretch`.

Find it: run `inspect_rig.py` and read the `IK chains` block, then look at the engine's own limb properties (names like `IK_Stretch`, `stretch`, `length`). With stretch off the v2 IK fit errors must drop to a few mm; the note in the `check` output says whether stretch changed the chain length.

**Stretch off is a measurement, not a setting of the tool.** The tool never switches stretch off. The IK result with stretch as found is the tool's number. The rig-level `stretch` test shows what switching it off does to an animation that already exists (Rigify: up to 97 to 150 mm of joint movement on a moderate to a large IK animation; the reviewer measured 115.9 mm on a crouch, reach and lunge).

## Not written by the tool (what the map does not list)

The tool writes only the controls the map lists. Anything else keeps its value, and the rig-level tests measure what that costs:

- Body controls that move joints but are not in the map (on Rigify: the hips, chest and spine tweak controls). If the user has moved one, a touch changes the rig by about that much (Rigify: 22 to 89 mm). This is a result of the reference run, not a map error. List the control in `translate` or `fk` only if it really is the control that turns or moves the joint.
- Root or trajectory controls (ARP `c_traj`, Rigify `root`), the armature object, follow sliders, parent switches: the remembered pose is dropped when they change (the state key covers them), and the pose is re-read.

## What the format cannot express (read this before writing a map for a body that is not a plain biped)

From the review of v2 and from reading the code:

1. **One root only**, and it must be the pelvis-like joint at index 0. The pelvis rules (hold, root position hold) use it. Two roots (a body plus a separate tail root or a separate floating part) break the skeleton depth computation.
2. **Limbs are three joints (root, middle, end) with one pole**, plus an optional fourth (the toe) written in FK. A limb with an IK chain of three segments (hind legs, digitigrade legs) can only be written in FK. Two poles or a pole-less three-bone IK cannot be expressed. The pole is placed from its rest offset in the limb's bend frame, and the swivel and reach rules use the first three joints.
3. **Hinge axes**: only `chain_normal`, `bone_x` (a horizontal axis, not the bone's roll) or a fixed explicit vector. No axis that follows the control or the bone's roll, no axis that changes with the pose. A hinge is one rotation freedom only: a control that bends and twists a joint cannot be a hinge.
4. **`fixed` drops any rotation the user gives the joint.** Use `ball` for anything a control can turn.
5. **One control per joint, same axis, gain only.** Shared controls (a spine with one control for several joints), controls that turn a joint about a different axis, controls with limits that differ from the puppet's, and double controls (a main control plus an offset control for one joint) cannot be expressed. List the shared control for one joint.
6. **Controls the map does not list are not written** (see above): tweak controls, root, parent switches, follow sliders, foot roll.
7. **Rotation freedoms only.** No sliding joints, no segments that change length, no rotation about two axes at one joint with a different range for each.
8. **Limits**: ball joints have a box limit on the rotation vector; the only anatomical rule is one axis rule per joint (the ankle). There is no hip, spine or neck table. A user pose beyond these limits is clamped when read.
9. **Size**: the character is rescaled if its height is outside 1.0 to 2.6 m (a dog is rescaled).
10. **Writing**: every control of a limb whose mode the tool flips (`fk` or `ik` write mode against the mode found) is written as the old absolute write did (in v4 through the relative code, with the press matrices that put the control on the press pose; the numbers are the same as v3, see PUPPET_REPORT_V4.md section e). It drops what the puppet cannot hold when the FK pose and the IK pose differ.
11. **The test code is biped-shaped**: roles `hips`, `chest`, `hand`, `foot`; five scenario names; two arms and two legs. Roles and drag directions can be changed in the map (`drift_jobs`, `scenarios`); the shape of the drag (a displacement of one joint in the character frame) cannot.
12. **One armature, one mesh list.** A rig made of two armatures, or a mesh deformed by something other than the armature's deform bones (shape keys driven by controls, lattices), is outside the format.
13. (v3: Euler and quaternion flips between keys.) Fixed in v4 for Euler (compatible with the current value and with the curve) and for quaternion (sign); axis-angle and the quaternion length between keys fixed in v4.1. Still check the keyed curves on your rig (`rig_tests.py touchkeys`).
14. A quadruped map could be written for FK only; it was not run.
15. (v5, documented not fixed) **Reads clamped by the puppet's limits and copied joint limits**: a control turned beyond the puppet's box (knee 200 degrees) is read clamped; the drag then misses by up to 372.7 mm (Rigify, v3 = 4.1 = v5). **An IK target beyond reach** (a body turn leaves the IK feet or hands out of reach): the pinned foot moves by the gap (up to 88 mm on CloudRig, also v3). **An in-between IK/FK switch** (0.3 to 0.7): the tool writes the FK control under half influence (twice the spine change on CloudRig); partial influence is not "overridden". **Flips** (an FK pose dragged in IK, or the reverse): back-bent limbs jump 15 to 125 mm (Mixamo review). **The body turned within 8 degrees of 180** is read wrongly (Rig Creator review: hand misses up to 186 mm). None of these changed in v5.

If your rig needs something on this list, stop and report exactly what is missing (TEST_INSTRUCTIONS.md).

## Checking a map before the test (checklist by posing)

1. Run `check` (`run_headless.py check ...`) and read `check_map.json`. `problems` must be empty. The checks: every named bone and property exists; the rest pose puppet joints are 0 mm from their deform bones; each FK control alone ends within 1 mm of the puppet at every joint; **each hinge axis is within 2 degrees of the axis its control turns the joint about (the angle is reported for every hinge)**; **no fixed joint has a control that turns it**; the switch values read back as FK and IK; three drags (reach, crouch, step) in FK and in IK, as found and with stretch off; no control is left where a constraint overrides it.
2. In Pose mode or by script: set the limb switch to the FK value and to the IK value; the same value must give the same mode in the map (`switches`).
3. Turn the control you mapped for the left elbow; the deform bone you gave for the joint must be the one that moves. If the control moves another bone too, list it for one joint only.
4. Move the body handle (`translate`): the anchor joint must move with it.
5. IK: move the IK target of one leg; the end joint you named must follow it; rotate it; the end joint must rotate with it.
6. `rest_vs_deform_mm` in the check output must be below 0.5.
7. IK stretch: `ik_stretch` in the check output; with stretch off the v2 IK fit must be within a few mm.
8. After any map correction, run `touch` and `pinned` (`rig_tests.py`) and read them before you go on.

## Instructions for per-engine testers

The full list is in TEST_INSTRUCTIONS.md. In short: do not change anything in `code/`; log every map correction; a failing test is a result; report IK as found; headless only.
