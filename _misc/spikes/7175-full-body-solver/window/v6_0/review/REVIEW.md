# Review of window v6.0 ("animation round") on kit v6.1

Independent review, headless only (`bforartists.exe -b --factory-startup -t 1`, copies of every rig and scene, nothing outside `review\` written, no GPU). All numbers are my own measurements with my own scripts (`review\scripts`, raw output `review\out`). Two separate test runs ran the kit battery (`review\kit\KIT_RESULTS.md`) and the regression runs (`review\reg\REG_RESULTS.md`); I checked their key claims against my own runs.

## Verdict in short

**Not ready as delivered.** The default "Layer" method breaks the central promise: your keys are stored "minus the layer" (Blender's NLA keyframe remapping) and the layer keeps acting after a contact ends. On the prepared biped steps scene the shown animation differs from your own keys by **328-332 mm on every frame from 22 to 32, where no contact is**, and removing the contacts moves your key poses by **up to 332 mm**. On a rig that already has an NLA track, making the first contact moves the whole existing animation by **398 mm (plain) / 204 mm (Rigify, deform bones)**. A first pin on a foot of an existing animation freezes the window for **25-39 s** on the plain biped. The click badges cannot be clicked (0-1 of 5).

**Ready with warnings after the review patch** (`review\code_patch`, 4 files, every line marked `# RV60 (finding N)`, diffs `review\code_patch\*.diff`) **and the two scenes made again with it** (`review\work\tentacle_wall_rv.blend`, `review\work\biped_steps_rv.blend`). With the patch: layer effect outside contacts <= 1.2 mm, key poses after removing every contact 0.0-0.8 mm (scenes and 5 of 6 blind cases), repeat write-down 0 values, playback without the add-on 0.0 mm (both scenes made again), retime in normal mode keeps every key pose (0.0 mm, was 28 mm), the window answers 0.64-0.93 s after a pose or switch (rest finished by a timer), badges 5 of 5.

> **Correction (2026-12-10, added when this review was published; not part of the reviewer's text).** "5 of 6 blind cases" above is wrong: it is 4 of 6. The review's own tables (`out\blind\` as delivered, `out\final_blind\` with the patch; `out\blind_patch\` gives the same patched numbers) give the largest change of a key pose after removing every contact, as delivered / with the patch: row 81.5 / 0.3 mm, first 205.1 / 0.4 mm, root 0.6 / 0.0 mm, rot 0.5 / 0.8 mm, **overlap 103.7 / 87.7 mm (frame 17)**, **unpin 192.0 / 243.4 mm (frame 50)**. In the two large cases the removal changed none of the animator's own keys (only the contact keys went: `removal.non_contact_rows` is empty), and the number equals what the layer added on that frame (`layer_effect_at_key_frames_mm`): it is the hold the contact gave, measured against a pose the contact itself held. *Overlap, frame 17:* the left foot was posed there while the right-foot contact (8-22) held; the puppet keyed only what that drag changed, so the rest of the body on 17 is in-between, and the later hips pose on 19 moved the shown pose on 17 by 44.8 mm. This is the "sparse keying" note of finding 1 (Rigify: 84.0 mm with the patch, 11.6 mm as delivered on that frame). *Unpin, frame 50:* the case ends with the second contact from frame 42 (finding 8, patched), which has no off key, so it holds the posed foot to the last key and overrides the key pose on 50 that was set before it (finding 16, by design); removing it gives that key pose back. Neither is a write-down fault, but "removing the contacts gives back exactly what you saw" holds only on frames where the puppet keyed the whole pose and no open contact overrides a later key. The figure "blind row / first / root / rot 0.3 / 0.4 / 0.0 / 0.8 mm" in finding 1 is right; the unpin case has no figure there.

| scene / rig | as delivered | with the patch |
|---|---|---|
| tentacle wall (prepared) | ready with warnings (the delivered file is fine here: 0.0-0.1 mm after removal) | ready with warnings |
| biped steps (prepared) | **not ready** (330 mm layer tail, keys stored minus the layer) | ready with warnings (use `work\biped_steps_rv.blend`) |
| plain biped | **not ready** (21-83 mm layer outside contacts, 25-39 s freezes, 118 mm yank on the off-key frame) | ready with warnings (open contacts: answer 0.7 s, then 30-50 s of background slices) |
| Rigify | **not ready** (19 mm outside contacts; a switch keyed all 27 controls; an un-keyed IK pole moved 47-149 m) | ready with warnings (pole still moved: see finding 13) |
| variety rigs (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube) | ready with warnings (holds 0.001-5.6 mm, no errors) | same, plus loose notes shown |

| feature | verdict |
|---|---|
| Layer method (default) | not ready as delivered; ready with warnings with the patch |
| "IK when possible", "In-between keys" | **hide behind an "experimental" fold** (finding 15) |
| Rebuild "after puppet actions and on entering" (default) | ready with warnings (normal-mode edits show a stale hold until you come back: 18-372 mm) |
| Rebuild "also after edits in normal mode" | ready with warnings only with the patch (findings 9, 10); keep it off by default |
| Pin on/off keys, contact matrix | ready with the patch (findings 5, 8) |
| Re-entry (times from keys, places re-read, markers) | ready (markers 0.0-0.45 mm; scrubbing costs 0.4-1.1 ms per frame change, the same frame shows the same pins in either scrub direction) |
| Mouse first: double-click, right-click menu | ready with warnings (see "to watch") |
| Click badges | not ready as delivered (0-1 of 5 reachable); ready with the patch (5 of 5) |
| Undo | ready with warnings (data exact after 44 undo/redo checks; the timer case needs the patch) |
| Kit v6.1 under the window | ready with warnings (bit-identical to v6 + patch; the back-pull flip) |
| Merge contacts into my keys | hide (the builder measured a fall back to 2346 dense keys) |

## Findings, most severe first

### 1. Must fix. Layer: your keys are stored "minus the layer", and the layer acts after the contact ends (patched)
Two faults together.
* **Keys through the NLA remap.** Every key the puppet writes (`puppet_window.py:264` after a drag, `puppet_v60.py:387` the switch keys) goes through Blender's keyframe remapping: with the layer under a Combine action, Blender stores "the pose you see minus the layer offset on that frame". Your action then does not contain your poses. Normal-mode keys are remapped the same way by Blender itself.
* **The layer does not return to neutral.** `puppet_v60_layer.py:238` sets the neutral end keys with `setdefault`; when the off-key frame is one of your key frames it is "protected" (`:159`) and keeps its offset, and the f-curve's constant extrapolation carries that offset to the end of the strip.
* Measured on the delivered biped steps scene (`out\tail\tail_steps.json`): 52 of 99 layer curves end off neutral; shown pose vs your own keys **328-332 mm on frames 22-32** (no contact there). Remove every contact (`out\promise\promise_steps.json`): your key poses move **122-332 mm** from what you saw (frames 8-32). Blind scenes on the plain biped (`out\blind\`): layer effect outside contacts 20.6 / 33 / 82.9 mm (overlap / unpin / two contacts in a row); key poses after removal up to 205 mm. Rigify overlap: 19.3 mm outside contacts, 19.3 mm after removal (`out\rigify_blind\`).
* The builder's "13.6 mm after a retime" is this: the moved keys were stored relative to the old layer. Measured on biped steps, keys of frames 1-11 moved +6 in normal mode, then re-entry: **28.3 mm** key-pose change as delivered, **0.0 mm** with the patch (`out\edit_orig`, `out\final_edit\edit_steps_retime6b_ENTER.json`). On the tentacle the same retime gives 0.04 mm in both.
* **The rule that prevents it** (patched): (a) the puppet keys your pose as it is (the layer track is muted while keying, so Blender has nothing to remap against: `puppet_v60_layer.raw_keying`); (b) the acted frame keeps exactly the pose you saw at the release / switch (`core.seen_snap`); (c) any other key frame keeps your own keys if they hold the contact, else the pose as shown, else it is solved (contact wins); (d) the layer is neutral one frame before and on the first free frame, always.
* With the patch: biped steps (scene made again) key poses after removal 0.0-0.5 mm, layer outside contacts <= 0.7 mm, 0 layer curves off neutral; tentacle 0.0-0.1 mm; blind row / first / root / rot 0.3 / 0.4 / 0.0 / 0.8 mm; Rigify 0.0 mm (except frame 17, below). Repeat write-down 0 values everywhere. `pictures\rv60_1_layer_outside_contacts.png`, `rv60_2_keyposes_after_removal.png`.
* Left: on a frame where the puppet keyed only some controls (the kit keys only what the drag changed), a later pose elsewhere changes the interpolated ones; inside a contact the hold then solves that frame again. After removal such a frame differs from what you saw: 84-88 mm on frame 17 of the overlap case (plain and Rigify). Not a write-down fault; it is sparse keying.
* **The delivered scene files carry remapped keys.** With the patched code use the files made again: `review\work\*_rv.blend` (`scripts\mkscenes.py`, the builder's recipes).

### 2. Must fix. Making the first contact changes an existing animation when the rig already has NLA tracks (patched)
**The answer to the question "does the first contact change an existing animation":**
* **No NLA tracks: no.** Replace -> Combine with the empty layer strip, every bone matrix and custom property over frames 1-24 in quarter steps: deform bones <= 0.006 mm / 0.001 deg; custom properties 0.0 (plain: three properties with UI defaults other than their values, keyed; Rigify: every keyed IK/FK switch and pole property); scale keys 0.0; removing restores everything to 0.0 (`out\f2\f2_*_replace_scale.json`). Combine normalises quaternion property values; the matrices are equal.
* **With an NLA track under your action: yes, badly.** An "Animator base" track (root location, a spine bone, scale): the flip alone moves the animation **397.9 mm / 10.8 deg (plain)** and **203.6 mm (Rigify deform bones)** on frames with no contact (`f2_plain_replace_nla.json`, `f2_rigify_replace_nla.json`). Cause: `puppet_v60_layer.py:66` sets the active action to Combine (it now adds on top of the track instead of replacing it), and the Replace layer strip spans the whole scene. It goes back when the last contact is removed.
* Pushed-down or switched action, tweak mode: the next pose read no contacts, deleted the layer and the hold (`out\nla2_orig\nla2_pushdown.json`, `switch`, `tweak`).
* Patch: `LAY.blocked` / `LAY.foreign`: with other unmuted NLA tracks the contact is kept but not held and the status says why (blend type stays Replace, nothing else changes: `out\f2_patch\f2_plain_replace_nla.json`, matrices 0.0 mm apart from the switch keys); pushed-down / switched action / tweak mode: nothing is written, the layer stays, the status says why (`out\nla2_patch\`).

### 3. Must fix for the hands-on. Speed: the window freezes 1-39 s after each puppet action (patched as a prototype)
* Delivered: a pose near contacts on biped steps 3.7-3.9 s (also a pose on frame 27 outside every contact: the dirty signature pulls all three overlapping contacts in), tentacle 1.2-1.3 s, Rigify 1.4-8.8 s, **a first pin on a foot of an existing animation 25-39 s** (plain biped; the open contact runs to the last key and every frame is solved). The drag operator is BLOCKING: the window does not answer meanwhile.
* Profile (`out\prof\`): open contact 62 solves x **560 ms** (the pin is far from your raw pose: the kit's settle / polish loop runs 988 polish calls, 28 of 35 s); near poses 29.5 ms per solve. Frame evaluation, hashing and key writing are small.
* Why the builder's partial rebuild was wrong (12.9 mm, frames 16-21): `puppet_v60_layer.py:211-216` clears only half a frame around each re-solved frame and writes rows only from the re-solved frames, so the half-frame keys of the neighbours vanish and nothing rewrites them (from the code; I did not re-run his variant).
* Sound way, prototyped and measured (`LAY.FAST`, `LAY.BUDGET_S`, `V60._rv_continue`): the solve of a frame depends only on its inputs (your pose there, pins, locks, protection), so a per-frame cache keyed by the input hash is exact; frames are solved nearest to the acted frame first; after 0.5 s the window gets control back and a timer finishes the rest in 0.15 s slices (never during a drag, playback or a modal operator); the whole group is rewritten from complete per-frame data (no partial clearing). Final result vs a full rebuild from scratch: **0.0 mm tentacle, 0.045 mm biped steps, 0.15 mm open contact** (`out\final_speed\`, `out\speed\`).
* Seconds until the window answers after one pose: tentacle 0.67-0.69 s (rest 0.7-0.9 s in 3-4 slices), biped steps 0.75-0.9 s (rest 2.4-4.3 s, slices <= 0.42 s), open contact 0.64-0.93 s (rest 31-48 s, slices up to 1.2-1.6 s because one far solve takes that long). The hold near the playhead right after the answer: tentacle <= 0.93 mm, biped steps 0.4-26 mm (quarter frames come last), open contact 0.14-10.7 mm. Without the budget, the cache alone: biped steps 1.4-1.9 s per pose (was 3.7). `pictures\rv60_3_writedown_seconds.png`.
* Under 1 s to see the result near the playhead: met for the answer; the full hold takes seconds more. Not done: probing half frames near the playhead first, a warm start (would make the solve history-dependent), cheaper far solves (cap the polish rounds in `B.solve_at`).

### 4. Must fix. Rigify: a switch keyed all 27 controls (patched, then superseded by finding 7)
`puppet_v60.py:381`: `IKM.chain_bones` walks armature bones (ORG / DEF on Rigify), none is a control, so `or list(ctx.controls)` keyed every control of the body at both switch frames (27 bones, `out\f2\f2_rigify_*.json`). Patch: `chain_controls` derives the chain's controls from the puppet skeleton and the plan.

### 5. Must fix. "Off" in the middle of a contact deleted a later contact's end (patched)
`puppet_v60.py:364` removes the old off key always. Tentacle scene, P on the tip at 3 then at 12: keys {3:1, 15:1, 40:0} -> the scene's own contact 15-40 lost its end and held to frame 55, silently (`out\matrix_orig\matrix_tent.json`; the regression run found it first). Patch: the off key stays when an on key lies between; result [3,12) and [15,40) (`out\final_matrix\matrix_tent.json`).

### 6. Must fix. A hold that fails is not reported after a write-down (patched)
`puppet_v60_build.py:345` clears the loose notes of the contacts just built and nothing sets them. Tentacle, contact 3-12 against the scene's own poses: 57-88 mm off, no note. Patch: after every write-down "loose by N mm" is set from the whole frames (tentacle: "loose by 76 mm"; biped steps: 109 / 108 mm after a root move).

### 7. Must fix. The switch keyed only the joint's chain: the start frame drifted (patched)
With only the chain keyed on the switch frame, the body above it stays interpolated: a later pose elsewhere moves the foot on the contact's first frame, the cached place and the animation disagree, the start frame is solved again (pops into the contact 31-74 mm, blind row / overlap / unpin), and re-entry reads a different place. Patch: the switch keys the whole pose you see (the chain as held, the rest as shown). Pops into contacts with the patch 0.0-4.1 mm (`out\final_blind\`). Cost: one full key column per switch (plain overlap: 1380 Extreme keys).

### 8. Must fix. "Unpin here, pose, P again on the off-key frame" pulled the joint back (patched)
The exact case: contact 34-42, at 42 press P, pose the foot. Delivered: the off key turns into an on key, the contact runs from 34 to the end: the foot is **118-131 mm** from its plant at 42, every later frame is pulled back to the old place, and a repeat write-down moves the pose by **218-231 mm** (`out\matrix_orig\matrix_42p.json`, `out\blind\blind_plain_unpin.json`). What an animator expects after "unpin here" is a new contact from here. Patch: an on key with another value (1 -> 2 -> 1) on the off-key frame starts a new contact there: [34,42) and [42, ...), holds 0.22 / 0.23 mm, repeat 0.001 mm, deleting either keeps the other (`out\final_matrix\matrix_42p.json`). The other presses: before (30): [30,42); first frame (34): removed; middle (38): [34,38); last held (41): [34,41); after (45): second contact; all repeat 0.0 mm, scrub 0.0 mm.

### 9. Should fix. "Also after edits": the timer used the old place, entry then said "loose by 97 mm" (patched)
`puppet_v60.py:542` rebuilt with the cached plant; entry re-reads it (`reenter`). Biped steps, spine rotated and keyed in normal mode: the timer held the hand at the old place, entry reported "loose by 97 mm" and moved the marker 97 mm. Patch: the timer re-reads the places first (marker 0.018 mm, no loose note).

### 10. Should fix. Undo does not take back what the timer wrote (patched)
Blender keeps an action that did not change between two undo steps; the layer the timer wrote after the last undo push survives Ctrl+Z. Measured: rotate + key in normal mode, timer rebuild, Ctrl+Z: your keys are back, the layer stays (1162-2627 values), the shown pose is **79-116 mm** off what it was, and the signature (undone with the object) says "clean", so entry did not repair it (delivered: hold 79-100 mm, "loose"). Patch: after an undo following timer writes every contact is rebuilt at the next chance (entry: holds 0.22-0.25 mm, `out\final_edit\edit_*_undo_ALWAYS.json`).

### 11. Must fix. Click badges cannot be reached (patched)
`in_grace` (`puppet_window.py:1390`) is never called. Replay of the hover rule on a camera stand-in (orthographic, character 700 px, front and 28 deg, `scripts\badge.py`): with the mouse on a badge the hover moves to the skin section or another joint and the row disappears. Clickable badges of 5: plain biped hands 0, feet 0-1, head 0-1 at UI scale 1; **0 everywhere at 1.5**; tentacle tip / t09 / t06 1 / 1 / 0 at scale 1, 0 at 1.5. Patch: the hover stays on the joint while the mouse is in its grace zone: 5 of 5 everywhere (`out\final_badge\`, `pictures\rv60_4_badges.png`). The builder's tentacle test is redone here.

### 12. Should fix. `_playing()` reads `bpy.context.screen` (patched, not provable headless)
From an app timer the screen can be None; then "not playing" is answered and the "also after edits" timer could rebuild during playback. Patch: any window's screen.

### 13. Should fix. Rigify: an un-keyed IK pole moved 47-149 m by a contact switch (not patched)
Rigify with keyed IK/FK switches (`out\f2\f2_rigify_*`): the static (un-keyed) value of `thigh_ik_target.R` changes by 47-149 m (`static_channels_changed_by_tool`); deform bones differ only 0.07-0.17 mm because that leg is in FK there, but the knee will flip as soon as that leg is switched to IK on a frame. Likely cause: `B.solve_at` restores only the controls of the plan at the acted frame (`puppet_v60_build.py:35, 66, 93`); a frame with another IK/FK state writes other controls. Fix: snapshot / restore every control of every limb mode.

### 14. Should fix. Holds that cannot be met are common when contacts are added to an existing animation
Tentacle, contact 3-12 against the scene's poses: 57-88 mm (the solve starts from your pose and the far pin is approached slowly); biped steps after a 108 mm root move in normal mode: 100-108 mm; axis-angle bones in the chain are skipped by the layer (`puppet_v60_layer.py:221`): 20-77 mm (`out\nla2_*\nla2_axisangle.json`); a bone with locked rotation is turned 0.14-2.55 deg by the layer (NLA ignores locks). With the patch these show as "loose by N mm".

### 15. Should fix. "IK when possible" and "In-between keys" are not safe for the hands-on
Plain biped, two scenes each (`out\blind_methods\`). IK: fast (0.07-0.3 s), holds 0.001-3.9 mm, but a repeat write-down changes 26 values (2.4 mm), 6-22 generated keys and holder objects in your rig, removal leaves 6 changed rows and key poses 22-89 mm off. In-between keys: 1.4-33 s, holds up to 42.8 mm, 212-1520 generated keys in your action, a repeat changes **454-716 values (83.5 mm)**, and with NLA tracks it adjusted your keys (456 mm after removal). Hide both behind an "experimental" fold.

### 16. Warning. An open contact overrides every later key pose
P on without an off key holds to the last key of the rig: your later key poses are overridden (198 mm at frame 40 in the blind "first" case), silently. By design, but say it in the status line when a contact is switched on with later keys.

### 17. Warning. Removing contacts leaves the switch keys
By the decision "what you see is what is keyed" each switch keys the pose seen on its frame (patched: the whole pose). Removing the contact removes only the contact keys; the switch keys stay (biped steps: 190 added keys vs the file). Acceptable by that decision; offer "remove its switch keys too" later. With the patch they hold your seen pose exactly (0.0-0.5 mm).

### 18. Warning. Normal-mode edits leave a stale hold until you come back (by design)
Default setting: rotate + key inside a contact 79-97 mm, retime 18-108 mm, scale x1.5 93-372 mm, delete a key 69-291 mm, interpolation change 20-43 mm; entry repairs to <= 0.8 mm in 0.9-3.5 s; your action is never touched (0 values in every case, `out\edit_*`). "Also after edits" repairs in 1.1-3.3 s while you stay in normal mode (blocking the main thread meanwhile).

## Speed result (item 4)
See finding 3. Profile: open contact 560 ms per solved frame (polish loop on far pins), near poses 30 ms; biped steps write-down after one pose 3.7 s delivered, 1.4-1.9 s with the cache, 0.75-0.9 s until the window answers with the budget (0.5 s), rest 2.4-4.3 s in slices; tentacle 1.3 s -> 0.67 s (+0.7-0.9 s); open contact 25-39 s -> 0.64-0.93 s (+31-48 s in slices up to 1.6 s). Final pose equal to a full rebuild within 0.15 mm. Repeat write-down 0 values.

## Kit v6.1 (item 6, `review\kit\KIT_RESULTS.md`)
* T01-T17 deterministic battery (84 drags per rig): **v6.1 is bit-identical to v6 + patch** on plain, Rigify, Mixamo, CloudRig (every task json, raw frame arrays and captures). My re-runs of v5.3 and the patch reproduce the earlier review to the last digit. In-reach pops (all) v5.3 / v6.1: plain 94 (105) / 96 (105); Rigify 57 (83) / 70 (94); Mixamo 59 (79) / 62 (83); CloudRig 53 (82) / 53 (84). Worst in-reach pop 288 / 288, 61 / 70, 70 / 78, 62 / 74 mm; pin slip 2.63 / 2.63, 3.28 / 3.07, 1.91 / 1.91, 4.71 / 4.83 mm; unfollowed 0 / 0, 6 / 0, 0 / 0, 17 / 15.
* Chest skin pulled straight sideways 150 mm, hips pinned: twist 50 deg, lean 3.6-4.0 deg (plain 7.7), largest sample 31.5 mm, the grab point stays **61-62 mm behind the mouse** (plain 3.3). 50 / 100 mm: 8 / 31 mm behind.
* Hips dragged 100 mm with the chest pinned: 87.7 mm, slip 0.18 mm, largest sample 4.6 mm, all four rigs.
* Chest pulled 100 mm, hips pinned: head travel 2.9-3.8x the chest travel at `CHEST_HOLD_W` 0. The env switch works (`PUPPET_TUNING=1`). Head travel / counter bend / largest sample (Rigify): 0.001: 2.9x / 25 % / 13.7 mm; 0.003: 2.2x / 50 % / 10.7; **0.01: 1.6x / 77 % / 7.5**; 0.03: 1.2x / 91 % / 5.9; 300: 1.0x / 100 % / 4.8; 0.1-1 give a bump in the largest sample. Both goals at once (head with the chest and no counter bend) are impossible. The battery has no chest-with-hips-pinned drag, so pops for this dial are not measured.
* The flip pulling back through the spine axis is easy to hit: with hips pinned, a jump > 100 mm in 15-19 of 24 drags at every angle from +-2 to +-30 deg off straight back (5 of 24 at exactly 0), some up to +-60 deg; never with a 50 mm pull; press 60 mm off the axis + 100-150 mm pull flips almost always. Largest jump 944 mm (Mixamo), 1494 mm (plain, nothing pinned). It is a discontinuity of the solution (10 sub-steps of 0.5 mm still jump 292 mm median). A window guard (limit the shown move to 40 mm per sample when a sample moves a joint more than max(60 mm, 12x the mouse step)) removes every jump > 100 mm (270 of 270) and turns it into a fast spin over ~18 samples; it also fires on 88 of 258 drags without a full flip. Release never jumps. Prototype in `kit\scripts\flip.py`; not in the patch.

## Regression (item 10)
* `tests_headless.py` delivered vs the builder's run, and patched vs delivered, plain and Rigify: no traceback, no boolean or string result differs; only the timing sections move (3b cancel while pending, 11 flick, 14 erratic, 10 detail flick), as between two runs of the same code (`review\reg\out\hl_*`, `hlp_*`, `hlf_*`).
* Six variety launch files + the two scenes (prepare, joint drag, skin drag by a ray, one Layer contact made and removed; `review\reg\REG_RESULTS.md`, patched `review\reg_patch\`): no error; prepare 0.01-0.08 s; every skin ray hit and dragged; holds 0.001-0.64 mm (ARP, Mixamo, CloudRig, Rig Creator), quadruped 0.33 / 5.5 mm quarter frames, tube 4.8 mm (out of reach, now reported); toggles 0.5-4.3 s; track and layer action gone and blend type restored after removal; no orphan action after save + reload.
* Launcher `-DryRun`: all ten commands print the command and write nothing; every blend and map exists.
* Undo / redo (item 9): headless `bpy.ops.ed.undo_push` / `ed.undo` / `ed.redo` work. Random sessions with Layer contacts, puppet drags, P switches, normal-mode keys, list delete, Rebuild all, the "also after edits" timer: **44 undo / redo landings (18 delivered, 26 patched, 8 of them with the write-down's background slices running between actions): your action, the layer action, NLA track / mute / blend type, the contacts and the pose exact every time** (`out\undo\`). The only differences are the in-memory pin set, which the window derives again from the contact keys at its next 0.2 s tick (my snapshot was taken before that tick). The timer case is finding 10.

## Recommendations
* **Default method: Layer**, with the patch. It is the only one that leaves your action as you keyed it and plays anywhere (0.0 mm without the add-on).
* **Rebuild setting default: "after puppet actions and on entering the tool".** "Also after edits" only with the patch (9, 10), and say that it blocks while it works.
* **Budget: 0.5 s** (patch default; `PUPPET_RV_BUDGET=0` before the launcher gives the exact, blocking write-down).
* **CHEST_HOLD_W: 0.01** (head 1.4-1.65x the chest travel, 77 % counter bend, smoother samples); 0.003 if the bow should stay more visible.
* **Hide for the hands-on:** "IK when possible", "In-between keys", "Merge contacts into my keys", the live-evaluation experiment (already hidden).
* **Hand over the scenes made with the patch** (`review\work\*_rv.blend`), not the delivered ones.

## To watch in the hands-on (only a real window shows these)
1. After every release with Auto key the window is busy (patch: 0.67-0.9 s, then a timer works in 0.15-1.6 s slices; delivered: 1-39 s frozen). No progress shown.
2. Double-click = first click is a zero-move drag (keys nothing: the kit's key filter), second press arrives as DOUBLE_CLICK. If Blender is busy longer than the double-click time after the first click, the second press becomes a new drag.
3. Right-click menu "End contact here" / "Remove contact" call the pin toggle: with Auto key off they switch a timeless pin instead; "Remove contact" appears twice on the first frame of a contact.
4. Ctrl / Alt change only skin drags; on a joint dot they do nothing although the hint says "Ctrl-drag: rotate".
5. Keys the tool shadows while it is active: LMB double-click, Ctrl+LMB, Alt+LMB (emulate 3-button orbit), RMB (passes through on empty space), P, O (proportional editing), L (select linked), J, U, X (delete), C (circle select).
6. Hover casts a mesh ray at every mouse move with "Drag by surface" on (heavy meshes).
7. With the badge grace zone (patch) a joint lying under the row of another joint cannot be hovered until the mouse leaves the row.
8. The flip pulling the chest back through the spine axis (744-1494 mm in one sample).
9. Blender's own keyframing in normal mode inside a contact still goes through the layer remap (only the puppet's own keys are fixed); such a key shows a different pose after the next rebuild if your edit breaks the contact.
10. The status line is the only place where "Contacts are not held: NLA tracks ..." or "nothing written: tweak mode" appears.

## Not tested
A real window (events, drawing, GPU, UI scale on screen, real double-click timing, real modal transforms with the timer); export; library overrides and linked rigs; a second armature with contacts of its own (only "a second armature is untouched": 0 changes); multi-slot animator actions (the tool reads every channelbag of the action: a second slot's curves would be read as this rig's); quaternion sign consistency was not checked beyond the layer's w >= 0 rule; Rigify FK-start / IK-start M1 builds; the "also after edits" timer during real playback (finding 12 patch not provable headless); the slice timer interleaved with real user actions; the hands-on scenes on ARP / Rig Creator; the builder's partial rebuild was not re-run (cause from the code).

## Patches to apply before hand-over
`review\code_patch\puppet_v60.py`, `puppet_v60_layer.py`, `puppet_v60_build.py`, `puppet_window.py` (diffs `*.diff` next to them; all other files identical to `code\`). Findings 1-12 (13-15 not patched). Proof: `out\final_*`, `out\f2_patch`, `out\nla2_patch`, `out\final_edit`, `review\reg_patch`, `tests_headless.py` on the patched copy (`review\reg\out\hlf_*`). Then hand over `review\work\tentacle_wall_rv.blend` and `review\work\biped_steps_rv.blend` in place of the scene files (the launch files need `"blend"` pointing at them).

## Files
Scripts `review\scripts` (`rv.py` harness; `f2_combine.py`, `promise.py`, `tail.py`, `blind.py`, `matrix.py`, `edit.py`, `nla2.py`, `undo.py`, `prof.py`, `speed.py`, `badge.py`, `scrub.py`, `mkscenes.py`, `rigrun.py`, `plots.py`, runners `run.sh`, `final*.sh`), raw output `review\out` (`*_orig` / `*_patch` / `final_*`), pictures `review\pictures`, kit `review\kit`, regression `review\reg`, `review\reg_patch`.

## Launch commands for the animator (after the patch is copied into `v6_0_window\code\` and the two scene files are put in place)
The launcher runs the code in `v6_0_window\code`, so the four patched files must be copied there first (the builder's step; this review does not write outside `review\`). Then copy `review\work\tentacle_wall_rv.blend` over `scenes\tentacle_wall.blend` and `review\work\biped_steps_rv.blend` over `scenes\biped_steps.blend` (or use the `-Blend` form below):
```
<work>/window/v6_0\launch_user_window.ps1 -Launch <work>/window/v6_0\scenes\launch_tentacle_wall.json
<work>/window/v6_0\launch_user_window.ps1 -Launch <work>/window/v6_0\scenes\launch_biped_steps.json
<work>/window/v6_0\launch_user_window.ps1 -Rig plain
<work>/window/v6_0\launch_user_window.ps1 -Rig rigify
<work>/window/v6_0\launch_user_window.ps1 -Launch <work>/variety\mixamo\launch.json
```
Without replacing the scene files: `launch_user_window.ps1 -Blend <work>/window/v6_0\review\work\biped_steps_rv.blend -Map auto -Armature "PLAIN ARMATURE A" -Label "biped steps (review)"` and `-Blend ...\review\work\tentacle_wall_rv.blend -Map <work>/variety\tube\review\maps\T12__tilt30.json -Armature "PLAIN ARMATURE T12" -Label "tentacle wall (review)"`. Each launch can be checked first with `-DryRun`.
