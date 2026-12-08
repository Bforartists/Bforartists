# Rigify engine trial (task #7168)

Engine: Rigify 0.6.10, the add-on bundled with Bforartists 5.4.0 Alpha (hash daac4b00d943). Licence line in the add-on: GPL-2.0-or-later.
Harness: `harness_v2.py` (sha256 66dd189c...f87f, checked, unedited). Plain Blender used: 5.4.0 Alpha daily, hash 4fbd8b2332fd.
All runs: background mode, `-t 1`, scripts not auto-executed, private `BLENDER_USER_RESOURCES`. Four files: `rigify__leg_single`, `rigify__biped_light`, `rigify__hand_realistic`, `rigify__quad_dog`.
No timings are reported (see `TIMING_COMMANDS.txt`). The harness ran once per file to check configs; those timing fields are not used.

## Summary

1. **Rebuild does not keep animation on Rigify.** Pressing Generate (`bpy.ops.pose.rigify_generate`) clears the rig's animation data. The action stays in memory with 0 users and is gone after save and reload. Same on all four files.
2. **The usual user workarounds, tested on all four files:**
   - Fake user on the action: the action survives the press and the save, but is not assigned any more. The user must assign it by hand. After that, the pose is exact (0.0 mm, 0.0 deg) if the switch properties were keyed.
   - NLA strip: does not help. Generate removes the NLA tracks too. The action ends with 0 users and is lost on save.
   - NLA strip plus fake user: same as fake user alone (strip gone, action kept, not assigned).
   - Re-assigning by hand after the press: works, exact, but only while the action still exists (needs the fake user, or no save and reload in between).
   - Switch properties keyed (IK/FK, pole, parent) versus only set: keyed ones return with the action. Only-set ones reset to defaults on every file. After re-assigning the action without re-applying them the deform bones are off by 35.4 mm / 8.9 deg (leg), 26.9 mm / 8.3 deg (biped), 29.8 mm / 16.6 deg (dog). The hand has no mode switch (0.0).
3. **Hand-painted weights survive a rebuild** with an unchanged, lengthened or extended metarig: 0 changed weight entries on all four files (30 vertices repainted with random weights before the press). Rigify does not touch the mesh.
4. **A 10 % longer metarig bone moves the joints, the weights stay.** Bone names are identical, curves still resolve, but the mesh bends around the old weights: posed mesh vertices move up to 25.0 mm (leg), 21.4 mm (biped), 6.7 mm (dog), 0.001 mm (hand, finger bone). The user must re-weight.
5. **A renamed metarig bone breaks the animation and the weights.** All derived bones are renamed (leg: 17 bones removed, 17 added, e.g. `thigh_fk.L` becomes `upper_leg_fk.L`). Keys on the old names no longer resolve (4 of 22 curves on the leg, 4 of 80 biped, 4 of 87 dog, 4 of 28 hand). The vertex groups `DEF-thigh.L` and `DEF-thigh.L.001` stay on the mesh but have no bone: 73 weight entries (leg) are orphaned and the posed mesh is off by up to 229.5 mm. A mode property path stops resolving too.
6. **An added metarig bone (`basic.super_copy`) is the cheap case.** Three bones appear (`ORG-`, `DEF-`, control), no existing name changes, animation and weights are unaffected. The new deform bone has no vertex group, so it moves nothing until weighted.
7. **Hand edits to a generated rig are lost.** Example: the test file's fix of `DEF-spine.003` to 1 bendy segment on the dog comes back as 8 segments after a press and moves 14 mesh vertices by up to 40.6 mm at rest. Rotation modes are also reset: on the biped `chest` and `head` were `XYZ` in the file and are `QUATERNION` after a press (the file's `XYZ` comes from the test file's setup script, not from Rigify). Keys on `rotation_euler` then resolve but drive nothing: 70.0 mm / 20.0 deg error on the unprepared biped. Protocol note: after one press first, this error is 0.
8. **Depth (hops with parents free, the harness rule, pass is 4 or less): all four files fail.** Leg 9, biped 13 (max) with 25 of 35 deform bones over 4, hand 7 (15 of 21 over 4), dog 14 (35 of 46 over 4). Blender's own serial operation count (constraints, IK solver, drivers): leg 20, biped 30, hand 9, dog 32.
9. **No script needed to evaluate, add-on needed for editing.** All drivers (19 / 113 / 40 / 146) are `works_without_scripts`: no Python, all inputs resolve, one input change moves the output. Same pose with the add-on registered and unregistered: 0.0 mm, 0.0 deg, mesh 0.0 mm on all four files. Plain Blender 5.4 (add-on not enabled): 0.0 on all variants. What needs the add-on or the embedded UI script is listed in section "Add-on on and off".
10. Config checks all passed (see "Config checks"). Not checked: timings, viewport drawing cost, auto-run of the embedded UI script, face rigs.

