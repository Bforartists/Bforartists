# Puppet Pose v6.11: second review (read only)

Scope: what changed in `v6_11_window/code` since the first review. Files in `v6_11_review/snapshot/` were diffed against the current copies (CRLF ignored). Files that were not in the snapshot were diffed against `v6_11_base/code`, or read in full where new (`bend2.py`, `scale_sync.py`, `v611a_plain.py`, `f_test.py`, `bend_test.py`, `v611i_test.py`). Static checks: every touched file parses. pyflakes finds no real undefined names: the only two hits are bpy annotation false positives and a `re` used inside a branch that never runs (`bend_test.py:37`).

## Overview

Most of the first review's findings were fixed properly: B1, S4, S5, S10, S15, S16 and N6 are done, and S1, S2 and S13 are mostly done. The new bendy chain code (`bend2.py`) is bounded, restores exactly on Esc, and makes one undo step. The solver's Elastic code gives exactly the old solve at 0 and adds no absolute lengths.

Two things block using v6.11 as the spec for the port:

- **The Bend follow check cannot fail.** The main Bend claim, "the grabbed point follows the mouse", is unproven.
- **Full Body face press (the user's explicit requirement).** Reading the code, the "press on face skin drags the head" rule is never used on the press itself, only on hover. The test cannot tell the difference.

The should-fix items are mostly about the rig and the scene being left changed on paths that skip `on_finish`: undo in both directions, quit, autosave, an error in a draw callback. The other group is stale `bend2` caches: after a bone rename, Backspace kills the tool, and Restart does not help. Per-mouse-move cost of the Bend drag is high and nothing measures it.

## Blockers

**B1. The bend_test "point follows the mouse" check cannot fail**
- Where: `bend_test.py:88-89` together with `bend2.py:365`.
- The check passes when `miss <= 0.15*dl or atlimit`. `atlimit` includes `dr.stalled`, and `solve()` sets `stalled = last > 0.02*span` with `span = 0.3*chain length`. So any miss above 0.6 % of the chain length counts as "stalled", which the check accepts.
- The test drags 9 % of the chain length (`frac_len=0.09`). For that drag, 0.15·dl ≈ 1.35 % of the chain. Every miss is therefore either under 15 % of the drag, or "stalled". The check can fail only in a narrow band on strongly foreshortened views.
- Scenario: a broken Jacobian that does not move the point at all passes, labelled "at the limit of the curve".
- Fix:
  - Separate "stalled" from "missed": a drag counts as at the limit only when a knob is at ≥ 0.97 of its bound, or a fresh measurement gives no gain (the `fresh` break at `bend2.py:361`). Record that as its own flag (`dr.at_bound`), not from the miss size.
  - Assert `miss <= 0.15*dl` for the middle grab of a two-bone chain. That case can never be at a bound within 9 %.
  - Add a negative control: `NO_TWEAK` plus curve knobs pinned to 0, which must FAIL.

**B2. Full Body: a face press does not use the head rule**
- Where:
  - `face_bridge.py:92`: on LEFTMOUSE/RIGHTMOUSE PRESS in Full Body, `first()` sets `S["orphan"] = None` and `S["stale"] = True`, then passes the event through.
  - `face_bridge.py:129-130`: the `pick` wrapper only returns the head when `S["orphan"]` is set and the state is not stale.
  - `puppet_window.py:859-870`: `PUPPET_OT_drag.invoke` runs after the face modal. Window modal handlers run before the tool keymap.
- What happens: on the press the wrapper falls through to `pick0`. With "Drag by surface" on, a dot within 18 px or the skin section under the mouse is used. If there is no section (lip and jaw skin weighted to face bones the map does not name, which is exactly what the comment at line 127 warns about), the press takes the nearest dot within `PICK_PX`, 90 px. With "Drag by surface" off it is always the nearest dot within 90 px.
- Scenario: Full Body on, zoomed out, press on the lower lip. The neck or a clavicle is dragged, not the head. The hover showed the head patch, so hover and press disagree.
- Why the test misses it:
  - `f_test.py:172` only asserts that the head joint moved more than 8 mm. A neck or section drag moves the head too.
  - The aim point is 14-32 px from the head dot (`f_test.py:139-148`), where the nearest dot is the head anyway.
- Fix:
  - Remember the orphan of the press before clearing: `S["press_orphan"] = S["orphan"]`. The wrapper uses it for that press: the head, unless `pick0` is within `DOT_PX*sc` of another dot.
  - In the test, assert that the dragged joint is `head` (`C.drag.jd`). Add a second aim on lip or chin skin, more than 60 px from the head dot.
  - This is static reading. Confirm it with one simulated press on the lower lip in Full Body.

## Should fix

**S1. Muted constraints and Simplify do not survive undo correctly, in either direction**
- Where: `face_bridge.py:145-168` (`keep_after_undo`, `on_finish`), `v611a_plain.py`, `window_setup.py:63`.
- While the tool runs: the mute happens before the "Puppet ready" undo push. Ctrl+Z past that step un-mutes the Mixamo constraints and deletes `bfa_puppet_muted`. `keep_after_undo` puts Simplify back but not the mute. The tool keeps running on a rig whose deform bones follow `Ctrl_*` again: the "131 mm, rig could not follow" failure comes back.
- After the tool ended: `on_finish` un-mutes and restores Simplify without an undo push. The next Ctrl+Z (pose undo is memfile undo) brings back the muted constraints, the property and Simplify on, with no tool running. The user's Mixamo animation no longer drives the mesh, and nothing restores it in this session. `_save_post` even re-mutes after a save.
- Fix: one persistent `undo_post`/`redo_post` handler that compares "tool running" with the state:
  - running and the mute is missing: mute again (`KEEP["muted"]`).
  - not running and `PROP` is on an armature: restore it.
  - not running and Simplify differs from KEEP after the tool ended: restore it.

**S2. Exit paths that never run `on_finish`, and a global preference written**
- Where: `face_grab.py:478` (`FACEGRAB_OT_run` has no `cancel()`) and `face_bridge.py:11-12`.
- Quit while the tool runs: `finish` never runs.
  - `quit.blend` and autosaves are written from the undo memfile with no `save_pre`. They hold the muted constraints, `bfa_puppet_muted`, and Simplify on with subdivision 0.
  - "Recover Last Session" gives a rig with silently muted constraints. In that new session no save handler is installed, so the next save keeps them muted for good.
- `preferences.system.use_gpu_subdivision = False` marks the preferences dirty. With Auto-Save Preferences on (the default), quitting likely writes it permanently.
- A normal save while the tool runs stores Simplify on and subdivision 0 in the user's file. There is no `save_pre` for Simplify, only for the constraints.
- Fix:
  - Add `cancel(self, context): self.finish_safe(context)`.
  - Do not touch the preference at all. Simplify subdivision 0 already removes the subdivision, so the GPU switch adds nothing for the point reader.
  - Give Simplify the same `save_pre`/`save_post` pair as the constraints.
  - Make the mute self-healing on load: in a persistent `load_post`, restore any armature that carries `PROP` while no tool runs.

**S3. An error in a draw callback runs `finish` twice, and Restart then does not mute again**
- Where: `face_grab.py:769-780` (`fail_tool`, where="draw") registers a timer that calls `finish_safe(bpy.context)`. The modal's next event takes the `dead` branch (`face_grab.py:717`) and calls `finish_safe` again. Whichever runs first, `finish` runs twice.
- Step by step:
  - The timer context has no area, so `finish` raises at `context.area.tag_redraw()` after `ov.remove()`. That exception is swallowed.
  - The second `on_finish` runs `KEEP["muted"] = PROP in arm_` (`face_bridge.py:164`). That is now False, because the first call removed the property.
- Scenario: on a Mixamo rig, an error in a draw callback, then Restart. `on_start` does not mute again, and the body does not follow.
- `v611i_test` I4 ends the tool through the modal `dead` path only, so it cannot see this.
- Fix:
  - Make `finish` idempotent: return at once if it already ran for this op.
  - In `fail_tool`'s timer, use a `temp_override` with `S["area"]`.
  - Add a test that raises inside `draw2d` once.

**S4. Stale `bend2` caches: rename, added bones, another file**
- Where: `bend2.py:34` (`chains_of` key `(rig.name, len(bones))`), `:106` (mech key `(rig.name, ch.idx, i)`), `:252` (ties keyed by bone names), `:91` (saturation), `:23/:324/:407` (`LOG` keyed by rig name).
- Rename one bendy bone in Edit Mode, for example `DEF-forearm.L.001`. The bone count is unchanged, so `chains_of` returns stale names.
  - Hover in Bend mode quietly falls back to v6.10 (`hand_bend.py:115-120` catches the error).
  - Backspace on the forearm goes through `hb.reset_bend_at` → `bend2.bend_target` → `_polyline` → `KeyError`, which is not caught. The modal error ends the tool.
  - `STATE` is module level, so Restart dies again at the next Backspace there, until Blender is restarted.
- Add or delete a bendy bone: the chains are recomputed with new indices, but the mech cache keyed by index hands chain k the mechanism of the old chain k. It can be TWEAK on a chain without a tweak (no knob, nothing bends), or CURVE on driven curves (writes are overridden, the drag "stalls").
- Rename the rig: the LOG entries are lost. Backspace zeros the curves but leaves the tweak or handle controls Bend moved, and still says "the bend is cleared".
- Ties and saturation are measured once, at whatever pose the first drag started from, and kept for the session. They go stale after edits to roll or length.
- Fix:
  - Clear `STATE` (not `LOG`) in `FACEGRAB_OT_run.invoke`.
  - Key chains by a fingerprint: a tuple of `(name, parent, use_connect, bbone_segments)` for the bendy deform bones.
  - Key mech by `tuple(ch.bones)`.
  - Key LOG by `rig.session_uid` with the name as a fallback, or store the first values on the pose bone as runtime-only data.

**S5. Backspace "straightens" driven curve properties, and zeroes curves Bend never wrote**
- Where: `bend2.py:400-418`.
- `reset_targets` sets every curve property of every bone of the chain to 0. On a rig whose curve properties are driven (the case `node_mech` detects to choose HANDLE or TWEAK), the value read back is the driver's result, which is not 0. `todo` is therefore never empty.
- Every Backspace over that limb then:
  - reports "the bend is cleared (N values)",
  - pushes an undo step,
  - with Auto key on, tries to key a driven property,
  - and the joint reset fallback can never be reached.
- Curve values set by the animator by hand are also zeroed, against the module's invariant "only what Bend changed".
- Fix:
  - Skip `(bone, path)` pairs that are in `_driven(rig)`.
  - Either reset curves only through LOG (like the controls), or change the docstring to say "curves to 0" plainly.

**S6. Per-mouse-move cost of the Bend drag, and nothing measures it**
- Where: `bend2.py:329` (`point()` = `view_layer.update()` + a full `world.read()` of every mesh), `:341-367`, `:373-381`, and `face_grab.py:648` (`solve` once per MOUSEMOVE, no coalescing).
- What one move costs:
  - Each iteration does 1 to 3 line-search steps, each a depsgraph evaluation plus a full mesh read. There are up to 8 iterations.
  - `tol=1e-4` is an absolute 0.1 mm, so a moving target rarely converges early.
  - A stalled move adds a `measure()`, which is k+1 more evaluations.
  - `keep_c1` evaluates at least once per tie (`_tangents` → `_ev`), up to 8 times.
- Estimate: 5 to 30 depsgraph evaluations per move. On body_*_real that is tens to hundreds of ms.
- `v611i_test` I6 times the Bend hover only. `bend_test.py:109` prints the time per move but checks nothing.
- Fix:
  - Use `point1()` (one vertex) in the line search, and read the whole mesh once at the end of `solve`.
  - Make `tol` relative (`1e-3*span`).
  - Coalesce moves to the 8 ms timer.
  - Add an I6 row for the Bend drag with a budget.

**S7. Watch timer and relaunch robustness**
- Where: `face_bridge.py:181-208`.
- `end_on_load` → `end_tool("load")` returns early when the tool is not running, so `G2["ended"]` keeps a True from an earlier tool switch. After File > Open, if the new file's saved tool is Puppet on an armature with the same name (Rigify "rig" is common), the persistent `watch` calls `launch()` with the old `BRIDGE`/`core` closures. Fix: set `G2["ended"] = False` first in `end_on_load`.
- `end_tool` overrides with `windows[0]` but with `S2["area"]`. If the tool's 3D view is in another window, the override can fail. `watch` then prints every 0.3 s and the tool never ends. Fix: find the window whose screen holds `S2["area"]`.
- `launch()` restarts in the first 3D view of the first window, not in the view where the user chose the tool. With two viewports, the restarted grab responds in the other one. Fix: pass the area from the tool switch, or remember `S["area"]` across `end_tool`.

**S8. Test checks that print `skip` or `info` where they should fail, and weak thresholds**
- Parts that are never produced turn into skips. `f_test.py:240-241` and `:248` (F4, F4b), `marry_test.py` `bend_at`, and `look_test.py:76` skip when `aim()` finds no visible skin point whose `bend2.bend_target` gives the wanted part. `aim()` uses the implementation's own decision to pick the point. If elbow detection broke, every elbow check would become a skip. Fix:
  - Count skips in the result line.
  - FAIL when a part that exists geometrically (elbow: `A.next` is set; middle: always) is never produced.
- `f_test.py:148`: G3 prints `info ... skipped` on a rig that has a jaw when the view has no matching point. Make it a FAIL, because the rig was already checked to have face controls.
- `v611i_test.py:154-156`: without `V611I_FULL`, I3 (pins exact under Elastic, the first review's S3), I4 (restore on exit, Restart) and I6 (timings) do not run. The result line does not say so. Print `MT| skip I3/I4/I6 (V611I_FULL not set)`, or run I4 always (it is cheap).
- `v611i_test.py:161-197`: I3 and G4 use an absolute 300 mm pull and absolute chest, hips and head thresholds (8, 20, 12..26 mm). Scale the pull and the thresholds by `H` so the checks mean the same on every rig.
- `bend_test.py:154-155`: the Auto key check passes when the action already had any `.location` F-curve. Compare F-curves (or keys at the frame) before and after.
- `f_test.py:99, 107`: `nmute()` counts the entries of the property's JSON list, which is 0 as soon as the property is deleted. Count `c.mute` on the recorded constraints instead, as I4 does.

**S9. The bend2 fallback hides errors**
- Where: `hand_bend.py:115-120`.
- Any exception in `bend2.bend_target` silently gives the v6.10 single-bone target and drag. In the live tool and in the window tests (the hover path goes through `hb`), a bend2 regression looks like "Bend works, a bit worse".
- Fix: log once, set `S["bend2_fallback"] += 1`, and have the bend checks FAIL when it is above 0.

## Nits

- **N1.** `bend2.py:324`: the first value in LOG is never refreshed. Scenario: Bend moves tweak T from 0 to 0.05, the user moves T by hand to 0.08, Bend again. Backspace then puts T back to 0 and wipes the hand edit. Fix: on `ChainDrag` init, if the current value differs from the logged last value, set first = current.
- **N2.** First-hover hitches in Bend mode:
  - `_saturates` (`bend2.py:88-99`): three depsgraph evaluations per chain end, and it changes the pose during a hover.
  - `_src` (`:124-137`): a Python KD-tree loop over every vertex for Solidify meshes.
  - Fix: compute both at the end of the scan, next to `look.prime_weights`.
- **N3.** `bend2.py:256, 282`: `cross(ax, [0.3, 0.5, 0.8])` is zero when the axis is parallel to that vector, which gives NaN. Pick the least-aligned world axis instead.
- **N4.** `solve_puppet.py:21`: in headless runs, `_elastic_now` retries a failing `import v611a_props` on every solve. Cache the failure.
- **N5.** `ELASTIC_CURVE` (`solve_puppet.py:89`) is tuned on body_male only, with one 300 mm pull. Mark it provisional in the spec.
- **N6.** `marry_test.py:59`: the "set Crisp" step is `lambda: (lambda: setattr(...))`, which does nothing. The check passes only because the loop before it ended on Crisp.
- **N7.** `window_setup.py:53-56`: `kind == "plain"` still skips the mute and the finger hinges, so the two launch paths differ (first review S2, last point).
- **N8.** Every Tab out of and back into Pose Mode re-runs the whole scan (G2 relaunch), which takes seconds on the realistic bodies. Cache the scan by rig, meshes and data.
- **N9.** The `watch` timer runs every 0.3 s for the rest of the session, also after Esc, an error or a file load. `prefer_body` loops `pick0` over every joint on every hover move, about 1 ms.
- **N10.** `face_bridge.py:131`: when BODY is chosen on face skin, the press always gives the head, also when the dot within 9 px is the neck. `a[2:4]` is always truthy.
- **N11.** `bend2.py:207-210`: `STATE["part"]` is keyed by chain index without the rig name.
- **N12.** `bend2.py:416`: Backspace resets every chain with a score of 0.15 or more at the point, so both arm chains at the elbow.
- **N13.** First review N3 is still open: AXIS_ANGLE bones are never reset or smoothed, and `_keyed` keys `rotation_euler` for them.

## Status of the first review's findings

| Finding | Status |
|---|---|
| B1 | Fixed: Page Down and Home in Full Body, HUD line when it turns on. The double level write per notch remains (cosmetic). |
| S1 | Mostly fixed: try/except, `finish_safe`, guarded draw callbacks, Restart button, `dead` checks in the operators. Open: draw-error double finish (S3 above), no `cancel()` (S2 above). |
| S2 | Rule narrowed correctly, recorded, restored on exit and on save, HUD message. Open: undo in both directions (S1 above), autosave and quit.blend (S2 above), plain branch (N7). |
| S3 | Addressed: `PIN_HARD` ×100 in the F problem, checked < 0.1 mm, but only in the FULL run (S8). Default Elastic is still 0.4. |
| S4 | Fixed: `soft_limit_apply` no longer scales the strength. The K1 level solve is still reachable through `gate_open` in the else branch. |
| S5 | Fixed: one default, `ELASTIC_SRC` read at every solve, `load_post`. |
| S6 | Fixed: `palm_frame` in armature space, outermost two fingers when the pinky is missing, tested with `V611A_MOVE_OBJ`. The mesh-normal cross-check suggested before was not added. |
| S7 | Fixed: geometric axis, `thumb.01` as a ball joint with a cone. |
| S8 | Appears fixed: the filter is `_finger_controls`, and `look_test.py:50` checks it. |
| S9 | Plane fixed (`lateral_now` from the press pose). Open: the partner pin still has full pin weight, and `up` comes from the rest map. |
| S10 | Fixed: the path to the root and locks are blocked, plus a 1 mm safety net that undoes the stroke. |
| S11 | Addressed: segment cache, skin re-read and hover every `P_EVERY` steps. Not coalesced to the timer. |
| S12 | Addressed with `prime_weights`. `bend2` adds new first-hover costs (N2). |
| S13 | Icons fixed: no image ID left, built at invoke. Simplify and the preference are restored in `finish`. Open: save while running, quit, undo after the end, and the preference write itself. |
| S14 | Changed to argmax and total-weight counting. Not traced in depth. |
| S15 | Fixed: claim only above 0.5. |
| S16 | Fixed: middle mouse swallowed, end on window deactivate or a new press. |
| N1, N2 | Tagged fixes (`look.py:250`, `:28`). |
| N3 | Open (N13 above). |
| N4 | Partly: X-Mirror is in the Options popover, unwrap on finish. |
| N5 | Resolved in effect: Bend writes only curve x/z and tweak or handle location, and the reset covers them (see S5 for the driven case). |
| N6 | Fixed: key by armature and all joint names. |

## Checked and sound

- **Solver:**
  - At Elastic 0 the solve is the v6.10 path bit for bit: `el_ = 0` leaves `a0` and `mlo` alone, and `pin_mult` is not passed because `ELASTIC[0] == 0`.
  - `_elastic_shape` is monotone, maps 0 to 0 and 1 to 1, and is positive for every value above 0, so `ELASTIC[0] > 0` and `el_ > 0` agree.
  - `PIN_HARD` applies only to the F problem with pins. Fading `soft_pins` are not multiplied.
  - `ELASTIC_SOFT` and `PIN_HARD` have no units: no new rig-size-dependent constant in the solver.
  - `limb_pinned` keeps the old rule.
- **`v611a_plain`:** the duplicate test is right (full influence, REPLACE, all axes, non-deform subtarget on the same armature). Restore goes by recorded names. `save_pre` and `save_post` are symmetric.
- **`scale_sync`:** reads only. It puts the rest lengths back when the scale is gone, and the epoch drives `drop_caches`.
- **`bend2` mechanics:**
  - Loops are bounded: solve 8 iterations, `keep_c1` 8, the chain walk cannot cycle.
  - `cancel()` restores exactly `props`.
  - One undo push per drag and per Backspace. Auto key keys exactly the changed (bone, path) pairs.
  - `k == 0` is handled before any `write`.
  - `LOG` survives undo correctly, because a reset only touches a control that still has the last value Bend wrote.
- **`face_bridge` registration:**
  - The undo handlers are de-duplicated, `load_pre` by name.
  - The watch timer is unregistered before it is registered again.
  - Restart re-registers nothing else.
  - The `gone` flag stops the old modal after `end_tool`. The watch skips body drags (`core.drag`) and the scan.
- **Tests that are real:**
  - F5 undo, with the `F_NOGUARD` negative control.
  - G2 tool switch, restart and drag.
  - bend_test: Backspace to 0.1 mm, undo after Backspace, Esc restore, the tangent check with its negative control.
  - The fixed checks: `c_input_test` Fine, `look_test` glyph, `look_test` R-S8.

## Could not judge without running it

- B2: confirm the event order (face modal before the `puppet.drag` keymap) with one Full Body press on the lower lip, and print `C.drag.jd`.
- Real per-move times of the Bend drag (S6) on body_male_real and biped_heavy.
- Whether `keyframe_insert` on a driven curve property raises or keys silently (S5 with Auto key).
- Whether Auto-Save Preferences actually stores `use_gpu_subdivision = False` at quit when the tool changed it (S2).
- Whether `temp_override(window=windows[0], area=<area of another window>)` raises (S7).
- Pin conditioning with `PIN_HARD` (weight ratio about 1e4): deadline hits or unfinished solves on heavy rigs during long over-reach pulls.
- `solve_priority.level_solve` with `a0` forced to Elastic or more (the first review's open question, still open).
- Whether `look.release_icons()` removing `_PREV` blanks the pin icons in the body tool's sidebar after the face grab ends with an error while the Puppet tool stays active.
- Ctrl+Z past the start state where the rig was in Object Mode: the watch then ends the tool, and redo restarts it with a full scan. That is probably acceptable, but it was not tried.
