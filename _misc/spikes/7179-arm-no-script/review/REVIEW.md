# Independent review of #7179: an arm rig with no script in the file

Programs: Bforartists 5.3.0 (Blender 5.4.0 Alpha core, build of 8 December) and plain Blender 5.4.0 Alpha (daily 4fbd8b2332fd). Both only headless, `-b -Y --factory-startup --python-exit-code 1`, scripts auto-run off, private settings and temp folders inside `review/`. No window, no GPU. All scripts below were written for this review; none of the builder's tests was re-executed. Paths are relative to the work folder. "Deform residual" in this review = largest distance of the head or the real tail of the 8 deform bones (mm) and largest rotation difference (deg), before against after; "verts" = largest distance of the 234 evaluated mesh vertices (mm).

## 1. Verdict

**Ready with warnings for the hands-on.** The file itself meets the done criteria of the issue: in plain Blender with auto-run off it opens with no error, `autoexec_fail` is false, there is no text block, all 6 drivers are valid (the 3 scripted ones are simple expressions), and on 12 states of my own (half parent blends, root moved and turned, twisted FK, IK/FK blends) Bforartists and Blender agree to 0.0 mm on bones and vertices. The generic operators really read only the rig description and survive a rename of every bone. But the operators have defects the builder's tests could not show, and two of them will be hit in the hands-on as `TRY_ME.md` is written: (a) after posing the spine (step 5) the Rig panel is empty, and with any arm bone other than the hand control active the parent menu reads "Parent: ?" with one item "0"; (b) pressing "Switch to IK (keep pose)" while already in IK throws the arm 437 mm. With auto-key inside an existing animation, the frames before the switch drift by up to 92 mm (IK/FK) and 320 mm (parent). A user-made right arm (Symmetrize) copies the description ids and the snap then moves the left hand 885 mm. A small patch (`review/code_patched/bfa_rig_ops.py`, 32 changed lines) fixes (a), (b), the copied-id case and two smaller faults without changing any other number; I suggest the hands-on uses it. The answer to question 3 should read "yes for single static poses on this rig", not "yes on this rig".

## 2. Holds (reproduced)

