# How to write a rig map (version 2)

A rig map is one JSON file per rig. It is the only place where the test code learns anything about a rig. The frozen code in `code/` contains no bone names and no joint names. The worked example is `code/maps/rigify__biped_light.json`. Name your file `<engine>__<subject>.json` and keep it in your own work folder (do not edit anything in `code/`).

What changed since version 1: the skeleton is now read from the map (joint ids are free names, parents, joint kinds, limits, hinge axes, the ankle rule, the character frame, the size, the pinnable parts, the test drags); the pole enable property and the IK/FK switch are optional; there is a field that says how IK stretch is turned off; the solver rules (pelvis hold, spine sharing, stiffness) are in the map.

## Terms

- **Puppet skeleton**: a plain skeleton of main joints that lives in memory. The solver poses it. It is not in the user's armature.
- **Deform bone**: a bone that moves the mesh (Deform flag on). Each puppet joint stands for one deform bone.
- **Control**: a bone the animator moves (FK bone, IK target, pole target, body handle).
- **Joint id**: a name you choose for a puppet joint. It is not a bone name. Any string works (`hips`, `spine1`, `tail3`).
- **Part**: a group of joints that can be pinned together (a foot is the ankle and the ball joint).
- **Tip**: a joint that only marks an end point (head top, toe tip). It has no rotation of its own.

## Running things

All commands run in a console with `WORK` set to your own work folder (user resources and temp go there; nothing is written next to the code).

```
# headless (background). <rig> is the split file of your engine's light biped
WORK=<your work folder> TAG=a code/run_bfa.sh <rig>.blend code/run_headless.py <test> <map.json> <results dir> <tmp dir> [options]
# tests: check | fit | roundtrip | hold | heavy | writer | touch | drift | tour | smooth | quality
# window (one process, PID recorded, stopped after at most 570 s by exact PID):
powershell -File code/launch_window.ps1 -Tag <name> -Part main|heavy -Blend <rig>.blend -Map <map.json> -Work <your work folder> -Results <dir> -Screens <dir>
```

The option `--forms a,b,c` selects solver formulations (presets of `solver/solve_gen.py`); the default formulation is `press_e`. `--stretch found|off|both` runs the IK measurements with IK stretch as found, switched off in memory, or both.

## Fields

### `format`, `engine`, `subject`, `note`

`"format": 2` is required. The others are labels.

### `armature`

Name of the armature object that carries the control rig. Find it: the armature in the split file whose name starts with the engine's prefix (`RIG ...`, `ARP RIG ...`, `CLOUD RIG ...`, `RC RIG ...`, `MX RIG ...`). Not the metarig.

### `meshes`

List of mesh object names the rig deforms. Each must have vertex groups named like deform bones. Find them with `inspect_rig.py` (lines `MESH`).

### `joints`

One entry per puppet joint, `id: {parent, bone, end, kind, ...}`. Order does not matter (parents are resolved), but the first joint without a parent is the root.

