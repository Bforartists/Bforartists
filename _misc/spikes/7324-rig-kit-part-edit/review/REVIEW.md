# Review of #7324: Part Edit (make a drag-and-drop rig part from an armature)

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core). Headless runs `-b -Y --factory-startup`, GPU never initialised. Live runs: real windows, one at a time, `--factory-startup --enable-event-simulate`, private settings and temp inside this folder, self-quitting, a watchdog on the started PID only, OpenGL and Vulkan. Plain Blender: the daily 5.4.0 alpha, headless `-b -Y`. The reviewer's own test armatures (`tools/make_rv_parts.py`, never seen by the builder): a three-bone finger with a curl control, a two-segment wing with six feather bones, a quadruped hind leg of three segments plus a toe with an IK of three and a pole, a neck and head with a look target. Paths below are relative to this review folder; `..` is the work folder.

## 1. Verdict

**Ready for the maintainer's hands-on, with warnings.** The acceptance question, "can an artist make a part without code", holds: on a hind leg the builder never used, every step was done with simulated clicks and keys on both backends (22 of 22 checks each, including Set as Plug and Add Socket Here as real button clicks): Make Part, fix the first guess, rename, add, remove, rebind, plug, socket, Mark as Part, the tile, Test, drop, adjust, Build, pose. The contract is readable and forward-safe for unknown fields, and plain Blender poses a built rig exactly.

The refit is right only when the part is dropped with its own proportions, and it fails in four places:
- An exactly straight limb comes out turned 14 to 106 degrees at rest. Patched here.
- Bones that hang off the chain (feathers, far controls) drift 11 to 62 degrees from their segment when the shape changes.
- A rig cut from Rigify sits up to 12.1 mm off at rest. The cause is found, and a trial fix brings it to 0.001 mm (not patched).
- Fixed-size control shapes scale with distorted bone lengths.

Three defects reach the artist quickly, and two of them are patched here:
- A part named "Arm", "Leg" or "Spine" takes the shipped part's id and breaks the shipped part's next drop. Patched.
- Duplicate to edit followed by Cancel leaves an armature behind. Patched.
- On the dog the drop found no leg and laid the five joints across the whole body (448 cm). Not patched.

## 2. Holds (builder's claim, then the reviewer's number)

| Claim | Builder | Reviewer |
|---|---|---|
| Make a part from scratch by mouse, the tile is in the shelf at once (P1) | 11/11, both backends | 22/22 per backend on the hind leg. Shelf yellow pixels 124 to 161 at once (`results/live/dog_*.json`) |
| Ctrl+Z steps back an edit inside the mode | P13 pass | A rebind dragged onto the wrong bone end is put back by Ctrl+Z (check D, both backends) |
| Built part at rest | IK at rest 0.004 mm (arm) | Hind leg built on the dog by Test, adjust and Build: deform bones 0.0 mm from rest. All four reviewer parts and the hand arm, in every placement case: 0.000 to 0.003 mm, except the cases in section 3 |
| Mirror to the other side | right side is the mirrored refit | All five parts mirrored: rest 0.0 mm, names flip (`results/h2_refit.json`) |
| Name taken: whole part takes `.001` | stated | Second copy gets `.001`. Its constraints and drivers point at its own bones, with 0 cross references |
| Contract versioned, newer version refused with a sentence | not tested | Drop: "this part was made by a newer version of the kit (contract version 2)", reported by the drop operator. Unknown fields survive read, Part Edit and Done |
| Three shipped parts expressible, finder data equal | T1 15 checks | Shipped Arm, Leg and Spine, the four builder test parts and the reviewer's first guesses all validate with 0 errors (`results/h11_contract.json`) |
| Rebuild in place from the part stored with the rig | 0.0 mm | The library file was replaced by garbage after the build. Adjust (`refit.rebuild`) still moved all 9 bones, hock 0.0 mm from the new joint. It reads only the stored frames (`results/h12_library.json`) |
| Save to Library never overwrites without asking | dialog | The second save, without the question, writes nothing: "hind_leg.blend already exists. Nothing was written." |
| Plain Blender poses the built rig identically (P11) | 7/7 | Hind leg rig on the dog: five poses, bone matrices 0.0 mm and 0.0 degrees, mesh 0.0 mm, poses move the mesh 51 to 117 mm (`results/h9_compare.json`) |
| Pole off the arm plane on A-posed bodies, IK to FK snap 0.17 to 4.0 mm | measured, cause guessed | Cause confirmed. The pole's weights are 43 % upper arm, 43 % forearm and 13.5 % hand segment. The hand segment is 19.4 degrees out of the arm plane on the female, 10.1 degrees on the male and 0.6 degrees on the light biped. Evaluated from the two arm segments only, the pole is 0.0 mm off the plane. With the pole put in the plane and refitted, the snap goes 4.002 to 0.019 mm on the female, 2.596 to 0.007 on the male and 0.172 to 0.021 on the light biped, the recipe's level. The artist sees nothing at rest, and a hand 3 to 4 mm off after an IK to FK snap (`results/h8_pole.json`) |
| #7288 adjust mode unaffected | full set | Reviewer's short set (kit switch, two bare arms, hand-end drop to adjust and Cancel, spine, leg on the hip ring, posed deformation): 8/8 on OpenGL and Vulkan |
| Register and unregister | not checked by cycle | Register, open, unregister, register, open, unregister, register: no error. Keymap items 9, load and undo handlers 2, timer and properties back to the same counts each cycle (`results/h13_register.json`) |
| Tile without GPU offscreen | plain Python PNG | Mark as Part ran headless and wrote the PNG and the custom preview |