| claim (BUILD_REPORT / EXPRESSIONS) | builder | review | method |
|---|---|---|---|
| file content | 17 bones, 8 deform, 11 constraints, 6 drivers, 0 texts, 0 actions, 0 custom shapes | same in both programs | `scripts/r1_open_check.py`, `results/r1_*.json` |
| auto-run warning after open | False / False | False / False; log has only the known "newer binary" line | r1, `logs/r1_*.log`, `logs/r2_*.log` |
| drivers valid, scripted ones simple | 6 valid, 3 simple | 6 valid (driver flag, data path resolves), 3 of 3 simple | r1 |
| description ids unique, references resolve | 15 ids, 20 references, ok | 15 ids (13 bones, 2 parts), 21 reference fields (I also count `bfa_rig_pin`), 0 duplicates, 0 unresolved | r1 |
| Bforartists = plain Blender | 9 states, 0.0 mm | 12 other states, bones 0.0 mm, vertices 0.0 mm, matrix elements 0.0 | `scripts/r2_states.py`, `results/r2_compare.json` |
| parent weights driven by the enum | [1,0,0] [0,1,0] [0,0,1] | same, both programs; a float 0.5 / 1.5 put in from a script gives [0.5,0.5,0] / [0,0.5,0.5] in both | r2 states r08 to r10 |
| enum property readable in plain Blender, 3 items | min 0, max 2, WORLD/CHEST/HIPS | same; RNA reads the value as the identifier `'WORLD'`, i.e. it is an enum to the UI; the Custom Properties panel code draws it with `layout.prop(bone, '["parent"]')`, so a dropdown is expected (inferred, not seen) | r1, `parent_rna_value`, `custom_props_panel_pose_mode` |
| `**`, `%`, `//` run through restricted Python with auto-run off | 4 cases | confirmed by code and test, both programs: `USE_BYTECODE_SECURE` is defined unconditionally (`source/blender/python/intern/bpy_driver_bytecode.hh`), the whitelist admits `BINARY_OP`; values 0.09, 0.05, 1.0, 1.231; no auto-run warning | `scripts/r4_expr_one.py`, `results/r4_expr.jsonl` (one program start per expression) |
| `min`, `max` are simple | yes | yes (`expr_pylike_eval.cc`, special cases for `min`/`max`, any number of arguments); `max(v)` with one argument accepted | r4 |
| variables are single precision (inferred by the builder) | `v == 0.3` false | reproduced, and confirmed in code: `DriverVar::curval` is a `float` (`DNA_anim_types.h`) and `driver_get_variable_value` returns float | r4, code reading |
| a property written from Python needs an update tag | yes | yes in both programs; a frame change does not refresh it either | `scripts/r8_tag_probe.py` |
| snap IK to FK | at most 0.00119 mm, 0.0 deg | 4 other poses (above head, behind back with pole sideways, out of reach, torso + root moved with the hand on Chest): at most 0.00098 mm, 0.0 deg, verts 0.00135 mm | `scripts/r3_operators.py` group A |
| snap FK to IK, bend only | 0.04738 mm | 0.04738 mm with the builder's metric, 0.0114 mm with real tails, verts 0.0122 mm | r3 group B |
| twist case | 22.27 deg, per bone 22.27 / 9.77 / 3.72 / 1.86 | 22.27 deg, same per bone | r3 group B |
| parent switch keep-pose | hand at most 0.00107 mm | 18 switches (all 6 pairs at ik 1, 0.5, 0; torso posed, root moved 0.36 m and turned 45 deg): hand 0.00107 mm, 0.0 deg; deform 0.00115 mm; verts 0.00137 mm | r3 group D |
| keys on the object's action only | yes | yes: all F-curve paths start with `pose.bones[`, no animation data on the armature data, the mesh object or the mesh | r3 group F |
| survives a rename | by design | every one of the 17 bones renamed: drivers and Armature targets follow, snap and parent switch give the same numbers as before | r3 group H |
| operators module also runs in plain Blender | not claimed | 399 numbers of r3 identical in both programs | `results/r3_blender.json` |
| hops | 4 with the switch, 3 without, 0 over 4 | 4 / 3 / 0, same worst path (ends at `root` through the Armature constraint); `arm_noscript_zero.blend` 3 | `scripts/r5_hops.py` (own count from the rule text) |
| launcher | parser and `-DryRun` | 0 parse errors (508 tokens); 4 dry runs (`-Plain`, `-File zero`, both) exit 0, no `session` folder created | `scripts/r7_launcher_check.ps1`, `logs/r7_launcher.log` |
| records | no paths, names, process words | none found in `BUILD_REPORT.md`, `EXPRESSIONS.md`; 29 sampled numbers all trace to a result file (two only as rounded values); "134.6 / 410.8 mm" recomputed from `results/t2_bfa.json`: 134.63 / 410.84 | grep, recomputation |

## 3. Changes (claims that are wrong, overstated or unproven)

