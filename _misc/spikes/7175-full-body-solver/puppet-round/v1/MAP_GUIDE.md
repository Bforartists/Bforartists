# How to write a rig map

A rig map is one JSON file per rig. It is the only place where the test code learns anything about the rig. The frozen code in `code/` contains no bone names. The worked example is `code/maps/rigify__biped_light.json`. Name the file `<engine>__<subject>.json` and put it in `code/maps/`.

Run the tests like this (background, no window):

```
code/run_bfa.sh <rig file.blend> code/run_headless.py <fit|hold|repeat|roundtrip|all> <map.json> <results dir> <tmp dir>
```

The window part is `code/launch_window.ps1 -Tag <name> -Blend <rig file> -Map <map.json> -Results <dir> -Screens <dir>`. It starts one window, records its PID, and stops that PID after at most 570 s.

## What the map has to describe

Terms used below.

- **Puppet skeleton**: a plain skeleton of 27 main joints that lives in memory. The solver poses it. It is not in the user's armature.
- **Deform bone**: a bone that moves the mesh (Deform flag on). Each puppet joint stands for one deform bone.
- **Control**: a bone the animator moves (FK bone, IK target, pole target, torso handle).
- **Joint id**: a name from the fixed puppet vocabulary (below). It is not a bone name.

### The joint ids are fixed

The reused solver is written for a biped, so the 27 ids cannot be renamed or dropped:

`hips, spine1, spine2, spine3, neck, head, head_end`, and for each side `S` in `L`, `R`: `clav_S, uarm_S, farm_S, hand_S, hand_end_S, thigh_S, shin_S, foot_S, toe_S, toe_end_S`.

`hips` is the root. `spine1..3` are the spine joints between hips and neck. `uarm` is the shoulder joint of the arm, `farm` the elbow, `hand` the wrist, `thigh` the hip joint, `shin` the knee, `foot` the ankle, `toe` the ball of the foot. The `_end` joints are the tips (head top, fingertip side of the hand, toe tip). `S` = `L` must be on the character's left, as in the rest of the master file.

A rig with fewer joints (no toe bone, one spine bone) cannot be described yet. A quadruped or a creature cannot either. That needs a solver that takes its skeleton from the map; it is not done.

## Fields

### `armature`

Name of the armature object that carries the control rig. Example: `"RIG BIPED Light"`.

### `meshes`

List of mesh object names that the rig deforms and that the mesh test should use. Each must have vertex groups named like deform bones.

### `joints`

One entry per joint id: `{"parent": <joint id or null>, "bone": <deform bone>, "end": "head" | "tail"}`.

- `parent` is the puppet parent, as in the table above. Do not use the rig's own bone parent; deform bones often hang under control bones.
- `bone` + `end` say where the joint is: the head or the tail of that deform bone, in the rest pose. The joint position is that point. The joint rotation is the rotation of that bone.
- For a joint that starts a segment (`thigh`, `shin`), use the deform bone that starts there, `end: "head"`. For a segment that is split in two deform bones (upper and lower half with a twist bone), use the first (upper) one.
- For the `_end` joints use the last bone of the chain and `end: "tail"` (`head_end`: top of the head bone; `hand_end`: tail of the hand bone; `toe_end`: tail of the toe bone).
- Rigify note: the neck joint is the head of the first neck deform bone, the head joint is the head of the head deform bone. The bone between them is not mapped by itself; it is listed in `mesh_follow`.

Check by looking at the rest pose: the 27 points should lie where a rigger would draw the joints. The round trip test reports the rest pose as "frame 1 vs rest": every puppet joint against its deform bone. It must be near zero (0.001 mm on the Rigify file).

### `mesh_follow`

Deform bone name to joint id. Used only by the mesh test. Every deform bone that has weight on the mesh should be listed. Twist bones and helper deform bones follow the joint of the segment they belong to (`"DEF-thigh.L.001": "thigh_L"`). A vertex is assigned to the joint with the largest summed weight. A vertex with no listed group is left out of the mesh numbers. Fingers, face bones and others the puppet does not have: leave them out or map them to the hand or head.

### `fk`

Joint id to `{"control": <bone>, "gain": 1.0}`. This is the control the animator would use to turn that joint in FK. The writer turns the control so that the matching deform bone gets the puppet joint's rotation.

