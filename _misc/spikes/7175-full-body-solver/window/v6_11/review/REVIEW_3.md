# Puppet Pose v6.11: third review, the polish pass (read only)

Scope: `v6_11_polish` against `v6_11_merged_base`, `code/` and the root `.sh` files. `__pycache__`, logs, screens, tmp, session and anim_out were ignored. Diffs were taken with CRLF ignored, because `c_input.py`, `look.py` and `puppet_window.py` were converted to CRLF (see N1). New files were read in full: `v611_gestures.py`, `v611_keys.py`, `v611_release.py`, `v611u_test.py`, `v611h_test.py` and `v611l_test.py`. Nothing was run. The test numbers quoted below come from the pass's own logs (`v6_11_polish/logs/final_u_*.txt`, `final_h_1.txt`, `final_h_2.txt`). Line numbers refer to the files in `v6_11_polish/code`.

## Overview

The UI removals are real: no `.prop()` of a removed property is left anywhere in the code (grep). The internal defaults still reach the solver: soft limits 0.5 is applied at start (`puppet_window.py:2149`), the solver is Puppet, the carry mode is rigid. Shift = Fine is jump-free on body moves; the logs show clean 4:1 steps. The tool adds and changes no keymap items or preferences outside its own tool keymap. The K1 hold key is done in one undo step and does what it says on a never-keyed channel.

The weak part is **Release Blend (K3)**:
- The bake and the live view disagree in three ways.
- The blend overrides the animator's own key poses by default.

The **gesture detection (H2)** reads the wrong keyconfig, so a user-customised keymap is never seen. The H test can't catch that: it uses the detector's own prediction as the expected result.

## Blockers

**B1. Release Blend: the bake writes something different from the live view, silently**
- Where:
  - `puppet_v60_layer.py:178-180` (group merge), `:230-231`, `:254`, `:257` and `:309` (clear and neutral keys)
  - `:394-406` (`signature`)
  - `v611_release.py:14-16` and `puppet_window.py:1243` (where the length is stored)
- (a) **Neighbouring contacts wipe each other's release keys.** Groups still merge when `a <= e + 1`. Each group now writes a neutral key at `lo = a - 1` and clears `[lo, hi]` with `hi = e + N + 1`. A second contact that starts inside the first one's release window therefore clears the first one's release offsets and writes a neutral key over them.
  - Scenario: left foot planted 10-20, right foot planted 23-35, N = 3. Group 2 clears 22..36 and keys neutral on 22. The left foot's release keys on 22 and 23 are deleted.
  - In plain Blender (and in the saved file), the left foot snaps out on 22. The live view blends it 2/4 and 1/4. The hips' offset is cut at 22 too.
- (b) **Old keys survive when N is lowered.** `EASE[0]` is set to the current length before the old range is cleared (`:176`, then `:254` and `:257`).
  - Scenario: bake with Release Blend 6, then set it to 3. The rebuild clears only up to `e + 4`. The old non-neutral offsets on `e+5`, `e+6` and the old neutral key on `e+7` stay.
  - The foot moves back towards the plant on `e+5`..`e+6` in plain Blender. The live view never shows this, because the layer is muted while posing.
- (c) **The length is not part of what makes a bake "out of date", and it is not saved.**
  - `signature()` hashes the animator's keys in `[a-1, e+1]` plus the two neighbour keys. It does not include N, and it does not include animator keys on `e+2`..`e+N`.
  - `release_blend` is a WindowManager property. Those are never written to the .blend (`lib_id.cc:2970`: "ID_WM's id->properties are considered runtime only").
  - Scenario 1: open a v6.10 file that was baked with a hard cut. The live view now blends, the sidebar still says baked and up to date, `bake_on_leave` does not re-bake, and the file plays the cut in Blender.
  - Scenario 2: set N = 6, bake, save and reopen. N is back to 3, and the live view no longer matches the bake.
- Fix:
  - Merge groups on `a <= e_prev + N + 1`, or give each contact's release window to exactly one group.
  - Clear with `max(old N, new N)`. Store the N that was used in each `rec`.
  - Put N into `signature()`, and widen its window to `e + N + 1`.
  - Store Release Blend in the file (scene, armature or per contact), not on the WindowManager.

**B2. Release Blend overrides the animator's key poses by default, live and in the bake**
- Where:
  - `v611_release.py:5-8` and `:61` (every control is mixed with weight w)
  - `puppet_v60_layer.py:199` (protection is skipped in the release window)
  - `puppet_window.py:1243` (default 3)
