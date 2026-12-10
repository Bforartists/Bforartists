# Puppet Pose window edition v6.1 ("live holds") and its independent review (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the seventh step of the window tool record in [`../README.md`](../README.md). It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)) and follows window v6.0 ([`../v6_0/`](../v6_0/README.md)); it should be read after that one. The builder's fix report is [`FIX_REPORT_V6_1W.md`](FIX_REPORT_V6_1W.md); the independent review is [`review/REVIEW.md`](review/REVIEW.md); the text for a hands-on try is [`TRY_ME.md`](TRY_ME.md). Index of all rounds: [`../../PUPPET_ROUNDS.md`](../../PUPPET_ROUNDS.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: one first hands-on of this version exists (see 2, "First hands-on"); everything else below was measured headless** (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the scenes and rigs). Drawing, the pie menu itself, the sidebar, real playback speed, the Esc key during a bake and the mouse feel were tested with stand-ins and headless calls only.

## 1. Overview

A hands-on with window v6.0 showed two things: dragging on the skin did nothing on the biped rigs, and a key made in normal mode followed by a return to puppet mode and a scrub made the pose snap, because the hidden NLA layer holding the contacts was rebuilt from the new keys and pulled the keyed frame back onto the hold. Version 6.1 answers both. The skin drag works again (one line had slid into a comment in v5.8); the hover badges are replaced by a right-click pie menu; and the contacts are no longer written to a layer at all: they are **held live**, solved at the moment a frame is shown from the animator's own keys and the contact keys, with no generated key and no layer, so there is nothing that can go stale. A layer is written only when the animator presses "Bake holds to the rig" (or leaves puppet mode with that option on), and the state (Live, Baked, Baked out of date) is always shown. A flip guard for the chest pulled straight back, a note for open contacts, Ctrl and Alt on joint dots and a Rigify IK pole fix came with it. The independent review found the builder's version not ready (a key made in normal mode on a held limb inside a contact springs back to the hold 0.2 s later, 68 mm on the tentacle and 226 mm on the biped; scrubbing an existing animation cost 0.16 to 0.33 s per held frame; the same frame showed different poses from visit to visit, 0.08 to 1.24 mm; Ctrl+Z left phantom pins) and wrote a patch of three files (39 added lines, every changed line marked `# RV61 (finding N)`); with it the result is "ready with warnings", except the rule for keys made in normal mode inside a contact, which the patch leaves open; the next round works on it. The `code/` folder here is the patched state. A first hands-on of v6.1 found keying in puppet mode and switching to normal mode and back much better, and noted two points to look at (Ctrl-drag rotation on a joint, the push at a joint limit).

## 2. For artists

### What changed against v6.0

| | Change | Where |
|---|---|---|
| 🖱️ | **Skin drag works again.** A press on the skin (away from a joint dot) was cancelled from v5.8 to v6.0 because the line that picks the joint to drag had slid into a comment. v6.1 restores it; the review checked it through the same path a window takes: skin presses now start a surface drag on the plain biped, Rigify and the tentacle | 3.2, 3.8 |
| 🥧 | **Right-click opens a pie menu** (on a joint or on the skin) instead of the hover badges. Pin location, Pin rotation, Lock joint, Lock stop (bend limit), Lock rotation, Clear this joint (with a smaller Clear all under it) and, when a contact holds the joint on this frame, End contact here and Remove contact. The pie acts on the joint you right-clicked, even if the mouse moved over another joint before you picked an entry. Double-click still pins; the letter keys P O L J U X C still work. With the review patch, entries that cannot work on an end point (tentacle tip, finger, toe, head end) are greyed | 3.4 |
| 📌 | **Contacts are held live.** The hold is solved while you scrub or play, in puppet mode and in normal mode, from your keys and the contact keys. Nothing is written into your action: no layer, no generated keys | 3.3 |
| 💾 | **Bake only on request.** "Bake holds to the rig" writes the holds to an NLA layer in small steps with a progress meter (Esc cancels). A checkbox "Bake when leaving puppet mode" (off by default) does it when you switch tool or mode. If you change a key or a contact after a bake, the state turns "out of date", the layer is switched off and Live takes over again (never both). "Remove bake" takes the layer off | 3.5 |
| 🚦 | **The state is always visible:** in the sidebar box "Contacts and locks" (*Live: contacts are solved by the puppet. Not baked: plain Blender and exports will not see the holds* / *Baked: up to date* / *Baked: out of date*) and as one line in the viewport | 3.5 |
| 🛡️ | **Flip guard:** pulling the chest straight back with the hips pinned no longer pops the body; a mouse step that would move a joint a lot is shown as at most 40 mm | 3.6 |
| 🗒️ | Small things: a pin switched on with later key poses and no end says so in the status line; Ctrl (rotate) and Alt (twist) also work when you press on a joint dot; Rigify IK poles that you did not key are no longer moved by the tool | 3.7 |

### What the hands-on with v6.0 had shown, and why v6.1 changes the design

