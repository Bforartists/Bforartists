# Engine trial: `mixamo` (Mixamo Rig add-on 1.2.3, control rig on a plain skeleton)

Task #7168, one engine. Harness: `method/harness_v2.py` (sha256 `66dd189c...f87f`, checked, not edited).
Build: Bforartists 5.4.0 Alpha, hash daac4b00d943, background mode, `-t 1`, scripts not auto-executed, fresh user-resources folder per run.
Plain Blender: 5.4.0 Alpha daily, hash 4fbd8b2332fd. No timing from my runs is reported (`TIMING_COMMANDS.txt` has the lines).

## 0. Summary

What the engine is. The add-on takes a plain skeleton with Mixamo bone names (`mixamorig:Hips` ...) and adds a control layer to the **same
armature**: the original bones stay as the deform layer (collection `DEF`, hidden, weights untouched), each deform bone gets Copy
constraints that follow a control or mechanism bone (collections `CTRL` visible, `MCH` hidden). That is the "control rig added on top of an
existing plain skeleton" model. Humans only (one fixed biped template: spine, neck, head, shoulders, arms, legs with foot roll, toes,
fingers copied 1:1). No face, twist, bendy bones, stretch, tweak controls, parent switches.

Numbers (all measured here, files in `results/`):

| | leg (isolated from biped_light) | biped_light | biped_heavy |
|---|---|---|---|
| bones / deform / control / mechanism | 29 / 6 / 12 / 11 | 98 / 25 / 38 / 35 | 168 / 65 / 68 / 35 |
| constraints | 26 | 84 | 114 |
| drivers (verdict) | 32 works without scripts | 100 works without scripts | 100 works without scripts |
| hops, parents free (max / median) | **5** / 4.5 | **5** / 3 | **5** / 4 |
| deform bones over 4 hops | 3 of 6 | 6 of 25 | 6 of 65 |
| Blender depsgraph serial constraint/IK/driver ops (max / median) | 13 / 11.5 | 13 / 7 | 13 / 10 |
| text blocks / script in file | 0 | 0 | 0 |

- **Depth: 5 hops on the foot, one over the target of 4.** The fifth hop is a Child Of constraint from the foot control to `Ctrl_Master`
  that a plain parent link would replace (4 hops, nothing lost). 4 hops is the engine's real minimum for the foot with its roll mechanism.
