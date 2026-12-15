# Review 2: Quick Bendy Bone prototype, round 2 (#7292)

Delta review of the fix round (add-on version 0.2.0, `FINDINGS.md`, `TRY_ME.md`, `NATIVE_NEEDS.md`). All paths are relative to the work
folder `7292_bendy`. Program: the Bforartists build 0f4690e8647c (Blender 5.4 alpha base); "plain" is the Blender 5.4 alpha daily 4fbd8b2332fd.
Headless runs use private settings in `review2\`; my own scripts are in `review2\tests\`, results in `review2\results\`.
Window runs: 8 starts (1 launcher self-test, 5 TRY_ME runs on the builder's add-on, 2 on the patched copy), each one line in
`review2\logs\window_runs.log`; none wrote a crash file, none hit the watchdog.

## 1. Verdict

**Builder's version as it is: not ready.** Following `TRY_ME.md` in its own order trips at step 8 in the real window: after the Grow of step 6,
Armature menu > Quick Bendy Bone grows instead of converting (the operator remembers Action = Grow), so the keyed chain cannot be converted and
the redo panel shows the Grow options (picture `review2\screens\live_tryme_builder_13_step8_after_menu_redo_panel.png`: "Make a bone active to
grow a unit from it"). Steps 1 to 7 work through real events.

**Patched copy: ready with warnings** for the maintainer's hands-on. Hand over `review2\code_patched\bfa_quick_bendy\` (or apply the three diffs
in `review2\code_patch\` to `bfa_quick_bendy\`: the launcher loads the add-on from the work folder, so the copy must replace the builder's
folder or the diffs must be applied there). With it, TRY_ME steps 1 to 8 passed through real events in one window (22 of 22 checks), the
key-loss warning is the line the status bar shows, and the Follow Chain Curve fit uses Blender's real handle length. Warnings for the hands-on,
to put into `TRY_ME.md` (section 4 has the list): W and E only pick the Move / Rotate tool in the Bforartists keymap (Ctrl+W / Ctrl+E move and turn
at once); the second half of step 9 needs Ctrl+Z first; moved keys on a curved chain become one linear quaternion key per frame; bones hanging at
an inner joint of a keyed chain turn with the next bone (32 degrees in my test); the fit trades pose accuracy for the drawn look.

## 2. Holds (reproduced)

- `run_all.sh` on a copy (`review2\rerun\`, paths pointed at the copy, add-on unchanged): RUN_ALL PASSED in 90 s; `logs\summary.md` identical to the
  builder's, and every `results\*.json` identical after rounding to 7 digits except `q2_cost.json` (timings; medians 0.12 to 0.6 ms, same order).
- Review 1 defects, checked with my own scripts (`r2_defects.py`, `r2_tryme9.py`, the window driver), not the builder's tests:

| # (review 1) | Status | My evidence |
|---|---|---|
| 1 redo panel after Convert | fixed | window, both versions: after the menu call the panel shows Units; Units > Per Bone and > Number by a drop-down click plus the item's letter, Unit Count typed by key events (4, then 3), Follow Chain Curve and Keep Weights unticked and ticked by clicks: every change redid the operator (6, 4, 3 bendy bones) |
| 2 sidebar rows, Copy to Selected | fixed | window step 5: Copy to Selected gave 3 of 3 selected bendy bones Segments 6 / Ease In 0.4; one real Ctrl+Z took it back; the rows are the active bone's own properties (code) |
| 3 keys of replaced bones | fixed for Per Bone, warning hidden (see 4.2) | section 3.1 |
| 4 second Convert nests units | fixed | straight6 Per Bone (13 bones), select all, Convert: refused, 13 bones, 6 Stretch To |
| 5 Pose Mode Convert selection | fixed, one gap (4.4) | edit flags on all 6 bones, pose selection Tail.005/.006: only those 2 converted |
| 6 remove with one shared control | fixed | s12, 3 units, 7 cases x Edit and Pose Mode, all as documented: c1 alone and c0+c2 refused; c0+c1 removes u1; c1+c2 u2; u2 u2; c1+c2+c3 u2+u3; u1+c2 u1 |
| 7 drawn curve leaves the mesh | partly: wrong curve model (4.3) | section 3.2 |
| 9 UI points | fixed | one icon for Grow (`EXTRUDE_REGION`) in both menus and the sidebar; rows "Unit Count", "Segment Count"; no splash (launcher picture) |
| crash on Ctrl+Z | holds | 7 TRY_ME windows: Ctrl+Z / Ctrl+Shift+Z after convert, redo-panel changes, a modal move and rotate, Copy to Selected, Grow, Remove: no crash |

- Undo of a key move (headless, real undo system): 16 of 16 cases, `ed.undo` gives exactly the original F-curves (paths, indices, key counts) and the
  original mesh at 11 frames (0.000 mm); `ed.redo` gives the converted result again (0.000 mm).
- A file with moved keys (s12, Per Bone, resampled Euler keys) opens in plain Blender without the add-on and evaluates identically at 7 frames
  including frame 4.5: max difference 0.0 m (`r2_t7keys.py`). This closes the "not run" of FINDINGS T7.
- Launcher self-test (a copy in `review2\launcher_copy\`, so nothing was written into the builder's folders), tentacle, 6 s: status ok, add-on
  registered, Edit Mode, all 6 bones selected, sidebar on Item; the picture shows no splash, the Quick Bendy Bone panel with icons, the chain framed.
- A real pull is possible: in the window a real click on the ring selected the control; Ctrl+W started `TRANSFORM_OT_translate` (seen as the running
  modal operator), 8 real mouse moves and a click moved the control 0.316 m and the mesh followed; Ctrl+E then turned it 120 degrees
  (`TRANSFORM_OT_rotate`); two real Ctrl+Z put the mesh back at rest. Picture `live_tryme_patched_09_pulled_and_turned.png`.

## 3. Changes (claims that do not hold as written)

### 3.1 Moved keys

| Claim | Measured here (`r2_keys.py`, Bezier keys on frames 1, 8, 17, 30, turns up to 0.35 rad, root location keyed, 4 rotation modes) |
|---|---|
| FINDINGS: "every posed old joint of every keyed frame has a new bone head within 0.001 mm, so the key mapping itself is exact" | Holds at whole frames (0.001 mm, and the old bone's turn equals the control's). Between frames it does not: s12 tip 27 mm at frame 2.5, tentacle 2.7 mm (14.8 mm with axis-angle keys), because curved chains get one LINEAR key per frame. Straight chains (pure rename) stay exact at every sub-frame |
| FINDINGS: "The remaining 17 to 38 mm are the bendy curve itself" | Right for the builder's poses (reproduced exactly). With my larger poses: 55 / 50 / 28 mm max (straight6 / s12 / tentacle). About half of it is not the curve: the same rig with the controls put on the same joints but turned halfway between the two neighbouring old bones gives 31 / 19 / 14 mm. With chained controls the control at a joint must carry the turn of the bone AFTER the joint (else the joints drift), so the curve's tangent there leans towards that bone. A consequence of the rig layout, not a fault of the key code |
| TRY_ME 8 / known limits: keys follow with Per Bone | They do, but on a curved chain they are no longer the animator's keys: 4 Bezier keys became 30 linear keys per curve and Euler bones became quaternion (only the root control of s12 and straight chains keep their keys and mode). Neither TRY_ME nor the operator says so (patched: a warning) |
| FINDINGS, known side effect of children | Measured: a keyed child at an inner joint turns up to 32.4 degrees away from its old motion (it follows the control of the next bone); a child in the middle of a bone 0.8 degrees, at the tip 0.6 degrees. Documented, but bigger than "also follows the next bone's keys" suggests. An exact alternative for keyed Per Bone chains: parent such a child to the control that received its old parent's keys (not patched: it changes hand posing) |
| Summary line "Keys: merged units warn and name the bones" | The warning is written, but the status bar shows only an operator's LAST report and the summary "1 chain(s) became 1 bendy bone(s)" came after it, so the warning was visible only in the Info editor (`r2_defects.py` G; Blender: `BKE_reports_last_displayable`). Patched: summary first, warnings last; window picture `live_tryme_patched_15_step8_units_one_status_bar.png` shows the warning |

Is the difference acceptable? For a hands-on, yes, with the warnings above: at whole frames the joints are exact, the mesh differs by up to about
2 % of the chain length at the worst frame (mean 5 to 13 mm), and Ctrl+Z restores the original exactly.

### 3.2 Follow Chain Curve

| Claim | Measured here |
|---|---|
| recipe.py header, FINDINGS "Rest curve", NATIVE_NEEDS 17: handle length = 0.390464 x chord x ease (`BBONE_HANDLE_FACTOR`) | Wrong except for a 90 degree turn. Blender (`armature.cc`, `BKE_pchan_bbone_handles_compute`) uses chord x ease x `cubic_tangent_factor_circle_v3(t0, t1)` / 0.75: 1/3 for parallel end tangents, 0.390 at 90 degrees, 2/3 for opposite ones. Drawn curve against each model (`r2_bbone_model.py`, ease 1.0): half circle 197 mm off the 0.39 model, 2.7 mm off Blender's rule; s12 31 mm vs 4.2 mm; quarter arc 14.7 vs 2.3; helix 9.1 vs 1.1; L corner (90 degrees) 2.3 vs 2.3 |
| FINDINGS: "The drawn curve itself is never farther from the old chain in any case"; summary "the fit never makes the drawn curve worse" | Half circle, one unit: the fit picked ease 1.75 and the drawn curve went from 80 / 143 mm (mean / max) to 114 / 349 mm |
| FINDINGS: "the bent pose against the plain chain improves on one unit (s12 78.6 to 22.3 mm, tentacle 38.2 to 8.5 mm)" | True for that one in-plane 60 degree bend. Three more poses (`r2_fit.py`: -60 degrees, 45 degrees out of the plane, a random pose): s12 one unit out of plane 34 to 86 mm mean (max 61 to 184), random 158 to 221; tentacle one unit out of plane 8.6 to 27.4. Over 10 shapes x 3 unit counts, the builder's fit made a pose worse (>10 % and >1 mm) 8 times and better 6 times |
| Rest pose stays put | Holds: largest rest displacement over all 60 fit cases 0.003 mm (builder) and 0.002 mm (patched) |

With the model patch (same decision rules): the fit applies in 7 of 30 cases; the drawn curve gets closer in 7 of 7 (s12 2 units 51 to 3.4 mm, was 11.0;
half circle one unit 80 to 14 mm); poses better 8 times, worse 5 times (largest: s12 2 units, 60 degree bend, 8.1 to 12.1 mm mean, 15.5 to 31 max), same
15 times. One visible consequence: a one-unit tentacle or S chain is no longer fitted (its best ease lies above 2, which the rule refuses), so the very
first result of TRY_ME step 1 shows the round-1 look (the drawn bone cuts the bend; tentacle 49 mm mean). A variant that allows ease up to 3
(`review2\variants\B`) fits them (tentacle 9 mm) but makes 11 pose cases worse; not proposed. **On by default:** defensible only as a look option;
the measurements do not show better deformation. I would leave the choice to the hands-on and say the trade-off in TRY_ME step 2.

### 3.3 Other records

| Record | Correction |
|---|---|
| TRY_ME "Keys in the Bforartists keymap: W move, E rotate, R scale" and step 4 "move it (W) and turn it (E)" | In the window W gave `builtin.move` and E `builtin.rotate`: they pick the tool (gizmo). Ctrl+W / Ctrl+E move and turn at once (keymap read in the window) |
| FINDINGS T9: "None of the simulated events started a transform in this build" | W is a tool key, not a move; a simulated Ctrl+W started the modal move (section 2) |
| TRY_ME step 9: "In Pose Mode ... select one arm and run Quick Bendy Bone from the Pose menu" | Right after the Edit Mode conversion of the same step this is refused ("6 selected bone(s) already belong to a bendy unit", then "Select the bones of a chain first"); after Ctrl+Z back to the plain arms it converts both arms. Add "Ctrl+Z first" |
| TRY_ME step 2: Follow Chain Curve "on a curved chain with few units the bendy bone should sit on the old chain" | With the patch it changes nothing on the tentacle with Units One; try Number 2 (5 vs 25 mm mean) |
| TRY_ME step 8 | After steps 6 and 7 the chain is the removed one (5 bones, two of them grown with no weights); reopen the file with the launcher for step 8. Also say that curved chains get one key per frame |
| recipe.py header: "ease stays inside Blender's 0 to 2" | Blender's B-Bone ease has a soft range of -5 to 5 (`rna_armature.cc`); 0 to 2 is the add-on's own limit |
| Process wording | TRY_ME "The crash of my first round", "in my measurements"; FINDINGS "in my own test", "faults of my script": first person about how the work went; better impersonal ("round 1") |

## 4. Defects the builder's tests did not show

1. **Remembered Action** (blocks TRY_ME 8 and 9): Action is not SKIP_SAVE, and the Edit Mode menu entry and sidebar button do not set it. After a Grow,
   the entry grows (headless: 9 bones to 12, chain left plain) or fails with "Make a bone active to grow a unit from it" (window, step 8).
   The builder's tests always pass `action=` explicitly. Patched.
2. **The key-loss warning is not what the status bar shows** (3.1). Patched (report order).
3. **Follow Chain Curve fits a wrong curve model** (3.2). Patched (Blender's handle rule).
4. **A selected bone in a hidden bone collection is converted** (Pose Mode: Tail.002 only in a hidden collection plus Tail.005/.006 selected: 2 chains,
   3 bendy bones). Bone `hide` was already respected. Patched: Blender's visible selection (`selected_pose_bones`, `visible_bones`).
5. **Remove after a keyed Per Bone conversion loses the animation silently**: the keys sit on the controls Remove deletes; 18 curves left on deleted
   bones, mesh at the keyed frame 953 mm from the keyed pose, no message. Patched with a warning only (keys are not moved back); Ctrl+Z restores.
6. Keys on curved chains are resampled without saying so (3.1). Patched with a warning. A better fix for quaternion bones: q' = W q W^-1 is linear in
   the four channels, so keys and their handles can be transformed exactly (not done).
7. Small: the sidebar label "Tentacle.bendy.001, 3 bendy bones selected" is cut at the default sidebar width (picture `..._10_sidebar_bendy_active.png`);
   the refusal for a second Convert ends with "Select the bones of a chain first" although bones are selected.

## 5. Patch

Diffs in `review2\code_patch\` (`ops.py.diff`, `recipe.py.diff`, `rig.py.diff`), applied in `review2\code_patched\bfa_quick_bendy\`; `ui.py` and
`__init__.py` unchanged. Every change carries a "review patch" comment that says why.

| Patch | Before | After |
|---|---|---|
| `ops.py`: Action `SKIP_SAVE` | after Grow the menu entry grows | window step 8: the entry converts the keyed chain (Action Automatic) |
| `ops.py`: report order (summary first, warnings last) | status bar: "1 chain(s) became 1 bendy bone(s)" | status bar: "Keys on the replaced bones are NOT moved ... lost" |
| `recipe.py`: `handle_factor()` used by `fit_ease` | model 197 mm off a half circle; fit made it worse | model within 3 mm; drawn curve better in 7 of 7 fitted cases |
| `rig.py`: warning when keys were resampled | silent | "Keys of N bone(s) were re-sampled to one key per frame (quaternion rotation) ..." |
| `rig.py`: Remove warns about keys on removed controls | silent loss | "Keys on the removed controls are lost (not moved back ...). Ctrl+Z brings them back" |
| `rig.py`: selection only of visible bones | hidden-collection bone converted | 1 chain, 2 bendy bones |

Re-run on the patched copy (`review2\rerun_patched\`): RUN_ALL PASSED; every result identical to the builder's except the fit-dependent ones
(`t_follow`, `t2_bend` s12 one and two units, `t_meshes` tentacle one unit, and the summary line "s12 2 units 51.0 to 3.4 mm"; was 11.0). My tests:
`r2_keys` identical numbers; `r2_defects` A, C, E, G as described above; `r2_fit` as in 3.2. Window: TRY_ME 1 to 8, 22 of 22 checks.

## 6. Not checked

- TRY_ME 9 to 11 in a window (step 9 was run headless as written); clicking menu items and sidebar buttons with the mouse (accelerator keys and
  operator calls as the entries make them were used); dragging the Move gizmo or a click-drag with the Move tool (only Ctrl+W / Ctrl+E).
- The patched recipe on chains with more than 14 bones, Rigify rigs, other actions and NLA strips, older Blender versions.
- An exact (key-preserving) move of quaternion keys; re-parenting children to the key-carrying control.
- The maintainer's own settings (all windows used factory settings, the Bforartists keymap).
- Absolute paths in scripts (section 7) were not changed.

## 7. Scan for what must not be published

Add-on (`bfa_quick_bendy\*.py`), `FINDINGS.md`, `TRY_ME.md`, `NATIVE_NEEDS.md`, `logs\summary.md`: no absolute paths, user names, e-mail addresses
or tool words. Absolute local paths (work folders, program locations; no user folder or name) are in `tests\make_mesh_fixtures.py`, `tests\q1_puppet.py`,
`tests\t7_plain.py`, `run_all.sh`, `run_bfa.sh`, `run_plain.sh`, `run_live.ps1`, `launch_user_window.ps1`: make them relative or environment-based
before any of these is published. No user-folder path in `results\` or `logs\`. The review's own scripts (`review2\run_head.sh`, `review2\live\run_win.ps1`)
contain machine paths too; they are tooling, not for publishing.

## 8. Files (all under `review2\`)

- `REVIEW2.md`
- `code_patch\ops.py.diff`, `recipe.py.diff`, `rig.py.diff`; `code_patched\bfa_quick_bendy\` (the version to hand over)
- `tests\r2common.py`, `r2_keys.py`, `r2_defects.py`, `r2_fit.py`, `r2_bbone_model.py`, `r2_tryme9.py`, `r2_t7keys.py`, `fit_table.py`,
  `cmp_results.py`, `probe_keymap.py`; `run_head.sh`
- `live\tryme_driver.py`, `live\run_win.ps1`; `launcher_copy\` (the builder's launcher, script and tentacle file, run from here)
- `rerun\`, `rerun_patched\` (copies of the builder's tests with `run_all.sh`), `variants\B\` (the ease-to-3 variant, not proposed)
- `results\` (`r2_*_builder.json`, `r2_*_patched.json`, `r2_fit_variantB.json`, `live_tryme_*.json`, `r2_t7keys_plain.json`), `logs\` (one log per
  run, `window_runs.log`), `screens\live_tryme_builder_*.png`, `screens\live_tryme_patched_*.png`, `launcher_copy\screens\launcher_tentacle.png`