## 3. Changes (claims that are wrong, overstated or unproven)

1. **"The joints land on the placed joints to 0.00 mm."** This is true by construction. A joint's bone end is a segment origin, so it lands exactly in every case: 0.00001 to 0.00012 mm in 33 builds, including a scaled target rig. It says nothing about the quality of the refit.
2. **"Bones off the chain (poles, controls, twist bones) keep their offset in the frame, scaled with the segments."** This holds only near the part's own shape. "Carried" below means the distance from where the bone's own segment would carry it.

   | Part | Bone | One segment stretched 2x | Bend increased by 90 degrees |
   |---|---|---|---|
   | Wing | feathers | 29 to 108 mm from carried | turned 11 to 21 degrees against their segment |
   | Wing | fold control | | turned 39 degrees |
   | Wing | outer wing bone (on the chain) | | rolled 18.4 degrees: roll is blended at the bone's head |
   | Hind leg | knee pole | 140 mm | 278 mm and 62 degrees |
   | Neck | look target | 209 mm | 287 mm |

   Cause: a point far from the chain takes weight from every segment, and the parenting is ignored. The IK hand, the foot control and the twist bone are 0 mm in every case.
3. **"Custom shapes (scaled)."** A fixed-size shape scales with the blended bone length, not the segment's. The finger's curl shape, scale 0.03, became 0.0285, and 0.0418 (+39 %) while its own segment did not change.
4. **"Not checked on a limb that is exactly straight."** It fails. A straight arm placed straight in another direction comes out turned about itself at rest, with the IK on: 38, 14 and 106 degrees, the twist bone up to 19.2 mm off. Cause: the pole fit measures only the tails, which do not move with the pole angle on a straight chain. **Patched** (section 6).
5. **"3 constraints point at `root` and keep the name."** There are 5: the 3 direct ones and 2 parent-switch Armature constraints, each with 5 targets outside the cut (`root`, `torso`, `ORG-spine`, `ORG-spine.003`, `ORG-spine.006`).
   - In a new rig all 5 are invalid.
   - Each evaluation prints about 195 lines of `Could not find op_from ... 'root'`.
   - If the target rig has a bone called `root`, the 3 direct ones bind to it without a word.
   - Mark as Part and validation say nothing. `extract_armature` counts them, but only into `LAST` for the tests.
   - A display line `VIS_thigh_ik_pole.L` sits 844 mm off at rest (display only, not traced).
