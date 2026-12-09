# Review of the engine trial: `mixamo` (Mixamo Rig add-on 1.2.3)

Reviewed: `engines/mixamo/ENGINE_TRIAL.md`, its configs, results and scripts. Everything below was rerun with my own
scripts in `review/scripts/` (results in `review/out/`). The harness and the tester's files were not changed.
Build: Bforartists 5.4.0 Alpha, hash daac4b00d943, background mode, `-t 1`, scripts not auto-executed. Plain Blender:
5.4.0 Alpha daily 4fbd8b2332fd. The add-on is the tester's copy of 1.2.3 (byte-identical to the extension installed
on this machine), installed into my own private resources folder `review/res_on`. No timings are reported except
rough operator times.

## Verdict

**Holds**

- Size, content and driver split: 98 bones / 84 constraints / 100 drivers on `biped_light`, 168 / 114 / 100 on
  `biped_heavy`; 16 drivers switch constraint influence, 84 only scale control shapes. All 100 are one-variable
  expressions (`var` 58, `1-var` 42).
- Depth, recomputed with my own code: **5 hops max** on the leg and on both bipeds (leg median 4.5, biped_light 3,
  biped_heavy 4). Histograms match the tester's. Blender's depsgraph count: 13 serial steps.
- **Rebuild through the engine's own buttons does not keep animation.** Create Control Rig cannot run on a finished
  rig (poll is false). There is no remove or regenerate operator. Zero Out deletes all 100 drivers and unassigns the
  action. Reconnect Rig changes the pose when pressed on a posed frame.
- With and without the add-on the rig evaluates the same: 0.0 mm and 0.0 deg, in Object Mode and in Pose Mode
  playback over the keyed IK-to-FK switch. Plain Blender gives the same 0.0. The file holds no text block.
- Without the add-on, flipping IK to FK on a posed rig moves the limbs by 197.13 mm. With the add-on's auto-snap
  handler the move is 0.0038 mm.

**Changes**

1. **A wrapper of ours can make the rebuild keep animation**, for all three test cases (a proportion change, a
   renamed source bone, an added bone). After a save and reload the error is 0.0002 to 0.008 mm and the action is
   still in the file. Re-assigning the action is not enough on its own: the rebuild also resets the switch values
   and the controls' rotation modes. With only the action re-assigned the error is 194 mm, or 829 mm if the
   switches were not keyed (section 1).
2. **The engine can build legs-only and single-leg rigs.** The trial says it cannot. Given a 6-bone skeleton (hips
   and one leg), the engine's own operator builds a 31-bone leg (section 3). The trial's cut leg is fair for depth
   and drivers. It is 2 bones and 2 constraints light: the cut drops 5 helper bones of the leg and keeps 3 hip
   bones that a single leg does not need.
3. **"5 to 4 hops is free" needs a second change.** Replacing the Child Of constraint by a parent link alone leaves
   the maximum at 5, because a shape-scale driver then becomes the fifth hop. Doing that **and** removing the 84
   shape drivers gives 4 hops (median 2) and 9 depsgraph steps. One more edit gives **3 hops**: the IK foot becomes
   a child of the shin with rotation not inherited, instead of using Copy Location. The behaviour stays within
   0.075 mm. None of this can be chosen through the engine's options, and every press of Create or Reconnect puts
   the constraints back.
4. **IK/FK snapping needs no add-on code.** A generic method gives the same result as the add-on. It copies the
   visual pose onto the other chain's controls, using only the rig's own constraints and rest offsets, then flips
   the switch. IK to FK: 0.0038 mm. FK to IK: 0.057 mm, against 0.062 mm for the add-on handler.
5. **The 81 mm / 20 deg FK-to-IK error comes from the biped FK config.** The trial blames the add-on's animation
   route. In fact the config's forearm turn bends both elbows backwards, 18.7 deg to the wrong side, which this IK
   cannot reproduce. With the elbows bent the natural way, the add-on's own FK-to-IK snap reaches 0.062 mm.
6. **Configs:** the leg configs produce the test instructions' motion. The FK leg matches the Rigify leg config exactly. The
   biped arm motions do not match Rigify's config (FK elbows bent backwards, IK hands moved differently), so the
   biped rows compare different arm poses.
