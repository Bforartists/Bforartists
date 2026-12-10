# Review of window v6.2 ("your edit wins")

Independent review, headless only (`bforartists.exe -b --factory-startup -t 1`), copies of every rig and scene, no GPU. Every number is my own measurement with my own scripts (`review\scripts`, raw output `review\out`, logs `review\logs`). A separate test run ran `tests_headless.py`, the variety battery, the launcher dry runs and the stale-path scan (`review\reg`); I checked the one surprising claim of that run myself (it was wrong, see Regression). The review of v6.1 is published with window v6.1 (`window/v6_1/review/`). The builder's copies of the review scripts are in `review/scripts`, because `tests/p62/h62.py` imports `rv` from there.

## A.2 first: which rule for a key made in normal mode inside a contact

**Recommendation: rule (b). In normal mode the key wins and nothing else moves, ever. The contact gives way on that frame, the line says by how many mm, and puppet mode plants it again.** Prototyped, measured and patched (`review\code_patch`).

What the animator sees 0.2 s after they key one bone (biped steps, right foot held 10-21; tentacle t10 at 27 in the tip contact; Auto key, one bone; `scripts\ed62.py`, raw `out\m_*`, `out\m2_*`, `out\G_ed_*`):

| edit | (a) as delivered: other joints that move after the key (worst joint) | (a) bones further out | (b) patch: anything that moves after the key | (b) contact gives way by (said in the line) |
|---|---|---|---|---|
| thigh 5 / 10 / 15 / 45 deg | 42 / 85 / 131 / 429 mm (the free LEFT hand), 23 joints over 1 mm | 73 / 146 / 218 / 637 mm | 0.0 mm | 73 / 145 / 217 / 636 mm |
| shin 5 / 15 / 45 | 18 / 55 / 165 mm, 23-24 joints | 37 / 109 / 318 | 0.0 | 36 / 109 / 318 |
| forearm 5 / 15 / 45 | 11 / 31 / 108 mm, 11-18 joints | 23 / 69 / 197 | 0.0 | 20 / 60 / 176 |
| upper arm 5 / 15 / 45 | 27 / 72 / 157 mm (the free left hand) | 48 / 142 / 416 | 0.0 | 44 / 132 / 387 |
| spine 5 / 15 / 45 | 2 / 7 / 23 mm | 43 / 128 / 372 | 0.0 | 38 / 115 / 337 |
| tentacle t10 5 / 15 / 45 | 13 / 40 / 126 mm | 24 / 71 / 207 | 0.0 | 24 / 71 / 207 |
| free left arm 5-45 (not on a held limb) | 0.0 | 0.0 | 0.0 | - |

* **(a) is the jump the animator complained about.** A 5 degree thigh key makes 23 joints move, the free left hand by 42 mm, a fifth of a second after they let go. It also costs two solves per frame near the edit (60-93 ms first visit on the biped) and it is what makes the 45 degree spikes (A.3).
* **(c), only bones further out re-solve** (prototyped, `out\e1_c_*`): thigh 15: the lower leg still snaps back by 221 mm after the key, the root moved 19 mm, and the contact still misses by 39 mm (a fixed thigh and a fixed hip leave the shin no way to reach the plant). Not WYSIWYG and still broken. Rejected.
* **(d), no re-solve on the keyed frame only** (`out\e1_d_*`): 0.0 mm on the key, but 437 mm pops on the quarter frames next to it (thigh 15: quarter-frame jerk 437 vs 22 before). Rejected.
* **(b)**: 0.0 mm after the key in every one of the 40 runs on the final patch, the keyed control exact, the same pose on every visit (0.0 mm), 0 animator values changed. Around the key the change fades out to the neighbouring keys of that bone and moves like the animator's own curve: quarter-frame jerk 76 mm vs 75 for the animator's keys alone (forearm 45; (a): 400), 147 vs 141 (upper arm 45; (a): 47), 13 vs 14 (tentacle 15). First visit 15-32 ms per frame near the edit (half of (a)).

Why (b) fits the animator's own words: "use puppet transform mode like transform mode ... change dopesheet, change curves, go back to puppet". Normal mode then is exactly Blender (FK: the foot moves with the leg), puppet mode is where contacts are kept. What they see on release is what stays. The cost: a normal-mode edit of a held limb breaks the contact on that frame, and they must go to puppet mode to plant it again. The line says so: *"your key at frame 15 breaks the contact by 217 mm (puppet mode plants it again)"*.