## Config checks

Configs in `configs/`. Same motion as the test instructions: IK mode leg: foot target up 0.15 m, pitch 25 deg, toe 30, pole 0.1 m sideways (plus heel and spin controls); FK mode: thigh 30, shin 40, foot 20, toe 30 deg (leg); biped and dog list per limb. Hand: no arm IK exists in the file (the rig is a forearm stub, hand, palm and five fingers), so the two variants are `fingers_master` (five master curl controls 40 deg, hand 25 deg, forearm roll 20 deg) and `fingers_detail` (all 15 finger joints 30 deg, same hand and forearm).
Checks after the run, all four files: `controls_without_effect` empty in every variant; `controls_locked_in_ui` empty; evaluated mesh moved between frame 1 and 21 (leg 261 / 883 mm, biped 248 / 773, hand 87 / 96, dog 200 / 510); reference chain drift 0.3 to 5.7 percent (under 10). The dog `ik` variant has 23 controls, the `fk` variant 21. Whether each IK target stays within reach on the dog: not checked (the controls move deform bones; stretch is on by default in Rigify, so the limb does not show a failed reach).
Plain Blender check (F): every variant of every file, deform matrices identical to Bforartists (0.0 mm, 0.0 deg, 0.0 scale). Save and reload (E): identical (0.0).
Meshes: Armature modifier on, Preserve Volume off. Leg, biped, dog also carry a Subdivision Surface modifier (viewport off), hand a Multires (viewport on, 1 level); the `with_meshes_armature_modifier_only` row switches these off.

## Table per file

### rigify__leg_single (`RIG LEG Single`)

| item | value |
|---|---|
| bones / deform | 49 / 6 (4 bendy) |
| bones by purpose | control 17, mechanism (MCH) 20, original (ORG) 5, deform (DEF) 6, visual helper (VIS) 1 |
| constraints | 50 (DEF 11, MCH 29, ORG 8, VIS 2). Copy Transforms 19, Stretch To 6, Copy Scale 5, Copy Rotation 5, Damped Track 4, Copy Location 3, Limit Rotation 3, IK 2, Armature 2, Limit Distance 1 |
| drivers | 19 (13 on object, 6 on armature data). Verdict: works_without_scripts 19; needs_python 0; broken 0. By type: sum 16, scripted-but-simple 3. 9 carry F-curve modifiers |
| custom properties | 9 on 4 pose bones |
| collections, widgets, text blocks | 18, 18, 1 (`RIG LEG Single_ui.py`, 69 kB, 1696 lines) |
| hops, parents free (max / median) | 9 / 9; deform bones over 4: 6 of 6 |
| Blender serial ops (constraint, IK, driver), max / median | 20 / 17.5 (346 operations in the rig) |
| evaluation order, bones in chain, strict / property reads as leaves, max / median | 26 / 23.5 and 25 / 22.5 (chain mostly parent links) |
| cycles | 0 |
| content | one leg, foot, one toe; 2 bendy twist deform bones per segment (thigh, shin); IK with pole, IK stretch, foot roll (5 roll/rock MCH bones), heel and spin controls; 5 tweak controls; IK/FK switch, pole on/off, parent switches (IK_parent, pole_parent), FK limb follow. No face, no fingers |