7. **Smaller corrections:**
   - The leg pole is Child Of the foot control, not of the master. The arm pole is Child Of `Ctrl_Hips`.
   - Zero Out also freezes the IK/FK blend at its last evaluated value, because the switch drivers are gone.
   - Without toe bones the add-on builds no leg controls at all. With a source bone renamed it skips that limb. In
     both cases it reports success.
   - Licence: only `__init__.py` has a header, and it says GPL-2.0-or-later. The manifest says GPL-3.0-or-later.
     No licence file is shipped.

**Unproven / not checked:** see the end of section 8.

## 1. Rebuild (task check 1)

### The engine's own operators (`out/rb_ops.json`, `out/rc_diag_f*.json`)

| operator | result |
|---|---|
| Create Control Rig (`mr.make_rig`) on the finished rig | poll **False** (it requires that the armature has no `mr_control_rig` key) |
| any remove / regenerate / strip operator | **none**. Registered: `mr.` apply_shape, bake_anim, edit_custom_shape, export_gltf, fix_fk_foot_setup, import_anim_to_rig, make_rig, reconnect_rig, update, zero_out, plus 12 `pose.mr_*` snap/bake operators |
| Zero Out (`mr.zero_out`) | calls `animation_data_clear()`. Drivers 100 → **0**, action unassigned (0 users). The IK/FK blend freezes: with the switch set back to 0, `FK_follow` influence stays 1.0 |
| Reconnect Rig, pressed at frame 1 / 11 / 21 of an IK action (`reconnect_diag.py`) | deform change 0.0 / **29.8 / 59.7 mm** (11.9 / 23.9 deg). The tester measured 21 / 43 mm with another action. **Cause** (read in `_build_constraints_for_rig`, confirmed by test): the leg IK `pole_angle` is recomputed from the posed bones (90.0 → 66.3 deg), and the 4 pole Child Of constraints are re-created, so their inverse matrices are taken at the posed frame (shifts of 25-156 mm). Putting the old pole angles and inverses back brings the change to 0.004 mm. Each press also adds 6 widget objects (23 → 29) and renames a constraint on `Toe02_*` |
| Create Control Rig on a skeleton | runs `_zero_out` first, so the armature's animation data is cleared every time |

Answer as a user would press: **no**.

### The wrapper (`scripts/rebuild.py`, `out/wrap_<case>_<keyed|set>_<level>.json`)

Steps:

1. Capture the action and its slot, the custom properties and the rotation mode of every engine bone (collections
   `CTRL` and `MCH`).
2. Strip: delete the engine bones and the constraints and drivers that use them, the `mr_control_rig` key, the
   `CTRL` and `MCH` collections, and the widget objects. Bones the user added are kept.
3. Make the edit.
4. Rename user-renamed source bones back to the Mixamo name.
5. Press `mr.make_rig` (the real operator).
6. Rename the bones back to the user's names. Blender carries constraint, driver and vertex-group names along.
7. Re-assign the action and slot.
8. Restore the switch values.
9. Restore the rotation modes.

Test action: the IK and FK configs keyed at frames 1, 11 and 21. The switches are either keyed (0, 0, 1) or only set
to 1. One control (`Ctrl_Spine1`) was set by the "user" to quaternion rotation and keyed that way. Keying is done in
Object Mode so that the add-on's handler does not act. Errors are the largest deform-bone difference at frames 1, 11
and 21 against the rig before the rebuild, measured after a save and reload.

| case | button only (strip + press) | + action re-assigned | + switch values | + rotation modes (full wrapper) |
|---|---|---|---|---|
| same proportions, switches keyed | action gone after save, 891 mm | 194 mm / 20 deg (rotation mode of `Ctrl_Spine1` reset to XYZ, so its quaternion keys are ignored) | 194 mm | **0.008 mm** |
| same proportions, switches set | gone, 891 mm | 829 mm / 92 deg | 194 mm | **0.0002 mm** |
| left thigh +10 % (42.5 mm) | gone | not run | not run | outside the leg **0.012 mm** (keyed) / 0.0005 (set). Left leg moves 42.5 mm with the edit; joint rotations 0.0 deg, except 1.34 deg at the IK frame (the longer leg solves to a slightly different knee angle) |
| source bone renamed (`mixamorig:LeftUpLeg` → `thigh_L`) | **silent partial build**: 74 bones, 56 constraints, 68 drivers; the left leg gets no controls; the operator reports FINISHED | not run | not run | **0.008 / 0.0002 mm**, 98 bones; constraints, drivers and vertex group follow the name back |
| bones added (deform `Tail01` under Hips; non-deform `PropHand_L` under the hand; both keyed) | added bones kept, untouched by the add-on; animation gone | not run | not run | **0.008 / 0.0002 mm**, added bones 0.004 mm |

