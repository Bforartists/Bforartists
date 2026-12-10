# Review of v5.6 (Puppet Pose window edition): independent check

A short round on top of v5.5. I checked only what changed, then ran a regression sweep.

How I tested:
- Everything ran headless (`bforartists.exe -b --factory-startup -t 1`). Each run used a fresh copy of the rig in `review\tmp\<run>` with its own settings folder (`scripts\rr.sh`, `scripts\go.sh`). The tmp folders were removed afterwards.
- No window was opened and no process was touched. The two user processes (3768, 36196) were the same before and after. No add-on was enabled, there were no git operations, and nothing was written outside `v5_6_window\review\`.
- Every script points at `v5_6_window\code` unless a run says otherwise. The two exceptions are `v5_5_window\code` (v5.5 with the v5.5 review patch, byte-identical to that review's `code_patch`) and `review\code_patch`. Every json records its `code` folder.
- Drags are measured per mouse move. The six blind drags use the window clock pattern (16.7 ms events, 8 ms timer, coalescing, settle / polish).
- Up to four runs ran in parallel. **Millisecond numbers are indicative only.**

Kit check: `code\puppet.py` and `code\solver\solve_puppet.py` are byte-identical to `v5_3\code` and `v5_3_window\code` (sha1 `ac71e0e2…`, `bbef760b…`).

Scripts are in `review\scripts`, raw output in `review\out`, logs in `review\logs`. The patch is in `review\code_patch`: one hunk in `puppet_window.py`, the diff is `code_patch\puppet_window.diff`, and the changed lines are marked `RV56`.

## Verdict

| rig | as delivered | with `review\code_patch` |
|---|---|---|
| (a) plain biped | **ready with warnings** (one must-fix, see finding 1) | **ready with warnings** |
| (b) Rigify biped (`-Rig rigify`, ORG map) | **ready with warnings** (same must-fix) | **ready with warnings** |
| (c) variety rigs (the six launch files) | **ready with warnings** (same must-fix) | **ready with warnings** |

Finding 1 is a real snap: a pinned joint jumps 41-65 mm in one frame. It only happens after a pin key was pressed during a drag that was then cancelled with Esc or the right mouse button. The fix is 9 lines, window-only, and proven. **Apply it before hand-over.** If it is not applied, give the animator warning W1 below.

The new pin rule works as decided:
- no false re-plants after the tool's own drags, undo or redo;
- every real outside change re-plants;
- undo and redo are exact (0 mismatches in 609 random checks);
- locks and rotation pins take the edited pose.

The tints, the error text, the Notes box and the dry run behave as specified. No regression showed against v5.5 (patched).

## Findings (most severe first)

### 1. MUST FIX (small, window-only, patched): a pin switched on during a drag that is then cancelled stays where the joint was mid-drag, and the next press yanks the joint there

- **Cause:**
  - `Core.toggle` (`code\puppet_window.py:269-272`) captures a new pin from the rig *as evaluated in the middle of the drag*.
  - `Drag.cancel` (`:192-193`) puts the rig back to the press pose and saves the pins, but does not touch that pin.
  - The rig is then equal to what the tool last wrote (`Core.wp`), so `check_pins` (`:331-347`) sees no change and does not re-plant.
  - The next press hands the solver a pin that sits away from its joint.
  - In v5.5 the ramp limited this to 6 mm per move. v5.6 removed the ramp, so the whole gap arrives in the first frame.
- **Measured** (`a1_rule.py` case H: feet pinned, chest dragged 12 moves, P pressed on the left hand at move 5, then Esc; next drag of the head):

| | pin vs joint after cancel | check after cancel | next drag: left hand, first frame |
|---|---|---|---|
| plain, v5.6 | 65.0 mm | no re-plant (diff 0.0) | **65.0 mm** |
| Rigify FK, v5.6 | 64.2 mm | no re-plant | **64.3 mm** |
| Rigify IK legs, v5.6 | 64.2 mm | no re-plant | **64.3 mm** |
| plain / Rigify IK, patch | 0.0 mm | no re-plant | **0.0 mm** |

- **Random sessions with this op added** (`q6r.py`, `MIDCANCEL=1`, 20 sequences × 30 ops per rig, 22-23 such cancels):

| | worst first-frame move of a pinned joint |
|---|---|
| plain, v5.6 | 42.0 mm (4 drags over 3 mm) |
| plain, patch | 1.47 mm |
| Rigify, v5.6 | 41.5 mm (4 drags over 3 mm) |
| Rigify, patch | 1.00 mm |

  Undo and redo stay exact in all four runs: 113 / 113 / 121 / 121 checks, 0 mismatches.
- **The patch** (`code_patch\puppet_window.py:192-203`): in `Drag.cancel`, after the restore, every pin that was switched on during this drag (`self.toggles`, PIN_LOC / PIN_ROT) is planted on its joint of the restored rig. All other pins are untouched.
- **Proven:**
  - `a1_rule.py` cases B-G give the same results with the patch; only timing-dependent solver rounds differ.
  - Case H is fixed (above).
  - The random runs are exact.
- A pin switched during a drag that is *released* and then undone works as designed on v5.6 as delivered: undo removes the pin and puts the pose back exactly (0.0 mm, no re-plant); redo brings the pin back; the next drag moves that hand 0.1 mm.

### 2. OK (the main item): the pin rule. No false re-plants, no harmful missed ones

Script `a1_rule.py`. Out: `a1_plain.json`, `a1_rigify_fk.json`, `a1_rigify_ik.json` (IK legs, FK arms, checked with `limb_mode_found`).

**False re-plants after the tool's own work.** I ran 8 drags per rig with feet pinned (location and rotation) and the left hand pinned. After each drag I measured the rig against `Core.wp` four times: right after the drag, after an extra evaluation (`frame_set` on the same frame), after Ctrl+Z, and after Ctrl+Shift+Z. Then I pressed.

| | write rounds per drag | worst difference (position / orientation entry) | re-plants | how far a false re-plant would have moved a pin |
|---|---|---|---|---|
| plain | 1 | 0.0153 mm / 1.4e-5 | 0 of 24 | ≤ 1.10 mm |
| Rigify FK | 2-4 | 0.0012 mm / 4.3e-6 (after undo) | 0 of 24 | ≤ 0.89 mm |
| Rigify IK legs | 3-5 | 0.0012 mm / 4.3e-6 | 0 of 24 | ≤ 0.93 mm |

The margin to the tolerance (0.05 mm / 1e-4) is at least 3.3× on plain and 40× on Rigify. The builder's 0.018 mm also fits inside it. A false re-plant would move a pin by at most its slip from the last drag, about 1 mm.

**Random sessions** (`q6r.py`, the v5.5 review's op mix plus a drag with a pin switched mid-drag and released, 30 × 30 ops per rig, a third in Auto key). Out: `q6_plain_v56.json`, `q6_rigify_v56.json`.

| | undo/redo checks | mismatches (pose, pins, keys) | landings on the tool's own states: re-planted | landings on hand-edit states: re-planted |
|---|---|---|---|---|
| plain | 187 | **0** | 0 of 144 (worst diff 0.003 mm) | 28 of 28 |
| Rigify | 188 | **0** | 0 of 139 (worst diff 0.0012 mm) | 34 of 34 |

The "seq start" landings re-plant (10 of 15 per rig) because the harness restores the pose outside the tool there. That is expected.

**Missed re-plants** (each case starts after one tool drag):

| edit | detected difference | re-plant | next drag, pinned joints first frame |
|---|---|---|---|
| toe 0.05° (plain / Rigify FK) | 0.11 / 0.074 mm, 8.7e-4 | yes | 0.0 |
| pinned hand turned 0.05° | 0.074 mm, 8.7e-4 | yes | 0.0 |
| pinned hand turned 0.005° | 0.007 mm, 8.7e-5 | no | ≤ 0.023 mm |
| object scale ×1.001 | 1.8 mm | yes | 0.0 |
| object scale ×1.00001 / object moved 0.03 mm | 0.02 / 0.03 mm | no | ≤ 0.037 mm |
| Rigify tweak bone 20° (moves no mapped joint) | 0.0 | no | 0.0 |

- Nothing below the tolerance does visible harm.
- Neither test rig has finger controls (none in the plain auto map or the Rigify light biped), so the finger case was skipped.
- Re-plants were found after real edits:
  - hand edits (all landings);
  - a whole-character move of 300 mm by Rigify `root` or the object (pins 0.0 mm from the joints; next drags: first frame 0.0, worst 0.08 mm, hips 8.5 mm normal follow);
  - a file revert after a saved hand edit.
- A revert without an edit does not re-plant (diff 0.0013 mm on IK legs, 0.0 elsewhere).

**Locks after a hand edit** (locked right elbow, elbow control turned 30° by hand, hand dragged 12 moves; Rigify FK and IK give the same numbers):
- LOCK joint: elbow angle 5.8° after the edit, 5.8° after the drag.
- LOCK rotation: 8.1° → 8.1°.
- LOCK stop: the elbow does not move (0.0 mm) and the joint below bends.

Locks are flags only and use the pose at press. Nothing needs capturing, and nothing went back to the pre-edit pose.

**Rotation pin after a hand rotation** (hand turned 30° by hand):
- the pin is re-planted (0.006°);
- a 12-move chest drag turns that hand 0.0-0.008°;
- the hand stays 30° from the pre-edit orientation, so there is no pull-back.

**Frame change with animation and Auto key.** Torso keyed 1 → 20 (on IK, `foot_ik.L` keyed too), feet pinned at frame 1, frame 20, Auto-key drag of the right hand, back to frame 1, Auto-key drag there:

| | plain FK | Rigify FK | Rigify IK legs |
|---|---|---|---|
| re-plant at frame 20 | yes (128 mm) | yes (128 mm) | yes (287 mm) |
| feet, first frame of the drag at 20 | 0.0 | 0.0 | 0.0 |
| feet moved by the drag at 20 | 0.004 mm | 0.006 mm | 0.16 / 0.007 mm |
| frame-1 pose changed by the keyed drag at 20 | 0.0 | 0.0 | 0.0 |
| pins at frame 1 vs the original plant | 0.0 | 0.0 | 0.0 |
| frame-20 pose changed by the keyed drag at 1 | 0.0 | 0.0 | 0.0 |
| undo of the frame-1 drag: key count back | yes (420) | yes (414) | yes (354) |

### 3. OK: tints, error text, drawing state (item 2)

Scripts: `ov.py` (the real `_draw_overlay` with stand-ins for gpu / blf / view3d_utils / context), `q8.py` for plain and Rigify, and `q5l.py` for every launch file. Out: `q8_plain.json`, `q8_rigify.json`, `q5\launch_*.json` (key `overlay`).

The ten cases per rig:
- idle;
- pins and locks on a chain joint, a branching joint (LOCK stop + PIN rotation) and a leaf;
- hover on the branching joint;
- hover on the leaf;
- during a drag;
- a PIN rotation switched on mid-drag;
- three forced errors;
- recovery.

What I checked in each case:
- No exception escaped, in any case on any of the 8 rigs (plain, Rigify, arp, rigcreator, mixamo, cloudrig, quadruped auto2, tentacle T12).
- 13-19 texts in every non-error case. Hint, legend line and title were always present (v5.5 drew 0 on hover).
- The tint count equals the expected count every time:
  - plain / bipeds: 7, and 8 after the mid-drag pin;
  - quadruped: 5 / 6;
  - tentacle: 1 / 2 (it has no branching joint).
- Every tint segment runs from the joint to one of its children (0 bad endpoints). Blue is always drawn before red.
- Widths are 11 px / 6.5 px at alpha 0.45 / 0.6.
- Leaves give no segment.
- Error path: the traceback was printed once over three failing draws, the red "overlay error: ZeroDivisionError (see console)" text was drawn every time, and it was cleared on the next good draw.
- The last two state calls are always blend `NONE` and depth `LESS_EQUAL` (the `finally` block).

From reading the code (things a stand-in cannot catch):
- The shader use is the same `POLYLINE_UNIFORM_COLOR` path as the skeleton line, with one batch per segment. That is fine for the few locked joints.
- The blend state is restored in `finally`, also on the error path.

Nice-to-fix items:
- The error text sits at a fixed (60, 40) px with an unscaled size of 14 (`:833`). A wide toolbar can cover it. Use the `left` / `bottom` that the normal text uses.
- The legend line is drawn even when no lock or rotation pin exists (`:815`).
- The once-only traceback is reset after every good draw (`:835-836`), so an error that only happens on hover prints again on every new hover.

### 4. OK: Notes box, launcher (item 3)

- **Sidebar** (`:652-655`, from reading the code): the Notes box is last, below the pin list. A checkbox shows "Notes: label (n lines)". Notes longer than 8 lines (38 characters wide) start folded (`_get_notes_open`). The builder's stand-in test covers the click.
- **`-DryRun`** (`launch_user_window.ps1:58`): the return comes before the first write. I ran four dry runs (plain, rigify, arp, tube T12 review); output is in `out\launcher_dryrun.txt`.
  - All four printed correct command lines.
  - The file listing of `v5_6_window` outside `review` was unchanged (0 differences).
  - A sentinel `BLENDER_USER_RESOURCES` in my session was unchanged.
  - The bforartists PIDs were the same before and after.
- The restore of the environment is a `try` / `finally` around the real start (`:65-76`). I did not run it (that would start a window).

### 5. Regression sweep: nothing worse than v5.5 (patched)

**`tests_headless.py`** (`scripts\hl.sh`, out `hl_plain`, `hl_rigify_readorg`): exit 0 on both rigs.
- Against the builder's v5.6 run and against v5.5 (`old_v55_results\out\plain_def`, `rigify_readorg_v55`), 6-8 of 853 numeric leaves differ.
- All of them are in the budget-dependent flick and release tests (10, 11, 12, 14, 16), and they differ in both directions. This is machine load, not code.

**Launch files** (`q5l.py`, out `q5\`):

| launch file | prepare | joints | drag | root pin moved | Ctrl+Z | object moved 100 mm, next press | first frame of the pinned root |
|---|---|---|---|---|---|---|---|
| arp | ok | 26 | 80.0 mm | 0.0 | 0.0 | re-plant, pin on joint 0.0 | 0.0 |
| rigcreator | ok | 27 | 80.0 | 0.0 | 0.0 | re-plant, 0.0 | 0.0 |
| mixamo | ok | 27 | 80.0 | 0.0 | 0.0 | re-plant, 0.0 | 0.0 |
| cloudrig | ok | 26 | 80.0 | 0.0 | 0.0 | re-plant, 0.0 | 0.0 |
| quadruped `review\launch_auto2.json` | ok, 8 default pins | 36 | 72.3 | 0.1 | 0.0 | re-plant, 0.0 | 0.003 |
| tube `review\launch_T12_review.json` | ok | 13 | 67.4 | 0.41 | 0.0 | re-plant, 0.0 | 0.1 |

The check after Ctrl+Z gave no re-plant on any of them (diff 0.0).

**Six blind drags** (`wt6.py`, set V, designed for this review: high shelf on the left, lean on the right hip, step forward, nod down, elbow out with the hand pinned, point the toe). Two hand routes each, window clock pattern, v5.5 (patched) and v5.6 run at the same time. Out: `wt_*_v55.json`, `wt_*_v56.json`.

| | plain v5.5 | plain v5.6 | Rigify v5.5 | Rigify v5.6 |
|---|---|---|---|---|
| step ms median / p95 / max (indicative) | 9.0 / 17.5 / 44.0 | 8.9 / 17.4 / 43.7 | 9.8 / 23.6 / 62.1 | 9.8 / 23.7 / 62.5 |
| pin slip worst frame / at release | 1.54 / 1.31 mm | 1.56 / 1.30 | 0.94 / 0.82 | 0.94 / 0.82 |
| first-frame jump, worst | 0.28 mm | 0.28 | 0.29 | 0.29 |
| miss at release, median | 3.64 mm | 3.70 | 12.2 | 12.2 |
| pops (all / in reach) | 10 / 9 | 7 / 6 | 10 / 3 | 10 / 2 |
| unfollowed moves | 0 | 0 | 0 | 0 |

- Per drag the two versions match to within 0.3 mm (only V4A plain 2.57 vs 2.68 mm, and V5A Rigify 112.7 vs 111.7 mm). The pop counts are timing-dependent, as in the v5.5 review.
- The large misses are the same in both versions: V3 at 76-83 mm (the step target is out of reach with the right foot and the hips pinned) and V5 at 110-160 mm (the elbow cannot go there with the hand and the shoulder held). They are reach limits, not bugs.

### 6. Small: a pinned joint that slipped in one drag is pulled back in the first frame of the next

The random sessions show this happening a few times: plain worst 2.7 mm, Rigify 2.2 mm. It occurs when an elbow pin ended 2.6-3.1 mm from its pin after a chest drag. This is the kit's pin slip (v5.5 review: 2.3-2.6 mm). It is not the new rule, and nothing to do now.

## Must-fix vs nice-to-fix

Must-fix before hand-over:
1. Finding 1. Apply `review\code_patch\puppet_window.diff` (one hunk in `Drag.cancel`) to `v5_6_window\code\puppet_window.py`.

Nice-to-fix:
- error text position and scale (`:833`);
- legend line only when a tint is shown (`:815`);
- the once-only traceback reset on every good draw (`:835-836`);
- quadruped `launch.json` notes vs `default_pins` and the tube notes map (both carried over from the v5.5 review; not re-checked).

## Warnings for the animator

- **W1 (only if the patch is not applied):** if you press P or O during a drag and then cancel the drag with Esc or the right mouse button, press X on that joint (or Ctrl+Z) before the next drag. Otherwise that joint jumps up to 65 mm.
- Pin Rigify IK feet with both P and O (a stretched IK leg slides with P only; kit, unchanged).
- Do not twist the Rigify chest by hand past about 30°; the next drag misses the mouse by centimetres (map / kit, unchanged).
- After any change outside the tool (hand pose, frame change, whole-character move, undo of such an edit, file revert), the pins jump to the joints at the next press. That is the new rule. A pin is no longer held where it was planted.

## Not tested

- Anything in a real window: the real drawing of tints and error text, the sidebar click, mouse and timer rates in a live session, the real launcher start (dry run only), and the session's unsaved flag after a save.
- Random undo / redo sessions on Rigify IK legs. IK was covered by the 8-drag undo / redo case A and the frame / Auto-key case F only.
- Finger controls (none on either test rig).
- Hand edits, frame changes and file revert on the variety rigs (only a whole-object move and Ctrl+Z there).
- Opening a file saved by v5.5 (its `_puppet_pins_v55` pins are ignored; the builder states this).
- Linked or library-overridden rigs.