- `parent`: the puppet parent (joint id or `null` for the root). Not the rig's bone parent: deform bones often hang under control bones. The puppet parent is the anatomical one: arm joint under the clavicle (or the last spine joint if there is no clavicle), leg joint under the pelvis.
- `bone` + `end`: where the joint is: the head or the tail of a deform bone in the rest pose (`"head"` or `"tail"`). The joint rotation is the rotation of that bone. For a segment split in an upper and a lower deform bone (twist bones), use the first one. For tips use the last bone of the chain with `"tail"`.
- `kind`: `ball` (three rotation freedoms), `hinge` (one: elbow, knee, toe), `fixed` (no freedom of its own, it follows the parent: a hand locked to the forearm) or `tip`.
- `box_rad` (ball joints): `[[lo x, lo y, lo z], [hi x, hi y, hi z]]` limit on the rotation vector in radians, in the joint's rest frame (the frame of the bone: y along the bone). Default is no limit (3.14). The values in the Rigify map are guesses of the 7175 study; use the same table for a similar joint.
- `hinge` (hinge joints): `{"axis": "chain_normal" | "bone_x" | [x, y, z], "child": <joint id>, "bend_deg": [lo, hi]}` or `{"axis": ..., "range_rad": [lo, hi]}`. `chain_normal` takes the axis from the plane of parent, joint and `child` (elbow, knee); the sign is taken from the bone's x axis. `bone_x` is the bone's own x axis (toe). `bend_deg` is the allowed bend angle between the two segments in degrees, 0 = straight (`[0, 150]` for knee and elbow); `range_rad` is a range relative to the rest pose (toe `[-0.8, 0.8]`).
- `rule` (optional, ball joints; one anatomical axis rule, used for the ankle): `{"axis": "lateral", "neutral_dir": "forward", "parent_neutral_dir": "down", "positive_toward": "up", "range_deg": [-50, 50], "rest_deg": 0}`. The component of the joint rotation about `axis` is kept inside `range_deg` (degrees from the anatomical neutral). Direction names are from the character frame: `up down forward back lateral`. `positive_toward` says where the tip of the segment moves for a positive angle (toes up for dorsiflexion). Leave it out for joints without such a rule.

### `frame`

`{"up": [0, 0, 1], "forward": {"from_pairs": [[ankle joint, toe tip joint], ...]}}`. `forward` is the horizontal direction of the sum of the listed pairs, or a vector `[x, y, z]`. Find it: the way the character faces in the rest pose (the toes point forward). In the master file the characters face -Y and the up axis is +Z. The up axis must be the world up of the rig's armature space.

### `size`

`{"root": <joint id>, "ground": [joint ids that touch the ground], "ratio": 0.925, "normalise": {"height_m": 1.75, "accept": [1.0, 2.6]}}`. The scale used for solver weights is (height of the root above the lowest ground joint) / `ratio`. `ratio` is 0.925 for the human biped (hips height over leg length plus ankle height, in units of the 1.75 m character); for another body type keep it unless you know why not. `normalise`: a character whose height is outside `accept` (metres) is scaled to `height_m` for the solver (the rig is not changed).

### `mesh_follow`

Deform bone name to joint id. Used by the skinned mesh test. Every deform bone that has weight on the mesh should be listed; twist and helper deform bones follow the joint of the segment they belong to. Weight on bones that are not listed stays out of the puppet skin; the test reports the share (`skin_unlisted_weight_share`). Fingers, face bones: map them to the hand or head joint, or leave them out and read the share.

### `fk`

Joint id to `{"control": <bone>, "gain": 1.0}`: the control the animator uses to turn that joint in FK. The writer turns the control so that the matching deform bone gets the puppet joint's rotation.

- One control per joint. If two joints share a control, list it for one only. A joint without an entry is not written.
- `gain`: scales the written angle (same axis). It cannot express a control that turns about a different axis than the joint.
- Read from the armature, not from the map: the control's rest orientation, rotation mode, parent, constraints, Local Location flag.
- **New: controls with no parent bone that follow another bone through a constraint** (Child Of, Armature, Copy Transforms/Location/Rotation): the writer takes the constraint's effect from the last evaluated matrix, tracks the target when the target is a control the writer moved in the same pass, and fits again until it settles. Nothing in the map is needed. `check` lists them (`written_controls_without_parent_or_with_constraints`). A control a constraint overrides (Copy Transforms with Replace) cannot be written; `control_residual` shows it.

### `translate`

`{"control": <bone>, "anchor": <joint id>}`: the control that moves the whole body (torso, root), and the joint it moves. The writer places the control so that the anchor lands on the puppet joint, then corrects the rest after each update. Leave it out if the rig has no such control (the hips will be wrong whenever they move).

### `limbs`

One entry per limb, with any id (`arm_L`, `leg_R`, `foreleg_1`). A limb is a chain written either to FK controls or to IK controls.

