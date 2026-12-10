# Independent review of puppet kit v5

Reviewer's own harness, own scripts, own copies of the test files. Everything was run headless (`bforartists.exe -b --factory-startup -t 1`, own user-resources and temp folder per run, no window, no add-ons) on copies under `review\rigs\` (Rigify light biped, plain biped A, CloudRig light biped, Rig Creator light biped). Units: mm on the deformed mesh or on rig joints (as read back from the evaluated rig), degrees. "Old" = the default solver's numbers through the V5 solver file (`press_e+`, as the builder's harness uses it); "puppet" = preset `puppet`, spring 1. All drags are FK mode, through the real rig write-back (`DragSession.press / move / write_step / release`, the same calls the modal operator makes).

## 1. Verdict

**Not ready for a live window on either rig.** What the builder measured is true at the moment of release, but a live window shows every mouse move, and there the `puppet` preset does three things an animator will see at once: (1) it does not come back: pull a hand out and bring the mouse back to where it started, and the body stays bent by 150 to 475 mm (old solver 0.0 to 3.5 mm); release at the start point then snaps everything back in one frame; (2) it pops: whenever the solver switches stage (limb only -> shoulders -> spine -> hips) the pose jumps by up to 21 mm on a 2.5 mm mouse step on the plain biped, and up to 143 mm when the target goes past reach; (3) on Rigify, during the drag the rig is not where the solver put it: one update per mouse move leaves the mesh up to 153 mm off and pinned feet sliding 59 to 74 mm, settling only at release (this one also hits the old solver, up to 476 mm). Switching a pin on in the middle of a drag yanks the joint back to where it was at press (Rigify: a 549 mm one-move flash). On top of that a step costs 12 to 83 ms median and up to 138 ms. The things that must not break do hold: a press with no movement changes nothing (0.000 mm, both rigs, both solvers), cancel is exact, the same drag repeated gives the same pose, existing keys are not changed at their own frames, and single straight drags are less path dependent with `puppet` than with the old solver. **Plain biped:** must fix (1) and (2) first. **Rigify:** must fix (1), (2), (3) and the mid-drag pin toggle; with auto-key also the rotation-only-keys case (finding 5). A cheap patch (start every move from the press pose, plus a one-line write-back fix) removes (1) (0.0 to 0.7 mm on the slow paths; up to 4.7 mm on Rigify, which is the lag of (3)) but makes steps slower (50 to 84 ms median) and does not remove (2) or (3).

## 2. Findings, most severe first

Scripts: `review\scripts\rvp.py` (tests `harm`, `split`, `pins`, `smooth`, `keyed`, `scale`, `diag`, `pics`), run with `review\scripts\run.sh <tag> <blend copy> rvp.py <plain|rigify> review\out <test>`; results `review\out\rvp_<rig>_<test>.json`, logs `review\logs\`. Patched code for proofs: `review\code_press\` (copy of `v5\code` with two marked `REVIEW PATCH` lines).

### F1. `puppet` does not return: out-and-back leaves the body bent (hysteresis) — must fix

| case (start: rest unless noted) | puppet | old |
|---|---|---|
| hand out 630 mm and back to the start, mouse at start, before release: mesh off the start pose (plain / Rigify) | 300 / 297 mm | 0.03 / 0.23 mm |
| same, hips pinned | 217 / 123 mm | 0.01 / 0.24 mm |
| same from a posed start, nothing pinned | 369 / 424 mm | 0.04 / 3.2 mm |
| released 20 mm from the start instead: pose against the same 20 mm drag done directly | 301 / 297 mm | 0.08 / 0.07 mm |
| slow line, 240 moves out and 240 back (2.5 mm steps): joints off at the start point (plain / Rigify) | 212 / 150 mm | 0.0 / 1.2 mm |
| slow circle r = 150 mm, after one lap | 153 / 97 mm | 0.001 / 1.6 mm |
| out past reach (0.95 m) and back | 475 / 392 mm | 0.0 / 3.5 mm |

Released exactly at the start, the touch rule puts everything back, so the end result is 0.0 mm, but the window then jumps by the 300 mm in one frame (`harm`/`putback`, `smooth`). Picture: `pictures\rv1_out_and_back.png`.

Cause: `code\solver\solve_puppet.py:532` `PuppetStaged.start = "previous"` (every move starts from the last move's pose, `code\puppet.py:1148`) together with the stage freeze at `solve_puppet.py:563-565`: stage 1 freezes the whole trunk where the previous move left it, and the springs and the posture prior cannot pull a frozen joint back. The old solver also warm-starts, but nothing is frozen, so its prior brings the trunk home.

Proof: `review\code_press\solver\solve_puppet.py:532` `start = "press"` (and F12's write-back fix): out-and-back before release 0.0 to 0.02 mm (plain) / 0.2 to 4.7 mm (Rigify, the rest is F2's lag), released 20 mm from the start vs the direct drag 0.024 mm at most, touch still 0.000 mm (`out\rvp_*_harm_press2.json`; `*_harm_press.json` is the start patch alone, see F12); smooth line, circle, past reach return within 0.0 to 0.7 mm (`out\rvp_*_smooth_press.json`); the same drag split into 1..200 moves agrees within 0.04 mm (`out\rvp_*_split_press.json`). Cost of that patch: step median 50 to 84 ms (from 12 to 48), so it proves the cause, it is not the fix to ship. The report does not claim path independence for `puppet`, and lists "drift with puppet" as not tested; its S8 sequence starts each drag from the released pose, so it could not show this.

### F2. Rigify: during the drag the rig is far from the solver's pose (one update per move is not enough) — must fix for Rigify

Per move, rig joints after the move's write and one update, against the solver's pose (`diag`, `out\rvp_rigify_diag*.json`):

| case | puppet: worst rig vs solver | after 1 more update | after 4 more updates | old: worst | after 4 more |
|---|---|---|---|---|---|
| hips pinned by location, hand up 300 fwd 300 | 153 mm | 49 mm | 0.01 mm | 30 to 31 mm | 0.00 |
| hips pinned (S1), same hand | 67 mm | 29 mm | 0.01 mm | 466 to 476 mm | 0.00 |
| nothing pinned, hand T2 (S6) | 138 to 141 mm | 80 mm | 0.01 mm | 237 to 245 mm | 0.00 |
| balls of both feet pinned, hips up 80 fwd 100 | 77 mm (pinned balls 74 mm off; solver 0.004 mm) | 78 mm | 0.01 mm | 0.95 mm | 0.01 |

Plain biped: 0.0 mm (no constraints). Consequences seen in the other tests: pinned feet slide 59 mm (slow line) and 65 mm (past reach) during the drag and spring back at release; mesh jumps at release up to 65 mm (B3); on Rigify the solver's own per-move jumps (11 to 53 mm in these cases) become 100 to 250 mm on the rig (F3). Picture: `pictures\rv2_rigify_during_drag.png` (left).

Cause: `code\puppet.py:415-418` `predicted()` returns the last evaluated matrix for a parent that has constraints (Rigify's FK limbs and the torso hang under MCH bones with constraints), so a control is written in its parent's frame from before this move; `code\drag_op.py:116` does one `write_step` (one depsgraph update) per MOUSEMOVE. The builder's numbers are all taken after `release()`, whose `fit` runs up to 10 updates, so they cannot show it. Cheap proof: 4 extra `write_step` per move bring it to 0.01 mm (`rvp.py diag extra_updates=3`), at the price of 4 more updates per move.

### F3. `puppet` pops when it changes stage — must fix

Plain biped (no write-back lag, so this is the solver itself), per move, largest move of any joint that is not dragged (`smooth`, `pins`):

| path | puppet | old |
|---|---|---|
| slow line, 2.5 mm mouse steps | 21 mm, 6.6 deg in one move (12 x the mouse step) | 2.1 mm, 0.2 deg |
| slow circle | 21 mm (8 x) | 2.4 mm |
| out past reach | 143 mm, 44.5 deg | 12 mm, 0.9 deg |
| hands and feet pinned, hips around four anchors (B3) | 117 mm, 16 deg at the left knee in one move | 19 mm, 2.6 deg |
| balls of the feet pinned, hips up (B4) | 60 mm, 10 deg | 4.8 mm |

Rigify adds the lag of F2: slow line 211 mm / 32 deg in one move (120 x the mouse step), past reach 205 mm. 100 % (plain) and 89 to 95 % (Rigify) of the moves with a jump over 5 x the median are moves where the stage used changed (`stage_used`), typically 3 -> 4 and back 4 -> 1 on the next move (a one-frame flicker). Cause: `solve_puppet.py:562-569`, a hard switch between "trunk frozen" and "trunk free" at 0.0011 H (about 2 mm) of miss; the two results differ, so crossing the threshold jumps. The press-start patch does not change this (still 20 mm per 2 mm step on plain, 239 mm on Rigify). The old solver also flips on Rigify out of reach (feet pinned: 1181 mm, 170 deg in one move; hips pinned 526 mm) — the solver study should look at both.

### F4. Switching a pin on or off in the middle of a drag yanks the joint — must fix before pins are switchable in the window

| (Rigify, nothing pinned, hand T2, 40 moves; switch at move 20) | puppet | old |
|---|---|---|
| hips PIN location switched ON: largest per-move jump at the switch | 514 mm, 31 deg (flash 549 mm, 652 mm back on the next move) | 738 mm, 75 deg |
| hips PIN switched OFF | 527 mm | 744 mm |
| plain biped, ON (hips had not moved yet) | 15 mm | 25 mm |

Cause: `code\puppet.py:1101-1102` (`_rebuild`) places every pin at `self.pose0.P`, the press position, also for a pin added later; the hips had moved 64 mm by move 19, so the pin pulls them back in one move. An animator expects "hold it where it is now". The builder tested a mid-drag toggle only for a neck LOCK (`C4c` here: 7 mm, fine). Picture: `pictures\rv2_rigify_during_drag.png` (right).

### F5. Auto-key: when only rotation is keyed, a drag moves the body on every frame — should fix

Every plan control keyed at frames 1, 11, 21, 31 but rotation channels only, drag at frame 16, the kit's key step (`keyed`, variant `rotonly`):

| drag | frames 1, 11, 21, 31 and 32..40 changed: puppet / old |
|---|---|
| hips (feet pinned), plain | 108 / 111 mm |
| hips, Rigify | 42 / 49 mm |
| hand, Rigify | 20 / 21 mm |
| hand at frame 11, plain | 1.0 / 1.0 mm |

Cause: `code\puppet.py:920-923, 929` decides "has no curve" per bone (`have` holds bone names), not per channel; the body control's location gets one key, which holds on every frame — the exact failure (d) fixed for whole controls. With every channel keyed (`all`) or arm controls without any curve (`noarm`) the keyed frames and the frames beyond the last key change 0.0 mm (claim (d) confirmed). Picture: `pictures\rv3_rotation_only_keys.png`.

### F6. Frames beyond the neighbouring keys still change (Bezier auto handles) — builder's open item, confirmed

Drag at 16 between keys 11 and 21: frames 1..10 change up to 82 mm (plain) / 66 mm (Rigify), frames 22..30 up to 21 / 80 mm (103 mm with the arm controls uncurved); the same size with the old solver (91 / 63, 28 / 72 mm); key frames themselves 0.000 mm; frames after the last key 0.0 (`keyed`, `all`/`noarm`). That is how Blender's auto-clamped handles behave when a key is added; a hand-placed key does the same.

### F7. LOCK stop: the locked joint itself still turns

Feet pinned, hips swept down and sideways, `puppet` (`pins`, B5):

| lock on the neck | neck vs chest | head vs neck | head in the room |
|---|---|---|---|
| none | 2.5 deg (plain) / 5.7 (Rigify) | 1.8 / 3.4 | 3.8 / 5.7 |
| LOCK stop | 3.1 / 6.8 | 0.0 / 0.0 | 4.8 / 7.7 |
| LOCK rotation | 0.0 / 0.0 | 2.8 / 5.9 | 4.7 / 8.0 |
| LOCK both | 0.0 / 0.0 | 0.0 / 0.0 | 6.9 / 13.1 |

So "IK influence does not pass this joint" holds for what hangs below the neck (the head is carried rigidly), not for the neck itself: to keep the head fixed on the chest the animator needs LOCK both. With the drag below the lock (head top dragged, LOCK stop on the neck) the whole body and its position are frozen (chest 0.0 deg), as described. Code: `code\puppet.py:1105-1110`. With the old solver every lock gives 0.0 here (it already carries the trunk rigidly). Suggest naming it after what it does ("hold everything beyond this joint rigid") or making stop also lock the joint's own turn.

### F8. Step time

Per mouse move (solve + write + one update), shipped code, `smooth` (480 to 720 moves per path) and `pins`:

| | puppet median | p95 | worst | old median / worst |
|---|---|---|---|---|
| plain, slow paths | 16 to 32 ms | 20 to 72 | 80 | 3 to 11 / 31 |
| Rigify, slow paths | 12 to 48 ms | 21 to 87 | 138 | 5 to 18 / 30 |
| multi-pin scenarios (B3, C1, C2, C5, both rigs) | 55 to 83 ms | | 106 | 9 to 20 / 25 |
| with the press-start patch of F1 | 50 to 84 ms | 52 to 92 | 140 | |

The report's "28 ms vs 13 ms median" is the median of per-scenario medians; its own Rigify S1 and S2 rows are 52 and 60 ms median. At 60 Hz a frame is 16 ms.

### F9. Contradictory pins and out of reach

At release the pins hold: both feet pinned and the hand pulled 1.2 m forward, pins 0.22 mm (plain) / 0.35 mm (Rigify); hands and feet pinned and the hips pulled 400 mm down: pins 2.3 / 1.7 mm, the target is missed by 262 / 267 mm, as it must be. During those drags on Rigify the pins are up to 60 mm off (F2) and the body jumps up to 186 mm per move (F3); the old solver flips there (F3). No joint limit was exceeded by `puppet` (largest share used 1.00); the old solver read back 1.02 on Rigify (B6).

### F10. Ball of the foot pinned, hips lowered: the heel goes through the floor

Balls of both feet pinned (location), hips up 80 fwd 100: balls stay (0.011 mm), heel lifts 76 mm, foot turns 36 deg — as an animator wants. Hips down 150: the ankle goes 135 to 142 mm below its start, i.e. through the floor (both solvers). No floor exists (builder says so); worth a note in the UI.

### F11. Modal operator: units and pins

`code\drag_op.py:83, 92-94, 110` pick joints and build the drag plane from `pose.P`, which is in puppet units (world x K), and pass the mouse ray hit (world) to `sess.move`. K is 1 for both test rigs, but any character outside 1.0 to 2.6 m tall (map default) gets K != 1 (scaled 0.01: K = 94) and picks and drags in the wrong place. `drag_op.py:89` passes no `pin_specs`/`locks` (the report says so). Not tested in a window.

### F12. Write-back skips a control whose solved change is exactly nil, even if it was already written (latent)

`code\puppet.py:639-640`: `_nil_change` leaves a control alone when the solved change since press is nil, assuming its channel still holds the press value. When the same session already wrote it (the pose went out and came back exactly), the rig keeps the stale value. Shown with the press-start patch alone: plain biped 77 mm off the solver's pose (`out\rvp_plain_harm_press.json`); fixed by adding `c not in self.changed` (`review\code_press\puppet.py:639`, then 0.0 mm). In the shipped code it can bite with the `press_a`/`press_abc` presets (the touch shortcut returns the press pose) and with any future "reset this joint" feature; it is transient there because the touch rule restores at release.

### F13. Small-press thresholds are absolute, not relative (low)

`code\puppet.py:40`: the touch rule `TOUCH_MM` is 0.005 mm in the world; the location tolerance `KEY_TOL_MM` is 0.005 "mm" of the bone's own channel units; the rotation tolerance is 0.002 deg. Plain biped scaled by 0.01 (18.5 mm tall), 1 and 100 (`scale`, `out\rvp_plain_scale_*.json`): a hand drag of 1e-4 of the height (0.0019 mm) is a "touch" at scale 0.01 and writes nothing; at scale 1 the touch rule ends at 3e-6 H; at scale 100 it never applies (1e-7 H = 0.019 mm already counts). The kept/restored control counts are otherwise identical across scales (channel units do not change with object scale). Harmless for human-sized characters; tie both to the character height if tiny or giant rigs matter.

### F14. Report honesty

Numbers: I recomputed 22 rows of the stage 2 tables (S1..S8, N1, N4, N10, both rigs; miss, pins, free parts, step times) and the timing summary (28.3 / 92.0, 13.4 / 24.8 ms) from `results\s2_*\main\*.json`: all match. The FREEZE hashes match (both folders), `solve_gen.py` and `skel_gen.py` are byte-identical to 4.1, and every changed line from 4.1 carries `V5` (only blank lines are unmarked). Pictures: I looked at 13 sheets (`rigify_S1, S4, S6, S8, N9, N10, E1, E2, E3, E4b`, `plain_S4, N5` and the captions of `rigify_S1`, `plain_S4`, `rigify_N9`, `rigify_S8` against the JSON): captions agree (step ms differ by 1 to 2 ms from the JSON field); the old-solver columns show broken poses faithfully (arm flung, body folded: S1, S4, S8, N9, N5); `puppet` poses look plausible, except E2 (head bent back on the neck when the chest is pushed, "head lags") and N10 (arms float up, feet go 294 mm through the floor, both solvers drop the feet). A skeleton line sticks out above the head in the plain sheets (head-top tip drawn past the mesh). What the report leaves out: every stage 2 number is taken after `release()` (fit with up to 10 updates), one drag from rest; so "pins held as well as the old solver" and "free parts move much less" are true at release, and say nothing about the pose during the drag (F2, F3), about returning (F1), or about switching pins mid-drag (F4).

## 3. What I confirmed, what I could not test

Confirmed (with my own runs):
- A press with no movement: 0.000 mm on the mesh during and after, both rigs, both solvers, rest and posed starts, five dragged joints, with and without pins (`harm`/`touch`, 40 rows). Drags of 0.001 and 0.004 mm keep 0 controls.
- Cancel by snapshot restore (the modal's Esc): 0.000 mm. The same drag repeated 3 times: 0.000 mm.
- Existing keys: the keyed frames themselves change 0.000 mm after a drag and the key step, frames after the last key 0.0 (except F5). Bracket keys for controls without curves work with Bezier keys (0.0 mm at and beyond the neighbouring keys).
- Single straight drags split into 1/2/5/10/20/40/100/200 moves (shipped code), worst difference between any two splits over six cases: `puppet` 30 mm (plain, out of reach; 8.6 mm in reach) / 89 mm (Rigify, S1 T1), old 291 / 524 mm (`split`). So for one-way drags `puppet` is less path dependent than the old solver; the trouble is coming back (F1).
- Pins at release: reachable cases hold within 0.03 mm; PIN rotation only: hand turns 0.03 deg (plain) / 0.00 deg (Rigify) while it moves 150 / 227 mm; LOCK rotation on the wrist: 0.000 deg bend; pin at a point mid-forearm held within 0.72 mm, mid-thigh 0.94 to 1.3 mm (targets not reachable with the pin); three and five pins together: 1.0 to 1.1 mm (out of reach).
- Stage 1 (a): CloudRig map T, stored IK spine, hand 0.06 H split into 1, 2, 3, 5, 7, 10, 20, 40, 100 moves: 6.68 mm every time, FK-Spine / FK-Chest hidden basis 0.0 deg; at 0.12 H: 30.52 mm every time (`out\cloud_moves_T_*.json`, harness `scripts\rv_cloud_rv.py`).
- Stage 1 (b): quaternion keys 340, 350, 355, 358, 359, 359.5, 360.5, 361, 362, 365, 370, 380, 540, 700, 720 deg apart: tool key equals the careful hand key within 0.001 mm (Rigify arm) / 0.008 mm (Rig Creator arm); exactly 360: 772 / 815 mm (reproduced). The failing band is only exact 360 (the length floor 1e-6 means |D - 360| < 0.0002 deg) (`out\qband_*`).
- Stage 1 (c) small press: see F13; (f) `translate.rotates`: every plain-biped run here uses it, no problem seen.
- Default solver path unchanged: FREEZE OK, code diff as above.

Not tested: a real window, real mouse, undo, auto-key from the operator; IK mode; any rig other than the plain and Rigify bipeds in stage 2; stage 1 claims (e) (crash fix) and (g) (whole-kit regression against 4.1) were not re-run, only checked by code diff; ARP and Mixamo; the 0.1 mm drag control counts of (c) with the default solver; quaternion near-360 on the body control; spring values other than 1; whether animators prefer the `puppet` look.

## 4. Pictures

Drawn from the evaluated rig mesh (`scripts\draw_rv.py`, captures from `rvp.py`): pale ghost = reference, blue = compared, red = mesh more than 20 mm away.
- `pictures\rv1_out_and_back.png` — F1: same mouse point, out-and-back vs direct; plain and Rigify, old and `puppet` (301 / 297 mm vs 0).
- `pictures\rv2_rigify_during_drag.png` — F2: what the window shows after one update vs the solver's pose (83 mm, pinned foot balls off); F4: the move where the hips pin is switched on (549 mm flash).
- `pictures\rv3_rotation_only_keys.png` — F5: frame 1, fifteen frames from the drag, after a hips drag keyed at 16 with rotation-only keys (108 / 42 mm).

## 5. Must-fix list before a live window

1. Return to the same pose for the same mouse position (F1): start each move from the press pose (or let frozen stages relax toward the press pose), and fix the nil-change skip (F12). Then bring the step time back down.
2. No pops at stage changes (F3): blend between stages or keep the stage chosen at press with hysteresis; measure per-move jumps, not end poses.
3. Rigify: write-back that matches the solver every move (F2): predict constrained parents, or run enough updates per move (4 measured), or draw the puppet skeleton during the drag and write at release (variant `b`).
4. A pin switched on mid-drag holds the joint where it is at that moment (F4).
5. With auto-key: bracket per channel, not per control (F5).
6. Step time p95 under about 30 ms (F8); `drag_op.py` in puppet units and passing pins/locks (F11).
