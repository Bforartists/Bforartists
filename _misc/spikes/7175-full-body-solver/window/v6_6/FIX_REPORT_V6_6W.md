# FIX REPORT V6.6W (puppet window v6.6)

> **Note for this record.** This text is the builder's, written before the independent review ([`review/REVIEW.md`](review/REVIEW.md)). The review patched the code (wheel with a still mouse, the wheel's bottom step, `-NoSoftLimits`, the tooltip, the whole pose keyed on the off frame); the code in `code/` is the patched state and the diffs are in `review/code_patch/`. Files named below that are not published (`.blend` scenes, `code_v65_ref`, `tests/p66/raw`, logs) are listed in [`NOT_INCLUDED.md`](NOT_INCLUDED.md). Not yet tried by hand.


## Overview

The animator's week with the contacts ("anchors") showed two things: pressing off on a frame did not make that frame free (the contact still held it, so a pose made there was pulled back and showed one frame later: "it jumps"), and Live sometimes held a little less tightly than the bake ("slippy until baked"). v6.6 makes **off mean free on this frame** (the hold ends at f-1, the label tells the truth), fixes the three causes of jumps and slip that the measurements found (the held frame; an open contact that stopped at the last key; a contact on the base joint that was left out of the tight solve), gives the contact keys their own look in the Dope Sheet (Hold keys), and adds the **Soft limits** dial (wheel while dragging; the solver side is someone else's, the window is guarded until it exists). Solver files (`code\solver\`) were not touched. Everything was measured on a new scripted octopus scene, headless and in a real window driven by simulated events.

Starting point for the "before" numbers: `code_v65_ref\` (an untouched copy of the v6.5 code, kept only for the before runs; `PUPPET_CODE=<path>` selects it in `tests\p60\h60.py`).

## For the artist

**What off and on mean now** (frames along the top, held = `#`, free = `.`):

```
frame      10  11  12  13  14  15  16
on at 10    #   #   #   #   #   #   #      label 10-   (holds to the end of the animation)
off at 14   #   #   #   #   .   .   .      label 10-13 (frame 14 is the first free frame)
on 10, off 14, on again at 14
            #   #   #   #   #   #   #      two contacts, labels 10-13 and 14-  (no free frame between)
on 10, off 11
            #   .   .   .   .   .   .      label 10-10 (one frame)
```
* **Off on frame f**: f is free. You can repose f and only what you drag moves; the frame before (f-1) stays on the place. The pose you saw on f when you pressed is keyed there (so f starts exactly where the hold ended: no jump).
* **The step from f-1 to f is a cut**, like the keys themselves (constant). Nothing is blended: from f your own keys lead, with Blender's usual interpolation to your next pose key. If the next pose key is 1 to 3 frames later and more than 100 mm away, the status line says how far the joint will travel in how many frames (it was invisible before: with the old rule the hold hid it until the frame after).
* **On on frame f**: f is the first held frame (as before). P on the first frame of a contact removes it. P on a free frame starts a new one there.
* **Open contact (`12-`)** holds to the end of the animation. Before it stopped at the last key and the frames after it snapped to the raw pose.

**What was slippy.** Not the order you look at frames (scrubbing, playing, jumping about gives the identical pose, 0.0 mm, in every state we tried), and not stale memory (re-reading everything from the keys gives the same pose, 0.0 mm). The two real causes: (1) a contact on the **base** (the anchor at the root of the tentacle) was not part of the tight solve: when your own keys pull the base away inside its hold, Live stopped 1.1 mm from the place (over the 1 mm tolerance), the bake 0.2 mm; (2) an **open** anchor ended at the last key, and one frame later the whole tentacle snapped to the raw pose (160 to 235 mm). On the octopus test, the middle section against the wall was already within 0.24 mm both ways. If your own scene was slippy by a visible amount, we have not seen it yet: tell us the frames.

## Technical details

### Causes (file:line, v6.5 reference in `code_v65_ref\`)

| What | Cause | Where |
|---|---|---|
| "I move the tentacle on the frame I unkeyed, then it jumps" | End contact wrote the off key on **f+1** (RV63 finding 20): f stayed held, a pose made on f was overridden by the hold and showed from f+1 | `code_v65_ref\puppet_window.py:537-551`, `v6.6: puppet_window.py:568-590` |
| frame after the last key snaps | an open contact got `e = max(a, last key of the rig)` | `code_v65_ref\puppet_v60.py:152`, `v6.6: puppet_v60.py:152` |
| base anchor slips 1.1 mm in Live, 0.2 mm baked | `held_j` (the joints whose miss is measured and refined) excluded the root: `jn != root`; the root also "gave" (was freed) when the miss was over 1 mm | `code_v65_ref\puppet_v60_build.py:126, 145`, `v6.6: puppet_v60_build.py:126-127, 145` |
| `On` at f after an `off` at f did nothing | (v6.5) f was still held, P went to End and said "already ends" | same as row 1 |

Checked and not the cause: evaluation order (0.0 mm over forward, backward, three random orders, playback twice, after every step of s1-s4), the solve cache and stale state (re-read from keys: 0.0 mm), the flip guard (it only acts inside drags, not when frames are evaluated), warm start (none by design, and the 0.0 mm order independence confirms it), the hold tolerance (default 1 mm; the base case was over it).

### Item 1: measured BEFORE any fix (octopus scene, `tests\p66\m1.py`, `m2.py`, `m3.py`; raw `tests\p66\raw\p66_m*_before`)

Scene (`tests\p66\oct.py build()`, real operators `puppet.toggle`/`puppet.pie_action` with Auto key on, the window's own drag): frame 1 base anchor on; 12 middle t07 to the wall + contact on; 30 curl while attached; 36 off; 42 curl back; 46 base off; 54 base set 150 mm back + anchored; 66 curl. v6.5 contacts: `t01 1-46`, `t07 12-36` (label said 12-36 ... held frame 36), `t01 54-66`.

| measure (v6.5) | value |
|---|---|
| pose difference between visiting orders (forward / backward / 3 random / playback twice) | **0.0 mm** in every state (13 steps) |
| animator key values changed by scrubbing, cancel (Esc), undo, erase | **0** |
| stale state (Live vs Live after re-reading everything) | **0.0 mm** in every step |
| contact slip, wall contact t07 (Live / bake) | 0.235 / 0.234 mm |
| contact slip, base contact when the animator's own key pulls the base 150 mm away at frame 40 (`m3.py`), Live / bake | **1.122 mm / 0.237 mm**, per frame 37-41: 0.24 0.75 1.12 1.12 0.75 (Live) vs 0.24 0.01 0.01 0.01 0.01 (bake) |
| s1: off on 62, then drag t07 by 50 mm **on 62** | joint error **49.98 mm** (fully pulled back); step 61 to 62 = 0.0 mm; step 62 to 63 = **35.8 mm** (the jump) |
| s1 baseline: the same kind of drag on a free frame (39) | error 0.22 mm |
| s2: P on 62 again ("key the anchor on again") | nothing: "the contact already ends on frame 62" |
| open contact at the end (t07 on 56, no end) | step at frame 67 (after the last key): tip 162 mm, mid 195 mm in one frame |

### Items 2 and 3: after (v6.6)

| measure | v6.5 | v6.6 |
|---|---|---|
| s1: drag on the off frame 62, joint error (drag's own tolerance on a free frame 0.22 to 0.36 mm) | 49.98 mm | **0.36 mm** (0.13 over the free-frame drag) |
| s1: step 61 to 62 / 62 to 63 | 0.0 / 35.8 mm | 49.7 / 51.0 mm (the animator's own 50 mm motion, no spike: it is spread by the key) |
| `m5`: drag on the off frame 14, joint vs free-frame drag (error mm) | n/a | 1.565 vs 1.684 (0.0 mm of fight) |
| `m5`: held joint on f-1 after reposing on f | n/a | moves 0.08 mm (the hold re-solved against the changed key: solver tolerance, under 0.1 mm) |
| base contact slip, Live / bake (`m3.py`) | 1.122 / 0.237 mm | **0.237 / 0.237 mm** (equal at every frame; Live vs bake whole pose 0.08 mm) |
| open contact, frame after the last key | 162 / 195 mm snap | held to frame 70 (scene end): no snap |
| live window: scrub slip max / playback slip max (68 of 70 frames visited, 60 held) / playback pose vs scrub | n/a | **0.235 / 0.235 mm / 0.0 mm** |
| random order, playback order, backward | 0.0 mm | 0.0 mm |

Free end (tip) around the repose on frame 62 (`tests\p66\curves_free_end.svg`; mm, x y z):

| frame | before repose | v6.5 after repose on 62 | v6.6 after repose on 62 |
|---|---|---|---|
| 61 | 1206.7 732.6 1335.6 | 1197.0 744.5 1340.4 | 1197.0 744.5 1340.4 |
| 62 | 1196.8 785.3 1320.6 | 1187.2 797.2 1324.8 (hardly moved: held) | **1236.5 755.3 1320.6** (moved by the drag) |
| 63 | 1186.1 850.1 1335.5 | 1224.9 822.5 1334.2 (the move arrives here) | 1224.9 822.4 1334.2 |

**Table of cases** (`tests\p66\m5.py`, 30 checks, all pass; labels = ranges = the frames that sit on the plant (under 1 mm), the free frames after them are off every plant by more than 1 mm):

| case | contacts |
|---|---|
| on 10, off 14 (by P or by End) | `10-13` |
| on 10, off 10 (same frame) | none (P on the first frame removes it) |
| on 10, off 14, on 14 | `10-13`, `14-` |
| on 10, off 11 | `10-10` (one frame) |
| on 10, off 14, on 16, off 18 | `10-13`, `16-17` |
| on 10, off 14, on 15 | `10-13`, `15-` |
| on 10 (open) | `10-` to frame 70 |
| End on a free frame | nothing, "no contact to end on frame 12" |
| End twice on 14 | `10-13`, then "frame 14 is already free (the contact is held 10-13)" |
| Remove inside | none |

Status lines: "t09: location contact now held 10-13, frame 14 is free"; "frame 14 is already free (the contact is held 10-13)"; with a near far key: "... Note: your next pose key (frame 66) is 235 mm from the place: it travels that in 1 frame". Menu (pie and context): End contact here is enabled inside a contact after its first frame, says "it starts on this frame: remove it" on the first, "no contact holds it on frame f" on a free frame.
Round trip puppet to normal to puppet: **0.0 mm** (`m5`, and the v6.4 context menu test E1: 0.0 for END_CONTACT, KEY, REMOVE, PIN). Rule b (a normal-mode key wins): the keyed bone is exactly as keyed on its frame (difference 0.0).

### Item 4: Hold keys (`tests\p66\m6.py`, 10 checks, all pass)
`puppet_v60.py:35, 300-305`: contact on/off keys (and lock keys, they use the same writer) are inserted with `keytype='MOVING_HOLD'`, and an existing key of the curve that has another type is set to it on the next write. Pose keys stay Extreme (960 of 960 after the build), nothing is Generated in the animator's action. Survives: re-keying the same frame (7 of 7 Hold), the bake (the bake layer lives in its own action; main action unchanged), save and reload (identical type counts), Dope Sheet *Select by Type* (Moving Hold selects exactly the 7 contact keys and no pose key; Extreme selects pose keys only), copy and paste of the Hold keys (pasted keys are Hold, 7 to 14). Sidebar legend: "small grey key (Hold) = contact on / off". In the real Dope Sheet (screenshot `tests\p66\raw\screens_run7\v66_07_dopesheet_contact_keys.png`) they are small grey keys with a hold bar next to large red pose keys. Not migrated: contact keys already in older scene files keep their old type until a contact key of that joint is written.

### Item 5: Soft limits dial
`puppet_window.py:76-104` (`soft_limit_function`, `soft_limit_apply`), `:1205` (property, 0..1, default 0.5, update callback), `:1278-1279` (sidebar slider in the Solver section, plain label, no icon; greyed with "needs the soft limits solver" when the function is missing), `:929` (wheel in the drag modal: 0.05 a step, Ctrl 0.01, clamped, consumed so the view does not zoom, drag re-solved at once), `:864` (status line "Soft limits 0.55 (wheel)", plus "- needs the soft limits solver" when it is missing), `:2078` (start: value 0.5 handed over and exported), `puppet_v61_live.py:292` (the live solve cache key includes the strength). The interface is `solve_priority.set_soft_limit_strength(x)`: the module the solver itself loaded (`sys.modules["solve_priority"]`) is looked at first, then `from solver import solve_priority` (the solver modules are top-level modules; a separate `solver.solve_priority` copy would take the strength without the solver seeing it: **merge note**). Env `PUPPET_SOFT_LIMITS` ("0.500") is written at every change. `tests\p66\m7.py`: 10 of 10 (default, range, env, missing function, found function, clamp, cache key).
Launcher: `launch_user_window.ps1` gives the child `PUPPET_TUNING=1 PUPPET_PRIORITY=1` (and hides every other `PUPPET_*` tuning variable, as `-Priority` did); `-NoSoftLimits` starts without; `-Priority` is accepted, prints a note, does nothing; `-Native 1` is refused with soft limits (message says why and what to use); `-Graceful` needs `-NoSoftLimits`. Dry runs checked.

### Regression: `run_hl.sh plain` and `rigify`, own baseline on the untouched copy (`tests\p66\raw\hl_diff_*.txt`)
Every boolean/string difference: plain 10, rigify 4, **all wall-clock noise**: `11_flick_tick_by_tick` series lengths (ticks that fit in a time), `16_release_stopped_early/.../stopped_early` True to False (release cap vs machine speed), `10_detail/head flick/pending_at_end` False to True ("pending" flag). A second run of the baseline against the first baseline gives 13 differences of exactly the same kinds. Nothing about contacts, pins, locks, keys. Other suites run old code vs new code: v6.4 context menu test (steps and tentacle): 56 checks, the same 1 failure in both (`C1 title`, pre-existing); v6.3 pie script: three lines differ, all intended End semantics (`1-4` to `1-3` for an End on frame 4; "ends at frame 4" to "now held 1-3, frame 4 is free"; remove text range). Intended differences: End contact label/status text, the contact written by End (off key on f, not f+1), open contacts reaching the scene end. `tests\p62\rt62.py` could not be run from here (it needs the review folder's helper `rv`): the round trip is covered by `m5` and the context menu test instead.

### Live test (real window, simulated events; `tests\live\run_live_v66.ps1`, `code\win_test_v66.py`; run 7, 28 of 28 checks)
Started `bforartists.exe --factory-startup --enable-event-simulate` with its own `BLENDER_USER_RESOURCES` and `TEMP` under `tests\live\`, `-WindowStyle Minimized` at 1300,60 (the window still drew, screenshots work). Other Bforartists processes on the machine were not touched; the test window quit by itself (`wm.quit_blender`), the script stops only its own PID if it hangs (it never did). A log line at every operator body (`tests\p66\raw\live_run7.log`).
Proven: wheel without a drag zooms (view distance 2.07 to 1.20) and leaves Soft limits at 0.5; wheel during a drag: 3 steps up 0.50 to 0.65, 2 Ctrl+wheel steps down to 0.63, view distance unchanged (2.0719 to 2.0719), drag still running; after release the wheel zooms again and leaves the value alone (both with a solver without and with a setter; with the stand-in setter 7 calls: the start value, five wheel steps, the reset); status bar reads "Soft limits 0.65 (wheel)" (screenshot `v66_02_drag_wheel_*.png`), slider greyed with the reason (`v66_03_sidebar_slider_no_setter.png`). P on t07 at frame 20 (key events over the joint): `12-35` to `12-19`, "frame 20 is free"; dragging it on 20 moves it 126 mm with frame 19 staying 0.12 mm from the place; Ctrl+Z twice brings `12-35` back; P on free frame 40: `12-35`, `40-`; P on 46: `40-45`; P on 40: removed ("it started on this frame"). Dope Sheet: contact keys are Moving Hold (5 of 5), screenshot looked at. Playback in the window: held joints 0.235 mm from their plants (scrub 0.235), played poses equal scrubbed poses 0.0 mm (68 of 70 frames visited: frame dropping).

### Files
Changed: `code\puppet_window.py`, `code\puppet_v60.py`, `code\puppet_v60_build.py`, `code\puppet_v61_live.py`, `launch_user_window.ps1`, `tests\p60\h60.py` (PUPPET_CODE), hard-coded paths v6_5p_window / v6_5_window to v6_6_window in scripts. New: `scenes\tentacle_octopus.py/.blend`, `scenes\launch_tentacle_octopus.json`, `code\win_test_v66.py`, `tests\p66\*`, `tests\live\run_live_v66.ps1`, `code_v65_ref\`. Every changed hunk carries `V66 (item N)`. No solver file was edited.

## Not tested / cannot be judged without hands
* How the cut at the release **feels** on a real animation, and whether the "next pose key is far" note is the right help or noise; whether 100 mm / 3 frames is the right threshold (a guess).
* A visible "slippy" in the animator's own scene: the octopus scene reproduced only the 1.1 mm base case and the open-end snap. A hand-made scene with more keys, other rigs (the quadruped the animator tested on), Rigify and the biped were only run through the headless regressions, not through s1-s4.
* The soft limits **effect**: the solver function does not exist yet, so only the interface (stand-in setter), the dial, the wheel and the status line are tested. The module-identity question (top-level `solve_priority` vs `solver.solve_priority`) must be checked when the solver arrives.
* The wheel on a trackpad / a mouse with free-spinning wheel (events other than WHEELUP/DOWN are not handled); Ctrl+wheel was simulated with `ctrl=True`.
* Mac/Linux; a real minimised window on the test machine (here it drew and took screenshots).
* The pie/context menu was driven through the menu draw function and the real operator, not by clicking the popup.
* Contact keys of older scene files keep the Keyframe type until rewritten; the Dope Sheet look of the old keys is unchanged.
* The wall scene (`scenes\tentacle_wall.blend`) still holds the keys the older tool made; labels are read from the keys, so they are unchanged (its notes were not edited).