1. **Upper arm twist is not lost.** BUILD_REPORT 2: "Turning the forearm or the upper arm about its own axis in FK is lost when you snap to IK." Measured: upper arm twist alone (35 deg) gives 0.0 deg; hand twist alone 0.0 deg; forearm twist alone (25 deg) gives the full 22.27 deg (shown on `DEF-upper_arm.L`, because the IK chain turns the whole plane to keep the elbow and wrist in place). An elbow bent sideways (Z 20 deg) gives 26.4 deg. "A limit of the rig recipe, not of the operator" holds only under the rule "positions first": turning the pole by hand (360 steps of 1 deg) brings the worst bone down to 13.46 deg at a pole turn of -10 deg, but the elbow then moves 17.0 mm (r3 group C). The operator picks the position-exact end of that trade.
2. **Not all 8 "blocked" expressions raise the auto-run warning.** EXPRESSIONS.md: "8 are blocked: value stays 0, the driver is marked invalid, and Blender sets its auto-run warning." Measured one program start per expression: `v ^ 2` and `v[0]` pass the bytecode check and fail as ordinary Python errors (`TypeError`), invalid, value 0, **no** warning; they would fail with auto-run on as well. The 5 others I ran (`v.x`, `self.location.x`, `math.sin(v)`, `(lambda: 1)()`, `noise.random()`) are refused by the check and set the warning; `bpy.context.scene.frame_current` was not run (by code reading it is refused the same way: attribute access is not on the whitelist). The builder's single-process run could not separate them because the flag stays set.
3. **The slider's default is 0, not 1.** BUILD_REPORT 3.1: "`ik` (float 0..1, default 1)". The value is 1.0, but the stored UI default is 0.0 (`id_properties_ui("ik")`, both programs). "Reset to Default Value" on the slider therefore puts the arm in FK. Cause: the builder calls `ui.update(min, max, description)` without `default`.
4. **"Straight FK arm" was not straight.** BUILD_REPORT 3.4 row "FK to IK: straight FK arm ... 0.00091 mm". That pose is the rest pose, whose elbow is bent 6.3 deg. A really straight FK elbow gives 13.83 mm and 3.44 deg on the deform bones, verts 13.9 mm (section 4, D4).
5. **The residual metric is not head and tail.** BUILD_REPORT 3.4: "largest head or tail difference". The test compares the head and a point 1 m along the bone's Y axis. With real tails the FK to IK numbers are about 4 times smaller (0.0114 mm instead of 0.0474 mm). Harmless direction, but the sentence is wrong.
6. **Auto-key works for one key only.** BUILD_REPORT 2 and 3.4: the changed controls and the switch get keys; replay 0.0 mm. Inside an animation (all controls keyed at frame 1, switch at frame 10) the switch frame is exact (0.0005 mm), but the frames before it drift: Switch to FK, verts up to 92.5 mm at frame 6; parent World to Chest, up to 320.3 mm at frame 9 (r3 group F). Cause: only the current frame is keyed. The `ik` key interpolates (Bezier) from 1 to 0 and the FK keys from the old to the new rotation; the `parent` key is Constant, but the hand's location and rotation keys interpolate between values meant for two different spaces. The builder's replay had no earlier keys, so it could not show this.
7. **"Snap, then move the slider. No jump."** (BUILD_REPORT 2). "Switch to IK (keep pose)" pressed while already in IK: deform 437 mm, 60 deg, verts 471.5 mm (it snaps from the hidden FK controls). From a half blend (`ik` 0.5): to FK 44.9 mm (the blended chain is not rigid, FK cannot reproduce it), to IK 243.5 mm / 39.9 deg, verts 317 mm (FK to IK reads the FK controls, not the visible pose).
8. **Panel check covered one active bone only.** BUILD_REPORT 3.4 (`t3b_panel.py`): "draw() runs in all three dropdown states ...". It ran with `ik_hand.L` active only. With `fk_forearm.L`, `ik_arm_pole.L`, `root` or a deform bone active, the menu label is "Parent: ?" and the menu holds one item "0" (picking it sets World); calling it with `space='HIPS'` fails with a TypeError. With a spine bone active the panel draws nothing at all. `TRY_ME.md` step 5 (pose the spine, then open the menu) hits this.
9. **Question 3, "On this rig, yes."** Holds for single static poses with the hand control active. With items 6 to 8 and D4 to D6 below, "yes with known faults" is the fair wording.

## 4. Defects the builder's tests did not show