- **Drivers:** 100 of 100 are simple expressions (`var`, `1-var`, one variable each) and work with scripts off. Only 16 do work
  (constraint influence for the IK/FK switch); 84 only scale the control shapes (show the active mode's controls). With the 84 removed
  the hop maximum stays 5 and the depsgraph serial steps fall from 13 to 10.
- **Without the add-on the rig evaluates the same** (deform bones 0.0 mm / 0.0 deg add-on on vs off, 6 posed states, keyed pose) and in plain Blender
  (0.0 / 0.0 / 0.0 on all three files, IK and FK keyed). **What exists only with the add-on:** the IK/FK auto-snap on a slider change
  (without it switching IK to FK in a pose pops the limbs by 197 mm / 41 deg; with it 0.004 mm), the snap and bake operators, the panels.
- **Rebuild does not keep animation as a button.** Create Control Rig refuses to run on a rig that already has controls (poll false).
  There is no "remove controls" operator; "Zero Out Rig" deletes the action assignment **and all 100 drivers**. After I stripped the
  rig to the skeleton by script and pressed Create Control Rig again: object and bone names the same, weights unchanged (0 vertex-weight entries
  changed), but the action is **unassigned, 0 users, gone after save and reload**, all switches back to IK. Re-assigning the action brings
  the pose back to 0.008 mm if the switches were keyed, **829 mm / 91 deg off if they were only set** (FK pose replayed in IK).
- **The add-on's own animation route (Apply Animation) works for IK-only animation, with a manual bake first.** Animation baked on the
  deform bones, rig stripped, Create Control Rig with Apply Animation: IK animation reproduced to 0.055 mm / 0.0 deg at 3 frames;
  with the left thigh 10 % longer the left leg follows the edit (42.5 mm) and the foot target lands 42 mm from the old position
  (consistent with the edit). FK animation becomes IK (81 mm / 20 deg on the forearms at the FK frame); switch keys are not recreated.
  No operator of the add-on bakes the controls down to the deform bones; Blender's `nla.bake` was cancelled in background mode, so the bake was done by a script.
- **Option 4 verdict in one line:** this model is cheap (one operator, ~50 ms here, 25 to 98 bones) and keeps the deform skeleton, weights
  and export names clean, but it is a fixed human template, it is one-way (no rebuild, no remove), the snapping lives in add-on Python
  (handler and operators), and it cannot do legs-only, quadrupeds or wings. Details in section 8.

Deviation from the test instructions: the add-on version 1.2.3 is not one of the zips in `<add-on library>/Rigging` (those are 1.11.11, 1.10.18, 1.1.2, 1.0.0). 1.2.3 exists
as an installed Bforartists 5.4 extension (`Mixamo Rig`, id `mixamo_rig`, GPL-3.0-or-later). I copied it into `addon/mixamo_rig_1.2.3` and installed that copy into my private resources
(`addon/res/extensions/user_default/mixamo_rig`). That is the version the test file's notes name.

## 1. How the files were set up

- Files: only `mixamo__biped_light` and `mixamo__biped_heavy` used (there is no leg, hand or dog file for this engine). The heavy file has fingers and clothing (5 meshes).
- **Leg isolation** (`scripts/isolate_leg.py`): the left leg of `mixamo__biped_light`. Method: take the 5 left-leg deform bones (UpLeg, Leg, Foot, ToeBase,
  Toe_End); follow every dependency transitively (parent, constraint target and pole target, IK chain bones, bone read by a driver variable); keep exactly that set;
  delete all other bones, delete drivers on removed bones, keep the mesh vertices whose strongest weight is a left-leg bone, drop unused widgets.
  Result 29 bones: 5 leg deform, 1 shared deform (`Hips`, parent of the thigh), 9 leg controls, 10 leg mechanism bones, plus the shared chain
  `Ctrl_Master`, `Ctrl_Hips`, `Ctrl_Hips_Free`, `Hips_Free_Helper` (the hip chain every leg depends on). Leg-only part: 24 bones, 25 constraints, 32 drivers.
  **Check:** the six deform bones of the isolated file equal the original rig at 0.0 mm in 5 poses (rest, IK foot up with pole, IK foot pitch with toe, FK thigh/shin/foot, hips) (`results/posedump_*.json`).
  The isolated leg is the file `mixamo__leg_isolated.blend` (76 kB).
- **Configs** (`configs/`, written by `scripts/gen_config.py`): every control is given as a world-space motion and turned into the control's own local axis, with sign, from the bone
  axes, so the body motion matches the other engines: leg IK: foot control up 0.15 m, pitch 25 deg, pole 0.1 m outward, toe 30 deg; leg FK: thigh 30, shin 40, foot 20, toe 30 deg.
  Biped adds hips 0.05 m, pelvis 15 deg about the vertical, chest 15, neck 20, head 20, shoulders 15, hand IK 0.1 m up and 0.1 m toward the shoulder (inside reach), hand pitch 25,
  arm pole 0.1 m, per-limb FK. Right foot IK up 0.1 m, no pitch (as in the other configs).
  Switch: `pose.bones["Ctrl_Foot_IK_<S>"]["ik_fk_switch"]` and `["Ctrl_Hand_IK_<S>"][...]`, 0 = IK (default), 1 = FK. Not covered because the rig has no such control: heel and spin controls (foot roll is one cursor bone).
  The first arm-pole config moved the pole inside the bend plane (no effect, caught by `controls_without_effect`); fixed to move it perpendicular.
- Checks after each run: `controls_without_effect` empty (all 3 files, both variants), `controls_locked_in_ui` empty, mesh check above 0, IK targets inside reach (hand and foot targets chosen inside reach).
  The leg pole moves the knee only 2.7 mm and the arm pole 4.6 mm: the rest legs and arms are almost straight (bend 5.5 and 6.3 deg), so the pole has little to do here.

## 2. Content list (what each file contains)

| | leg (isolated) | biped_light | biped_heavy |
|---|---|---|---|
| face | none | none | none |
| fingers | none | none | 40 deform bones (5 fingers x 4 per hand), 30 finger controls, copied 1:1, no IK/FK |
| toes | ToeBase + Toe_End deform, FK toe, IK toe | both feet | both feet |
| twist bones | none | none | none |
| bendy segments | 0 | 0 | 0 |
| stretch | none (IK stretch off, no stretch property) | none | none |
| foot roll | yes: 4 pivot bones with Transformation + Limit Rotation, one roll cursor bone | 2 feet | 2 feet |
| parent switches | none (foot and pole are Child Of the master only) | none | none |
| tweak layers | none | none | none |
| IK/FK | 1 switch | 4 switches | 4 switches |
| IK constraints (chain 2, no stretch) | 1 | 4 | 4 |
| widgets (custom shape objects) | 10 | 23 | 24 |
| bone collections | DEF hidden, CTRL visible, MCH hidden | same | same |
| bound meshes | 1, 134 vertices, Armature + Subsurf (viewport off), Preserve Volume off | 1, 666 vertices, same | 5, Armature + Subsurf or Solidify, 4,466 + clothing |
| bones by purpose | 6 deform / 12 control / 11 mechanism | 25 / 38 / 35 | 65 / 68 / 35 |
| constraints by purpose | deform 11, mechanism 13, control 2 | 40 / 34 / 10 | 70 / 34 / 10 |
| constraint types | Copy Transforms 7, Transformation 4, Limit Rotation 4, Copy Scale 3, Copy Rotation 2, Child Of 2, IK, Copy Location, Track To, Locked Track | Copy Transforms 30, Copy Rotation 10, Child Of 8, Transformation 8, Limit Rotation 8, Copy Scale 6, IK 4, Copy Location 4, Track To 4, Locked Track 2 | Copy Transforms 60, otherwise as biped_light |
| drivers by purpose | 5 constraint influence (switch), 27 control-shape scale | 16 / 84 | 16 / 84 |
| transform locks on controls | 6 controls | 16 | 16 |
| file size | 76 kB | 123 kB | 388 kB |

Mechanism of the limb: each deform arm/leg bone has two Copy Transforms (or Copy Rotation) constraints, one to the IK mechanism bone at influence 1 and one to the FK control with influence
driven by `ik_fk_switch`. The 5 influence drivers on the leg are the real switch; the 27 shape-scale drivers hide the inactive mode's control shapes (cosmetic).

## 3. Per-file results

Section A (size), B (depth, all views), D (drivers), E/F (save, reload, plain Blender) from the harness; C (cost) was run but timings are not reported.
Tables of the unreported rows are in `results/mixamo__<id>.json`.

| | leg | biped_light | biped_heavy |
|---|---|---|---|
| bones | 29 | 98 | 168 |
| deform bones | 6 | 25 | 65 |
| constraints | 26 | 84 | 114 |
| drivers total | 32 | 100 | 100 |
| driver verdicts | works_without_scripts 32 | 100 | 100 |
| `needs_python` / `broken_*` | 0 / 0 | 0 / 0 | 0 / 0 |
| custom properties | 1 (`ik_fk_switch`) | 4 | 4 |
| hops parents free: max (median) | 5 (4.5) | 5 (3) | 5 (4) |
| hops histogram | 1:1, 4:2, 5:3 | 1:9, 3:6, 4:4, 5:6 | 1:9, 3:6, 4:44, 5:6 |
| deform bones over 4 hops | 3 of 6 | 6 of 25 | 6 of 65 |
| depsgraph serial constraint/IK/driver ops: max (median) | 13 (11.5) | 13 (7) | 13 (10) |
| depsgraph bone-evaluation ops (adds parent steps): max (median) | 24 (20) | 24 (17) | 26 (23) |
| evaluation order in bones (edges, all edges) | 13 | 13 | 16 |
| depsgraph operations in the rig | 223 | 684 | 1064 |
| dependency cycles | none | none | none |
| `controls_without_effect` (IK, FK) | none, none | none, none | none, none |
| save and reload, deform matrices | 0.0 mm, 0.0 deg | 0.0, 0.0 | 0.0, 0.0 |
| plain Blender 5.4 daily, deform matrices | 0.0, 0.0, 0.0 | 0.0 | 0.0 |
| mesh check (vertex move frame 1 to 21) | 237 mm IK / 882 mm FK | above 0 | above 0 |
| file pose differs from rest (`bones_with_non_rest_pose`) | 0 | 0 | 0 |

Depth on the biped: the 6 deform bones over 4 hops are `Foot`, `ToeBase`, `Toe_End` on each side (5 hops, IK mode path). The other deform bones are at 1 to 4 hops (histogram above; in the heavy file 44 are at 4 hops, the finger and
hand chain). With the control-shape drivers removed the maximum stays 5 (the fifth hop is then the Child Of) and the serial steps drop to 10
(`results/B_*_noshape.json`).

## 4. Depth chain, deepest deform bone on the leg (`mixamorig:LeftFoot`, 5 hops)

Annotated with `scripts/chain_annot.py` (`results/leg_chain.json`). A hop counts a constraint, an IK chain or a driver; parent links are free.

| # | from | link | to | what it is for |
|---|---|---|---|---|
| 1 | `mixamorig:LeftFoot` (deform) | Copy Transforms `IK_follow`, world, influence 1 | `Foot_IK_Left` | the deform foot takes the IK foot's pose. A second Copy Transforms `FK_follow` (influence = switch driver) on the same bone takes the FK foot over when the switch is 1. |
| 2 | `Foot_IK_Left` | Copy Location | `Leg_IK_Left` | places the IK foot at the end of the solved shin (Track To, Locked Track and Copy Scale on the same bone orient it to the foot target) |
| 3 | `Leg_IK_Left` -parent-> `UpLeg_IK_Left` | IK constraint (chain 2, 500 iterations, no stretch, pole `Ctrl_LegPole_IK_Left`) -ik chain-> | `Foot_IK_target_Left` | the leg solve; the chain bones depend on the target |
| (free) | `Foot_IK_target_Left` | parent x5 | `Ctrl_Foot_01_Left`, `ToeEnd_Left`, `FootHeelMid_Left`, `FootHeelIn_Left`, `FootHeelOut_Left` | the target hangs under the foot-roll pivots |
| 4 | `FootHeelOut_Left` | Transformation, local, location to rotation (+ Limit Rotation) | `Ctrl_FootRoll_Cursor_Left` | foot roll: sliding the cursor rocks the heel, ball and toe pivots one after the other |
| (free) | `Ctrl_FootRoll_Cursor_Left` | parent | `Ctrl_Foot_IK_Left` | the cursor is a child of the foot control |
| 5 | `Ctrl_Foot_IK_Left` | Child Of | `Ctrl_Master` | foot control in world space of the master (not carried by hips) |

If the shape-scale drivers are counted, hop 5 is replaced by a driver property read on `Ctrl_Foot_IK_Left` (same depth).

What a light recipe could drop, and what is lost with each:
1. Hop 1: only if the deform bones are the limb bones themselves (one chain for IK and FK, switch by constraint influence). Loses the clean separate deform skeleton (export names, weights independent of the rig) and the explicit FK/IK blend layer.
2. Hop 2: let the IK reach the ankle directly with rotation on. Loses the foot orientation being independent of the leg solve; with rotation on the knee leaves the pole plane when the foot is turned (measured on the own recipe in the review: 105-161 mm).
3. Hop 3: cannot be dropped, it is the IK.
4. Hop 4: rotate the roll pivots directly instead of reading a cursor. Loses the one-slider heel-ball-toe sequence.
5. Hop 5: **can go at no cost**, make `Ctrl_Foot_IK` a plain child of `Ctrl_Master`. Loses nothing in this rig (there is only the one space; a future space switch would need the constraint back).
So 5 to 4 is free; 4 to 3 costs the roll cursor.

## 5. Rebuild

What "rebuild" means for this engine. There is no regenerate. `mr.make_rig` ("Create Control Rig") has the poll `"mr_control_rig" not in armature data`, so on a finished rig it is not available
(`poll()` returns False, recorded in `results/rb_ops.json`). The add-on has no "remove controls" operator. So the only way to run it again is on a skeleton that has no control layer:
I emulated that with `strip_control_rig` in `scripts/mxlib.py` (delete the non-deform bones, all constraints, all drivers, the `mr_control_rig` flag, the widget objects, the collections) and checked the stripped
skeleton keeps the 25 deform bones at their positions. Everything below ran on `mixamo__biped_light` with the add-on registered (private resources), through the real operator
`bpy.ops.mr.make_rig(bake_anim=False, ik_arms=True, ik_legs=True)`.

Operators of the finished rig (`results/rb_ops.json`):

| operator | result |
|---|---|
| Create Control Rig (`mr.make_rig`) | not available (poll False) |
| Reconnect Rig (`mr.reconnect_rig`) | runs, action stays assigned. **Pose-sensitive:** pressed at the rest pose it changes nothing (0.0 mm); pressed in a posed frame it changes the IK limbs by up to 21 mm / 12 deg (frame 11) and 43 mm / 24 deg (frame 21) (`results/reconnect_probe4.json`; cause not examined, probably the pole angles and Child Of inverses are recomputed from the current pose). Added 6 widget objects in one press (23 to 29). |
| Fix FK Foot Setup, Update Control Rig | run, no further change |
| Zero Out Rig (`mr.zero_out`) | **animation data cleared: action unassigned and all 100 drivers deleted** (IK/FK switch stops working) |

Protocol result (`results/rb_*.json`). "Keyed" = switches keyed IK to FK together with the controls; "set" = switches set to FK and not keyed.

| step | keyed, same proportions | set only, same proportions |
|---|---|---|
| same object | yes | yes |
| bone names, head/tail of all 98 bones vs original | identical, 0.0 mm | identical, 0.0 mm |
| vertex weights (names, values) | 0 entries changed | 0 changed |
| rest mesh vs original rest | 0.0 mm | 0.03 mm |
| action assigned right after the press | **no** (animation data is empty) | **no** |
| action users after the press / fake user | 0 / no | 0 / no |
| action in the file after save and reload | **no, lost** | **no, lost** |
| F-curves that still resolve after re-assigning | 106 of 106 | 102 of 102 |
| switch values after the press | all 0 (IK default) | all 0 |
| deform error after re-assigning, 3 frames | 0.008 mm, 0.0 deg | **829 mm, 91 deg** |
| Create Control Rig time, 3 presses (rough, other programs running) | 54.1, 51.1, 53.8 ms | |
| widget objects after the press | 31 (original build 23; objects 33 vs 25) | |

Left upper leg (`mixamorig:LeftUpLeg`) lengthened by 10 % (42.5 mm; its children moved with it), then Create Control Rig:

| | keyed | set only |
|---|---|---|
| bones/names | all kept; control bones follow the new proportions (largest head/tail change 84.7 mm: the foot controls) | same |
| weights | unchanged by name | unchanged |
| mesh at rest | does not follow the skeleton edit (moves 0.001 mm) while the leg joints moved 42.5 mm | same |
| posed mesh vs before the edit, frame 11 / 21 | 14.6 mm / 42.5 mm | not measured |
| deform bones, 3 frames, after re-assigning | up to 43.7 mm / 1.3 deg (the leg is longer; this is the edit itself) | 839 mm / 91 deg |
| action | unassigned, lost on save | same |

So the weights and the bound mesh are not touched by the add-on; after a proportion change the mesh keeps its old shape around the new joints until it is re-weighted or re-fitted (same finding as Rigify).

**The add-on's route that keeps animation (Apply Animation, `bake_anim=True`).** It expects the animation on the deform skeleton (Mixamo's case), copies the skeleton, builds the controls and
retargets by constraints and a bake. No operator of the add-on produces that animation from the controls, so I baked the evaluated pose of the 25 deform bones frame by frame with a script
(equivalent to Bake Action; `nla.bake` returned CANCELLED in background mode), stripped, pressed Create Control Rig with Apply Animation (140-155 ms rough):