- One control per joint. If two joints share a control, list it only for one of them. A joint without an entry is not written.
- `gain`: scales the written rotation (angle times gain, same axis). Use it for a control that turns by a fixed fraction of the joint. It cannot express a control that turns about a different axis than the joint. Rigify uses 1.0 everywhere.
- Not in the map, because they are read from the armature: the control's rest orientation, its rotation mode (quaternion, Euler order, axis angle), its parent and constraints, and whether its location axes are its own or its parent's (`use_local_location`). That last one matters for IK targets: Rigify turns it off, and a writer that ignores it puts the target in the wrong place.
- Each control is written once per update, in dependency order. A parent frame that depends on a constraint is read back from the last update, so the fit repeats until it stops changing.

### `translate`

`{"control": <bone>, "anchor": <joint id>}`. The control that moves the whole body (torso, root handle), and the joint it moves. The writer places the control so that the anchor joint lands on the puppet's joint, then corrects the remaining error after each update. In Rigify the anchor is `spine2`, because the spine pivots there. If the rig's hips control is the right handle, use `hips`.

If the rig has no control that moves the body, leave `translate` out. The hips will then be wrong whenever the puppet moves them.

### `limbs`

One entry per limb: `arm_L`, `arm_R`, `leg_L`, `leg_R`. The test writes the limbs twice, once to FK controls, once to IK controls.

- `joints`: the limb's joint ids in order: three for an arm (`uarm, farm, hand`), four for a leg (`thigh, shin, foot, toe`).
- `switch`: `{"bone": <bone that holds the property>, "prop": <custom property name>, "fk": <value for FK>, "ik": <value for IK>}`. The IK/FK switch. It is keyed with the controls (plain keys). Rigify: bone `upper_arm_parent.L`, property `IK_FK`, FK = 1.0, IK = 0.0.
- `ik.target`: `{"control": <IK target bone>, "joint": <joint id it follows>}`. The target is written so that its pivot lands where the joint is, and it takes the joint's rotation. For an arm the joint is `hand_S`, for a leg `foot_S`.
- `ik.pole`: `{"control": <pole target bone>, "enable": {"bone", "prop", "on", "off"}}`. The pole target is placed from the rest offset of the pole from the middle joint, carried in the limb's bend frame. `enable` is the property that turns the pole on (Rigify: `pole_vector`, on = 1). If the rig has no pole, the knee direction cannot be set in IK mode. This is not covered by the format yet.
- `ik.extra`: joint id to `{"control": ..., "gain": ...}` for joints that are still written by an FK-like control in IK mode (the toe: Rigify `toe_ik`).
- Things left alone and not written: foot roll and heel controls, IK stretch, parent-space switches (`IK_parent`, `pole_parent`), follow sliders. They keep the values in the file. The test assumes the IK target is parented to the world or root. If it is not, a pinned foot will move with its parent.

### `pins`

- `default`: the parts that are pinned at the start of a drag. Both feet.
- `parts`: part id to the joints that hold it. A foot pins `foot` and `toe`.
- `orient`: joint ids whose orientation is also held. The solver keeps these at their rest orientation. Only the feet are supported by the reused solver.

## What a map cannot say yet (the review should look for these)

- Controls with gains other than 1 and a different axis, or controls shared by two joints (a spine control for several joints).
- Rigs without an IK pole, without an IK/FK switch, or with a limb that has no FK controls.
- IK solvers that change segment lengths. The map cannot prevent it. Look at `limb_segment_ratio` in `t1_t2_fit_shift_mesh.json`.
- Joints that slide or only roll, segments that change length, a root above the body.
- Deform bones with inherit-rotation switched off.
- Everything that is not a biped.

## Checking a map quickly

1. Run `code/inspect_rig.py` to get a text dump of bones, constraints, drivers and custom properties. Rigify keeps the switch properties on the limb parent bones and the follow properties on the torso bone.
2. Run `run_headless.py fit`. In `results/t1_t2_fit_shift_mesh.json`, FK rows with a correct map have joint distance near 0. If one limb is far off, the control or the joint is mismatched. If the IK rows are far off and FK is not, look at `ik` and at the `use_local_location` of the target control.
3. Run `run_headless.py roundtrip`. Frame 1 against rest must be near 0 mm, and frame 10 against the fitted rig must be 0 mm. If not, a switch property or a control is missing from the keys.