In every case:
- the object is the same;
- vertex weights are unchanged (0 entries changed);
- a dump of per-bone settings (rotation mode, locks, custom properties, custom shape, collections, parent,
  constraint list) shows no difference after the full wrapper;
- the press takes 41-45 ms and the whole wrapper 45-49 ms (rough).

What the wrapper cannot restore or did not test:
- Edits a user makes inside the engine's bones other than rotation mode and custom properties: constraint tweaks,
  edited control shapes, bone colours. Not tested.
- The mesh does not follow a proportion change. It needs re-binding or new weights, as with every engine.
- Hand edits that lower the depth (section 3). The press restores the Child Of constraints and the shape drivers, so
  the wrapper would have to re-apply those edits.
- User constraints on deform bones that target non-engine objects are kept by the strip. Their order relative to the
  add-on's new constraints was not tested.
- A fresh press creates 31 widget objects; the split file holds 23. Each Reconnect adds 6.

The tester's other route (bake to the skeleton, then Create Control Rig with Apply Animation) was not re-run.

## 2. Add-on off, plain Blender (task check 2)

Test: the same keyed action (both configs, switches keyed to FK at frame 21) evaluated three ways: add-on
registered, not registered, and in plain Blender 5.4 daily. Each was evaluated in Object Mode, and in Pose Mode
stepping frames 1 to 21 as playback does. Results in `out/onoff_*.json`.

| comparison, frames 1 / 11 / 20 / 21 / 21 re-evaluated | deform bones |
|---|---|
| add-on on vs off, Object Mode | 0.0 mm, 0.0 deg |
| add-on on, Pose Mode playback vs off | 0.0, 0.0 (the handler fires as the keyed switch rises, but the keyed controls win) |
| plain Blender vs Bforartists, add-on off | 0.0, 0.0 |

What a file made by this engine loses without the add-on:
- the auto-snap handler on the IK/FK slider (197 mm pop instead of 0.004 mm);
- the snap and bake operators;
- the panel;
- Create, Reconnect, Zero Out, Apply Animation and shape editing.

The rig itself, its drivers and keyed animation work unchanged. Snapping can be replaced without add-on code
(section 4).

Caution, seen once and not isolated: in an early probe of mine I changed switch values by script outside Pose Mode
and then entered Pose Mode with the add-on registered. The handler then acted on that change and the pose moved
(829 mm after a Reconnect). The handler reacts to any switch change it sees in Pose Mode, not only to slider drags.

## 3. Depth, lightest rig (task check 3)

My own count (`scripts/depth.py`) uses the review's definition B. Parent links are free. A constraint target, pole
target, IK chain or driver counts one hop. A custom-property read is one hop to a leaf.

| file | bones | constraints | drivers (work / shape) | hops max (median) | deform over 4 | depsgraph serial ops |
|---|---|---|---|---|---|---|
| tester's cut leg | 29 | 26 | 32 (5 / 27) | 5 (4.5) | 3 of 6 | 13 (harness) |
| **engine-made single leg** (skeleton = Hips + left leg, `mixamo__leg_engine_made.blend`) | **31** | **28** | 32 (5 / 27) | **5 (4.5)** | 3 of 6 | 13 |
| engine-made legs-only (Hips + 2 legs) | 60 | 56 | 64 (10 / 54) | 5 (5) | 6 of 11 | not run |
| biped_light as built | 98 | 84 | 100 (16 / 84) | 5 (3) | 6 of 25 | 13 |
| biped_light, `ik_arms` / `ik_legs` off | 98 | 84 | 100 | 5 (3) | 6 of 25 | not run |
| biped_light skeleton without arms / without neck and head | 74 / 93 | 62 / 82 | 64 / 100 | 5 / 5 | | not run |
| biped_light skeleton without toes | 46 | 28 | 36 | 3 | legs get **no controls at all** | not run |
| biped_heavy | 168 | 114 | 100 | 5 (4) | 6 of 65 | 13 |
| biped, hand edit 1: Child Of → parent (8 constraints) | 98 | 76 | 100 | **5** (the shape driver on `Ctrl_Foot_IK` becomes hop 5) | | |
| biped, edits 1 + 2 (84 shape drivers removed) | 98 | 76 | 16 | **4 (2)** | 0 | **9** |
| biped, edits 1 + 2 + 3 (`Foot_IK` child of the shin, rotation and scale not inherited, Copy Location removed) | 98 | 74 | 16 | **3 (2)** | 0 | 9 |
| engine-made leg, edits 1 + 2 + 3 | 31 | 25 | 5 | **3 (3)** | 0 | 9 |