### rigify__biped_light (`RIG BIPED Light`)

| item | value |
|---|---|
| bones / deform | 222 / 35 (22 bendy) |
| bones by purpose | control 76, MCH 78, ORG 29, DEF 35, VIS 4 |
| constraints | 209 (DEF 51, MCH 113, ORG 37, VIS 8). Copy Transforms 87, Stretch To 29, Copy Scale 23, Damped Track 16, Copy Rotation 15, Copy Location 12, Armature 9, IK 8, Limit Rotation 6, Limit Distance 4 |
| drivers | 113 (89 object, 24 data). works_without_scripts 113; others 0. Sum 64, scripted-but-simple 49. 36 with F-curve modifiers |
| custom properties | 39 on 17 pose bones |
| collections, widgets, text blocks | 18, 80, 2 (the second `_ui.py.001` is an identical leftover copy, 93 kB each) |
| hops, parents free (max / median) | 13 / 12; over 4: 25 of 35 (histogram: 2: 2, 3: 5, 4: 3, 5: 3, 12: 10, 13: 12) |
| Blender serial ops, max / median | 30 / 23 (1487 operations) |
| evaluation order, strict / leaves, max / median | 41 / 31 and 42 / 32 |
| cycles | 0 in the hops view (the earlier `MCH-torso.parent` / `torso` property read cycle is a strict-view artefact) |
| content | spine (torso, hips, chest, neck, head, 10 spine tweak controls), two arms and two legs (IK, FK, 5 tweak each, pole, stretch, foot roll with 10 roll/rock MCH bones), shoulders, pelvis, breast bones; 9 twist-like second segments. Toe 2. No face, no fingers. Head/neck follow, torso parent switch |

### rigify__hand_realistic (`RIG Hand - Realistic`)

| item | value |
|---|---|
| bones / deform | 101 / 21 (15 bendy) |
| bones by purpose | control 29, MCH 30, ORG 21, DEF 21 |
| constraints | 76 (ORG 26, DEF 15, MCH 35). Copy Transforms 35, Stretch To 15, Copy Location 10, Copy Scale 9, Copy Rotation 7. No IK |
| drivers | 40 (10 object, 30 data). works_without_scripts 40. Sum 30, scripted-but-simple 10 |
| custom properties | 5 on 5 pose bones (`finger_curve`) |
| collections, widgets, text blocks | 23, 29, 2 (7.6 kB each; two panels, no operators) |
| hops, parents free (max / median) | 7 / 7; over 4: 15 of 21 (histogram 1: 1, 2: 1, 3: 4, 7: 15) |
| Blender serial ops, max / median | 9 / 7 (678 operations) |
| evaluation order, strict, max / median | 19 / 16 |
| cycles | 0 |
| content | forearm and hand as copy controls (no arm IK, no pole, no IK/FK switch), five palm bones, 5 fingers x 3 joints with master curl control per finger (6 master/curl-type controls) and per-joint detail controls (20), 15 bendy finger deform bones. No twist bones, no tweak layer |

### rigify__quad_dog (`RIG QUAD Dog`)

