# Engine trial: Rig Creator 1.5.3 (paid add-on), task #7168

Build: Bforartists 5.4.0 Alpha, hash daac4b00d943, background mode, `-t 1`, scripts not auto-executed.
Harness: `method/harness_v2.py`, sha256 66dd189c...f87f (checked, not edited). Plain Blender: 5.4.0 Alpha daily, hash 4fbd8b2332fd.
Work folder: `<work>/engines/rigcreator/`. Add-on installed only in the private folder `userres_on\` (its code is not copied into any record file).
Timings were taken by the harness as a side effect and are **not reported**; the timing commands are in `TIMING_COMMANDS.txt`.

The row holds two different things, reported apart and never added together:

- **Human template** (`biped_light`): a pre-built 962-bone rig that the add-on appends and the test file builder fitted to the landmarks.
- **Generator chains** (`leg_single`, `hand_realistic`, `quad_dog`): plain deform chains plus controls made by the add-on's IK and FK generators. No drivers, no properties.

## Summary

1. **Chains work without the add-on, exactly.** On `leg_single`, `quad_dog` and `hand_realistic` the evaluated deform bones with the add-on registered and without it differ by 0.0 mm and 0.0 deg, at rest and in an IK pose and an FK pose (same file, same pose, both processes). There is nothing in these files that needs the add-on to evaluate. What needs it is only the tools (generators, panels), not the result.
2. **The human template depends on the add-on, and the dependence is large.** All 250 drivers read a property group the add-on registers on the rig object. Without it: `broken_unresolved_input` 229, `broken_driven_property_missing` 21, `works_without_scripts` 0. With the add-on registered (loaded at start): the rig comes alive in the IK state (the stored property values are IK on, pole on, stretch on; the file's own constraint values are the FK state). 229 drivers respond to their property (my own check, writing through the registered property); the same 21 stay dead because they target constraints that do not exist in this file (the follow switches of both hand controls and both foot controls, the eye follow, two thumb stretch switches).
3. **Add-on on against off, deform bones of the template, same file and pose:** at rest 0.44 mm / 1.84 deg (8 of 188 bones over 0.1 mm); in the IK pose up to **254.6 mm / 81.8 deg**, 173 of 188 bones differ over 0.1 mm (arms, hands, fingers, legs, feet, face); in the FK pose limbs, hands and feet are identical (0.0) but the 114 face bones differ up to 72.9 mm / 81.8 deg and one spine bone 23.6 mm. Without the add-on 12 of the 21 controls of the IK pose (both IK hands, both IK feet, heel roll, four poles) move no deform bone at all; with it, none is without effect.
4. **Depth (hops with parents free; four is the limit):** leg_single 3, hand 2, dog 5 (2 of 30 deform bones over 4), human template **12** (172 of 188 deform bones over 4; median 9). Blender's own serial constraint/IK/driver steps: 6, 6, 12, 23. The depth does not change with the add-on on or off (driver reads are leaves). No cycles.
5. **Rebuild.** There is no regenerate operator for chains: running the generator again **adds a second set of controls** and the old keys stop driving (203 mm / 30 deg off, same file). If the user first deletes the 7 generated bones and the 3 deform constraints by hand, the operator recreates the same names and the animation is exact (0.0 mm). For the template the engine's operator is Reset Armature (`rgc.rstarmature`, type RESET_ALL, re-fits the rig to the `base_*` reference bones): the action stays assigned, all 80 curves still resolve, switch values are unchanged, saved and reopened it is still there. Weights and mesh binding are not touched; after a 10 % bone edit the posed mesh moves 24.9 mm (leg) and 27.0 mm (template) away from the old shape and nothing re-weights it.
6. **Limb behaviour (leg_single, no add-on needed):** knee stays on the pole plane (0.0 mm) for foot up, sideways, yaw, roll, pitch. IK stretch is always on (cannot be switched off without editing the constraint): bones shrink 3.7 % at foot up 0.15 m and grow 15 % at 0.5 m beyond reach. No foot roll, no IK/FK switch, no FK controls for thigh/shin/foot, no tweak or bendy segments, no parent switching, no snapping on the generator legs. A pitch of 25 deg about the ankle puts the toe tip 72 mm under the floor.
7. **Option 4 in one line.** The chain generators are a thin layer (controls + Copy Transforms, IK constraint) that a recipe of ours can reproduce with no add-on dependence; the human template is a big add-on-bound product (962 bones, 250 drivers, 177 fitting bones) that we cannot ship to a user without the add-on and keep it alive.

## Files and what each contains

Config choice: the same motion as the review asks, mapped to each rig's own control axes (the controls' local axes are rotated; amounts are composed so that the world motion is the same). Configs in `configs/` (add-on off) and `configs_on/` (biped, sets written through the registered property path).

| file | controls keyed (IK / FK) | what they are |
|---|---|---|
| leg_single | 5 / 1 | IK: foot target up 0.15 m (two location channels along the tilted local axes), pitch 25 deg, pole 0.1 m sideways, toe 30 deg. FK: toe only (thigh, shin, foot have no FK controls on this rig) |
| hand_realistic | - / 21 | FK only: forearm 30, hand 20, palm 10, finger phalanges 30 (four fingers, three each), thumb 30 |
| quad_dog | 21 / 16 | IK: spine up 0.05, mid spine 15, neck 20, head 20, tail 20, four feet up and pitched, four poles 0.1 m, four toes 30. FK: spine chain, neck chain, tail chain, toes |
| biped_light | 21 / 21 | body: Root_move up 0.05, hips 15 about vertical, chest 15, neck 20, head 20, both shoulders 15. IK: both hands (0.15 m inward, pitch 25), both feet (up 0.15 and 0.10, left pitch 25, toes 30, heel roll 20), four poles 0.1 m. FK: arm chains 30/40/20, leg chains 30/40/20/30 |

Checks after the runs: `controls_without_effect` empty and `controls_locked_in_ui` empty on every file except the biped with the add-on off (see below); mesh check above 0 on all (leg 218.8 mm IK, hand 276.4 mm, dog 360.7 mm IK, biped see json); IK targets within reach (leg and dog feet are moved up or toward the body).

Modifier stacks of the bound meshes (as in the file): leg Armature + Subdivision (viewport off); dog the same; **hand Armature + Multires (viewport on, level 1)** which makes the as-is mesh row of the hand far heavier than its `with_meshes_armature_modifier_only` row (use the latter; the numbers are in the json, not reported here). Preserve Volume off everywhere.

## Table: leg_single (`results/rigcreator__leg_single.json`)

| item | value |
|---|---|
| bones / deform / controls / mechanism | 12 / 4 / 5 / 3 |
| constraints | 6 (Copy Transforms 5, IK 1) |
| drivers | 0 (no custom properties, no bone collections, 3 widget objects) |
| depth, hops parents free, max / median | 3 / 2; deform bones over 4: 0 of 4 |
| Blender serial constraint/IK/driver steps, max / median | 6 / 4.5 |
| evaluation order, edges (every edge counts 1) | 6 |
| save and reload, plain Blender | 0.0 mm / 0.0 deg both, IK and FK variant |
| contains | thigh, shin, foot, toe deform; IK leg (chain 2, pole, stretch on, target is a world-space control with no parent); FK toe; no twist, no bendy, no foot roll, no switch |

## Table: hand_realistic (`results/rigcreator__hand_realistic.json`)

| item | value |
|---|---|
| bones / deform / controls | 42 / 21 / 21 |
| constraints | 21 Copy Transforms (each deform bone copies one FK control) |
| drivers | 0 |
| depth, hops max / median | 2 / 2; over 4: 0 of 21 |
| Blender serial steps, max / median | 6 / 4 |
| evaluation order edges | 7 |
| save and reload, plain Blender | 0.0 / 0.0 |
| contains | forearm, hand, four palm bones, 3 phalanges per finger (12), thumb (3); FK only. No IK, no finger IK, no twist, no bendy bones, no spread or curl controls |

## Table: quad_dog (`results/rigcreator__quad_dog.json`)

| item | value |
|---|---|
| bones / deform / controls / mechanism | 76 / 30 / 34 / 12 |
| constraints | 38 (Copy Transforms 34, IK 4) |
| drivers | 0 |
| depth, hops max / median | **5** / 3; over 4: 2 of 30 (histogram 1:5, 2:9, 3:6, 4:8, 5:2) |
| Blender serial steps, max / median | 12 / 6 |
| evaluation order edges | 14 |
| save and reload, plain Blender | 0.0 / 0.0 |
| contains | spine 5, neck 2 + head, tail 4, two shoulders, four IK legs (thigh, shin, foot, toe each, poles, stretch on), FK toes, no face, no twist, no bendy |

## Table: biped_light, human template (`results/rigcreator__biped_light.json` add-on off, `results/rigcreator__biped_light__addon_on.json` add-on on)

| item | add-on off | add-on on |
|---|---|---|
| bones | 962 | 962 |
| deform | 188 (face 102, body 86) | same |
| controls (custom shape) / mechanism | 420 / 354 (of the mechanism, **177 are `base_*` fitting bones** with no constraint) | same |
| constraints | 848: Copy Transforms 312, Stretch To 207, Transform 64, Copy Location 61, Copy Scale 59, Armature 52, Copy Rotation 46, Damped Track 26, IK 21 | same |
| constraints by purpose | deform: body 172, face 191; controls: body 161, face 86; mechanism: body 167, face 71 | same |
| bendy bones (segments over 1) | 139 | 139 |
| bone collections / widget objects | 51 / 4 | same |
| drivers, all on the object | 250: 159 drive Armature-constraint weights (follow and parent switches), 70 drive influences (IK/FK, pole, face), 21 drive IK `use_stretch` | same |
| driver verdicts (v2) | `broken_unresolved_input` 229, `broken_driven_property_missing` 21, works 0 | `works_without_scripts` 81, `no_response` 148 (see note), `broken_driven_property_missing` 21 |
| driver expressions needing Python | 0 | 0 |
| depth, hops max / median | **12** / 9; over 4: 172 of 188 | same |
| Blender serial steps, max / median | 23 / 14 | same |
| evaluation order edges | 31 | 31 |
| controls without effect | IK variant: 12 of 21 (both IK hands loc and rot, both IK feet, heel roll, four poles); FK variant: 0 | none |
| save and reload, plain Blender (off only) | 0.0 mm / 0.0 deg | 0.0 / 0.0 (same session; plain Blender not run for this state) |
| non-rest pose values stored in the file | 10 bones | same |
| contains | **face** (102 deform, 189 controls, eyes, brows, mouth, teeth, tongue, ears, cheeks, jaw), **fingers** (38 deform; per finger FK, IK, curl, stretch and follow switches), **toes/feet** (20 bones, heel roll rig of 5 pivots), **twist** (78 deform bones named `_UP_`/`_DOWN_`, each limb segment in two halves with Stretch To), **bendy** (139), **stretch** (207 Stretch To, IK stretch), **parent switches** (Armature constraints on hands, feet and poles, 52), IK/FK per limb, pole per limb, spine of 3 + roots, no tail |

Note on `no_response` 148 with the add-on on: the harness changes a driver input through the property's raw path, and on a registered property group that write does not reach the property (checked on `leg_ik_fk_L`: raw write left the constraint influence at 1.0, a write through the registered property set it to 0.0). I therefore ran my own check that writes through the registered properties: **229 of 229** drivers with a resolvable target respond; 21 target a missing constraint. Read the `no_response` count as a harness limit on this engine, not as dead drivers.

The 21 drivers with a missing target (path as stored): Armature weights `ik_arm_L.003` x5, `ik_arm_R.003` x5, `ik_leg_L` x3, `ik_leg_R` x3, `subeyes` x3, and `use_stretch` of `ik_thumb_L.002`, `ik_thumb_R.002`. The Armature constraints of the hand and foot follow switches exist on `ik_arm_L.003.001` / `ik_leg_L.005`, not on the bones the drivers name. The add-on's own "set drivers" operator (`rgc.properties` type SET) ran and left the 21 unchanged. So in this file the hand and foot follow switches (parent switching) do not work even with the add-on installed.

## Depth: where it comes from

**leg_single, deepest deform bone `toe.L`, 3 hops (parents free):**

| hop | bone | link | what it is for |
|---|---|---|---|
| 0 | `toe.L` (deform) | Copy Transforms | the deform bone copies its FK control |
| 1 | `FKtoe.L.001` (control) | parent, parent, parent: foot, shin, thigh | the FK toe control hangs under the deform foot, so it rides the whole leg |
| 2 | `thigh.L` | Copy Transforms | the deform thigh copies the IK helper chain (`ik_thigh.L.001`) |
| 3 | `ik_thigh.L.001` (mechanism) | IK chain to `cont_ik_thigh.L.003` (target) and pole `.004` | the IK solve; the target control has no parent (world space) |

Other deform bones: thigh, shin, foot 2 hops each (copy a helper, IK solve). The helper bones `ik_thigh.L.001..003` exist only so the deform bones are not the IK bones; the third helper copies the target to give the foot its orientation.

**quad_dog, deepest `front_toe.L`, 5 hops:** copies `FKfront_toe.L.001` (1), the front leg copies its IK helper (2), the IK chain depends on the pole control `cont_ik_front_thigh.L.004` (3), which hangs from `.002` under the shoulder deform bone, which copies `FKshoulder.L.001` (4), which hangs under spine.05 ... spine.01, which copies `FKspine.01.001` (5). The last two hops exist because every generated control hangs from the deform skeleton instead of from the control skeleton.

**biped_light, deepest `def_leg_UP_L.001`, 12 hops** (add-on off or on; the path crosses no driver):

1. `def_leg_UP_L.001` copies and stretches to `cont_leg_UP_L.001` (Copy Transforms, Stretch To): deform copies the control that carries the segment shape.
2. `cont_leg_UP_L.001` (Armature constraint, no parent) is weighted from `subleg_L.001`.
3. `subleg_L.001` copies `cont_subleg_L.001`.
4. `cont_subleg_L.001` (Copy Rotation 0.65 from `root_leg_L`, Damped Track, Copy Scale from `Root_hip`) follows `cont_subleg_L.002` (bend helper).
5. `cont_subleg_L.002` hangs under `rot_leg_L.002`, which copies `fk_leg_L.002` and, blended by the IK/FK driver, `ik_leg_L.002`.
6. `rot_leg_L.001` copies `fk_leg_L.001` and `ik_leg_L.001` (the blend bone, two Copy Transforms).
7. `ik_leg_L.001` is IK-solved: chain depends on the pole control `poleleg_L`.
8. `poleleg_L` hangs under `ROOT_POLELEG_L`, which blends toward `ROOT_POLELEG_L_2` (Copy Transforms, influence 0 at rest).
9. `ROOT_POLELEG_L_1` Damped Track to `ik_subleg_L.001`.
10. `ik_subleg_L.001` hangs under the five heel/ball roll pivots `rot_ik_leg_L.001..005`, each with Transform constraints reading `rot_ik_leg_L` (foot roll).
11. `rot_ik_leg_L` / `ik_leg_L` / `ik_leg_L.005` (Armature constraint: the follow switch) then `root_leg_L`.
12. `root_leg_L` (Copy Scale) hangs under `def_hip_L` (Copy Transforms + Stretch To to `cont_hip_L`), which hangs under `rot_spine_DOWN.002` and `.001` (Copy Rotation from `hips`), under `Root_hip`, `Root_move`, `root_rotation`.

Hops a light recipe could drop, and the feature lost:

| hop | saving | feature lost |
|---|---|---|
| deform copies a control (every deform bone, 1 hop) | 1 | controls and deform decoupled; deform bone could be the control (as in our own chains) |
| IK helper chain (3 helpers per limb, leg_single) | 1 | IK on the deform bones directly is possible, but then no FK/IK blend and no separate orientation helper |
| pole hangs from deform skeleton (dog) | 2 | none that is visible; parent the pole to a control root instead |
| blend bones `rot_leg_L.00N` (FK + IK copies) | 1 to 2 | IK/FK blend (a recipe with a switch could use one more Copy Transforms and a keyed influence instead of a driver) |
| bend helpers `cont_subleg`, `subleg`, `C_subleg` (3 hops) | 3 | the rubber-hose shaping of the limb halves (Stretch To, Damped Track) and the soft knee |
| pole root and Damped Track bones (2 hops) | 2 | pole follow spaces |
| five roll pivots (2 hops through parents, constraint on each) | 1 to 2 | the foot roll (heel, ball, toe) |
| Armature constraint follow switches (2 hops) | 2 | parent switching of hands, feet, poles |
| hip and spine under the leg root | 2 to 3 | the legs follow the hips with scale and rotation gains |

## Rebuild (what "rebuild" is for this engine)

There is no "regenerate" operator. The engine's own operations are: for the template, **Reset Armature** (`rgc.rstarmature`, type RESET_ALL: re-fits the rig to the `base_*` reference bones, which the user places); for chains, **Run** of the IK generator (`rgc.generatorsbones`, type Ik), which only adds. Both pressed through `bpy.ops` with a 3D view context. Script `scripts/rebuild_rc.py`; results `results/rebuild__rigcreator__leg_single.json` and `results/rebuild__rigcreator__biped_light.json`. Source edit: one source bone 10 % longer, everything below it moved (thigh 0.4252 -> 0.4677 m; template `base_leg_L.001` the same).

| | leg_single, IK generator | leg_single, generator run again, no cleanup | biped template, Reset Armature |
|---|---|---|---|
| user step before pressing | delete the 7 generated bones and the 3 constraints on the deform bones | none | none |
| same object | yes | yes | yes |
| bones before / after, names | 12 / 12, identical | 12 / 19, 7 new (`cont_ik_thigh.L.005..008`, `ik_thigh.L.004..006`) | 962 / 962, identical |
| action assigned after | yes, 1 user, not fake | yes | yes |
| F-curves resolving | 14 of 14 | 14 of 14 (they key the old controls) | 80 of 80 (switches keyed) / 74 of 74 (not keyed) |
| switch values after | none exist | none | unchanged (not reset) |
| saved copy reopened: action present | yes | yes | yes |
| deform bones vs before, 3 frames, source unchanged | **0.0 mm / 0.0 deg** | **203.0 mm / 30.0 deg** (the new Copy Transforms wins, old keys ignored) | **9.1 mm / 0.0 deg** (first press only; later presses identical; rest-pose bone matrices unchanged; 203 constraint values are reset) |
| mesh frame 21 vs before | 0.0 mm | 208.7 mm | 15.7 mm |
| source bone 10 % longer: deform vs before | 45.7 mm / 2.2 deg | - | 51.6 mm / 2.6 deg |
| mesh frame 21 vs before, 10 % edit | 24.9 mm | - | 27.0 mm |
| weights | 0 of 138 vertices changed | 0 of 138 | 0 of 666 |
| bones moved at rest by the 10 % edit | 12 | - | 114 |
| operator time, 3 presses (ms, machine not idle) | 5.6, 5.3, 5.2 (including my cleanup) | 5.0 | 889, 946, 894 |

Switches set but not keyed (template): after the press the values are unchanged (0.5 and pole off stay), so no pose is lost; no return to defaults, unlike Rigify. The press does not need the switches keyed.

**Does Rebuild keep animation on this engine?** Template: **yes** (action, curves, switches survive; the pose shifts 9 mm on the first press because the press resets constraint values). Chains: **only if the user clears the old generated controls first, by hand**; the operator itself does not clean and a second run silently breaks the animation (the new controls win). Weights are never re-made: after the edit the mesh keeps the old shape (25 to 27 mm off at the posed frame), the user must re-weight.

## Add-on on and off

Comparison: same file, same pose set by the same script, evaluated deform bones (world matrices), one process with the add-on registered at start (`--addons`) and one without. Files `results/onoff_*_{off,on}.json`, comparison `results/onoff_compare.json`, `onoff_biped_groups.json`.

| file | rest | IK pose | FK pose |
|---|---|---|---|
| leg_single (4 deform) | 0.0 mm / 0.0 deg | 0.0 / 0.0 | 0.0 / 0.0 |
| hand_realistic (21) | 0.0 / 0.0 | - | 0.0 / 0.0 |
| quad_dog (30) | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |
| biped_light (188) | 0.44 / 1.84 (8 bones over 0.1 mm) | **254.6 / 81.8**, 173 bones over 0.1 mm | 72.9 / 81.8 on 115 bones (all face), one spine bone 23.6 mm / 15 deg; limbs, hands, feet 0.0 |

Biped, by part, IK pose, add-on on against off: arms 254.6 mm, hands 217.0, fingers 245.6, legs 229.2, feet 178.1, face (114 bones) 72.9 mm / 81.8 deg, spine 23.6 mm. Without the add-on the IK controls are inert, and the file stays in its stored FK state (influence of the IK copy 0, pole constraint off, stretch off). With it: IK copy 1.0, IK on, pole on, stretch on, and the follow, finger and face properties act.

**Exists only while the add-on is installed (template):** the property group (4 IK/FK floats for arms and legs, finger IK/FK and stretch, pole and stretch switches, follow enums for arms, legs, fingers, poles, eye and head sliders, mouth sliders); all 229 working drivers; the panels (`RGC_Panel_*`: viewport, collections, properties, picker, reset, generators, physics, proxy, constraints); operators `rgc.properties` (IK/FK snap types `ARMS_IKAFK_*`, `LEGS_IKAFK_*`, driver set), `rgc.animation` (copy, paste, bake relationship), `rgc.rstarmature`, `rgc.generatorsbones`, `rgc.add_armature`, `rgc.set_inverse`. **No text block in the file** (0 text blocks) and yet the rig does not work without the add-on: "no script in the file" is not "works without the add-on".

**Without the add-on, what still works on the template:** FK limbs, hands, feet, spine, neck, head (identical), the stored FK state, keys, save and reload. **What does not:** IK hands and feet, poles, stretch, follow/parent switches, finger IK, the face following the head and eyes.

Not verified: the add-on's IK/FK snap operator. I called `rgc.properties` type `LEGS_IKAFK_L` in background mode with a posed IK leg: it returned FINISHED and changed nothing (switch stayed 1.0, FK bones unchanged). Whether it works from the UI is not checked.

## Limb behaviour (the "does the limb behave" line)

Script `scripts/behave_probe.py`, results `results/behave_leg_single.json`, `results/behave_biped_light_addon_on.json`. Distances in mm in world space; knee is the shin head; plane = hip, ankle, pole.

| move of the foot control | leg_single knee off plane | template (add-on on) knee off plane | leg_single bone length ratio thigh/shin |
|---|---|---|---|
| rest | 0.0 | 2.1 | 1.0 |
| up 0.15 m | 0.0 | 21.9 | 0.963 / 0.962 (stretch while reachable) |
| sideways 0.10 m | 0.0 | 1.1 | 1.006 |
| yaw 30 deg | 0.0 | 2.1 | 1.0 |
| side roll 20 deg | 0.0 | 2.1 | 1.0 |
| pitch 25 deg about the ankle | 0.0 | 2.1 | 1.0 |
| 0.5 m beyond reach | 0.0 | 0.0 | 1.151 / 1.154 (ankle reaches the target within 0.2 mm) |
| pole 0.1 m sideways | 0.0 | 2.1 | 1.0 |

Toe tip at pitch 25 deg: 72 mm under the floor on both. leg_single has no foot roll; the template has a roll control (`rot_ik_leg_L`, five pivots). The template's 21.9 mm at foot up is the only knee-pole deviation found.

## Plain Blender

All four files with the add-on off, both variants (the harness saves a copy, reopens it in the plain daily build, compares deform matrices at frames 1, 6, 11): 0.0 mm, 0.0 deg, 0.0 relative scale; the action is present after reload. This compares one file with itself in the same generation and cannot separate engines (review F). The add-on-on template state was not opened in plain Blender (it would show the add-on-off result).

## Option 4: our placement and handling on top of this engine

What we would own on top of Rig Creator:

- **Fitting source bones to a mesh.** The template wants 177 `base_*` bones placed by hand (66 body, 111 face). The test file's row placed the body ones from landmarks by script; the face ones were **not fitted** (they follow the head). Chains have no fitting step; the user draws deform bones.
- **Rig description.** There is none in the engine: no machine-readable list of limbs, controls, switches. We would read it from names (`ik_arm_L.003`, `fk_leg_L.001`) and from the add-on's property group; the generators' names (`cont_ik_<first>.003`) are regular but undocumented. Hand and foot targets of the chains are unparented world-space controls.
- **Snapping.** The engine has IK/FK snap types in `rgc.properties` (not verified in a headless test) and relationship bake in `rgc.animation`; nothing for the chains (no switch exists). We would write snapping ourselves.
- **Parent switching.** Armature-constraint weights driven by enum properties; 21 of 250 drivers are dead in this file, and all of the hand and foot ones. We would own repairing or replacing them.
- **Rebuild that keeps animation.** The template's Reset Armature keeps it; the generators do not (they only add). A "rebuild" for chains would be ours: delete the generated set, regenerate, keep names.
- **The 4-level rule.** The template is 12 hops deep, the dog 5. Only the plain leg and hand pass.
- **Licence.** The add-on's files carry a GPL header (version 3 or later) in `__init__.py`; its manifest says `SPDX:GPL-2.0-or-later`. It is sold. I did not read any sale terms. The template armature ships as a `.blend` asset inside the add-on (`assets/Rig_Creator.blend`); its licence is not stated in the files I looked at. Not legal advice; the headers allow reading and reuse of the add-on code under the GPL, but I did not copy any.
- **Can a rig made by this engine be shipped in a user's file and opened by someone without the add-on?** Chains: yes, with no loss (0.0 mm difference, no drivers or properties). Human template: it opens and the FK rig works, but IK, stretch, pole, follow switches, finger IK and the face following the head are dead; the file keeps stored property values that nobody can use. To keep the template alive our own code would have to register the same property group.

## Not checked

- Timing of any kind (to be run from `TIMING_COMMANDS.txt`); five interleaved runs; the 200-bone reference drift is in each json but unused.
- The other 14 rows of this engine (biped_heavy, biped_tail, the four body files, leg_pair, leg_digitigrade, quad_horse, wing_bird, wing_dragon, foot, two heads). The template is said to be the same on all seven bodies; I ran one.
- Whether the add-on's IK/FK snap works from the UI (see above); the finger IK switches, the follow enums, the pole-follow enum in motion; the eye and mouth sliders.
- Enabling the add-on after the file is loaded: the group registers and drivers show valid, but I did not compare the evaluated pose in that order; all on-state numbers come from enabling at start.
- Rebuild on the other chain files and on the 10 % edit for a face base bone; rebuild by the user in the UI (undo, mode switches); weights quality; a re-weight after the edit.
- Viewport drawing cost (custom shapes: 420 on the template); background mode only.
- The 21 broken drivers: whether an older add-on version or a different template version names the bone correctly; I only know they are broken in this file and `rgc.properties` SET does not repair them.
- Face fitting and any facial motion.
- Hand IK on `hand_realistic`: the generator for fingers (`Fingers`) was not used in the row, so finger IK does not exist there; the Fingers generator itself was not tried.

## Files

- `ENGINE_TRIAL.md`, `TIMING_COMMANDS.txt`
- `configs/` (add-on off), `configs_on/` (biped, add-on registered)
- `results/rigcreator__<id>.json` (harness v2, add-on off, all sections with plain Blender), `results/rigcreator__biped_light__addon_on.json` (A, B, C, D, E; add-on on)
- `results/rebuild__rigcreator__leg_single.json`, `results/rebuild__rigcreator__biped_light.json`
- `results/onoff_<id>_{off,on}.json`, `onoff_compare.json`, `onoff_biped_groups.json`, `drivers_on_check.json`, `behave_*.json`, `contents_*.json`
- `scripts/`: `make_configs.py`, `harness.sh`, `run.sh`, `rebuild_rc.py`, `rebuild.sh`, `onoff_dump.py`, `onoff_cmp.py`, `onoff_bones.py`, `drv_on_check.py`, `behave_probe.py`, `contents.py`, `dump_bones.py`, `axes.py`, `summ.py` and small probes (`regen_probe.py`, `set_drivers_probe.py`, `snap_probe.py`, `sw_probe*.py`, `reset_probe.py`)