| animation | proportions | deform bones vs original, 3 frames |
|---|---|---|
| IK only (`bakeik_same`) | same | 0.055 mm, 0.0 deg |
| IK only (`bakeik_edit`) | left thigh +10 % | 42.5 mm (the edit); left foot at frame 21 lands (2, -20, -37) mm from where it was, right foot and hips 0.0 mm |
| IK to FK keyed (`bake_same`) | same | frames 1 and 11 within 0.04 mm; frame 21 (FK) forearms **81 mm / 20 deg** off: the FK motion is reproduced as IK targets |

What survives: IK animation on the deform pose, the weights, the names. What does not: the switch keys (no switch curve in the new action), FK animation as FK, the old action (0 users, named
`... Action`; the new one is called `Action`), 2 extra `FK_Rot_follow` constraints on `Toe02_*` left over (86 constraints instead of 84), a stray curve on the deform `Hips` rotation.

Answer: **Rebuild does not keep animation on this engine.** The generic button does not exist; the manual strip-and-rebuild detaches the action, resets the switches and loses the file's
copy of the animation on save. Animation is only recovered by re-assigning (exact if the switches were keyed) or by going through the deform skeleton (exact for IK-only animation).

## 6. Add-on on and off

Same file (`mixamo__biped_light`), same poses, add-on registered vs not (`results/addon_on.json`, `addon_off.json`, `addon_onoff_compare.json`):

