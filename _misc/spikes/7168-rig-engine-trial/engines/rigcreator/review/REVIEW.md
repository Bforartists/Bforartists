# Review: Rig Creator 1.5.3 engine trial (task #7168)

Independent review of `..\ENGINE_TRIAL.md`. Build Bforartists 5.4.0 Alpha `daac4b00d943`, background mode, `-t 1`, scripts
not auto-executed. The add-on was installed only in this folder's private `userres_on` (removed after the runs; reinstall
from the library zip to rerun). No add-on code is copied into this record; its source was read for property names,
defaults and what an operator does. Everything below was rerun with the code in `code\` (run wrapper `code\run.sh`).

Rig Creator is not one of the four options of the decision. It is a contrast case. The review covers the points the
task names: add-on on/off on the template, the 21 dead drivers, stand-in against the real add-on, rebuild of template and
chains, the chain leg's stretch and toe, and the rule this engine teaches. Depth, sizes and configs were not rechecked.

## Verdict

**Holds (reproduced):**
- Template, add-on on against off, same file and pose: rest 0.444 mm / 1.84 deg (8 bones over 0.1 mm), IK pose
  **254.6 mm / 81.8 deg** (173 bones), FK pose 72.9 mm / 81.8 deg (115 bones, face). Same numbers to the micrometre.
- 21 drivers stay dead with the add-on: their driven constraint does not exist.
- Chains: no drivers, no property group, no custom properties (leg, hand, dog). They need the add-on only for its tools.
- Chain generator run again: adds a second control set (8 bones with IK + FK generators, 7 with IK only), the old curves
  still resolve (21 of 21) and the deform bones move **203.0 mm / 30.0 deg**, mesh 208.7 mm. Nothing warns.
- Template Reset Armature keeps the action and its curves; switch values are unchanged.

**Changes:**
1. **The 21 dead drivers are a defect of the add-on's template, not of the row's build.** The add-on's own asset
   (`assets/Rig_Creator.blend`, armature `Rig_Reference_Human`) has the same 21 dead drivers, path for path, and the same
   stored values. `rc_setup.py` never touches drivers. The other human templates in the asset have more: 41, 53, 64, 69.
2. **The 21 are harmless leftovers. Parent switching works with the add-on.** The tester wrote that the hand and foot follow
   switches do not work. Wrong. Each of the 16 dead hand and foot drivers has a working twin on the bone that really
   carries the constraint: `ik_arm_*.003.001` and `ik_leg_*.005`, same expression, same property. Measured with the add-on, after a 0.1 m body move:
   arm follow 0 against 1 moves the hand 100.0 mm; leg follow 0 against 1 moves the foot 100.0 mm. Eye follow: 12.3 mm /
   51.6 deg. The eye switch works through two Copy Transforms drivers. The thumb's working stretch driver reads the other
   side's property (`ik_thumb_L.003` reads `thumb_stretch_t_R`).
3. **The add-on's "repair" is not a repair.** `rgc.properties` type `SET` moves drivers of an older Rig Creator rig from
   its old custom-property names to the property group. It is a migration, not a fix for missing constraints, so it
   leaving the 21 as they are is expected.
4. **The stand-in equals the real add-on, pose for pose.** A stand-in is a property group with the same name, registered
   by our own code. 19 poses compared: rest, IK, FK, 5 arm-follow values, 3 leg-follow values, 3 eye values, pole off,
   stretch on and off beyond reach, pole-follow toggled after posing, all-fingers master switch. The stand-in matches in
   **18 of 19 poses at 0.0 mm / 0.0 deg**, all 188 deform bones. Rewriting the driver paths to raw ID-property paths
   (no class) also matches in the same 18. The pose that differs is the "all fingers" master switch. The add-on copies it
   to each finger's own property in an update callback; a stand-in does not. The difference is 0.004 mm at rest; it
   would be larger with posed fingers (not checked). The add-on's pole-follow callback had no visible effect in this
   test (0.0 mm against the stand-in; background mode).
5. **The raw-path rewrite breaks the rig for a user who has the add-on.** With the add-on installed and the paths
   rewritten, the switches stop working when set through the add-on's properties: FK pose 865 mm off, follow switches
   100-167 mm off, pole off and stretch off have no effect. Only a stand-in is safe. Rewriting a user's driver paths is not.
6. **The 9.1 mm on the template's Rebuild comes from pressing it on a posed frame. It is not a first-press effect.**
   Reset Armature measures all 207 Stretch To rest lengths **in the current pose** (206 changed at frame 21, 207 at
   frame 11, 204 at frame 1; 0 driven). Pressed on the posed frame 21: the rig ends 9.08 mm off its own rest pose and a
   shin segment is stretched 4.9 % at rest, for good (pole helper rest length 637 mm becomes 478 mm). Pressed on frame
   11: 5.7 mm. Pressed on frame 1 (rest): 0.006 mm. "Later presses identical" holds only because the tester pressed on
   the same frame each time. So the template rebuild keeps the action but can corrupt the rig depending on the frame.
   A wrapper fixes it (see the rebuild table).
7. **"Toe 72 mm under the floor at 25 deg pitch" is the test motion, not a fault of the leg.** The pitch is toe-down about
   the ankle. Ankle at 85 mm, toe tip at 22 mm, 244 mm apart. A rigid turn gives 85 - 244 sin(15 + 25 deg) = -71.8 mm,
   exactly what the rig does. Any rig would do the same with this control motion; the template does too. What the chain
   leg lacks is a heel or ball pivot (foot roll). Pitched toe-up 25 deg, the lowest vertex is 3.4 mm above the floor.
8. **IK stretch on the chain leg is a generator option, not fixed.** The Ik generator has a "Stretch To" toggle
   (`use_stretch_to_ik`, default on). Built with it off, the leg's IK has `use_stretch` False, same 12 bones. The
   built rig has no switch for the animator; the tester is right about that.

**Unproven:** a stand-in and the real add-on registered together (name clash); the add-on's update callbacks in the UI
(pole-follow keep-in-place, IK/FK snap); template rebuild with a renamed or added `base_*` bone; posed fingers with the
master switch; the other six human bodies and the other chain files.

## Corrected tables

### Add-on on/off and stand-in, template `biped_light` (188 deform bones; max mm / max deg / bones over 0.1 mm against the real add-on)

`out\modes_compare.json`. Same file, same script, same pose; one process per mode.

| pose | add-on off | stand-in group | raw-path rewrite (no add-on) |
|---|---|---|---|
| rest | 0.444 / 1.84 / 8 | 0 / 0 / 0 | 0 / 0 / 0 |
| IK pose (config) | **254.6 / 81.8 / 173** | 0 | 0 |
| FK pose (config) | 72.9 / 81.8 / 115 | 0 | 0 |
| arm follow 0..4, body moved | 101-193 / 38.6 / 133-173 | 0 (all 5) | 0 (all 5) |
| leg follow 0..2, body moved | 0.4-242 / 15.0 | 0 (all 3) | 0 (all 3) |
| eyes 0, 1, 2, head turned | 0.4, 0.4, 12.3 / 51.6 | 0 | 0 |
| IK, pole off | 254.6 | 0 | 0 |
| IK beyond reach, stretch on / off | 499.9 / 450.0 | 0 / 0 | 0 / 0 |
| pole follow toggled after posing | 254.6 | 0 | 0 |
| all-fingers master switch to IK | 0.444 | **0.004 / 0.011** | 0.004 |

Switch effect inside each mode (deform change when only the switch changes): add-on, stand-in and raw path identical
(arm follow 0 vs 1: 100.0 mm; leg follow 0 vs 1: 100.0 mm; eyes 0 vs 2: 12.3 mm / 51.6 deg; pole on vs off: 59.5 mm;
stretch on vs off beyond reach: 499.1 mm). Add-on off: 0.0 for every switch.

### Drivers of the template

| | add-on off | add-on on | stand-in |
|---|---|---|---|
| drivers | 250 | 250 | 250 |
| variable path does not resolve | 250 | 0 | 0 |
| driven property missing (stale leftovers) | 21 | 21 | 21 |
| stale ones with a working twin | | 16 (hand and foot follow) have a twin on the real constraint; 3 (eyes) are covered by two Copy Transforms drivers; 2 (thumb stretch) have a twin on `ik_thumb_*.003` that reads the other side | same |
| same 21 in the add-on's own asset `Rig_Reference_Human` | yes | yes | |

Note on the int/enum pairs: each follow switch is stored twice, an int read by the drivers and an enum for the panel, kept
in step by the add-on's callbacks (enum value = int + 1). The stored file has them out of step: `arm_followed_L` = 1
(`Root_hip`) while `arm_followed_enum_L` reads `ROOT_MOVE`. The asset is the same. The drivers use the int. A tool that
restores the enum through the add-on rewrites the int. My first run did this and read a false 100 mm difference.

### Rebuild

Template, Reset Armature (`rgc.rstarmature` RESET_ALL), add-on on, IK pose keyed on frames 1/11/21 with the switches
keyed. Rest fidelity = deform bones at the stored pose with the action off, against their rest matrices.
`out\reset_wrap.json`, `reset_frame.json`, `reset_rest_*.json`.

| | as pressed on frame 21 | wrapper: action off, stored pose, press, action back |
|---|---|---|
| action assigned, curves resolving | yes, all | yes, all |
| Stretch To rest lengths changed | 206 of 207 (pose baked in) | re-measured at rest |
| deform vs before, 3 frames, no edit | **9.08 mm** | **0.0** (restoring the 206 values also gives 0.0) |
| rest fidelity, no edit (file: 0.445 mm, scale error 0.00036) | 9.08 mm, scale error 0.049 | 0.445 mm, 0.0 |
| rest fidelity after a 10 % longer `base_leg_L.001` | 9.07 mm, 0.049 | 0.445 mm, 0.0 |

Chains, Ik and Fk generators on `leg_single` (`out\chain_*.json`), IK pose keyed on 3 frames:

| case | what the wrapper does | bones / names | curves resolving | deform vs before | mesh frame 21 |
|---|---|---|---|---|---|
| generators run again (user) | nothing | 12 -> 20, 8 new | 21 / 21 | **203.0 mm / 30.0 deg** | 208.7 mm |
| unchanged | delete non-deform bones and deform constraints, regenerate | 12, same | 21 / 21 | 0.0 | 0.0 |
| thigh 10 % longer | same | 12, same | 21 / 21 | 45.7 mm / 2.2 deg (the edit itself) | 24.9 mm (weights not remade) |
| thigh renamed `upperleg.L` | same | 8 new names | **7 / 21**, 203 mm | after remapping curves by the naming rule (`cont_ik_<first bone>`): 21 / 21, **0.0** | |
| bone added after the toe | same, toe FK chain of 2 | +2 (`toe_end.L`, `FKtoe.L.002`) | 21 / 21 | 0.0 on the old bones | 0.0 |

The generators name every control after the first bone of the chain, so a wrapper can map a rename. They never link
chains: the test file's `_attach` step must be repeated by the wrapper on multi-chain rigs (not tested on the dog).

## Findings by importance

1. **A rig whose switches live in an add-on's registered property group is not a self-contained file (measured).** No
   text block, no Python expressions, 250 drivers, and without the add-on all 250 read nothing. The file then shows its
   stored constraint state (FK, pole off, stretch off). With the add-on it shows the stored property state (IK, pole on,
   stretch on, arm targets following `Root_hip`). Up to 254.6 mm apart. Both states come from the add-on's own asset.
   A user without the add-on gets IK controls that move nothing (12 of 21 controls of the IK config, tester's count, not
   recounted) and no warning.
2. **The dependence can be bridged without the add-on's code (measured).** All the property names and values are stored
   in the file as ID properties, so a stand-in group can be built from the file alone. It reproduces the real add-on in
   18 of 19 poses exactly. What it cannot reproduce is the add-on's update callbacks (master switches, enum/int sync,
   pole keep-in-place). Rewriting paths works only while the add-on is absent and breaks the rig when it is present.
3. **The template's Rebuild depends on the frame it is pressed on (measured).** It bakes the current pose into 206
   Stretch To rest lengths. A wrapper that presses at the stored pose with the action off removes it, with or without a
   proportion edit.
4. **Chain rebuild is safe only through a wrapper (measured).** The user's press silently doubles the controls. Delete,
   regenerate and keep names gives exact animation, and a rename can be mapped. Weights are never remade (24.9 mm after
   the 10 % edit).
5. **Template defects of the add-on (measured, from its asset):** 21 stale drivers (41-69 on the other human templates),
   int/enum switch pairs stored out of step, swapped side names (thumb stretch here; arm pole and stretch per the
   measuring review).
6. **The chain leg (measured):** stretch is a generator option (default on); the toe goes under the floor only because
   the motion pitches the foot toe-down about the ankle; no foot roll.

## The rule for a rig description and a "supported rig" check

A rig is **self-contained** when, opened with factory settings, no add-ons and scripts off, every driver variable
resolves through data Blender itself defines: built-in RNA properties, or ID custom properties written as `["name"]`.
A variable that reads a **registered type** (a path like `RGC_Armature_GrupsProps[0].leg_ik_fk_L`) does not resolve
there. The check should state and do this:

1. Load the rig with no add-ons. For each driver, resolve every variable path. Group the ones that fail by their first
   path element. If that element exists as an ID property of the same name on the object (here
   `"RGC_Armature_GrupsProps"`), call the rig **bound to an add-on property group** and name the group.
2. Report before posing, in plain words: "N of M drivers read settings stored by an add-on (group X) that is not
   installed. Without it these controls move nothing: [list]. The rig opens in its stored constraint state, which differs
   from the state the add-on shows." Find the list of dead controls by measurement (nudge each control, see which deform
   bones move), not from names.
3. Compare the two states: evaluate once with a stand-in of the group, count the driven values that change, and report
   the largest deform-bone difference. Here 99 values (measuring review) and 254.6 mm in the IK pose.
4. Report **stale drivers** (the driven property is missing) apart from dependence. They are dead in every state and are
   not evidence of add-on dependence. Here 21.
5. Never rewrite the user's driver paths. If we offer to drive such a rig, do it through a stand-in group registered
   only on the user's request and only when the real add-on is absent. Say what it cannot do: the add-on's callbacks.
6. In our own rig description and recipes: switches are ID custom properties (`["ik_fk"]` on the object or a bone), so
   any copy of Blender evaluates them. "No text block" is not a test of self-containment.

## What this engine would cost us under each option

- **Own recipes (option 1):** nothing to take from the template. The chain generators show the thin layer a recipe
  needs (control, helper chain, Copy Transforms, IK). Their faults are the things a recipe must avoid: controls hung
  from the deform skeleton, no chain linking, a rebuild that only adds.
- **Rigify / CloudRig (options 2, 3):** not concerned.
- **Our handling on top of an engine (option 4) with Rig Creator:** chains: a wrapper (delete, regenerate, re-link,
  map renames) and everything an animator needs beyond FK/IK (switches, roll, snapping). Template: the pose-safe Reset
  wrapper, a stand-in group or a hard dependence on a paid add-on in every user's file, repair of the template's
  stale drivers and swapped sides, and 12 hops of depth. The template cannot meet the plan's goals (no add-on
  dependence, at most four hops).

## Files (all in `<work>/engines/rigcreator/review/`)

- `REVIEW.md`
- `code\run.sh` (add-on on/off wrapper), `drv_audit.py` (drivers per armature; also run on the add-on's asset),
  `follow_drivers.py`, `cmp21.py`, `pose_modes.py` (19 poses, modes off / addon / standin / rawpath), `cmp_modes.py`,
  `cmp_rawon.py`, `enum_probe.py`, `reset_wrap.py`, `reset_frame.py`, `reset_rest.py`, `chain_rebuild.py`,
  `leg_probe.py`, `gen_options.py`
- `out\`: `audit_*.json`, `follow_drivers.json`, `modes_*.json`, `modes_compare.json`, `reset_wrap.json`,
  `reset_frame.json`, `reset_rest_*.json`, `chain_*.json`, `leg_probe.json`, `gen_options.json`

Not checked: depth, sizes, configs, licence texts (not in this review's scope); timing; the UI; other rows.