- `joints`: the limb's joint ids in order. The first three are root, middle (elbow/knee), end (hand/ankle); a fourth is allowed (toe).
- `switch` (optional): `{"bone": <bone that holds the property>, "prop": <custom property>, "fk": <value for FK>, "ik": <value for IK>}`. The IK/FK switch. Without it the limb is written in FK.
- `ik` (optional): `{"target": {"control", "joint"}, "pole": {"control", "enable": {"bone", "prop", "on", "off"}}, "extra": {joint id: {"control", "gain"}}}`. `target.joint` is the joint the IK target follows (hand, ankle). `pole.control` is the pole target; `pole.enable` is **optional** (a rig whose pole is always on has none). `extra` lists joints still written by an FK-like control in IK mode (the toe).
- Not written and left as found: foot roll and heel controls, parent-space switches (`IK_parent`), follow sliders, IK stretch properties.

### `pins`

- `default`: part ids pinned at the start of a drag (both feet for a biped).
- `parts`: part id to the joint ids that hold it. Each listed part is pinnable. Hands can be listed too.
- `orient`: joint ids whose **orientation** is also held when the part is pinned. The orientation held is the one at press (not the rest orientation).

### `solver`

Rules for the redundant joints. All optional; the defaults are written in `solver/solve_gen.py`.

- `hold_orientation`: joints that keep their press orientation (the pelvis). `hold_w` (300), `hold_when_dragged` (true for the default formulation).
- `share_groups`: lists of ball joints (the spine) whose change of bend is shared evenly. `share_w` (300).
- `stiffness`: joint id to weight of the posture prior relative to 1 (used by formulations with `c`).
- `swivel_w`: weight of the swivel hold (only used by the formulation `press_es`).

### `roles`

`{"hips": ..., "chest": ..., "hand": ..., "foot": ...}`: joint ids used by the drift tests (which joint is dragged for each role). The foot role must be a joint of a pinnable part.

### `scenarios`

The test drags, in the character frame, as fractions of the character height: `{"joint": <id>, "pins": "default" | [part ids], "fwd": 0.25, "up": 0, "inward": 0.15}`. `inward` is toward the midline of the character. The five used by the tests are `reach` (a hand forward and inward), `crouch` (the root down and back), `step` (a foot forward and up, the other foot pinned), `twist` (a shoulder back), `knee` (a knee up and forward, the other foot pinned). For a rig with a different body, keep the names and change joints and sizes so that each drag is possible.

### `ik_stretch`

How IK stretch is found and turned off on this engine.

