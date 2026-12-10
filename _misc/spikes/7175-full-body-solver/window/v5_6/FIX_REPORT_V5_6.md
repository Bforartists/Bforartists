# Fix report v5.6 (after the review of v5.5 and the user's decision on pins)

All runs headless (`bforartists.exe -b --factory-startup -t 1`, a fresh copy of the rig and a fresh settings folder per run). No window opened, no process touched (the two bforartists processes that were running, ids 3768 and 36196, were the same before and after), nothing outside `v5_6_window\` written, no git, no add-on enabled, no other folder touched.
Kit solver files `code\puppet.py` and `code\solver\solve_puppet.py` are byte-identical to v5.5 (`cmp`; sha1 `ac71e0e2...`, `bbef760b...`). Changes: `code\puppet_window.py`, `launch_user_window.ps1`, `TRY_ME.md` (new text). Markers `# R55 (item N): why`. The RV55 patch (review of v5.5) was already in; its object-transform / body-carrier signature hunk is gone together with the machinery it served.
Paths: copied `v5_5_window` without `review`, `session`, `tmp`, `logs`, `userres_*`; the results of v5.5 that came with the copy (`tests\logs`, `tests\out`, `tests\tmp`, `results`) were moved to `old_v55_results\` so no old file can be mistaken for a new one (I moved, not deleted). Before running anything I grepped the copy for `v5_5`, `v5_4`, `v5_3`: found and changed to `v5_6_window` in `launch_user_window.ps1`, `run_headless_w5.sh`, `run_hl.sh`, `run_probe.sh`, `tests\run.sh`, `tests\run_regress.sh`, `tests\rv\rr.sh` (new, from the reviewer's `rr.sh`); a docstring in `tests\scripts\rv_common.py` named old folders and was reworded; the reviewer's `rvr.py`, `rtcheck.py`, `probe.py` point at v5_2/v5_3 code and were left out of the copy (`old_v55_results\`). After the work the same grep finds nothing outside `old_v55_results` and the logs. `code\run_bfa.sh` has a default `WORK` of `...\wp_d_puppet\v5` that the kit runners always override (not a v5.x result folder; unchanged).
Raw output: `tests\rv_run\out` (json) and `tests\rv_run\logs` (logs) for the new scripts in `tests\rv\`; `tests\out`, `tests\logs` for `tests_headless.py`, the regress set and the launch files. Runners: `tests\rv\go.sh <tag> <plain|rigify> <script> ...` (calls `tests\rv\rr.sh`), `run_hl.sh`, `tests\run_regress.sh`.
Every drag is measured per mouse move: `r5.drag` = one `Drag.move` per mouse move, the evaluated rig read after every move, then settle / polish to rest, then release (the reviewer's harness; the clock pattern with 16.7 ms events and the 8 ms timer of `rvw.py` was not re-run, see "not tested").

## Item 1: pins and locks only hold while the tool is used : PASS (one deviation: tolerance 0.05 mm)

What changed (`code\puppet_window.py`):
- `Core.wp` (`:208`, written at `:181` after every drag of the tool, in `recapture_pins` `:284`): the evaluated joint positions and orientations the tool last wrote. It is stored with the pins in the armature's ID property (`PINS_KEY`, now `_puppet_pins_v56`, `{"pins":..., "wp":...}`, `:300`, `:309`), so undo, redo and file load bring back the pins and "what the tool wrote" of the same undo step.
- `Core.rig_diff` / `Core.check_pins` (`:325-345`): compares the evaluated rig with `wp`; if any joint is more than `TOL_MM` away (or an orientation entry more than `TOL_ROT`, `:42`) every pin is planted again on its joint (position and rotation), `wp` is updated, the pins saved, one green line says so. Called at every press (`begin_drag`), on tool re-entry / after undo-redo / after a frame change (`tool_sync` via `check_due`, `:981`, `_frame_change` `:887`), and before a pin / lock switch outside a drag (`toggle`, `:260`).
- Removed, not left dead: `limb_controls`, `limb_sig`, `stamp`, `gaps`, `away_mm`, the pin signature (`sig`) in save / load, `frame_flag`, `_lc`, `Drag.ramp` / `advance_ramp`, `RAMP_MM`, `RAMP_ROT_MOVES`, `AWAY_MM`, `AWAY_DEG`, `SIG_TOL`, `_rot_deg`, `_orthonormal`, the AWAY text in the sidebar and the hover label, the line from the pin to its joint in the overlay.
- Deviation from the test instructions: the tolerance is **0.05 mm** (orientation 1e-4), not 0.01 mm. With 0.01 mm, Ctrl+Z of the tool's own drag gave false alarms of 0.018 mm / 1.9e-5 on the plain rig (2 of 187 random undo checks; the pins would then have been planted again, 0.018 mm from the exact stored place). A hand edit is orders of magnitude larger (the smallest in the tests was 0.87 mm). Say if you want 0.01 mm back.

Acceptance (`tests\rv\q2_pins56.py`, out `tests\rv_run\out\q2_*`, 12 checks, 12 PASS, plain and Rigify FK; Rigify IK numbers are in the same json):

| case | result |
|---|---|
| A. FK body control moved 128 mm by hand, feet planted; next drags (12 and 30 moves) | pins planted on re-entry (pin vs joint 0.0 mm, message shown); first-frame movement of the pinned joints **0.0 mm** (both rigs); they end 0.00-0.03 mm from where the hand edit left them; the dragged hand moved 131-141 mm |
| B. whole character moved 300 mm by Rigify `root` / by the armature object (both rigs for the object) | pins and one hand pin planted on the joints (0.0 mm); next 12-move drag: pinned joints first frame 0.0, worst frame 0.01 mm, end 0.02 mm; next 30-move drag: worst frame 0.26-0.29 mm, end 0.02 mm; hips follow the dragged hand 5.5 mm (normal follow). Same on Rigify IK legs (first frame 0.0-0.03) |
| C. Rigify heel roll 30 deg (IK, foot moved 84.6 mm by the edit), `hips` tilted 25 deg (feet moved 461 mm by the edit), `chest` twisted 25 deg with the chest pinned | kept: first frame 0.0 mm; after 12 and 30-move drags the pinned feet / hips / chest are 0.00-0.71 mm from where the edit left them; the edited control's matrix changed by 0.0000 |
| D. animated torso (keys 1 and 20), feet planted at frame 1, frame change to 20, auto key drag at 20, back to frame 1 | pins on the joints after the frame change (0.0 mm; the feet had moved 128 mm with the animation); first frame of the drag 0.0 mm; frame 1 pose changed by the drag at 20: **0.0000 mm** (no jump keyed); feet at frame 1 are on the original plant (0.0) |
| E. re-entry with nothing changed / check after the tool's own drag | no message, no replant (`replanted` False), next drag 0.0 mm |
| random undo / redo sessions (`q6_random.py`, the v5.5 review's op mix, a third in Auto key), 60 sequences x 30 ops per rig | plain: 401 undo / redo checks, **0 mismatches** (pose channels, pins, key count), handler ran every time; Rigify (ORG map): 389 checks, **0 mismatches**. Pinned joint moved during a drag: worst 1.64 mm (plain) / 1.59 mm (Rigify), 0 over 2 mm, 0 "slip" rows |
| the check after those undo / redo steps | landing on a state made by a hand edit: planted again 46 of 46 (plain), 45 of 45 (Rigify). Landing on a state made by the tool's own drag / switch: 355 (plain) and 344 (Rigify) landings, 26 and 23 planted again, **all of them on the `seq start` state** which the harness itself restores outside the tool (`restore_all`): so 0 false replants of the tool's own states |
| the older random test `rv_undo.py` (12 sequences per rig, `run_regress.sh`) | 73 / 72 checks, 0 mismatches, worst pinned move 1.65 / 1.59 mm |

Regression against the reviewer's patched v5.5 (same scripts, `q1_fixA.py`, 13 starts x 7 drags on Rigify, 10 on plain): 1131 (Rigify) and 800 (plain) numeric metrics compared, 3 differ (two move counts of "unfollowed" 20 to 23 and 20 to 21, one mesh worst frame 33 to 26 mm, all timing-budget dependent); drags with a red line 12 and 12 (Rigify), 0 and 0 (plain). `tests_headless.py` (kit tests 1-19): plain vs v5.5 0 of 853 numeric leaves differ (timing leaves excluded); Rigify DEF map 4 differ (test 19, 5.07 to 5.46 mm, 0.003 to 0.11 mm); Rigify ORG map 8 differ, all in the budget-dependent flick / release tests (11, 12, 16). `tests\cmp_headless.py` lists them.

## Item 2: lock and pin colouring : PASS (stand-in test only)

`code\puppet_window.py`: `tinted_segments()` (`:731`), `TINT_BLUE`, `TINT_RED` (`:728`), the draw call (`:762`), the legend line "bone tint: blue = ... red = ..." (`:815`), the error path (`:829`).
Test `tests\rv\q8_tints.py` (stand-ins for gpu / blf / view3d_utils / bpy.context, as the v5.5 reviewer's `q8_overlay.py`; screen coordinates are the stand-in projection, not a real view). Out `tests\rv_run\out\q8_tints_*.json`. Both rigs; plain numbers:

| case | tinted segments | endpoints (stand-in px) |
|---|---|---|
| 1. LOCK stop on `RightForeArm` (one child) | **1** (1 blue, 0 red) | `RightForeArm` (559, 524) to `RightHand` (490, 523) |
| 2. PIN rotation on `Spine2` (3 children) + PIN location on a foot | **3** red, 0 blue (the foot location pin gives nothing: dot only) | `Spine2` (700, 502) to `Neck` (700, 550), `LeftShoulder` (706, 535), `RightShoulder` (694, 535) |
| 3. LOCK joint + PIN rotation on `Hips` (3 children) + LOCK on a leaf joint (`HeadTop_End.tip`) | **6** = 3 blue + 3 red; the leaf gives none (marker only) | `Hips` (700, 388) to `Spine` (700, 427), `LeftUpLeg` (727.6, 377.5), `RightUpLeg` (672.4, 377.5), each twice (blue, red) |

Rigify gives the same counts (1 / 3 / 6: `farm_R`-`hand_R`; `spine3` to `neck`, `clav_L`, `clav_R`; `hips` to `spine1`, `thigh_L`, `thigh_R`). Blue line width 11 px (alpha 0.45), red 6.5 px (alpha 0.6), skeleton line 2.0 px, so thicker and semi-transparent; blue is drawn first, red on top. The legend line was drawn in all cases, no error.
Error path: a forced `ZeroDivisionError` inside the draw, three draws in a row: the traceback is printed **once** (`traceback_printed_times` = 1), the red text "overlay error: ZeroDivisionError (see console)" is drawn in every one of the three; after the cause is removed the next draw clears the error state and the text. The old code printed `repr(e)` once and then drew nothing.
Not tested: the real drawing (colours, widths on screen, overlap with the dots).

## Item 3: Notes box last, folded when long : PASS (stand-in layout)

`code\puppet_window.py`: the box moved to the end of `VIEW3D_PT_puppet_w5.draw` (`:652`), `notes_open` property with get / set on `Core.notes_open` (`:604-608`; unset = open only when the notes have at most `NOTES_OPEN_MAX` = 8 sidebar lines, `:41`). `tests\rv\q3_sidebar.py` runs the real `draw()` against a recording layout stand-in: order is joint switches (item 2) < pin list (item 18) < notes (item 27) of the call list; 60-line notes: closed by default, 0 lines drawn, 60 after one click; 1-line notes: open by default, 1 line, 0 after a click. The launch files' notes are 12-48 lines (v5.5 review), so most start folded.

## Item 4: launcher : PASS

`launch_user_window.ps1`: the `-DryRun` return now comes right after the command line is built, before the session folder, the copy, the launch json, the settings folder and the preferences run (v5.5: all done before the return). Environment: `BLENDER_USER_RESOURCES`, `TEMP`, `TMP`, `PYTHONDONTWRITEBYTECODE`, `PUPPET_W5_SELFTEST` are saved, set inside `try`, restored in `finally` right after `Start-Process`.
Test (`tests\out\item4_launcher.txt`): three `-DryRun` calls (plain, rigify, arp launch file) printed correct command lines; the list of files under `v5_6_window` (outside `tests` and `old_v55_results`: names, sizes, times) was identical before and after; a sentinel `TEMP`, `TMP`, `BLENDER_USER_RESOURCES` in the caller's session were unchanged. Then the real path with `PUPPET_BFA_EXE` pointing at `whoami.exe` (a stand-in; I cannot start Bforartists): it copied the blend, made the folders, "started" PID, and afterwards the sentinel variables were back and `PYTHONDONTWRITEBYTECODE` / `PUPPET_W5_SELFTEST` empty. Bforartists processes before and after: the same two ids. That stand-in run left `session\plain_*.blend`, `last_user_pid_plain.txt`, the empty `userres_user_plain`, `tmp`, `logs` in `v5_6_window` (harmless; delete if you like).
Not tested: the real start of Bforartists from the launcher.

## Item 5: false "could not follow" line : checked, nothing more

The RV55 hunk is in (`code\puppet_window.py:184-189`: the red line keeps only joints whose change since press differs from the solver's; the kit's list stays in `unfollowed_kit`); the hover-label hunk is in (`:791`). Measured effect equals the reviewer's patch: 12 drags with a red line on Rigify, 0 on plain (see item 1, regression).

## Item 6: save marks the session unsaved; Save As then Revert : half fixed

- Save As then Revert (fixed, cheap): new `save_post` handler `_save_post` (`:899`, registered in `_HANDLERS`) keeps `CORE.filepath` current. `tests\rv\q3_save.py` (Rigify): after Save As the core path is the new file and after Revert the tool is **still on** (`ready` True); the same script with the handler removed (`q3_save_contrast.py`, `NO_SAVE_POST=1`): path stale and the tool **off** after Revert (`ready` False). So the test sees the bug and the fix.
- "Session is unsaved right after every save": **not reproducible and not fixed.** In `-b`, `bpy.data.is_dirty` stayed False through hide, save with the tool active, re-hide and a second save, so the effect (if any) comes from the window's own handling, which I cannot run. Listed as a known edge in `TRY_ME.md`. Since an object hide from a timer does not set the flag headless, the likely culprit is the UI-property writes (`overlay.show_bones`) around the save, but that is a guess.

## Item 7: TRY_ME.md : done

Rewritten for an animator: three start commands (plain, rigify, `-Launch <file>`), `-DryRun`, keys, the pin rule in two sentences, colours (including the tints and the red "overlay error"), rough edges (the four you named, plus hips control, plain twitches, stale pin dots after a sidebar edit, save, not tested in a window), how to leave the tool.

## Other runs

- `tests_headless.py` on both rigs (plain, Rigify DEF map, Rigify ORG map): exit 0 each, results `tests\out\hl_plain`, `hl_rigify_def`, `hl_rigify_readorg`; compared with v5.5 above.
- Eight launch files, headless (`tests\rv\q5_launch.py`: map and blend load, `window_setup.prepare`, one drag of the farthest joint with the root pinned, Ctrl+Z), out `tests\out\launch`:

| launch file | joints | pins at start | drag moved | root pin moved | Ctrl+Z pose back |
|---|---|---|---|---|---|
| arp `launch.json` | 26 | 0 | 80.0 mm | 0.0 | 0.0000 |
| rigcreator `launch.json` | 27 | 0 | 80.0 | 0.0 | 0.0000 |
| mixamo `launch.json` | 27 | 0 | 80.0 | 0.0 | 0.0000 |
| cloudrig `launch.json` | 26 | 0 | 80.0 | 0.0 | 0.0000 |
| quadruped `launch.json` | 36 | 0 | 78.8 | 0.0 | 0.0000 |
| quadruped `review\launch_auto2.json` | 36 | 8 (default pins) | 72.3 | 0.1 | 0.0000 |
| tube `launch.json` | 13 | 0 | 79.6 | 0.0 | 0.0000 |
| tube `review\launch_T12_review.json` | 13 | 0 | 67.4 | 0.4 | 0.0000 |

The test instructions listed six launch files and said "eight": I ran those six plus `quadruped\launch.json` and `tube\launch.json`.
- Regress set `tests\run_regress.sh` (v5.5's undo / mode / autokey / clamp / pinframe): all 10 exit 0 after I created the missing `tests\out\mode` folder (the first `mode_*` runs failed on that, a harness folder, not the code); mode json shows tool on: bones hidden, meta-rig hidden; object / edit mode: shown again.

## What failed or was skipped

- Tolerance deviation (0.05 mm instead of 0.01 mm), above.
- Unsaved-after-save: not reproducible headless, not fixed.
- Not changed, as not asked: the quadruped notes still say the paws are pinned by default while `quadruped\launch.json` has no `"default_pins": true` (v5.5 review finding 6); the tube notes name a map the launch file does not load.

## What was not tested

- Anything in a real window: drawing of tints / markers / error text, the sidebar layout and the checkbox, the real launcher start, mouse and timer rates (the `rvw.py` clock pattern with coalescing was not re-run; my per-move numbers come from `Drag.move` per move and settle / polish).
- The tick check while the tool is active and the rig changes through the sidebar or N panel (no press, no undo): pin dots stay where they were until the next press, by design (only press, re-entry, undo / redo, frame change, switch trigger the check); stated in `TRY_ME.md`.
- Frame change on a Rigify IK rig with auto key (only the FK torso animation was tested); animated rigs from the variety set; linked or library-overridden rigs.
- The new rule on the variety rigs other than through `q5_launch.py` (one drag, one undo; no hand edits there).
- File load of a file saved by v5.5 (its `_puppet_pins_v55` property is ignored; the pins of such a file are lost, the new key starts empty).
