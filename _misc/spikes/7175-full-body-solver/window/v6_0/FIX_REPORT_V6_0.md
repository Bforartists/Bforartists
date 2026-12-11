# Window edition v6.0 ("animation round") - fix report

Folder `<work>/window/v6_0\` (copy of v5.9, kit files replaced by kit v6.1 = `v6_1\code`, `KIT_FILES.txt` updated: automap, check_map, puppet.py, solver/solve_puppet.py changed; nothing in the kit edited). Headless only; nothing outside this folder written. All tests run on copies. Marker comments `# V60 (item N): why` in the window files; the new modules `code\puppet_v60.py`, `puppet_v60_build.py`, `puppet_v60_ik.py`, `puppet_v60_layer.py` replace `puppet_v59.py` (kept, unused).

## Overview

The refresh machinery of v5.9 is gone: no depsgraph handler, no timer, no scan, no "your key was adjusted". The animator's own puppet action (a drag released with Auto key, P/O pressed, Rebuild all) writes down the contacts around the acted frame; normal mode and playback change nothing (item 1 acceptance: 0 other curve values differ, all methods, tentacle and plain biped). Contacts are keys of a property on the bone (on = held from that frame, the **off key frame is the first free frame**); the place is read from the animation on re-entry (markers 0.0 mm). Three ways of holding were built and measured on the same scenes: **M2 IK holder** (Empty + IK constraint, long chains: IK over the whole chain), **M3 reduced in-between keys**, and the new **method L (separate NLA layer)**. **Not built: M1 rig IK with the automatic FK to IK switch, M2-long variant (a) Spline IK, the live-evaluation experiment (b), the six-step story D, the variety launch files and random undo/redo sessions of E.** Recommendation and numbers below.

## The model in ten lines