- RV60 finding 1 set up the rule "a key frame keeps the pose the animator made". This pass turns it off on frames `e+1..e+N`. A key the animator sets on the first free frame shows only 1/4 of its offset: `w = 3/4` toward the held pose. The bake writes the same blend into the layer.
- The pass reports this as an open problem, but ships it switched on by default. That changes every existing file that has a contact release.
- Scenario: the contact ends on 20 and the animator keys the foot lift on 21. On 21 they see the foot 75 % back at the plant, in the tool and in plain Blender. Re-keying 21 does not help, because their key is the input to the blend.
- Fix (pick one before the default stays on):
  - Weight 0 on frames where the animator has a key on a control of the released chain, with the ramp running between the last held frame and that key.
  - Or default 0 until the user decides.

## Should fix

**S1. Gesture detection does not see a user-customised keymap (question 4)**
- Where: `v611_gestures.py:38`, `:50`, `:57-60` and `:68`.
- (a) It scans `wm.keyconfigs.active`, which is the preset (`rna_wm.cc:2881`, "Active key configuration (preset)"). The user's edits from Preferences > Keymap live in `keyconfigs.user`, and so do items they switched off. Add-on keymaps (`keyconfigs.addon`) are ignored too.
  - Scenario: the user rebinds orbit to Ctrl + left button. The scan still reads the preset, so `rotate` stays "live". The tool takes Ctrl + left drag, and the user's orbit does not work inside the tool.
  - The reverse case: the user switched off Industry Compatible's Alt + left orbit. Twist is still reported as lost.
- (b) `bool(kmi.ctrl)`, `alt` and `shift` are ints in `[KM_ANY=-1, KM_MOD_HELD]` (`rna_wm.cc:3246-3248`), so `bool(-1)` is True. An item with `ctrl=ANY, alt=1` (an Alt orbit that ignores Ctrl) is read as "Ctrl+Alt", and twist is not detected. `hyper` and `key_modifier` are not read at all.
- (c) The cache key is `(keyconfig name, emulate, modifier, select_mouse)`, and a refresh happens only at tool start. Editing the keymap while the tool runs is never seen. This also contradicts "never from the keyconfig's name": the cache depends on it.
- Fix:
  - Scan `keyconfigs.user`, then `keyconfigs.addon`.
  - Treat modifier value -1 as "matches both", and include `hyper` and `key_modifier`.
  - Refresh on every tool start, and also when Preferences is closed. Or hash the relevant items instead of the name.

**S2. `puppet.context_press` can lock the viewport, and it kills every right-drag on Blender keymaps**
- Where: `puppet_window.py:1908-1925`, keymap item `:1752`.
- The modal returns RUNNING_MODAL for every event except a right release, a move of more than 6 px, and Esc. While it runs it swallows keys, the wheel, timers and other buttons, Ctrl+S included.
- Scenario: right button pressed, Alt+Tab to another program, button released there. If Blender never gets the release, the viewport stops reacting until Esc, and nothing tells the user to press Esc.
- The 6 px threshold is not scaled and ignores Preferences > Input > Drag Threshold.
- On Blender keymaps the press is always eaten. Right-click-select users lose right-drag (tweak, box select) inside the tool, and nobody gets Blender's Pose context menu any more: G3 also replaced it over empty space.
- Fix:
  - Pass through everything that is not a mouse move or the right button.
  - End on any other button press and on `WINDOW_DEACTIVATE`.
  - Use `WM_event_drag_threshold`, or `prefs.inputs.drag_threshold_mouse` times the UI scale.
  - Put a "Pose menu" entry into the empty-space menu.

**S3. Straighten with Backspace: no undo step and stale state when Auto key is off**
- Where: `face_bridge.py:122-125`.
- The `update` / `undo_push` / `op.P` / `S["bend"] = None` / redraw tail was moved inside `if use_keyframe_insert_auto`. Before this pass it ran always (merged base, same function).
- Scenario: Auto key off, Bend mode with a face candidate under the mouse, Backspace (`face_bridge.py:78`). The curve values are zeroed with no undo push. The next Ctrl+Z undoes the previous step together with the straighten. Redo brings back the previous step without the straighten. `op.P` and `S["bend"]` stay stale.
- Fix: put the tail back outside the `if`.