| item | value |
|---|---|
| bones / deform | 283 / 46 (34 bendy) |
| bones by purpose | control 95, MCH 104, ORG 34, DEF 46, VIS 4 |
| constraints | 263 (DEF 73, MCH 137, ORG 41, VIS 8, control 4). Copy Transforms 109, Stretch To 44, Copy Scale 29, Damped Track 22, IK 18, Copy Location 14, Copy Rotation 12, Armature 9, Limit Distance 6 |
| drivers | 146 (106 object, 40 data). works_without_scripts 146. Sum 93, scripted-but-simple 53. 49 with F-curve modifiers |
| custom properties | 48 on 25 pose bones |
| collections, widgets, text blocks | 19, 99, 1 (90 kB, 1863 lines) |
| hops, parents free (max / median) | 14 / 14; over 4: 35 of 46 (histogram 2: 2, 3: 3, 4: 6, 5: 3, 8: 4, 14: 28) |
| Blender serial ops, max / median | 32 / 25 (1902 operations) |
| evaluation order, strict / leaves, max / median | 40 / 33 and 41 / 34 |
| cycles | 0 |
| content | spine with 18 tweak controls, tail (5 controls), neck, head; four paw limbs (rear paw leg with 3-bone IK chains, front paw), IK/FK per limb, pole, stretch, 39 tweak controls, 13 second-segment deform bones, 4 toe deform bones. No face, no fingers; no foot-roll MCH bones with roll/rock names (the paw uses `MCH-foot_ik3` / `MCH-shin_ik3` chains) |

## Where the depth comes from (leg, deepest chain to a deform bone)

Definition B: constraint, IK and driver hops count, parent links are free. `DEF-thigh.L`, 9 hops (`results/content__leg_single.json` holds the full per-hop record):

| # | hop | constraint or driver on it | what it is for |
|---|---|---|---|
| 1 | `DEF-thigh.L` to `thigh_tweak.L.001` | Stretch To | the bendy deform bone aims at the tweak control (bendy segments, rubber hose) |
| 2 | `MCH-thigh_tweak.L.001` to `thigh_tweak.L` | Copy Transforms (after a parent link) | the middle tweak helper follows the tweak control |
| 3 | `MCH-thigh_tweak.L` to `ORG-thigh.L` | Copy Location + Damped Track | tweak mechanism placed on the original bone |
| 4 | `ORG-thigh.L` to `thigh_ik.L` | Copy Transforms.001 (influence driven by `IK_FK`) | the original bone is the IK/FK blend; here the IK side |
| 5 | `thigh_ik.L` to `thigh_ik_target.L` | IK solver (chain on `MCH-shin_ik.L`) | solves the leg to the foot target |
| 6 | `MCH-thigh_ik_target.parent.L` to the target space | Armature constraint `SWITCH_PARENT` (weights from `IK_parent` driver) | parent switching of the IK foot target (root, others) |
| 7 | `MCH-thigh_ik_target.L` to `MCH-foot_roll.L` | Copy Location | target follows the end of the foot-roll chain (after 4 parent links through roll1, roll2, rock1, rock2) |
| 8 | `MCH-heel.02_rock2.L` to `foot_heel_ik.L` | Copy Rotation | heel control rotates the roll/rock pivots (after parents through spin, foot_ik) |
| 9 | `MCH-foot_ik.parent.L` to `root` | Armature constraint `SWITCH_PARENT` | parent switching of the foot control itself |

The biped adds 4 more hops on the same chain through the spine (`ORG-spine.006`, tweak, `head`, `chest`) because the leg's parent is the torso; the dog adds a second IK chain (`MCH-foot_ik3`, `MCH-thigh_ik2`) and the spine path.

What a light recipe could drop, and what is lost with each:
- Hops 1 to 3 (tweak stage): put bendy segments on the deform bones and drop the tweak helpers. Loses the tweak (rubber-hose) controls on the limb. 3 hops saved.
- Hops 6 and 9 (parent switching): remove the Armature constraints. Loses the foot and pole space switch (root, torso, world). 2 hops saved.
- Hops 7 and 8 (foot-roll chain): replace by one or two Transformation constraints on pivots as the own recipe does, or drop heel and spin. Loses heel, rock and spin controls. 1 to 2 hops saved.
- Hop 4 (ORG as IK/FK blend): a single chain where the IK constraint influence is the switch removes the separate IK and FK chains. Loses independent FK pose while in IK, and the IK/FK slider as a single property.
- Hop 5 (IK solve) stays. A recipe of IK solve, foot-roll and the deform chain lands at about 3 to 4 hops.

