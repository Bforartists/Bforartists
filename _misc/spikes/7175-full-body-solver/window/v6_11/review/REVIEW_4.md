# Puppet Pose v6.11: fourth review, `v6_11_final` (read only)

Scope: `v6_11_final/code` against `v6_11_polish/code` (the fixes and the scale merge), with CR line endings ignored. I also ran a line-level check against `v6_11_scalemerge/code`, `v6_11_pfix_input/code` and `v6_11_pfix_keys/code`, and read the final logs `v6_11_final/logs/fm_*.txt`. Nothing was run except a Python `ast.parse` of the 24 changed files (all parse) and two read-only text scans. Line numbers refer to `v6_11_final/code` unless a file is named otherwise.

## Overview

Most of the REVIEW_3 items are really fixed, and the new checks mostly come with a "PROOF" control that fails when the fix is switched off. That is a real improvement over the polish pass. Confirmed fixed:
- B1a for bakes: 50.6 mm against 0.01 mm in plain Blender, with proof.
- B1b: last layer key 42 against 39, with proof.
- B1c: the out-of-date state and the stored length, with proof.
- B2 on the live view, and on the bake from a fresh cache.
- S1 (customised `keyconfigs.user`, ANY modifiers, rescan while the tool runs) and S2 (the press modal passes everything through, times out and ends on window deactivate).
- S3 (Straighten undo tail), S6 (Fine rotate ratio 0.25 to 0.31), S9 (all files are LF again), S10 and S11.
- S5: the zero-gradient guard and the line alpha are fixed. The width is still wrong, see S5 below.

The merge lost no hunk. Every line added by `v6_11_scalemerge`, `v6_11_pfix_input` or `v6_11_pfix_keys` is in final, except the four scale_test lines that were meant to change from Alt to Ctrl. No removed line came back, and no long line is duplicated beyond its sources (one short comment is, see N1).

What is still wrong, in short:
- **One new way for the bake and the live view to disagree (blocker B1).** The bake's per-frame hash and solve cache do not include the key frame positions that B2 now depends on.
- **Release Blend does nothing in the normal workflow.** The tool's own P/O off press keys the chain on the off frame, and B2 treats that key as the animator's.
- The S4 threshold is in raw channel units.
- The Crisp line width double-counts the UI scale above 1.78.
- Backspace resets a child's scale that the Scale gesture never touched.

## Blockers

**B1. B2 made the release weights depend on WHEN the animator has keys, but the bake's skip test and solve cache only hash the pose values: the bake keeps a stale blend on a newly keyed frame**
- Where:
  - `puppet_v60_layer.py:244-250`: the per-sample hash row holds the animator's evaluated pose, the pins, `["rel", N]` and the "protected" flag. It holds no key frame positions.
  - `puppet_v60_layer.py:252`: the whole group is skipped when every row hash is unchanged.
  - `puppet_v60_layer.py:276`: a frame whose own hash is unchanged reuses the cached solve.
  - `v611_release.py:61-88`: the weight of a control now depends on `kc`, the first key of that control after `e` (`_key_table`, `control_weight`).
  - The bake cache `E._rv_cache` is cleared only on undo and file load (`puppet_v60.py:592`). The live cache is cleared on every refresh (`puppet_v61_live.py:157`), so the live view is right and only the bake is stale.
- Scenario 1, stepped or linear blocking (the usual "hold key"):
  - Left foot contact 10-20, Release Blend 3, baked.
  - In the Dope Sheet the animator copies the pose key of frame 21 onto frame 22 (same values, CONSTANT interpolation).
  - Every whole frame evaluates exactly as before, so every row hash is equal and the group is skipped (`:252`).
  - The signature changed (the key is inside `[a-1, e+1+N]`), so the state goes stale, the bake runs, skips the group, stores the new signatures and says "Baked: up to date".
  - Live view: frame 22 shows the animator's key (weight 0). Plain Blender and the saved file: frame 22 still carries the 2/4 blend offset.
- Scenario 2, Bezier: "Insert Keyframe" in the Dope Sheet or Graph Editor on frame 22 at the curve's own value.
  - The neighbouring frames change a little (new handles) and are solved again.
  - Frame 22 itself evaluates to the same value, so `kh(22)` is unchanged and the cached old blend is reused (`:276`).
  - The one frame B2 is meant to protect, the key frame, is the one that stays wrong.