**S4. K2 keys fewer channels, but nothing checks that the holds still hold, and the bake tolerance was tightened to hide the drift**
- Where:
  - `puppet_v60.py:416-427` (`needed_controls`) and `:458`
  - `puppet_v60_layer.py:16`, `:206` and `:208`
  - `v611u_test.py:415-424`
- The pass's own comment at `puppet_v60_layer.py:206` says "with the narrower P keys of K2 the raw legs drift 0.3 to 0.8 mm at unrelated key frames". The answer was to tighten key-frame protection from 1 mm to 0.1 / 0.2 mm, not to key what the hold needs.
- Effect of the tightening: every animator key frame whose raw contact is 0.1-1 mm off (now common, because of K2) is no longer protected. It is solved, and the solve can move hips and spine, not only the foot. So the bake now changes animator key poses it used to leave alone. Nothing measures how far the rest of the body moves there.
- RV66 D1 (`puppet_v60.py:455-457`) measured the case K2 brings back: an OFF press keyed only on the chain left the quadruped's other front paw 159 mm from its keys, and caused a 206 mm jump into the off frame. The new docstring says the hold only moves the path to the root. No quadruped is in the test set, and carry modes "hang" and "room" also move controls that are not on the path.
- On Rigify the K2 list includes `DEF-foot.R`, a deform bone (logs): a key on a constraint-driven bone.
- Fix:
  - Key the controls the live solve actually changed on frame f: the diff of the snapshots before and after the solve, above a threshold. Don't derive them from topology.
  - Add a check after P / O that measures every held joint, without the bake, on the frames around the switch, on a quadruped and with carry mode "hang".
  - Measure the largest change of a non-contact joint on key frames that are newly unprotected.
- The 0.2 mm second test is described as chosen so the bake does not stall at 64 % (`:206`). That is a tuning value, not a rule (see P3).

**S5. The Crisp outline: fills whole triangles where the weight is exactly 0.5, and ignores the section fade, tint and gizmo opacity**
- Where: `look.py:29-31` and `:60`; `puppet_v57.py:167` and `:171`; `puppet_window.py:1733-1734`.
- (a) `d = abs(w - 0.5) / max(fwidth(w), 1e-5)`. On a triangle whose three vertices are all 0.5, `fwidth = 0`, so `d = 0` and `cov = 1`: the whole triangle is painted in the outline colour. Body sections use the skin weight as alpha (`puppet_v57.py:167`), and a 0.5 / 0.5 split between two bones is the most common hand-painted weight.
  - Scenario: Crisp on, a manually weighted elbow. Hovering the forearm shows solid blocks instead of a line.
  - A plateau near 0.5 with a tiny gradient gives a fat band the same way.
- (b) For body sections, the hover fade, the tint strength and the gizmo opacity go into `u_gain`. `u_fade` is always 1.0 (`puppet_window.py:1733` → `puppet_v57.py:171`), while the outline uses only `u_lop` × `u_fade`.
  - So the outline appears at full strength the moment a section starts to fade in, and stays at full strength while the fill fades out.
  - It also ignores Tint strength and Gizmo opacity: at gizmo opacity 0.1 the line is still full.
  - Pin and lock tints get full lines too.
  - The claim "follows the Highlight opacity and the fades" holds for face patches only.
- (c) The width is `0.75 * max(0.8, ui_scale)`. It ignores `preferences.system.pixel_size` (HiDPI, Retina), so on a Retina display the line is 0.75 logical px, half the intended width.
- (d) Cost is negligible: one `fwidth` and a smoothstep. The push constants grow to 96 bytes, under the 128 byte Vulkan limit. `fwidth` is fine on Metal and Vulkan. Where triangles meet, the gradient changes, so the width changes a little; that is acceptable.
- Fix:
  - Multiply by `step(1e-4, fwidth(w))`: no line where there is no gradient.
  - Take the outline alpha from the same factor as the fill (`u_gain` normalised, or pass the section fade into `u_fade`).
  - Width = `0.75 * ui_scale * pixel_size`.

**S6. Fine on rotate and twist is not 0.25: the dead zone eats the slowed travel**
- Where: `puppet_window.py:887-889` (the dead zone is measured in raw pixels, `ROT_DEAD_PX = 17`) together with `:931-937` (`_vmouse`).
- With Shift held from the start, the first 68 real px of a Ctrl or Alt drag do nothing.
- The logs confirm it. Ratios Fine / plain:
  - twist: 0.04, 0.10, 0.16 and 0.05
  - Ctrl rotate: 0.32, 0.35 and 0.47
  - against 0.25 for moves.
