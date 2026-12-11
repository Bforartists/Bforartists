# Review of window v6.1 ("live holds")

Independent review, headless only (`bforartists.exe -b --factory-startup -t 1`), copies of every rig and scene, no GPU. Every number below is my own measurement with my own scripts (`review\scripts`, raw output `review\out`, logs `review\logs`). A separate test run ran the regression battery (`review\reg\REG_RESULTS.md`); I checked its two surprising claims myself (the 57 mm miss, the bakes that write nothing). The review of v6.0 is published with window v6.0 (`window/v6_0/review/`).

## Verdict in short

**Not ready as delivered.** Skin drag, the pie and the bake work. But Live, the heart of v6.1, has four faults an animator meets in the first twenty minutes:
* **Round trip (the animator's own case):** a bone of a held limb rotated and keyed in normal mode springs back 0.2 s after the key (68 mm tentacle, 226 mm biped leg). Must fix, by a rule, not by a patch (section below).
* **Speed on a real shot:** a contact added to an existing animation costs 0.16-0.33 s per held frame (up to 2.2 s), so scrubbing runs at 3-6 frames per second. The builder's 14-45 ms are for scenes the tool made itself.
* **The same frame shows different poses** (0.08-1.24 mm), from visit to visit and run to run: the solve depends on the clock.
* **Phantom pins:** after Ctrl+Z on a held frame the hips (root) come back pinned for good.

**Ready with warnings with the review patch** (`review\code_patch`, 3 files, 39 added lines, each marked `# RV61 (finding N)`, diffs `*.diff`): determinism 0.0 mm everywhere, first visit 107 ms (plain) / 155 ms (Rigify) per held frame, every later visit 1-3 ms (cache), no phantom pins, a viewport line when a hold cannot be met, flip guard that no longer lags ordinary drags, greyed pie entries on end points. The round-trip rule (finding 1) still has to be decided before the animator works back and forth between modes.

| scene / rig | as delivered | with the patch |
|---|---|---|
| tentacle wall (prepared) | ready with warnings (5 ms per frame, holds 0.08 mm) | ready with warnings |
| biped steps (prepared) | ready with warnings (14 ms per frame, holds 0.05 mm; phantom hips pin after undo) | ready with warnings |
| plain biped, contacts added to an animation | **not ready** (335 ms per held frame, max 2.2 s; 1.24 mm visit-to-visit) | ready with warnings (107 ms first visit, 1.2 ms after) |
| Rigify, same | **not ready** (164 ms, max 0.5 s; 0.63 mm visit-to-visit) | ready with warnings (155 ms, then 2.9 ms) |
| variety rigs (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube) | ready with warnings (0 errors, holds <= 0.82 mm, remove bake 0 rows) | same |

| feature | verdict |
|---|---|
| Skin drag (item 1) | **ready** (v6.1 really restores it, through the same path a window takes) |
| Pie menu (item 2) | ready with warnings (48 entries x 4 scenes, undo exact; 4 dead entries on end points: patched) |
| Live holds (item 3) | not ready as delivered; ready with warnings with the patch, except finding 1 |
| Keying in normal mode inside a contact | **not ready** (finding 1; rule proposed) |
| Bake / state / remove / save / leave-bake | ready with warnings (findings 7, 11, 12) |
| Flip guard | ready with the patch (K 12 -> 20) |
| Override note, Ctrl / Alt on dots | ready |
| Rigify pole fix | ready (keyed IK/FK switches, contact, every quarter frame scrubbed: 0 static channels changed; the v6.0 case could not be reproduced either) |

## Round trips puppet / normal mode (the animator's case)

**What the animator did with v6.0:** pose in puppet mode with Auto key; normal mode, rotate one FK bone, Auto key; back to puppet mode; scrub: "the rig snapped to an unpredictable moment, probably due to the NLA clip".

**v6.0, reproduced** (`scripts\rt60.py`, the animator's tentacle start file `work\v60_animator_start.blend`; delivered code rebuilt in `work\code_v60_delivered`, and the patched v6.0). The animator's own session files (a quit save and an autosave) hold no edits, so I re-enacted the steps. Results (`out\rt60*`):
* The normal-mode key itself is fine: the pose shown before and after the key is the same (0.0 mm), and scrubbing in normal mode shows the key (0.0 mm). Blender keys "pose minus the layer" there, and the old layer adds it back.
* **Back in puppet mode the layer is rebuilt on entry from the new keys, and the keyed frame is solved again onto the hold.** The keyed frame then shows **141 mm** (t04 turned 15 deg at frame 28), **129 mm** (10 deg at 18), **23 mm** (t10 5 deg at 28) away from what was keyed. Neighbouring frames move with it (22-34). This is the snap: the hold overrides the key, and only at re-entry, so it looks random.
* With the review patch of v6.0 the rebuild is sliced: a scrub before the slices are done shows a half-built layer, **127-141 mm** away from the finished one on the frames next to the key.
* A key outside the contact (frame 45): 0.0 mm at the key; 11.5 mm at 50.25 is Blender's own auto-handle change of the neighbouring keys, the same without the tool.

**v6.1 Live, the same sequence and variations** (`scripts\rt61.py`, 20 runs: tentacle and biped steps; key inside a contact, outside, on the first frame, whole-pose key (I), several round trips, random sessions, with an up-to-date bake and an out-of-date bake; scrub forward, backward and in random order in both modes after every step). Results (`out\rt61_*`):

| measure | tentacle | biped steps |
|---|---|---|
| same frame, same keys, two visits (any order, any mode) | 0.0-0.006 mm | 0.0-1.21 mm (clock dependence, finding 3; with the patch 0.000 mm in all 8 re-runs) |
| holds over every held quarter frame | 0.008-0.29 mm | 0.05-0.31 mm |
| frames outside every contact vs your keys alone | 0.0 mm | 0.0 mm |
| key outside a contact, or on a contact's first frame | no jump (0.0 mm) | no jump (0.0 mm) |
| **one held-chain bone rotated 15 deg and keyed (Auto key or I) inside a contact: the pose 0.2 s later vs what you rotated** | **68 mm** (t10) | **226 mm** (thigh) |
| the same under an up-to-date bake | 38 mm (8 deg) | 121 mm (8 deg) |
| random sessions with such keys | 2.7-50 mm | 0.2 mm |

So v6.1 has no stale layer, no half-built layer and no scrub-order snap (with the patch). **But the snap the animator saw has a twin in v6.1, and it is worse because it is immediate: the hold re-solves the frame right after your key, and the bone you just rotated swings back to where the hold wants it.** Visiting the frame again gives the same pose (0.0 mm), so it is predictable, but your key is stored and not shown. That is finding 1. The full rule is in "Recommendations".

## The skin-drag story (check A)

**Where the press goes, by version** (`scripts\skin_story.py`: the version's own `pick` / `skin_hit` on a 6 px grid over the character, then the version's REAL `PUPPET_OT_drag.invoke` + `modal` on 6 sampled points per class, hover MOUSEMOVE first, Blender's keymap rule: items in order, a cancelled item passes the event on. Camera stand-in = the window's opening view, character 470 px high, UI scale 1 / 1.5 / 2):

| press | v5.7 | v5.8, v5.9, v6.0 (delivered and patched) | v6.1 |
|---|---|---|---|
| within 18 px x UI scale of a dot | joint drag | joint drag | joint drag |
| on the skin away from a dot | surface drag | **CANCELLED** (6 of 6 sampled on tentacle, plain, Rigify) | surface drag (moved 150-1190 mm) |
| beside the mesh, within 90 px of a dot | joint drag | joint drag | joint drag |

Share of presses on the character that hit skin away from a dot: tentacle 55 / 24 / 8 %, biped 44 / 19 / 7 % at UI scale 1 / 1.5 / 2.

**The real story:**
* The assignment `j = plan["dj"]` slid into a comment in v5.8 (`v5_8_window\code\puppet_window.py:618`, v5.9 `:611`, v6.0 `:639`). From then on every press on the skin away from a dot was cancelled. The builder is right about the cause.
* **No other path reached the solver in v5.8 / v5.9.** The press path is the same in v5.9 and v6.0 line for line. The keymap gives a plain LMB press to `puppet.drag` in both (v6.0's DOUBLE_CLICK and RMB items do not match a PRESS). Only v6.0's `badge_click` was added, and it acts only on a badge. `puppet_v57.py` (skin pick) is byte-identical from v5.9 to v6.1, and the hover stores nothing the press reads. There is no heavy-mesh guard on the press.
* **Why it seemed to work in v5.9.** The animator's only v5.9 session was the tentacle (the log of that session; no other v5.9 session exists). On the thin tube most presses are dot presses (45-92 % depending on UI scale), and a press just beside the tube misses the mesh and falls back to the 90 px joint pick. Both drag, so the tentacle felt like skin drag. That is also why "the tentacle felt 1:1 like v5.9" in v6.0. In v6.0 the animator also opened the biped steps, plain and Rigify: there the body is broad and 44 % of presses (UI scale 1) hit skin and were cancelled. The real skin drag (on any rig) last worked in v5.7, where the animator used the plain biped and the tube. I cannot see what the animator did, but every code path gives this picture.
* **v6.1 restores it through the window's path** (`scripts\press_seq.py`, plain, Rigify, tentacle, 3 skin points each, hover then press, moves, release): plain, Ctrl and Alt presses on the skin all start a surface drag; Ctrl / Alt on a dot start a surface drag too (item 4c); a press on empty space is cancelled (Blender keeps it). On the tentacle Alt (twist) moves 0 mm, as expected for a round tube.
* **Double-click:** a click and a second press at the same spot within Blender's double-click time arrives as DOUBLE_CLICK and pins the touched section's joint (with Auto key: a contact). Nothing drags. On empty space the toggle cancels and the press goes on (cancelled drag). To watch: a quick "click, then drag" on the skin pins instead of dragging.

## Findings, most severe first

### 1. Must fix (rule, not patched). A normal-mode key on a held limb inside a contact springs back
`puppet_v61_live.py:244-248` (`depsgraph_handler` sets dirty on any action change) -> `sync()` at the next 0.2 s tick -> `evaluate_now` -> the frame is solved again from your keys and projected onto the hold. The key stores what you rotated, the display shows the projection. Measured 68 mm (tentacle), 226 mm (biped thigh), 38 / 121 mm under a bake; whole-pose keys (I) the same (68 / 226 mm). Keys outside a contact or on its first frame: 0.0 mm. Not a drift (a second visit gives the same pose), but it is the "jumpy bones" complaint of v5.9 and the snap of v6.0 in a new form: normal mode does not behave like transform mode. Proposed rule in "Recommendations".

### 2. Must fix (patched). Live is slow on a real shot
Blind scenes made like a shot (`scripts\blind61.py`: an animation keyed on every control at 1, 10, 20, 30, 40, then contacts keyed on top: two feet overlapping, two contacts in a row, a rotation contact on the head, an open contact on a hand; and a sparse scene where only the root is keyed). Per held frame (first visit): **plain 335 ms (max 2.2 s)**, **Rigify 164 ms (max 0.5 s)**, sparse 58 ms; the prepared scenes 14-27 ms. Biped steps with one more contact (regression run): 131 ms mean, 290 ms max. Two causes besides the solve itself:
* the kit's time budget cuts each call and the solve restarts from the cut point (finding 3): unbudgeted is 3x faster on the plain biped (107 ms, max 0.39 s);
* nothing is reused: a second playback loop costs the same as the first (256 vs 268 ms) because of finding 4.
Patch: `puppet_v60_build.py` (`EXACT`: no budget, no release cap for a held frame) and `puppet_v61_live.py` (`CACHE`: the solve keyed by frame, mode, plants, locks and your pose at that frame; emptied whenever the keys are read again). Second loop: plain 1.2 ms, Rigify 2.9 ms, tentacle 0.34 ms, steps 0.87 ms per frame. Holds unchanged to the last digit (`out\blp_*` vs `out\bl_*`). A first visit of a far hold stays 0.1-0.4 s: the bake is the answer for long shots, and a warm start would cost determinism.

### 3. Must fix (patched). The same frame shows different poses
The kit's solver is anytime: each call stops at a wall-clock deadline (`puppet.py:1456, 1474, 1518`), and where it stops decides the result. Same frame, same keys: plain 1.24 mm (random order) / 0.55 mm (backward), Rigify 0.63 mm, sparse 0.21 mm, biped steps after a key 0.08-1.21 mm; and **run to run** (`scripts\diag_repeat.py` twice: 1.208 / 0.362 / 0.076 mm the first time, 0.846 / 0.362 / 0.286 mm the second). The builder's "0.000 mm" holds on the prepared scenes only. Patch: the live and bake solves run unbudgeted (`puppet_v60_build.py`, `EXACT`). Result 0.0 mm in every order on all five scenes, also with the solver clock made 6x faster (a busy machine).

### 4. Must fix (patched). The live solve marks itself dirty
The kit's own write inside the solve (`write_step` -> view layer update) reports the Action as updated (`scripts\diag_action.py`: 12 of 60 frames on the tentacle, 10 of 32 on biped steps). The next frame then reads every key again and computes the plants again (a `frame_set` to every contact's first frame), and landing on such a frame costs one extra solve at the next 0.2 s tick. No endless loop (50 idle ticks: 0 calls). Patch: `depsgraph_handler` ignores updates while the tool itself is solving (`puppet_v61_live.py`, `if S["busy"]`). Refreshes during playback 12 -> 0; extra solves after landing 1 -> 0.

### 5. Must fix (patched). Phantom pins after Ctrl+Z
`Drag.finish` stores `core.pins` in the object for undo (`puppet_window.py:302`); inside the live solve those are the solver's pins of this frame: every contact's plant **and the root**. Land on a held frame, do any undoable thing, Ctrl+Z: the tool now has timeless pins on `t01` (tentacle base) or `mixamorig:Hips` plus the contact joints, and the root pin stays at free frames (`scripts\phantom61.py`, `out\ph_*`). The body then no longer follows a drag of a hand. A file saved on a held frame carries the same pins. Patch: `save_pins` is switched off during the solve (`puppet_v60_build.py`). After the patch: no pin (`out\php_*`). The same patch marks the live result as the tool's own write, so the window's pin check no longer calls it "the rig changed outside the tool" after pie entries.

### 6. Should fix (not patched). A normal-mode key under an up-to-date bake goes through Blender's NLA remap
`scripts\bake61.py remap`: rotate one held bone 5 deg at a frame where the layer has large offsets, key it. Without a bake the key equals what was shown (0.0 deg). **With the bake on, the stored key is 2.1 deg (tentacle) / 1.1 deg (biped) away from what was shown**; the state turns "out of date", the layer goes off, and the pose shown differs from the same edit without a bake by 3.3 / 2.4 mm. Small here, larger with larger offsets. Recommendation below (keep the bake off while you work).

### 7. Should fix (not patched). The state can miss a change; a bake can write nothing
* An F-curve modifier (Noise) added under an up-to-date bake: the state stays "Baked: up to date" (`out\bk_tent_mod`). The signature (`puppet_v60_layer.py:388`) hashes keys and handles only: modifiers and key easing are not in it, and the depsgraph flag does not cover them either (`out\idle_*`, `fcurve_modifier_added`: not dirty).
* A key changed while the bake's slices run: handled (state "baked", layer equal to a fresh bake, 0 values differ).
* On CloudRig and the tube the bake wrote no layer because your keys already held within tolerance; the state then stays "Live: Not baked: plain Blender and exports will not see the holds" for good, and pressing Bake again does the same. Say "Baked: nothing was needed".

### 8. Should fix (patched). A hold that cannot be met is silent in Live
v6.1 removed the "loose by N mm" walk. Tentacle, a second contact on the tip (3-11, base moved at 12): the tip is 26-57 mm off on frames 6.75-8.75 (Live and bake alike), and nothing says so (`scripts\miss61.py`; the regression run found it first). Patch: the solve's own miss of the shown frame goes into the viewport line ("the hold misses by 57 mm on this frame (out of reach)"): said on 9 of 9 frames over 1 mm, 0 elsewhere.

### 9. Should fix (patched). The flip guard lags ordinary fast drags
`puppet_window.py:63` (`GUARD_K = 12`). Ordinary chest drags (`scripts\flip61.py`: side, forward, up, forward-up, back 50 mm; mouse steps 4 and 12 mm; hips pinned and free): a fast sideways pull (12 mm steps) twists the chest about 50 deg and the hands travel 12.2 x the mouse step, so the guard fires: **the grabbed point trails the mouse by 44 mm median, 72 mm max, instead of 1 mm** (plain, 4 of 24 drags; Rigify 2 of 24). At slow steps it never fires. With K = 20: 0 of 24 ordinary drags touched (lag back to 1.2 / 6.7 mm median), and the pull back through the spine axis (27 cases x 2 rigs) still has **0 jumps over 100 mm** (worst 95 / 99.5 mm; guard off: 16 of 27, worst 309 / 499 mm). Patch: K = 20.

### 10. Should fix (patched). The pie offers four dead entries on end points
Tentacle tip (and finger, toe, head ends): Pin rotation, Lock joint, Lock stop, Lock rotation answer "only PIN location" and do nothing (24 of 48 checks did nothing). `end_pt` was computed in `PUPPET_MT_pie.draw` but never used. Patch: those four are drawn greyed in their usual slots.

### 11. Nice to fix. Pie entry "Pin location" inside a contact with Auto key off
It is drawn pressed (the contact holds), but pressing it only drops the in-memory pin; the contact keys stay and the hold goes on. Nothing visible happens. Either let it act like "End contact here" (as "End contact here" already does with Auto key off), or say "this is a contact: End contact here / Remove contact".

### 12. Warnings
* Bake time: 0.3-6.6 s on the variety rigs and scenes; biped steps after one more contact 13-50 s (regression run). The slices keep the window answering.
* "Bake when leaving puppet mode": starts on leaving the tool (8 slices, progress 40 -> 80 -> 99 -> 100, never down), not while a drag runs, not again when already baked (`out\bk_tent_leave`). Esc cannot stop it: acceptable, because the window stays usable and the bake ends by itself; but see "to watch" (it also runs during your transforms).
* Remove bake: track and action gone, blend type back, your action 0 rows changed, on all eight launches and both scenes.
* Saved files opened without the add-on: with a bake the hold is there (tentacle 0.25 mm, biped 0.79 mm); saved live it is not (88 / 19 mm, the raw keys). The state text said so before saving.
* Exports from Bforartists with the add-on running: the live handler runs inside FBX, glTF and BVH export (every held frame solved: 22 of 22) and inside an F12 animation render (Cycles CPU, no crash). Alembic called it but solved 2 of 6 held frames. I did not read the exported files back, so I cannot say they carry the hold; the state text ("exports will not see the holds") is safe but may be too pessimistic.
* Live vs bake: equal on whole frames inside the contacts except at your key frames (the bake keeps your pose there if it holds within 1 mm, Live projects it: up to 3.9 / 5.3 mm, builder) and between the last held and the first free frame (the bake fades over one frame, Live lets go at once: up to 15 mm, sub-frames only). Live is the exact one; the jump when the state flips is under 4 mm on whole frames. Not worth a fix now.
* One-way promise: 0 changed rows in your action over every scrub, playback loop, export and pie test (`action_rows_changed` 0 in `out\bl*`, `out\idle_*`). Disable: handlers removed (7 lists, 0 left), timers removed, 0 action rows, property gone, rig shows the raw animation.

## Recommendations

**Keying in normal mode (finding 1).** The current rule "the key stores what the bone shows, the live solve projects onto the holds" is right for bones the hold does not need and wrong for the limb it holds: there it throws your rotation away 0.2 s later. Safest rule, in this order:
1. **Your explicit edit wins on its frame.** When a key on a held-chain control changes on the current frame while the tool is not the active one (normal mode), remember (control, frame) in the object (it travels with undo and save). The live solve of that frame locks those controls and solves the rest; if the hold then cannot be met, the viewport line says "your key at 27 breaks the contact by N mm". A later puppet drag on that frame clears the mark (the puppet keys a holding pose).
2. Until that exists: tell the animator plainly in TRY_ME: "inside a contact, normal-mode edits of the held limb are overridden by the hold; pose that limb in puppet mode, or end the contact there first (pie: End contact here)".
3. Never re-solve the current frame while a transform runs (already so: `evaluate_now` refuses with a modal operator).

**An up-to-date bake and key edits (finding 6).** Keep the bake muted while you work and switch it on only for saving (in `save_pre`, off again in `save_post`) and when leaving puppet mode with the option on. Live then always drives the display, your normal-mode keys are never remapped, and plain Blender still gets the layer from the file. Do not block key edits.

**Flip guard:** on, with K = 20 (patched). Off makes the pull back through the spine axis pop 300-500 mm.

**Defaults:** Live on; "Bake when leaving puppet mode" off; `PUPPET_CHEST_HOLD_W` 0.01 (unchanged); the review patch in.

## To watch in the hands-on (only a real window shows these)
1. Finding 1: rotate a held limb in normal mode with Auto key on, release: does it swing back? (expected yes, 0.2 s later.)
2. Scrubbing speed on the plain and Rigify rigs after adding a contact to existing animation: first pass 0.1-0.4 s per held frame even with the patch; the second pass is instant.
3. "Bake when leaving puppet mode" while you start rotating bones in normal mode: `puppet_v60.py:565` lets the bake's slices run during a modal transform (`_rv_started`), so each 0.15-0.5 s slice can stutter the transform and calls `frame_set` under it.
4. Ctrl+Z while a bake runs: `on_undo` drops the bake without `wm.progress_end` (`puppet_v61_live.py:287-290`): the progress counter in the cursor may stay.
5. Pressing other things while the Bake button's modal runs (it passes events through): a puppet drag during the bake; undo order of the bake step.
6. Double-click on the skin pins the section joint (with Auto key: a contact); a quick click-then-drag pins instead of dragging.
7. The pie: RMB release semantics (a quick click leaves it open; hold-and-release picks), slot positions, greyed entries on end points (patch), the joint it acts on after the mouse moved (stored at the right-click: checked headless, the entries carry it).
8. RMB on empty space must still open Blender's context menu (the item passes through: checked headless); RMB during a drag cancels the drag and opens nothing (checked headless).
9. The overlay line when a hold misses (patch), and the state line wording.
10. Exports: read an FBX made with Live back into a clean file and check a foot (not done here).
11. A second scene in the same file: `frame_handler` solves the rig at the frame of whatever scene changed frame (`puppet_v61_live.py:235`), even if the rig is not in it. Unlikely in the hands-on.

## Not tested
A real window (events, timers, drawing, GPU, the pie itself, progress cursor, modal transforms with the timer, real playback fps with drawing); the exported files' content; rotation contacts that really turn (my head contact held a pose that did not change: 0.0 deg raw); undo of the Bake operator as one step in the real undo system; library overrides; a second armature with its own contacts; the builder's 0.57 mm creep per round of keying one bone (finding 1 dominates it); the v6.0 Rigify 47-149 m case (not reproduced with the v6.0 review's script, variants plain and replace, even on v6.0 code).

## Regression (check F, regression run, spot-checked)
* `tests_headless.py`, plain and Rigify, v6.1 and the patch, vs `v6_0_window\tests\out\rv60_final_*`: 0 tracebacks; bool/string leaves different: 0 plain, 4 Rigify (all "pending" flags of wall-clock sections); outside the wall-clock sections every number within 0.1 mm except one Rigify flick still pending when the clock stops (34.7 mm, same kind of difference in v6.1 vs reference and patch vs v6.1). The final patch (with K = 20) vs v6.1 (`reg\out\cmp_final_*`): 0 tracebacks, 1 boolean leaf per rig differs (10_detail, a flick still pending when the clock stops), deterministic sections within 0.09 mm.
* Variety battery (8 launch files, v6.1 and patch): 0 errors; joint drag 47-49 mm of 50; skin drag hit on all 8; pie pin set and cleared; Live holds <= 0.82 mm except finding 8; bake "baked" on 6, "nothing written" on 2 (finding 7); remove bake 0 rows everywhere. v6.1 and patch identical except timing.
* `launch_user_window.ps1 -DryRun`: 10 of 10 print the command and write nothing. No runtime file points at `v6_0_window` or `v5_9_window` (only test helpers `tests\p61\run_hl_v60ref.sh`, `tests\rv\go.sh`, `tests\rv\rr.sh`, and old kit launchers `code\run_bfa.sh`, `code\launch_window.ps1` that the launcher does not use).

## Patches to apply before hand-over
`review\code_patch\puppet_v60_build.py`, `puppet_v61_live.py`, `puppet_window.py` (diffs `*.diff` next to them; every other file identical to `code\`). Findings 2, 3, 4, 5, 8, 9, 10. Proof: `out\blp_*` (determinism, cost), `out\idlep_*` (refreshes, cache hits), `out\php_*` (phantom pins), `out\miss_p` (miss line), `out\fl20_*` (guard), `out\piep_tent` (pie), `out\rtp_*` (round trips on the patch), `reg\out\hl_patch_*` (tests_headless). Copy the three files into `v6_1_window\code\` (the builder's step); the scenes need no remake.

## Files
Scripts `review\scripts` (`evr.py` window stand-in, `rv.py` harness, `skin_story.py`, `press_seq.py`, `rt60.py`, `rt61.py`, `inspect_quit.py`, `blind61.py`, `idle61.py`, `diag_repeat.py`, `diag_action.py`, `phantom61.py`, `pie61.py`, `bake61.py`, `open61.py`, `export61.py`, `flip61.py`, `miss61.py`, `f2_combine_v60rv.py`, `unpatch.py`, runner `run.sh`); raw output `review\out`, logs `review\logs`; regression `review\reg`; the animator's v6.0 files and the rebuilt delivered v6.0 code in `review\work`.

## Launch commands (after the three patched files are copied into `v6_1_window\code\`)
```
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_tentacle_wall.json
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_biped_steps.json
<work>/window/v6_1\launch_user_window.ps1 -Rig plain
<work>/window/v6_1\launch_user_window.ps1 -Rig rigify
```
Add `-DryRun` to print the command only.