- Deleting such a key gives the mirror case: live blends again, the bake keeps weight 0.
- Not covered by the checks: every K-test bake starts from keys that were never baked with a different key timing, so neither the skip nor the cache-hit path meets a moved key.
- Fix: add the per-control weights of the sample (or, per releasing contact, the tuple of `kc` per control) to the row at `:248`, next to `["rel", N]`. A small control check: insert a same-value key in the tail of a baked shot, re-bake, and compare plain Blender with the live view on that frame.

## Should fix

**S1. Release Blend is inert after the tool's own off press (the default workflow), and the default of 3 is only visible when the off key was made outside the tool**
- Where:
  - `puppet_v60.py:463-475`: an OFF press (P inside a contact, or O) keys the held pose on the off frame `b = e + 1`, on `needed_controls` plus `_with_changed`.
  - `v611_release.py:83-86`: any key after `e` makes `kc = e + 1`, so the weight of every keyed control is 0 on every whole frame of the window.
- The tests confirm it:
  - `v611k_test.py:141-145` deletes those keys ("the animator did not key the chain on the off frame") before it can see a blend.
  - The final U logs show identical per-frame travel for N=0 and N=3 on all four rigs (`fm_bash_u.sh_*.txt`, the K3 lines).
- The B2 rule as written is consistent. The open question is a design one: is the tool's KEY_TYPE_POSE seen-pose key on `b` "the animator's key"?
  - If yes, Release Blend only acts on contacts ended by editing the contact property, and the default 3 changes almost nothing.
  - What it still changes: unkeyed controls outside the chain get blended toward the stretched solve. The ramp also costs about 3 solves per tail frame: S8 measures 228-371 ms first-visit median on tail frames, against 120 ms on held frames.