- Fix: measure the dead zone on the virtual mouse, or count the dead zone in raw pixels and scale only the travel after it.

**S7. Ctrl rotate barely turns the forearm on three rigs, and the loosened check hides it**
- Where: `v611u_test.py:223`.
- The same 60×40 px Ctrl drag gives 14-25° on the body_* rigs, but 0.2° (biped_light), 0.4° (biped_heavy) and 0.6° (mixamo_light). Alt twist on those rigs gives 2°, against 11-17° elsewhere.
- Either the drag rotates another control than `map["fk"][farm]["control"]`, or Ctrl rotate is nearly dead on these rigs. A threshold of `plain > 0.15°` puts the check at noise level.
- Fix: find which control moves (diff every control's rotation). Then assert a minimum plain angle (for example 5°) and a ratio of 0.25 ± 0.1.

**S8. Release Blend costs about three solves per release frame during playback**
- Where: `v611_release.py:41`, `:59` and `:64`.
- Each frame in a release window does `solve_at` for the other contacts, then the stretched solve, then the re-pin solve. With N = 3 and several contacts per shot, that is 9+ extra solves per loop on first play. The cache helps only on later loops. Nothing measures it.
- Fix: measure the playback frame time over a walk cycle with N = 0 and N = 3. Skip the re-pin solve when no other contact holds at t: it is already skipped when `A` is None, but `A` is computed every time.

**S9. Whole-file CRLF conversion of three files**
- Where: `c_input.py`, `look.py` and `puppet_window.py`.
- They are now CRLF; the base is LF. The common brief says "never rewrite a whole file". A three-way merge against `v6_11_base` will see every line as changed unless line endings are normalised first.
- Fix: convert back to LF before the merge.

**S10. Hold keys on channels the gesture did not change**
- Where: `c_input.py:65-76` (Smooth) and `face_grab.py:615-627` (Backspace reset).
- Both key every path of the control (location, rotation, scale and the bbone values), changed or not. With K1, every never-keyed path now gets two keys (the hold key on the first frame and the current one). The rule written in `v611_keys.py:11` says "only the channels the gesture changed are touched".
- Scenario: smoothing one shoulder adds scale and bbone keys on frames 1 and f to every touched control. That clutters the Dope Sheet, and later scale animation is pinned by a GENERATED constant key the animator did not ask for.
- Fix: key only the paths whose values differ from the saved state, as `Drag.key` does.

**S11. `KeyBatch` walks every keyframe of the rig in Python at every gesture end**
- Where: `v611_keys.py:21-24` and `:56-59`.
- `min(k.co.x for k in fc.keyframe_points)` over all f-curves of all slots. A production action with 500 curves × 1000 keys is 0.5 M Python iterations, a visible hitch on every drag release with Auto key on.
- `done()` also rebuilds a set inside the loop over the f-curves.
- `all_fcurves` takes every slot of the action, so keys of another object sharing the action can set the hold frame and suppress hold keys.
- Fix: `keyframe_points[0].co.x` (the points are sorted) or `fc.range()`. Restrict the scan to the rig's own slot.

## Nits

- **N1.** Stale texts:
  - `marry_test.py` still says "Alt + right button over %s scaled" for what is now Ctrl + right.
  - `c_input_test.py`: "the one hovered under Alt".
  - The `soft_limits` tooltip still says the wheel changes it (`puppet_window.py:1247`).
  - Dead code: `WHEEL_SOFT_*` (`:116-117`) and `soft_limit_text` (`:124`).
- **N2.** `surf_hint()` (`puppet_window.py:69-70`) builds the hint with `str.replace` on fixed English fragments. It breaks silently when `SURF_HINT` is reworded. Build it from `v611_gestures.TABLE`.
- **N3.** The plain wheel during a body drag re-solves with the same drag plane (`puppet_window.py:967-969`), so the dragged joint jumps on zoom even with the mouse still. The face drag claims no jump (`face_grab.py:781`). Pick one behaviour for both.
- **N4.** Ctrl + wheel is swallowed in every drag (`puppet_window.py:968`, `face_grab.py:778-780`). The Blender and Bforartists keymaps use Ctrl + wheel for horizontal pan, so that is lost during drags. This is what the user asked for, but it should be listed as "lost" in the legend.
- **N5.** During a body drag, Shift sets Fine but the header Fine button is not lit (`puppet_window.py:958-959` returns before the face layer sees it).
- **N6.** The empty-space menu path of `PUPPET_OT_pie_action` does not tag a redraw (`puppet_window.py:1845`).
- **N7.** Two "blend" settings: "Blend in / out (frames)" (`hold_blend`, the legacy V57 holds) in Puppet Options, and "Release Blend" in the sidebar. A user cannot tell which one acts on contacts. Hide the legacy one or name both clearly.
- **N8.** `gesture_of_event` (`v611_gestures.py:81-86`) ignores `oskey` and `hyper`: Cmd + left drag on macOS counts as a plain move.
- **N9.** `face_grab.py:786`: Esc at idle is now PASS_THROUGH. The module docstring and spec M20 still describe Esc as ending the face layer.

## Checks that cannot fail, were loosened, or test the tool's bookkeeping

1. **H gestures expect what the detector predicts (circular).** `v611h_test.py:101-104`: `want = gid not in pred` with `pred = G.lost()`, the same function the tool uses to decide. When the detector misses a navigation binding, the tool takes the gesture (`t = True`), `want = True`, and the check passes. That is exactly the failure that loses the user's navigation. For lost right-button gestures (scale, bend) and smooth, the only condition is `t == want`. Needed: a hand-written table of what each preset binds, read from `keymap_data/*.py`, plus a run with a customised `keyconfigs.user` (see S1).
2. **Emulate 3 Button rows pass with "left alone"** (`v611h_test.py:103`). Simulated events bypass the emulation, so the orbit is never seen; the pass says so. This should print SKIP, not ok.
3. **The two dismissed Industry Compatible FAILs** (`final_h_2.txt`, "MMB orbit works (False)"). The dismissal is right: Industry Compatible has no plain middle-button orbit, only Alt + left orbit, Alt + middle pan and Alt + right zoom (`industry_compatible_data.py:722-728`). But the check was left red instead of fixed, so the row's navigation is untested: Alt + middle pan is never probed. Fix it with an expectation per keymap.
4. **L "Soft has no line"** (`v611l_test.py:63-65`): `sd == 0` holds by construction, because `set_style` only sets `u_line` for Crisp. `nd > 60` passes for the 0.5 fill artefact too (S5a): more pixels. Width and UI-scale scaling are never measured. Needed:
   - the ring width in pixels at UI scale 1 and 1.5
   - a mesh with an exact 0.5 plateau
   - a fade frame where fill and line are compared.
5. **G2 "Soft limits untouched"** (`v611u_test.py:238`): the wheel code that changed the value was deleted, so `P.soft_limits == sl0` cannot fail. The `or not idle_zoom` escape (`:238`, `:254`) turns an environment problem into a pass. It was not used in these runs (the idle zoom worked); make it a SKIP.
6. **G2 "Ctrl + wheel does nothing"** (`v611u_test.py:239`): it checks that the level did not change and the drag is alive. Passing the event on to navigation (pan) would pass too. Also assert that the view did not change.
7. **G1 Ctrl rotate**, loosened to `fine < 0.7 * plain` with `plain > 0.15°` (`v611u_test.py:223`). Not acceptable: it passes at noise level, and the numbers point at a real defect (S7) and a wrong factor (S6).
8. **K1 "already keyed channel"**, loosened to compare only the first drag's channels on frame 1 (`v611u_test.py:342-347`). Acceptable as far as it goes: it would catch an overwritten hold key. But it never covers the risky cases: a channel with keys on only some indices, a second slot or object in the same action, an NLA-only rig, or a driven channel.
9. **G3** (`v611u_test.py:297`) asserts on `C.msg` containing "Menu" or "no joint". "Menu" also matches the joint menu. It does not check that a popup exists, nor that Blender's own menu did not open as well. It runs on the Bforartists keymap only, so the `context_press` path is not exercised for empty space.
10. **U1** (`v611u_test.py:112-135`) "every surface" covers neither Overlays > Puppet nor the pie menu, and the recorder drops `prop_menu_enum`, `props_enum` and `template_*`. A grep shows the code is clean today, but the check would not catch a regression there.
11. **K2** (`v611u_test.py:415-424`) counts channels only. It also compares an ON press with the whole-pose switch (frame 40) against an OFF press with narrow keys (frame 44): two different operations. No hold or slide measurement (S4).
12. **K1 on rigs with neither a face nor a bendy bone** (mixamo_light) ends in `info` with no check at all (`v611u_test.py:367`). K1 is untested there and the result reads "0 failed".
13. Older, not new: the scale checks in `marry_test.py` and `c_input_test.py` pass whenever the rig locks scale (`lock or ...`).

## Question by question

1. **Blockers.**
   - Keymaps, preferences, handlers, timers: nothing is added to or changed in the user's keyconfig or preferences. The only new keymap item is in the tool's own keymap. No new handler or timer outlives the tool. The one stuck-state risk is the `context_press` modal (S2).
   - First-key hold keys: one undo step (they run before `undo_push`, `face_grab.py:691-693`). Risks: extra keys on unchanged channels (S10) and scans of other slots (S11). Drivers were not checked.
   - K2 can let a non-path control drift, and the tightened bake then re-solves animator key frames (S4).
   - Release Blend: B1 and B2.
2. **Weak checks:** see the list above. On the three loosened checks:
   - Ctrl-rotate ratio: no.
   - "already keyed" scope: acceptable but narrow.
   - Idle-zoom escape: should be a SKIP.
3. **Removed options and defaults:**
   - Every removed option is unreachable from the UI (grep for `.prop(` of each name, and no keymap or operator sets them).
   - Defaults: soft limits 0.5 applied at start, solver Puppet, carry mode rigid, Context Menu.
   - The tooltip and dead code still talk about the wheel (N1).
4. **Customised keymap:** no (S1).
5. **Shader:** S5. No real per-frame cost. No problems specific to Vulkan or Metal found by reading. The width is tied to `ui_scale` alone.
6. **For the C++ port:** see below.

## What a C++ port must not copy as-is

- **P1.** Gesture detection by scanning four named keymaps of the preset keyconfig at tool start. In C++:
  - put the gestures in the tool keymap as normal items, so users see and resolve conflicts in Preferences
  - or test the user config (`wm->userconf`) for each item, with KM_ANY handled.
- **P2.** `context_press`, a modal that eats a whole press and waits for the release. Use the standard click handling and `WM_event_drag_threshold`, or a CLICK item that runs before the mode keymap.
- **P3.** The magic tolerances `PROTECT_MM = 0.1` and `PROTECT2_MM = 0.2`, which were chosen so the bake does not stall. The protection decision must not depend on the layer written so far. Use hysteresis, or the raw pose only.
- **P4.** Release Blend as a recursive `solve_at` wrapper that temporarily swaps `c.cons`, plus `EASE` as module-global state set inside `build()`. Pass the release window explicitly. Store the length in the file, per contact or per rig.
- **P5.** All settings on WindowManager: they are not saved. Release Blend, Hold tolerance and the hold blend change what the bake writes, so they belong in the file.
- **P6.** `needed_controls`, a topology guess of which controls the hold needs. Key the controls the solve actually wrote.
- **P7.** `KeyBatch`, a full f-curve scan in Python, plus setting the property to write a key. In C++, insert the hold key directly with `animrig` key insertion at a given value, look up the slot's channelbag, and use the f-curve range.
- **P8.** Fine as a Python "virtual mouse" with a raw-pixel dead zone. Use the same precision handling as transform (`T_PRECISION`), and apply it after the dead zone.
- **P9.** The shader outline: keep the per-pixel `fwidth` contour, but guard zero gradients, take its alpha from the fill's own factor, and use `UI_SCALE_FAC` (which includes pixel size).

## What I did not look at

- Nothing was run. No hold, slide or bake measurement of my own: all numbers above come from the pass's logs.
- Screenshots (`screens/U_*`, `L_*`) were not opened.
- Behaviour of hold keys on driven channels, with "Only Insert Needed", with keying sets, and on NLA-only rigs (no active action).
- `anim_test.py` results and the bake numbers behind the 0.76 mm comment; the `anim_out*` folders.
- `face_grab.drag_to`, to confirm the claim that a zoom mid-drag does not jump on face drags.
- The reported unequal step (256 mm) when a hand and a fingertip release on the same frame. Not analysed beyond `w = max(...)` in `v611_release.py:40`.
- `v611a_*`, `v611i_test.py` and the other files this pass did not change.
- The four root `.sh` scripts (`final_runs.sh`, `h.sh`, `l.sh`, `u.sh`) beyond their existence. They only set the `*_ONLY` variables read in `launch_user.py:55-57`.
- Running the shader on Metal or Vulkan.