## Rebuild result

"Rebuild" for Rigify means: press Generate on the metarig, which deletes the old generated bones and creates them again with the same names, in the same rig object. Script `scripts/rebuild_rigify_op.py`, config key `rebuild`, results `results/rebuild__<id>.json` and `__prepress.json`. Variant used: the first (IK) variant of each config. Animation made with `keyframe_insert`, controls keyed at frames 1 and 21; for "keyed" the mode switches were keyed too. Matrices compared at frames 1, 11, 21 (deform bones, and evaluated mesh vertices).

Two series: `rebuild__<id>.json` starts from the file as the test file builder saved it; `rebuild__<id>__prepress.json` presses Generate once before keying, so keys are made on a rig Rigify itself made. Use the second for fair numbers (reason: finding 7, rotation modes and bendy settings differ in the saved files).

| result (unchanged metarig, after the press) | leg | biped | hand | dog |
|---|---|---|---|---|
| same rig object | yes | yes | yes | yes |
| action still assigned | no | no | no | no |
| action users right after the press | 0 | 0 | 0 | 0 |
| actions in the saved and reloaded file | 0 | 0 | 0 | 0 |
| curves that still resolve | 22 / 22 | 80 / 80 | 28 / 28 | 87 / 87 |
| after re-assigning, switches keyed: deform and mesh error (prepress series) | 0.0 mm, 0.0 deg, mesh 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.001 | 0.002 mm, 0.0 deg, mesh 0.002 |
| after re-assigning, switches only set (not keyed) | 35.4 mm / 8.9 deg, mesh 42.8 | 26.9 / 8.3, mesh 33.8 | 0.0 (no switch) | 29.8 / 16.6, mesh 39.0 |
| same, then properties re-applied by hand | 0.0 | 0.0 | 0.0 | 0.002 |
| property values right after the press | reset to default | reset | n/a | reset |
| operator time, three presses (ms), other programs were running | 32.0, 32.0, 30.8 | 145.9, 130.7, 141.0 | 211.6, 203.9, 203.8 | 172.0, 172.6, 178.7 |

Workarounds (same table on all four files; results in the `fake_user`, `nla_strip`, `nla_fake` blocks):

| user does before the press | assigned after | action kept in memory | in saved and reloaded file | pose after re-assigning by hand |
|---|---|---|---|---|
| nothing (action 1 user) | no | yes, 0 users | no (lost) | exact if switches were keyed |
| fake user on the action | no | yes, 1 user (the fake one) | yes | exact if switches were keyed |
| action pushed into an NLA strip | no, NLA tracks gone (0 tracks after) | yes, 0 users | no (lost) | exact if switches were keyed |
| NLA strip and fake user | no, NLA tracks gone | yes | yes | exact if switches were keyed |
| switches keyed vs only set | n/a | n/a | n/a | keyed: exact. Set only: 26.9 to 35.4 mm error until properties are set by hand again |

Metarig edits (prepress series, after re-assigning the action):

