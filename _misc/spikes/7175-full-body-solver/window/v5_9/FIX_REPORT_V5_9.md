# Fix report v5.9 (contacts: one track, derived plant, automatic in-betweens, three methods chosen by the tool)

**Overview.** v5.9 replaces the v5.7/v5.8 "pins over time" (ranges stored in the pin text, mirrored into a property, holders, bake, Refresh, Go back, offer box) by **contacts**. The only extra data is a 0/1 constant-interpolation property key (`contact`, `contact_rot`) on the pose bone the joint belongs to, in the rig's own action. The held place is derived from the user keys on the contact's first frame (nothing stored). Everything between (and 4 frames after) is a cache that `puppet_v59.py` keeps true by itself: scan the action (numpy hashes, no evaluation), find the dirty frames, solve them in 30 ms slices from the playhead outward, write keys of type GENERATED, stamp every key with a hash. It works on the rig with the tool inactive, after a drag, after a Dope Sheet move, after undo / redo. How a contact is enforced is chosen by one function (`choose_method`): rig IK when the limb is in IK on all its frames (M1), a native IK holder for a 2-3 bone chain on an editable armature (M2, the v5.8 code without the offer box), generated in-between keys for everything else (M3). On the tentacle wall the tip holds to **0.165 mm** over frames 15-40 (21.5 mm before), there is no pop in or out, every rig-side edit (five of them) and the tool-side drag are followed automatically (tip within 0.03-0.04 mm after each), undo / redo is exact over 10 toggles with edits on alternating sides, and with every handler removed the file plays back identically (0.0 mm). **Not met:** the cache also bends the animation next to the contact (14 mm before, 23 mm after on the tentacle: Blender's handle smoothing couples the whole curve); a frame solve costs 70-170 ms on Rigify / mixamo bipeds, so a "30 ms slice" is only kept on the tentacle; M3 on the bipeds drifts 1-3 mm between whole frames and raises the joint-angle jitter; rig IK from an FK start (the tool keying the switch) and contacts that follow an object were **not built**; nothing ran in a real window (the depsgraph handler, the timer and all drawing are read, not run).

All headless (`bforartists.exe -b --factory-startup -t 1`, a fresh copy of every blend, own settings folder). No window opened, no other Bforartists / Blender process touched, nothing written outside `v5_9_window\`, no git, no add-on enabled, no other folder touched. Markers `# V59 (item N): why`. Kit files untouched (the only edits are in `puppet_window.py`, `puppet_v57.py` (window files) and the new `puppet_v59.py`). `grep v5_8` over scripts: only `tests\p59\cmp_hl.py` (reads the v5.8 result file on purpose); `tests\t58\t7_cost.py` still loads the v5.7 module on purpose (as in v5.8). Left over (the safety check refused the bulk removal): `__pycache__` folders and `tests\tmp\`; both are scratch.

## The model in 8 lines

1. One track: the rig's action; the puppet has no pose of its own.
2. A contact = property keys `contact` / `contact_rot` (0/1, constant) on the bone of the joint (the tail joint of a leaf bone keeps the plain name, its head joint gets `_head`; linked / overridden rig: the armature object carries it, `contact__<bone>`; coded, not run). On at A, off at B: held on A..B inclusive, eases out over `ease` (4) frames after B.
3. No stored plant: joint position (and orientation) on frame A from the user keys (the cache keys are left out by evaluating a scratch action that holds the user keys only).
4. In-betweens are a cache: solved from each frame's pure interpolated pose with the contact held, written as GENERATED keys on the channels that needed it; a user key inside the contact is corrected in place (the original value is remembered and comes back when the contact goes); an edited cache key becomes a user key.
5. Automatic refresh: any change to a user key / contact key / undo / redo dirties frames (`scan`), a job solves them in slices (`begin` / `step`), the stamp is rewritten (`finish`). Never during playback, a modal operator or the tool's own drag.
6. Works with the tool inactive (handlers + slow timer registered with the add-on); with the add-on removed everything is ordinary keys.
7. UI: list *Contacts*, "Keep contacts up to date", "Rebuild all", legend; no offer / hold / bake buttons.
8. Method per contact chosen by `V59.Engine.choose_method` (thresholds `HOLDER_CHAIN`, IK probe); a hidden setting forces one.

## Items (file:line in `code\`)

| item | what was built | where |
|---|---|---|
| 1 one track | no second action / no pose store; `core.tracks` stays empty; the old range property `puppet_pin_*` is no longer written | `puppet_window.py:327`, `puppet_v57.py:514` (`read_keys` disabled) |
| 2 contact keys | naming `prop_for` / `joint_for` / `dp_for`, `key_contact`, P / O with Auto key on call `on_toggle` (on = key 1, P again inside a contact = key 0), `delete_contact`; contacts read from the keys with `contacts_from`; keys constant, `id_properties_ui` 0..1 | `puppet_v59.py:49-80, 722-780`; `puppet_window.py:399-401` |
| 3 derived plant | `compute_plants` (frame_set(A), pure pose written, joint read), `_plant_of` for the tool; the old "plant follows your edit" rule is gone | `puppet_v59.py:325, 825`; `puppet_window.py:478, 488` |
| 4 cache | `scan` (dirty frames), `build_pure` (scratch action, copies the curve's `auto_smoothing`), `pins_at` (weights, ease), `solve_frame` (refine passes, root pinned in position, root may give up to 5 % of the height when the chain is short), `write_frame` / `put` (channels keyed on every frame of the contact, user keys corrected in place and remembered in `adj`), `half_frame` (half-frame keys only where the held joint drifts > 0.3 mm), `finish` (leftovers removed, stamp), `restore_adjusted`; messages "your key on frame N was adjusted X mm", "cannot reach ... up to X mm short" | `puppet_v59.py:160-680` |
| 5 automatic refresh | `tick` state machine (hint from `on_depsgraph`, same data on two ticks = edit ended, slices of 30 ms, guards: playback, `window.modal_operators`, `core.drag`), `on_undo` for undo / redo, status text "Puppet: updating contacts 12/40" only while a job runs | `puppet_v59.py:861-940` |
| 6 tool inactive | `V59.register` / `unregister` called from `register()` / `unregister()` of the window module | `puppet_window.py:1504, 1515` |
| 7 UI | `_contacts_box`, operators `puppet.contact_delete`, `puppet.contacts_rebuild`, props `contacts_auto`, `select_keyed`, `contact_ease`; overlay: marker + `contact A-B` text from the keys, marker stays at the plant while scrubbing; `select_keyed` after a drag | `puppet_window.py:804-830, 922-925, 979-996, 1143-1160, 264` |
| 8 methods | `choose_method` (M1 `limb_in_ik`, M2 `chain_len` in `HOLDER_CHAIN`, M3 else), `run_other` feeds the v5.8 `apply_all` with ranges derived from the keys and removes what it added; collection renamed `Puppet Contacts`; hidden setting `contact_method` | `puppet_v59.py:104-125, 335-390`; `puppet_v57.py:15` |

## Undo: what Ctrl+Z does after an edit

Not merged and not a separate step: **the cache is never pushed.** Blender's undo steps are memory snapshots made when an operator ends; the refresh runs after that, so it is in no step. Ctrl+Z returns to the state before the edit, which carries its own valid cache (measured: user keys, cache keys and joints identical, 0.0 mm, 10 of 10 steps). Ctrl+Shift+Z brings back the edit with the cache as it was pushed (old); `on_undo` / `redo_post` marks it dirty and the next scan finds the stamp does not fit the keys (`scan` not clean in 10 of 10) and rebuilds (joints equal the first refresh within 0.0-0.53 mm: the solver stops at its tolerance). So it never leaves "edit undone, cache stale"; after a redo the cache is re-validated within about a second (headless: by calling the refresh; the real redo_post handler ran in the headless undo test: status "checking").

## Tentacle wall: a to g

Scene: `scenes\tentacle_wall.py` (T12, wall plane at x = 1.5 m, plant (1.50, 0.15, 1.10) m). Authored through the window's API: 9 poses (frames 1, 8, 15, 22, 28, 34, 40, 48, 55), 7 joint drags with Auto key (user keys), root control keyed on 6 frames, P at 15 and at 40, the refresh after each edit. Raw: `tests\out\ta\ta.json`, `tb\tb.json`, `tc_*`, `tg\tg.json`, `ti\ti.json`; scripts `tests\p59\`.

### a. hold, pop, smoothness (60 frames)

| measure | animation as keyed (no cache) | with the cache |
|---|---|---|
| tip distance from the plant, frames 15-40 (max) | 21.46 mm | **0.165 mm** (frame 21; mean 0.014) |
| tip travel per frame, frames 13-18 | 29.9, 25.6, 22.4, 15.6, 6.0, 2.1 | 29.5, 21.9, 14.7, 0, 0, 0 (no pop in) |
| tip travel per frame, frames 38-46 | 1.6, 4.2, 11.0, 22.4, 37.1, 50.5, 62.1, 71.9, 79.8 | 0, 0, 0, 4.5, 19.3, 42.0, 71.4, 83.7, 89.4 (catch-up after the hold, 10-15 % faster than the animation's own at 44-46: no pop, but not "no larger than the animation's step" there) |
| largest frame-to-frame jump of any joint (over 60 frames) | 99.1 mm (tip, frame 50) | 100.9 mm (same place: the user's own curl) |
| largest joint-angle change per frame / largest second difference / quaternion sign flips | 12.31 deg / 5.76 deg / 0 | 12.26 deg / 5.55 deg / 0 |
| change of the animation outside the contact | - | frames 1-14 up to 14.0 mm, 45-60 up to 23.0 mm (Blender's handle smoothing couples all keys of a curve; deleting the contact removes it exactly) |
| full rebuild against the incremental result | - | largest joint difference 3.4 mm (mostly outside the contact) |

Sub-frame hold (`frame_set(f, subframe .25/.5/.75)`, frames 15-39): max **0.757 mm**, mean 0.13 mm with half-frame keys where needed (1.69 / 0.20 mm without).

### b. counts
user keys 1080, GENERATED keys 1887 (2142 on one run; 1734-1887 over the ten toggles: it varies with the number of half-frame keys, no growth), contact keys 2. 62.9 cache keys per contact frame (12 controls x 4 quaternion channels, whole frames + half frames).

### c. direction A (rig -> puppet, tool not used, plain `rotation` + `keyframe_insert`)

| edit | tip from plant after refresh | other numbers | time edit -> up to date (30 ms slices) |
|---|---|---|---|
| 1 rotate t06 25 deg at frame 28, key | 0.028 mm | 96 % of the edit kept at 28 (23.99 of 25.00 deg); shape moved toward the edit: 1.0, 1.5, 0, 8.2, 30.8, 61.1, 92.2, 117.2, **129.2**, 122.9, 101.1, 70.1, 37.1, 11.1, 0, 0, 0 mm on frames 20-36; message "t12 tip contact: your key on frame 28 was adjusted 146 mm to keep the contact" | 682 ms, 30 frames, max slice 30.9 ms |
| 2 root key at 40: shoulder 150 mm further in | 0.028 mm | bone length change 0.000 mm over 60 frames | 427 ms, 17 frames, 29.6 ms |
| 2b (what if unreachable) root key at 28 moved 1.6 m away | 0 up to frame 24, then 230, 571, 841, **951** (frame 28), 841, 557, 194, 0 mm: smooth, no stretch (0.000 mm), message "cannot reach the plant on frames 25-31 (up to 951 mm short)"; the root gave 30 mm on one frame (accepted by the 5 % rule) | the 517 mm joint step on frames 20-35 is the root's own 1.6 m key | 2321 ms, max slice 158 ms |
| 3 contact-off key 40 -> 48 in the action | 0.031 mm on 15-48 (held through 48) | the key of yours on 48 was corrected by 498 mm; moving the off key back to 40 restored **all 51 corrected curves to the keyed values (0 differ)** | 1030 ms, 29.8 ms |
| 4 rotate t09 14.4 deg at frame 15 (tip moved 79.81 mm along the wall) | follows the new plant: 0.039 mm (plant moved 79.81 mm) | | 1032 ms, 30.5 ms |
| 5 delete the contact keys | GENERATED keys 0, contact keys 0, user keys untouched (hash identical), plain interpolation | | 144 ms |

After every one of them: playback with all handlers unregistered and the `_puppet*` properties removed equals the playback with the tool: **0.0 mm** (0.00001 rounding). The unreachable case is the only one where a slice ran long (the extra passes of the solver that cannot converge). An edited cache key becomes a user key (`t_gen.py`: converted 1, value moved from +0.020 to +0.017 because the contact wins, "adjusted 22 mm", hold 0.165 mm).

### d. direction B (tool -> rig, `h59.drag` = `begin_drag` / `move` / `finish` as the window's modal does)
Frame 28, joint t07 dragged (requested 120 mm, moved 115 mm: the tip contact limits it), Auto key on: 36 channels keyed, all 12 controls selected. After the release: refresh 670 ms / 30 frames / max slice 30.0 ms; tip from plant 0.031 mm on frame 28 and on 15-40; plant drift 0.0000 mm; playback without the tool 0.0 mm. Re-entering the tool: the pin sits at the plant 0.0000 mm, the first step of the next press moves all joints 0.017 mm (frame 28), 0.0 (20, 36) for a 0.1 mm target.

### e. ten toggles, edits on alternating sides (rig: rotate t05 on frame 28 and key; tool: drag t08 on frame 34), undo and redo after each
plant drift max 0.0000 mm; user keys 1080 each time; GENERATED keys 1734-1887 (no growth); stale cache keys (hash check) 0 at every step; undo exact to the state before the edit 0.0 mm and identical keys 10/10; redo re-validated by the refresh (joints within 0.0-0.53 mm of the first refresh); tip max 0.038 mm.

### f. the plain biped and Rigify (`tests\p59\t_c.py`; scene: the character stands a bit bent, hips keyed moving forward 0.10 / 0.14 / 0.22 / 0.30 / 0.40 m, contacts L foot 1-12, R foot 10-22, plain also R hand on a wall 5-18; Rigify two feet only)

| rig / method | hold max (mm) per contact | sub-frame max / mean (mm) | joint-angle second difference max (deg), animation alone | GENERATED keys | largest joint jump (mm), animation alone |
|---|---|---|---|---|---|
| plain, auto = IK holder (M2) | L foot 0.001, R foot 0.001, hand 0.009 | 0.001 / 0.001, 0.001, 0.009 | 12.1 (7.4) | 1350 | 111.9 (104.5) |
| plain, forced in-between keys (M3) | 0.68, 0.69, 0.03 | 3.43 / 1.09, 1.83 / 1.03, 2.19 / 0.84 | **24.4 (7.4)** | 3604 | 104.5 (104.5) |
| Rigify FK start, auto = M3 (holder blocked: generated rig; rig IK needs IK) | L 0.73, R 0.06 | 1.48 / 0.47, 2.66 / 0.67 | 10.8 (0.0) | 3033 | 64.0 (20.3) |
| Rigify IK start, auto = rig IK (M1) | 0.062, 0.088 | 0.056 / 0.014, 0.134 / 0.074 | 0.0 (0.0) | **40** | 20.0 (20.0) |
| Rigify IK start, forced M3 | 0.004, 0.002 | 0.004 / 0.002, 0.060 / 0.026 | 0.0 (0.0) | 896 | 20.0 (20.0) |

Direction A (25 deg on the shin inside the first contact) / B (a tool drag of the shin in the middle): plain M2 0.003 / 0.002 mm (refresh 468 ms, slices 7 ms, nothing to solve per frame); plain M3 0.68 / 0.53 mm (7.8 s, max slice 897 ms); Rigify FK M3 0.71 / 0.57 mm (9.5 s, max slice 287 ms); Rigify IK M1 0.062 / 0.076 mm (213 ms). Playback identical with the tool removed: 0.0 mm in every row. Run only on the tentacle, **not run on the bipeds**: the ten-toggle test (e), the unreachable test and the off-key move.

### g. cost

| rig | solve per frame (M3) | notes |
|---|---|---|
| tentacle T12 (12 bones, 120 f-curves) | 14.0 ms | |
| plain biped (253 f-curves) | 88 ms | 41 ms on a rig whose IK controls hold a single bone (Rigify IK start) |
| Rigify FK | 167 ms | 97 ms without the second attempt (root allowed to give); M1 / M2 need no frame solves |
| scan (cheap check) | 7-17 ms tentacle, 12-29 ms bipeds | runs only after a hint from the depsgraph handler or once a second |

200-frame contact on the tentacle (205 frames dirty, Auto key edits at 4 frames): full refresh **3.77 s** (18.4 ms per frame), 182 slices, median 18 ms, **one frame per slice** (a frame is already 18 ms), longest slice 113 ms (the final pass that hashes 10557 keys and writes the stamp). With the playhead on frame 100 the frames within +-2 are ready after 92 ms, +-5 after 181 ms, +-10 after 311 ms, +-20 after 606 ms, +-40 after 1.2 s. At 3 frames per 30 ms slice (the briefed feel) the tentacle would need 6 ms per frame; no rig here is that fast, so the real figure is "one frame per slice, the frames around the playhead first". Hold over the 200 frames 0.067 mm. Timer driven by hand (`t_i.py`): 33 ticks, median 17 ms, max 49 ms, the first scan tick 17 ms, status text "updating contacts N/30" while running, "up to date" at the end, no job while a tool drag is active.

## The three methods, "wobble" (the same scenes; sub-frame = frames 15-39 at .25 / .5 / .75; jitter = largest second difference of any control's angle, deg)

| scene | method | hold max | sub-frame max / mean | jitter (animation alone) | keys written |
|---|---|---|---|---|---|
| tentacle | M3 (auto) | 0.165 | 0.76 / 0.13 | 5.55 (5.76) | 1683-1887 |
| tentacle | M2 forced, last 3 bones | 8.46 | 8.7 / 1.2 | 5.76 | 240 |
| tentacle | M2 forced, last 2 bones (earlier run) | 7.46 | 7.4 / 1.0 | 5.76 | 240 |
| plain biped feet / hand | M2 vs forced M3 | 0.001 / 0.009 vs 0.68 / 0.03 | 0.001 vs 3.4 / 2.2 | 12.1 vs 24.4 (7.4) | 1350 vs 3604 |
| Rigify foot, IK start | M1 vs forced M3 | 0.09 vs 0.004 | 0.13 vs 0.06 | 0 vs 0 | **40 vs 896** |
| Rigify foot, FK start | M3 (M1 not built) | 0.73 | 1.5 / 0.5 | 10.8 (0.0) | 3033 |

What "rig IK would save in keys": 40 keys (two per range on the IK control) against 896 (M3 on the same IK scene), 22 times fewer, and the hold is exact at any time inside a frame; M2 saves 2.7 times on the plain biped (1350 vs 3604) and also holds exactly in between. The in-between keys' sub-frame drift on whole-frame keys alone was 1.69 mm max on the tentacle; **half-frame keys only where the held joint drifts more than 0.3 mm** (`HALF_FRAMES`) cut it to 0.76 mm and cost about 700 keys; LINEAR interpolation of the generated keys gave exactly the same drift (the error comes from the joint position being non-linear in the angles, not from the curve) and `auto_smoothing = NONE` made it worse (2.7 mm). The remaining 0.76 mm is at the quarter frames, which are not probed. M3 on the bipeds is the weak spot: 1-3 mm between frames and a doubled jitter (24 deg against 7): the solver picks slightly different knee / hip solutions on neighbouring frames; the IK holder does not.

M1 and M2 are what v5.8 had (they do not hold a tentacle: forced M2 misses 7-8 mm and cannot follow an edit of a bone outside its 2-3 bone chain: 103-107 mm after the 25 deg edit), now driven by the same refresh, with the collection `Puppet Contacts`; deleting the contact removes the empty, the constraint, the collection and the end keys (`t_m2.py`: after deletion all keys equal the state before the contact except the contact curve itself, playback change 0.0 mm).

## What is not met, and why

* **Outside-the-contact changes**: 14 mm before, 23 mm after the tentacle contact. Cause: every f-curve has continuous-acceleration handle smoothing, so adding keys inside the contact moves the handles of the keys next to it, and all keys more or less. Mitigation tried: the dirty range is two keys either side; alternatives (freezing the handle types of the neighbouring user keys, or `auto_smoothing = NONE` on the curves) change the user's keys / curve settings and were not done.
* **Tip catch-up after the contact** is 10-15 % faster than the animation's own step on frames 44-46 (the ease is 4 frames; raise `Ease out`).
* **30 ms slice**: kept on the tentacle (about 16-30 ms) and for M1 / M2; not on bipeds in M3 (one frame 70-170 ms; slices up to 290 ms, 897 ms on the plain biped in the direction-A run where a frame had two solver attempts). The finish step of a 200-frame job takes 113 ms in one slice.
* **M3 biped quality**: hold within 0.7 mm but 1-3 mm sub-frame drift and a jitter up to 24 deg (against 7 for the animation alone).
* **Rigify FK**: rig IK would hold it but the tool does not switch the limb to IK (not built: keying the switch, snapping IK to FK at the first frame and FK to IK on the last held frame with the ease-out); it needs the map's IK controls and pole, a no-jump measurement and the removal on delete.
* **Contacts that follow an object**: not built. What it needs: a pointer on the contact (object name stored next to the keys, e.g. a string property on the same bone or an object constraint target) set when the pin is made over an object's surface; the plant stored relative to that object on frame A (inverse of the object matrix at A applied to the derived plant, then evaluated at each frame); M1 / M2 parent the IK target empty to the object, M3 solves against the moving plant (the plant becomes a function of the frame in `pins_at`).
* **The stored place of a contact of a linked rig** (property on the armature object): coded in `dp_for`, never run.
* **Unreachable**: handled smoothly (miss follows the root, no stretch) and reported; a root that is short by up to 5 % of the height is allowed to give.
* **Ten-toggle test, unreachable test and off-key restoration** were run on the tentacle only; the bipeds got a, b, c1, d and the playback check.
* Locks lost their frame ranges (v5.8 had them).

## What a native C++ version would do better

* **Speed**: solve and keyframe writing in C++ with the depsgraph evaluating only the armature (no scene-wide `frame_set` per frame, which costs about half of the 14-18 ms per frame here); 0.1-1 ms per frame would make "3 frames per 30 ms slice" real and a 200-frame contact refresh instant.
* **Hiding generated keys in the Dope Sheet**: a "contact in-between" key type / channel filter that groups them in the contact's row (now: small diamonds on every control row).
* **Undo merge**: push the refresh into the step of the edit (now: not pushed, re-derived after undo / redo).
* Fixing the neighbour-handle coupling in the curve code (keys flagged as "cache" ignored by the auto-handle solve), which would give exact "nothing outside the contact changes".
* A real "cache" flag per key, instead of the key type plus a hash in an object property.

## Regression (`tests_headless.py`, both rigs, `tests\out\plain_v59`, `rigify_v59`, `cmp_headless_v58_v59.txt`)
Exit 0 on both. Against the v5.8 result files: plain 808 numeric leaves compared (time-like keys excluded), 149 differ, 3 only in v5.8; Rigify 840 compared, 364 differ. The solver is time budgeted, so runs differ from each other: v5.9 against v5.9 on the plain biped gives 108 differing leaves (`cmp_headless_v59_run_to_run.txt`); the differences are of the kind `3b_cancel_while_pending ... moved_before_cancel_mm 479 -> 515`, `8_switches ... 9.8837 -> 9.8847`, `10_detail flick immediate_joint_mm 84.8 -> 0.0` (timing of the first settle). The drag code is unchanged. The Rigify differences (e.g. `1_toggles_do_not_move/joint_deg 0.0408 -> 0.0317`, pin offsets 0.6587 -> 0.6602 mm) were not checked against a Rigify run-to-run baseline. Unchanged from v5.8 and not re-run: the v5.8 scripts in `tests\t58`, `tests\v57`, `tests\scripts` (they still describe ranges / holds / bake; `puppet_v57.py` keeps those functions). Drag anywhere = pull, Ctrl rotate, Alt twist, highlight fade, heavy-mesh fallback, normal posing wins, timeless pins without Auto key: code unchanged (the contact path only replaces the "ranges" branch of `check_pins` and `toggle`); the timeless pin path was exercised by the headless regression (toggles, pins across drags, cancel, switches).

## What is worse than v5.8
* Biped M3 solves cost 70-170 ms per frame (v5.8's bake cost the same per frame but only when you pressed the button); the refresh now runs by itself after every edit, and on a heavy rig that is a stall per slice.
* Locks (L / J / U) have no frame ranges any more.
* A contact changes the curves next to it (14-23 mm on the tentacle); v5.8's bake changed nothing outside range +- blend (0.0 mm).
* More keys than a v5.8 holder in M3 (the whole contact is keyed, plus half frames).
* The solver's root is pinned in position: a contact the chain cannot reach shows up as a miss instead of dragging the shoulder.

## Not tested
A real window (drawing of markers / text, sidebar layout, status bar text, `bpy.app.timers` at its real rhythm, `depsgraph_update_post` and `window.modal_operators` as the real handler sees them, Ctrl / Alt modal path, Dope Sheet with Only Show Selected); the linked / overridden rig path; rig IK from an FK start (not built); contacts to an object (not built); rotation contacts (`contact_rot` is keyed and read but no scene uses it); two contacts on one joint; the ten-toggle test on the bipeds; the hold over a 200-frame contact on the bipeds; the weight of `scan` on a 1000-curve production rig; arp / mixamo / cloudrig / rigcreator / quadruped files of the variety folder (the v5.8 launch tests were not repeated).

## Files
`code\puppet_v59.py` (new), `code\puppet_window.py`, `code\puppet_v57.py` (edits marked V59), `scenes\tentacle_wall.py`, `scenes\tentacle_wall.blend`, `scenes\tentacle_wall_plain_blender.blend`, `scenes\launch_tentacle_wall.json` (`launch_user_window.ps1 -Launch` copies the blend and keeps the action; `-DryRun` prints v5_9 paths), `tests\p59\` (`h59.py` harness, `t_a.py` a-c, `t_b.py` d-e, `t_c.py` f / methods, `t_g.py` cost, `t_i.py` timer by hand, `t_gen.py`, `t_m2.py`, `t_ui.py`, `t_h.py` plain-Blender playback, `plots.py`, `cmp_hl.py`), `tests\run59.sh` (runner), raw output `tests\out\`, logs `tests\logs\`, pictures `pictures\tip_distance_to_plant.png`, `tip_travel_per_frame.png`, `keymap_dopesheet_like.png`.
