# Review of the Rigify engine trial (task #7168)

Reviewed: `engines\rigify\ENGINE_TRIAL.md`, its configs, results and scripts. Everything below was rerun with the
reviewer's own scripts in `review\scripts\` (results in `review\out\`). Tester files and the harness were not edited.
Build: Bforartists 5.4.0 Alpha (hash daac4b00d943), background mode, `-t 1`, scripts not auto-executed, private
`BLENDER_USER_RESOURCES`. Rigify 0.6.10, the bundled add-on, enabled per session only. Times in this review were taken
while other processes ran on the machine; they are rough.

## Verdict

**What holds.** Every number of the tester's size and depth tables reproduces exactly with independent code (hops with
parents free: leg 9, biped 13, hand 7, dog 14; Blender depsgraph serial operations 20 / 30 / 9 / 32; bone, constraint,
driver counts identical). The rebuild answer reproduces through the button itself: **pressing Generate does not keep
animation.** The action is unassigned (0 users), the NLA tracks are deleted, nothing survives a save. Switches that were
set but not keyed reset (leg 35.4 mm / 8.9 deg, dog 29.8 mm / 16.6 deg). Hand edits to the generated rig are reverted
(dog bendy-bone fix: mesh 40.6 mm off; biped Euler controls: 70.0 mm / 20.0 deg). Add-on on and off: identical pose
(0.0 mm on all four files and both variants).

**What changes.**
1. **"Rebuild keeps animation" can be made true from outside Rigify, for all three edit cases, with a wrapper of about
   400 lines around the same button** (`review\scripts\bfa_rebuild.py`). Measured on all four files: unchanged metarig,
   renamed metarig bone (thigh, finger, and a numbered spine bone) and added bone: action still assigned, every curve
   resolves, deform bones and mesh 0.000-0.001 mm / 0.000 deg against the pose before the press, after save and reload
   too; switches that were only set, the NLA track, a user driver, a user constraint, the dog's bendy fix, the biped's
   and the hand's Euler modes all come back. A renamed metarig bone no longer orphans vertex groups or breaks curves
   (0 orphaned groups, 0 unresolved curves, weights unchanged). Cost: +5 ms (leg) to +31 ms (dog) per press. What it
   cannot do is in finding R2.
2. **Rigify's own options can remove only a small part of the depth.** Lightest IK leg Rigify can generate (limb
   segments 1, B-Bone segments 1, foot pivot Ankle): 42 bones, 40 constraints, 15 drivers, **8 hops** (was 9).
   Lightest IK biped: 176 bones, 154 constraints, 66 drivers, **9 hops** (was 13), and only by replacing Rigify's spine
   and neck with plain FK chains; with Rigify's spine kept, 12. The tweak base stage, the ORG IK/FK blend, both
   parent switches, the foot-roll chain and the IK stretch limit have no option. The four-hop goal is met only by an
   FK-only rig (`basic.copy_chain`): leg 2 hops (14 bones, 0 drivers), biped 4 hops (82 bones, 0 drivers), no IK at all.
3. The biped's extra 4 hops do not come from "the leg's parent is the torso": they come from the IK foot's parent-switch
   Armature constraint, which lists the head ORG bone among its parents, so the foot waits for the neck and head chain.
