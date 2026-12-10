# Window v6.1 ("live holds") - fix report

Folder `<work>/window/v6_1\` (copy of v6.0 with the review patch). Headless only (`bforartists.exe -b`). Kit files (`KIT_FILES.txt`) are byte-identical to v6.0 (checked with `cmp`). Marker comments `# V61w (item N)` in the code. All four launcher variants print their command with `-DryRun` and write nothing; `PUPPET_CHEST_HOLD_W=0.01` is kept.

Code changed: `puppet_window.py`, `puppet_v60.py`, `puppet_v60_build.py`, `puppet_v60_layer.py` (one line removed); new: `puppet_v61_live.py` (replaces the hidden `puppet_v60_live.py`, deleted). Removed without a commented copy: hover badges, rebuild-policy setting and its timer, "How contacts are held" choice, "Contacts hold on/off", "Rebuild all".
Tests: `tests\p61\` (scripts), raw output `tests\out\p61_*`, logs `tests\logs\p61_*.log`, whole battery `tests\p61\run_all.sh`. All checks of the last full run pass (pie 47 per scene, state machine 18, keying / undo / disable 15, leave / cancel / NLA / undo 14, saved files 10, sidebar 11, Rigify pole 6, note 3, Ctrl / Alt 12 per rig, skin 8 of 8 per scene; details below). Everything was tested through the functions and operator methods the window calls, with a camera stand-in; **no real window, no real events, no GPU drawing**.

## Item 1. Skin drag regression - DONE

**Cause.** In `PUPPET_OT_drag.invoke` the line that decides which joint a skin press drags had slid into a comment:
`plan = V57.plan_surface(...)  # V58 (item 1); j = plan["dj"]`. Since v5.8 `j` stayed `None` for every press on the skin, and the next line (`if j is None: return {'CANCELLED'}`) ended the press. v5.7 had it as code (`...; j = plan["dj"]`). Fixed in `puppet_window.py` (`# V61w (item 1)`).
**How sure.** Reproduced through the real path (keymap match -> `PUPPET_OT_drag.invoke` -> `modal` moves -> release) with a camera stand-in: **before the fix 0 of 8 skin presses posed (`tests\logs\p61_skin_plain_BEFORE_FIX.log`), after the fix 8 of 8** on the plain biped, plain biped with Auto key on, Rigify, biped steps and tentacle wall (8 skin points each, all at least 45 px from any joint dot; the most moved joint moved 97-872 mm). The dead line is certain. I cannot see a window, so I cannot prove it is the only reason, and I cannot explain why the animator saw skin dragging work in v5.8 / v5.9: the same line is dead in both source files (v5.9 line 611). The press, the keymap items (DOUBLE_CLICK toggle, RIGHTMOUSE, LEFTMOUSE press, ctrl, alt), the polls and the hover were checked with the test: the keymap sends the press to `puppet.drag`, the polls pass, the hover's badge grace zone and the badge click only act in the strip next to a hovered joint dot (now removed with the badges).
Tests: `tests\p61\t1_skin.py`, `ev61.py`, `run_item1.sh`.

## Item 2. Pie menu instead of hover badges - DONE

Badge row deleted (rects, hit test, grace zone, drawing, setting). Right-click (keymap `puppet.pie_open`, RIGHTMOUSE press) on a joint dot or on skin opens `PUPPET_MT_pie` via `wm.call_menu_pie`; on empty space the click passes through. The joint is stored at the right-click (`Core.pie_joint`); entries carry it as `joint` and the operator `puppet.pie_action` uses it, not the hover.
Slots: west Pin location, east Pin rotation, north Lock joint, north-west Lock stop (bend limit), north-east Lock rotation, south a box with Clear this joint and a smaller Clear all under it, south-west End contact here (only when a contact holds this joint on this frame and did not start on this frame), south-east Remove contact (once). Every entry has an icon (`PINNED`, `CON_ROTLIKE`, `DECORATE_LOCKED`, `CON_ROTLIMIT`, `LOCKED`, `X`, `TRASH`, `PAUSE`, `CANCEL`) and is drawn pressed (`depress=`) when active. No icon on the title. Double-click = pin location stays; letter keys stay.
Review notes fixed: "End contact here" writes contact keys also with Auto key off (checked: contact ends at this frame, no timeless pin); "Remove contact" appears once. Test: each entry called with the stored joint while the hover was moved to another joint: plain, Rigify, tentacle **47 of 47 checks each** (state, keys, pressed look, icons, Clear all inside the box, double-click and letters still bound). The pie itself was drawn into a recording layout only. `tests\p61\t2_pie.py`.

## Item 3. Live holds default, bake only when asked - DONE (with the limits below)