| # | defect | measurement | where | patched |
|---|---|---|---|---|
| D1 | parent menu items come from the active bone, not from the control with the follow property | items `[('0','0')]`, label "Parent: ?", `switch_parent(space='HIPS')` TypeError, with 4 of 6 tried bones active | `_space_items` | yes |
| D2 | spine bone active: panel empty; `switch_ikfk` polls true for a part without switch and raises `KeyError 'bfa_rig_switch_bone'` (also on `arm_noscript_zero.blend` from the operator search) | traceback in `logs/r3_bfa.log` | `_Base.poll`, `active_part` | yes |
| D3 | "Switch to IK" while already in IK moves the arm | 437 mm, 60 deg, verts 471.5 mm | `switch_ikfk.execute` | yes (no snap when the switch already has the asked value) |
| D4 | the IK arm can never straighten past its rest bend: `ik_min_x = 0` is relative to the rest pose, which is bent 6.3 deg; the IK elbow stays at 6.316 deg even with the hand far out of reach | FK to IK with a straight FK elbow 13.83 mm / 3.44 deg (elbow 13.8 mm off, wrist 0.76 mm short); bent 0.5 deg: 12.7 mm / 3.17 deg; 3 deg: 7.3 mm / 1.80 deg; 10 deg and more: exact | recipe `arm.json` pose limits | no (needs a rebuild; suggestion: `ik_min_x` = minus the rest bend) |
| D5 | the straight-limb branch of the pole rule uses an armature-space vector as a world-space direction (and the rest distance in armature units) | straight FK elbow, object turned 90 deg and scaled 1.5: 77.1 deg, verts 110.6 mm | `do_snap_fk_to_ik` | yes (armature space throughout): 3.44 deg, verts 20.8 mm (the rest is D4, scaled 1.5) |
| D6 | Symmetrize (or Duplicate) copies the `bfa_rig_*` properties, so 5 ids exist twice and the right controls claim the left part; the operators silently mix both arms | `Snap IK to FK` on the left arm moves `ik_hand.L` to the right FK hand: 884.9 mm off | `Desc` (first id wins), `controls()` | yes (operators refuse, panel says why); the format needs a rule for copied ids |
| D7 | auto-key inside an animation | 92.5 mm (IK/FK) and 320.3 mm (parent) on the frames before the switch | `key_channels`, `key_property` | no (design: key the old values on the previous frame, or offer it) |
| D8 | from a half IK/FK blend there is no keep-pose switch | 44.9 mm (to FK), 243.5 mm (to IK) | design | no |
| D9 | `ik` UI default 0.0 (change 3) | | builder | no |
| D10 | the operator's own report ("residual x mm") measures the control against its wanted matrix, not the result | reports 0.0002 mm in the straight-elbow case where the deform bones are 13.8 mm off | `finish` | no |
| D11 | the description is visible and editable in Bone > Custom Properties outside Pose Mode: 13 `bfa_rig_*` fields on `ik_hand.L`; editing an id breaks the snap without a message | read back from the panel's draw code | format | no |

Not a defect: the operators on `arm_noscript_zero.blend` snap correctly (both directions); the parent switch is absent there as intended.

## 5. Code reading

- **Reads only the description: yes.** `bfa_rig_ops.py` holds no bone name, no `"ik"`/`"parent"` literal and no recipe knowledge; it uses 17 `bfa_rig_*` fields. The IK target comes from `bfa_rig_ik_target`, the pole from `bfa_rig_role == "pole"`, the chain around the pole from `bfa_rig_index` +-1 (two-bone limbs only, as reported). Hidden assumptions: one FK control per joint (a dict keyed by `bfa_rig_joint`; a second control on the same joint silently replaces the first, which is how D6 picks the wrong arm); the first bone wins on a duplicate id; a part without switch falls back to "the only part with a switch" only when the active bone has no part.
- **Asymmetry:** IK to FK copies the visible deform pose; FK to IK copies the FK controls. They agree only at the ends of the slider (D3, D8).
- **Naming:** the operator `bfa_rig.snap_ik_to_fk` is labelled "Snap FK to IK" and `snap_fk_to_ik` "Snap IK to FK". The ids name the direction of the data, the labels the bones that move. The report's tables use the id sense, `TRY_ME.md` the label sense. Worth aligning before the add-on.
- **UI conventions:** every operator button has an icon (`BONE_DATA`, `CON_KINEMATIC`, `SNAP_ON` twice, `CON_ARMATURE` on the menu); the panel title "Rig" and the one label have none; no checkbox; plain words. The two switch buttons share one icon.
- **Builder:** the 82 added / 2 removed lines match; each change block carries a `# 7179:` mark, except `import random` and `report["description_ids"]` (small). The unchanged copy `code/build_rig_unchanged.py` is identical to `src_from_engine_trial/build_rig.py`.
- **Launcher:** parses; dry run writes nothing. The first-run settings save starts the program without `-Y` (no file is loaded, harmless). In `-Plain` mode `code/launch_user.py` still runs at start (it selects the rig and enters Pose Mode), so the plain window is not quite "as any Blender user would find it"; harmless.
- **Records:** no local paths, names or process words in `BUILD_REPORT.md` and `EXPRESSIONS.md`. The F5 sentence on other Euler orders has no result file (the report says so). The "not checked" list is honest but misses the items in sections 3 and 4.

