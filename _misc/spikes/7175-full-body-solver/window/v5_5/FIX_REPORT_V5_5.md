# Fix report v5.5 (after the review of v5.4)

All runs headless (`bforartists.exe -b --factory-startup`, fresh settings folder per run, copies of the rigs in `tests\rigs`). No window opened. Kit solver files `puppet.py` and `solver\solve_puppet.py` are byte-identical to `v5_3\code` (checked with `cmp`). Changes are in `code\puppet_window.py`, `code\window_setup.py`, `code\launch_user.py`, `launch_user_window.ps1` (plus `tests_headless.py`: map chosen by env var). Markers are `# R54 (finding N): why` (the first ones carry the full "review of v5.4").
Every number below is measured per mouse move with the window pattern (`Drag.move` once per move, the rig read after every move), not only at release. Raw output: `tests\out\`, logs `tests\logs\`, scripts `tests\scripts\` (reviewer's `rv_*.py` reused, new `t_pins.py`, `t_map.py`, `t_misc.py`, `probe_*.py`), runners `tests\run.sh`, `run_hl.sh`, `tests\run_regress.sh`.

## An error of mine to report first

My first test run used `run_headless_w5.sh`, copied unchanged, which still pointed at `v5_4_window`. It ran (about 2 minutes, then I stopped it) before I fixed the path. It overwrote in `v5_4_window`: `results\headless_plain.json`, `results\plain_map.json`, `logs\headless_plain.log`, `logs\headless_rigify.log` (that log is now 107 bytes: lost) and wrote `tmp\h_plain`. The code and the review folder of v5.4 were not touched. The overwritten results are reruns of the same v5.4 code (same numbers within timing noise) but the original files are gone. `results\headless_rigify.json` of v5.4 is intact and is the v5.4 reference below. The scripts in `v5_5_window` now point to `v5_5_window`.

## A. Findings 1 and 2: clamped read plus press offset (MUST) : PASS

`puppet_window.py:96-98` (offset, solver frame), `:105-106`, `:172`, `:174` (draw in rig frame), `:193-195` (mid-drag switches), `:272` (`read_pose()` clamped, as v5.3), `:842-843` (drag line in rig frame). The reviewer's patch idea, re-applied by hand.

| case (Rigify, `tests\out\final\*`, `rv_clamp.py`, `rv_pinframe.py`) | v5.4 | v5.5 |
|---|---|---|
| arm 115° back, 10 mm drag of the other hand | 0.0 mm | **10.0 mm** |
| deep crouch (knee 20.7° past limit), 10 mm drag | 0.0 mm | **10.0 mm** |
| head turned 80°, 10 mm | 10.0 | 10.0 |
| 200 mm drag, jump of unrelated joints (first frame) | 43 / 123 mm | **0.0 mm** (the 23.8 mm "unrelated" total is the head riding with the hand, same as v5.3/patch) |
| feet pinned, hips 100 mm down from arm-back start | 0.0 | **97.7** |
| out-of-limit pose left alone | no (snapped 26 / 105 mm) | yes (violation after release unchanged 114.9° / 20.7°) |
| touch writes nothing | yes | yes (0.000) |
| pinned joint, first frame: hips moved 150 mm | 149.6 mm | **0.1 mm** |
| pinned joint, first frame: chest moved 80 mm | 16.8 | **0.0** |
| pinned joint, first frame: IK stretched leg | 76.6 | **1.3** |
| pin = marker = rig (test 21 `_worst_pin_vs_rig_mm`) | 0.0 | **0.0** (slip ≤ 0.9 mm) |

Plain biped: same table gives 10.0 mm, first frame at most 0.01 mm. Results equal the reviewer's patch.

## B. Finding 3: pin-versus-joint rule (MUST, design) : PASS, with one open question

What changed (`puppet_window.py`): `Core.limb_controls/limb_sig/stamp` (`:342-`), `Core.check_pins` (one check; called at press `:437`, after undo/redo/load via `check_due` and the timer, on tool re-entry and after a frame change in `tool_sync`), `Drag` ramp (`:108-125`, `:127-143`), overlay marker drawn where the pin holds with a thin red line to the joint (`:832-`), "AWAY n mm" in the sidebar pin list and the hover label. The extra undo step on re-entry is gone.
The rule: each pin stores a signature of its own limb's controls (the joint and the joints above it up to the nearest branching joint, through the map's FK controls, IK target / pole / extras, limb switch, and the body control for the trunk). More than 2 mm (3° for rotation pins) from its joint = "away". Away and own-limb controls changed since stored = the pin follows (planted again at the joint). Away and limb unchanged = it holds its stored place, is drawn there, and the overlay says so. After every drag of ours all signatures are refreshed (our own writes do not count as the animator posing a limb). An away pin is not pulled in one frame: the solver gets the joint's own place at press and the held place advances toward the stored place by at most 6 mm per mouse move (orientation over 16 moves).
The check also reads the rig after `R.vl.update()` and runs on a timer tick, not inside the undo handler (there I measured IK legs read 9 m off right after a redo).

Measured (`t_pins.py`, `tests\out\pins_rigify_v55.json` vs `pins_rigify_v54.json` for v5.4 code in the same harness):

| case | v5.4 | v5.5 |
|---|---|---|
| FK body (torso) moved by hand, feet planted: pin movement on re-entry | 0.0 here (the review's harness saw 128 mm follow) | **0.0 mm**, message "2 pins held away ... foot_L 128 mm" |
| next drag, first-frame foot move | **128.1 mm** (one-frame yank) | **6.0 mm** (the ramp cap); 6.0 mm per frame for 12 frames; feet end 56 mm from the plant after a 12-move drag (72 of 128 mm pulled back) |
| same, after undo + redo (new pose, old pins) | 128.1 mm first frame | 6.0 mm first frame |
| Ctrl+Z once after re-entry | pins 0 mm moved, first frame 0.0 | same (no extra undo step now; state is the previous consistent one) |
| IK legs, body moved (feet do not move) | pins follow 0.11 mm | pins hold; 0.11 mm |
| foot limb turned on purpose (FK 505 mm; IK 170 mm) | follows; IK slip 18.8 mm (review) | follows; foot slip after next drag **0.0 / 0.1 mm**; other foot pin moved 0.0 |
| G/move of the body while the tool stays active (never detected before) | not detected | same as the first row (6.0 mm first frame) |
| frame change, torso animated, feet planted on frame 1, auto key drag on frame 20 | first frame 128.1 mm, feet pulled 128.1 mm | first frame **0.0**, feet moved by drag **0.0 mm**, pins planted again (128 mm) |
| reviewer's autokey case (pin on frame 20, drag on frame 1, `rv_autokey.py`) | foot pulled 157.8 mm, largest frame 192.6 mm, keyed | foot moved **0.001 mm**, largest frame 14.9 mm |
| plain biped | same shape (`pins_plain_v55.json`) | same numbers as Rigify FK |

The 6 mm first frame is not zero: a pin that was held away does start to pull on the first move, by design. A drag shorter than about 20 moves leaves the foot partly pulled back; the pin keeps its stored place, so the next drag continues the pull. Random undo sessions (`rv_undo.py`, 12 sequences each, `tests\out\undo`): 72 / 73 undo-redo checks, 0 mismatches, pose and pins exact. In those sessions `worst_pinned_moved_mm` was 65.6 mm in 2 (Rigify) and 1 (plain) drags: these are pins that were away (hand edit moved the body) and were pulled back by the ramp, not a stale pin; the v5.4 harness counted them as errors. I did not separately prove that each of the three was an away pin.
**Open question / choice made:** the frame-change rule. A pin belongs to the frame it was planted on, so after a frame change on an animated rig (armature has an action) every away pin is planted again where the joint is, even if its own limb controls did not change (animated torso with FK legs). Reason: holding it would drag an animated foot toward another frame's place and key it, moving a joint the animator did not touch. If the rig has no animation, a frame change does not touch away pins. The spec was ambiguous; I chose "never move a joint the animator did not touch". Second choice: the trunk (hips, spine) signature includes the body (`torso`) control, so a body move by hand makes a hips/spine pin follow and a feet/hands pin hold; a chest pin holds when only the body moved.

## C. Finding 4: persistent handlers, load_post (MUST) : PASS

`@persistent` on `_after_undo`, `_depsgraph`, `_frame_change`, `_save_pre`, `_load_post` (`:914-970`); handlers kept in `_HANDLERS`; `register()` twice (`:1071`) first calls `unregister()`; `unregister()` removes the timer (`:1092-1094`), handlers, tool, classes, draws, and gives hidden things back. `_load_post`: same file (Revert) = tool goes on, pins read from the file; another file or armature missing = `CORE.ready = False` (tool off), no hiding or unhiding by name.
`rv_file.py revert` (`tests\out\file\file_{rigify,plain}_revert.json`): after `wm.revert_mainfile` the undo, redo, depsgraph handlers and timer are present; place pin, drag foot, Ctrl+Z: pin vs foot **0.0 mm**, next hand drag moves the foot **0.001 mm** (v5.4: 150 mm). Register twice: ok, one handler of each kind; unregister: timer gone, 0 handlers left (`t_misc.py`).

## D. Finding 5: hidden meta-rig (SHOULD) : PASS (headless)

Hidden objects get the ID property `_puppet_hid` (with `update_tag`, else the undo step lacks it: found by a probe). `_give_back_objects` finds them by that property in this file only. After undo with the tool not active: `rv_file.py undo_hide`: META visible after Ctrl+Z (v5.4: hidden and stuck), also after enter+leave again. Save while active (`save_pre`): the saved file opens with META visible and the bones overlay on; after the next timer tick the session has them hidden again (`t_misc.py`). Opening another file: tool off, `flagged: []`, nothing hidden or shown by name. Not tested: with Load UI in a window.

## E. Finding 8: launcher (headless / dry run) : PASS

`launch_user_window.ps1`: `$Work = $PSScriptRoot` (env `PUPPET_BFA_EXE` can override the exe), all arguments quoted into one string (`$argLine`), new `-DryRun` switch (prints and returns, never starts). Dry run from `tests\space dir\kit copy\` printed correctly quoted paths (`tests\out\launcher_dryrun.txt`). Notes: no cut at 6 lines; the sidebar has a Notes box with all lines wrapped to 38 characters; the overlay shows the first 6 lines and a "N more lines: sidebar" pointer. Not tested in a window. `"default_pins": true` in a launch file now pins the map's `pins.default` (`Core.apply_default_pins`, called from `window_setup.prepare`): on the quadruped map it pins `fpaw_L, fpaw_R, hpaw_L, hpaw_R` and their end joints (8 pins; `t_misc.py`). The quadruped `launch.json` is in a folder I must not touch and does not yet carry the key: add `"default_pins": true` there.

## F. Finding 9: small UI : PASS (read from code, not seen in a window)

"Hide rig bones" label shortened (tooltip carries the rest), "Pick Puppet Pose in the toolbar"; after undo the last drag's numbers and message lines are cleared (`:927-932`). Skipped: Move tool's redo panel covering the key hint; the cancelled-mid-drag pin without an undo step.
Also done cheaply from finding 6: pin property renamed `_puppet_pins_v55` (hidden from the Custom Properties panel). Not done: what to do with pins saved in a file from an earlier session.

## G. Rigify map: `-Rig rigify` = readorg map : DONE, but the gain was not reproduced

`window_setup.prepare("rigify")` uses `maps\rigify__biped_light__readorg.json`; `-Rig rigify_def` the old map. `tests_headless.py` (both runs, `tests\out\rigify_*`): all internal checks pass in both.

| | v5.4 (builder's run) | v5.5 def map | v5.5 readorg |
|---|---|---|---|
| test 21 pin vs rig, worst | 0.0 mm | 0.0 | 0.0 |
| test 21 slip, worst | 0.89 mm | 0.90 | 0.90 |
| step ms, test 14 median / p95 / worst | 18.9 / 31.8 / 61.0 | 17.7 / 29.9 / 63.1 | 18.7 / 31.0 / 54.4 |
| tests 11/14/16 unfollowed entries | 0 | 0 | 0 |

My own 40-drag random comparison (`t_map.py`, pins on both hands, both feet, head, drag of hips/chest/neck/elbow/hands; `tests\out\map_*.json`, `mm_*`): unfollowed moves in total (drags with unfollowed), def vs readorg: FK plain 0 / 0; IK 68 / 68 (32 drags both); FK with hand edits 40 / 40 (40 drags both); **IK with hand edits 44 vs 59 (worse with readorg)**. Pinned DEF-bone drift (what the mesh shows) median 0.2 mm, p95 about 2 mm in both; the FK-with-edits worst case 141.6 vs 130.7 mm. Step times equal within noise. So here readorg did not give fewer unfollowed moves, and it was worse in one condition (IK with hand edits). The reviewer's "far fewer" was not reproduced in my random set (the "unfollowed" count also compares rig and model absolutely, so spine stretch counts). I kept readorg as `-Rig rigify` as instructed; `-Rig rigify_def` is the fallback. Decide after a hands-on try.

## H. Variety launch notes : DONE

`variety\arp\maps\arp_light_fk_ankle80.json` (copy of the map, both ankle ranges ±80; the reviewer had already left a file with that name and same content, I rewrote it with a clear note) and `variety\arp\launch.json` (points at it; notes corrected per the ARP review: waist does not bend on chest drags, knee drags, past-limit hand poses, IK/FK switch leap, carry mode, flick; the stored-IK file works as is). `variety\rigcreator\launch.json`: map stays `rc_read.json`; the two warnings first (try it without the add-on installed; avoid trunk twist with hips and head pinned, and what to do). All launch files (arp, rigcreator, quadruped) load headless and pass prepare + one drag + undo on v5.5 (`tests\out\launch`).

## What failed, was skipped, or was not tested

- Failed: nothing in the acceptance cases. Worse than before: the readorg map in IK with hand edits (44 → 59 unfollowed).
- Skipped: finding 6 (saved pins of an earlier session), finding 9 redo panel and cancel-pin, finding 7 (the false red line after a hips edit needs a kit change).
- Not tested: everything in a real window (marker and line drawing, Notes box, wrapping, the real launcher start, real mouse timing), library-overridden rigs, Load UI after a reload, rigs other than Rigify and the plain biped for the pin rule (only the three variety launch files with one drag), the ramp with a real 60 Hz mouse (headless it is per call), rotation-pin ramp numbers.
- Behaviour to know: a pin that is away pulls the foot while you drag something else (6 mm per move cap); a body edit that moved the chest while only a chest pin exists makes the pin hold, not follow.