1. One way: puppet -> normal after the animator's own action; nothing runs in normal mode or on playback.
2. Contact = property keys on the bone (`contact`, `contact_rot`; locks `lock_stop`, `lock_rot`), constant interpolation. Held frames A..B-1 (B = off key frame; no off key: to the last key).
3. The plant is not stored: the joint's world place on frame A, re-read on entry (raw keys for L).
4. On entry: nothing is written to any action; the Contacts list shows method (grey) and "loose by N mm" (max distance from the plant over the range, if > 0.5 mm). (Method L alone rebuilds its own layer on entry, never the animator's action.)
5. Method per contact by one function (`Engine.choose_method`, `puppet_v60_ik.choose`): rig IK limb -> M1 (stub: not built, falls to M3); else armature editable + no other IK + chain free -> M2 (2-3 bones plain, 4+ long); else M3. `MECHANISM = "LAYER"` makes everything L.
6. A write-down rebuilds contacts whose range contains or borders the acted frame, those just switched, those that overlap them in time, and (L only) those whose raw keys changed.
7. Keys the animator makes by posing in the puppet: EXTREME (accepted by this build; an existing Generated key on the frame is retyped explicitly, Blender keeps the old type). Tool keys: GENERATED. After a write all keys are deselected except the new pose keys; keyed bones and the contact bones are selected.
8. A pose made in puppet mode is a key pose: acted frame unchanged (<= 0.15 mm in the tests), earlier key poses unchanged (<= 0.15 mm) except where a changed contact forbids it (M3 adjusts and reports).
9. Idempotent: the same write-down twice changes nothing (0 curve values differ: IK holder, M3 and the tentacle; layer: see below).
10. Sidebar: Contacts list (joint, frames, method, loose note, delete), Rebuild all (emergency), hold tolerance, legend, click badges, key list.

## Per item

| item | status | where |
|---|---|---|
| 1 one-way | PASS | handlers removed: `puppet_v60.register` (undo_post only forgets caches); write-down only from `Drag.finish` (`puppet_window.py` after the key write) and `Core.toggle`. Acceptance (`tests\p60\tA.py`, `tB.py`: rotate + `keyframe_insert` one bone with the tool inactive, write-down patched to raise): 0 other curve values differ on tentacle (4 methods) and plain biped (3 methods), constraints/layer present. VISIBLE effect differs by method, see item 8 |
| 2 re-entry | PASS with notes | `puppet_v60.reenter`; marker vs joint at first frame 0.0 mm (tentacle, all methods, also after retime +6; L 0.005 mm); "loose by" from `Engine.loose`: tentacle after a breakdown with in-between keys: 119 mm (frame 28) shown; with IK holder none (hold stays). The "foot roll 15 deg on the biped" test was not run; the tentacle breakdown (15 deg on t06) stands in |
| 3 how held | PARTIAL | M2 plain + M2-long (b) built (`puppet_v60_ik.py`), M3 reduced built (`puppet_v60_build.py:build_m3`), L built. **M1 not built** (stub raises, falls back to M3). **M2-long (a) not built**. Method text shown in the Contacts list |
| 4 what a write writes | PASS (tentacle, biped); one miss | acted frame 0.0-0.15 mm, earlier poses <= 0.15 mm (IK holder biped: acted frame at the off key up to 2.6 mm, see below). Idempotent: 0 differ for IK holder and tentacle M3; plain biped M3 0; layer 7 (tentacle) / 80 (biped) values differ on a repeat: the rebuild solves with different protected frames the second time (unresolved) |
| 5 key types, selection | PASS (build); selection not seen in a window | `Drag.finish`, `V60.set_pose_key_types`, `select_after_write`. EXTREME accepted by this build (counts: 910 extreme keys). Legend in the sidebar |
| 6 pin switch off bug | PASS | `V60.keyed_toggle`; matrix (tests\out\tD\tD.json) contact 34-42: before(30): on at 30 -> [30,42); first(34): removed; middle(38): [34,38); last held(41): [34,41); at 42 (the off key): turns it on again [34,open); after(45): second contact [45,open); after each press a pose leaves the state unchanged in all six. Two contacts in a row [34,40) [41,48): both built. The v5.9 bug came from "held through B inclusive": B is now the first free frame |
| 7 locks over time | PASS (keys); solves not measured | same mechanism; LOCK_JOINT on t07 20-30 gives `lock_stop` and `lock_rot` ranges; locks write nothing (0 generated keys); a lock on an end joint (tip) is refused by the kit rule (only PIN location) |
| 8 normal-mode editing | measured, see table 8 | `tests\p60\tC.py` |
| 9 keep | kept | drag, Ctrl, Alt, fade, overlays, heavy-mesh fallback, timeless pins, playback identical (0.0 mm with the add-on removed, all methods) |
| 10 out of scope | - | anchors that follow a moving object need: a target that is itself animated (the Empty keyed from the moving object's evaluated place, or a Child-Of constraint), plant = place relative to it |
| 11 mouse first | built, logic tested only | below |
| L layer | built and measured | below |

## Table A: tentacle wall (`tests\p60\tA.py`, raw `tests\out\tA_*\`), per method (one process each)

| | M2-long (b) plain IK over 12 bones, stiffness 0 | M3 reduced (tol 1 mm) | M3 dense (reference) | L layer |
|---|---|---|---|---|
| tip to plant, whole frames max / mean (mm) | 0.0008 / 0.0004 | 0.84 / 0.13 | 0.08 / 0.007 | 0.10 / 0.015 |
| tip to plant, quarter/half frames max (mm) | 0.0012 | 1.27 | 1.19 | 0.44 |
| keys written (generated in animator's action / in layer) | 4 / 0 (+1 constraint, 1 Empty) | 867 / 0 (dense whole+half would be 2346; 37 % of dense) | 2346 / 0 | 0 / 2601 |
| pop in / out vs animation (mm) | 15.6 / 88.5 | 15.6 / 78.5 | 15.6 / 78.5 | 15.5 / 88.5 |
| shape vs puppet's per-frame solve, mean / max over 15-39 (mm) | 5.9 / 31.0 | 0.17 / 1.5 | 0 | 2.6 / 31.0 |
| frame-to-frame jitter (max change of rotation step, deg) | 5.76 | 5.86 | 5.86 | 3.32 |
| animator's key poses preserved (max change by later write-downs, mm) | 0.15 | 0.11 | 0.11 | 0.11 |
| idempotent (curve values differing on repeat) | 0 | 0 after fix of the test (102 in the first-vs-rebuild comparison) | 0 | 7 |
| frames outside the contact vs animation (mm, > 6 frames away) | 0.0 | 33.7 (curve handles of the neighbours move) | 33.7 | 0.78 |
| playback in plain Blender with the add-on removed | identical, 0.0 mm | 0.0 | 0.0 | 0.0 |
| item 1 acceptance: other curve values differ | 0 | 0 | 0 | 0 |
| build time of the scene (9 write-downs) | 1.2 s | 5.3 s | 3.9 s | 4.9 s |

Notes. The pops: with the exclusive end the joint is held on 39 and the animator's pose at 40 is where the tentacle really is (the FK animation drifts 88-96 mm from the plant over the contact, because the root moves 0.45 m): the 88 mm is the step from plant to the animator's own pose at 40, not a glitch of the method (with M3 and anchor keys it is 78 mm). An ease-out of N frames would move the animator's key pose at frame 40, so none is made; the animator controls it by where the off key is. Layer: visible pose vs the puppet's solve 0.018 mm (target 0.01 mm: float32 quaternions), proven per build (`visible_vs_solve_max_mm` in `last_report`). **M3 reduced: the tolerance 1.0 mm is met on whole frames (0.84) but not on quarter frames (1.27); it keeps 37 % of the dense keys, not "few".** Dense does not hold better than the IK holder because it is a puppet solve (0.08 mm).

### M2-long decision
Only (b) was built as a prototype; (a) Spline IK was **not** built, so no comparison exists. (b) holds the tip to 0.001 mm with 4 generated keys, an Empty and one constraint, and it stays editable and moves with the rig keys on retime (item 8); its shape differs from the puppet's own solve by 5.9 mm mean and 31 mm max, with stiffness 0 (untuned; a stiffness search was not made). Say plainly: it is the better of what exists, **not good enough where the shape must equal the puppet's**; M3 reduced matches the shape (1.5 mm max) but drifts when the animator edits and costs 867 keys; method L has the same shape error as (b) (31 mm max: the 31 mm are at frames 14 and 40 around the contact, not inside) and no objects in the rig. (c) not tried.

## Table B: plain biped (hips moving; L foot 1-12, R foot 10-22, R hand 5-18; `tests\p60\tB.py`)

| | M2 IK holder (2-3 bones) | M3 reduced | L layer |
|---|---|---|---|
| hold whole-frame max, foot L / hand / foot R (mm) | 0.002 / 0.000 / 0.002 | 1.69 / 0.51 / 0.27 | 0.33 / 0.34 / 0.18 |
| hold sub-frame max (mm) | 0.002 / 0.001 / 0.002 | 2.0 / 1.6 / 2.8 | 0.81 / **9.6** / 4.4 |
| keys (generated in action / layer) | 80 (+3 Empties, 3 constraints) | 2250 | 0 / 6336 |
| acted frame changed by the write-down (mm, worst) | 2.6 (at the off key frame) | 0.05 | 0.07 |
| idempotent | 0 | 0 | 81 |
| jitter max (deg) | 7.4 | 9.9 | 33.2 |
| build time (the scene) | 4.3 s | 34.7 s | ~40 s |
| item 1 acceptance (other curves) | 0 | 0 | 0 |
| playback identical without the add-on | 0.0 | 0.0 | 0.0 |

Rigify (foot contact from FK and from IK): **not run**, because M1 is not built and M3 on Rigify was not measured in this round (kit solve 70-170 ms per frame, so a 20-frame contact writes in about 10-25 s). The biped numbers for L show its two weaknesses: sub-frame hold up to 9.6 mm on the hand (linear offsets between half frames; quarter-frame keys or Bezier not tried) and a visible-pose jitter of 33 deg (the held pose follows the hips motion which the animator keyed free of the hold).

## Table C/D/E

C (tentacle): item 1 and 2 above; item 6 matrix and item 7 as listed. D (six-step story on plain biped and Rigify): **not run as one script**; steps 1-3 and 6 are what `tB.py` does (poses and pins with several contacts, 0.15 mm key-pose change) and step 4 (retime +6, a breakdown) is `tC.py` on the tentacle. E: `tests_headless.py` ran to the end on plain and Rigify with kit v6.1 and the new window (`tests\out\plain60`, `rigify60`, `hl_compare_v59_v60.txt`): numbers differing from v5.9 (1152 values: 172 on plain, 1204: 359 on Rigify, timing values excluded) are in the sections carry modes, switches while dragging, fades, flicks, erratic (jumps up to 150 vs 101 mm on one case), and the pin-versus-marker section (slip after a chest drag 2.17 -> 2.36 mm; marker vs pin 0.0 both); they are what kit v6.1 changes (chest and hips rules, fade release, grab twist), I did not separate window effects from kit effects further. The six variety launch files, one contact made and removed on each, and the random undo/redo sessions: **not run**.

## Table 8: normal-mode editing (tentacle, `tests\p60\tC.py`)

| | IK holder (b) | M3 reduced | L layer |
|---|---|---|---|
| (i) retime +6 of all animator keys of frames 15-40 (pose, contact, influence, generated keys): hold at the new frames, before re-entry | 0.001 mm | 0.84 mm | **144 mm** (the layer stays at the old frames) |
| what else must be selected | nothing (the Empty is fixed in the world, its influence keys are in the rig action) | the generated keys of the contact | the layer is another action: not reachable from the Dope Sheet of the rig |
| after entering the tool (plant re-read at the new first frame, 0.0 mm moved) | 0.001 | 0.84 | 0.115 (rebuilt on entry, setting ENTER) |
| (ii) breakdown 15 deg on t06 at frame 28 in normal mode: hold | 0.001 mm (IK keeps it; mid-chain shape moved up to 55 mm) | 119 mm, "loose by 119 mm" shown on entry | 119 mm, rebuilt on entry (ENTER): none; before entry 119 |
| after the next puppet action | 0.001 | 0.7-0.85 | 0.066 |
| (iii) curve cleaning / Decimate | key counts per bone t06: 90 (animator) + 4 generated on t12 | 158 on t06 (68 generated on t12) | 90 |  
Blender's own Decimate/Clean was **not run** (needs a graph editor context here).

## Method L (layer)

Storage `<rig> Puppet Contacts` action (fake user, slot named after the object) on one NLA track `Puppet Contacts` (locked), strip Replace/Nothing, directly under the active action which is set to Combine (previous blend type remembered in the object property and restored when the last contact goes). **Maths (measured, not only read):** location/Euler: offset = T - U; quaternion: final = layer * anim, so offset = T * U^-1 (the other order was tried: wrong by 0.04 deg ~ 1 mm on the tentacle); scale: T/U. **The layer strip must be Replace**: with Combine on the strip the layer had about 1 % effect (measured); the animator's action Combine on top is what the test instructions described. Channels with no f-curve in the animator's action use the property default as base. Axis-angle bones are skipped (not tested). Proven: visible pose vs puppet solve 0.0 mm at the first build and 0.018 mm in later builds on the tentacle (target 0.01: not met, float32). The animator's action is never written by L: the only keys in it are their EXTREME keys and the contact keys (curve dump counts: 1030 animator keys before and after).
Keying a pose while the layer is present: the key is remapped by Blender (a visible-before / visible-after check: 0.02 mm), the write-down keeps frames the animator posed as they look (offset recomputed so that raw + layer = what they saw), and the contact is rebuilt around.
**L3 settings** (`puppet_v60_layer.SETTING`): "ENTER" (default; rebuilds dirty contacts when the tool is entered and after puppet actions; dirty = signature of the animator's keys +-2 keys), "ALWAYS" and "MANUAL" are in the code as values but **the timer for "ALWAYS" is not built**, and no sidebar control exists for the choice. Measured for ENTER: after a normal-mode edit inside the contact the hold stays wrong (119 mm) until entering the tool, after retime +6 the error is 144 mm until entering the tool and 0.115 mm after. For MANUAL/ALWAYS no numbers.
L4: `set_hold(core, on)` = mute of the track (not wired to a sidebar button); `merge(core)` bakes the visible result with the M3 fitter and removes the layer: **built, not tested**. Exporters: not run; from the docs a layer on an NLA track is exported only by exporters that bake NLA ("NLA strips" / "bake" options); the "Active action" mode of the glTF exporter would not contain the hold: so merge before export.
L5: if tracks exist the new one is appended on top (under the active action); tweak mode: the build raises with a message (code path, not tested). L2: library override and generated rigs: not tested (no objects are added, so nothing blocks it in principle).
Cost: file size per 100 contact frames about 0.1-0.3 MB layer data in Python JSON of keys: tentacle 2601 keys = 90 kB file delta; plain biped 6336 keys; NLA evaluation with the layer 0.19 ms vs 0.113 ms per frame (plain), 0.100 vs 0.076 (tentacle) in the headless loop; with 2000 dummy keyed channels 0.42 / 0.33 ms.

### Side-by-side and recommendation
| | L layer | M1 rig IK | M2 IK holder | M3 reduced keys |
|---|---|---|---|---|
| plays anywhere without the add-on | yes (NLA) | would | yes (constraint + Empty) | yes |
| touches the animator's action | never | would (IK control keys) | influence keys + end keys | generated keys, may correct a key |
| hold, whole / sub (tentacle, biped hand) | 0.1 / 0.44 mm; 0.34 / **9.6** mm | not built | 0.001 mm | 0.84 / 1.3; 0.5 / 1.6 mm |
| normal-mode edit inside the contact | wrong until rebuilt | - | holds | drifts |
| retime | layer stays: wrong until entry | - | follows | follows if selected |
| rig objects added | none | none | Empty + constraint per contact | none |
| generated or linked rigs | works (not tested) | works | blocked (generated) | works |
| write time biped contact | 40 s / 10 contacts frames | - | 4 s | 35 s |
Recommendation: **IK-first stays the default** (M2 for chains on editable rigs: exact hold, keeps working while editing, instant, followed by retime), **M3 reduced for generated/linked rigs**, **L as an opt-in mechanism** until the sub-frame error (9.6 mm), the repeat differences (80 values) and the missing "ALWAYS" timer are fixed; L is the only one that leaves the animator's action untouched, which is what the user wanted for editing, but without a rebuild-on-edit policy it shows a stale hold, which is exactly the feeling the user does not want. One mechanism everywhere (L) with M1 as optimisation needs those three fixes first.

## Cost model (a) (`tests\p60\tF.py`, headless, ms)

| | tentacle (13 joints, 12 bones, 0 constraints) | plain biped (30 joints, 25 bones) |
|---|---|---|
| (i) frame_set (depsgraph evaluation of the rig) | 0.08 | 0.11 |
| (ii) puppet solve per frame (`solve_at`, up to 3 passes, drag emulation) | 13-63 | 15-22 (Rigify earlier measured 70-170) |
| (iii) one write-back + rig evaluation | 0.06 | 0.06; the solver does about 5-40 of them per frame; the dominant cost is the solver in Python, not the evaluation |
| (iv) key writing: 20 keys + remove | 0.13 | 0.18 |
| NLA with / without layer, per frame | 0.100 / 0.076 | 0.189 / 0.113 |
| 2000 extra keyed channels: frame_set; rebuild_all | 0.33 vs 0.10; 3.4 s vs 2.4 s | 0.42 vs 0.19; 1.4 s vs 2.3 s (noise) |
| dirty scan (signatures) with 2000 extra curves | 3.6 | 5.2 |
| layer keys per 100 contact frames | 616 | 11289 (30 joints with many changed channels) |
Scaling: evaluation grows with bones and constraints (not measured beyond Rigify-size rigs), the solve with joints in the puppet and iterations (Python), key writing and `take_out_generated` with the number of f-curves (linear scan of all curves: the 3.4 s). Rebuilding only dirty spans: one contact of 19 frames = 2.4 s (tentacle) / 2.3 s (biped) against the whole animation. **Estimate, not measured:** a native C++ version drops the Python overhead and the extra frame_sets of the sampling (guess: 5-20x faster solve per frame) but keeps the rig evaluation per frame: on heavy rigs (hundreds of bones, constraints) the evaluation term, which is 0.1 ms here, will dominate. Experiment (b) "live evaluation": **not built**; from the numbers a live solve of 15-70 ms per frame in Python would not play in real time, 30+ fps needs the native solver.

## Item 11 (mouse first)

Built in the window (`puppet_window.py`, marked V60 item 11): hint line; keymap `puppet.toggle` on `LEFTMOUSE DOUBLE_CLICK` (the keymap path; the fallback timer was **not** built); `puppet.context_menu` on `RIGHTMOUSE PRESS` (passes through on empty space) calling the menu `PUPPET_MT_joint` (a menu, not a pie: a pie has 8 slots but two of ours are conditional and the contact lines are text); operators `puppet.toggle` and `puppet.contact_delete` with the joint name; badges (`badge_rects`, `badge_at`, `badge_click`, `_draw_badges`, setting *Show click badges*, hit areas 18 px at scale 1, 2 px apart, starting 24 px from the dot, one row for the hovered joint only). Tested headless (`tests\p60\tE.py`, no real modal events, no drawing): the operator that a double-click calls writes exactly one curve (`contact`) and no other (tentacle, biped); menu operators change exactly the chosen state (plain biped: pin rotation, lock stop, lock rotation each add one kind; lock joint toggled both off as both were on); badge geometry (front view, 700 px character): on the plain biped at scale 1 a row covers another joint's dot in 20 pairs and rows overlap in 29 pairs (31 / 48 at 1.5), so one row for the hovered joint is necessary and is what is drawn; the tentacle projection of the test was invalid (a joint far away), so no number for it. Smallest joint distance on the biped is 0 px in the front view (joints behind each other). **Undo of each action as one step: not run** (`ed.undo` needs a window context in background). Never run: real DOUBLE_CLICK events in the tool keymap, the grace zone timing, the fade of the row (the highlight fade is not reused: the row appears at once).
Native version: real gizmo buttons (a gizmo group per joint with buttons drawn in the gizmo system, hit-testing and tooltips from Blender) and Tool Shelf tools (a "Pin" tool and a "Lock" tool with their own keymaps) instead of an overlay drawn in a draw handler and hit-tested by hand.

## What is not met, and why
* M1 (rig IK with automatic FK to IK switching), M2-long (a), cost-model (b), six-step story D, variety launch files, random undo/redo sessions, Rigify measurements, undo of item 11 actions, Decimate/Clean test: **not done** (time).
* L: 0.018 mm instead of 0.01 mm; sub-frame hold 9.6 mm on the biped hand; the idempotence differences (80 values on a repeat); "ALWAYS" timer, sidebar setting for the policy, merge button and hold toggle button not wired.
* M3 reduced: 1.27 mm on quarter frames; 37 % of dense keys on the tentacle; 35 s to write 3 biped contacts; the animator's curves outside the contact move up to 33 mm (neighbour handles).
* IK holder: the acted frame at the off key changes by up to 2.6 mm on the biped (the end key at the last held frame alters the auto handles of the next key); long-chain shape 31 mm off the puppet's solve; foreign IK chains and overlapping chains fall to M3.
* Key-pose frames beyond a contact: a pose made by the puppet keys only the controls it changed; later keys change the interpolation of the others (all methods, kit behaviour).

## What is worse than v5.9
The one-way model takes away the automatic refresh: after a normal-mode edit inside a contact, a hold made with in-between keys or the layer is stale until the next puppet action or entry (v5.9 repaired it in the background): chosen by the user, but visible as 119 mm loose in the tests. Contact end moved to "first free frame" (B), so a contact "34-42" of v5.9 is now 34-41 held. Rebuilding 3 biped contacts with M3 takes 35 s. Old test scripts under `tests\p59`, `tests\v57`, `tests\t58` still point to modules that are not used.

---

# Second pass (marked `# V60b` in the code)

Order followed: decisions, P1, P2, P3, P4, P5, P6 (partly), P7 not started. Everything headless; raw output in `tests\out\` (`tA_*`, `tB_*`, `tC_*`, `tG`, `tH_*`, `tI_*`, `tJ_*`, `tK_*`, `tL_*`).

## Decisions taken
* **What you see is what is keyed** (`puppet_v60.key_seen_pose`, called from `Core.toggle` before the contact keys change): switching a contact ON or OFF in the tool writes the pose on that frame as EXTREME keys on the joint's chain bones (OFF: the held pose from the puppet solve, IK holders muted while solving; ON: the pose as it is). Measured on the tentacle (`tests\p60\s7.py`, no pose after the switch): step into the off frame 2.7 mm with in-between keys (was 78 mm), but still 70 mm with the IK holder and with the layer: in that scene the root is moved and keyed on frame 40 after the switch, and the tip follows the root by the animator's own 7 cm (the keyed seen pose is made before the root move). So the pop at B is now only the animator's own motion; it cannot be shown to be zero with this scene order. If the animator moves the off key in the Dope Sheet, the seen-pose key is on the same bone and the same action, so selecting the bone's keys moves it with the contact key (retime +6 test: all three methods hold at the new frames: IK holder 0.001 mm, in-between 0.84, layer 0.115 after entry). The IK holder's influence is now three constant steps (0 on A-1, 1 on A, 0 on B, no ramp, no end key at the last held frame), so a retime that selects the contact keys moves the influence with them (before: the key on the last held frame stayed behind: 52 mm loose after a +4 retime on the biped).
* **Rebuild policy** (sidebar "Contacts hold": rebuild after puppet actions and on entering the tool (default) / also after edits in normal mode / manual): `puppet_v60.set_policy`, `_timer_always` (debounced: two quiet ticks with the same dirty signature, never while playing, a modal operator or a drag, one contact and what overlaps it per tick, only the layer is written). Test `tG.py`: breakdown in normal mode: hold 87.8 mm before the ticks, 0.064 mm after 3 ticks, 0 animator curve values changed by the ticks.
* **Sidebar choice "How contacts are held"**: Layer (default) / IK when possible / In-between keys. Layer is the default because P1 (i) and (ii) pass; speed (iv) and accuracy (iii) do not (below).

## P1: method L to "one mechanism" quality
| | before | after | target |
|---|---|---|---|
| sub-frame hold (quarter frames), biped hand / foot R / foot L | 9.6 / 4.4 / 0.81 mm | **0.25 / 0.25 / 0.82 mm** | <= 1 mm: pass |
| sub-frame, tentacle | 0.44 | 0.25 | pass |
| repeat write-down, curve values differing | 3 (tentacle) / 80 (biped) | **0 / 0** | 0: pass |
| accuracy visible vs solve | 0.018 mm | 0.016-0.018 mm | 0.01: not met (float32 quaternions) |
| rebuild time, tentacle scene (9 write-downs) | 4.9 s | 6.1 s | - |
| rebuild time, biped scene (14 write-downs, 3 contacts) | 41 s | 56 s | "feels automatic": **not met** |
Cause of the 9.6 mm: not the quaternion sign and not Bezier (Bezier was worse, 12.1 mm): linear interpolation of offsets over half a frame while the hips and the pinned arm move fast; whole-frame keys + half-frame keys everywhere gave 0.07 mm but doubled the time (79 s). Fix: keys on whole frames, the middle of a frame is probed (hold distance, no solve) and solved and keyed only where the hold would be more than 0.25 mm off, then quarter frames the same way. One quaternion hemisphere (w >= 0) for all offsets. Repeat changes: every frame's inputs (the animator's own pose, pins, locks) are hashed; a group whose hashes did not change is skipped; the hash of the protected pose itself had been the ratchet (our own output differed by 0.018 mm every time) and is not an input any more.
Profile (biped scene, cProfile): 951 `solve_at` calls = 69 of 76 s (73 ms each, under the profiler); inside them the kit's Gauss-Newton `solve` (4688 calls, 43 s) and 3 passes of drag/settle/polish; evaluation (`frame_set`, `joint_world`) about 9 s; key writing negligible. Not helped: one solve pass instead of three (55 s, no gain, hold 0.42 mm), the hash skip (it only skips when nothing changed). **A frame-wise partial rebuild (re-solve only frames whose hash changed) was written and gave wrong holds on frames it did not touch (12.9 mm on tentacle frames 16-21): switched off (`partial = False`), cause not found.** Warm start from the previous frame was not tried (the kit API starts from the rig's pose; an own start would need the kit's session API). So the speed target is not met; the honest number is about 4 s of solving per write-down on the biped, 0.7 s on the tentacle.
(v) built and tested (`tG.py`): "Contacts hold on/off" (mute of the track): tip drift 88.0 mm with the hold off, 0.099 with it on; "Merge contacts into my keys": layer removed, blend type restored, hold 0.064 mm, but the reduced fit did not converge in its 40 iterations and **fell back to dense keys (2346 keys)**; so merge is exact but not reduced on this scene.

## P2: M1 on Rigify (`puppet_v60_ik.build_m1`, `tests\p60\tH.py`)
IK start (all four limbs in IK): contact on foot_L 1-12, method chosen RIG_IK, hold **0.005 mm** whole and sub-frame, 3 generated keys (IK control at the first and last held frame, the first CONSTANT), built in 0.9 s, playback without the add-on identical. **FK start is not built**: `build_m1` raises "the limb is in FK on frame N: the automatic FK -> IK switch is not built" and the contact falls back to in-between keys (0.73 / 0.84 mm, 240 keys, 9.5 s) or, with the layer, 0.19 / 0.27 mm (468 layer keys, 4.7 s; visible vs solve 0.35 mm on Rigify). What the FK start still needs: on the first frame snap the IK control and the pole to the FK pose (the kit's `capture_base` "virtual" write for a flipped limb does this inside a drag; here it has to be called outside one), key the switch property to IK there (constant, GENERATED), key the IK control at the plant, on the last frame snap the FK controls to the IK pose and key them and the switch back, remove all of that with the contact; the jump at both switches must be measured over all joints.

## P3: the six-step story (`tests\p60\tI.py`, plain biped, left foot / right foot, 40 frames)
| step | layer | IK holder |
|---|---|---|
| 1 pin left foot (small drag first) | hold 0.34 mm | 0.001 |
| 2 hips over keyed poses | 0.53 | 0.002 |
| 3 unpin left at 12, pin right 12-21, move on | left 0.53, right 0.15 | left 0.002, **right 24.8 mm** (the holder's 3-bone chain cannot reach after 0.28 m of hips travel; the puppet solve and the layer do) |
| 4 leave the tool: foot roll 15 deg at frame 8, move keys of frames 12-22 by +4, one curve handle edited | 259 curve values differ (the edits); layer untouched; hold now stale: left 19.9 mm, right 173.9 | 263 differ; stale: 8.7 / 52.4 |
| 5 re-enter | contacts at the new times [1,16) and [16,26); animator curve values changed by entering: **0**; holds after entry 0.30 / 0.42 mm (layer rebuilt on entry); marker vs joint 0.033 mm | 0 changed; holds 8.7 / 52.4 mm, "loose by 8.74 / 52.36 mm" shown; marker 0.0 |
| 6 two more poses with pins on/off | earlier key poses changed up to **13.6 mm** (frames 12 and 18, the ones moved in step 4), new holds <= 0.86 mm; repeat rebuild: layer keys 4015 -> 4015 -> 4015 (no growth) | earlier poses 13.7 mm too; left 13.0, right 38.8 mm (still stale), generated keys 20 -> 75 -> 75 |
The 13.6 mm on earlier key poses in step 6 is a step 4 effect (the animator retimed the keys, the visible pose they had at those frames came from the old layer): not a failure of "preserved", but it is a visible change, said plainly. Build time of steps 1-3: 44 s (layer), 1.7 s (IK holder). Rigify: foot contact tables with L and M1 above (P2); the full story D on Rigify was **not run**.
IK holder side effects found here: its hold fails when the chain cannot reach (24.8 mm, 38.8 mm). Not reported by the tool yet beyond "loose".

## P4: regression
* Six variety rigs (`tests\p60\tJ.py`, launch map and blend of each launch file): prepare 0.02-0.03 s, joint drag ok on all six, one contact made with the layer (frames 3-12, root moved at 12) and removed: hold 0.006 (mixamo), 0.012 (cloudrig), 0.05 (rigcreator), 0.63 (arp), 0.73 (quadruped), **3.76 (tube, the root moves 15 cm: out of reach)**; after removal the NLA track is gone and the action blend type is back to what the rig had (REPLACE on arp and rigcreator, COMBINE on the others); the animator curve values differ from before the contact by 27-660 values on every rig: these are, by design, the seen-pose keys the switch writes on frames 3 and 12 (EXTREME) plus the animator's own moved root key; not separated by key type. **Skin drag: not run (needs a mouse ray in a window). Undo and the random undo/redo sessions: not run** (`ed.undo` has no window context headless; the tool's own undo path uses `ed.undo_push` which is not callable without one either).
* Kit effects vs window effects (`tests\out\hl_kit_vs_window_plain.txt`, plain only; Rigify not repeated): v5.9 window on kit v6 vs v6.1 = **208** differing values (kit effect); v5.9 window on kit v6.1 vs v6.0 window on kit v6.1 = **155** (window effect); the same sections move both ways (flick, carry modes, fades, pin-vs-marker slips of 0.2 mm), several are timing dependent; run-to-run noise was not measured here, so the 155 are an upper bound.

## P5: live evaluation experiment (hidden, `puppet_v60_live.py`, `tests\p60\tK.py`)
| | tentacle | plain biped |
|---|---|---|
| frame_set loop, ms per frame, off / live | 0.079 / **26.9** | 0.12 / **17.3** |
| solve per solved frame (ms) | 53 | 34 |
| hold: raw / live (max mm over the contact) | 41.6 / 0.091 | 99.0 / 0.013 |
| scrub order (sequential vs random) max joint difference | **0.0000 mm** | 0.0000 mm |
| a file saved in this state in plain Blender (no handler) | the raw animation: 41.6 mm / 99.0 mm off | same |
Playback of live evaluation is 17-27 ms per frame: not real time in Python (about 40-60 fps would need under 20 ms for the whole frame; the tentacle is at the limit, a Rigify biped is slower), and it is history-free (0.0 mm scrub difference). Rigify not measured. **Not determined:** what a normal-mode key stores (the test bone was one the solve does not move, so live and raw were equal: inconclusive; by construction the handler writes into the pose-bone properties, so `keyframe_insert` stores the corrected pose, not the raw one: untested), and what a render sees (the Workbench render crashed the headless GPU driver; a Cycles 1-sample render ran but my probe was constant over frames: inconclusive). Conclusion from what was measured: live is never stale and stores nothing but costs 17-27 ms at every evaluated frame and shows the raw animation anywhere else; the layer plays anywhere at 0.1 ms but needs rebuilding (0.7-4 s per write-down); **both together** (live for the frame being edited, layer rebuilt lazily and on save) is the only combination that gives never-stale editing and plain-Blender playback, but it needs the layer rebuild to be fast first.

## P6: item 11 leftovers
Not done: the tentacle badge geometry test is still the invalid projection (a joint position of 5e7 px: the test script, not the rig; needs a proper camera stand-in), the double-click fallback timer (the keymap `DOUBLE_CLICK` path only), the badge fade (the row appears at once). Needs a real window: every modal event (double-click in the tool keymap, right-click menu on a skin section, the badge click without starting a drag, the grace zone, hover fade), the GPU drawing, UI scale 1.5 on screen, undo of each action. **P7 (Spline IK): not started.**

## New pictures
`pictures\v60_key_map_per_bone_and_method.png`: the animator's action only, key type per bone and frame. Generated keys inside the animator's action: layer **0**, IK holder **3** (the end key), in-between keys **867**.

## Worse than in the first pass or open
* The layer rebuild got slower in the scenes (56 s for the biped, was 41 s) because it keys more half and quarter frames where the hold needs them; the price of the sub-frame fix.
* The partial rebuild is off: any change in a group rebuilds the whole group.
* The animator's "hold off" mute of the layer is switched back on by the next write-down.
* `key_seen_pose` adds EXTREME keys on the chain bones at every switch: more keys in the animator's action (tentacle 910 -> 960 extreme keys), by decision.