| edit | leg | biped | hand | dog |
|---|---|---|---|---|
| bone lengthened 10 % (`thigh.L`; hand: `f_index.01.L`) | metarig 0.4252 to 0.4677 m; names identical; posed deform bones off 51.5 mm / 4.8 deg; posed mesh up to 25.0 mm; weights unchanged | same bone; 48.7 mm / 3.9 deg; mesh 21.4 mm; weights unchanged | 3.6 mm / 3.5 deg; mesh 0.001 mm; weights unchanged | 17.3 mm / 4.3 deg; mesh 6.7 mm; weights unchanged |
| bone renamed (`thigh.L` to `upper_leg.L`; hand `f_index.01.L` to `f_idx.01.L`) | 17 bones renamed; 4 of 22 curves unresolved; 2 vertex groups orphaned, 73 weight entries; mesh off up to 229.5 mm | 17 renamed; 4 of 80 unresolved; 79 entries orphaned; mesh 221.4 mm | 7 renamed; 4 of 28 unresolved; 1 group, 95 entries orphaned; mesh 58.6 mm | 20 renamed; 4 of 87 unresolved; 76 entries orphaned; mesh 71.2 mm |
| bone added (super_copy child) | `ORG-`, `DEF-`, control added; nothing removed; animation exact; weights unchanged; no group for the new deform bone | same | same | same |
| 30 vertices hand-painted before the press | 0 of 240 weight entries changed | 0 of 1446 | 0 of 2201 | 0 of 1594 |

Answer: **Rebuild does not keep animation on Rigify.** It keeps names, so a user who keeps the action alive (fake user) and assigns it again gets the same pose when the switch properties were keyed. Everything the user did not key (switch settings), the NLA, and any hand edit to generated bones is lost. A rebuild flow that wants to keep animation has to hold the action itself (fake user), re-assign it, restore the properties, and re-fit weights.

## Add-on on and off

Test: same file, same pose (first variant controls at full amount, switches set), add-on enabled then disabled in the same session (`scripts/addon_onoff.py`, `results/addon_onoff__<id>.json`).
- Deform bone matrices and evaluated mesh: identical on all four files (0.0 mm, 0.0 deg, mesh 0.0 mm). Drivers valid with the add-on: 19 / 113 / 40 / 146; without: the same, all valid. The pose bone custom properties stay readable (9 / 39 / 5 / 48).
- Plain Blender 5.4 daily (Rigify not enabled): identical (check F, 0.0 on every variant of every file).
- Rigify is not enabled in the factory-startup session of either build. All the harness numbers above were taken without it.
- Exists only while the add-on is registered: `pose_bone.rigify_type` and the rigify parameters (so a metarig cannot be edited, nor `Generate` pressed: the operator list shows `rigify_generate`, `rigify_copy_parameters` and six more only while registered); the metarig-building menu; the collection UI rows list. Lost with it: nothing in the evaluation.
- Embedded in the file and not part of the add-on: the `<rig>_ui.py` text block. Per the static scan: leg and biped 12 operators + 3 panels (Snap Bones, Apply Snap to Keyframes, Clear Keyframes and Transformation, Snap IK to FK with bake variants, Toggle Pole, Switch Parent keep transform, Get Frame Range; panels Rig Main Properties, Rig Bake Settings, Rig Layers); dog 10 operators + 3 panels; hand only 2 panels (layers/properties, no operators). It is a script: it registers when the file is opened with Python auto-run allowed. I did not run it (no autoexec). A user who opens the file with auto-run off gets the rig and the Bone properties tab (properties like `IK_FK`, `pole_vector` are still editable), but no snapping, no keep-transform parent switch, no bake, no Rig Layers panel. "Not checked" for the case with auto-run on.
- The panel class lists for "off" in the result json show the Rigify panels still listed after disabling (Python keeps the class objects alive); treat the "panels" field as unreliable, the operator list is the reliable one.

## Plain Blender

Check F ran for all four files, both variants of each, against the daily 5.4.0 Alpha (hash 4fbd8b2332fd): 0.0 mm, 0.0 deg, 0.0 relative scale. The plain build reads the files with a warning (the file is a sub-version newer). Limits: same Blender generation, add-on not enabled there. It does not show behaviour of the UI script.

## Option 4 notes (our placement and handling on top of Rigify)

