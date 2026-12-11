# Review: #7178 round 2, drag a part to a glowing target and build it on release

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core); plain Blender 5.4.0 Alpha daily for the re-open check. Everything ran headless (`-b -Y --factory-startup`, private settings and temp folders inside `review/`). No window was opened, the GPU was never initialised, no draw function was run. Every number below comes from a file in `review/results/`, made by the scripts in `review/scripts/` (written for this review; the prototype's tests were not re-run). The prototype's code was imported read-only; its files were not changed.

Method in short:
- **Own camera:** a 1500 x 900 pixel region, 50 mm lens on a 36 mm sensor, eye 5 m and 2.5 m away; orthographic 2.5 m wide with the ray origin 500 m behind the eye, as in the viewport.
- **Own views:** 12 per body (front, back, 30 degrees high, 20 degrees low, turned 15, 30 and 60 degrees toward the arm, back three-quarter, top, side along the arm, side from the far side, far three-quarter).
- **Own aims:** 5 (shoulder pixel, upper-arm middle, elbow, forearm middle, wrist).
- **Both arms**, and a Gaussian aim error (4 mm per axis, cut at 10 mm): 3,240 searches per body.
- **"On the right limb":** the median distance of the found centre line to the reference arm is under 40 mm.
- **Reference joints:** the Rigify deform-bone heads, read from the rig files and put into the mesh object's space.

## 1. Verdict

**Ready for the hands-on with warnings, and only on the torso stand and the sculpted arms, with the review patch applied (or TRY_ME changed).**

What holds:
- The gesture holds where it was built for. On the stand (`-WithRig`) the release at the shoulder socket builds the arm into the stand's armature.
- The torso keeps its weights; the description is valid; the #7179 operators work.
- One Ctrl+Z removes the whole part (this review ran the undo step headless; it was reported as not checkable).
- The file opens in plain Blender with 0 text blocks.

Four things would spoil the hands-on as the try-me sheet describes it:
- **A drop on a bare full body binds the whole body to the arm.** With `-Subject light|heavy|apose` and no socket, moving the new arm's IK hand 20 cm moves every vertex of the legs, head and other arm: up to 718 mm on the light biped and 1,459 mm on the female body.
- **A drop without a socket on a mesh that is already bound** (the stand's forearm, more than 5 cm from the socket ring, or a second arm on a bare body) adds a second armature. It also adds a second Armature modifier and doubles every vertex's weights.
- **A build that raises leaves a half-built rig behind, and no undo step holds it.**
- **"Remove Last Built Part" drops the mesh's old parent.**

The last three are small and patched in `review/code_patched/`. The first needs a design decision.

The limb finder holds on T-posed arms and on bent T-posed arms. On A-posed bodies it beats round 1 in numbers but stays unusable: the elbow is half an upper arm off in frontal views, and the IK bends sideways. That is the result that decides the round, and it is a "not yet".

## 2. Holds (builder's number, then the review's)

| Claim | Builder | Review |
|---|---|---|
| Reference frame: mesh file and rig copy hold the same vertices | 0.0 mm light and A-posed bodies; heavy not checked | 0.0 mm on all four, heavy included (`r1_tube_*.json`, `vertex_diff_mm`) |
| T-pose, shoulder pixel, front / back / low front: shoulder/elbow/wrist median, mm | light 13/16/21, 17/7/5, 13/6/2; heavy 14/11/15, 18/9/17, 16/13/12 | light left arm 17/19/23, 17/8/4, 17/9/5; right arm 17/18/22, 17/7/3, 18/11/7; heavy left 18/15/17, 17/5/14; heavy low front fails, see defect 6 (`s1_summary.json`) |
| T-pose, cursor on the arm, front / back | light 29/10/8, 19/17/14; heavy 48/32/11, 50/27/10 | light 26/8/8, 9/8/7; heavy 51/28/8, 51/27/7 (3 aims along the arm pooled, both arms equal within 2 mm) |
| Root end correct on T-posed bodies, side views excepted | every found drop | light 1,555 of 1,558, heavy 1,474 of 1,480 drops on the right limb (cursor on the arm, side views excluded) |
| Floating limb: the thicker end is the root | not tested on a body | arms cut off the bipeds at the shoulder (open end): root correct in 2,159 of 2,159 (light) and 2,160 of 2,160 (heavy) drops; elbow median 7 to 27 mm (`r1_tube_*_float.json`) |
| Shoulder pixel on an A-posed body picks the torso or a leg | elbow 242 to 490 mm | front, back, low front: 0 of 81 drops on the arm per side (female), 0 of 81 (male) |
| The view along the arm fails | 14 to 17 of 20 found, wrong limb | light, cursor on the arm: 7 of 49 found drops on the right limb; heavy 14 of 59 |
| Build at the socket, front view: joint error of the deform heads, mm | 0.0 / 12.1 / 21.3 | 0.0 / 12.1 / 21.3 through the module's release path (`make_state` + `build_from_state`); from a 30 degree turned perspective view 0.0 / 33.2 / 38.8; from a 30 degree high view 0.0 / 3.5 / 4.4 (`r3_socket_*.json`) |
| Root bones parented to `spine_3`, part `Arm.R`, wrist socket `digit_root` on `DEF-hand.R` | yes | yes, from all three views; description valid by the review's own checker (required fields of anim-rig-08, ids unique over bones and parts, every id reference resolves, the switch path resolves): 0 errors, 3 parts, 13 controls, 25 ids |
| Torso weights stay | 114 of 666 vertices re-weighted, "the rest unchanged" (not compared) | compared before and after for every vertex and group: 114 changed, 0 farther than 10 cm from the new bones, 0 of 666 changed in the left arm's groups, no new weight farther than 15 cm |
| No new objects, asset armature not in the scene | yes | yes; also not left in `bpy.data` after the file route (`read_definition_from_file`) |
| #7179 operators, deform residual (mm): snap FK to IK / snap IK to FK / switch to FK / back to IK | 0.0006 / 0.054 / 0.0004 / 0.053 | 0.0001 / 0.029 / 0.0005 / 0.028 on the review's own poses (IK hand moved 0.06, -0.12, -0.18 m and turned 25 degrees; FK on three axes) |
| IK bends the right way on a T-posed arm | not measured | elbow moves backward: backward share 0.98 to 0.997 on both bipeds, both arms, 3 views; the stand's reference-built left arm 0.986 (`r6_*.json`) |
| Re-open in plain Blender with `-Y` | no error, 0 text blocks, 21 constraints, 9 drivers | the same, and 0 invalid drivers; also the bare-body and sculpt files (`r4_*.json`); only the newer-binary warning |
| Esc, release over the shelf, sidebar, toolbar or header builds nothing | checked by stand-ins | release over the shelf: CANCELLED, 0 bones, cursor and handler gone; Esc the same (`r7_module.json`) |
| Pixel to ray in the module (`RegionView`) | not checked | with a stand-in region offset 48/26 px and real `view3d_utils` calls: the ray passes the target point within 0.021 mm (perspective) and 0.0 mm (orthographic) |
| Throttle | code paths | a search that cost 50 ms: the next two moves run no search, the timer runs one; after a cheap search the next move searches at once |
| Wheel and F | yes | wheel: arm, chain2, chain3 with 4, 5, 6 planned joints; F press flips, a second press flips back, release does nothing |
| 198k sculpt bind | 19.7 s, 19.5 s of it the bind | 19.8 s, 19.5 s of it the bind; deform heads 5 of 5 inside; both meshes visible |
| Launcher | parser 0, dry runs right | parser 0; 16 dry runs (2 backends, 4 subjects, with and without `-WithRig`): 10 print the right command, 6 `-WithRig` without `light` are refused; a wrong backend is refused; files in the work folder 114 before and after (`r9_launcher.json`) |
| `launch_user.py` keeps the part out of the scene | not executed | run headless with the timer replaced by a direct call and the GPU query replaced by a string: part object in data, asset, fake user, in no collection, not in the scene, on all 5 subjects; `DROP READY` printed (`r5_*.json`) |

## 3. Changes (claims that are wrong, overstated or unproven)

1. **Undo is checkable headless, and the step works.**
   - The claims: FINDINGS 3.9 says "`bpy.ops.ed.undo()` cannot run headless (its poll fails in background mode, also with a window and area override)". NATIVE_NEEDS item 11 and TRY_ME items 5 and "Known rough spots" say the same.
   - Measured (`r3_undo.json`): `ed.undo_push` starts the undo system. Then `ed.undo` runs with a window and screen override (poll true).
   - The build as one operator call takes the stand from 17 to 30 bones and from 8 to 13 vertex groups.
   - One undo brings back 17 bones, 8 groups, the old collections, and 0 of 666 vertices with any weight difference. Redo brings the 30 bones back.
   - NATIVE_NEEDS item 11 can go. Inferred, not seen: the drop operator pushes its step the same way when `modal` returns FINISHED.
2. **"Operator rotation residual 0.0 degrees" (FINDINGS 3.5 table) holds only for poses in the elbow's hinge plane.**
   - With the FK forearm also turned 0.15 rad about its own Z axis, "Snap IK to FK" leaves 10.2 degrees on the deform bones; the position stays within 0.03 mm.
   - The built part on the sculpt arms leaves 7.6 and 7.9 degrees.
   - The stand's own left arm, built in round #7179 from the reference rig, leaves 10.05 degrees for the same pose (`r6_stand_left.json`). So this is the IK limit, not a defect of the part.
   - The record should say the residual depends on the pose.
3. **Search cost is higher than reported, and the throttle is needed often.**
   - The claims: FINDINGS 1 and 3.4 give "88 ms worst" and "132 of 1,280 headless searches on the four bodies were over 20 ms". Section 3.3 gives "11 of 48" and "5 of 48" searches over 20 ms on the sculpt meshes.
   - Measured on the bodies: 953 of 12,960 searches over 20 ms. The heavy biped has 425 of 3,240 over 20 ms, a 95th percentile of 76 ms and a worst case of 154 ms.
   - Measured on the sculpt arms, both meshes visible as in the launcher's sculpt window, 40-step mouse sweeps in 6 views x 2 modes (`r8_sculpt.json`):
     - 198k mesh: 148 of 492 searches over 20 ms, 95th percentile 41 ms, worst 62 ms.
     - 3k mesh: 122 of 492 over 20 ms.
4. **"On the arm itself it works on T-posed and A-posed bodies" (FINDINGS 2, Rough) is overstated for A-posed bodies.**
   - Elbow medians with the cursor on the arm, frontal views (front, back, high, low):
     - female: 110, 128, 181, 197 mm;
     - male: 143, 16, 148, 111 mm.
   - For scale, the female upper arm is 216 mm long, so in most frontal views the elbow is half an upper arm off.
   - 569 of 1,616 found drops on the female body are on the wrong limb or have the shoulder more than 15 cm off, and the preview shows them green. On the male body it is 200 of 1,541.
   - Built through the release path on the female body (front, cursor on the upper arm), the deform heads are 70 / 108 / 21 mm off (`r3_apose.json`).
   - The IK plane comes out sideways, see defect 5.
   - The comparison with round 1 is fair in views: frontal views against frontal views. It is not fair in aim: round 1 aimed at the shoulder pixel, and at that aim round 2 is no better (FINDINGS says so).
5. **"The sidebar tab Rig is open" (TRY_ME, Start) is wrong.**
   - `Region.active_panel_category` is read-only. The launch log prints "could not open the Rig tab" on all 5 subjects.
   - The artist has to click the Rig tab.
6. **Numbers not in the result files:**
   - FINDINGS 3.5 gives "build time 49 ms" and "19.7 s (19.5 s is the bind)". The files say 52.8 ms (`t2_socket_arm.json`) and 20.8 s with a 20.6 s bind (`t2_sculpt198k_arm.json`).
   - "Tube found in 7.6 ms": the file says 7.5 ms.
   - These numbers come from an earlier run. The review's own runs give 47.7 ms and 19.7 s.
7. **Chains are not "bends first, then evenly" (FINDINGS 3.1, task 2.1).**
   - On a straight arm, chain2 puts its two elbows at a quarter and a half of the shoulder-wrist line: segments 0.120, 0.121 and 0.243 m. Bisecting the largest gap is only even for 1 and 3 elbows.
   - Patched; afterwards 0.161, 0.162, 0.162 m. chain3 is unchanged at 0.12 m each.
8. **The heavy biped's root end is not right "in all views except the side view"** (FINDINGS 3.2). See defect 6: from 30 degrees above, and at the shoulder pixel from 20 degrees below, the tube runs from the hand to the pelvis.

## 4. Defects the builder's tests did not show

1. **A bare full body is bound whole to the arm (not patched; needs a decision).**
   - Measured with `r3_bare2.json` and `r3_apose.json`, the IK hand moved 20 cm.
   - Light biped: all 489 vertices farther than 30 cm from the arm move, up to 718 mm. All 226 leg vertices carry arm weights.
   - Female body: 7,105 of 7,105 such vertices move, up to 1,459 mm.
   - FINDINGS lists this as "not tested on a full body". It is the default case of three of the five launcher subjects.
   - Options: bind only the region (the blended mode the socket path already has, on a new modifier) or refuse whole-body binds.
2. **A drop without a socket on an already bound mesh double-binds it (patched).**
   - On the stand, a release on the right forearm (no socket within 5 cm) creates `BIPED Light Rig`.
   - The mesh is re-parented from `Arm` to it and gets a second Armature modifier. All 666 vertices get new weights, and the weight sums become 1.94 to 2.00.
   - Moving the new IK hand moves 489 of 489 far vertices, up to 718 mm (`r3_miss.json`).
   - On a bare body a second arm makes a second armature and a second modifier (`r3_bare2.json`).
   - Patch: the preview turns doubtful with "the mesh is already bound to <rig>: drop on a socket", and the release refuses. After the patch: CANCELLED, no new object, the mesh keeps one Armature modifier.
3. **"Remove Last Built Part" loses the mesh's parent (patched).**
   - It sets the parent to none instead of the old one. On the stand, `Arm` is lost (`r7_module.json`).
   - A mesh parented to an empty no longer follows it: 0 mm after moving the empty 300 mm (`r3_parent_restore.json`).
   - After the patch the empty is the parent again and the mesh follows it (300 mm).
4. **An error during the build leaves a half-built rig, and no undo step (patched).**
   - The operator returns CANCELLED, so no undo step is pushed and Ctrl+Z does not take the remains away.
   - On a bare mesh, an empty armature `BIPED Light Rig` stays in the scene (`r3_fail.json`, triggered by a recipe whose landmarks the plan does not hold; the armature is linked before the landmarks are checked).
   - On the stand, an error in the bind step (forced) leaves 13 bones, the `Arm.R` collection and 3 drivers (`r10_fail_late.json`).
   - After the patch: 0 objects, 0 bones, 0 collections, 0 groups left, drivers back to 6.
5. **The IK bends sideways on A-posed bodies (not patched).**
   - With the IK hand moved toward the shoulder, the backward share of the elbow's motion is:
     - 0.06 to 0.44 on the female body;
     - -0.02 to 0.83 on the male body;
     - 0.98 to 1.00 on the T-posed bipeds.
   - The planned elbow lies 19 to 67 mm off the shoulder-wrist line, at a false bend the finder picked, so the pole follows that bend.
   - On a straight arm the pole direction comes from noise. It happened to be backward on every T-posed build here (the medial line sits 7 to 11 mm behind the line), but nothing makes it so.
   - Suggestion: below a real bend, take the bend direction from the character's facing (backward).
6. **A confident wrong tube on the heavy biped (not patched).**
   - From 30 degrees above the front, the walk turns at the shoulder and runs down the torso. The result is a 1.38 m tube (the length limit is 1.4 m) with its root at the pelvis (`logs/d1_heavy_high.log`).
   - From above, the shoulder is more than 400 mm off in 36 of 54 shoulder-pixel drops (both arms) and in 96 of the 118 found arm drops (of 162). The medians are 561 to 565 mm, and the preview is green (`s1_summary.json`, `r1_tube_biped_heavy.json`).
   - From 20 degrees below, the shoulder pixel gives the same in 33 of 54 drops (median 552 mm). The cursor on the arm from below is right (36 to 38 mm).
   - The builder's own low-front cell on the heavy biped has a 16 mm median but a 563 mm worst case: the same failure in a few drops.
   - A length limit relative to the part (shoulder-wrist proportion against the radius) would catch it.
7. **Bends on T-posed arms work; a hanging arm moves the shoulder off (finding, from `r2_bent_*.json`).**
   - The left arm of the light biped was posed in memory with the joints posed alike.
   - Elbow bent 45 degrees forward: a bend was found in 189 of 198 drops, elbow 16 mm median.
   - Elbow raised 60 degrees: elbow 20 mm.
   - Elbow bent 90 degrees forward, seen from the front: the bend lies along the view and the elbow is 155 mm off.
   - Arm lowered 45 to 60 degrees: the shoulder is 116 to 175 mm off in frontal views. This is the same cause as on the A-posed bodies: the shoulder estimate fails when the arm hangs, whatever the body.
   - On the female body's straight arm (real elbow angle 11 degrees), a bend above 15 degrees was reported in 178 of 209 drops, and the elbow median is 119 mm.
8. **Smaller ones:**
   - A drop in Pose Mode leaves the artist in Object Mode (`r3_pose_mode.json`).
   - After Ctrl+Z, "Remove Last Built Part" stays enabled and reports "removed" with nothing to remove (`last_built_still_set` in `r3_undo.json`).
   - Holding F toggles on every key repeat (the code does not check `is_repeat`; by reading).
   - On a mesh over 60,000 vertices, "Remove Last Built Part" cannot restore the weights of a socket build (`weights_before` is skipped; by reading).
   - A new armature has no `bfa_rig_body`, which anim-rig-08 marks as required (review checker, every new-armature build).
   - The chain parts use joint names `j1` to `jN` plus `wrist` under kind `chain`, which the vocabulary does not list.

## 5. Code reading

- **Description only:** the builder (`build_part.py`) holds no limb names; names, parents and sockets come from the recipe. One exception: the `@socket` parent falls back to a bone literally named `root`.
- **Finder specs:** the finder (`tube.py`) does hold the part spec in code (`SPECS`, keyed by variant id, with landmark names). The recipes travel with the asset, but a new part (a leg, a wing) needs a code change to be found.
- **Socket snap:** only works when a tube is found (`make_state`), so a socket on a rig with no limb mesh under it cannot be used.
- **Hidden rigs:** `find_sockets` does not check visibility, so hidden rigs show rings.
- **Docstring:** the `tube.py` header says the casts go through `Object.ray_cast`; the code (correctly, see NATIVE_NEEDS 12) uses `Scene.ray_cast`.
- **Cleanup paths:** handler, cursor, timer and status text are removed on finish, cancel, an exception in `modal` and `cancel()`. Unregister removes leftover handlers. The checks from T3 hold in the review's stand-in run as well.
- **Asset route:** local id, then `bpy.data.libraries.load(link=False)` for a file, the object read and removed. Nothing stays in `bpy.data`.
- **Conventions:**
  - The one operator button in the panel ("Remove Last Built Part") has an icon (`TRASH`), and so does the shelf context-menu entry.
  - The panel title and labels have none.
  - The checkbox is drawn before its label (default layout).
  - Words are plain.
- **Records:** FINDINGS and NATIVE_NEEDS hold no local paths, personal names or process words. TRY_ME and the launcher hold local paths, which the task allows.

## 6. Patch (`code_patch/`, applied to a copy in `code_patched/`)

- `code_patch/bfa_rig_drop.diff`:
  - `make_state` marks a tube on a mesh already bound to an armature as doubtful when no socket is hot, and `build_from_state` refuses the same case (defect 2).
  - `build_from_state` records the mesh's parent, and `remove_last_built` restores it (defect 3).
  - On an error, `build_from_state` removes the new objects, armatures, bones, collections, groups and drivers and restores the weights, then raises again (defect 4).
- `code_patch/tube.diff`: `plan_joints` places N elbows evenly when no bend is found (change 7).

Before and after, same scripts, `RV_CODE` pointing at the copy (results with the suffix `_patched`):

| Check | Before | After |
|---|---|---|
| Stand, release on the forearm away from the socket | new armature, 2 Armature modifiers, parent moved, 489 of 489 far vertices move up to 718 mm | doubtful, "the mesh is already bound to Arm: drop on a socket", CANCELLED, nothing built |
| Bare body, second arm | second armature, second modifier, weights doubled | second release refused; one rig, one modifier |
| Remove last, mesh parented to an empty | parent lost, does not follow the empty (0 mm of 300) | parent back, follows (300 mm) |
| Build error, bare mesh | empty armature left | nothing left |
| Build error in the bind step, stand | 13 bones, 1 collection, 3 drivers left | nothing left, drivers 6 of 6 |
| chain2 segment lengths | 0.120 / 0.121 / 0.243 m | 0.161 / 0.162 / 0.162 m |
| Socket build (arm), regression | 0.0 / 12.1 / 21.3 mm, 114 vertices, 0 errors | identical |
| Module stand-in checks | as in section 2 | identical, except the forearm release (refused) |

Not patched (decisions): defect 1 (bind a bare full body), defect 5 (bend direction), defect 6 (length limit).

## 7. Not checked

- Anything live: the shelf drag, the real start event, `context.asset` during a drag, the drawing on OpenGL and Vulkan, the throttle with real mouse events, quad view, a second window.
- The drop operator's own undo push when `modal` returns FINISHED (the exec path with undo was checked; the modal path is inferred).
- The crash with `Object.ray_cast` on a mesh with an armature modifier (NATIVE_NEEDS 12): not reproduced.
- Essentials and online asset libraries; the Custom library route with a registered library (only the registration in `launch_user.py` was seen).
- Joint correctness on the sculpted arms (no reference). The root end there: the root lands at the end with the larger cross-section in 135 of 334 found drops on the 198k mesh and 108 of 233 on the 3k mesh. 11 and 23 drops took the other mesh (both visible).
- Plain Blender running the module (only built files were opened there).
- The heavy biped's clothes during a build (only the finder saw them).

## 8. Files (relative to the review folder)

- `REVIEW.md`
- `scripts/`:
  - helpers: `rv_common.py` (own camera, jitter, inside test), `rv_build.py` (release path, weights, description checker, #7179 runs, IK bend, far-vertex motion);
  - checks: `r0_refs.py`, `r1_tube.py`, `r2_bent.py`, `r3_build.py`, `r4_reopen.py`, `r5_launch_headless.py`, `r6_ik_checks.py`, `r7_module.py`, `r8_sculpt.py`, `r9_launcher_dryrun.ps1`, `r10_fail_late.py`, `p0_undo_probe.py`, `d1_heavy_high.py` (one diagnostic run);
  - summaries: `s1_summary.py`, `s2_trace.py`;
  - runners: `run.sh`, `run_r3.sh`, `run_patched.sh`, `run_review.sh`.
- `results/`: `r1_tube_*.json`, `s1_summary.json`, `r2_bent_*.json`, `r3_*.json` (and `_patched`), `r4_*.json`, `r5_launch_*.json`, `r6_*.json`, `r7_module.json` (and `_patched`), `r8_sculpt.json`, `r9_launcher.json`, `r10_fail_late.json` (and `_patched`), `s2_trace.json`
- `logs/`: one log per run.
- `tmp/`: `refs_*.json` (reference joints and vertices), `r3_socket_front_arm.blend`, `r3_sculpt3k.blend`, `r3_bare2.blend` (built files for the re-open check).
- `code_patch/bfa_rig_drop.diff`, `code_patch/tube.diff`; `code_patched/` (a copy of `code/` with both applied).
