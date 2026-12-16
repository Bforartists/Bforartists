# Quick Bendy Bone (#7292): prototype findings, round 2

Prototype: the add-on `bfa_quick_bendy` (folder next to this file; round 1 is kept in `old\bfa_quick_bendy_r1\`). One operator `armature.bfa_quick_bendy_bone` (convert a chain, or grow one unit), `armature.bfa_quick_bendy_remove`,
`armature.bfa_quick_bendy_edit`, a sidebar section (3D View > Item) and entries in the Armature and Pose menus.
The result is plain data only: bones, Stretch To constraints, bone collections, vertex groups, one hidden shape object for the controls. No drivers, no handlers, no window-manager properties.

All numbers below were measured headless on the Bforartists build of this machine (Blender 5.4 alpha base) unless it says "window". Test rigs are built by `tests\make_fixtures.py` and `tests\make_mesh_fixtures.py`: `straight6` (6 bones, 3 m tube, 60 rings x 8),
`s12` (S-curved chain, 12 bones), `branch` (6-bone trunk with a 3-bone side branch at joint 3), `arms` (mirrored pair, 3 bones each, X-mirror on) and the three meshes `tentacle`, `tail`, `snake` of the mesh track (ground-truth chain as bones, automatic weights).
Raw numbers: `results\*.json`. Everything headless runs with `run_all.sh` (about 90 seconds), which ends with the summary table below.


## Corrections from the second review (read first)

The second independent review re-ran everything and patched the add-on; the add-on in this folder is the patched one (version 0.2.0 plus the three diffs in `review2\code_patch\`). Where this file and `review2\REVIEW2.md` differ, the review is right. The main corrections:

- **A real pull works.** In the Bforartists keymap W and E only pick the Move and Rotate tools; Ctrl+W and Ctrl+E move and turn at once. With real key and mouse events a control moved 0.316 m and the mesh followed, a turn of 120 degrees worked, and two Ctrl+Z put the mesh back at rest. The T9 note below that no simulated event started a transform is about the wrong key.
- **The tool no longer remembers Grow.** After a Grow, the menu entry Quick Bendy Bone grew again instead of converting. Fixed: the action is chosen fresh on every call.
- **Follow Chain Curve used the wrong curve model.** Blender's handle length is chord x ease x a factor between 1/3 (parallel end tangents) and 2/3 (opposite). The fit now uses that rule. With it the drawn curve gets closer to the old chain in all 7 cases where the fit applies (S chain of 12, 2 units: 51 to 3.4 mm mean); over 30 posed cases poses are better 8 times and worse 5 times. A one-unit tentacle or S chain is no longer fitted. The numbers in "Rest curve" below were measured with the old model and no longer describe the add-on. Whether the option should be on by default is a look decision for the hands-on.
- **Moved keys**: exact on whole frames (joints within 0.001 mm). Between frames up to 27 mm at the tip (S chain, frame 2.5); curved chains get one linear quaternion key per frame; the tool now says so. With larger poses the mesh differs from the plain chain by 28 to 55 mm, about half of it because each control carries the turn of the bone after it. Remove after a keyed conversion loses the moved keys: a warning was added. The merged-units warning is now the last message, so it is the one the status bar shows.
- **Selection**: only visible bones count as selected (a selected bone in a hidden bone collection was converted before).
- All headless tests pass on the patched add-on (`review2\rerun_patched\`); only the fit-dependent numbers changed.

## Short answer

The recipe works: a chain becomes bendy bones with shared head and tail controls, the mesh does not move in rest pose, it bends smoothly with no kink at unit borders, the converted file evaluates identically in plain Blender, and Remove gives the plain chain back.
Round 1 recorded one serious fault, Ctrl+Z crashing the window. **That fault was in the test script, not in the add-on**: the script called the operator without pushing an undo step, which breaks undo in plain Blender too (section "The crash of round 1", below).
Round 2 fixed every defect that the review of round 1 listed (table below). New: a keyed chain keeps playing when each bone becomes one unit (the keys move to the controls), Convert from Pose Mode uses the pose selection, Remove has a clear rule,
and the drawn bendy bone follows the old chain on curved chains with few units (S chain, 2 units: 51 to 11 mm mean distance).

## Defects of round 1 and what round 2 did

| # | Defect (review of round 1) | Status | Evidence |
|---|---|---|---|
| 1 | Redo panel after Convert showed the Grow options, hid Units and Keep Weights | fixed (review patch, taken over) | window: real clicks Units > Per Bone redid the operator, 3 bones to 13 (`results\live_full.json`, `screens\live_06_redo_panel_per_bone.png`) |
| 2 | Sidebar sliders outside the undo history; moving Ease In rewrote Segments of all selected bones | fixed (review patch, taken over): the rows are the active bone's own properties, "Copy to Selected" is one undo step | `tests\t_edit_grow.py` (rewritten): rows change only the active bone, Copy to Selected changes only the selected ones, one Ctrl+Z takes it back, Edit and Pose Mode |
| 3 | Keys of replaced bones lost silently (mesh 1.69 m off at a keyed frame) | fixed for Units: Per Bone (keys move to the controls); merged units warn by name | `tests\t_keys.py`: 10 keyed runs, mesh at keyed frames 17 to 38 mm from before (keys not moved: 278 to 1526 mm); old joints land on a new bone head within 0.001 mm |
| 4 | Explicit Convert on a converted chain nested units (49 bones) | fixed (review patch): a second Convert is refused | review E5 (49 bones before, refused after) |
| 5 | Convert started in Pose Mode used the edit-bone flags (Tail.001, .005, .006 converted for a pose selection of .005, .006) | fixed: the pose selection is read before the mode switch | `tests\t_pose_convert.py` case a: Tail.001 carried stale joint flags (reproduced), only Tail.005 and Tail.006 became bendy; pose X-mirror; refusal without a selection |
| 6 | Remove with one shared control selected removed two units | fixed: rule below | `tests\t_remove_rule.py`: 18 cases (9 in Edit, 9 in Pose Mode), all as documented |
| 7 | Drawn bendy bone leaves the mesh on curved chains with few units | fixed where a cubic can follow the chain (option Follow Chain Curve, on by default); not fixable by ease for a coil | `tests\t_follow.py`; table "Rest curve" below |
| 8 | (inferred) a bone with both joints selected counts as selected in Edit Mode | measured, kept: it is Blender's own selection rule | `tests\t_pose_convert.py` case c |
| 9 | Small UI points: two icons for Grow; the sidebar button said "Quick Bendy Bone" but grew in Pose Mode; a splash over the launcher window; "Number" twice in the redo panel; wrong comments | fixed: one icon (`EXTRUDE_REGION`) for Grow in both menus and the sidebar; the Pose Mode sidebar shows "Quick Bendy Bone" (converts) and "Grow Bendy Bone"; no splash; the rows are "Unit Count" and "Segment Count"; comments corrected in `ops.py`, `ui.py`, `rig.py`, `recipe.py` | `screens\live_02_armature_menu.png`, `screens\launcher_*.png` |

Remove rule (new): a unit is removed when its bendy bone is selected, or when BOTH of its controls are selected. One control alone selects nothing (the operator says so). Three controls in a row remove the two units between them (explicit).
Right after Convert everything new is selected, so Remove takes the whole result back, as before. After Grow only the new tail control is selected, so Remove does nothing until a bendy bone is selected.

## Summary table (`logs\summary.md`, written by `run_all.sh`)

| Test | Result | What | Number |
|---|---|---|---|
| T1 | pass | rest: mesh stays where it was (160 option runs, 8 mesh runs, 6 remove runs) | max 2.7e-06 m |
| T2 | pass | bend: no kink at unit borders (section angle at borders <= plain chain; control position gap) | gap max 1.9e-07 m; 0 of 22 cases above plain at borders |
| T3 | pass | stretch: tip follows the pulled control (off: it does not) | on 2.5e-07 m, off 0.640 m |
| T4 | pass | options: every combination runs, counts as documented | 160 runs, 0 fails |
| T5 | pass | undo / redo: one step restores everything (full dump) | 7 scenarios, differences after undo: none |
| T6 | pass | remove: plain chain back, rest unchanged, nothing left over | rest max 9.5e-07 m |
| T7 | pass | plain Blender reads a converted file, add-on absent | max diff 0.0e+00 m on 3 files |
| T8 | pass | register / unregister twice, nothing left | clean |
| Keys | pass | Per Bone moves the F-curves: nothing left on old names, old joints stay on a bone head, mesh at keyed frames | 10 runs; joints max 0.0010 mm; mesh after vs before max 38.2 mm (keys not moved: up to 1526 mm) |
| Keys | pass | merged units warn and name the bones | Units One / Number 3 warn, Per Bone reports the move |
| Pose | pass | Convert in Pose Mode uses the pose selection; pose mirror; refuses without selection | 4 cases |
| Remove | pass | unit goes when its bendy bone or both its controls are selected; one control removes nothing | 18 cases, Edit and Pose Mode |
| Edit | pass | sidebar rows + Copy to Selected (one undo step), Grow from bone / control | Edit and Pose Mode |
| Curve | pass | Follow Chain Curve: s12 2 units drawn curve to the old chain (mean mm, off to on) | 51.0 to 11.0 mm; max 112.2 to 28.6 |
| Curve | pass | a straight chain is not changed by the fit | identical bent results on 3 configs |
| Curve | pass | the fit never makes the drawn curve worse (mean to old chain, tolerance 0.5 mm) | worse in: none |

T9 is not a line of `summary.md` (the window run is started by `run_live.ps1`, not by `run_all.sh`); its result is in `results\live_full.json`: 12 of 12 checks, no crash in 6 window runs.

## The crash of round 1 (T5 and T9 as the review of round 1 measured them)

Round 1 wrote: "Ctrl+Z after the operator crashed Bforartists in the real window in all three tries". That is not what the operator does when it is called as the interface calls it. The review ran 33 window runs:

| What ran (real Ctrl+Z / Ctrl+Shift+Z key events, the redo-panel repeat call) | Tries | Crashes |
|---|---|---|
| Convert from Edit Mode, round 1 code | 3 | 0 |
| Convert from Pose Mode, round 1 code | 3 | 0 |
| Grow from Pose Mode, round 1 code | 3 | 0 |
| Convert, then the old sidebar slider (no undo push, as in the interface), then Ctrl+Z, mode changes, Ctrl+Shift+Z | 3 | 0 |
| Convert from Edit Mode, round 1 code, plain Blender (no add-on code in the program) | 3 | 0 |
| Built-in Subdivide in Edit Mode, then Pose Mode, Ctrl+Z x2, Ctrl+Shift+Z x2, Ctrl+Z x3 | 3 | 0 |
| Patched copy (the code of this round before the new work), real clicks in the redo panel | 8 | 0 |
| **Operator called through `bpy.ops` with the default `undo=False`**, then Ctrl+Z, Ctrl+Shift+Z (Bforartists and plain Blender) | 2 | 2 |
| **A minimal operator with NO add-on code** (add and remove bones, link one empty collection), called without an undo push, then Ctrl+Z, Ctrl+Shift+Z (both programs) | 2 | 2 |
| Redo-panel repeat made from Python without an undo push | 3 | 3 |

Cause (inferred from this table, not proven for the exact script of round 1, which is no longer on disk): the round 1 live test called the operator from a timer through `bpy.ops` (default `undo=False`), and in one run `bpy.ops.ed.undo()`, after other steps had been pushed.
The change was therefore outside the undo history. Memfile undo restores some data and reuses the rest, so the dependency graph meets bones and pose channels that disagree (`bone_get_indexed`, `BKE_pose_eval_bone`), or a scene that points at a freed collection (`read_undo_tag_all_noundo_ids`).
This is a limit of Blender's undo that also exists in plain Blender with no add-on code. **Reproduction for a bug report:** `review\live\min_ops.py` with `review\live\win_driver.py`, scenario `npop-min:obj,collonly:POSE:POSE`, started with `review\live\run_win.ps1 -Scenario "npop-min:obj,collonly:POSE:POSE" -Reps 1` (add `-Prog plain` for Blender);
a one-file version on the factory scene did not crash, so a one-file reproduction is open.
Rule: tests and scripts that call an operator and then undo must pass `undo=True` (`bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, ...)`); every test of this folder does. Safest practice in the hands-on: use the menus, the redo panel and the keyboard, not the Python console, between a conversion and Ctrl+Z.
The operator still ends in Pose Mode, for a reason that has nothing to do with the crash: an Edit Mode undo step stores only edit bones, a Pose Mode step is a full memfile step (NATIVE_NEEDS.md, item 2).

## Test details

### T1 rest

Method: evaluated mesh (dependency graph) in rest pose minus the original vertices, max over all vertices. Weight sum per vertex before and after: max change 3e-8.
A fault found in round 1 in the builder's own test: the first version of the re-parenting snapped a side branch's head by 1.5 m and T1 still read 0, because moving a bone's rest position does not move a bound mesh. `tests\t_chains.py` also checks the head positions of the children (0.0 m moved).
T1 alone does not prove the bones are placed right; T2 and T6 do. Rotated and scaled armature objects and a chain twisting 180 degrees were measured by the review (rest 2.4e-7 and 7.2e-7 m).

### T2 bend (60 degree arc over the 3 m chain; `tests\t2_bend.py`, `results\t2_bend.json`)

Same pose on both: the plain chain turned by 60 degrees in total, and the converted rig with its controls put at the plain chain's posed joints.
Measure: the angle between the planes of neighbouring cross-sections of the tube (SVD of each ring), the largest value, in degrees. The ideal for a smooth 60 degree arc over 60 rings is 1.0 per ring.
Follow Chain Curve is on by default since round 2; "off" is the round 1 recipe (ease 1.0 everywhere).

| rig | units | segments | plain chain max | bendy max | near borders / elsewhere | centre-line distance to the plain result, mean / max |
|---|---|---|---|---|---|---|
| straight6 | 1 | auto (30) | 4.54 | 0.85 | no border | 36.7 / 65.2 mm |
| straight6 | 2 | auto | 4.54 | 1.39 | 1.39 / 1.39 | 7.0 / 19.2 mm |
| straight6 | 3 | auto (10) | 4.54 | 1.49 | 1.46 / 1.49 | 5.1 / 11.2 mm |
| straight6 | 6 (per bone) | auto (5) | 4.54 | 1.80 | 1.80 / 1.41 | 5.7 / 11.3 mm |
| straight6 | 3 | 4 / 8 / 16 | 4.54 | 1.47 / 1.53 / 1.51 | 1.35 / 1.44 / 1.45 vs 1.47 / 1.53 / 1.51 | 5.8 / 5.1 / 5.0 mm mean |
| s12 (rest already curved: rest max 2.48) | 1, fit on / off | auto (30) | 3.67 | 4.52 / 3.22 | no border | 21.6 / 65.8 vs 78.3 / 145.2 mm |
| s12 | 2, fit on / off | auto | 3.67 | 3.23 / 2.92 | 0.49 / 3.23 vs 0.71 / 2.92 | 8.4 / 24.1 vs 8.0 / 15.1 mm |
| s12 | 3 (fit not used) | auto | 3.67 | 3.13 | 2.31 / 3.13 | 3.1 / 8.7 mm |
| s12 | 12 (per bone) | auto | 3.67 | 2.95 | 2.95 / 2.94 | 1.6 / 3.2 mm |

Continuity across a shared control, from the B-Bone joint frames: position gap between the end of one unit and the start of the next 0 to 1.9e-7 m (float noise).
Direction change of the curve across the border against the largest direction change between segments inside a unit: 2.44 vs 2.70 degrees (straight6, 3 units), 5.47 and 9.11 vs 7.25 and 10.85 (s12): the border is not worse than the inside.
Reading: neighbouring sections turn at most 1.5 to 1.8 degrees where the plain chain turns up to 4.5; no kink at borders. One unit over a long chain cannot follow a pose its two controls do not describe (centre line off by up to 65 mm on a 3 m chain; 145 mm on the S with ease 1.0, 66 mm with the fit): use several units.
With controls chained (a control is the child of the previous one), turning only the LAST control concentrates the bend in the last unit: 14 degrees section to section with 6 units (straight6), 18.7 with 12 units (s12), against 3.95 with 3 units. That is how a chain of controls behaves, not a kink.
Handle types (3 units, same pose): Tangent max 1.49 degrees, centre error 5.1 mm mean; Absolute 5.25 degrees, 11.5 mm; Automatic 9.14 degrees, 21.5 mm. Tangent is the right default.
Test meshes (`results\t_meshes.json`, 60 degree bend against the same bend on the plain chain, largest vertex distance as a part of the chain length): tentacle 3 units 0.49 %, per bone 0.37 %, one unit 1.6 % (5.1 % with ease 1.0);
tail per bone 0.49 %, one unit 4.1 %; snake per bone 0.07 %, 2 units 5.2 %, one unit 8.4 % (the coil cannot be represented by one unit). Rest displacement at most 2.7e-6 m on all of them.

### T3 stretch (`tests\t3_stretch.py`)

Last control pulled 0.64 m: with Stretch the bendy tip stays on the control (0.0 m) and the bone grows from 3.0 to 3.52 m (1 unit) or from 1.0 to 1.55 m (3 units).
Without Stretch the tip stays where it was, 0.640 m from the control. Keep Volume off: the section radius at the middle stays 1.000 of rest; on: 0.923.

### T4 options and Auto segments (`tests\t4_options.py`)

160 combinations (units All / Per bone / 2 / 4; segments Auto / 5; handle Tangent / Absolute / Automatic; controls on/off; Stretch on/off; Keep Volume on/off; Keep Weights on/off, meaningless combinations merged).
Each: no error, bones = 2N+1 with controls (N bendy + N+1 controls) and N without, Stretch To count = N with controls and Stretch, rest displacement < 5e-7 m, vertex groups equal the new bendy bone names, weight sum per vertex unchanged. 0 failures.
Auto segments rule: unit length / thickness radius, rounded, clamped 2 to 32; no bound mesh: 8; a given Segment Length wins. The radius is the median distance of the vertices mainly weighted to the chain from its centre line.

| unit length | radius 0.02 | 0.05 | 0.1 | 0.25 | radius unknown |
|---|---|---|---|---|---|
| 0.25 m | 12 | 5 | 2 | 2 | 8 |
| 0.5 m | 25 | 10 | 5 | 2 | 8 |
| 1 m | 32 | 20 | 10 | 4 | 8 |
| 3 m | 32 | 32 | 30 | 12 | 8 |

Picked on the rigs: straight6 one unit 30 segments, per bone 5; s12 4 units 8 each; arms one unit per arm 19; per bone 5, 8, 7.

### T5 undo and redo, headless (`tests\t5_undo.py`)

Headless with the real undo system (`ed.undo` after pushing steps, operators called with `undo=True`): full dump (bones, parents, flags, bone settings, handles, collections, constraints, vertex groups with every weight, object list)
before and after one undo: 0 differences for convert (3 option sets), grow from a plain bone in Edit and in Pose Mode, and remove. Redo panel (undo, run again with other options, three times): the same dump as one clean run (0 differences, no duplicate bones, one shape object, 2 collections).
In the window the same holds through real Ctrl+Z / Ctrl+Shift+Z (T9). Operators remember their last settings: a script that calls the operator must set every option it cares about.

### T6 remove (`tests\t6_remove.py`, `tests\t_remove_rule.py`)

Convert then Remove: straight6 one unit gives 1 plain bone (rest 0.0 m); per bone gives 6 plain bones, connected, vertex groups = bone names, bent pose max difference to the original chain 0.0 m;
s12 with 3 units gives 3 plain bones; arms (both sides) 3 bones; branch 2 bones; removing only the middle one of 3 units keeps the 2 other units, their controls, both collections and 2 Stretch To.
No constraint, collection or shape object is left when everything is removed. Names lose `.bendy`, so a per-bone round trip gives `Tail`, `Tail.001` ... and not the original `Tail.001` ... `Tail.006`.
Selection rule cases (s12, 3 units, controls c0..c3, units u1..u3; Edit and Pose Mode give the same results): c1 alone: refused, nothing changed; c3 alone: refused; c0+c3 (not one unit): refused; nothing selected: refused; u2: u2 only (4 controls stay, the neighbours use them);
c0+c1: u1 only (c0 goes, c1 stays); c1+c2: u2 only; c1+c2+c3: u2 and u3; everything: all three, no constraint left. Mesh rest displacement after each case at most 7.2e-7 m.

### T7 plain Blender (`tests\t7_save.py`, `tests\t7_plain.py`)

Converted s12 (3 units), arms (per bone) and branch (one unit each) were saved with random control poses (rotation and location, so Stretch To works), reopened in plain Blender
(daily 5.4 alpha, the add-on not loaded: the operator class is absent) and evaluated: the vertices equal the ones saved from Bforartists, max difference 0.0 m. Same Blender version family only: an older release was not checked.
Not run for files with moved keys in plain Blender; the key move writes ordinary F-curves on ordinary pose bones.

### T8 register (`tests\t8_register.py`)

Two rounds of register and unregister, then a third: the add-on's menu entries (Armature, Pose), operator and panel classes and all handler lists equal the state before. The add-on adds no handler and no window-manager property.

### T9 live window (`tests\live_full.py`, `run_live.ps1`, `results\live_full.json`, `screens\live_*.png`, `logs\live_full.log`)

One window, real events, own process (`--factory-startup --enable-event-simulate`, private settings folder, self-quitting, watchdog on exactly that PID). Six window runs were needed to get one clean record; runs 1 to 5 exposed faults of the test script only.
Run 1 pressed G for the pull (G is Circle Select in the Bforartists keymap, W is Move); runs 2 and 3 pressed W; runs 4 and 5 dragged with the left button on the control (Tweak tool). None of the simulated events started a transform in this build (no modal operator, the control moved 0.0 m),
so the pull is done as the review's driver did it: set the pose and push an undo step. Run 6 only made the pull stronger for the picture. Run 1 is kept in `screens\live_run1_G_key\`, `logs\live_run1_G_key\`, `results\live_run1_G_key\`. No run wrote a crash file (`logs\window_runs.log`).
The final run (tentacle, 24 s), every step compared with the expected state after the dependency graph was evaluated:
1. Armature menu opened, picture shows Quick Bendy Bone, Grow Bendy Bone and Remove Quick Bendy Bone with icons (`screens\live_02_armature_menu.png`); the entry was picked with its accelerator key (a real key press): the operator ran (6 bones to 3).
2. Redo panel opened with a real click (`screens\live_04_redo_panel_open.png`: Units, Segments, Segment Length, Handle Type, Ease In, Ease Out, Follow Chain Curve, Controls, Control Length, Stretch, Keep Volume, Keep Weights). Real clicks: Units menu, Per Bone: 13 bones (6 bendy + 7 controls), 6 Stretch To, 6 groups (`live_06`).
3. Redo call as the panel makes it (`ed.undo_redo` with an undo push), Units: Number 2: 5 bones, 2 Stretch To, 2 groups.
4. Real Ctrl+Z gave the state before the operator (6 plain bones, Edit Mode); Ctrl+Shift+Z gave the Number 2 result; Ctrl+Z and Ctrl+Shift+Z again: same. No crash.
5. Pose Mode, last control moved and turned (set as above): the mesh moved and the picture shows the upper half bent smoothly (`screens\live_08_pose_mode_control_pulled.png`); Ctrl+Z took it back (mesh at rest again).
6. Remove Quick Bendy Bone: 2 plain bones, no constraint; Ctrl+Z brought the 5 bones back.
Not done by real events: the pull itself (see above), typing into number fields, the menu click by mouse (the accelerator key was used).

## Keys (new, review defect 3; `tests\t_keys.py`, `results\t_keys.json`)

Method: the plain chain is keyed (Euler and quaternion bones; keys on frames 1, 10, 20, 30; the first bone also gets location keys), the evaluated mesh is read at frames 1, 5, 10, 15, 20, 25, 30, the chain is converted with Units: Per Bone through the operator (`undo=True`), the mesh is read again.
"Keys not moved" is the same mesh against the mesh before when the keys are left where they are (the round 1 result: the mesh sits at its rest shape).

| rig | rotation mode | bones | mesh after vs before, max / mean mm | keys NOT moved, max / mean mm | old joints to new bone heads, max mm | F-curves on controls |
|---|---|---|---|---|---|---|
| straight6 | XYZ | 6 | 38.2 / 7.5 | 1373 / 294 | 0.0003 | 21 |
| s12 | XYZ | 12 | 24.1 / 5.8 | 1526 / 400 | 0.0009 | 49 |
| tentacle | XYZ | 6 | 17.1 / 3.2 | 990 / 217 | 0.0004 | 26 |
| tail | XYZ | 5 | 17.7 / 3.0 | 278 / 96 | 0.0002 | 22 |
| straight6 | QUATERNION | 6 | 38.2 / 7.5 | 1373 / 289 | 0.0003 | 27 |
| s12 | QUATERNION | 12 | 24.1 / 5.8 | 1526 / 394 | 0.0010 | 51 |
| tentacle | QUATERNION | 6 | 17.1 / 3.2 | 990 / 214 | 0.0004 | 27 |
| tail | QUATERNION | 5 | 17.7 / 3.0 | 278 / 95 | 0.0001 | 23 |
| arms (2 chains) | XYZ | 6 | 21.8 / 4.1 | 331 / 105 | 0.0002 | 25 |
| arms (2 chains) | QUATERNION | 6 | 21.8 / 4.1 | 331 / 105 | 0.0002 | 27 |

Reading (measured): every posed old joint of every keyed frame has a new bone head within 0.001 mm, so the key mapping itself is exact; no F-curve is left on an old name. The remaining 17 to 38 mm are the bendy curve itself: the old chain hinges at its joints, the new unit is a smooth curve between the joints
(straight6, where the key move is a pure rename, shows the largest value, 38 mm on a tube of 100 mm radius with joint angles up to about 30 degrees). That is not an error of the move, and it is small against the 278 to 1526 mm that lost keys cost.
How: the controls are chained like the old bones, so with W = rest(control)^-1 x rest(old bone) (a rotation about the shared joint) location' = W x location and rotation' = W x rotation x W^-1. Where W is the identity (straight6) the curves are only renamed, keeping their rotation mode, scale curves and modifiers;
otherwise rotation and location are sampled at every whole frame between the first and last key into quaternion and location curves (linear keys; the sampled curves are denser than the originals). Scale keys move only when W is the identity.
Merged units (Units: One, or a Number that is not the bone count): no keys move; the operator reports, for the straight6 example: "Keys on the replaced bones are NOT moved to the new bones and are lost: Tail.001, ..., Tail.006. Keys follow only with Units: Per Bone (one unit per old bone)".
Not moved, with a warning: scale keys where the rest frames differ, modifiers on sampled curves, keys on other properties of the replaced bone. Not looked at: NLA strips and actions other than the active one, drivers (warned about as before), keys of bones that hang on a converted chain.
Known side effect: a bone that hung on old bone i now hangs on the control at its position; at an inner joint that is control i+1, which also carries the key of old bone i+1, so such a child follows the next bone's keys too.

## Rest curve (new, review defect 7; `tests\t_follow.py`, `results\t_follow.json`)

Question: can the drawn bendy bone stay on the old chain? Measured first (round 1 numbers reproduced): S chain, 2 units, ease 1.0: the drawn curve is 51 mm (mean) and 112 mm (max) from the old chain, tube radius 100 mm.
Cause: a bendy bone with TANGENT handles is a cubic whose handle length was taken as 0.390464 x chord x ease (wrong model, corrected by the second review, see the top of this file). The tangents already follow the old chain (control tangent = direction of the old chain at the border), but handle length 1.0 cuts a half-sine hump (the peak is undershot by about a quarter).
What was tried: (a) set the ease per unit so the curve is closest to the old chain (`recipe.fit_ease`, two values per unit, 0 to 2): this is the shipped fix. (b) the B-Bone rest curve offsets (`bbone_curveinx/z`; measured: they move a handle sideways by the given value in metres in the bone's own frame, 0.1 gives 0.044 m at the curve): not used, because an offset moves the handle off the control's tangent line,
which puts a kink into the shared control (about 8 degrees in the example, computed, not measured in a window) that the ease does not. Control placement with the chain tangents was already what the recipe does.
Rule set after measuring (a first version that fitted every unit made 3 and 4 units worse): fit only a unit that covers two or more old bones (one straight old bone has no inner curve; fitting it only pulled the tilted tangents straight), only when ease 1.0 misses the old chain by more than 5 % of the chord, only when the best pair brings the error under 60 % of that, and never an ease at the end of its range (a coil).
The user's Ease In / Out scale the fitted value. Option "Follow Chain Curve" (on by default; off gives the round 1 recipe). It is not applied for Absolute / Automatic handles or without controls.
Measured with Segments fixed to 32 so the drawn polyline is a good picture of the true curve; "curve to old bones" is the old bones' polyline, "curve to tube centre" the ring centres of the tube; both are two-sided (curve to chain and chain to curve). Numbers: fit off > on.

| rig | units | curve to old bones, mean / max mm | curve to tube centre, mean / max mm | bent pose vs plain chain, mean / max mm | ease on (in/out) |
|---|---|---|---|---|---|
| s12 | 1 unit | 102.7 > 36.1 / 191.6 > 75.7 | 106.4 > 40.6 / 195.3 > 77.1 | 78.6 > 22.3 / 148.0 > 66.1 | 1.65/1.65 |
| s12 | 2 units | 51.0 > 11.0 / 112.2 > 28.6 | 55.2 > 15.7 / 112.2 > 29.4 | 8.1 > 8.6 / 15.6 > 23.6 | 1.25/1.45, 1.25/1.45 |
| s12 | 3 units | 7.7 > 7.7 / 22.9 > 22.9 | 9.5 > 9.5 / 24.0 > 24.0 | 3.4 > 3.4 / 9.0 > 9.0 | 1.0 (not fitted) |
| s12 | 4 units | 4.2 > 4.2 / 13.2 > 13.2 | 0.8 > 0.8 / 1.6 > 1.6 | 2.2 > 2.2 / 6.5 > 6.5 | 1.0 (not fitted) |
| s12 | per bone | 4.7 > 4.7 / 12.2 > 12.2 | 0.5 > 0.5 / 1.4 > 1.4 | 1.6 > 1.6 / 2.9 > 2.9 | 1.0 (not fitted) |
| tentacle | 1 unit | 47.8 > 16.8 / 89.6 > 37.9 | - | 38.2 > 8.5 / 74.9 > 23.8 | 1.70/1.70 |
| tentacle | 2 units | 25.0 > 6.8 / 52.8 > 27.8 | - | 4.6 > 4.2 / 12.0 > 14.1 | 0.95/1.75, 1.00/1.70 |
| tentacle | 3 units | 7.6 > 7.6 / 21.0 > 21.0 | - | 2.8 > 2.8 / 7.3 > 7.3 | 1.0 (not fitted) |
| tentacle | per bone | 8.0 > 8.0 / 18.5 > 18.5 | - | 2.8 > 2.8 / 5.5 > 5.5 | 1.0 (not fitted) |
| tail | 1 unit | 26.8 > 5.2 / 54.9 > 16.2 | - | 10.3 > 9.4 / 31.3 > 30.5 | 1.15/1.65 |
| tail | 2 units | 4.6 > 4.6 / 17.3 > 17.3 | - | 34.3 > 34.3 / 76.5 > 76.5 | 1.0 (not fitted) |
| tail | per bone | 4.3 > 4.3 / 10.0 > 10.0 | - | 1.3 > 1.3 / 3.3 > 3.3 | 1.0 (not fitted) |
| snake | 1 unit | 143.3 > 143.3 / 326.4 > 326.4 | - | 65.0 > 65.0 / 241.4 > 241.4 | 1.0 (not fitted) |
| snake | 2 units | 108.2 > 108.2 / 312.1 > 312.1 | - | 59.6 > 59.6 / 150.1 > 150.1 | 1.0 (not fitted) |
| snake | 4 units | 29.9 > 29.9 / 95.9 > 95.9 | - | 78.0 > 78.0 / 151.8 > 151.8 | 1.0 (not fitted) |
| snake | per bone | 15.9 > 15.9 / 39.3 > 39.3 | - | 0.8 > 0.8 / 2.0 > 2.0 | 1.0 (not fitted) |

A straight chain is not changed (straight6: identical numbers on 1 unit, 3 units, per bone). Reading: where the fit applies, the drawn curve gets 2.8 to 5 times closer to the old chain (mean), and the bent pose against the plain chain improves on one unit (s12 78.6 to 22.3 mm, tentacle 38.2 to 8.5 mm).
Costs, measured: with 2 units the bent pose against the plain chain is slightly worse at the maximum (s12 15.6 to 23.6 mm, tentacle 12.0 to 14.1 mm), and on one unit of s12 the largest section angle rises from 3.22 to 4.52 degrees (ease 1.65 turns the ends harder). The drawn curve itself is never farther from the old chain in any case.
A coil (snake) cannot be followed by a cubic with a handle on the control's tangent at any ease: more units are the answer there (per bone: 15.9 mm mean). Not tried: a curve fitted with free handles (not on the control tangent): it would follow better and put a kink into every shared control.

## Launcher (`launch_user_window.ps1`, `tests\launch_user.py`)

`-File tentacle | tail | snake | arms` (built from the meshes of the mesh track with a plain chain bound by automatic weights, `blend\*.blend`; also `s12`, `straight6`, `branch`, or a path). `-DryRun` prints only. `-SelfTestSeconds N` starts the window, waits N seconds after the file is ready, writes `logs\launcher_selftest_<file>.json`,
takes a screenshot to `screens\launcher_<file>.png` and quits; a watchdog stops exactly the PID the launcher started (N + 45 s). No splash screen: Bforartists shows the splash over a file given on the command line only when the settings folder has no `userpref.blend`; the launcher writes one into its own settings folder first (headless, once).
Self-test once per file (tentacle, tail, snake, arms; then snake and arms again after the view framing was fixed): status `ok` each time, add-on registered, Edit Mode, chain selected (arms: left arm, X-mirror on), sidebar open on the Item tab; the pictures show no splash.
Seen in the pictures and fixed: the arms and the snake were framed on the selection only (the right arm out of frame, the coil seen edge-on); the view now frames all bones and looks from above at a flat coil.

## Questions

### Q1: does the Puppet Pose automatic map accept a converted rig? (`tests\q1_puppet.py`, `results\q1_puppet.json`, from round 1, not re-run)

Run: the prototype's `auto_map` on an in-memory copy of a plain Mixamo-style biped (25 bones, the file is never saved), then on the same biped converted (Quick Bendy Bone with one unit per bone; one unit per chain).
The map is built from DEFORM bones and their deform parents. In a converted rig the bendy bones hang on controls (not deform), so the deform hierarchy falls apart:
- plain biped: 30 joints, chest found, leg and arm branches, foot pins.
- converted, one unit per bone, map on the deform bones as it reads them: it runs without an error but finds 17 roots, 49 "joints", no chest, no limbs, no pins. Not accepted (silently wrong).
- the same rig, map on a skeleton made from the CONTROLS (one proxy bone from a unit's head control to its tail control, parent taken from the control hierarchy): the same 30 joint names (apart from `.bendy`), chest, limbs and foot pins found. So the controls and their parent chain carry the skeleton.
- one unit per chain: elbows and knees are no longer joints; a skeleton read from it has 9 joints and no chest. A pose tool needs one unit per joint-to-joint bone to keep the joints.
Answer: a full-body pose tool on a bendy rig should read the skeleton from the controls (their heads are the joints, their parent chain is the hierarchy) and drag the controls, not the bendy bones. The prototype's own map code was not changed. The review of round 1 read this and agreed; neither re-ran it.
Not checked: `check_map.py` itself (it needs a map whose names are the rig's pose bones), the solver on a converted rig.

### Q2: Auto segment rule and B-Bone cost (re-run in round 2)

Cost (`tests\q2_cost.py`, `results\q2_cost.json`): 20 000 vertex tube, weights by ring, every control (or bone) gets a new small random rotation, time of `view_layer.update()` plus the evaluated depsgraph (all CPU), median of 50, headless:

| rig | median ms per update |
|---|---|
| plain chain 1 / 10 / 50 bones | 0.15 / 0.20 / 0.32 |
| bendy, 1 unit x 8 / 16 / 32 segments | 0.24 / 0.22 / 0.24 |
| bendy, 10 units x 8 / 16 / 32 | 0.30 / 0.33 / 0.37 |
| bendy, 50 units x 8 / 16 / 32 (101 bones) | 0.54 / 0.58 / 0.61 |
| 50 x 32 with the Armature modifier off | 0.40 |

Run to run noise is several tenths of a millisecond (round 1 read 0.4 to 1.6 ms for the same cases while other work ran on the machine), so segment counts 8 to 32 cannot be told apart; the whole cost is under 1 ms for 50 units of 32 segments here.
Inferred: cost is no reason to limit segments. Not checked: the GPU side, meshes with many more vertices, the viewport redraw.
Segment rule (`tests\q2_segments.py`): one 1 m unit bent 90 degrees into a quarter circle, largest distance of the section centres from the true arc: 2 segments 37.7 mm, 4: 9.8, 8: 2.6, 10: 1.7, 16: 0.8, 25: 0.4, 32: 0.3 mm
(about 1 / segments squared, the same for radius 0.1 and 0.04 m). Neighbouring sections never turned more than the ideal 0.46 degrees: the segments blend smoothly, so the segment count buys accuracy of the curve, not smoothness.
Pinching of the section on the inside of the bend (smallest section radius against rest): 0.962 at 2 segments, 0.990 at 4, 0.998 at 8.
The shipped rule (a segment as long as the radius) gives about 10 segments for a 1 m unit of radius 0.1: error 1.7 mm for a 90 degree bend, 1.7 % of the radius. In general the error of a 90 degree bend is then about 0.15 x radius x (radius / unit length),
and the rule only over-spends on thin long bones (clamped at 32). It does not know the bend the artist will pose; 8 is the fallback without a mesh.

### Q3: see `NATIVE_NEEDS.md` (items 16 to 18 are new in round 2).

## What was not checked

- A chain inside a Rigify-generated rig; drivers and constraints that point at the old chain bones (the operator only warns); NLA strips and actions other than the active one when moving keys; keys of bones that hang on a converted chain.
- Keys on merged units (Units: One / Number): not moved by design; scale keys on a unit whose rest frame differs.
- Any Blender older than the daily 5.4 alpha used for T7; the add-on info says 4.2 as the minimum but only 5.4 was run. Moving keys through the legacy `action.fcurves` interface (Blender before 4.4) is written but was not run.
- A pull of a control by simulated mouse events (none starts a transform in this build); typing into redo-panel number fields; Alt+click editing of all selected bones in the sidebar rows; the menu entry picked by mouse click.
- Plain Blender reading a file with moved keys; T7 was re-run in round 2 only for rest and a bent pose of converted files.
- Two armatures sharing a mesh; a mesh in Edit Mode while converting; vertex groups on lattices or curves; the look of the control shapes at different zoom, the bone colours in the theme, B-Bone display in all draw modes.
- The Puppet Pose solver on a converted rig, `check_map.py`. Q1 was not re-run.
- The maintainer's own settings (all runs used factory settings).

## Known limits of the recipe

- A chain is found through the Connected flag or a head within 0.2 % of the parent's length from the parent's tail; chains with larger gaps are split.
- At a branch the straightest child continues the chain; the other child starts a chain of its own and hangs on the nearest new bone (a control wins a tie). One unit per chain hides branches inside the unit. A chain that hangs on another converted chain does not get its keys moved.
- Controls are chained (a control is the child of the previous one), so turning one control carries the ones behind it, like an FK chain.
- Absolute and Automatic handle types are worse than Tangent with controls placed on the borders (T2). Follow Chain Curve works only with Tangent handles and controls.
- Keys follow only with one unit per old bone; where bones are merged the keys of those bones are lost (warned by name).
- The menu entries are appended at the end of the Armature and Pose menus.