- Behaviour after the edits (`out/lighten_*.json`, `out/c2pn_*.json`) was checked against the unchanged rig in
  three poses: the IK config; the IK config plus master moved and turned, foot roll, and the foot turned and scaled
  1.1; the FK config. Edits 1 and 2 change the deform bones by ≤ 0.004 mm. Edit 3 changes them by ≤ 0.075 mm,
  which is the 0.073 mm gap between the foot head and the shin tail at rest.
- Removing the shape drivers loses only the hiding of the inactive chain's control shapes.
- The engine's own options cannot make a lighter rig. `ik_arms` and `ik_legs` only set the default switch value
  (`mixamo_rig.py` lines 3988 and 4307); the add-on preferences hold only a tab name. A partial skeleton is the only
  "option": legs-only works, but the hips deform bone then has no control.

The tester's chain (`ENGINE_TRIAL.md` section 4) is correct hop by hop. One detail: the IK constraint sits on
`Leg_IK_Left` itself, so hop 3 is `Leg_IK_Left -IK-> Foot_IK_target_Left`, not via the parent `UpLeg_IK_Left` (same
count). The list of hops a light recipe could drop needs two changes:
- hop 5 goes only together with the shape drivers;
- hop 2 can go at no feature cost: make it a parent link with rotation and scale not inherited, since the foot is
  oriented by its Track To and Locked Track anyway.

## 4. Switching with and without the add-on; the generic method

Pose: the biped_light configs at full amount, in Pose Mode. Script `scripts/snapfit.py`, results in
`out/snapfit_on.json` and `out/snapfit_off.json`.

| switch | no add-on, plain flip | add-on handler | generic method, no add-on |
|---|---|---|---|
| IK → FK, IK config pose | **197.13 mm** / 36.9 deg (the tester reports 41 deg for the same move) | **0.0038 mm** | **0.0038 mm**, 0.0 deg |
| FK → IK, FK config pose (elbows bent backwards) | 867 mm | 81.5 mm / 20.4 deg (forearms) | 0.057 mm, but arms rolled 180 deg (the pole goes to the other side) |
| FK → IK, FK pose with the elbows bent the natural way | 867 mm | **0.062 mm** | **0.057 mm, 0.0 deg** |

The generic method uses only what a rig description holds: the switch bone, the deform chain, the end bone and the
pole read from the IK constraint.
- IK → FK: for each deform bone, take the target of its FK constraint, walk up to the first `CTRL` bone, and set
  that bone so the target lands on the current deform matrix, using one rest offset.
- FK → IK: place the end control by its rest offset to the end bone. Place the pole at its rest position relative
  to the hip-knee-ankle frame. Copy the toe rotation.

No add-on code is involved. The snapping the add-on provides in Python can be written natively, generically, for
any rig of this shape.

## 5. Size, content, configs (task checks 4 and 5)

Counts confirmed:
- biped_light: 25 deform / 38 control / 35 mechanism bones. Constraints: 40 on deform bones, 34 on mechanism bones,
  10 on controls. 8 Child Of, 4 IK.
- biped_heavy: 65 deform / 68 control / 35 mechanism bones.
- Files are 123 kB and 388 kB.
- The skeleton matches its rest when the controls are at zero: 0.006 mm in IK mode, 0.004 mm in FK mode (0.012 /
  0.004 on heavy). This confirms that the test file's roll and elbow/knee fitting works.
- Rotation modes: controls XYZ, deform and mechanism bones quaternion. The add-on sets these, not the setup script.
- Meshes: Armature modifier first, Preserve Volume off, Subdivision present but off in the viewport (Solidify on the
  clothing of the heavy file).

Content corrections:
- The leg pole is Child Of `Ctrl_Foot_IK_<side>` (it follows the foot). The arm pole is Child Of `Ctrl_Hips`.
- The cut leg lacks `Foot_Snap`, `ToeTrack`, `Toe01_IK`, `Toe02` and `ToeEnd_01` (5 bones, 3 constraints). No
  deform bone depends on them; `Foot_Snap` is a snapping helper.
- Legs need the toe bones in the skeleton.