**Design built.** `puppet_v61_live.py`.
* The truth: your sparse keys + the contact keys. In Live nothing else is written: no generated key, no NLA layer, no blend-type change. A puppet action (drag release, switch) only reads the keys again (`V60.live_after_action`).
* A `frame_change_post` handler solves the frame from the animator's keyed pose of that frame plus the plants (read from the raw animation), in puppet mode and normal mode, scrub and playback. A pose that already holds every contact within 0.1 mm (position) / 0.02 deg is left alone.
* **Deterministic.** Channels without an f-curve keep what was written last; before each solve they are put back to what they held before the tool wrote over them (record in memory, copy in the object's property `_puppet_live`, which travels with undo and save; the file saved gets them back in `save_pre`). Result: same pose whatever the scrub order. No warm start.
* **Keying in normal mode (the rule I chose).** Keying stores what the bone shows (what you see is what is keyed, as the puppet's own keys). The live solve is a **projection** onto the holds, not an offset, so evaluating again gives the same pose: no doubling, no drift. Tested on the biped steps and the tentacle: key as shown, re-evaluate from another frame: every key value is untouched except Blender's own auto-handle recalculation of the neighbour keys of that bone; the contact joint stays on its plant (<= 0.3 mm); evaluating twice: 0.0 mm; after the first key the pose moved 0.57 mm (biped) / 0.10 mm (tentacle) (the solver is not exactly idempotent), and **keying the whole pose again and again: 0.0 mm per round** (0.06 mm in the first). Not stable: keying only ONE bone of a held chain again and again creeps 0.57 mm per round (biped) / 0.10 mm (tentacle); keying only the chain bones of the tentacle jitters 0.25-0.94 mm per round (the other bones are solved again each time). Rotating a held chain bone 6 deg and keying it: result stable between evaluations (0.0 mm), the hold wins (0.005 mm).
* Add-on disabled: handlers removed, the channels written over are given back, the property removed: animator action 0 changed rows. Undo (ed.undo_push / ed.undo): pose after undo and re-evaluation 0.0 mm from before, channels without f-curve equal.
* **State, always shown.** Sidebar box "Contacts and locks": the full sentence (*Live: contacts are solved by the puppet. Not baked: plain Blender and exports will not see the holds* / *Baked: up to date* / *Baked: out of date (keys changed since the bake)*), warning icon on the first and last, plus buttons and the checkbox; viewport line (short): *Live: not baked* / *Baked: up to date* / *Baked: out of date* / *Baking holds to the rig: N %   (Esc cancels)*. Drawn into a recording layout only (11 of 11 checks).
* **Bake holds to the rig** (operator `puppet.bake`, modal: Esc cancels; the same slices also run from `bpy.app.timers`): the v6.0 layer write-down for all contacts in slices of 0.15 s (first one 0.5 s), progress = solved whole frames / all (window-manager progress, sidebar bar, viewport line). The layer rules of the review are kept. Between slices the part-built layer is parked (muted, channels given back). While the bake is up to date the layer is on and the live solve is idle (0 solves counted); the moment keys or contacts change the state turns out of date, the layer is muted, Live takes over (**no doubling: display with the layer muted equals the display with the layer removed, 0.0 mm**). Repeat bake: 0 layer values and 0 animator values change. **Remove bake**: layer track and action gone, blend type back (COMBINE -> COMBINE), animator values 0 changed rows.
* **Bake when leaving puppet mode** (checkbox, off): leaving the tool with it off starts nothing; on and not baked starts the bake (progress rises 33 -> 100 %, never down); already baked: nothing. Esc: the bake stops, progress closed, layer off, Live holds (hold 0.05 mm). Only the button's operator listens to Esc; the leave-bake runs from a timer without Esc.
* Rigs with other NLA tracks: Live holds (0.05-0.29 mm), the bake is refused: "Bake refused: the rig already has NLA tracks (Animator base): ... The Live holds still work".
* Saved files opened in a second Blender process without the add-on: file saved **with a bake** shows the holds (layer on, joint moves 0.58 mm over the contact; the object's property keeps the animator's values of the channels the layer animates); file saved **live** shows the raw animation (48 mm drift in the sparse scene, no layer), channels without f-curve equal the animator's own values (0.0 difference). 10 of 10, 10 of 10, 4 of 4 checks.

**Hold error over the contact frames, whole / quarter frames (mm).** raw = the animator's keys only.

| scene | raw | Live | baked |
|---|---|---|---|
| tentacle wall (tip 15-39) | 87.99 / 87.99 | 0.078 / 0.078 | 0.123 / 0.250 |
| biped steps (L foot, R hand, R foot) | 19.1 37.8 22.1 / 19.3 39.2 22.8 | 0.052 0.015 0.004 / 0.061 0.015 0.004 | 0.165 0.061 0.178 / 0.792 0.239 0.256 |
| blind plain biped (two feet overlapping) | 1.8 2.4 / 1.8 2.7 | 0.039 0.044 / 0.039 0.081 | 0.167 0.243 / 0.197 0.775 |
| blind Rigify (two contacts in a row, left foot) | 1.5 3.3 / 1.5 3.3 | 0.463 0.003 / 0.541 0.003 | 0.463 0.003 / 0.541 0.234 |
| sparse plain (only the hips keyed, legs have no f-curves) | 48.2 / 48.2 | 0.266 / 0.396 | 0.266 / 0.266 |

Live vs baked, whole body, whole + quarter frames inside the contacts (excluding the one frame after the last held frame): tentacle 0.62, steps 0.99, blind plain 3.91 (at an animator key frame the bake keeps the animator's pose as seen if it holds within 1 mm, Live projects it), blind Rigify 5.30 (whole frames 0.04; a quarter frame next to a key), sparse 3.28. In the one-frame release strip between the last held and the first free frame the bake fades out linearly while Live ends at once: up to 15.3 mm on the biped steps hand (whole frames identical).
**Scrub order** (forward, random, backwards, every whole and quarter frame of the contacts): **0.000 mm difference** on tentacle, steps, blind plain, blind Rigify; 0.031-0.036 mm on the sparse scene (limit asked 0.1).
**Cost, quiet machine** (`frame_set` over the whole animation twice; per frame = all frames incl. those without a contact; "per solved frame" = frames with a contact to solve):

| scene | live off | Live on, mean (max) per frame | per solved frame | fps over the animation | baked playback |
|---|---|---|---|---|---|
| tentacle wall | 0.09 ms | 5.3 (16.3) ms | 14.2 ms (44 of 120 frames) | 188 | 0.12 ms |
| biped steps | 0.13 | 13.9 (36.2) | 26.0 (34 of 64) | 72 | 0.21 |
| blind plain | 0.12 | 7.5 (22.3) | 19.6 (30 of 80) | 134 | 0.20 |
| blind Rigify | 0.72 | 9.8 (82.9) | 45.4 (16 of 80) | 102 | 0.77 |
| sparse plain | 0.05 | 14.1 (71.9) | 37.6 (18 of 48) | 71 | 0.08 |

Honest reading: a frame with a contact costs 14-45 ms in Python, so a frame inside a contact plays at about 70 fps (tentacle), 38 fps (biped steps), 22 fps (Rigify) before drawing and before a real viewport; scenes with many contacts or heavier rigs will not play in real time. The bake costs 0.4-4.2 s for these scenes (2-14 slices) and then plays at 0.1-0.8 ms per frame. A Rigify contact also costs about 5 mm more pose difference than the others (above).
**State transitions** (biped steps and tentacle, 18 checks each): live -> bake (13 / 7 slices, 3.9 / 1.5 s) -> baked (layer on, live idle: 0 solves) -> a key moved -> handler flags it -> out of date, layer muted, Live runs again -> display equals live-only display (0.0 mm) -> bake again -> up to date -> Remove bake. Leave / cancel / NLA / undo / save: 14 checks each on steps, tentacle and sparse.

**Not met / limits.** Not tried in a window: real playback, the modal bake operator, real Esc, `wm.progress_*` on screen, the depsgraph handler's timing for keys moved in the Dope Sheet, frame_set inside the frame handler when plants must be re-read (guarded against recursion, Blender may still warn). Esc works only for the button's bake. Live is 14-45 ms per contact frame, not real time on heavy rigs. Keying in normal mode with an up-to-date bake: Blender's own remap stores the key relative to the layer; on the two prepared scenes keying the held chain as shown changed no frame by more than 1.1 mm (tentacle 1.12 at frame 21, steps 0.82 at frame 18) and the hold stayed (0.005 mm); with large layer offsets it could be more (not measured). Partial-chain keying creep (above). The solver is not exactly idempotent (0.1-0.6 mm after one key as shown).

## Item 4 - all four DONE

**(a) Flip guard.** `Drag._flip_guard` (rate limit from `review\kit\scripts\flip.py`): a mouse step that moves any joint more than max(60 mm, 12 x the mouse step) is shown as a 40 mm move. Chest skin pulled back 120 mm, hips pinned, 27 cases (offset 0 / 30 / 60 mm x 9 angles): jumps over 100 mm **16 of 27 -> 0 of 27** (plain, largest 337 -> 59 mm) and **16 -> 0** (Rigify, largest 452 -> 58 mm); the guard fired 304 / 342 times; cost: median end miss of the grab point 10 -> 43 mm (plain), 81 -> 86 mm (Rigify). Same-target ticks (settle) are not limited. `PUPPET_FLIP_GUARD=0` switches it off for tests. `t4a_flip.py`.
**(b) Override note.** A pin switched on with Auto key and later key poses and no end says: "Note: no end yet: it holds your 6 later key poses too (to frame 32). Press again where it lets go"; no note on the off press or when no later key exists (3 of 3, `t4b_note.py`).
**(c) Ctrl / Alt on joint dots.** Done: a press on a dot with Ctrl (rotate) or Alt (twist) starts the surface drag of the section that starts at that joint, touched at the middle of its bone (a turn about the pivot itself has no lever); end joints and lower-spine joints stay a joint drag (as on the skin). Plain biped, Rigify, tentacle: 12 of 12 checks each (plain press still a joint drag; ctrl / alt start a drag that moves a joint or turns a bone: tentacle Ctrl 5.7-23 deg, Alt 9.4-9.7 deg). `t4c_ctrlalt.py`.
**(d) Rigify IK pole.** Cause confirmed: the tool restored only the controls of the plan of the frame it solved, so a frame in the other IK/FK state left its IK controls where it had written them. Fixed (all controls of every limb mode are given back: Live, bake, `key_seen_pose`). Test (Rigify leg keyed FK 1-9, IK from 10, contact across the change, pole and IK target without f-curve): before the fix `foot_ik.R`, `toe_ik.R`, `thigh_ik_target.R` changed by 0.003 / 0.0001 / 0.006 after scrubbing; after the fix 0 changed channels after scrubbing, bake and Remove bake (6 of 6). I could not reproduce the review's 47-149 m; my scene gives mm.

## Regression `tests_headless.py` (both rigs, as before)

Compared with `v6_0_window\tests\out\rv60_final_plain` and `_rigify` (`tests\out\p61_final_*\CMP_vs_v60.txt`): **0 boolean or string leaves differ on both rigs** (1155 / 1204 leaves). Rigify: 3 leaves of one flick series are missing (one tick shorter). Numbers differing: 213 (plain) / 253 (Rigify), of which the non-timing sections (pin vs marker, switches while dragging, carry modes, pins across drags) move by 0.001-0.05 mm; the wall-clock sections (11 flick tick by tick, 12, 16 release cap, 17 fades, 19) move by tens of mm or ticks. The same two kinds of difference appear when the **v6.0 code itself** is run again (`tests\out\v60_rerun_rigify`: two `pending_at_end` booleans flipped, the same series one tick shorter), and with the flip guard switched off (`p61_final_*_noguard`): they are run-to-run timing of the budgeted solver, not changes by v6.1.

## Scenes and launchers

`scenes\tentacle_wall.blend`, `scenes\biped_steps.blend` (and `tentacle_wall_plain_blender.blend`) were made again with the v6.1 code (`tests\p61\mkscenes61.py`): keys and contact keys only, **no layer** (state "Live"). Launch JSON texts rewritten. Headless smoke of both launch files (`tests\run_launch.sh`): prepare, joint drag, undo and the pin steps run without error. `launch_user_window.ps1 -DryRun` prints the command for both launch files, `-Rig plain` and `-Rig rigify` and writes nothing.

## To watch in the hands-on (only a real window shows these)

1. Skin drag: press on skin anywhere, also next to a dot; double-click (the first click is a zero-move drag); right-click on skin and on a dot; Auto key on, pose, release.
2. The pie: slot positions, text length, "pressed" look, the smaller Clear all, the joint it acts on after you move the mouse to another joint, entries on a joint with a contact.
3. Playback: fps with Live in a real viewport (drawing adds to the 14-45 ms), Rigify especially; a Dope Sheet key move shows the new hold only after the 0.2 s tick or a frame change.
4. Bake: the progress bar in the sidebar and in the status bar, Esc, the window answering between slices, "Bake when leaving puppet mode" when you switch tool or mode.
5. State line wording and warning icons; whether "Not baked" is understood as "export needs the bake".
6. Keying a held chain in normal mode (one bone vs the whole pose), also with an up-to-date bake.
7. Undo / redo of pie entries, of a bake, of Remove bake in the real undo system (headless `ed.undo` worked).
8. Keys shadowed by the tool: LMB double-click, Ctrl+LMB, Alt+LMB, RMB, P, O, L, J, U, X, C.
9. A saved file opened in plain Blender after a bake (exporters that ignore NLA still show raw keys).
10. The chest flip guard feels like a fast turn, not a lag (end miss rose from 10 to 43 mm in the test).

## Launch commands

```
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_tentacle_wall.json
<work>/window/v6_1\launch_user_window.ps1 -Launch <work>/window/v6_1\scenes\launch_biped_steps.json
<work>/window/v6_1\launch_user_window.ps1 -Rig plain
<work>/window/v6_1\launch_user_window.ps1 -Rig rigify
```
Add `-DryRun` to only print the command.