How (b) is exact: the record of an edit now also keeps what the edited channels held before the key (the old key, or the animator's curve on that frame as last shown) and what the frame showed. The hold is solved from the pose without the edit (on the keyed frame that is the pose shown before the key, so the solve gives the same result), then the animator's change is added to the edited channels only. If that pose already holds (a frame the puppet posed), it is used as it is.

## Verdict in short

**Not ready as delivered.** The fix for the v6.1 spring-back works (the keyed bone stays, 0.0), and item 2 (bake muted) and item 3 work. But in the animator's first twenty minutes:
* every normal-mode key on a held limb moves the rest of the body 0.2 s later (finding 1: 11-429 mm, 5 degree edits included): the "bones jump" complaint in a new form;
* three ordinary actions bring v6.1's "my key is ignored" back (finding 2): undo of a puppet pose, a tiny Graph Editor nudge, reopening an autosave or a crash file. The bone then shows the hold instead of the key, 15 degrees and 131 mm off.

**Ready with warnings with the review patch** (`review\code_patch`: `puppet_v62_edit.py`, `puppet_v60_build.py`, `puppet_v61_live.py`, 103 added and 19 removed lines, every added line marked `# RV62 (finding N)`, diffs `*.diff`; plus `TRY_ME.md` and the two launch files, whose texts promised rule (a)). Findings 1-9 fixed and proven below.

| scene / rig | as delivered | with the patch |
|---|---|---|
| tentacle wall (prepared) | not ready (finding 1: 13-126 mm after a key) | ready with warnings |
| biped steps (prepared) | not ready (finding 1: 42-429 mm; finding 2) | ready with warnings |
| plain biped, contacts added to an animation | ready with warnings (cost below) | ready with warnings |
| Rigify, same | ready with warnings | ready with warnings |
| variety rigs (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube) | ready with warnings (0 errors, holds <= 0.11 mm) | same |

| feature | verdict |
|---|---|
| Item 1, the explicit edit (normal-mode keys) | **not ready** as delivered (findings 1, 2, 3); ready with the patch |
| Item 2, bake muted while working, on only inside a save | ready with warnings (findings 6, 8 patched) |
| Item 3, modifiers, "nothing was needed", pie line | ready |
| v6.1 standard (round trips, determinism, one-way, footprint, undo, skin drag, pie) | kept |

## What I re-measured (final patch unless said; delivered in brackets)

**A.1, the edit itself** (40 edit runs on the final patch, `out\G_ed_*`, table `out\tab_G.md`; delivered `out\m_a_*`, `out\m2_a_*`): tentacle t10, biped thigh, shin, forearm, upper arm, spine, a free arm; 5, 10, 15, 45 degrees; Auto key (one bone) and I key (whole pose). Keyed control vs key 2e-9 at most [same]. Same pose on every visit, forward / backward / random, both modes: 0.0 mm [0.0]. Animator values changed by the tool: 0 [0]. Moved after the key: 0.0 mm in all 40 [11-429 mm]. Contact: given way by what the key does, said in the line on 36 of 36 held-limb edits [held, 0.0-0.55 mm, by moving the body]. Pops around the edit vs the larger of "the animator's keys alone" and "before the edit": worst excess 6 mm on quarter frames (upper arm 45), 43 mm on whole frames (thigh 45: 366 vs 329) [quarter 325 mm, forearm 45: 400 vs 75].

**The builder's own phase tests** (`tests\p62\t1_edit.py`, run on the patch into `review\out\G_bt_*`): base, move, delete, undo / redo twice, save, re-entry, puppet pose on the same and on the next frame, Graph Editor edit, tentacle and biped: 18 of 18 runs, 0 failed checks. (Delivered: the same, except the biped "move" phase with my frame 15, which fails on both versions for a harness reason, finding 7.)

**A.4, detection** (`out\d_deliv_*`, `out\G_det_*`):

| case | delivered | patch |
|---|---|---|
| key on a frame never shown (3 controls pasted to 19) | only those 3 are edits | same; contact gives way 177 mm, said |
| contact added later over an old normal-mode key | key overridden (shin 0.07 off), nothing said | same (by design) |
| two bones keyed at different times on one frame | second key moves the body 73 mm | 0.0 mm |
| key moved onto a frame that had a key (merge) / two equal keys moved together | followed | followed |
| Graph Editor nudge 5e-5 | **edit lost, key 15 deg off, 131 mm** | kept, 0.0 |
| handle / interpolation change | record kept | kept |
| undo of a puppet pose that had cleared an edit | **edit lost, key 15 deg off, 131 mm** | back, 0.0 |
| autosave / crash file (written without the save handlers), reopened | **edit lost, key 15 deg off** | in the file, 0.0 |
| Graph Editor "Bake keyframes" over a contact | 9 frames become edits (body re-shaped) | 0 edits, hold 0.05 mm |
| key deleted from another frame | "breaks by 47 mm" stays in the sidebar | gone |

**Round trips** (the builder's copy of the v6.1 review script, `tests\p62\rt62.py`, run myself: 10 scenarios x 2 scenes, `out\rt_delivered_*`, `out\G_rt_*`): repeat 0.0 mm everywhere; frames outside every contact vs raw keys 0.0 mm; keyed control 2e-9; key outside a contact or on a contact's first frame: 0.0 jump. Jump after a key inside a contact: delivered 68 mm (tentacle) / 222 mm (biped) (the body re-shaping; the bone's own tail 52 / 81 mm); patch 0.0 (0.001 in one random session). Under the patch the "hold" column shows the break the animator's key makes (up to 220 mm, said in the line); without such keys the holds are as v6.1: 0.06-0.61 mm.

**Long random sessions** (`scripts\rnd62.py`: 60 steps each of Auto key, I key, puppet drags, Graph Editor value edits, undo, scrubs; 2 seeds x 2 scenes x 2 versions, patch `out\G_rnd_*`, delivered `out\F_rnd_delivered_*`): values of the animator's action changed by the tool: 0 in all 8; every live edit shows its control exactly as keyed (0.0); same pose on every visit 0.0 mm.

**B, the bake and the save** (`scripts\sav62.py`, `out\s_*`, `out\G_sav_*`, `out\o_*`):
* Real File > Save As and Ctrl+S with an up-to-date bake: the layer is on inside `save_pre`, off in `save_post` (seen by a spy handler), the pose after = before (0.0 mm), `bpy.data.is_dirty` False right after, after ticks and after scrubbing: no spurious "unsaved changes" prompt.
* That file opened without the add-on: hold 0.25 mm (tentacle) / 0.79 mm (biped), track on, Combine. Opened with the add-on: layer muted at the first read, state "Baked: up to date, and the file on disk holds this bake", hold 0.078 / 0.061 mm, same pose on every visit 0.0.
* Failed save: finding 6. Save a copy: finding 8. Autosave: no handlers run, so the autosave never holds the bake (said in TRY_ME), and with the patch it holds the edits.
* Live and baked never both: the builder's `never_both` claim matches what I saw in every save run (the layer muted outside the save, Live solving).
* Keys under a bake stored exactly: covered by the round trips "baked" (keyed control 0.0).
* A rig with another NLA track: Live holds 0.053 / 0.078 mm; the bake is refused with a clear message.
* Noise modifier under a bake: state "out of date" at the next tick and stays so (no flicker over 20 ticks, 1 read of the keys); playback twice through the contact: 0 extra reads, the second loop from the cache; removing the modifier brings "up to date" back.

**C**: modifier detection as above; "nothing was needed" on CloudRig and the tube (the regression run's variety battery; after Remove bake those two keep saying it, which is right: there is no layer); the pie's explanation line (window code, untouched by the patch): the builder's `t3_pie.py` passes 6 of 6 on both scenes, delivered and patch (`logs\P_pie_*`, `logs\G_pie_*`). The p61 state and panel tests (`t3b_state.py` on both scenes, `t3f_panel.py`) pass 18 + 18 + 11 checks on the final patch (`logs\G_t3*`); `t3f_panel.py` caught finding 5 on an earlier version of my patch.

**D, footprint** (`scripts\idle61.py`, `out\id_*`, `out\G_idle_*`): handlers registered once per module (2 per list, the window's and Live's; the patch adds one `save_post_fail`), 0 calls, solves and reads in 50 idle ticks, all removed on disable, timers gone.

**Cost** (serial runs, nothing else running; `out\T_ed_*`, `logs\T6_bl_*`):

| | delivered | patch |
|---|---|---|
| frames within 4 of a 15 deg edit, first visit, mean / max per frame | thigh 68 / 126 ms, forearm 40 / 57, tentacle 30 / 42 | 29 / 35, 27 / 39, 14 / 16 |
| the same, second visit (cache) | 0.8-1.6 ms | 0.8-1.5 ms |
| the 0.2 s tick right after the key (it solves the frame) | 125 / 61 / 34 ms | 40 / 31 / 18 ms |
| blind scene (animation on every control, then 4 contacts), plain: first visit per held frame mean, max; second loop | 59 ms, 0.42 s; 1.6 ms | 58 ms, 0.39 s; 1.5 ms |
| same, Rigify | 75 ms, 0.42 s; 3.4 ms | 90 ms, 0.52 s; 3.4 ms (run-to-run noise: same code path) |

The builder's "fade frames cost two solves" is true for the delivered rule (about 2x); the patch solves once. v6.1 patched gave 107 / 155 ms on its blind scenes; the scene here is built the same way but read once before the contacts are made (see the warning in finding 10 about keys read late).

**Regression** (`review\reg`; the regression run used the delivered code and an earlier patch, I re-ran `tests_headless.py` and the variety battery on the final patch, `reg\out\hl_patch_*_final2`, `reg\out\var_patch_*`): `tests_headless.py` on both rigs: 0 tracebacks, the patch imported from `code_patch_full` (module paths printed). Bool/string leaves vs v6.1: 0 plain; Rigify 1 to 2, all `10_detail/<flick>/pending_at_end`, with the immediate distance 29-35 mm. The regression run said one of them is a delivered-only fault; I re-ran both versions: the flag flips run to run on either version (patch 29.5 mm, delivered 0.00003 mm on my re-run; the next final run flipped the head flick instead), and the final pose is identical: a wall-clock flag, as in the v6.1 review. All other deterministic sections within 0.04 mm of the delivered code and 0.023 mm of v6.1. Variety battery, 8 launches x 2 versions: 0 errors, joint drag 47-49 mm of 50, skin drag hit, pie pin set and cleared, holds 0.004-0.113 mm (wall 57 mm, known), remove bake 0 rows; delivered and patch identical but for timing. Launcher `-DryRun`: 10 of 10 print the command and write nothing; every blend and map exists. Stale paths: none used at run time (only comments, two old summary helpers, and a test that builds the v6.1 reference on purpose). The three p61 assertions the builder changed (`t3b_state.py:26-27`, `t3f_panel.py:24`) now assert the item-2 behaviour (layer muted, Live runs, the text says what is on disk); they are not weaker: justified.

## Findings, most severe first

### 1. Must fix (patched). The rule re-shapes the body 0.2 s after a normal-mode key
`code\puppet_v60_build.py:66-88` (`_prepare_edit`: lock the edited joint, solve the rest) and `:126`, `:135`. Numbers in the A.2 table: thigh 5 degrees moves 23 joints and the free left hand 42 mm; 15 degrees 131 mm; 45 degrees 429 mm. The builder measured the same (53-328 mm) and called it "by design". It is the jump the animator complained about, now 0.2 s after every edit of a held limb. Patch: rule (b) (`_rv62_edit`, `EDIT.without_edit` / `with_edit`; `PUPPET_RV62_RULE=a` gives the delivered rule back for comparisons). Proof: 40 edit runs on the final patch, 0.0 mm (`out\G_ed_*`, table `out\tab_G.md`).

### 2. Must fix (patched). Three ways the animator's key is ignored again
`scripts\det62.py`, biped steps, thigh 15 degrees at 15, raw `out\d_deliv_*` vs `out\G_det_*`:
* **Undo of a puppet pose** (`code\puppet_v62_edit.py:50`: a puppet pose on the frame deletes the record for good). Edit, puppet drag on that frame, Ctrl+Z: the key is back, the record is not; the thigh shows the hold, 0.13 quaternion units (15 degrees) off its key, 131 mm. Patch: cleared records are kept aside and given back after an undo (a record acts only while the keys hold its values, so this is safe). After the patch: 0.0.
* **A tiny Graph Editor nudge** (`:131`): a key changed by 5e-5 differs from the shown pose by less than the 1e-4 threshold, so the old record dies and no new one is made: 15 degrees off, 131 mm. Patch: a key that already is an edit stays one. After: 0.0 (pose 0.09 mm, the nudge itself).
* **Autosave, crash file, recover** (`code\puppet_v61_live.py:339`: records are written only in `save_pre`; Blender's autosave never runs it). A file written without the save handlers and opened again: no record, 15 degrees off. Patch: records are written into the object when they are made. After: the record is in the file, 0.0.

### 3. Should fix (patched). The 45 degree spikes and the fade window
* **Cause of the spike** (A.3, `scripts\spike62.py`, `logs\sp_fore45.log`): it is the free solve itself (`puppet_v60_build.py:71`), not the lock, not the root (the root never gave) and not a seed. The free solve starts from the raw pose with the 45 degree edit in it; where the curve is furthest from the hold the solver turns the chest and the free left hand jumps 150 mm at frame 10.75 and back 213 mm at 11.0 (before the edit: 20 mm steps). On whole frames with ordinary edits (15 degrees) it does not show (quarter jerk 13-38 mm vs 13-22 before); at 45 degrees on the forearm 400, upper arm 47, spine 96 mm vs 13-22. Rule (b) starts the solve from the pose without the edit: 76 vs the animator's own 75.
* The fade ran at least 3 frames even when the neighbouring key is 1 frame away (`puppet_v62_edit.py:146`), and only the nearer of two edits of one bone acted (`:157`), so two neighbouring edits switched halfway. Patch: the fade ends at the neighbouring key; edits add up.

### 4. Should fix (patched). "Bake keyframes" in the Graph Editor turns every frame into an edit
`puppet_v62_edit.py:131`. A key on every frame with the curve's own value: 9 records in the foot contact. With (a) the body is re-shaped on 9 frames; with (b) the foot would slide up to 28 mm. Patch: a new key that holds exactly the animator's curve value changes nothing and is not an edit. After: 0 records, hold 0.0005-0.05 mm.

### 5. Part of the rule (patched). A key on a contact's first frame, and a puppet-posed frame
Found while testing my own patch, so the patch keeps v6.1's behaviour here: a key on the first frame of a contact moves the plant (the contact starts where you put it): it gets no fade of its own, otherwise the change is counted twice (5 mm off on the next frames, caught by the p61 panel test); and a frame whose pose already holds (a frame the puppet posed) is shown as it is (solving it again moved a toe 2.8 mm). After: key on a first frame 0.0 jump, holds 0.008 / 0.17 mm (`out\G_rt_*_first`).

### 6. Should fix (patched). A failed save leaves the bake on
`puppet_v61_live.py:532` registers `save_post`, but Blender runs `save_post_fail` when the write fails (read-only file, missing folder, full disk; `wm_files.cc:2262, 2366`). Measured (`scripts\sav62.py fail_save`): the layer stays on until the next tick, then the frame shows a pose 36 mm (biped) / 12 mm (tentacle) off the live one until the frame changes. Patch: `save_post_fail` does what `save_post` does and keeps what the disk holds. After: 0.0 mm, layer muted at once.

### 7. Should fix. Detection limits (not patched, by design or rare)
* A contact added later over old keys overrides them, and the line says nothing (`contact_later`: shin 0.07 off its key). By design (FIX_REPORT weak point 2); TRY_ME says it.
* A key on a frame never shown: only the keyed controls count (3 of 3 in `never_shown`), not "everything": fine.
* Keys moved in time: followed, also onto a frame that had a key (Blender's merge) and two keys of the same value moved together (`move_merge`, `move_pair`). The builder's own `move` phase fails on both versions when the key lands on an existing key: its harness leaves two keys on one frame, which Blender never does.
* Records cannot lock a bone to old values: a record acts only while the keys hold exactly its values. I found no case where a later curve edit is ignored, except the three of finding 2.
* Two bones keyed at different times on one frame: (a) the second key moves the body 73 mm; (b) 0.0 mm.

### 8. Nice to fix (patched). "Save a copy" claims the session's file holds the bake
`puppet_v61_live.py:355`. After File > Save a Copy the state says "the file on disk holds this bake", but the session's own file was not written. Patch: only a save of the session's file changes that. After: "not saved yet".

### 9. Nice to fix (patched). Stale "breaks the contact" lines in the sidebar
`puppet_v61_live.py:246, 263`: a break is forgotten only when its frame is shown again. Delete the key from another frame and the sidebar keeps the line. Patch: the list is cleaned at every read of the keys.

### 10. Warnings
* Wall launch: 57 mm miss at frame 8 (second contact on the tip, out of reach), same as v6.1, now said in the line.
* Bake of biped steps: 36 s in the variety battery (slices keep the window answering).
* **Keys read late count as edits** (both versions). An edit is "a key that changed between two reads of the keys, inside a contact at the second read". Keys that do not flag the action (written by a script with the f-curve API; the I key, Auto key and the editors do flag it) are read only at the next flagged change; if a contact was made in between by a script, every key inside it becomes an edit. My blind scene did exactly that: 125 edits, contacts 52-127 mm off on both versions. A contact made with the tool resets the baseline (no edits), so this needs a script; not seen through the UI.
* Normal-mode drags of keys in the Graph Editor show the raw pose (no hold) until release and the next tick (Blender re-evaluates the action at every step; `modal_running` correctly keeps the tool out).

## A.5 Modal transforms and how keys are written
Read in `transform_convert_armature.cc:1395-1432, 1487-1494, 1755-1758`, `interface_handlers.cc:9957-9960`, `rna_wm.cc:1076-1087`:
* Rotate / grab / scale / trackball, mouse or typed values: Auto key writes at the end of the transform (`special_aftertrans_update`), the loc/rot/scale of every transformed bone (only the changed channel with "Only Insert Needed"; X-mirror keys the mirrored bone too, and the mirrored edit is detected as an edit as well). **Exception: Auto key while the animation plays (`t->animtimer`) writes keys at every step**: then the frame handler (not guarded by `modal_running`) solves frames and reads the keys under the running transform. Rare; watch.
* `modal_running()` reads `Window.modal_operators` (the window's modal handlers of type operator). The transform is one; the Bake button is excluded by name and the name check is right (`self.bl_idname` of a Python operator is `PUPPET_OT_bake`, checked).
* Sidebar fields and sliders are not operators: `modal_running` is False while you drag one. Their key is written at release, and only if the channel already has an f-curve. If the keys were already dirty when the slider drag starts, the next tick re-solves the frame under the slider (watch).
* Pose paste, flipped paste, pose library apply, Clear rotation (Alt+R), I key: plain operators; the keys are read at the next tick. Pose library blend is modal and guarded.

## To watch in the hands-on (only a real window shows these)
1. Rotate a held thigh / shin / t10 in normal mode with Auto key on and let go: with the patch nothing else may move, ever. Is the "breaks the contact by N mm (puppet mode plants it again)" line clear, and is re-planting in puppet mode natural?
2. The fade around a normal-mode key: does it read as your own curve (it measures like it)?
3. Auto key while the animation plays, and sidebar sliders right after a key (A.5).
4. File > Save with a bake: the thumbnail is rendered with the layer on (between `save_pre` and the write); the layer must be off right after. A save to a read-only place (patch: no 12-36 mm wrong pose).
5. Ctrl+Z right after a puppet pose on a frame you had keyed in normal mode (patch: your key wins again).
6. Everything of the v6.1 list that needs a window (pie, skin drag, bake progress bar, Esc, "Bake when leaving" slices during your transforms).

## Not tested
A real window (events, timers, drawing, GPU, real modal transforms, the real autosave timer, Recover Last Session, the real undo stack with memfile steps); real playback fps with drawing; exported files' content; library overrides; an action shared by two rigs (read: the records follow the keys of the rig's action, so both rigs would show the same edits); renamed bones (the map breaks anyway); IK pole edits; a second file opened in the same session (read: `load_post` resets the records and the tool switches off for another file).

## Patches to apply before hand-over
Copy `review\code_patch\puppet_v62_edit.py`, `puppet_v60_build.py`, `puppet_v61_live.py` into `v6_2_window\code\`, `review\code_patch\TRY_ME.md` into `v6_2_window\`, `review\code_patch\scenes\launch_*.json` into `v6_2_window\scenes\` (diffs next to each). The scenes' .blend files need no change. `review\code_patch_full` is the whole code folder with the patch in, as tested.

## Files
Scripts `review\scripts` (new: `ed62.py` the edit matrix, `spike62.py`, `det62.py` detection, `sav62.py` save / bake, `rnd62.py` long random sessions, `tab_ed.py`, `par.sh`; reused: `rv.py`, `rt61.py`, `idle61.py`, `open61.py`, `blind61.py`, `run.sh`); the rule prototype with (c) and (d) in `review\proto`; raw output `review\out`, logs `review\logs`; regression `review\reg`.

## Launch commands (after the patch is copied in)
```
<work>/window/v6_2\launch_user_window.ps1 -Launch <work>/window/v6_2\scenes\launch_tentacle_wall.json
<work>/window/v6_2\launch_user_window.ps1 -Launch <work>/window/v6_2\scenes\launch_biped_steps.json
<work>/window/v6_2\launch_user_window.ps1 -Rig plain
<work>/window/v6_2\launch_user_window.ps1 -Rig rigify
```
Add `-DryRun` to print the command only.
