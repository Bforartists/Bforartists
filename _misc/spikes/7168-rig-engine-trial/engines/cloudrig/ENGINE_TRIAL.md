# Rig engine trial: CloudRig 2.2.34 (task #7168)

Build: Bforartists 5.4.0 Alpha, hash daac4b00d943, background mode, `-t 1`, scripts not auto-executed. Plain Blender: 5.4.0 Alpha daily, hash 4fbd8b2332fd.
Harness: `method/harness_v2.py`, sha256 66dd189c...f87f (checked, not edited). Files: `cloudrig__leg_single`, `cloudrig__biped_light`, `cloudrig__hand_realistic`, `cloudrig__quad_dog` (all four exist for CloudRig). Generated rig `CLOUD RIG ...`, metarig `CMETA ...`.
Timings: none reported. The harness ran its section C on a shared machine, so the timing numbers inside `results/cloudrig__*.json` must not be used. Commands for the timing pass are in `TIMING_COMMANDS.txt`.

## Summary

- **Size (leg_single):** 53 bones (6 deform, 8 visible controls, 7 hidden tweak, 32 mechanism), 48 constraints, 53 drivers, 6 bendy bones, one 130 kB text block `cloudrig.py` (interface code). Biped: 242 bones, 208 constraints, 264 drivers.
- **Drivers:** 0 need Python, 0 invalid with scripts off. 65-66 % of them (35 of 53 on the leg, 172 of 264 on the biped) exist only to shape the bendy segments from the tweak controls' scale. Only 6 of 53 (leg) switch IK/FK. 36 of the leg's 53 drivers read another bone's transform, not a property, so they are real dependency hops, not switch reads.
- **Depth fails the four-level goal on every file.** Constraint/driver hops with parents free (the review's rule), max / median: leg 7 / 7, biped 10 / 8, hand 6 / 6, dog 10 / 8. Deform bones over 4 hops: leg 6 of 6, biped 26 of 29, hand 24 of 24, dog 28 of 35. Blender's own serial constraint/IK/driver steps before a deform bone: leg 18, biped 20, hand 13, dog 20. The leg's 7 hops come from bendy-bone tweak machinery (3 hops), IK/FK blend (1), IK solve (1), foot roll (2). No cycles.
- **Rest:** deform bones sit within 0.016 mm of rest on all four files (leg 0.005 mm). The mesh is within 0.21 mm of its undeformed rest (hand), 0.055 mm on the leg. The only bones about 1 mm off rest are non-deform display bones `DSP-IK-Spine` (0.54 mm biped, 1.6 mm dog). The "up to 1 mm" report is therefore not seen on deform bones or meshes here; cause of the display-bone offset not isolated.
- **Rebuild keeps animation: yes on this engine** (differs from Rigify). The Generate operator `pose.cloudrig_generate` builds a new armature object, copies the assigned action and slot to it, remaps the mesh modifier and parent, keeps object name, collections, parent and transform. After a press, the action is assigned (1 user), is in a saved copy, and all F-curves resolve (0 of 16 to 89 unresolved). Deform matrices after the press equal the state before: 0.0 mm, 0.0 deg, mesh 0.0 mm, on all four files, when the switch properties were keyed. **Switch properties that were only set (not keyed) are reset to defaults** (pole follow, hinge, stretch, parents), which moved the pose 22-51 mm / 3-35 deg (mesh up to 183 mm on the dog). Weights and bone names unchanged. A 10 % longer source bone: rig follows (joint moves exactly the added length), weights untouched, so the mesh still bends around the old shape (leg 39 mm posed mesh error for a 42.5 mm joint move).
- **Add-on on/off:** the evaluated deform bones of the same posed file are identical with the add-on registered and not (0.0 mm, 0.0 deg, IK and FK, leg and biped). Plain Blender 5.4 daily equals Bforartists: 0.0 mm / 0.0 deg on all four files, IK and FK, after save and reload. The add-on adds: the sidebar panels, snap/bake and parent-switch operators (only if the file's `cloudrig.py` text runs or the add-on is installed), and the generator.
- **Option 4 key facts:** licence GPL-3.0-or-later (Bforartists: GPL-2.0-or-later headers, so reuse is allowed under GPL-3 terms for the combined work; credit needed). A rig made by CloudRig evaluates in a user's file without the add-on and without any script. Panel, snap, bake, keep-transform parent switch need `cloudrig.py` running or the add-on.

## Configs and runs

Configs in `configs/`, written by `scripts/make_configs.py`. Same motion as the instructions where the rig has the control:
- Leg IK: `IK-Foot.L` up 0.15 m (local Z, the control is world aligned) and pitch 25 deg (X); `POLE-Leg.L` 0.1 m sideways (local X); `FK-Toes.L` 30 deg. Switch: `Properties["ik_left_leg"]` = 1.
- Leg FK: `FK-Thigh.L` 30, `FK-Knee.L` 40, `FK-Foot.L` 20, `FK-Toes.L` 30 deg (X). Switch `ik_left_leg` = 0.
- Biped IK: `TORSO-Spine` up 0.05 m, `HIP-Spine` Z 15, `CHST-Spine` X 15, `FK-Neck` 20, `FK-Head` 20, `FK-Shoulder.L/R` Z 15, both `IK-Hand` (X 0.15 m, pitch 25) and `POLE-Arm` (X 0.1 m), both legs as above (both feet up 0.15 m; the Rigify config used 0.1 m on the right foot). 21 controls. Biped FK: spine `FK-Spine`, `FK-Chest` 15 deg plus the FK limb chains, 22 controls. Switches: four `ik_<limb>` and `Spine_ik`.
- Hand: arm IK or FK as above plus 19 finger FK controls (30 deg). Dog: biped list plus `FK-Tail1` Z 20 deg; front legs are the "arm" limbs.
- Control check: `controls_without_effect` empty and `controls_locked_in_ui` empty in every run (the arm pole first failed: local Y did nothing, local X moves the deform bones 2.6 mm / 1.3 deg for 0.1 m; the config was fixed and the three arm files rerun. The first runs are kept in `results/old_pole_axis_Y/`). The mesh check is above 0 (237 to 981 mm vertex move between frames 1 and 21).
- Limits found: CloudRig flattens the IK chain, so a pole moves the limb very little (leg 2.3 mm for 0.1 m, arm 2.6 mm). The IK-foot rotation moves only the foot and toes (2 deform bones), because the ankle is the pivot. FK toe rotation in IK mode moves one deform bone (the toe turns about its own head, 0.001 mm translation).
- Rest legs bend only 3-5 deg and arms 6 deg (flattened chains), the IK moves stay within reach.

## Table: cloudrig__leg_single

| item | value |
|---|---|
| file size | 298 kB (rig, mesh, 5 widget meshes, text block) |
| bones / deform / bendy (segments > 1) | 53 / 6 / 6 (segments 15 on 4, 12 on 1, 6 on 1) |
| bones by purpose | control 8 (FK thigh, knee, foot, toes; IK foot; roll; pole; pole line helper), tweak (hidden) 7, mechanism 32, deform 6 |
| constraints (48) | Copy Transforms 11, Armature 8, Stretch To 7, Transformation 6, Limit Scale 5, Copy Location 3, Damped Track 3, Copy Scale 2, IK 1, Limit Rotation 1, Limit Distance 1 |
| constraints by owner | mechanism 38, deform 6, control 3, tweak 1 |
| drivers | 53 (SCRIPTED 45, SUM 8), all on the armature object, none on the data. 82 of 100 variables read bone transforms, 18 read properties |
| drivers by verdict (harness) | works_without_scripts 51, no_response 2 |
| drivers by verdict (hand-checked) | 53 of 53 respond. The 2 `no_response` are harness limits: the Counter-Rotate driver reads `Thigh.L` rotation which IK overrides in IK mode (in FK mode `FK-Thigh.L` Y 0.4 rad gives -0.4), and the Limit Distance driver reads `.length`, which is read-only to the harness (scaling `SCALE-Thigh.L` Y 1.1 changes 0.841 to 0.925 m). `results/verify_no_response_drivers.txt` |
| python / invalid / needs script | 0 / 0 / 0 |
| hops, parents free (rule): max / median | 7 / 7 (6 of 6 deform bones over 4) |
| Blender serial constraint+IK+driver steps: max / median | 18 / 15.5 |
| Blender serial bone-eval steps: max / median | 33 / 28 |
| whole chain (strict): max / median bones | 21 / 18.5 (13 parent + 7 other edges on the longest); property-leaf view 21; cycles 0 |
| depsgraph operations in the rig | 398 |
| save/reload, plain Blender | 0.0 mm, 0.0 deg, 0.0 scale, action kept (IK and FK) |
| content | one leg: FK thigh, knee, foot, toes; IK foot with reverse-foot roll (6 roll bones: ROLL-M, HeelPivot, FRONT, OUTER-IK, RIK x2), pole with line helper, 5 parent-space bones for the pole, hinge switch, stretch switch, 2 twist-split deform bones per segment (4), 7 tweak controls (hidden), 1 toe controller. No fingers, no face |
| properties on the one hidden `Properties` bone | `ik_left_leg`, `ik_pole_follow_left_leg`, `ik_stretch_left_leg`, `fk_hinge_left_leg` |

## Table: cloudrig__biped_light

| item | value |
|---|---|
| file size | 309 kB |
| bones / deform / bendy | 242 / 29 / 29 |
| bones by purpose | control 39, tweak (hidden) 37, mechanism 137, deform 29 (plus helper pole lines counted in control) |
| constraints (208) | Copy Transforms 54, Armature 45, Stretch To 36, Limit Scale 18, Transformation 14, Damped Track 12, Copy Location 10, Copy Scale 8, IK 4, Limit Distance 4, Limit Rotation 2, Copy Rotation 1 |
| constraints by owner | mechanism 164, deform 29, control 10, tweak 5 |
| drivers | 264 (SCRIPTED 228, SUM 36); 176 read a bone transform, 88 read a property |
| drivers by verdict | works_without_scripts 256, no_response 8 (same two families as the leg, 4 + 4) |
| hops, parents free: max / median | 10 / 8 (histogram: 4 hops 3 bones, 5 hops 2, 8 hops 14, 10 hops 10); 26 of 29 deform bones over 4 |
| Blender serial constraint+IK+driver steps: max / median | 20 / 15 |
| Blender serial bone-eval steps: max / median | 39 / 31 |
| whole chain (strict): max / median bones | 27 / 23 (18 parent + 8 other edges on the longest); cycles 0 |
| save/reload, plain Blender | 0.0 / 0.0 / 0.0 (IK and FK) |
| content | spine (TORSO, HIP, HipsLower, CHST, FK-Spine, FK-Chest, hidden IK-Spine chain), neck, head, shoulders, two arms and two legs each with FK + IK + pole + hinge + stretch + parent switch, foot roll on both feet, twist-split deform bones (16), 37 hidden tweak controls. No fingers (removed), no face, no tail |

## Table: cloudrig__hand_realistic

| item | value |
|---|---|
| file size | 630 kB (mesh has a Multires modifier; the harness used its Armature-only row) |
| bones / deform / bendy | 142 / 24 / 24 (segments 4 to 32) |
| bones by purpose | control 25, tweak (hidden) 6, mechanism 87, deform 24 |
| constraints (96) | Armature 30, Copy Transforms 29, Stretch To 25, Limit Scale 4, Damped Track 3, IK 1, Limit Distance 1, Transformation 1, Copy Location 1, Copy Scale 1 |
| drivers | 159 (SCRIPTED 152, SUM 7); 145 read a bone transform; 144 of the 159 sit on deform bones (bendy shaping) |
| drivers by verdict | works_without_scripts 157, no_response 2 (same two families) |
| hops, parents free: max / median | 6 / 6; 24 of 24 deform bones over 4 |
| Blender serial steps (constraint+IK+driver): max / median | 13 / 11 |
| Blender serial bone-eval steps: max / median | 26 / 22 |
| whole chain: max / median | 17 / 15 (parent 10 + other 6); cycles 0 |
| save/reload, plain Blender | 0.0 / 0.0 / 0.0 |
| content | one arm limb (FK, IK, pole, hinge, stretch, upper arm is a stub), 19 FK finger controls with 32 hidden `STR-` tweak/segment bones, 28 `P-STR` parent bones, no IK for fingers, no curl control, no face |

## Table: cloudrig__quad_dog

| item | value |
|---|---|
| file size | 563 kB |
| bones / deform / bendy | 278 / 35 / 35 |
| bones by purpose | control 49, tweak (hidden) 37, mechanism 157, deform 35 |
| constraints (229) | Copy Transforms 60, Armature 54, Stretch To 42, Limit Scale 18, Transformation 14, Damped Track 12, Copy Location 10, Copy Scale 8, IK 4, Limit Distance 4, Limit Rotation 2, Copy Rotation 1 |
| drivers | 300 (SCRIPTED 264, SUM 36); 212 read a bone transform |
| drivers by verdict | works_without_scripts 292, no_response 8 (same two families) |
| hops, parents free: max / median | 10 / 8 (3 hops: 4 bones, 4: 3, 5: 2, 8: 14, 10: 12); 28 of 35 over 4 |
| Blender serial steps (constraint+IK+driver): max / median | 20 / 15 |
| Blender serial bone-eval steps: max / median | 39 / 30 |
| whole chain: max / median | 27 / 23; cycles 0 |
| save/reload, plain Blender | 0.0 / 0.0 / 0.0 |
| content | the biped template used as a quadruped (the arm limbs are front legs), FK tail of 4 bones, 4 `STR-` stretch controls, 8 widget meshes, 24 bones with custom shapes |

(All counts: `results/cloudrig__*.json` sections A, B, D; role split: `results/content__*.json`; role = deform if `use_deform`; control if it sits in a collection visible as saved; tweak if only in a `Tweak` collection; the rest is mechanism, which includes the `Original Bones` collection of the bones the limb is built on.)

## What the drivers are for, by group (`results/driver_groups.txt`)

| group | leg | biped | hand | dog | what it does |
|---|---|---|---|---|---|
| bendy-bone end scale (`bbone_scalein/out` X and Z, expression `scale_1 * scale_2`) | 24 | 116 | 96 | 140 | A deform bone's bendy segment ends take the scale of the two tweak controls at that end (the tweak and its parent handle). Lets an animator squash or widen the limb at a tweak control. Reads bone transforms |
| bendy-bone ease (`bbone_easein/out`, `abs(scale_Y / max(0.01, (scale_X+scale_Z)/2)) - 1`) | 11 | 56 | 48 | 68 | The segment's ease follows the tweak control's stretch along its length against its width. Reads bone transforms |
| IK/FK blend (constraint influence, SUM of `ik_<limb>`) | 6 | 25 | 5 | 25 | The limb's original bone has `Copy Transforms IK` and `Limit Scale` with influence = the property; the FK copy is always on at 1. Reads a property |
| space switch weights (Armature constraint target weights: pole follow, FK hinge, IK parent) | 4 | 36 | 4 | 36 | `1-abs(parent-n)` style one-hot weights from `ik_pole_follow_*`, `fk_hinge_*`, `ik_parents_*`. Reads a property |
| toe FK/IK weights | 2 | 4 | 0 | 4 | Toe controller follows the FK foot or the IK foot by `ik_<leg>` |
| IK stretch (`ik_stretch` on IK bones, Limit Distance influence and distance) | 4 | 16 | 4 | 16 | Stretch off by default: limit-distance with influence `1 - ik_stretch`, distance = sum of segment lengths (reads the `.length` of the `SCALE-` bones) |
| twist counter-rotation (`to_min_y_rot = -var`) | 1 | 4 | 1 | 4 | A Transformation constraint cancels the limb's axial twist on the first tweak bone; reads a bone rotation |
| hide pole line | 1 | 4 | 1 | 4 | The pole line helper is hidden with the pole bone |
| other (Stretch To bulge) | 0 | 3 | 0 | 3 | Spine volume property |
| total | 53 | 264 | 159 | 300 | |

Reading: bendy-bone shaping is 66 % (leg), 65 % (biped), 91 % (hand), 69 % (dog) of the drivers; real mode switching is 6 + 4 + 2 = 12 of 53 on the leg. Drivers that only read a property (switches) cost nothing for depth beyond one hop to the `Properties` bone; the transform-reading ones are the ones that chain.

## Where the depth comes from: deepest leg chain (`results/chain_detail_leg.txt`)

Longest parents-free chain to a deform bone, `DEF-Thigh_1.L` (all 6 deform bones have 7 hops). Only constraint, driver and IK-solve hops count; parent links in between are free:

| # | from -> to | hop | what it is for |
|---|---|---|---|
| 1 | `DEF-Thigh_1.L` -> `STR-Thigh_2.L` | Stretch To constraint, plus drivers `bbone_scaleout`, `bbone_easeout` reading `STR-Thigh_2.L` scale | The deform half-bone stretches to the next tweak control: bendy thigh segment and squash |
| (parent) | `STR-Thigh_2.L` -> `STR-H-Thigh_2.L` | parent | tweak sits under its handle |
| 2 | `STR-H-Thigh_2.L` -> `STR-Thigh_1.L` | Copy Transforms "(First)" | handle follows the upper tweak control |
| (parent) | `STR-Thigh_1.L` -> `P-STR-Thigh_1.L` | parent | |
| 3 | `P-STR-Thigh_1.L` -> `Thigh.L` | Armature constraint | the tweak control rides on the limb's original thigh bone |
| 4 | `Thigh.L` -> `IK-M-Thigh.L` | Copy Transforms "IK", influence driven by `ik_left_leg` | IK/FK blend of the original bone |
| 5 | `IK-M-Thigh.L` -> `IK-M-Foot.L` | IK solve (chain of the IK mechanism bones to the target) | the IK itself |
| (parent) | `IK-M-Foot.L` -> `RIK-Foot.L` | parent | |
| 6 | `RIK-Foot.L` -> `RIK-Toes.L` | Copy Location "(RIK)" | reverse-foot: the toe pivot of the roll rig |
| (parents) | `RIK-Toes.L` -> `HeelPivot.L` -> `OUTER-IK-Foot.L` -> `FRONT-Foot.L` | parents | roll pivots nested |
| 7 | `FRONT-Foot.L` -> `ROLL-M-Foot.L` | Transformation "(Toe Roll)" | roll control rotation drives the toe pivot |
| (end) | `ROLL-M-Foot.L` -> `IK-Foot.L` -> `root` | parents | |

Blender's own operation graph for `DEF-Toes.L` runs 18 constraint/IK/driver steps; the strict whole chain to that bone is 21 bones with 13 parent links.

Hops a light recipe could drop, and what is lost:
- Hops 1-3 (bendy tweak machinery, with the 35 bbone drivers): drop the `STR-`/`STR-H-`/`P-STR-` tweak bones and the stretch-to chain; deform bones follow the limb bones directly (or one bendy bone per segment with handles to the next bone, 0 drivers). Lost: per-segment tweak controls, scale-driven squash and ease. The smooth twist can stay with bendy-bone handles (own recipe estimate, not built here).
- Hop 4 (IK/FK Copy Transforms with influence driver): replace with one IK constraint influence on the same chain, as the own recipe does. Lost: a slider and clean FK pose kept while IK is on (the review's F3 notes the FK values leak into the IK pose); needs an operator for snapping.
- Hop 5 (IK solve): stays.
- Hops 6-7 (reverse-foot roll, 2 hops): the own recipe's nested pivots with Transformation constraints cost about the same; one hop is possible with a single roll bone that has rotation limits. Lost: separate heel, toe and ball behaviour if flattened.
- Without hops 1-4 the chain would be 3 hops (IK solve + roll), under the four-level goal.

## Rebuild (operator `pose.cloudrig_generate`)

What "rebuild" is here: regenerate the target rig from the metarig (`CMETA`) by pressing Generate. Run through the operator, with the add-on enabled in the private user resources (`userres/extensions/user_default/cloudrig`, copied from the local Bforartists extension folder; it enables headless without trouble). Script `scripts/rebuild_cloudrig.py`, results `results/rebuild__cloudrig__*.json`. The operator reports 15 warnings per leg generation (not read in detail).

| | leg_single | biped_light | hand_realistic | quad_dog |
|---|---|---|---|---|
| operator time, 3 presses, unchanged metarig (ms; machine not idle) | 114, 62, 61 | 231, 172, 177 | 178, 127, 134 | 244, 201, 198 |
| same Python object after a press | no (new object, old one deleted) | no | no | no |
| object name, collections, parent, transform, mesh modifier and parent | kept / remapped | same | same | same |
| bones, deform, constraints, drivers, bone names equal the file | yes | yes | yes | yes |
| rest pose vs the file | 0.0 mm | 0.0 | 0.0 | 0.0 |
| action assigned right after the press | **yes** (1 user) | yes | yes | yes |
| action in a saved copy | yes | yes | yes | yes |
| F-curves not resolving (keyed run) | 0 of 16 | 0 of 86 | 0 of 58 | 0 of 89 |
| deform bones, switches keyed: before vs after (mm / deg) | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |
| mesh frame 21, switches keyed (mm) | 0.0 | 0.0 | 0.0 | 0.0 |
| switch values after the press, keyed | as keyed (action drives them) | same | same | same |
| switch values after the press, set but not keyed (pole follow 1, hinge 1, stretch 0.5, parents 1) | **reset to defaults (0)** | all 18 reset | 3 reset | all 18 reset |
| deform bones, switches only set: error as it stands (mm / deg) | 28.7 / 3.5 | 50.1 / 35.0 | 22.3 / 15.4 | 50.7 / 35.0 |
| mesh, switches only set (mm at frame 21) | 28.9 | 155.5 | 22.8 | 182.9 |
| weights unchanged (by vertex and group name) | yes | yes | yes | yes |
| source bone lengthened 10 % (Thigh.L; hand: Forearm.L; descendants moved by the same offset) | +42.5 mm | +42.5 mm | +3.8 mm | +14.5 mm |
| ... joint movement in the rig (max) | 42.5 mm | 42.5 mm | 3.8 mm | 14.5 mm |
| ... action still assigned after that press | yes | yes | yes | yes |
| ... posed deform bones vs before the edit | 45.7 mm / 2.3 deg | 45.9 / 2.4 | 3.8 / 4.3 | 16.8 / 3.2 |
| ... posed mesh vs before the edit (mm at frame 21) | 39.2 | 39.2 | 4.4 | 13.4 |
| ... weights | unchanged | unchanged | unchanged | unchanged |

Answer: **Rebuild keeps animation on this engine, as long as the animator keyed the switch properties.** The add-on copies the assigned action and its slot to the new rig (`replace_old_with_new_rig` in `generation/cloud_generator.py`), remaps every user of the old object, and the action then has one user and survives a save. Property settings that are not keyed fall back to defaults, which changes the pose. The bone-length edit moves the joints correctly; the weights are not touched, so the mesh bends around the old shape until the user re-skins. The `-t 1` operator times are about 60 ms (leg) to 200 ms (dog) here; the machine was not idle (other work running), so repeat on the idle pass (`run_rb.sh`).

## Add-on on and off (`results/onoff_*.json`, `results/onoff_summary.txt`)

Same file, same pose (IK and FK variants: every config control at full amount and the switches set), evaluated deform bones: add-on registered vs not registered. Leg and biped: 0.0 mm, 0.0 deg, 0.0 relative scale, bone collection visibility equal. The rig does not depend on the add-on to evaluate.

What exists only while the add-on (or the file's `cloudrig.py` text running) is there:
- Registered with the add-on only: the `cloudrig` property group on the armature object and the `cloudrig_info` on bone collections (the data stays in the file as plain properties without it), the Generate operator, the metarig-add operator, rig components, the Settings / Collections / Hotkeys / Rig Component panels (in the file's text block: Settings, Collections filter, Hotkeys, a bone collections popup).
- Text block `cloudrig.py` (3419 lines, only imports `bpy` and Blender's own modules, so it does not need the add-on): 14 operators (Snap & Bake Bones, Switch Parents & Preserve Transforms, Snap & Bake for IK/FK toggle, Keyframe CloudRig Settings, Reset Armature, bone-collection operators), 2 panels, 2 menus. It runs only when the user allows Python in that file. The same code is in the add-on.
- Not dependent on either: the switch properties (plain custom properties on the hidden `Properties` bone in a hidden collection, reachable in the Bone tab), the drivers, the constraints, the bendy bones, the `Properties` min/max values.
- Without scripts and without the add-on: no snapping, no bake, no keep-transform parent switching, no panel, no one-click key of all settings, no regenerate. IK/FK switching works by typing the property value; hiding of IK/FK collections is a driver and keeps working.
- "No text block" is not the issue here: the text block exists and is the interface only.

## Plain Blender

All four files, IK and FK variants, keyed at 0.5 and 1.0, saved and opened in the plain Blender daily (hash 4fbd8b2332fd): deform matrices 0.0 mm, 0.0 deg, 0.0 relative scale against the Bforartists session; the action is present after reload. Limit as in the review: same Blender generation, same file version family, and it compares a file with itself.

## Option 4 notes: what we would own on top of this engine

- **Fitting source bones to a mesh:** CloudRig's input is a metarig (`CMETA`, an armature whose bones carry a component type and parameters in custom properties). The engine ships metarigs (Cloud_Human, Sintel) in `metarigs/MetaRigs.blend`. Fitting the metarig to a mesh (landmarks) is ours to do; the test file's `cloud_setup.py` does it with a landmark dict and then runs Generate. Rest-pose detail that must hold: the engine's "Flatten IK Chain" makes the limb nearly straight (3-6 deg bend), and a hand/foot roll adjustment was needed so the bendy segments do not turn the wrist or calf at rest.
- **Rig description:** the metarig plus component parameters is the description. CloudRig has about 30 component modules in `rig_components` (limb, leg, spine, fingers, tail/chain, face parts, ...).
- **Snapping, parent switching, keep-transform, bake:** live in `generation/cloudrig.py` (3419 lines) and the add-on; they are Python operators, so we would reimplement them natively or ship the text. The switch values are plain properties, so an own operator can read them.
- **Rebuild that keeps animation:** the engine does it for the action and the object's users; we would add keeping unkeyed switch values (restore properties after generate) and re-binding or re-weighting after a length change, which the engine does not do.
- **Rig size to expect:** 53 bones and 7 hops per leg, 242 bones and 10 hops for a headless body, 66 % of drivers in bendy shaping. To meet the goal (few drivers, 4 levels) we would have to own an alternate, lighter component set; the 35 leg drivers are optional features of the tweak layer.
- **Licence:** `blender_manifest.toml` and `LICENSE`: GPL-3.0-or-later, copyright 2019-2026 Demeter Dzadik & Blender Studio. Bforartists/Blender files carry GPL-2.0-or-later; combining GPL-3.0-or-later code into them makes the combined work distributable under GPL-3 terms (or later), which the "or later" allows; the author must be credited, the code stays free. No paid component. This is a reading of the licence texts, not legal advice. Widget and metarig `.blend` files in the add-on have no separate licence file (covered by the add-on's GPL-3.0-or-later, not checked further).
- **Shipped inside a user's file, opened without the add-on:** yes, it evaluates identically. Without the add-on and with scripts blocked the user has the rig and the switches as bone properties only. With the file's `cloudrig.py` allowed to run, the panel and snap operators work without the add-on.
- **Source size:** the add-on has about 50 000 lines of Python (generator, 29 components, UI); we would not copy it, only the ideas or a subset.
- **Is it bundled with Bforartists:** it is installed as an extension in a local user folder (from the Blender extensions repository), not bundled; not checked whether the build ships it.

## Not checked

- Timings (see `TIMING_COMMANDS.txt`; also the operator times on an idle machine).
- Face rig, head files, the other 14 CloudRig files (only the four named in the test instructions ran).
- Viewport draw cost; weights quality; B-Bone deformation correctness of the mesh (only mesh equality against the pre-press state).
- Why the display bone `DSP-IK-Spine` sits 0.5 to 1.6 mm off rest; whether the "bendy-bone handles not at rest" explanation holds.
- The 15 generation warnings the operator prints; failure behaviour of the generator.
- Harness `no_response` on the biped, hand and dog: the same two driver families as on the leg, hand-verified only on the leg.
- Whether any component can produce a driver-free or 4-hop rig by parameters (the Animation/tweak options of the FK and limb components were not explored).
- Rig in a Blender build other than 5.4 daily; the add-on needs 5.0+.
- Mesh bound by Armature modifier only; the `Subdivision` modifier is off in the files, Multires on the hand is switched off in the armature-only row.

## Files

`ENGINE_TRIAL.md`, `TIMING_COMMANDS.txt`, `configs/` (4), `results/` (harness json per file, `rebuild__*.json`, `drivers__*.json`, `content__*.json`, `rest__*.json`, `onoff_*`, `chain_detail_leg.txt`, `driver_groups.txt`, `verify_no_response_drivers.txt`, `old_pole_axis_Y/`), `scripts/` (`make_configs.py`, `rebuild_cloudrig.py`, `addon_onoff.py`, `onoff_cmp.py`, `drv_groups.py`, `drv_summary.py`, `content.py`, `rest_check.py`, `chain_detail.py`, `verify_nr.py`, `pole_axes.py`, `tab.py`), `run_h.sh`, `run_rb.sh`, `run_all.sh`, `userres/` (private resources, includes the copied add-on). All under `<work>/engines/cloudrig/`.