Configs (`scripts/motion_check.py`, `scripts/bend_check.py`, compared with the Rigify configs of the same subjects):

| check | Mixamo | Rigify config | verdict |
|---|---|---|---|
| leg FK: knee / ankle / toe change | 40.0 / 20.0 / -30.0 deg | 40.1 / 19.7 / -30.1 | same motion |
| leg IK: foot up / pitch / pole / toe | +150 mm, foot +25 deg, pole +100 mm outward, toe 30 | also keys heel 20 and spin 20 | the test instructions' list is met; Rigify adds two keys Mixamo has no control for |
| biped torso / chest / neck / head | +50 mm, 15, 20, 20 | same | same |
| biped FK elbows | bend **backwards**: 18.7 deg on the far side of the rest bend | 31.3 deg, natural side | **config fault**; flip the sign of `Ctrl_ForeArm_FK_*` Z |
| biped IK hands | up 0.1 and in 0.1, elbows 68.6 deg | out 0.15 m, arm straight (0.0 deg) | different arm poses across engines |

The tester's harness rows show no ineffective control and no locked control on any file. I did not rerun section C.

## 6. Option 4 notes and licence (task check 6)

- `blender_manifest.toml`: `license = ["SPDX:GPL-3.0-or-later"]`, copyright "2024 Adobe, Tyler Walker" and "2021
  Adobe".
- Only `__init__.py` has a licence header: a GPL block saying "version 2 of the License, or (at your option) any
  later version". The other 20 files have none. No LICENSE file is shipped.
- `README.md` says the add-on is based on Adobe's "mixamo-in-blender" add-on.
- The combination can be used in a GPL project (GPL-2.0-or-later code taken as GPL-3.0-or-later). Copyright lines
  must be kept.
- `lib/cs.blend` (the widget shapes) carries no licence statement of its own.
- "Mixamo" is an Adobe service name; the `mixamorig:` bone names are only a naming convention.
- This is not legal advice.

The trial's option 4 list is right, with these changes:
- legs-only is possible;
- snapping does not need to be engine code;
- a rebuild that keeps animation is a 9-step wrapper that works (45 ms), not a missing piece;
- the hop target can be met by three edits that our wrapper would have to re-apply after every press.

## 7. Test file (task check 7)

- The trial relies on the setup script's roll and joint fitting (`make_mx_fitted`). Confirmed from the file: rest
  bends are 6.3 deg (elbows) and 5.5 deg (knees), and the zero pose matches the rest within 0.012 mm.
- Nothing else in the file is blamed on the test file builder.
- The split file holds 23 widget objects where a fresh press makes 31. Not examined; it does not change any number
  above.

## 8. The model: "a control layer on top of a plain deform skeleton"

Measured (`out/snapfit_off.json`, section `fit`). The test takes four target poses of the 25 deform bones:
- the IK config pose;
- the FK config pose;
- a random three-axis FK pose with ±20 deg on every control, knee and elbow twist included;
- the same random pose with knees and elbows bent on their hinge axis only.

For each target it resets every control, fits the controls with the generic method of section 4 (FK mode: every
deform bone's control; IK mode: those plus the IK end controls and poles), and measures the deform error.

| target pose | fit in FK mode | fit in IK mode |
|---|---|---|
| IK config pose | 0.004 mm, 0.0 deg | 0.027 mm, 0.0 deg |
| FK config pose (elbows bent backwards) | 0.004 mm | 0.054 mm, but 180 deg roll on the arms |
| random hinge-only knees/elbows | 0.0005 mm | 0.017 mm, 0.0 deg |
| random three-axis (twisted knees/elbows) | 0.0005 mm | positions 0.011 mm, **rotations up to 65 deg** (twist about the limb axis that a two-bone IK cannot hold) |

What this gives a full-body solver that poses the deform skeleton and then fits controls:

- **The solver's skeleton is the deform skeleton itself.** It has 25 bones in one plain parent chain, no stretch, no
  B-bones and no twist segments, and the solver can copy it into memory as it is. Earlier work found that a puppet
  skeleton follows rigs with controls only within 0.5 to 3 % of character size, and that deriving one from motion
  fails. Here neither problem arises: the gap is 0 by construction and nothing has to be derived.
- **Fitting back is closed-form.** Every deform bone copies exactly one bone in world space (Copy Transforms or Copy
  Rotation, chosen by the switch). FK needs one rest offset per control and lands within 0.004 mm. IK needs the end
  control's rest offset and a pole in the bend plane, and lands within 0.03-0.06 mm. Both write ordinary keys on the
  controls, as puppet mode requires.
- **The limits are the IK's own.** With knee or elbow twist, or a backwards bend, IK mode cannot reproduce the pose.
  The solver must keep knees and elbows on their hinge and bend side, or the fit must write FK.
- **Compared with engines whose deform bones are flat or hang on helper bones** (Rigify's DEF segments follow ORG
  and tweak bones through Copy Transforms and Stretch To, and are B-bones; not re-measured here): such a rig needs a
  derived puppet skeleton and a measured control map, with a residual error, and its deform bones move only through
  chains of 7-9 hops. This model has 1 hop from every deform bone to the bone it copies.
- **"Untouched" means rest, names, hierarchy and weights.** The deform bones do carry the layer's constraints (40 on
  biped_light).