6. **"The 12 mm was not diagnosed further."** The cause is found (`results/h3_leg.json`). The refit moves each point by its own blend of frames. It keeps points that lay on top of each other, but not equal orientations between separate bones, nor aim lines. Three mechanisms:
   - **Copy Rotation between two separate bones.** `MCH-heel.02_roll1.L` copies `foot_heel_ik.L` in pose space. The two were parallel at rest and are 5.39 degrees apart after the refit. The rotation runs through the roll chain into `MCH-thigh_ik_target.L`, then `ORG-foot`, then `foot_tweak`, then `DEF-shin.L.001`: 12.1 mm.
   - **Damped Track off its target.** `MCH-thigh_ik_swing.L` ends 1.51 degrees off its target.
   - **Connected toe.** `DEF-foot.L` keeps its length after the aligned pass, so its tail no longer meets the toe, and the connected `DEF-toe.L` turns 11 degrees.

   A trial fix (monkeypatched in `tests/hfix.py`, `tests/h4_leg_fix.py`) extends the aligned pass. Bones linked by a world or pose space Copy Rotation or Copy Transforms that were parallel at rest are made parallel again. Damped Track, Stretch To and IK owners that aimed at their target at rest are aimed at it again.
   - Deform bones at rest: 12.1 mm to 0.001 mm (13.1 degrees to 2.0).
   - Controls more than 0.5 mm off: 7 to 0.
   - No change on the clean cases; the neck's eye bone 4.5 mm to 0.
   - Bound: rigs with local-space constraints, or with constraints only between bones that lie on top of each other, survive a cut and a refit. Rigs with world or pose space rotation copies or aim constraints between separate bones do not, and the error grows with the change of shape (0 at the part's own shape).
7. **"The drop, the guesses and the adjust handles read ONLY the contract."** By reading, yes. But the variant id is a shared key, and a made part takes the slug of its name. A part named "Arm" gets the id `arm`, the shipped Arm's.
   - After Mark as Part, a drag of the made part, then a second drag of the shipped Arm, the shipped Arm's joint list is the made part's (`shoulder, wrist, tip` or `root, joint_1, joint_2, tip`). The cached library definition is not activated again.
   - The shipped Arm's build then fails: "recipe expression not allowed: Name(id='elbow')".
   - **Patched.**
8. **"Nothing on the armature changes before Done ... Cancel therefore needs no restore."** This is true for a part of the file. But Duplicate to edit builds a "Part Arm copy" armature, and Edit Part on a library part appends a "(copy)". Cancel leaves both in the scene. **Patched.**
9. **"The contract read from a library file ... made by a newer version (refused with a sentence, not tested)."** The drop reports the sentence. Make Part and Edit Part on such an armature raise it as a Python error, and a damaged JSON string shows the parser's text ("Expecting property name enclosed in double quotes ..."). **Patched.**

## 4. Defects the builder's tests did not show

Each line ends with whether an artist hits it in the first minute.

1. **Handles drawn on the rest bones while the viewport shows the pose.** The reviewer's hind leg (IK with pole angle 0, common before the pole angle is set) shows its bone ends up to 129 mm from where Part Edit draws the handles and dots (`results/h14_rest_vs_pose.json`, screenshot `screens/dog_opengl_02_first_guess.png`, knee handle about 30 px off the visible knee). The same happens with any armature that is posed or animated at the current frame. **First minute: yes, for any posed armature.**
2. **The drop finds no hind leg on the dog.** Test, then a click on the dog's hind leg, gives "guessed from the shape: please check" and lays the five joints across the whole body, 448 cm (`screens/dog_*_18_test_drop_preview.png`). The foot control's shape comes out about 6 times its size. The artist must drag all five handles onto the leg; in the test this worked (`21_handles_on_leg`). Whether the shipped Leg does better on the dog is not checked, so this may be the finder of #7288, not Part Edit. **First minute: yes, for a quadruped.**
3. **The bend side follows the placed joints only.** The part's stifle bends forward, 110 mm in front of the hip to hock line. Placed with the stifle 13.7 mm behind that line, the built leg bends backward and the pole sits behind it. The adjust mode's "bends here" arrow shows this, but there is no control to flip the bend. **First minute: yes, when a joint is placed nearly straight.**
4. **The source bones are read after they were freed.** With the part's armature linked into the scene and not yet evaluated, `build_armature_part` failed 5 of 30 builds with `UnicodeDecodeError` or `KeyError: ''` at `refit.py` 684 (`tests/h5_dangling.py`, `logs/h5_builder_code.log`). With the source evaluated first (as in the window), it failed 0 of 12, and the 2 live Test builds on the builder's code did not fail. **First minute: not shown live; scripts and tests: yes.** **Patched.**
5. **The socket settings are hidden.** The socket kind and side appear only under the "Socket" click switch. At an 800 px window that is below the bottom of the sidebar, so the artist must scroll. Add Socket Here uses them without showing them (default Arm root, no side). **First minute: yes, the first socket gets the wrong kind unless the artist scrolls.**
6. **The sidebar jumps after Add Socket Here.** The new socket becomes the selection, so the joint block disappears and the rows below jump up 50 px under the mouse. In the reviewer's first run the next click opened the Side dropdown instead of the Joint switch. **First minute: yes, a mis-click.**
7. **The first guess.** On the hind leg, the leg kind is cut to 4 joints and the fetlock is dropped; a joint added by a click goes to the end as "Joint 5" and must be moved up. On the wing, the tip joint is put on a feather's tail, because a feather starting near the end of the bone counts as the chain going on. On the neck, the kind is guessed as spine: no plug, side C, joints named "pelvis, joint_1, joint_2, neck_base" from the base of the neck to the top of the head. On the finger, the label is "Generic chain" and the plug accepts "Arm root". **First minute: yes, visible and correctable.**
8. **There is no socket kind for a foot or paw.** "Hand root" is the nearest. **First minute: no.**
9. **Labels of close joints overlap.** "4 Fetlock" and "5 Toe tip" are about 20 px apart on screen. **First minute: yes, cosmetic.**
10. **The tile can lose the part's shape.** The projection prefers the front view, so a part that zigzags front to back (the hind leg) gets a straight line of dots. **First minute: yes, cosmetic.**
11. **Done does not return the artist to the mode they came from.** Entered from Edit Mode, Done (Enter) leaves the artist in Object Mode, on both backends (`results/live/undo_*.json`). **First minute: yes, minor.**
12. **Ctrl+Z after Mark as Part keeps the kit's registries.** Ctrl+Z takes the asset, the rename and the tile away, and Ctrl+Shift+Z brings them back. But the kit's registries still list the part (`contract.REG`, the drop's variant list). **First minute: no.**
13. **Library reads leave extra copies of the custom shapes.** Each read of a library part (definition, then build) appends the custom shape objects again: "WGT-rv-foot" and "WGT-rv-foot.001" after one drop in a new file. The unused copy has no users and goes at save. Each Mark as Part also leaves `bfa_rig_tile_<id>.png` in the system temp folder. **First minute: no.**
14. **A target rig object with non-uniform scale breaks world-space constraints.** Scale (1, 2, 0.5) and a 30 degree turn: the joints are exact. But the off-chain offsets are stretched by the object scale, and world-space constraints leave the arm's deform bones 25.8 degrees off at rest. This is Blender's own limit with non-uniform scale, and the kit builds without a warning. **First minute: rarely.**
15. **A driver that reads a bone length goes stale.** The finger's "reach" driver divides by a constant baked from the old length: 1.01 to 2.02 after a 2x stretch, and the artist is not told. **First minute: no.**
16. **Revert during Part Edit keeps the mode on.** Reopening the same file keeps Part Edit on, on the reloaded armature of the same name. A new file ends it. **First minute: no.**

## 5. Code reading

- **Conventions.**
  - SPDX line and header comments are in every new file.
  - LF endings, no absolute paths in the add-on, why-comments present.
  - Labels, panel titles and the "Names for ..." sub-menu entry have no icon.
  - **One breach:** the entries of the `BFA_RIG_MT_part_names` menu are operator buttons without an icon (`partedit_ui.py`, `BFA_RIG_MT_part_names.draw`).
  - The UI has no checkboxes.
  - "data-block" does not appear in the new UI; "datablock" appears only in old comments of `proxy.py`.
- **Contract only?**
  - The drop reads `contract.definition`.
  - The finder, `tube.SPECS` and the variant list are filled by `contract.activate`.
  - The adjust label comes from `contract.label_of`.
  - All of them are keyed by variant id, which is not unique (section 3, item 7).
  - `refit.rebuild` reads only the stored frames on the rig's collection, never the asset (measured, section 2).
- **Versioning.**
  - The version check uses the integer property, not the JSON's `version`. Both are written.
  - A contract with unknown fields is kept through read, Part Edit and Done.
  - The JSON is not validated field by field. A missing `variants`, `builder` or `plug` raises `KeyError` in `definition_from_contract` and `validate` (read, not run).
- **Graph hook and the Mantis bridge.**
  - The bridge (`../../7325_mantis_audit/BRIDGE.md`, `bridge/bfa_rigging/graphbuild.py`) takes a recipe-shaped dict with `"builder": {"kind": "graph", "tree", "armature_node", "side_node", "inputs"}` and hooks `build.build_part`.
  - So today it plugs in without changing the contract, but only by riding builder `recipe`: `payload.recipes[vid]` carries the graph block. The contract's own `graph` kind then stays unused, and the drop raises for it.
  - To use `graph` as designed, four things are missing:
    - a per-variant payload, since the bridge's graph is per recipe;
    - a field saying the builder makes a whole armature only, so the drop does not offer sockets or an existing rig (the bridge refuses these by raising);
    - the node tree being saved with the asset (Save to Library writes the object and its shapes only);
    - two code hooks, `drop.build_from_state` and `rebuild_part`. These are code, not contract fields.
- **Other notes.**
  - `armature_contract_from_built` has a dead variable (`v_recipe`).
  - `mark_as_part` renames the object to the part name; a taken name gives `.001` and the id follows (`digit_001`, measured).

## 6. Patch (`code_patch/review_7324.diff`, applied in `code_patched/bfa_rigging/`, 4 files, 47 changed lines, every hunk marked "review patch")

| Patch | Before | After |
|---|---|---|
| **P1** `contract.unique_part_id` and its use in `partedit.mark_as_part`: a made part never takes a shipped variant id (`arm`, `chain2`, `chain3`, `leg`, `spine`) or the id of another registered part | part "Arm" gets id `arm`; shipped Arm build fails ("recipe expression not allowed") | id `arm_2`; shipped Arm builds, 14 bones (`results/h12_library_patched.json`) |
| **P2** `contract.read`: damaged JSON becomes a plain sentence. `part_make` and `part_edit` report a newer or damaged contract and cancel | JSONDecodeError text, a Python error out of Make Part and Edit Part | "the part data on 'rv_wing' is damaged and cannot be read; Make Part on a copy of the armature starts it again" (function path headless; the operator report was not run live) |
| **P3** `refit.fit_poles`: the error also counts each chain bone's X axis, weighted by its length | straight arm turned 38, 14 and 106 degrees at rest, 7.8, 2.9 and 19.2 mm | 0.0 degrees and 0.013 mm in all three. Every other case of the refit set is unchanged within 0.1 %, and the bent bodies' snaps are identical (`results/h2_refit_patched.json`, `results/h8_pole_patched.json`). `rest_error_mm` now includes the axis term |
| **P4** `partedit.cancel` removes a copy that Part Edit made (Duplicate to edit, Edit Part on a library part) | "Part Arm copy" left in the scene | nothing left |
| **P5** `refit.build_armature_part` fetches the source bones again after each mode switch | 5 of 30 builds failed | 0 of 30 (`logs/h5_patched_code.log`) |

Live re-run of the patched copy: the hind-leg artist path on OpenGL, 22/22 (`results/live/dogpatched_opengl.json`), no errors in the log.

Proposed, not patched (larger than a small patch, tested by monkeypatching):
- the extended aligned pass for cut rigs (section 3, item 6);
- evaluating the off-chain bones of an IK chain from the IK segments only, which puts the pole in the arm plane (snap 4.0 to 0.019 mm);
- keeping the part's own bend side when the placed bend is under a few percent of the limb;
- drawing Part Edit's handles on the rest pose, or switching the armature to Rest Position while editing.

## 7. Not checked

- The popover's fields: a simulated click on the header arrow did not open it in the test, and the builder's P10 shows it open.
- Whether the shipped Leg finds the dog's hind leg.
- The patched P2 operator report in a window.
- The trial cut-leg fix on the mirrored side, and with Adjust or `rebuild`.
- A Spline IK part.
- Child Of inverse matrices, Transform and Limit Location distances (no test part carries them).
- Which Blender call frees the source bones.
- The robot arm, Adjust Rig and the Edit Mode header in the regression (the builder's full set covers them).
- Undo of a build made by the armature builder beyond one Ctrl+Z on a pose.
- Two variants made in Part Edit.
- Finder use `none`.
- The add-on enabled from the preferences.
- A real hand.

## 8. Files (this folder)

- **Scripts and launchers:**
  - `tools/make_rv_parts.py` makes the reviewer's armatures and live subject files `blend/rv_parts.blend`, `rv_live_dog.blend`, `rv_live_wing.blend` and `rv_live_neck.blend`.
  - Launchers: `run_h.sh` (headless) and `rv_live.ps1` (one live window, PID watchdog).
- **Tests:**
  - Headless: `tests/h1_guess.py` to `h14_rest_vs_pose.py`, `hfix.py`, `rc.py`, `tools/cmp_h9.py`.
  - Live: `tests/lv_dog.py` (the artist path), `lv_undo.py`, `lv_regress.py`, `lv_probe.py`.
  - Helpers: `rv_boot.py`, `live_lib.py`, `live_p.py`, `lv_lib.py`.
- **Results:** `results/h*.json`, `results/live/{dog,dogpatched,undo,regress,probe}_*.json`. Logs: `logs/`. Screenshots: `screens/dog_*`, `undo_*`, `regress_*`.
- **Patch:** `code_patch/review_7324.diff`, `code_patched/bfa_rigging/`.
