# Puppet Pose window edition v6.2 ("your edit wins") and its independent review (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the eighth step of the window tool record in [`../README.md`](../README.md). It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)) and follows window v6.1 ([`../v6_1/`](../v6_1/README.md)); it should be read after that one. The builder's fix report is [`FIX_REPORT_V6_2W.md`](FIX_REPORT_V6_2W.md); the independent review is [`review/REVIEW.md`](review/REVIEW.md); the text for a hands-on try is [`TRY_ME.md`](TRY_ME.md). Index of all rounds: [`../../PUPPET_ROUNDS.md`](../../PUPPET_ROUNDS.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: one hands-on try in a real window (2026-12-10, a round trip puppet mode -> normal mode -> puppet mode) reported no fault; everything else below was measured headless** (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the scenes and rigs). Drawing, the pie menu, the sidebar and viewport texts, real playback speed, real modal transforms with Auto key, the real undo system, the real autosave and the mouse feel were tested through the functions the window calls, with stand-ins; apart from that one try they were not checked on screen.

## 1. Overview

Window v6.1 held contacts (a foot on the ground from frame A to frame B) live, but the review of v6.1 found that a key the animator makes in normal mode on a held limb inside a contact springs back to the hold a fifth of a second later (68 mm on the tentacle, 226 mm on the biped thigh). Window v6.2 answers with three items: **the animator's own key wins on its frame** (item 1), **the bake never sits between the animator and the keys** (item 2: it is muted while working and switched on only while the file is written), and **three state gaps are closed** (item 3: F-curve modifiers, a bake that had nothing to write, the pie's "Pin location" inside a contact).

An independent review found the delivered version **not ready**: the builder's rule for item 1 re-solves the rest of the body around the keyed bone, so every normal-mode key on a held limb moved other joints 11 to 429 mm a fifth of a second after the key (5 degree keys included), and three ordinary actions (undo of a puppet pose, a tiny Graph Editor nudge, reopening an autosave or crash file) brought the "my key is ignored" fault back (15 degrees, 131 mm). The review prototyped other rules, chose one ("the key wins and nothing else moves"), and wrote a patch (103 added code lines, each marked, and 19 removed lines). **With the patch it rates the version "ready with warnings"**; items 2 and 3 were ready with warnings or ready as delivered. The code in this folder is the patched state. A hands-on try of the patched version in a real window (a round trip from puppet mode to normal mode and back) reported no fault; the requests that followed go to the next round ([The hands-on try](#the-hands-on-try)).

This is research only: a Python prototype and its record, nothing outside `_misc/spikes/7175-full-body-solver/` is touched.

## 2. For artists

### What changed against v6.1

1. **Your own key wins on its frame, and nothing else moves.** In normal mode (I key, Auto key, Dope Sheet, Graph Editor) rotate or move a bone that is inside a contact and key it. What you see when you let go is what stays: the bone exactly as keyed, every other bone as before. If the key moves the held joint off its contact, the viewport line and the sidebar say so, for example "your key at frame 15 breaks the contact by 217 mm (puppet mode plants it again)". You decide: keep it, or pose that frame in puppet mode to plant the contact again. Your change fades in and out up to the neighbouring keys of that bone (at most 12 frames), so it moves like your own curve. Move the key in time, delete it, undo it, save and reload: the edit follows the key. A pose you make **with the puppet** on that frame makes the frame the puppet's again.
2. **The bake never sits between you and your keys.** While you work, in puppet mode or normal mode, the bake layer is off and the puppet solves live from your raw keys. The bake is switched on only while the file is written (File > Save), so the saved file plays the holds in plain Blender; right after the save it is off again. The state line says whether the file on disk holds an up-to-date bake.
3. **State and pie fixes.** An F-curve modifier added after a bake turns the state to "out of date". A bake that had nothing to write (CloudRig, the tube) says "nothing was needed". "Pin location" on a joint inside a contact with Auto key off now tells you what to do instead of doing nothing.

### What the review of v6.1 asked for, and what the builder did first

The review of v6.1 ("Not ready as delivered") named one thing the animator would hit at once: a normal-mode key on a held limb inside a contact is thrown away. The builder's first answer (rule a) keeps the key but lets the solver re-shape the rest of the body around it. The review measured what that looks like.

### What the review found, in plain words