| state | deform bones on vs off |
|---|---|
| rest, IK full motion, FK full motion, arms FK with legs IK, switches at 0.5, keyed IK-to-FK action | all 0.0 mm and 0.0 deg |

So the rig evaluates by itself; the 100 drivers (variable `var` or `1-var`) are valid and the constraints do the rest. The add-on registers 10 operators, 12 pose operators, a sidebar panel, a
`depsgraph_update_post` handler and a `load_post` handler.

Only while the add-on is installed:
- **IK/FK auto-snap.** In Pose Mode, a change of `ik_fk_switch` makes the handler `auto_snap_ik_fk_slider_handler` write the other mode's controls to match, so the limb does not jump.
  Measured: IK pose, switch to 0.3 and to 1.0: with the add-on 0.004 mm / 0.0 deg; without it 59 mm / 12 deg and **197 mm / 41 deg**. With it, the FK controls end up with values (thigh 0.47 rad, shin -0.89 rad
  on one axis); without it they stay at 0. (`results/switch_snap_*.json`. The handler only acts in Pose Mode on the active rig.)
- Snap operators: `pose.mr_switch_snap`, `..._no_key`, `..._anim`, arm and leg IK-to-FK and FK-to-IK, and their bake-over-range versions (`pose.mr_bake_*`); I did not run the bake operators.
- The panel with the IK-FK slider and snap buttons (the slider value itself is an ordinary bone property, reachable in the Bone tab).
- Create Control Rig, Reconnect, Zero Out, Apply Animation, control-shape editing.