4. The hand file has 15 finger controls in `XYZ` rotation mode (set by the test file's setup script); a press resets
   them to quaternion like the biped's chest and head. The tester listed the biped only.

**What is unproven.** The rename mapping is a heuristic built on Rigify's naming rule; it passed the 5 renames tried here
and failed silently on the dog in its first version (finding R3). Undo behaviour of a wrapped press in the interface,
multi-slot actions, edits inside Rigify's own constraints and rest-pose edits of generated bones were not tested.

## Corrected tables

### Rebuild through the button (reviewer's runs, `out\s2__<id>.json`, scenarios `user_*`)

| file as saved, user presses Generate | leg | biped | hand | dog |
|---|---|---|---|---|
| action assigned after the press | no | no | no | no |
| NLA tracks after the press (1 before) | 0 | 0 | 0 | 0 |
| actions in the saved and reloaded file | 0 | 0 | 0 | 0 |
| re-assign by hand, switches keyed: deform / mesh error | 0.0 mm / 0.001 mm | **70.0 mm, 20.0 deg / 146.2 mm** | 0.0 / 0.001 | 0.002 mm / **40.6 mm** |
| same, switches only set | 35.4 mm, 8.9 deg / 42.8 | 70.0 mm, 20.0 deg / 146.2 | 0.0 / 0.001 | 29.8 mm, 16.6 deg / 40.6 |
| press time (ms) | 28-30 | 101-108 | 175-181 | 118-127 |

The biped and dog errors with keyed switches come from the file's hand edits being reverted (finding R4): the tester's
"prepress" series hides them by pressing once before keying. Both readings are right; for a user the file as saved is
the real case.

### Rebuild through the wrapper (`out\s2__<id>.json` `wrap_*`, `out\s2r__<id>.json` for renames)

Keys made with switches only set (the hard case). Error = deform bones and evaluated mesh at frames 1, 11, 21 against
the same frames before the press, after the press and again after save and reload.

| case | leg | biped | hand | dog |
|---|---|---|---|---|
| unchanged metarig, + NLA track, user driver, user constraint | 0.0 mm, all kept | 0.001 mm, all kept, chest/head Euler back | 0.0 mm, 15 finger Euler modes back | 0.0 mm, DEF-spine.003 back to 1 segment |
| second wrapped press on the reloaded file | 0.0 | 0.0 | 0.0 | 0.0 |
| bone renamed (thigh.L to upper_leg.L; hand f_index.01.L to f_idx.01.L) | 17 bones renamed, 22/22 curves, 0 orphan groups, 0.0 mm | 17, 78/78, 0, 0.0 | 7, 28/28, 0, 0.0 | 20, 87/87, 0, 0.0 |
| numbered bone renamed (biped spine.002 to spine_mid, FK and tweak keys added) | | 5 renamed, 82/82, 0, 0.0 mm | | |
| bone added (super_copy) | 0.0 mm, no group for the new DEF bone | same | same | same |
| bone lengthened 10 % | action kept, 21/21 curves, weights unchanged; pose differs by design: 51.5 mm deform, 25.0 mm mesh | 48.7 / 21.4 | 3.6 / 0.001 | 17.3 / 6.7 |
| press / whole wrapper (ms) | 27-29 / 32-34 | 102-106 / 127-132 | 175-177 / 192-193 | 123-127 / 153-157 |
| baseline stored in the rig (JSON string, data) | 38 kB | 176 kB | 78 kB | 226 kB |

### Lightest rigs Rigify can generate by itself (`out\s3__leg*.json`, `out\s3__biped*.json`)

Only metarig parameters and rig types changed, then the Generate button. Hops = constraint/driver hops with parents
free (max, median, deform bones over 4); D1 = Blender's own serial constraint/IK/driver operations (harness function).

| variant | bones (ctrl/MCH/ORG/DEF) | bendy DEF | constraints | drivers | hops max / median / over 4 | D1 max | IK |
|---|---|---|---|---|---|---|---|
| L0 leg as in file | 49 (17/20/5/6) | 4 | 50 | 19 | 9 / 9 / 6 of 6 | 20 | yes |
| L1 B-Bone segments 1 | 49 | 0 | 50 | 19 | 9 / 9 / 6 of 6 | 20 | yes |
| L2 limb segments 1 | 43 (15/18/5/4) | 2 | 40 | 15 | 8 / 8 / 4 of 4 | 17 | yes |
| **L4 segments 1, B-Bones 1, foot pivot Ankle (lightest IK leg)** | **42 (14/18/5/4)** | 0 | **40** | **15** | **8 / 8 / 4 of 4** | 17 | yes |
| L6 FK only (`basic.copy_chain`) | 14 (5/0/5/4) | 0 | 8 | 0 | **2 / 2 / 0** | 5 | no |
| B0 biped as in file | 222 (76/78/29/35) | 22 | 209 | 113 | 13 / 12 / 25 of 35 | 30 | yes |
| B2 limbs as L4, spine without FK controls, spine/neck B-Bones 1 | 192 (62/70/29/27) | 0 | 169 | 97 | 12 / 11 / 17 of 27 | 27 | yes |
| **B4 limbs as L4, spine and neck as FK chains (lightest IK biped)** | **176 (58/58/29/27)** | 0 | **154** | **66** | **9 / 9 / 14 of 27** | 17 | yes |
| B3 FK only, every chain `basic.copy_chain` | 82 (26/0/29/27) | 0 | 46 | 0 | **4 / 3 / 0** | 9 | no |

Foot pivot Toe gives the same counts as Ankle. Raising the IK foot 0.15 m moves the foot deform bone 150.0 mm in every IK
variant (the IK still works). Hops per part, B4: legs and arms 9, spine 3, shoulders 2; B3: arms 4, legs 3.

## Findings by importance

### R1 (decides the rebuild column) The button loses animation; a wrapper can keep it

Read in `generate.py`: `Generator.generate()` calls `obj.animation_data_clear()` and `obj.data.animation_data_clear()`
on the existing rig, `__duplicate_rig` deletes every bone and bone collection and removes NLA tracks, then all bones,
drivers and custom properties are made again with the same names and default values. Generate keeps the rig object,
its children's parent bone (by name) and the bound meshes untouched. Reproduced above.

The wrapper (`bfa_rebuild.generate(metarig)`), run around the unchanged `bpy.ops.pose.rigify_generate()`:
- before: stable id per metarig bone (Bone custom property), last generation's id table and Rigify's output values kept
  in the rig as a JSON string (data, no script); renamed metarig bones are found by id; the generated bones derived from
  them are renamed **before** the press with Blender's own bone rename, which updates F-curve paths, drivers, vertex
  groups of the deformed meshes, other objects' constraint targets and child objects; then a snapshot of the assigned
  action and slot, NLA tracks and strips, user drivers, user constraints, switch values, rotation modes, unkeyed pose,
  bendy-bone and inherit settings; every action gets a temporary fake user;
- press;
- after: three-way restore (a value is put back only where the user had changed Rigify's previous output, so a
  metarig parameter change is not undone), user drivers and constraints re-created, animation data and NLA put back,
  temporary fake users removed, new baseline stored.

Measured (tables above): all three cases the test instructions name are kept exactly, plus the hand edits and user additions the
button loses. Three-way rule checked on the leg (`wrap_threeway`): metarig B-Bone segments 10 to 4 plus a hand edit of
`DEF-shin.L` to 2 gives `DEF-thigh.L` 4 (Rigify's new value) and `DEF-shin.L` 2 (user's, reported as a conflict).
Without a baseline (first wrapped press on an existing file) the rule falls back to two-way and **undoes the metarig
change** (`DEF-thigh.L` back to 10, `wrap_twoway_param_change`); a wrapper must take its baseline at the first
generation it owns.

### R2 What the wrapper cannot restore (limits of working from outside)

1. **Proportion change.** Keys, curves and weights stay; the pose changes because the skeleton changed (deform bones
   3.6 to 51.5 mm, mesh up to 25.0 mm against the old pose). The mesh is not re-fitted: weights painted for the old
   joints stay. Rigify has no re-skinning; that is ours to own under any option.
2. **Added deform bone.** It gets no vertex group (0 weights); the wrapper could add an empty group, painting is the
   user's.
3. **Renames depend on guessing Rigify's derived names** (R3). Exact alternative: generate once into a throwaway rig to
   learn the new names (about twice the press time) or Rigify exposing its name table. Not built.
4. Not handled and not tested: edits inside Rigify's own constraints or drivers (influence, space, expression), rest-pose
   (edit-mode) edits of generated bones, custom shape swaps, bone collection membership, selection sets, multi-slot
   actions, the interface undo step of a wrapped press.
5. Rigify's own escape hatches, read but not tested: drivers on the metarig are copied into the rig; `basic.raw_copy`
   bones keep their constraints; a metarig "finalize script" text block is run with `exec()` after every generation
   (`generate.py` line 676-681), independent of the auto-run setting. That last one is a script in the file and a
   safety question; a native wrapper makes it unnecessary.

### R3 (important) The rename map is a heuristic; a wrong guess loses data silently

Rigify derives names as `[ORG-|MCH-|DEF-][extra_]<base>[_suffix]<side>[.number]` (`utils\naming.py`). The first
version of the map replaced the base wherever it appeared and renamed the dog's `front_thigh` bones as well: 4 curves
unresolved, 2 vertex groups orphaned, 126.9 mm mesh error (`out\s2__quad_dog.json`, `wrap_rename`). A second version
that only looked at names starting with the base missed `spine_fk.002` (Rigify puts the number after its suffix):
4 curves lost, 56.6 mm (`out\s2__biped_light__rename_spine.json`). The final version (token runs, side and number
matched, longest metarig base wins) passed all 9 rename runs (`out\s2r__*.json`). A production wrapper must check the
map before the press (dry run) or refuse.

### R4 (confirmed) Hand edits in the test files

- Dog `DEF-spine.003`: 1 B-Bone segment in the file, 8 after a press; set by `fix_bbone_rest()` in `rigify_setup.py`
  (RIG_NOTES line 62 says to run it again after regenerating). Mesh 40.6 mm off at the keyed frames after a press.
- Biped `chest`, `head`: `XYZ` in the file, quaternion after a press. Source: `pose_test()` / `pose_shot()` in
  `rigify_setup.py` set `rotation_mode = 'XYZ'` on every posed control and never set it back. Keys on `rotation_euler`
  then do nothing: 70.0 mm / 20.0 deg.
- **New:** hand file, 15 finger controls (`f_*.01-03.L`, `thumb.01-03.L`) are `XYZ` in the file and quaternion after a
  press; most likely the same setup functions. The tester's hand rebuild keyed the master controls (quaternion), so it
  showed 0.0; keys made with the `fingers_detail` variant on the saved file would go dead after a press (inferred from
  the same mechanism as the biped, not run).

### R5 (important for option 4) Which generator stages Rigify can leave out

From `rigs\limbs\limb_rigs.py`, `leg.py`, `spine_rigs.py`, `basic_spine.py` and the runs above:

| stage (hops it adds on the leg) | Rigify option | what the animator loses |
|---|---|---|
| bendy deform segments (0 hops) | `bbones` = 1 | smooth bending and twist spread along each limb bone; joints crease harder. Saves no hop, no bone |
| mid-limb tweak (1 hop) | `segments` = 1 | the mid-thigh and mid-shin tweak controls and their rubber-tweak sliders; 2 deform bones per limb part become 1 (no twist split). Saves 1 hop, 6 bones, 10 constraints, 4 drivers |
| foot spin pivot (0 hops) | `foot_pivot_type` Ankle or Toe | the `foot_spin_ik` control. Saves 1 bone |
| spine FK controls (0 hops) | `make_fk_controls` off | the 4 `spine_fk` controls (FK spine posing) |
| tweak base stage (DEF copies tweak, tweak placed on ORG: 2 hops) | none | - |
| ORG as IK/FK blend (1 hop) | none | - |
| IK foot and pole parent switches (2 hops, 3 weight drivers each) | none | - |
| foot roll chain (heel, rock pivots: 2 hops) | none (heel bone required) | - |
| IK stretch limit, pole on/off, FK follow (drivers) | none | - |
| Rigify spine and neck rigs (4 hops on the biped's limbs through the parent-switch list) | replace by `basic.copy_chain` | torso, hips, chest pivots, 6 spine tweak controls, neck/head follow, head isolation; the spine becomes plain FK |
| everything (IK limbs) | `basic.copy_chain` for every chain | IK, pole, foot roll, IK/FK switching, stretch, tweaks, parent switching: an FK skeleton with controls |

Result: Rigify configured as light as it goes keeps 8 hops per IK leg and 9 on an IK biped. Under the four-hop goal,
"Rigify by itself" is either 2x over or FK-only.

### R6 (confirmed) Depth chain and the list of droppable hops

My own hop code (`rv_common.hops`, parents free, IK chain bones depend on the target, custom-property reads are one hop to
a leaf) gives the tester's chain hop for hop on the leg. Corrections to the tester's text:
- "the biped adds 4 more hops because the leg's parent is the torso": the path runs from `MCH-foot_ik.parent.L`
  (Armature constraint, parent switch) to `ORG-spine.006` (the head), then `ORG-spine.004` Stretch To
  `tweak_spine.005`, `MCH-STR-neck` Stretch To `head`, `MCH-spine.002` Copy Transforms `chest`, `MCH-torso.parent`
  Armature to `root`. Remove the parent switch or Rigify's spine and these hops go (B4: 9).
- "hops 1 to 3 (tweak stage), 3 saved": Rigify's own `segments` = 1 saves 1; the other 2 stay inside Rigify. A light
  recipe without tweak controls saves all 3, as the tester says.
The rest of the list (parent switch 2, foot roll 1-2, ORG blend 1, IK stays) is right.

### R7 Add-on on and off, no script

Own check (`out\s4__<id>.json`): one pose per variant at full amount, Rigify off at start, enabled, disabled again:
0.0 mm / 0.0 deg on all four files, both variants. The `_ui.py` text blocks are marked `use_module` (registered on
load only with auto-run on). The tester's list of what needs the add-on or the UI script stands. Checked in
`ui.py`/`generate.py`: regeneration and metarig parameters need the add-on; snapping, keep-transform parent switch
and bake operators live in the generated UI script.

### R8 Configs

Leg IK: foot control moves 150 mm straight up in world space, pole 100 mm sideways, as the test instructions ask. Biped and dog:
IK feet 150 / 100 mm up, torso 50 mm up, hands 150 mm sideways; pole moves are mixed with the body motion of the same
pose and were not isolated. No keyed channel is locked, no control without effect (own check). Beyond the test instructions the
configs also key foot heel and spin (leg), hips and shoulders (biped): this only matters for the secondary
`config_keyed` timing row, not for the every-bone row. FK variants match the test instructions.

### R9 Option 4 notes and licence

`__init__.py`: `SPDX-License-Identifier: GPL-2.0-or-later`, version 0.6.10. The tester's licence statement is right.
The tester's list of what we would own on top of Rigify is right; with this review it gets concrete: the rebuild wrapper
is feasible and small, the depth is not fixable by configuration.

## What this engine would cost us under each option

- **Our own light recipes (option 1).** Rigify is not used. Its value is as a reference: the limb rig shows what
  behaviour a light recipe must keep (knee on the pole plane, foot roll with flat toes, IK/FK snapping), see the harness
  review F3.
- **Rigify as the engine (option 2).** Free (GPL, bundled), complete limb, paw, finger, spine and tail generators,
  widgets, UI script. Cost: 8-14 hops depth on IK rigs that no option removes; 15-146 drivers (all without Python);
  a UI script in every file for snapping; Generate loses animation, so we must ship the wrapper anyway; rename and
  numbering rules are Rigify's.
- **CloudRig (option 3).** Not reviewed here.
- **Our placement and handling on top of Rigify (option 4).** We own: fitting the metarig to the mesh, the rig
  description, the rebuild wrapper (measured feasible: about 400 lines, +5 to +31 ms per press, exact on the three
  cases; plus a dry-run or validated rename map, a first-generation baseline, and tests that follow Rigify releases since
  the wrapper relies on its naming and on `animation_data_clear` behaviour), snapping without the UI script, and weight
  re-fitting after proportion changes. We cannot own the depth: the lightest IK rig Rigify makes is 8 hops (leg) / 9
  (biped). Option 4 over Rigify therefore only fits the goal if the goal accepts about 8-9 hops for IK limbs, or if we
  patch Rigify's limb rig (a fork we then maintain).

## Not checked

Timings on an idle machine (press times above are rough); interface undo of a wrapped press; multi-slot actions; edits
inside Rigify's own constraints; rest-pose edits of generated bones; the dry-run rename map; face rigs; Rigify's paw and
tail rigs at their lightest settings; the pole directions of the biped and dog configs in isolation; the hand
`fingers_detail` keys after a plain press (inferred); behaviour quality (knee, roll) of the lightest variants beyond
"the IK foot still moves the foot 150 mm"; plain Blender (the tester's check F was not repeated).

## Files

In `<work>/engines/rigify/review/`:
- `REVIEW.md` (this file)
- `scripts\`: `rv_common.py` (own hop count, sizes, keying, comparisons), `bfa_rebuild.py` (the wrapper),
  `s0_depth_size.py` (size and depth as saved and after one press), `s2_rebuild.py` (button and wrapper scenarios),
  `s3_lightest.py` (lightest generation), `s4_addon_config.py` (add-on on/off, config motion), `run.sh`
- `out\`: `s0__<id>.json`; `s2__<id>.json` (button and wrapper; its `wrap_rename` entries for the dog are the failed
  first map, for leg/biped/hand they are superseded by `s2r__*`); `s2r__<id>.json` and `s2r__biped_light__spine.json`
  (renames, final map); `s2__biped_light__rename_spine.json` (second map, failure); `s2__leg_single__renamekeyed.json`,
  `s2__leg_single__rename_fixed.json`, `s2__quad_dog__rename_fixed.json` (intermediate runs); `s3__leg*.json`,
  `s3__biped*.json`; `s4__<id>.json`
- `work\*.log` (run logs)