- `how_off`: one sentence for humans: what the engine's IK stretch setting is and how it is switched off.
- `off`: list of steps applied in memory (never saved): `{"type": "constraints_use_stretch", "value": false}` (every IK constraint's Stretch option), `{"type": "ik_chain_bones_ik_stretch", "value": 0}` (the `ik_stretch` value of every bone of every IK chain, found by scanning), `{"type": "bone_ik_stretch", "bones": [...], "value": 0}`, `{"type": "custom_prop", "bones": [...], "prop": <name>, "value": <v>}` (an engine property that drives stretch). If the field is missing the first two steps are used.
- `report`: list of `{"bone", "prop"}` custom properties to print in the stretch report (the engine's own stretch switches). The report always lists every IK constraint, its chain bones, `use_stretch` and `ik_stretch`.

Find it: run `inspect_rig.py` and read the `IK chains` block (constraint `use_stretch`, bone `ik_stretch`), then look at the engine's own limb properties (names like `IK_Stretch`, `stretch`, `length`). Check by running `check`: with stretch off the IK fit errors must drop to a few mm or less; the note in the output says whether stretch changed the chain length.

## What is still not data (read this before writing a map for a body that is not a biped)

- The solver knows only ball and hinge rotation freedoms and a tree of joints; no sliding joints, no segments that change length, no rotation about two axes at one joint.
- A limb for IK has three joints (root, middle, end) and one pole. A digitigrade leg with four bones and a double pole cannot be written in IK; write it in FK.
- The pole target is placed from the rest offset of the pole from the middle joint in the limb's bend frame.
- The swivel and reach logic (formulations that are not the default) assume limbs of three joints.
- The reach scenario names and the five test drags exist for a two-armed, two-legged body; the map can change which joint each uses, not the shape of the drag (a displacement of the dragged joint in the character frame).
- The anatomical `rule` is one axis rule per joint (flexion about a lateral axis); it has no table for hip, spine or neck ranges. Those use `box_rad`.
- The up axis is the armature's +Z (a different up vector can be given in `frame.up`, but heights and the ground are measured along it only).
- Everything that is not in the 27-joint style of the Rigify map has been exercised on one rig only.

A quadruped map could be written in this format (joints, parents, hinge knees, pins on four feet, limbs with three joints); it was not run.

## Checking a map before the test (checklist by posing)

1. Run `check`:
   `... run_headless.py check <map.json> <results dir> <tmp dir>` and read `check_map.json`. `problems` must be empty. The checks: every named bone and property exists; the rest pose puppet joints are 0 mm from their deform bones; **each FK control alone** (one joint turned 0.3 rad about each of its axes, written, one dependency update loop) ends within 1 mm of the puppet at every joint (a larger value names the control, gain or joint that is wrong); the switch values read back as FK and IK; three drags (reach, crouch, step) in FK and in IK, as found and with stretch off; no control is left where a constraint overrides it.
2. By hand, in the window (or in Pose mode): set the limb switch to the FK value and to the IK value and look at the arm; the same value must give the same mode in the map (`switches` in the check output).
3. Pose by hand: turn the control you mapped for the left elbow; the deform bone `bone`/`end` you gave for the joint must be the one that moves. If the control moves another bone too (a shared control), list the control for one joint only.
4. Move the body handle (`translate`): the anchor joint must move with it.
5. IK: move the IK target of one leg; the end joint you named must follow it; rotate it; the end joint must rotate with it.
6. Look at the joint positions: the 27 points (or yours) must lie where a rigger would draw the joints. `rest_vs_deform_mm` in the check output must be below 0.5.
7. IK stretch: `ik_stretch` in the check output; with stretch off the IK fit must be within a few mm.

## Instructions for per-engine testers (folded in from the review)

1. Before the fit, list every IK chain that can change length (`check` does, `fit` repeats it). Run every IK measurement twice: as found and with stretch off in memory (`--stretch both`); report both. A knee or elbow error together with a chain length ratio below 1 is stretch, not the map.
2. List written controls that have no parent but constraints (in `check`). The writer handles them; say which ones and which constraint type.
3. Report FK angle errors split into twist and swing (`fit` does). Twist-only errors with exact positions come from the rig's deform chain (Stretch To, bendy bones), not from the map.
4. Touch test: after each pose, pin both feet and grab every joint with a zero-length drag (`touch`); report the worst move for the default formulation and for `legacy` (the v1 behaviour).
5. Mesh: report the skinned-puppet comparison and the per-move lag (`fit` does), not a rigid comparison.
6. Window: corrected clock only (handler start to the first draw callback after it); heavy mesh as baked plain mesh data with only the Armature modifier (`-Part heavy`); record GPU, backend and whether GPU subdivision applies (printed in the result file).
7. Count undo steps per drag and check the selection after a drag (`-Part main`, key `undo_steps`).
8. Record the rig's default IK/FK state and what the press does to it. The tool's write mode is a setting (`keep`, `fk`, `ik`); `keep` does not flip anything. The result file lists what changed on the rig besides the controls (`write_modes`).
9. Note every place the map needed a workaround and every rig fact read from the bones rather than the map (Local Location, Child Of, stretch).
10. Report the maximum ankle dorsiflexion reached (`fit`, key `ankle_dorsiflexion_deg`); mark rows above 35 degrees as affected by the limit choice.
11. Do not change anything in `code/`. If the code fails on your rig, copy the error and say which field of the map or which rig fact caused it.