"No text block in the file" is true (0 text blocks) and the file works without the add-on; the **handler and the snapping are the part that does not**.

## 7. Plain Blender

Harness section F with the 5.4 daily build on the three keyed files (IK and FK variants, frames 1, 6, 11): deform-bone world matrices 0.0 mm, 0.0 deg, 0.0 scale
against the session that saved them. Same Blender generation, so it only shows no gross loss. The add-on is not installed there; the rig works because it uses only constraints and simple drivers.

## 8. Option 4: placement and handling on top of an existing engine

**What this model gives.** The skeleton stays the deform layer: the same bones, names (Mixamo's), weights, export and animation retarget partners. The control layer is added as extra bones and
constraints (98 bones from 25, 84 constraints, 100 simple drivers) by one operator in about 50 ms (rough). The file carries no script and works elsewhere. The mesh weights are never touched.
Per-limb IK/FK with foot roll is included.

**What it costs.**
- Fixed template: one biped with the Mixamo name set. The add-on looks the skeleton up by fixed names in `definitions/naming.py`. No leg-only, hand, quadruped, wing or head file can be built (none exists for this engine).
- One-way: no regenerate, no remove, and Create Control Rig also clears the animation data of the rig. Rebuild after a proportion change = my strip script + Create Control Rig + re-assign, or the deform-skeleton route.
- Fitting is ours: the add-on only needs a skeleton. For the test file's row, bone rolls had to be set (other rolls turned the IK limbs by 90/180 deg) and elbow and knee moved 2-19 mm sideways
  so that the IK's rest solution equals the skeleton's rest (`make_mx_fitted` in the setup script). A straight limb has no bend direction for the IK.
- Pose-sensitive operator (Reconnect) and growing widget objects (each build/reconnect appends the custom shapes again: 23 to 31 to 29 depending on the path).
- Fingers are copied 1:1 without IK/FK; no face, twist, stretch, parent switches, tweak controls.

**What we would have to own on top of it:**
1. **Fitting source bones to a mesh:** landmarks to the `mixamorig:` skeleton with correct rolls and IK-rest bends. Nothing in the add-on does this (Mixamo's web rigger does; not available offline).
2. **Rig description:** the add-on hard-codes the template; a description (which bones are controls, IK ends, poles, switches) would be ours, and the add-on's names (`Ctrl_Hand_IK_Left`, `ik_fk_switch`) would be the mapping target.
3. **Snapping:** IK/FK snap exists only as add-on Python (handler and operators). We would write it natively; the harness shows what is needed (write the other mode's controls from the evaluated pose without a pop).
4. **Parent switching:** none exists.
5. **Rebuild that keeps animation:** the missing piece. Needs: keep the action and re-assign after the press; key or restore the switches; or bake to the skeleton and retarget (which keeps IK animation exactly and FK only as IK). None of this exists as an operator.
6. **Removing the control layer:** also not in the add-on (my strip script is a sketch).

**Licence.** The manifest declares `SPDX:GPL-3.0-or-later`; copyright "2024 Adobe, Tyler Walker; 2021 Adobe"; the file headers are GPL. Code can be forked into a GPL project such as ours with the
copyright notices kept. The widget meshes come from `lib/cs.blend` shipped in the add-on (assumed GPL with the add-on; the file carries no separate licence). The name "Mixamo" and `mixamorig:` are
Adobe's service names: the bone naming is only a convention to match animation from that service. This is not legal advice.

**Could a rig made by this engine ship in a user's file and open for someone without the add-on?** Yes for evaluation and keyed animation: 0.0 mm difference add-on on/off and in plain Blender;
no text block. What that person would lack: the auto-snap on the IK/FK slider, snap/bake buttons, the panel, and any rebuild.

## 9. Not checked

- Timing of any kind (see `TIMING_COMMANDS.txt`); the viewport draw cost (no window).
- The snap and bake operators `pose.mr_bake_*` and `mr_switch_snap*` (read only; only the auto-snap handler was measured).
- Rebuild on `biped_heavy` or a body file; the FK-only option of Create Control Rig (`ik_arms=False`); a real FBX animation through Apply Animation.
- Weights quality (weights are automatic, not cleaned; only "unchanged by the add-on" was checked) and the quality of the deformation in large poses.
- Mixamo's own skinned skeleton (the skeletons here are built locally with Mixamo's bone names).
- Why Reconnect Rig changes the IK limbs when pressed in a posed frame (only the effect is measured).
- Whether the 2 leftover `FK_Rot_follow` constraints and the stray `Hips` curve after Apply Animation change anything beyond what was measured.
- Finger behaviour (copied 1:1, only counted); the hand pitch control has no measurable translation effect (it rotates one deform bone).

## 10. Files (all in `<work>/engines/mixamo/`)

- `ENGINE_TRIAL.md` (this file), `TIMING_COMMANDS.txt`, `run.sh`, `mixamo__leg_isolated.blend`
- `configs/` three harness configs; `results/` harness results (`mixamo__leg_isolated.json`, `mixamo__biped_light.json`, `mixamo__biped_heavy.json`, `B_*_noshape.json`), content counts (`content_*.json`),
  chain (`leg_chain*.json`), isolation (`isolate_leg.json`, `posedump_*.json`), rebuild (`rb_*.json`, `bake*.json`, `time3.json`, `reconnect_probe*.json`), add-on on/off (`addon_*.json`, `switch_snap_*.json`)
- `scripts/`: `isolate_leg.py`, `gen_config.py`, `mxlib.py`, `rebuild_probe.py`, `reconnect_probe*.py`, `addon_onoff.py`, `switch_snap_test.py`, `chain_annot.py`, `content_count.py`, `strip_shape_drivers.py`, `pose_dump.py`, others
- `addon/mixamo_rig_1.2.3/` copy of the add-on, `addon/res/` private resources with the add-on installed