What we would own on top of Rigify:
- **Fitting source bones to a mesh.** Rigify has no fitting: the metarig is placed by hand or by the test file's own landmark scripts (`autofit.py`, `facefit.py`). We would own landmark finding, bone placement, finger axis (the notes say Rigify's automatic finger axis followed the thumb the wrong way) and the front-paw heel fixes the dog needed.
- **The rig description.** Rigify's description is the metarig: bone positions plus `rigify_type` and parameters per bone. It is an armature, not a data file, and its parameters live in add-on property groups (inaccessible with the add-on off). Our own description would sit beside it and be applied to the metarig.
- **Snapping.** Rigify's snap operators are in the embedded UI script. A native tool would need its own IK/FK snap and parent-switch-with-keep-transform; the ones in the file work only with auto-run on.
- **Parent switching.** Rigify does it with Armature-constraint weights driven by an integer property. A switch needs the operator that keeps the transform; without it the control jumps.
- **Rebuild that keeps animation.** Rigify does not (see above). We would own: hold the action (fake user), re-assign after the press, restore the switch properties, rename-map keys when a metarig bone is renamed (the derived names change in 17 bones), restore rotation modes and bendy settings, re-fit weights after a length change, and cut the cost (30 to 210 ms per press, by file).
- **What Rigify provides that we would not have to build:** the whole limb, spine, finger, paw and tail generators, tweak layers, stretch, widgets, bone collections and a UI script.
- **Licence.** The bundled add-on is GPL-2.0-or-later (SPDX line in `__init__.py`). It is free to use, change and ship with the same licence; code copied into our own native C++ code would carry GPL terms (Bforartists is GPL too, so this is compatible). The output of the add-on, a rig in a user's file, is the user's data. Not a paid engine.
- **Shipping a Rigify rig inside a user's file, opened without the add-on:** evaluation is exact without the add-on (0.0 mm on Bforartists with it off and on plain Blender), because bones, constraints and drivers are plain data, no Python in drivers (every driver `works_without_scripts`). What the user does not get without the add-on or without auto-run: the UI script's panels and operators, regeneration, and metarig parameters. Opening it needs no add-on to pose.
- **What this means for the depth goal.** The rig fails the four-hop goal on every file (7 to 14 hops). Hops come from the generator's stages (tweak, ORG, MCH, IK target, parent switch, roll). Option 4 over Rigify cannot meet the goal unless the generator is changed or configured to skip stages; whether the generator has parameters that remove tweak or parent-switch stages was not tested.

## Not checked

- Timings (frame step, drag step, rebuild time on an idle machine). Press times above were taken while other programs ran.
- Rigify with the embedded UI script registered (auto-run on): snap operators, Rig Layers panel, parent switch with keep transform.
- Bone reach of the dog IK targets with IK stretch off; the dog `ik` variant was set to stretch on (default).
- Face rigs (the face files are not in this set), Rigify's other limb types, the effect of rebuild on bound meshes with several objects (heavy biped).
- Viewport draw cost, weight quality (weights are automatic and not cleaned).
- Rig behaviour tests like the knee-follows-pole check (REVIEW F3) were not repeated here; the earlier reviewed note says Rigify holds the knee on the pole plane (0.0 mm).
- Whether a different Rigify setting removes generator stages (tweak, parent switch, foot roll).
- The harness `drift` and `locked` checks passed; I did not repeat the 5-run timing protocol.

## Files

In `<work>/engines/rigify/`:
`ENGINE_TRIAL.md` (this), `TIMING_COMMANDS.txt`, `harness_v2.py` (copy, unedited), `configs\rigify__{leg_single,biped_light,hand_realistic,quad_dog}.json`, `results\rigify__<id>.json` (harness, sections A-F), `results\rebuild__rigify__<id>.json` and `__prepress.json`, `results\addon_onoff__<id>.json`, `results\content__<id>.json` (content and per-hop chain), `results\regen_diff__<id>.json` (file rig versus regenerated rig), `scripts\` (`run.sh`, `run_rebuild.sh`, `rebuild_rigify_op.py`, `addon_onoff.py`, `content_and_chain.py`, `probe_regen_diff.py`, `listbones.py`, `metanames.py`).
