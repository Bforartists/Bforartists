# Review: Quick Bendy Bone prototype (#7292)

Independent review of the add-on `bfa_quick_bendy` and its records (`FINDINGS.md`, `NATIVE_NEEDS.md`, `TRY_ME.md`).
All paths are relative to the work folder `7292_bendy`. Window runs: Bforartists build 0f4690e8647c, and plain Blender 5.4 alpha
daily 4fbd8b2332fd where it says "plain". Each window run is one line in `review/logs/window_runs.log` (33 runs).

## 0. The Ctrl+Z crash: cause and cure

**Measured.** Called the way the interface calls it (the operator pushes its undo step), the add-on did not crash in any window run:

| What ran (real Ctrl+Z / Ctrl+Shift+Z key events, the redo-panel repeat call) | Tries | Crashes |
|---|---|---|
| Convert from Edit Mode, original add-on (`w16`) | 3 | 0 |
| Convert from Pose Mode, original (`w17`) | 3 | 0 |
| Grow from Pose Mode, original (`w22`) | 3 | 0 |
| Convert, then the sidebar slider (no undo push, as in the interface), then Ctrl+Z, mode changes, Ctrl+Shift+Z, original (`w20`) | 3 | 0 |
| Convert from Edit Mode, original, **plain Blender** (`w25`) | 3 | 0 |
| Built-in Subdivide in Edit Mode, then Pose Mode, Ctrl+Z x2, Ctrl+Shift+Z x2, Ctrl+Z x3 (`w23`) | 3 | 0 |
| Patched copy: Edit Mode, Pose Mode, real clicks in the redo panel (`w27` to `w30`; `w27` stopped after its first try on a fault in my script) | 8 | 0 |

One try = convert, two redo-panel changes (Units: Per Bone, then Number 2), Ctrl+Z, Ctrl+Shift+Z, Ctrl+Z, Ctrl+Z x2,
Ctrl+Shift+Z x3, the operator once more, Ctrl+Z; after every step the dependency graph is evaluated and the bones, constraints and
vertex groups are compared with the expected state. Every comparison passed (bone names, constraint count, group names).

Crashes appeared only when the undo history did NOT contain a change that was made (7 runs, all "crash file written"):

| What ran | Program | Result |
|---|---|---|
| Operator called through `bpy.ops` with the default `undo=False`, then Ctrl+Z, Ctrl+Shift+Z (`w21`) | Bforartists | Ctrl+Z gave 12 bones but kept the 3 new vertex groups; Ctrl+Shift+Z crashed in memfile undo (`read_undo_tag_all_noundo_ids` > `collection_foreach_id`) |
| Same (`w26`) | plain Blender | same crash |
| Minimal operator, NO add-on code (`review/live/min_ops.py`, Pose > Edit > add/remove bones > Object > link one empty collection > Edit > Pose), called without undo push, Ctrl+Z, Ctrl+Shift+Z (`w31`, `w33`) | both | same crash |
| Redo-panel repeat made from Python without undo push (my first driver version; `w09`, `w10`, `w11`) | Bforartists | same crash on the second repeat |
| Unpushed Subdivide + mode change, then Ctrl+Z (`w24`) | Bforartists | no crash, but a mixed state (12 edit bones, 24 evaluated pose channels) and the work lost for redo |
| Unpushed convert, then Ctrl+Z (`w18`, `w19`) | Bforartists | no crash, mixed state: 12 bones but 3 constraints and the 3 merged vertex groups kept; the mesh loses its weights for good |