- **As delivered: not ready.** After a key on a held limb the tool moved the rest of the body a fifth of a second later: a 5 degree thigh key moved 23 joints, the free left hand by 42 mm; 15 degrees 131 mm; 45 degrees 429 mm (biped steps scene; the tentacle moved up to 126 mm). That is the "bones jump" complaint in a new form.
- **The key was ignored again after three ordinary actions** (undo right after a puppet pose on a keyed frame; a Graph Editor nudge of 0.00005; opening an autosave or crash file): the bone showed the hold, 15 degrees and 131 mm off its key.
- **The chosen rule, "the key wins and nothing else moves".** With the patch, 40 edit runs (tentacle, biped thigh, shin, forearm, upper arm, spine, a free arm; 5, 10, 15 and 45 degrees; Auto key and I key) move nothing else: 0.0 mm, the keyed control exact (2e-9 at most), the same pose on every visit, none of the animator's values changed by the tool. The contact gives way by what the key does, and the line says so on 36 of 36 edits of a held limb. Puppet mode plants it again.
- **Also patched:** the 45 degree spikes on quarter frames next to an edit (forearm 45 degrees: 400 against the animator's own 75 mm before; 76 after), a short fade when the neighbouring key is one frame away, "Bake keyframes" in the Graph Editor turning every frame into an edit, a failed save leaving the bake on (a pose 12 to 36 mm wrong until the frame changes), "Save a copy" claiming the file holds the bake, stale "breaks the contact" lines in the sidebar.
- **Bake and save:** File > Save As and Ctrl+S with an up-to-date bake: the layer is on inside the write and off right after, the pose after the save equals the pose before (0.0 mm), no spurious "unsaved changes" prompt. Opened in plain Blender without the add-on the file holds the contact to 0.25 mm (tentacle) and 0.79 mm (biped).

![Review, A.2: what else moves after a normal-mode key, as delivered](review/pictures/rv62_what_moves_after_a_key.png)

*Drawn for publication from the review's tables (`review/out/tab_m.md`, rows `m_a_*`, and `review/out/tab_G.md`); no new measurement.*

### The hands-on try

The patched version was tried in a real window on 2026-12-10: a round trip from puppet mode to normal mode and back to puppet mode. No fault was reported. The requests that followed go to the next round: separate pie entries to key, end, remove and remove all contacts; a numeric label on each contact; a calmer hover highlight; a colour for the recorded state.

### What is still open

- **A broken contact must be re-planted in puppet mode.** Normal mode is plain Blender: if the key moves the held joint, the contact gives way on that frame (20 to 644 mm in the review's edit runs, said in the line) and the animator poses that frame in puppet mode to plant it again.
- **A contact added later over old keys overrides them.** Only keys made inside a contact count as edits, at the time they are read. A contact moved or added over old keys still overrides the keys there (the status line says so since v6.1); a key made outside a contact has no record.
- **Auto key while the animation plays** writes keys at every step of the transform; the frame handler then solves frames and reads the keys under the running transform (the review read this in the source and did not run it; rare, to watch).
- **Not checked on screen beyond the one round-trip try:** the real modal rotate with Auto key, the first 0.2 s tick after a key, the wording and spacing of the new lines (the state texts wrap to three lines in the sidebar), a real File > Save with a bake including the thumbnail, the real undo stack, the real autosave timer, playback speed with edits, everything of the v6.1 list that needs a window (pie, skin drag, bake progress bar, Esc).
- **Not patched or by design:** a key read late counts as an edit (only reachable from a script), the edit list lives in memory and in the rig object, a rig with other NLA tracks can use Live but the bake is refused, the whole-frame excess of the 45 degree thigh edit (366 against 329 mm with Auto key) and the 57 mm miss of the second contact on the wall's tip (out of reach, as in v6.1, now said in the line).

## 3. Technical details

### 3.1 Files

| Where | What |
|---|---|
| `FIX_REPORT_V6_2W.md` | builder's report (with a marked note on top: the review replaced the rule of item 1) |
| `TRY_ME.md` | text for a hands-on try (the patched version, from the review's `code_patch`) |
| `review/REVIEW.md` | the independent review; `review/code_patch/*.diff` the patch alone; `review/scripts`, `review/reg/scripts` its scripts; `review/out` small result tables (`tab_m.md` delivered rule, `tab_G.md` final patch); `review/reg/REG_RESULTS.md` |
| `code/` | the six window files that are new or changed (patched state): `puppet_v62_edit.py` (new), `puppet_v61_live.py`, `puppet_v60_build.py`, `puppet_v60.py`, `puppet_v60_layer.py`, `puppet_window.py`. Marker comments: `# V62 (item N)` builder, `# RV62 (finding N)` review patch |
| `tests/p62/` | the builder's tests; `tests/p61/` the kept v6.1 battery (repointed); `tests/out/` small result tables |
| `scenes/` | `launch_*.json` of the two prepared scenes (no Blender files) |
| `KIT.md`, `KIT_FILES.txt` | kit version this window runs on; which copied files equal published ones and are not repeated |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out, what was edited when copying |
| launchers, `run_*.sh` | as in v6.1; paths are read from `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS` |

### 3.2 Item 1: the animator's explicit edit (module `code/puppet_v62_edit.py`)

- **Who counts as the animator.** Not by key type (the puppet writes EXTREME, the animator can edit such a key in the Graph Editor and old animation is KEYFRAME too) but by who was acting: every puppet action (drag release, pin switch, contact toggle) calls `note_tool_action()` before the keys are read again and those changes are never edits. At any other read of the keys a new key, or a changed key value, inside a contact whose value differs from what the tool had shown on that frame, becomes a record `(control, frame) -> keyed channel values`.
- **Records.** Kept in memory and written into the object's property `_puppet_edits`. A record acts only while the keys still hold its values: key deleted gives off; key moved in time gives a record that follows by value; undo and redo bring the key and the record back; save and reload read the property. A puppet pose on a frame clears the records of that frame.
- **Rule (a), as delivered.** The edited control is locked at its keyed value, the rest of the body is solved around it (an IK target is pinned; the body control also stops the root from giving way), and the edit fades out on a smooth hat (weight 1 on the frame, 0 at the neighbouring key, 3 to 12 frames). The builder measured the keyed control exact and the contact held, but the rest of the body re-shaped (tentacle t10 15 / 45 degrees: the edited bone's own tail 53 / 160 mm; biped thigh 103 / 328 mm), and called that "by design".
- **Rule (b), the patch** (default in `code/`; `PUPPET_RV62_RULE=a` gives rule a back for comparisons). The record also keeps what the edited channels held before the key and what the frame showed. The hold is solved from the pose without the edit, then the animator's change is added to the edited channels only. If the frame's pose already holds (a frame the puppet posed) it is used as it is. Result: nothing but the keyed control changes (0.0 mm in all 40 runs), the contact gives way by what the key does and the line says by how many mm. The review also prototyped (c) "only bones further out re-solve" (on a thigh edit of 15 degrees the lower leg still snapped back 221 mm and the contact missed by 39 mm) and (d) "no re-solve on the keyed frame only" (pops of 437 mm on the quarter frames next to it) and rejected both (`review/out/e1_c_*`, `e1_d_*`).
- **While a normal-mode transform runs** the tool does nothing to the scene: `LIVE.sync` returns while a modal operator other than its own bake is running (0 refreshes, 0 frame-handler calls, 0 solves in the builder's `t1_modal.py`; with the guard off the same test fails 3 of 6 checks).
- **Hold cannot be met.** Builder, rule (a): biped hips lifted 250 mm inside a foot contact: break 243 mm said in the line on that frame only; shin 90 degrees: 47 mm; Rigify FK thigh 20 degrees: 4.9 mm. With the patch (rule b; the builder's tests run again when publishing) the key is kept as made and the break is what the key does, said in the line: 250 mm, 588 mm and 292 mm.

### 3.3 Item 2: the bake and the save (`puppet_v61_live.py`, `puppet_v60_layer.py`)

- Evaluation is always Live from the raw keys; a present bake layer is muted (`enforce_mute`). The layer is on only while `S["saving"]`: `save_pre` gives the animator's values back to the channels the tool wrote over and switches an up-to-date layer on; `save_post` switches it off, restores the values and re-evaluates. A stale layer is not switched on (the saved file then has no up-to-date bake and says so). The patch adds `save_post_fail` (a failed write runs it) and lets only a save of the session's own file change "the file on disk holds this bake".
- Stored key under an up-to-date bake against what the animator made (v6.1 review finding 6: 1.1 to 2.1 degrees off): 0.0 degrees, tentacle and biped (builder; the review's round trip "baked": keyed control 0.0).
- Saved baked file opened in plain Bforartists without the add-on: hold over the contact 0.252 mm (tentacle) and 0.792 mm (biped), layer on, blend Combine; saved live: 87.99 and 19.26 mm (raw keys); saved with a stale bake: layer present and muted, 87.99 and 19.26 mm. Opened with the add-on: layer present, muted by the first read, state "baked" and "the file on disk holds this bake", the same pose on every visit.
- Blender's own autosave does not run the save handlers, so an autosave never holds the bake (said in `TRY_ME.md`); with the patch it does hold the edit records.

### 3.4 Item 3: state detection

`signature()` hashes key easing and every F-curve modifier; the slow timer also compares a small fingerprint of the modifiers. Noise added under an up-to-date bake gives "out of date" within one tick and stays so (no flicker over 20 ticks, 1 read of the keys). A bake that writes nothing says "Baked: nothing was needed ..." (variety battery: CloudRig and the tube; ARP, Mixamo, Rig Creator, quadruped, wall and steps make a layer as before). The pie's "Pin location" inside a contact with Auto key off writes an explanation in the status line and changes nothing.

### 3.5 Review findings

| # | Verdict | Finding | Patch |
|---|---|---|---|
| 1 | must fix | rule (a) re-shapes the body 0.2 s after a normal-mode key (11 to 429 mm) | rule (b) |
| 2 | must fix | key ignored again after undo of a puppet pose, a 5e-5 Graph Editor nudge, an autosave or crash file (15 degrees, 131 mm) | cleared records kept aside and given back after undo; a key that already is an edit stays one; records written when made |
| 3 | should fix | 45 degree spikes on quarter frames; the fade always at least 3 frames; two neighbouring edits switch halfway | rule (b) starts from the pose without the edit; fade ends at the neighbouring key; edits add up |
| 4 | should fix | Graph Editor "Bake keyframes" over a contact turns 9 frames into edits | a key holding exactly the animator's curve value is not an edit |
| 5 | part of the rule | a key on a contact's first frame moves the plant; a puppet-posed frame must be shown as it is | no fade of its own on a first frame; a holding frame is shown as it is |
| 6 | should fix | a failed save leaves the bake on (12 to 36 mm wrong pose) | `save_post_fail` |
| 7 | not patched | contact added later over old keys overrides them; keys read late | by design; said in `TRY_ME.md` |
| 8 | nice to fix | "Save a copy" claims the session's file holds the bake | patched |
| 9 | nice to fix | stale "breaks the contact" lines | list cleaned at every read of the keys |
| 10 | warnings | wall launch 57 mm miss; biped steps bake 36 s; keys read late count as edits (script only); Graph Editor key drags show the raw pose until release | not patched |

### 3.6 Measurements and where the review corrects the builder

- **Edit matrix** (review, final patch, `review/out/tab_G.md`): 40 runs, body moved 0.0 mm in all, keyed control at most 1.9e-9, break said on 36 of 36 held-limb edits. As delivered (`review/out/tab_m.md`, rule a): worst other joint 42 / 85 / 131 / 429 mm for a thigh edit of 5 / 10 / 15 / 45 degrees, shin 18 / 55 / 165 (5 / 15 / 45), forearm 11 / 31 / 108, upper arm 27 / 72 / 157, spine 2 / 7 / 23, tentacle t10 13 / 40 / 126.
- **Pops next to an edit** against the larger of "the animator's keys alone" and "before the edit": forearm 45 degrees quarter frames 76 against 75 mm (rule a: 400), upper arm 45 degrees 147 against 141, tentacle 15 degrees 13 against 14. On whole frames the 45 degree thigh edit is 366 against 329 mm with Auto key and 367 against 323 with the whole pose keyed (the review text says "43 mm"; its own table gives 37 and 44).
- **Cost** (review, serial runs): first visit of a frame within 4 frames of a 15 degree edit, mean and max per frame: delivered thigh 68 / 126 ms, forearm 40 / 57, tentacle 30 / 42; patch 29 / 35, 27 / 39, 14 / 16; second visit 0.8 to 1.6 ms (delivered) and 0.8 to 1.5 ms (patch). The builder's "fade frames cost two solves" is true for the delivered rule; the patch solves once. Blind scene (animation on every control, then four contacts): 58 ms mean and 0.39 s max per held frame on the plain biped, 90 ms and 0.52 s on Rigify; second loop 1.5 and 3.4 ms.
- **Random sessions** (review `rnd62.py`, 60 steps of Auto key, I key, puppet drags, Graph Editor value edits, undo, scrubs; 2 seeds, 2 scenes, 2 versions): the animator's values changed by the tool 0 in all 8 runs; every live edit shows its control exactly as keyed; same pose on every visit 0.0 mm.
- **Round trips** (`rt62.py`): repeat 0.0 mm; frames outside every contact against the raw keys 0.0 mm; a key outside a contact or on a contact's first frame 0.0 jump; a key inside a contact: delivered 68 mm (tentacle) / 222 mm (biped) of jump, patch 0.0 (0.001 in one random session). With the patch the "hold" column shows the break the animator's key makes (up to 220 mm, said in the line); without such keys the holds are as in v6.1, 0.06 to 0.61 mm.
- **Regression.** `tests_headless.py` on both rigs: 0 tracebacks. Boolean and string results that differ from v6.1's final run: builder (delivered code) 0 plain, 2 Rigify (`pending_at_cancel`); review (on the patch) 0 plain, 1 to 2 Rigify (`pending_at_end` of the flick series). Both are wall-clock flags that flip from run to run on either version; the final pose is identical. A last run after the patch was copied into `code/`: 0 of 183 (plain) and 0 of 209 (Rigify) differ (raw files over 30 KB, not included; compared on the work folder when publishing). The deterministic sections are within 0.04 mm of the delivered code and 0.023 mm of v6.1. Variety battery (8 launches, both versions): 0 errors, joint drag 47 to 49 mm of 50, skin drag hit, pie pin set and cleared, holds 0.004 to 0.113 mm (wall 57 mm, known), remove bake 0 changed rows. Launcher `-DryRun`: 10 of 10 print their command and write nothing.
- **The builder's own counts** (696 checks, 0 failed in `tests/p62`; p61 battery 323 OK) were taken on the delivered code, before the review patch; three p61 assertions that held the v6.1 behaviour were changed on purpose (`t3b_state.py` twice, `t3f_panel.py` once). The review re-ran its phase tests on the patch (18 of 18 runs, 0 failed checks), the p61 state and panel tests (18 + 18 + 11 checks) and the regression on the patch. **When publishing, the whole `tests/p62` battery was run again headless on the patched code** (the same runs as `tests/p62/run_*.sh`, without the v6.1 baseline `base61.py`; outputs not included): 62 result files, 728 checks, 4 failed. The 4 are two assertions of `t2_bake.py`'s `save` case on both scenes ("after the save the text says the file on disk holds this bake" and the follow-up after a key): that test saves with Save a Copy, and review finding 8 made a copy no longer claim that the session's file holds the bake, so these assertions still state the delivered behaviour; the review checked the real Save As and Ctrl+S with its own `sav62.py`. In all 38 runs with a key the largest distance of any joint, two ticks after the key, from the pose the animator made was at most 0.001 mm: nothing else moved (the tests record this measure, they do not assert it). The p61 battery was not re-run on the patched code beyond the review's state and panel tests.
- **Footprint:** handlers registered once per module, 0 calls, solves and reads in 50 idle ticks, all removed on disable; the patch adds one `save_post_fail` handler.

### 3.7 Weak points named by the builder and the review

1. Detection needs a read of the keys and a "shown" pose; a key on a frame never shown counts every channel as edited (the review: only the keyed controls count in its test, fine).
2. Only keys made inside a contact, at the time they are read, count.
3. Under rule (b) a normal-mode edit of a held limb breaks the contact on that frame; the animator re-plants it in puppet mode.
4. The edit list lives in memory and in the rig object; an autosave written without the save handlers holds the records (patch), a crash before the first record write does not.
5. IK targets and the body control are locked by position pins (tested: hips, Rigify FK controls); an edited IK pole is not locked (not tested with a real IK limb).
6. "Auto key rotate" and the I key are emulated with `keyframe_insert` on the bones' channels; the real modal transform with Auto key was read in the Blender source (keys at the end of the transform; while the animation plays, at every step) and not run.

### 3.8 Not tested, and what to watch in a hands-on

Not tested (apart from the one hands-on round trip in section 2): a real window (events, timers, drawing, GPU, real modal transforms, the real autosave timer, Recover Last Session, the real undo stack with memfile steps), real playback speed with drawing, exported files' content, library overrides, an action shared by two rigs, renamed bones, IK pole edits, a second file opened in the same session.

To watch:

1. Rotate a held thigh, shin or tentacle bone in normal mode with Auto key on and let go: nothing else may move. Is the line "breaks the contact by N mm (puppet mode plants it again)" clear, and is planting in puppet mode natural?
2. The fade around a normal-mode key: does it read as your own curve (it measures like it)?
3. Auto key while the animation plays, and sidebar sliders right after a key.
4. File > Save with a bake: the thumbnail is rendered with the layer on; the layer must be off right after. A save to a read-only place.
5. Ctrl+Z right after a puppet pose on a frame keyed in normal mode: the key wins again.
6. Everything of the v6.1 list that needs a window.