- Fix: decide and write it into the spec. One option: the seen-pose key on `b` does not end the ramp (skip keys whose type is the tool's KEY_TYPE_POSE on frame `b` in `_key_table`). The other: default 0 and describe the feature as "for contacts you end in the Dope Sheet". The PR text must not promise a visible blend after O.

**S2. B2 is per control, not per chain: a keyed child under an unkeyed, still-blending parent does not land where it was keyed**
- Where: `v611_release.py:113` and `:136`. Each control gets its own weight, and `EDIT.blend(base, Bsol, wc[ctrl])` mixes local channels.
- Scenario (mixamo_male, FK only):
  - The animator keys `LeftFoot` and `LeftLeg` on frame 22 inside the left foot's window, but not `LeftUpLeg` or `Hips`.
  - On 22 the thigh (and the hips, if unkeyed) still carry a weight of 1/4 or 2/4.
  - The keyed shin and foot keep their local values, so their world position is off by the parent's blend. The pose the animator keyed is not the pose they see, live and in the bake.
- Not covered by the checks: `v611k_test.py:187-200` and `:242-248` compare local channel values, so they cannot see it.
- Fix: weight 0 for the controls on the path to the root of any keyed control of the released chain (or for the whole chain) from that key on. Then measure world joint positions on the keyed frames.

**S3. The re-pin solve overrides weight-0 controls when another contact holds in the window**
- Where: `v611_release.py:138-140`. `final` is replaced by `Fx["snap"]`, a full solve from the blended pose with the other contacts' pins. It also writes the controls whose weight is 0.
- In addition, release-window frames are never "protected as seen" (`puppet_v60_layer.py:200`, and live `puppet_v61_live.py:252`).
- Scenario: the left foot releases 21-23 while the right foot holds. The animator keys the hips on 22, and that key keeps the right foot within 0.2 mm of its plant.
  - Outside a release window that key frame would be kept as keyed (RV60 finding 1).
  - Here it is solved again from the blended pose, so the hips key moves by whatever the solver does.
  - Usually this is small: the right pins are already met. But the guarantee "a key frame keeps the pose" does not hold there.
- Fix: restore the weight-0 controls after `Fx`, or pin them, or exclude them from the re-pin solve. Then check B2 on a frame where another contact holds (in the REL set-up: frames 23 and 36-39 with a key on the hips).

**S4. B1c: a file without the stored length takes whatever the WindowManager holds; the write is not part of undo; `_SEEN` is per module, not per rig**
- Where: `v611_release.py:35-50` and `:53-58`.
- (a) A v6.10 file (baked with a hard cut, no `puppet_release_blend` on the object):
  - `frames()` keeps the WindowManager value. That is the default 3 after a load with Load UI on, and the previous file's value with Load UI off.
  - Every contact with an off key now reads stale, because `signature()` adds `|rel3`.
  - The next bake (or `bake_on_leave`) rewrites the layer with the blend and mirrors 3 into the object. The old file's animation changes without the animator touching it, and with Load UI off it changes to the other file's value.
  - Fix: when the object has contact records but no `KEY`, adopt 0 (the length it was baked with), or `max(rec["rel"])` of its records.
- (b) `ob[KEY] = v` (`:48`, `:57`) is not followed by `update_tag()`. The puppet_window comment at `puppet_window.py:2122` itself says that a custom property set from Python is then missing from the undo step.
  - Scenario: change N from 3 to 6, then any action, then Ctrl+Z. The object comes back with `KEY = 3`, while the property and `_SEEN` still say 6, so nothing writes it again.
  - Save without a bake: the file stores 3 and reopens with 3.
- (c) Opening a file does not dirty it: adoption only sets the WindowManager property, and the object is written only when the property changes or a bake runs. Good.
  - `_SEEN` is one module global and `_ob()` is `PW.CORE.R.ob`. The prototype binds one rig per `register()`, and `register()` and `load_post` reset `_SEEN` (`puppet_v61_live.py:378`, `:553`), so one rig's value cannot reach another today.
  - A C++ port or a multi-rig version must store "seen" per object.
- (d) Writes from a draw context raise and are swallowed (`:49`), so the mirror can lag until the next bake. That is harmless, because `mirror()` runs at every bake (`puppet_v60_layer.py:176`).

**S5. S4's 1e-6 threshold is in raw channel units: below float32 resolution for large location values; no check of quaternion sign; no record of what changed by how much**
- Where: `puppet_v60.py:428-439`, threshold at `:436`.
- (a) A location channel of about 100 (centimetre rigs, Mixamo at 0.01 object scale, root and IK controls) has a float32 step of about 7.6e-6. Any control the solver writes back through a computation compares as "changed" even when it did not move visibly, so it gets an unwanted key.
  - The final S4 logs already show keys the animator would not expect:
    - body_male hand pin: 9 finger bones of the pinned hand, plus head and neck.
    - mixamo_male hand pin: `LeftUpLeg`.
    - mixamo_male foot pin: `RightFoot` and `RightUpLeg`.
  - None of these prints a size, so noise cannot be told from real change.
  - On a production rig the cost is extra keys on the off frame. They pin those controls for the animator's later edits (a finger animation now meets a key on `b` they did not make).
- (b) A solver that returns `-q` for an untouched quaternion control compares as "changed" (difference about 2), and `-q` is keyed. Component-wise quaternion interpolation from the previous `+q` key then spins through the zero quaternion.
- Fix:
  - Decide "changed" in world space: a joint moved more than 0.01 mm or turned more than 0.01°, using `R.joint_world()` before and after. Or per channel with a relative tolerance and `abs(dot(q0, q1))`.
  - Log the largest change per keyed control in the S4 check, so the narrow list can be audited.
- The 1e-6 value is sensible for unit-range rotation channels only.

**S6. The Crisp line width double-counts the UI scale above about 1.78 (96 DPI) and on Retina above 1**
- Where: `look.py:68-70` (`line_scale = ui_scale * pixel_size`), used at `look.py:64`.
- Blender's `pixel_size` already contains the UI scale. `wm_window.cc:764-775`: `U.dpi = auto_dpi * native * ui_scale * 0.75`, `pixelsize = max(1, int(dpi / 64))`. `UI_SCALE_FAC = U.dpi / 72`.
  - UI scale 2 on a 96 DPI display: `pixel_size` is 2, so the line is 4× (6 px) instead of 2× (3 px).
  - Retina at UI scale 1.5: `pixel_size` is 3, so the line is 4.5× instead of 3×.
- Not covered by the checks: the L test only uses scales 1.0 and 1.5 at `pixel_size` 1, and its expectation uses the same formula (`v611l_test.py:92`, see the checks list).
- The `ui_line_width` preference (Thin / Thick) also changes `pixel_size`, and so the line. That may be wanted, but it is undocumented.
- Fix: `0.75 * bpy.context.preferences.system.dpi / 72` (that is `UI_SCALE_FAC`). Add an L run at UI scale 2.

**S7. Backspace on a body joint resets the scale of the direct children even when the joint was never scaled, and it keys without the K1 hold rule**
- Where: `face_bridge.py:134-137`; `keyed()` at `:115-117`.
- (a) `sc_` is the joint's control plus every direct child control. Each one goes back to 1 when it is not 1, whatever its own scale was.
  - Scenario: the animator gave the hand a cartoon scale of 1.2 (in the Graph Editor, or with the Scale gesture on the hand). Then Backspace on the forearm, only to reset its turn. The hand's scale is reset to 1 and keyed.
  - Fix: reset a child's scale only when the joint's own scale was not 1 (the compensation case of the Scale rule), or only by the inverse of the parent's factor.
- (b) Undo is fine: everything is inside one `undo_push` (`:138`), so one Ctrl+Z takes the rotation and every scale back.
  - Keys use plain `keyframe_insert`, not `v611_keys.KeyBatch`. A never-keyed rotation or scale channel therefore gets a single key, which makes the whole curve constant at the reset value. The pre-reset value is not held on the first frame, contrary to K1 and `v611_keys.py:11`.
  - The rotation part predates this pass; the scale part is new.
  - Fix: route both through `KeyBatch` with `before` values.

**S8. Ctrl rotate and Alt twist on the forearm turn the upper arm on every tested rig (REVIEW_3 S7 is still open), and the rewritten check accepts it**
- Where: `v611u_test.py:254` (`a0 >= 5.0`, where `a0` is the largest turn of ANY control).
- Final U logs, all four rigs: largest turn on `upper_arm_fk.R` / `mixamorig:RightArm` (6.1-11.6°), forearm control 0.2-3.3°.
- The info line explains it ("the elbow is a hinge whose axis is not the view axis") and says merged_base does the same. That makes it pre-existing, but it is still the wrong bone for "rotate the section under the mouse".
- Fix: decide whether Ctrl on the forearm may turn the shoulder. If not, give the rotate gesture to the pressed section's own control, and check that control (`f0`), not `max(tr)`.

**S9. Merged release groups: correct, but one change rebuilds the whole merged span**
- Where: `puppet_v60_layer.py:178-181` (merge by reach), `:251` (`gk = "a|e"`), `:258` (`partial = False`).
- Correctness:
  - I found no wrong clear. `clear_range` touches only the layer action.
  - By construction every whole frame of a merged span is held by some contact or lies in a tail (`in_tail`, `:214-223`), so every cleared frame is re-keyed.
  - Every write goes through `all_=True` (`puppet_v61_live.py:514`, `puppet_v60.py:608`), so the scope always contains both neighbours.
- Cost: in a walk, every step starts inside the previous step's window, so the whole shot becomes one group.
  - Any key change anywhere changes some row, so the whole shot is cleared and re-solved.
  - Within a session the solve cache absorbs most of it. After a file load or an undo (cache cleared, `puppet_v60.py:592`) it does not: one tweak re-solves every frame of the shot.
  - Measured bakes are already 13-23 s for 48 frames (`fm_bash_k.sh_*_REL.txt`).
- Latent: the write-down scope closure still uses adjacency `e + 1`, not the reach (`puppet_v60_build.py:362-369`). If a partial scope ever comes back (or in the C++ port), the B1a wipe returns.
- Fix: write the closure with `e + N`. Consider partial rebuilds per sub-span (the `partial` path is off since V60b).

**S10. S2's press modal has no `cancel()`, and its threshold differs from Blender's**
- Where: `puppet_window.py:1914-1945`.
- (a) Every `modal()` return path goes through `_end()`, which removes the timer.
  - But when the window manager removes the handler itself (File > Open, window closed, area change), Blender calls `cancel()`, which the class lacks. The 0.1 s timer then stays registered.
  - The same happens if `bpy.ops.puppet.context_open('INVOKE_DEFAULT')` raises inside `modal()`.
  - Fix: `def cancel(self, context): self._end(context, None)`.
- (b) No event is swallowed any more except the first move past the threshold and the release, both consumed with FINISHED. The RMB press itself is still eaten at invoke, by design (REVIEW_3 S2: right-click-select users lose RMB drag in the tool).
- (c) The threshold is `max(6, 2 × drag_threshold_mouse) × ui_scale` with a Manhattan distance. Blender uses `max(|dx|, |dy|) > drag_threshold × UI_SCALE_FAC`. It is twice as large, and ignores `pixel_size`. Minor.

## Nits

- **N1.** `puppet_window.py:118-119`: the same "V611 (N1) ... WHEEL_SOFT_* ... removed" comment line appears twice (also in `v6_11_pfix_input`).
- **N2.** Gestures still written outside `v611_gestures.TABLE`. They agree with the table today, but are not read from it:
  - `face_bridge.py:61-62` and `:68`: Ctrl / Alt + RIGHTMOUSE picks SCALE / BEND. It also ignores `oskey`, so Cmd+Ctrl+RMB starts Scale on macOS, unlike `gesture_of_event`.
  - `face_bridge.py:70`: Shift + LMB = Smooth.
  - `face_grab.py:882`: the enum tooltips hard-code "hold Ctrl", "Ctrl + right mouse button", "Alt + right mouse button" and "hold Alt" (use `G.tip()`).
  - Stale texts: `marry_test.py:2` ("Bend by Ctrl + right button, scale of a limb by Alt + right button"), `marry_test.py:51` (label "Alt + right button" for a Ctrl drag), `scale_sync.py:2` ("Alt+right drag = ScaleDrag").
- **N3.** B1b: records baked by the polish build have no `rel`. `r_old.get("rel", 0)` treats them as 0 (`puppet_v60_layer.py:264`, `puppet_v60_ik.py:133`), so a polish-era bake with N 6 lowered to 3 leaves the old tail. Prototype-only, but say so in the notes.
- **N4.** The S5 guard `smoothstep(1e-4, 4e-4, fwidth(w))` (`look.py:32`) is in weight units per pixel. A very gradual weight (0 → 1 over more than about 2500 px on a close-up 4K view) fades the Crisp line. Acceptable; document it.
- **N5.** `v611_release._key_table` (`:67`) uses `V57.all_fcurves`, which takes every slot of the action, so a same-named bone of another object sharing the action changes `kc` (same issue as REVIEW_3 S11, fixed in `KeyBatch` but not here).
- **N6.** `v611_gestures._keymaps` (`:47-55`): `keyconfigs.user` already contains every keymap of the preset and the add-ons, so the `addon` / `active` fallbacks never run. Harmless.
  - Scan cost: about 6 keymaps and a few hundred items read through RNA, once a second while the tool runs (`face_bridge.py:221`, `poll()` at `:89-95`). A few ms. Nothing writes to any keyconfig. Fine.
- **N7.** S6 over-shoots the other way: with Shift the dead zone (radius × 0.25 around the pivot) is smaller than a press 6-12 px from the pivot, so the sweep starts after 2 raw px against 22-28 plain (logs). Not harmful, because Fine still slows the angle, but "the same raw travel" is not what happens.

## Checks that cannot fail, were tied to the code, or test bookkeeping

1. **K3 in `v611u_test.py:474`: "equals the cut" is right under rule B2.** The lift drag on frame 9 is the animator's own key on the off frame, so weight 0 there is the rule. But the check, together with `:475`, can only fail if B2 breaks. In this set-up the release has no effect at all (identical per-frame travel for N 0 and 3 on all rigs), so the U run no longer shows that Release Blend does anything (see S1). The blend itself is checked only in `v611k_test.py`, and only after the tool's off-press keys were deleted by hand (`:141-145`).
2. **B2 checks compare local channel values** (`v611k_test.py:187-200`, `:242-248`). They cannot see S2 (world position under a blending parent) or B1 (a key added after a bake). The only frames with another contact holding are 23 and 36-39, which leaves S3 untested.
3. **B1c "after a reload" is simulated** (`v611k_test.py:260-262`): it sets the property, mirrors, resets `_SEEN` and calls `frames()`. No file is reloaded, so `load_post`, the Load-UI-on/off difference and the v6.10-file case (S4a) are not exercised. The label overstates it.
4. **S4 bake measurement never reaches the K test**: `v611k_test.py:208` reads `C.contacts.last_report.get("loose_unprot")`, but the stat is stored under `rep["methods"]["LAYER"]` (`puppet_v60_layer.py:368`, `puppet_v60_build.py:426`). Every K bake line prints `None`. The anim pass does read it (`_loose_all`): 2 frames, largest 0.73 mm. That is info only.
5. **S4 "no deform / helper bone"** (`v611k_test.py:375-376`) tests Rigify name prefixes only (`DEF`, `ORG`, `MCH`), so it cannot fail on Mixamo. The proof runs on body_male only ("proof not possible on this rig" on mixamo_male). REVIEW_3 S4 also asked for frames around the switch, a quadruped and carry mode "hang"; none of these was added. Only frame 16 is measured.
6. **G1 rotate / twist** (`v611u_test.py:254`): "turns something" uses the largest turn of any control, so it passes when the upper arm turns instead of the forearm (S8). The forearm-only check at `:256` runs only when the forearm turned ≥ 5°, which it never did, so it never ran.
7. **G1 dead zone** (`v611u_test.py:287`) is one-sided (`fine <= 1.6 × plain`). It passes for "no dead zone with Fine at all" (2 px against 26 px in the logs).
8. **L S5 width** (`v611l_test.py:92`): the expected width is computed with the code's own formula (`1.5 × ui_scale × pixel_size`), so it cannot catch S6. The 0.4 factor check (`:96`) checks the uniform wiring (`alpha = cov × u_lop`) by construction. It does not check that `puppet_v57.py:171` passes the fill's factor (it does, by reading).
9. **H S1 "Ctrl = ANY (-1)"** (`v611h_test.py:253-255`): the log prints "(ctrl value 0)" for the item that was set to -1. That is probably a stale `kmi` reference after the keymap rebuild, because the paired control (old reader) does miss it. But the message cannot show which value was tested; re-read the item with `find_item` before printing.
10. **`scale_test.py:224`** negative control passes on `ST["via"] == "none"`. `:279` "not a Scale drag" passes when nothing started at all. `:205-207` Backspace is skipped (info only) when the hover lands on another section.
11. Older, unchanged: the `lock or ...` escapes in `marry_test.py` / `c_input_test.py` scale checks (REVIEW_3 item 13).

**Final logs: parts that printed 0 ok / 0 failed, did not run, or failed**
- `fm_bash_k.sh_body_male_HF.txt`: **K result 0 ok, 0 failed.** HF is measurement only (`v611k_test.py:330`, "no check: nothing to fail"). This hides the REVIEW_3 open problem (the unequal step when a hand and a fingertip release on the same frame). The numbers are printed but nothing asserts them.
- `merge result 0 ok, 0 failed` on biped_light, mixamo_light and tube_arm (`fm_bash_t.sh_*.txt`). Those rigs lack the face / finger / bendy parts the merge checks need. Expected, but the merge part is untested on 3 of 9 rigs.
- `tube_arm I result 0 ok, 0 failed`. Also: I3, I4 and I6 did NOT run on any rig (V611I_FULL not set). Exit restore, Restart and timings are therefore unchecked in the final runs.
- `F ... skipped` on most rigs, and the `L SKIPPED bend middle` on tube_arm: no skin point hits that part.
- **`fm_bash_t.sh_body_female.txt`: BB result 52 ok, 2 FAILED.** "DEF-upper_arm.L start: the far third moves 15 % ... (< 15 %)" and "end: 16 %". Borderline threshold fails, but they are red in the final run and not mentioned.
- **anim AB (body_male): shot B left no result.** The log ends at "AN shot A done". `anim_out` has `body_male_AB_live.json` and `body_male_AB_prebake.blend`, but no `AB_baked.json`. Either shot B's bake and measurement did not finish, or its output was cut: `anim.sh` greps only the newest two user logs, `| head -200`. Shot B (face, fingers, bend, smooth on keys) is unverified.
- The `Traceback ... RuntimeError: forced test error` and the `TypeError` in `t_x` are the intended error-path tests (followed by ok lines).
- Emulate 3 Button rows print SKIP for twist. That is correct now (REVIEW_3 item 2).

## What I did not look at

- Nothing was run except the `ast.parse` and the two text scans. All numbers come from `v6_11_final/logs`.
- No bake was made by me, so blocker B1 comes from reading the code. The scenario follows from `:244-252` and `:276`; I did not reproduce it.
- Screenshots (`screens/`), the `L_*_S5_offscreen.png` picture, `anim_out/sheet_*`, and the `.blend` files in `k_out/` and `anim_out/`.
- `s7_diag.py`, `k_vanilla.py` (only its use), `anim_test.py` beyond the S4 lines, and `v611a_*`, `v611i_test.py`, `win_test*`, `re_*`, `r2_test.py` (unchanged since polish, or not in this pass).
- `hand_bend.ScaleDrag` beyond the merge check: the two-round child compensation, the mirror partner, the `note` texts. I did not review its maths against `inherit_scale` modes.
- The full scale-merge behaviour of `puppet.py` `refresh_lengths` with the wide clip (0.05-20): only that the hunk is present.
- Shader behaviour on Metal or Vulkan, and Retina displays (S6 is from Blender's DPI code, not measured).
- `_rough_code_unused/` was scanned for hygiene only. I did not check whether it ships.
- Why shot B of the anim pass left no output.