The animator posed in puppet mode with Auto key, went to normal mode, rotated one FK bone and keyed it, came back to puppet mode and scrubbed: the rig snapped to an unpredictable moment, "probably due to the NLA clip". The reviewer re-enacted the steps on v6.0 (the animator's own session files held no edits): the normal-mode key itself is fine (the pose shown before and after the key is the same, 0.0 mm), but on re-entering puppet mode the layer was rebuilt from the new keys and the keyed frame was solved again onto the hold, so the keyed frame then showed 141 mm, 129 mm and 23 mm away from what had been keyed (three cases), and the neighbouring frames moved with it (22 to 34 mm). That is the snap: the hold overrides the key, and only at re-entry, so it looks random. With the review patch of v6.0 the rebuild was sliced, and a scrub before the slices were done showed a half-built layer 127 to 141 mm from the finished one.

v6.1's live holds remove that cause: there is no layer to rebuild and no half-built layer, and with the patch the same frame shows the same pose in every scrub order (0.0 mm). The review's variations of the same sequence (20 runs on the tentacle and the biped steps) found no snap by scrub order. They did find the same kind of effect in a new form, see "What is still open".

The hands-on also had a second finding that had been mixed up: why skin drag "seemed to work" in v5.9. The review's answer: on the thin tentacle many presses land on a joint dot (45 to 92 % depending on UI scale), and a press just beside the tube misses the mesh and falls back to the 90 px joint pick; both start a drag, so the tentacle felt like skin drag. Presses on the skin away from a dot were cancelled from v5.8 to v6.0 on every rig: at UI scale 1 that is 44 % of the presses on the broad biped and 55 % on the tentacle. The real skin drag last worked in v5.7.

### What the review found, in plain words

![Builder: hold error, raw against Live and baked](pictures/v61_hold_error_raw_live_baked.png)
*Builder's numbers on the code as delivered, before the review patch (`FIX_REPORT_V6_1W.md`, table "Hold error over the contact frames", whole frames, the largest of the listed joints per scene): how far the held joint is from its place on the frames of a contact. Red: your keys alone. Blue: Live holds. Light blue: the baked layer. Drawn for publication from the table; no new measurement.*

- 🚫 **A key made in normal mode on a held limb inside a contact springs back** (finding 1, the one that must be decided before the animator works back and forth between modes). The key stores what you rotated; 0.2 s later the hold solves the frame again and the bone you rotated swings back: 68 mm on the tentacle, 226 mm on the biped thigh (15 degrees, Auto key or whole-pose key); under an up-to-date bake 38 and 121 mm (8 degrees). Visiting the frame again gives the same pose, so it is predictable, but the key is stored and not shown. Keys outside a contact, or on a contact's first frame, do not jump (0.0 mm). Not patched: the review proposes a rule (your explicit edit wins on its frame) and, until then, a sentence in `TRY_ME.md`.
- 🐢 **Scrubbing an existing animation was slow** (finding 2): a contact added to an animation keyed like a shot cost 335 ms per held frame on the plain biped (up to 2.2 s) and 164 ms on Rigify. Patched with a cache and an unbudgeted solve: 107 ms (plain) and 155 ms (Rigify) the first time a frame is visited, 1.2 and 2.9 ms per frame on a second pass. The builder's 14 to 45 ms are for scenes the tool made itself.
- 🎲 **The same frame showed different poses** (finding 3): 0.08 to 1.24 mm from visit to visit, because the solver stops at a clock deadline. Patched: 0.0 mm in every scrub order on all five scenes, also with the solver clock made 6 times faster.
- 👻 **Phantom pins after Ctrl+Z** (finding 5): landing on a held frame and undoing left timeless pins on the hips (or the tentacle base) and on the contact joints. Patched.
- ✅ **Skin drag: ready.** The pie: ready with warnings (48 entries on 4 scenes; four entries on end points did nothing, patched as greyed). Bake, state, remove, save and leave-bake: ready with warnings. Flip guard: ready with the patch. Override note and Ctrl / Alt on dots: ready. Rigify pole fix: ready.

![Review: cost per held frame](review/pictures/rv61_cost_per_held_frame.png)
*Review, finding 2: plain biped and Rigify with contacts added to an existing animation. Red: as delivered, milliseconds per held frame on the first pass (nothing is cached; a second pass cost about the same). Blue: with the patch, per held frame on the first pass. Light blue: with the patch, mean per frame on a second pass (cache). Drawn for publication from the numbers in the review; no new measurement.*

### What the patch changed

- ✅ The live solve is unbudgeted (same pose every time) and cached by frame, mode, plants, locks and your pose on that frame; the cache is emptied whenever the keys are read again.
- ✅ The tool's own writes during the live solve no longer mark the animation as changed (an extra solve after landing on a frame: 1 to 0), and no longer leave the solver's pins in the undo record.
- ✅ When a hold cannot be met, the viewport line says so ("the hold misses by 57 mm on this frame (out of reach)"; said on 9 of 9 frames over 1 mm, on none elsewhere).
- ✅ The flip guard no longer lags ordinary fast drags (constant 12 changed to 20).
- ✅ Pie entries that cannot work on end points are greyed.

### First hands-on of v6.1

The animator tried the patched version. Keying in puppet mode, switching to normal mode and back felt much better, and having no extra track helped. Skin drags and joint drags felt good. Two things to look at: Ctrl-drag rotation on a joint sometimes feels inverted, and at a joint limit the whole upper body is pushed at once instead of giving way gradually from the hips outward. No numbers were taken. The tests of this round (builder and review) checked that Ctrl and Alt on a dot start a drag that turns a bone, not which way it turns, and did not look at how a push spreads at a joint limit.

### What is still open

- **A key made in normal mode on a held limb inside a contact springs back** (finding 1, above). The next round works on it.
- **First visit of a held frame is not free** on a real shot: 0.1 to 0.4 s per held frame even with the patch (the second pass is instant). Live costs 14 to 45 ms per solved frame on the scenes the tool made itself, so heavy rigs do not play in real time; the bake is the answer for long shots.
- **Bake times:** 0.3 to 6.6 s on the variety rigs and scenes, and 13 to 50 s on the biped steps after one more contact.
- An F-curve modifier added under an up-to-date bake is not noticed by the state line; a bake can write nothing (CloudRig and the tube: your keys already held within tolerance) and the state then stays "Live: Not baked" (finding 7).
- A normal-mode key under an up-to-date bake goes through Blender's own NLA remap: the stored key is 2.1 degrees (tentacle) or 1.1 degrees (biped) from what was shown (finding 6).
- "Pin location" inside a contact with Auto key off is drawn pressed but changes nothing visible (finding 11).
- Everything that needs a real window (see 3.10).

## 3. Technical details

### 3.1 Files

| Path | Content |
|---|---|
| `FIX_REPORT_V6_1W.md` | builder's report: items 1 to 4 (skin drag, pie, live holds and bake, flip guard / override note / Ctrl-Alt on dots / Rigify pole), hold error and cost tables, regression, scenes, "to watch" |
| `TRY_ME.md` | text for the hands-on, with a note at the top for the state after the review (that note wins where the text below it says otherwise) |
| `KIT_FILES.txt`, `KIT.md` | kit files run (kit v6.1; line 1 of `KIT_FILES.txt` says "KIT FILES of v6.0": the builder's label carried over from v6.0, left as written; the review notes it too) and which published file each omitted copy equals |
| `code/` | the five files new or changed in this version, patched state: `puppet_window.py` (window, drag, pie, flip guard, sidebar), `puppet_v60.py` (contact keys, switches, after-action), `puppet_v60_build.py` (rebuild, `EXACT` unbudgeted solve), `puppet_v60_layer.py` (layer write-down used by the bake), `puppet_v61_live.py` (live handler, cache, state, bake operator). `puppet_v60_live.py` of v6.0 is gone. All other files of the work folder's `code/` equal published files (`KIT.md`) |
| `launch_user_window.ps1`, `launch_test_window.ps1`, `run_*.sh` | launchers and headless runners; paths replaced by environment variables (`PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`); the launcher sets `PUPPET_CHEST_HOLD_W` to 0.01 when it is not set |
| `scenes/` | `launch_*.json` (launch files); no Blender files. `tentacle_wall.py` equals the one in `../v6_0/scenes/` (`KIT.md`); the two prepared scenes are made by `tests/p61/mkscenes61.py` |
| `tests/p61/` | builder's scripts of this round (`t1_skin` to `t4d_rigify`, `run_*.sh`, `run_all.sh`) |
| `tests/out/` | result tables: `p61_*` (builder's runs on the delivered v6.1 code), `v60_rerun_rigify` (v6.0 code run again), `launch`. The raw files of the final headless run on the patched code (`rv61_final_plain`, `rv61_final_rigify`) are over 30 KB and are not published |
| `review/REVIEW.md` | independent review: verdict, round trips, skin-drag story, findings 1 to 12, recommendations, to watch, not tested, regression |
| `review/scripts/` | the reviewer's scripts (`rt60`, `rt61`, `skin_story`, `press_seq`, `blind61`, `idle61`, `phantom61`, `pie61`, `bake61`, `flip61`, `miss61`, `export61`, ...); raw output in `review/out/` |
| `review/code_patch/*.diff` | the review patch as three diffs (the patched files themselves are the ones in `code/`) |
| `review/reg/REG_RESULTS.md`, `review/reg/scripts/` | the separate regression run (headless battery, variety battery, launcher dry runs, stale paths) and its scripts |
| `pictures/`, `review/pictures/` | one plot drawn from the builder's table, one from the review's numbers; no screenshots |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out; what was edited when copying |

Which run a result file comes from: `tests/out/p61_*` are the builder's runs on the code as delivered, before the review patch. `rv61_final_*` (not published, see above) is the final headless run after the patch was copied into `code/`. `review/out/` is the reviewer's own measurements; the folders that prove the patch are named in the review's section "Patches to apply before hand-over" (`blp_*`, `idlep_*`, `php_*`, `miss_p`, `fl20_*`, `piep_tent`, `rtp_*`). Test scripts of earlier rounds that the work folder carried along (`tests/p59`, `p60`, `t58`, `v57`, `scripts`, `rv`) equal the published ones of `../v6_0/` and are listed in `KIT.md`. To start a hands-on from the work folder one needs the scene files and rig files, which are not published (`NOT_INCLUDED.md`).

### 3.2 Item 1: the skin drag

In `PUPPET_OT_drag.invoke` the line that decides which joint a skin press drags (`plan = V57.plan_surface(...); j = plan["dj"]`) had slid into a comment. From v5.8 `j` stayed `None` for every press on the skin and the next line cancelled the press; v5.7 had it as code (builder). Reproduced through the real path (keymap, `invoke`, `modal` moves, release) with a camera stand-in: before the fix 0 of 8 skin presses posed, after the fix 8 of 8 on the plain biped, plain biped with Auto key, Rigify, biped steps and tentacle wall (most moved joint 97 to 872 mm).

The review's check (`review/scripts/skin_story.py`, `press_seq.py`): where a press goes, by version.

| press | v5.7 | v5.8, v5.9, v6.0 | v6.1 |
|---|---|---|---|
| within 18 px x UI scale of a dot | joint drag | joint drag | joint drag |
| on the skin away from a dot | surface drag | **cancelled** (6 of 6 sampled on tentacle, plain, Rigify) | surface drag (moved 150 to 1190 mm) |
| beside the mesh, within 90 px of a dot | joint drag | joint drag | joint drag |

Share of presses on the character that hit skin away from a dot: tentacle 55 / 24 / 8 %, biped 44 / 19 / 7 % at UI scale 1 / 1.5 / 2. No other path reached the solver in v5.8 or v5.9; the press path is the same in v5.9 and v6.0 line for line, and the skin pick module is byte-identical from v5.9 to v6.1. Double-click: a click and a second press at the same spot within Blender's double-click time arrives as DOUBLE_CLICK and pins the touched section's joint (with Auto key: a contact), nothing drags; a quick "click, then drag" on the skin therefore pins instead of dragging.

### 3.3 Item 3: the live hold design

Builder, `puppet_v61_live.py`; the review's patch changes are marked.

- **The truth is your keys plus the contact keys.** In Live nothing else is written: no generated key, no NLA layer, no blend-type change. A puppet action (a drag release, a switch) only reads the keys again.
- **Solve at evaluation time.** A `frame_change_post` handler solves the frame from the animator's keyed pose of that frame and the plants (read from the raw animation), in puppet mode and in normal mode, on scrub and on playback. A pose that already holds every contact within 0.1 mm (position) / 0.02 degrees is left alone. A depsgraph handler flags changed keys; a 0.2 s timer tick re-reads them.
- **Determinism.** Channels without an f-curve keep what was written last; before each solve they are put back to what they held before the tool wrote over them (a record in memory plus a copy in the object's property `_puppet_live`, which travels with undo and save; the saved file gets them back in `save_pre`). No warm start. The review found that the kit's solver stops at a wall-clock deadline (anytime solver), which made the same frame differ by 0.08 to 1.24 mm; the patch runs the live and bake solves unbudgeted (`EXACT` in `puppet_v60_build.py`): 0.0 mm in every order on all five scenes.
- **Per-frame cache** (patch, `CACHE`): the solve is keyed by frame, mode, plants, locks and your pose at that frame, and emptied whenever the keys are read again. Second loop of a playback: plain 1.2 ms, Rigify 2.9 ms, tentacle 0.34 ms, steps 0.87 ms per frame; holds unchanged to the last digit.
- **No self-dirtying** (patch): the kit's own write inside the solve reported the action as updated (12 of 60 frames on the tentacle, 10 of 32 on biped steps); the depsgraph handler now ignores updates while the tool itself is solving (`S["busy"]`). **No phantom pins** (patch): `save_pins` is off during the solve; the live result is marked as the tool's own write.
- **Keying in normal mode (builder's rule):** keying stores what the bone shows; the live solve is a projection onto the holds, not an offset, so evaluating again gives the same pose. The builder measured: every key value untouched except Blender's own auto-handle recalculation, the contact joint on its plant (0.3 mm or less), 0.0 mm when evaluating twice, 0.57 mm (biped) / 0.10 mm (tentacle) of movement after the first key, whole pose keyed again and again 0.0 mm per round, one bone of a held chain keyed again and again creeping 0.57 / 0.10 mm per round. **The review's finding 1 overrides this:** for bones the hold does not need the rule is right, for the limb it holds it throws the rotation away 0.2 s later (68 / 226 mm).
- **Add-on disabled:** handlers removed, the channels written over given back, property removed: 0 changed rows in the animator's action. Undo: pose after undo and re-evaluation 0.0 mm from before.

Builder's hold error over the contact frames, whole / quarter frames (mm), raw = your keys only:

| scene | raw | Live | baked |
|---|---|---|---|
| tentacle wall (tip 15 to 39) | 87.99 / 87.99 | 0.078 / 0.078 | 0.123 / 0.250 |
| biped steps (L foot, R hand, R foot) | 19.1 37.8 22.1 / 19.3 39.2 22.8 | 0.052 0.015 0.004 / 0.061 0.015 0.004 | 0.165 0.061 0.178 / 0.792 0.239 0.256 |
| blind plain biped (two feet overlapping) | 1.8 2.4 / 1.8 2.7 | 0.039 0.044 / 0.039 0.081 | 0.167 0.243 / 0.197 0.775 |
| blind Rigify (two contacts in a row, left foot) | 1.5 3.3 / 1.5 3.3 | 0.463 0.003 / 0.541 0.003 | 0.463 0.003 / 0.541 0.234 |
| sparse plain (only the hips keyed) | 48.2 / 48.2 | 0.266 / 0.396 | 0.266 / 0.266 |

Scrub order (forward, random, backwards, every whole and quarter frame of the contacts), builder: 0.000 mm on tentacle, steps, blind plain, blind Rigify; 0.031 to 0.036 mm on the sparse scene. Live against baked, whole body: 0.62 (tentacle), 0.99 (steps), 3.91 (blind plain), 5.30 (blind Rigify; whole frames 0.04), 3.28 mm (sparse); in the one-frame release strip the bake fades out linearly while Live ends at once (up to 15.3 mm on the steps hand, whole frames identical). The review's reading: Live is the exact one; the jump when the state flips is under 4 mm on whole frames.

Builder's cost, quiet machine (`frame_set` over the whole animation twice; mean (max) per frame including frames without a contact):

| scene | live off | Live on | per solved frame | fps over the animation | baked playback |
|---|---|---|---|---|---|
| tentacle wall | 0.09 ms | 5.3 (16.3) ms | 14.2 ms (44 of 120 frames) | 188 | 0.12 ms |
| biped steps | 0.13 | 13.9 (36.2) | 26.0 (34 of 64) | 72 | 0.21 |
| blind plain | 0.12 | 7.5 (22.3) | 19.6 (30 of 80) | 134 | 0.20 |
| blind Rigify | 0.72 | 9.8 (82.9) | 45.4 (16 of 80) | 102 | 0.77 |
| sparse plain | 0.05 | 14.1 (71.9) | 37.6 (18 of 48) | 71 | 0.08 |

The review's cost on a real shot (`review/scripts/blind61.py`: an animation keyed on every control at 1, 10, 20, 30 and 40, then contacts keyed on top): per held frame, first visit, plain 335 ms as delivered (max 2.2 s), Rigify 164 ms (max 0.5 s), sparse 58 ms; with the patch plain 107 ms (max 0.39 s), Rigify 155 ms, later visits 1 to 3 ms. Two causes: the kit's time budget cut each call and the solve restarted from the cut point (unbudgeted is 3 times faster on the plain biped), and nothing was reused (a second playback loop cost the same as the first, 256 against 268 ms). A first visit of a far hold stays 0.1 to 0.4 s; a warm start would cost determinism.

### 3.4 Item 2: the pie menu

Right-click (keymap `puppet.pie_open`, RIGHTMOUSE press) on a joint dot or on skin opens `PUPPET_MT_pie` via `wm.call_menu_pie`; on empty space the click passes through. The joint is stored at the right-click (`Core.pie_joint`); entries carry it as `joint` and the operator `puppet.pie_action` uses it, not the hover. Slots: west Pin location, east Pin rotation, north Lock joint, north-west Lock stop, north-east Lock rotation, south a box with Clear this joint and a smaller Clear all, south-west End contact here (only when a contact holds the joint on this frame and did not start on it), south-east Remove contact (once). Every entry has an icon and is drawn pressed when active; the title has no icon. "End contact here" writes contact keys also with Auto key off; "Remove contact" appears once.

Tests: builder, each entry called with the stored joint while the hover was moved to another joint: 47 of 47 checks each on plain, Rigify and tentacle. Review: 48 entries on 4 scenes, undo exact; **24 of 48 checks on end points did nothing** (Pin rotation, Lock joint, Lock stop, Lock rotation answer "only PIN location"; `end_pt` was computed in `PUPPET_MT_pie.draw` and never used); the patch greys those four. The pie itself was drawn into a recording layout only.

### 3.5 Bake, state machine, leave-bake

- **Bake holds to the rig** (operator `puppet.bake`, modal, Esc cancels; the same slices also run from `bpy.app.timers`): the v6.0 layer write-down for all contacts in slices of 0.15 s (the first one 0.5 s); progress is solved whole frames over all frames (window-manager progress, sidebar bar, viewport line *Baking holds to the rig: N %   (Esc cancels)*). Between slices the part-built layer is parked (muted, channels given back). The layer rules of the v6.0 review are kept.
- **States:** Live (no layer) -> baked (layer on, the live solve idle: 0 solves counted) -> a key or contact changes, the handler flags it -> out of date (layer muted, Live runs again; the display with the layer muted equals the display with the layer removed, 0.0 mm) -> bake again -> up to date -> Remove bake (track and action gone, blend type back, 0 changed rows in the animator's action). Builder: 18 checks each on steps and tentacle; leave / cancel / NLA / undo / save 14 checks each on steps, tentacle and sparse. Repeat bake: 0 layer values and 0 animator values change.
- **Bake when leaving puppet mode** (checkbox, off): leaving the tool with it off starts nothing; on and not baked starts the bake (progress 33 to 100 %, never down); already baked: nothing. Esc cannot stop it (only the button's operator listens); the window stays usable and the bake ends by itself.
- **Rigs with other NLA tracks:** Live holds (0.05 to 0.29 mm), the bake is refused with a message.
- **Saved files opened in a second Blender process without the add-on** (builder, review): saved with a bake, the holds are there (joint moves 0.58 mm over the contact; review: tentacle 0.25 mm, biped 0.79 mm); saved live, the file shows the raw animation (48 mm drift in the sparse scene; review: 88 / 19 mm) and the channels without f-curve equal the animator's own values.
- **Review, findings 6 and 7:** a normal-mode key under an up-to-date bake goes through Blender's NLA remap (stored key 2.1 / 1.1 degrees from what was shown; the pose differs from the same edit without a bake by 3.3 / 2.4 mm); the state can miss an F-curve modifier (the signature hashes keys and handles only); on CloudRig and the tube the bake wrote nothing and the state stays Live. Recommendation (not built): keep the bake muted while you work and switch it on only in `save_pre` and when leaving puppet mode with the option on.
- **Exports:** with the add-on running, the live handler runs inside FBX, glTF and BVH export (every held frame solved: 22 of 22) and inside an F12 animation render (Cycles CPU, no crash); Alembic called it but solved 2 of 6 held frames. The exported files were not read back.

### 3.6 Flip guard

`Drag._flip_guard`: a mouse step that moves any joint more than max(60 mm, K x the mouse step) is shown as a 40 mm move; same-target ticks are not limited; `PUPPET_FLIP_GUARD=0` switches it off for tests. Builder (K = 12): chest skin pulled back 120 mm with the hips pinned, 27 cases (offset 0 / 30 / 60 mm x 9 angles): jumps over 100 mm 16 of 27 to 0 of 27 on both rigs (largest 337 to 59 mm plain, 452 to 58 mm Rigify); the guard fired 304 / 342 times; the cost was a median end miss of the grab point of 10 to 43 mm (plain), 81 to 86 mm (Rigify). Review, finding 9: ordinary fast chest drags (mouse steps of 12 mm) make the guard fire at K = 12 (4 of 24 drags on the plain biped, 2 of 24 on Rigify; the grabbed point trailed the mouse by 44 mm median, 72 mm max, instead of 1 mm). With K = 20 (the patch) 0 of 24 ordinary drags are touched (lag 1.2 / 6.7 mm median) and the pull back still has 0 jumps over 100 mm (worst 95 / 99.5 mm; guard off: 16 of 27, worst 309 / 499 mm).

### 3.7 Item 4: override note, Ctrl / Alt on dots, Rigify pole

- **Override note:** a pin switched on with Auto key and later key poses and no end says "Note: no end yet: it holds your 6 later key poses too (to frame 32). Press again where it lets go"; no note on the off press or when no later key exists (3 of 3).
- **Ctrl / Alt on joint dots:** a press on a dot with Ctrl (rotate) or Alt (twist) starts the surface drag of the section that starts at that joint, touched at the middle of its bone; end joints and lower-spine joints stay a joint drag. 12 of 12 checks each on plain, Rigify and tentacle (tentacle Ctrl 5.7 to 23 degrees, Alt 9.4 to 9.7 degrees; on a round tube Alt moves 0 mm, as expected). Review: ready.
- **Rigify IK pole:** the tool restored only the controls of the plan of the frame it solved, so a frame in the other IK / FK state left its IK controls where it had written them; now all controls of every limb mode are given back. Builder's test (Rigify leg keyed FK 1 to 9, IK from 10, contact across the change): before the fix three controls changed by 0.003 / 0.0001 / 0.006 after scrubbing, after the fix 0 changed channels (6 of 6). Neither the builder nor the review could reproduce the v6.0 review's 47 to 149 m.

### 3.8 Review findings 1 to 12

| # | Severity | Finding | Numbers | Patched? |
|---|---|---|---|---|
| 1 | must fix | A normal-mode key on a held limb inside a contact springs back (`depsgraph_handler` sets dirty on any action change, `sync()` at the next tick solves the frame again and projects it onto the hold) | 68 mm tentacle, 226 mm biped thigh; 38 / 121 mm under a bake; whole-pose key the same; keys outside a contact or on its first frame 0.0 mm | **not patched** (rule proposed: your explicit edit wins on its frame; until then say it in `TRY_ME.md`) |
| 2 | must fix | Live is slow on a real shot | 335 ms (max 2.2 s) plain, 164 ms (max 0.5 s) Rigify, 58 ms sparse per held frame; prepared scenes 14 to 27 ms | patched (`EXACT`, `CACHE`): 107 ms / 155 ms first visit, 1.2 / 2.9 ms later |
| 3 | must fix | The same frame shows different poses (anytime solver deadline) | plain 1.24 mm (random order) / 0.55 mm (backward), Rigify 0.63, sparse 0.21, steps after a key 0.08 to 1.21; run to run 1.208 / 0.362 / 0.076 against 0.846 / 0.362 / 0.286 | patched: 0.0 mm in every order, also with the solver clock 6 times faster |
| 4 | must fix | The live solve marks itself dirty | 12 of 60 frames (tentacle), 10 of 32 (steps); no endless loop (50 idle ticks: 0 calls) | patched: refreshes during playback 12 to 0, extra solves after landing 1 to 0 |
| 5 | must fix | Phantom pins after Ctrl+Z (the solver's pins stored for undo: every contact's plant and the root) | timeless pins on `t01` or the hips plus the contact joints; the root pin stays at free frames; a file saved on a held frame carries them | patched (`save_pins` off during the solve): no pin |
| 6 | should fix | A normal-mode key under an up-to-date bake goes through Blender's NLA remap | stored key 2.1 deg (tentacle) / 1.1 deg (biped) from what was shown; pose differs by 3.3 / 2.4 mm | not patched (keep the bake muted while you work) |
| 7 | should fix | The state can miss a change; a bake can write nothing | a Noise modifier under an up-to-date bake leaves "Baked: up to date"; CloudRig and the tube: bake writes no layer, state stays Live | not patched (say "Baked: nothing was needed") |
| 8 | should fix | A hold that cannot be met is silent in Live | tentacle, second contact on the tip (3 to 11, base moved at 12): tip 26 to 57 mm off on frames 6.75 to 8.75 | patched: the viewport line names the miss (9 of 9 frames over 1 mm, none elsewhere) |
| 9 | should fix | The flip guard lags ordinary fast drags (`GUARD_K = 12`) | trail 44 mm median, 72 mm max; plain 4 of 24 drags, Rigify 2 of 24 | patched: K = 20 |
| 10 | should fix | The pie offers four dead entries on end points | 24 of 48 checks did nothing | patched: greyed |
| 11 | nice to fix | "Pin location" in a contact with Auto key off is drawn pressed but only drops the in-memory pin | nothing visible happens | not patched |

Finding 12 (warnings, not numbered as faults): bake time 0.3 to 6.6 s on the variety rigs and scenes, 13 to 50 s on the biped steps after one more contact; "Bake when leaving puppet mode" starts on leaving the tool (8 slices, progress 40 to 100 %, never down), not while a drag runs, not when already baked; Remove bake leaves the animator's action with 0 changed rows on all eight launches and both scenes; saved files and exports as in 3.5; one-way promise: 0 changed rows in the animator's action over every scrub, playback loop, export and pie test; disable: handlers removed (7 lists, 0 left), timers removed, property gone.

Verdict table of the review (as delivered / with the patch): tentacle wall ready with warnings / ready with warnings; biped steps ready with warnings (phantom hips pin after undo) / ready with warnings; plain biped with contacts added to an animation **not ready** (335 ms per held frame, 1.24 mm visit to visit) / ready with warnings (107 ms, 1.2 ms after); Rigify, same, **not ready** (164 ms, 0.63 mm) / ready with warnings (155 ms, then 2.9 ms); variety rigs (Auto-Rig Pro, Mixamo, CloudRig, Rig Creator, quadruped, tube) ready with warnings (0 errors, holds 0.82 mm or less, remove bake 0 rows) / same. Features: skin drag ready; pie ready with warnings; Live holds not ready as delivered, ready with warnings with the patch except finding 1; keying in normal mode inside a contact **not ready** (finding 1); bake / state / remove / save / leave-bake ready with warnings; flip guard ready with the patch (K 12 to 20); override note and Ctrl / Alt ready; Rigify pole fix ready.

### 3.9 Regression, round trips, where the review corrects the builder

**Final headless run on the patched code** (`tests/out/rv61_final_plain`, `tests/out/rv61_final_rigify` of the work folder, `code/tests_headless.py`; neither log shows a traceback or an error): compared with the final run of window v6.0 on the patched v6.0 code (`../v6_0/tests/out/rv60_final_*`), 0 of 183 boolean and string results differ on the plain biped and 0 of 209 on Rigify. The v6.1 runs have 3 (plain) and 6 (Rigify) more numeric results, all in the tick-by-tick flick section (a tick more). The raw files of both runs are over 30 KB and are not published (`NOT_INCLUDED.md`), so this statement cannot be re-checked from this folder; the review's own comparison (`review/reg/REG_RESULTS.md`, published) is the checkable one.

The builder's own comparison with the v6.0 reference (`tests/out/p61_final_*/CMP_vs_v60.txt`): 0 boolean or string leaves differ on both rigs (1155 / 1204 leaves); numbers differing 213 (plain) / 253 (Rigify), the non-timing sections moving by 0.001 to 0.05 mm, the wall-clock sections by tens of mm or ticks; the same two kinds of difference appear when the v6.0 code itself is run again (`tests/out/v60_rerun_rigify`) and with the flip guard off: they are run-to-run timing of the budgeted solver.

The review's regression run (`review/reg/REG_RESULTS.md`, `tests_headless.py` on plain and Rigify, v6.1 and the patch against the v6.0 reference): 0 tracebacks; boolean and string leaves different: 0 plain, 4 Rigify as delivered (all "pending" flags of wall-clock sections); outside those sections every number within 0.1 mm except one Rigify flick still pending when the clock stops (34.7 mm). The final patch against v6.1: 1 boolean leaf per rig differs (a flick still pending when the clock stops). Variety battery (8 launch files, v6.1 and patch): 0 errors; joint drag 47 to 49 mm of 50; skin drag hit on all 8; pie pin set and cleared; Live holds 0.82 mm or less except the tentacle wall with a second contact 3 to 11 (57.23 mm at frame 8: two contacts on one joint with a gap of 3 frames; finding 8's case; the baked scrub gives the same); bake "baked" on 6, "nothing written" on 2; remove bake 0 rows everywhere; v6.1 and patch identical except timing. Launcher dry runs: 10 of 10 print the command and write nothing.

**Round trips, v6.1 Live** (`review/scripts/rt61.py`, 20 runs: tentacle and biped steps; key inside a contact, outside, on the first frame, whole-pose key, several round trips, random sessions, with an up-to-date and an out-of-date bake; scrub forward, backward and in random order in both modes after every step):

| measure | tentacle | biped steps |
|---|---|---|
| same frame, same keys, two visits | 0.0 to 0.006 mm | 0.0 to 1.21 mm (clock dependence, finding 3; with the patch 0.000 mm in all 8 re-runs) |
| holds over every held quarter frame | 0.008 to 0.29 mm | 0.05 to 0.31 mm |
| frames outside every contact against your keys alone | 0.0 mm | 0.0 mm |
| key outside a contact, or on a contact's first frame | no jump (0.0 mm) | no jump (0.0 mm) |
| one held-chain bone rotated 15 deg and keyed inside a contact: the pose 0.2 s later against what you rotated | **68 mm** (t10) | **226 mm** (thigh) |
| the same under an up-to-date bake | 38 mm (8 deg) | 121 mm (8 deg) |
| random sessions with such keys | 2.7 to 50 mm | 0.2 mm |

**Where the review corrects the builder** (the review stands):

- The builder's "0.000 mm" scrub order holds on the prepared scenes only; the review found 0.08 to 1.24 mm on shots made like real animation, from visit to visit and run to run (finding 3).
- The builder's 14 to 45 ms per solved frame are for scenes the tool made itself; on an existing animation it is 164 to 335 ms as delivered (finding 2).
- The builder chose "keying stores what the bone shows; the live solve projects onto the holds" and measured it stable; the review shows it throws the rotation of a held limb away 0.2 s later (finding 1).
- The builder could not explain why skin drag had seemed to work in v5.8 and v5.9; the review explains it (3.2).
- The builder's flip guard (K = 12) lags ordinary fast chest drags; K = 20 (finding 9).
- `TRY_ME.md` and `FIX_REPORT_V6_1W.md` are the builder's texts and were kept as written (paths, process lines and the build name aside); only the note at the top of `TRY_ME.md` states the state after the review.

### 3.10 Not tested, and what to watch in a hands-on

Not tested (review): a real window (events, timers, drawing, GPU, the pie itself, progress cursor, modal transforms with the timer, real playback speed with drawing); the exported files' content; rotation contacts that really turn (the review's head contact held a pose that did not change: 0.0 deg raw); undo of the Bake operator as one step in the real undo system; library overrides; a second armature with its own contacts; the builder's 0.57 mm creep per round of keying one bone (finding 1 dominates it); the v6.0 Rigify 47 to 149 m case (not reproduced, even on v6.0 code). Builder: real playback, the modal bake operator, real Esc, `wm.progress_*` on screen, the timing of the depsgraph handler for keys moved in the Dope Sheet, `frame_set` inside the frame handler when plants must be re-read (guarded against recursion, Blender may still warn).

To watch in a hands-on (only a real window shows these; review and builder lists together):

1. Finding 1: rotate a held limb in normal mode with Auto key on, release: does it swing back? (expected yes, 0.2 s later).
2. Scrubbing speed on the plain and Rigify rigs after adding a contact to existing animation: first pass 0.1 to 0.4 s per held frame even with the patch, the second pass is instant; playback with Live in a real viewport (drawing adds to the 14 to 45 ms).
3. "Bake when leaving puppet mode" while you start rotating bones in normal mode: the bake's slices run during a modal transform and can stutter it; Ctrl+Z while a bake runs may leave the progress counter in the cursor; other things pressed while the Bake button's modal runs.
4. Double-click on the skin pins the section joint; a quick click-then-drag pins instead of dragging.
5. The pie: RMB release semantics (a quick click leaves it open; hold-and-release picks), slot positions and text length, the pressed look, greyed entries on end points, the joint it acts on after the mouse moved; RMB on empty space must still open Blender's context menu (checked headless); RMB during a drag cancels the drag.
6. The state line wording and warning icons; whether "Not baked" is understood as "export needs the bake"; the viewport line when a hold misses.
7. Keys shadowed by the tool: LMB double-click, Ctrl+LMB, Alt+LMB, RMB, P, O, L, J, U, X, C.
8. A saved file opened in plain Blender after a bake; exports: read an FBX made with Live back into a clean file and check a foot (not done).
9. The chest flip guard should feel like a fast turn, not a lag.
10. From the first hands-on: Ctrl-drag rotation on a joint (sometimes feels inverted), and a joint limit pushing the whole upper body at once instead of from the hips outward.
11. A second scene in the same file: the frame handler solves the rig at the frame of whatever scene changed frame, even if the rig is not in it.