**Cause (inferred from the above, not proven for the builder's exact runs).** The builder's live test ran the operator from a timer
through `bpy.ops` (default `undo=False`), and in run 1 also `bpy.ops.ed.undo()`, after other steps had been pushed. The conversion was then
outside the undo history; memfile undo restores some data and reuses the rest, so pose channels and bones disagree (their
`bone_get_indexed` / `BKE_pose_eval_bone` crash) or the scene points at a freed collection (the crash seen here). This is a limit of
Blender's undo (same in plain Blender, same with no add-on code), not a fault in the add-on's own path. The script version that crashed
for the builder is no longer on disk: a copy of the current `tests/live_t9.py` (`w04`, `w05`) never crashed because Ctrl+Z had no undo
step to go back to (5 presses, nothing changed).

**Cure.** Nothing in the add-on's convert path needs changing for a user: one undo step per call, ending in Pose Mode (a memfile step), is
right. Scripts and tests that call the operator and then undo must pass `undo=True`
(`bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, ...)`; same for `ed.undo_redo`). The one real path that still changed bone
data outside the undo history was the sidebar sliders (window-manager properties: the interface pushes no undo step for them); the patch
replaces them (section 6). That path did not crash in 3 window tries (`w20`), but it is the same class.

**Smallest reproduction for a bug report:** `review/live/min_ops.py` + `review/live/win_driver.py`, scenario
`npop-min:obj,collonly:POSE:POSE` on a copy of `blend/s12.blend` (`review/live/run_win.ps1 -Scenario "npop-min:obj,collonly:POSE:POSE" -Reps 1`,
add `-Prog plain` for Blender). A one-file version on the factory scene (`review/live/repro_unpushed_undo_crash.py`) did NOT crash
(`w32`); making a one-file reproduction is open. Safest workaround for the hands-on: use the menus, the redo panel and the keyboard, not the
Python console, between a conversion and Ctrl+Z.

## 1. Verdict

**Ready with warnings, with the patched copy** (`review/code_patched/bfa_quick_bendy`, or the three diffs applied to the builder's folder:
the launcher loads the builder's folder). The builder's version as it is is not ready for the hands-on: after every Convert the redo panel
shows the Grow options (Grow From, Unit Length) and hides Units and Keep Weights, so TRY_ME steps 1, 2 and 5 cannot be done (picture
`review/screens/w27_patched_edit_look_redo_panel_open.png`, taken before the redo-panel patch, ops.py then equal to the builder's), and
TRY_ME warns about a crash that the menu path does not have. The recipe itself holds: every headless number of the builder was reproduced
exactly, and rotated/scaled armatures and twisted chains work.

## 2. Holds (reproduced)

The builder's headless tests were re-run unchanged with my runner (`review/tests/run_builder.py`, results in `review/results/rerun_orig/`):
`t2_bend`, `t3_stretch`, `t4_options`, `t5_undo`, `t6_remove`, `t_chains`, `t8_register`, `t_edit_grow` give result files identical to the
builder's `results/*.json` (byte-for-byte after JSON normalisation). So T1 to T6 and T8 hold as written: rest displacement at most 4.8e-7 m,
section angle 1.49 deg (3 units) against 4.54 on the plain chain, Stretch tip 0.0 m / 0.640 m, 160 of 160 option combinations, 0 differences
after headless undo, Remove gives the plain chain back. The Auto segment table (E10, recomputed from `recipe.auto_segments`) equals the
FINDINGS table cell for cell. In the window: menus with icons, operator result (12 plain bones > 4 controls + 3 bendy bones, 3 Stretch To,
3 merged groups) as reported.

Also measured here (`review/results/r_edges_orig.json`):
- Rotated (30/20/45 deg) and scaled (1.5, and 0.4/1/2 non-uniform) armature object (E2): rest displacement 2.4e-7 m, controls 0.0 m from the
  old joints, the same segment counts (5 each) as without the transform.
- Chain twisting 150 and 180 deg along its length (E3): rest 7.2e-7 m; 60 deg bend against the plain chain: centre line 5.7 / 11.3 mm
  (per bone) and 5.1 / 11.2 mm (3 units), the same as the untwisted T2 numbers; largest section angle 1.80 / 1.49 deg.
- Part of a chain (the middle 2 of 6 bones, E6): rest 1.2e-7 m, the bone after it hangs on the new tail control and did not move (0.0 m).
- Grow from Pose Mode from a plain bone, then again (E7): the second unit shares the first unit's tail control, as described.
- A window picture of a bent pose: `review/screens/w27_patched_edit_look_bent_pose.png` (and `w30_..._bent_pose.png`): the mesh bends
  smoothly; the viewport redraws when `wm.redraw_timer` is called after setting the pose.
- Q1 reasoning (read the script and results, not re-run): a converted rig's deform hierarchy hangs on non-deforming controls, so a pose tool
  must read the skeleton from the controls. Agreed.

## 3. Changes (claims that do not hold)

| Claim (record) | Measured here |
|---|---|
| FINDINGS short answer, T5, T9: "Ctrl+Z after the operator crashed Bforartists in the real window in all three tries" | 0 crashes in 15 tries of the original through the interface path, 3 of them in plain Blender; crashes only when the operator or the redo was called without an undo push (section 0) |
| T9: "whether any operator that changes the bone count crashes on Ctrl+Z in this build with the add-on absent was NOT tested" | Tested: Subdivide then Pose Mode, 3 of 3 without crash; a minimal operator without add-on code crashes exactly like the add-on when called without undo push |
| T9: "The redo panel did not show ... so it was not looked at" | Looked at: it shows the Grow options after a Convert (no Units, no Keep Weights). Patched |
| TRY_ME 1, 2, 5: change Units / switch Keep Weights in the redo panel | Not possible with the builder's version (same cause). Possible with the patch: real clicks Units > Per Bone redid the operator, 7 > 25 bones (`w30`) |
| `ui.py` header: "a property update, so one undo step per drag" | False: window-manager properties get no undo step from the interface (`ID_CHECK_UNDO` excludes the window manager). Ctrl+Z after a slider move took back the whole conversion (`w20`) |
| `t_edit_grow` "edit settings (sidebar sliders)" pass | Moving ONLY Ease In set Segments of all 3 selected bendy bones from 11 to 8 (the slider's stale value) (E1) |
| FINDINGS "not checked": animation curves "(the operator only warns)"; rig.py header: warns for constraints and drivers | Keys get no warning at all: F-curves of `Tail.003`/`Tail.004` stay on the removed names, the mesh at the keyed frame is 1.69 m from the keyed pose after conversion (E4). Patched: a warning |
| NATIVE_NEEDS 2: "in the real window Ctrl+Z crashed ... in Edit Mode and in Pose Mode alike" | Not a property of the recipe; see section 0. The rest of item 2 (an Edit Mode undo step stores only edit bones) is right and is why ending in Pose Mode is correct |
| ops.py header: the crash as the reason for ending in Pose Mode | The reason holds without the crash; comment corrected in the patch |
| T9: "the viewport did not redraw" | It redraws with `bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)` after setting the pose |

## 4. Defects the builder's tests did not show

1. **Redo panel shows the wrong options after Convert** (serious for the hands-on): `draw()` decides "grow" from the current mode, and the
   operator always ends in Pose Mode. Units, Number and Keep Weights cannot be reached; every menu conversion stays at Units = One. Patched.
2. **Sidebar sliders outside the undo history, and they overwrite each other** (E1, `w20`): see section 3. Patched (the panel now shows the
   active bendy bone's own Segments/Ease In/Ease Out, and "Copy to Selected" runs `armature.bfa_quick_bendy_edit`, one undo step: Ctrl+Z took
   it back in 8 of 8 window tries).
3. **Keys of the replaced bones are lost silently** (E4). Patched with a warning only; moving keys to the new bones is open.
4. **Explicit Convert on an already converted chain nests units**: 6 plain bones > 7 > 49 bones and 21 Stretch To (E5, `w16`). Only reachable
   from scripts (the menu's Automatic action grows a unit instead: 7 > 9 bones). Patched: bones of a unit with controls are skipped, a second
   explicit Convert is refused with a message.
5. **Convert started in Pose Mode uses the edit-bone selection, not the pose selection** (E9): with Tail.005 and Tail.006 selected in Pose
   Mode, 3 bones were converted (Tail.001, .005, .006). Script-only path (the Pose menu only grows). Not patched.
6. **Remove with one shared control selected removes both neighbouring units** (E8: middle control > units 1 and 2 removed, 1 left). Probably
   intended ("or one of its controls"), but TRY_ME 9 only speaks of a bendy bone. Not patched.
7. **The drawn bendy bone leaves the mesh on curved chains with few units** (`r_follow`): 2 units on `s12`, the B-Bone curve lies 59 mm
   (mean) and 113 mm (max) from the tube's centre line in rest, tube radius 100 mm; posing changes this by under 0.3 mm. The deformation is
   still right (rest 0.0 m); it is a look and default question (Units = One is the default). Picture: `review/screens/w27_crop_check.png`.
8. Inferred from the code, not measured: in Edit Mode a bone counts as selected when its head and tail are selected, so an unselected bone
   between two selected connected bones is converted too.
9. Small UI points: the Grow entry has the icon `EXTRUDE_REGION` in the Armature menu and `BEND` in the Pose menu; the sidebar button reads
   "Quick Bendy Bone" but grows in Pose Mode; the splash screen covers a window started with these arguments (seen in my runs; the launcher
   does not close it); TRY_ME 4 asks to turn Stretch off in the redo panel after pulling a control, when the panel is already gone.

## 5. Code reading

- Headers: every file has purpose, connections and limits (rule 8). Corrections: `ui.py` undo claim (false), `ops.py` crash reason,
  `rig.py` header "3. Back to the mode the user started in" (convert returns in Edit Mode and the operator then goes to Pose Mode),
  `recipe.py` "Chains are found through use_connect" (also a gap under 0.2 % counts, `rig.snap_armature`).
- Conventions (rule 7): every menu entry and button has an icon; the panel title has none; checkboxes sit before their labels (seen in the
  redo panel picture); plain words, no "data-block"; `REGISTER`, `UNDO` on all three operators; one undo step per call (verified in the window).
  Two redo-panel rows are both called "Number" (Units count and Segments count).
- Plain data only: confirmed for the result (T7 by the builder; the shape object sits in a "Bendy Shapes" collection that shows in the
  Outliner, excluded).
- Records (rule 9): no absolute paths, names or process words found in the three `.md` files.
- Launcher: dry run for `tentacle`, `s12` and a missing file (prints the command, creates nothing; the missing file stops with "file not
  found"). Read: own settings folder, `--factory-startup`, no event simulation, never touches other processes, loads the add-on from the
  builder's folder (so it runs the unpatched code). Not started for real (it has no self-quit).

## 6. Patch

Diffs in `review/code_patch/` (`ops.py.diff`, `rig.py.diff`, `ui.py.diff`), applied in `review/code_patched/bfa_quick_bendy/`; `recipe.py`
and `__init__.py` unchanged. Every change carries a "review patch" comment that says why.

| Patch | Before | After |
|---|---|---|
| `ops.py`: `done_action` (hidden, skip-save) set by execute; `draw()` uses it | Redo panel after Convert: Grow From, Unit Length | Units, Number, Keep Weights; real clicks Units > Per Bone: 7 > 25 bones (`w30`) |
| `ui.py`: sliders = the active bone's own properties; "Copy to Selected" button | Ease In move rewrote Segments 11 > 8; no undo step | No window-manager property; Copy to Selected is one undo step (8/8 window tries) |
| `rig.py`: skip bones of an existing unit | Second explicit Convert: 49 bones, 21 Stretch To | Refused with a message, nothing changed (E5) |
| `rig.py`: warn about keys on replaced bones | No warning | "Keys on the replaced bones are not moved to the new bones: Tail.003, Tail.004" |

Re-run on the patched copy (`review/results/rerun_patched/`): `t2_bend`, `t3_stretch`, `t4_options`, `t5_undo`, `t6_remove`, `t_chains` give
results identical to the builder's; `t8_register` clean (the only difference: no window-manager property); `t_edit_grow` fails at its
first line because it sets the removed window-manager sliders (expected; that test needs rewriting). E2, E3, E6 to E10 identical to the
original. Window: 8 tries without crash, all checks passed except one try where my click opened the Units menu and that menu swallowed the
next Ctrl+Z (`w29` rep 0, a test fault; reps 1 and 2 passed).

## 7. Not checked

- The builder's exact crashing script versions (not on disk); a one-file crash reproduction.
- T7 (plain Blender reading a converted file) and Q2 (cost) were not re-run; Q1 was read, not re-run.
- The launcher started for real; the maintainer's own Bforartists settings (all runs used factory settings).
- Real typing into redo-panel number fields (only menu clicks); the Ease and Segments rows by click.
- Alt+click editing of all selected bones in the new sidebar rows.
- X-mirror in Pose Mode, two armatures sharing a mesh, a mesh in Edit Mode, Rigify rigs, older Blender versions (as in FINDINGS).
- Moving keys to the new bones (only the warning is added).

## 8. Files written (all under `review/`)

- `REVIEW.md` (this file)
- `live/run_win.ps1` (window runner: own PID, watchdog, stops after a crash file), `live/win_driver.py` (scenarios), `live/min_ops.py`
  (minimal operators, no add-on code), `live/builder_live_t9.py` (copy of the builder's live test, output paths and splash close changed),
  `live/repro_unpushed_undo_crash.py` (one-file attempt, did not crash)
- `tests/run_builder.py` (runs the builder's tests unchanged against either add-on copy), `tests/r_edges.py` (E1 to E10), `tests/r_follow.py`,
  `run_head.sh`, `rerun_all.sh`
- `code_patch/*.diff`, `code_patched/bfa_quick_bendy/`
- `results/` (`win_*.json`, `r_edges_*.json`, `r_follow_orig.json`, `rerun_orig/`, `rerun_patched/`), `logs/` (`window_runs.log`, one log per
  run), `screens/` (window pictures, `w27_*`, `w28_*`, `w30_*` are the ones referred to), `tmp/*.crash.txt` (the 7 crash reports)