Cost of the model: the control layer and the deform skeleton live in one armature. A rebuild therefore has to strip
and re-create bones beside the deform bones, which is the wrapper in section 1.

**Not checked:**
- timings of any kind;
- the viewport;
- the Apply Animation route and `mr.import_anim_to_rig`;
- the wrapper on biped_heavy;
- user edits to constraints or control shapes through the wrapper;
- the add-on's bake operators;
- weights quality;
- Mixamo's own skinned skeletons;
- the cause of the 829 mm handler side effect in my early probe;
- why the split file has 23 widget objects and a fresh press 31.

## What this engine would cost us under each option

- **Option 1 (our own light recipes as plain data).** The model is a good template: a plain deform skeleton plus a
  layer where each deform bone copies one bone. With the three edits it is 31 bones, 25 constraints, 5 drivers and 3
  hops for a leg with foot roll, toe IK, IK/FK and pole. Writing it as data means owning a builder (the add-on's
  build code is about 1,700 lines of Python and GPL) and generalising it beyond one human template.
- **Option 4 (our placement and handling on top of this engine).** We would own:
  - fitting the skeleton to a mesh, including rolls and the IK rest bend;
  - a strip operator;
  - the rebuild wrapper (strip, name mapping, re-assign, switch and rotation-mode restore; shown to work);
  - re-applying the hop-reducing edits after every press and every Reconnect;
  - native snapping (shown generic);
  - parent switching (none exists);
  - guards against silent partial builds (missing toes, renamed bones).

  We could never cover quadrupeds, wings, tails or hands as subjects: the add-on finds bones by fixed Mixamo names.
  The engine adds little beyond its template; most of option 4's work is ours either way.
- **Shipping:** a file made by it opens and plays without the add-on (0.0 mm). Only the panel, the operators and
  the auto-snap are lost.

## Files (all in `<work>/engines/mixamo/review/`)

- `REVIEW.md` (this file), `run.sh`; `res_on/` is the private resources folder with the add-on copy, `res_off/` is
  empty.
- `mixamo__leg_engine_made.blend` (85 kB): the engine's own single left leg (Hips + left leg skeleton through Create
  Control Rig, mesh trimmed as in the cut leg). For the timing pass, next to the cut leg:
  `"$BF" -b -t 1 --factory-startup "<review>/mixamo__leg_engine_made.blend" --python-exit-code 1 --python "$H" -- "<mixamo>/configs/mixamo__leg_isolated.json" "<out>.json" --work "<work>"`
- `scripts/`:
  - `rv.py` (helpers), `depth.py` (own hop count + structure dump);
  - `motion_check.py`, `bend_check.py` (configs);
  - `rebuild.py` (operator inventory, Zero Out, wrapper cases), `reconnect_diag.py` + `rebuild_keys.py`
    (Reconnect cause);
  - `snapfit.py` (switching, generic snap, solver fit), `onoff.py` (add-on on/off, plain Blender);
  - `lightest.py` (partial skeletons and options), `childof_to_parent.py`, `lighten.py` (hand edits 1-3),
    `trim_mesh.py`, `restcheck.py`.
- `out/`:
  - `depth_*.json`, `light_*.json`, `light_depth_*.json`, `harness_*.json` (harness v2 A/B/D on the engine-made
    leg and the lightened rigs);
  - `rb_ops.json`, `rc_diag_f{1,11,21}.json`, `wrap_*.json`, `snapfit_{on,off}.json`, `onoff_{on,off,plain}.json`;
  - `motion_*.json`, `bend_*.json`, `c2p*_*.json`, `lighten_*.json`, `rest_*.json`.