## 6. Patch

`review/code_patch/bfa_rig_ops.diff` (against `code/bfa_rig_ops.py`, made with LF line ends; the file itself is CRLF), applied to the copy `review/code_patched/bfa_rig_ops.py`. Every change carries a `# REVIEW:` comment. Re-run: `scripts/r3_operators.py` and `scripts/r6_symmetrize.py` with the patched copy (`results/r3_bfa_patched.json`, `results/r6_symmetrize_patched.json`).

| case | before | after |
|---|---|---|
| parent menu with `fk_forearm.L`, pole, `root`, `DEF-hand.L` active | 1 item "0", "Parent: ?", HIPS fails | 3 items, "Parent: Chest", HIPS works, hand 0.0007 mm |
| spine bone active | panel empty; Switch raises KeyError | arm panel shown; switch and parent work |
| `switch_ikfk` on the no-driver file | KeyError traceback | operator unavailable (poll false) |
| Switch to IK while in IK | 437 mm, 60 deg | 0.0 mm (nothing done) |
| straight FK elbow, object turned 90 deg, scale 1.5 | 77.1 deg, verts 110.6 mm | 3.44 deg, verts 20.8 mm (D4 remains) |
| after Symmetrize (copied ids) | left hand 884.9 mm off, right controls written | operators refuse; nothing moves; panel label "Bones share description ids (copied bones?)" |
| all other r3 numbers (382) | | unchanged within 0.001 deg |

Not patched: D4 (recipe, needs a rebuild), D7, D8 (design), D9 (one line in the builder: pass `default=pr["value"]` to `ui.update`), D10, D11.

## 7. Not checked

- Anything in a window: the panel and the dropdown on screen, the launcher start, the Rig tab selection, Ctrl+Z after the operators, the properties panel's own update of the drivers (code reading only: `rna_property_update` tags the object).
- F5 twist sweep and F9 weights were not re-run; the build was not re-run (the delivered files were used as they are).
- The census beyond the 18 expressions I ran; driver types and variable types were not re-run.
- A real second arm as its own part (only the Symmetrize copy, with the deform and mechanism collections hidden, so 5 bones were copied).
- The patched module in plain Blender (the unpatched module gave identical numbers in both programs).
- Speed, other bodies, older Blender versions.

## 8. Files written (all in `review/`)

- `REVIEW.md` (this file)
- `run.sh` (headless runner, private folders), `r4_run.sh` (one start per expression)
- `scripts/r0_probe.py`, `r1_open_check.py`, `r2_states.py`, `r2_compare.py`, `r3_operators.py`, `r3b_straight_probe.py`, `r4_expr_one.py`, `r5_hops.py`, `r6_symmetrize.py`, `r7_launcher_check.ps1`, `r8_tag_probe.py`
- `results/r1_bfa.json`, `r1_blender.json`, `r2_bfa.json`, `r2_blender.json`, `r2_compare.json`, `r3_bfa.json`, `r3_blender.json`, `r3_bfa_patched.json`, `r3b_straight.json`, `r4_expr.jsonl`, `r5_hops_arm_noscript.json`, `r5_hops_arm_noscript_nospaces.json`, `r5_hops_arm_noscript_zero.json`, `r6_symmetrize.json`, `r6_symmetrize_patched.json`, `r8_tag_bfa.json`, `r8_tag_blender.json`
- `logs/*.log` (one per run)
- `code_patch/bfa_rig_ops.diff`, `code_patched/bfa_rig_ops.py`
- `userres_bfa/`, `userres_blender/`, `tmp/` (settings and temp folders of the runs)
