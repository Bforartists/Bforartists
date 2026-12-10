# Review of v5.5 (Puppet Pose window edition): independent check

All runs headless (`bforartists.exe -b --factory-startup -t 1`), each on a fresh copy of the rig in `review\tmp\<run>` with its own user-resources folder (`scripts\rr.sh`). No window was opened, no process was touched, no add-on was enabled, nothing outside `v5_5_window\review\` was written. Every script takes the code folder as an argument; every result file records it (`code` field), all v5.5 runs point at `v5_5_window\code`. Every drag is measured per mouse move (one `Drag.move` per move, the evaluated rig read after every move). The task runs use the window clock pattern of `v5_3\review\scripts\rvw.py` (16.7 ms mouse events, 8 ms timer, coalescing, settle / polish, release). Up to seven of my runs ran in parallel and other jobs may share the machine: **millisecond numbers are indicative only**.

Kit check: `code\puppet.py` and `code\solver\solve_puppet.py` are byte-identical to `v5_3_window\code` (sha1 `ac71e0e2…`, `bbef760b…`); the two Rigify maps differ only in the 16 `read` fields.

Scripts: `review\scripts`. Raw output: `review\out\q1` .. `out\q9`. Logs: `review\logs`. Patch: `review\code_patch` (only `puppet_window.py` changed, diff in `code_patch\puppet_window.diff`, 3 hunks, every changed line marked `RV55`).

## Verdict

| rig | as delivered | with the patch in `review\code_patch` |
|---|---|---|
| (a) plain biped | **not ready** | **ready with warnings** |
| (b) Rigify biped (`-Rig rigify`, ORG map) | **not ready** | **ready with warnings** |
| (c) variety rigs (generic launcher) | **not ready** | **ready with warnings** (fix the quadruped notes or add `"default_pins": true`) |

Why not as delivered, on every rig:

1. **The overlay text is gone whenever a joint is hovered, and during every drag** (finding 1). One statement slipped into a comment in v5.5. The key hints, the legend, the messages ("2 pins held away ..."), the red "could not follow" line, the notes and the title are not drawn. Fix B depends on that message. One line, proven.
2. **Moving the whole character (Rigify `root`, or the armature object) makes every pin hold 300 mm away, and the next drags pull the character back** (finding 2). The hips were dragged 187 mm back in a 30-move hand drag. Small window-only change, proven.

Fix A, C, D and the launcher (E, H) hold. Undo is exact (449 random undo/redo checks on v5.5, 0 mismatches). Fix G: the builder measured a situation where both maps behave alike (and counted joints, not moves); after every Ctrl+Z, hand edit or re-entry the ORG map is far better. Keep `readorg` for `-Rig rigify` (question 4).

## Answers to the questions

### Q1. Fix A (clamped press read, press offset on pins, overlay at the rig): holds

Script `q1_fixA.py`, 13 starts on Rigify (FK and IK), 10 on the plain rig, 7 drags each. Out `out\q1\q1_*.json`. Same cases on v5.3, v5.5 with both Rigify maps.

| start (Rigify, made with the rig's own controls) | outside the limits | 10 mm drag moves | first frame, unrelated joints | touch writes | pinned joint, first frame / end (5 pins, chest drag) | v5.3 pinned end |
|---|---|---|---|---|---|---|
| right arm turned 115° (v5.4 review) | 0° with ORG read (114.9° is a DEF-read artefact) | 10.0 mm | 0.0 mm | 0.0000 | 0.01 / 1.7 mm | 42.8 mm |
| deep crouch (v5.4 review) | 21.6° | 10.0 | 0.0 | 0.0000 | 0.02 / 0.9 | 112 |
| head turned 80° (v5.4 review) | 4.2° | 10.0 | 0.0 | 0.0000 | 0.01 / 1.7 | 1.7 |
| blind: left leg kicked 135° | 20.4° | 10.0 | 0.0 | 0.0000 | 0.04 / 0.6 | 297 |
| blind: wrist bent 100° | 31.2° | 9.9 | 0.0 | 0.0000 | 0.01 / 1.7 | 1.7 |
| blind: spine bent 80° | 14.2° | 10.0 | 0.0 | 0.0000 | 0.02 / 0.9 | 141 |
| blind: chest twisted 40° (`chest`) | 4.2° | 10.0 | 0.0 | 0.0000 | 0.04 / 2.4 | 51 |
| blind: chest twisted 55° | 15.4° | 9.6 | 0.0 | 0.0000 | 0.14 / 7.6 | 188 |
| blind: `spine_fk.003` twisted 40° | 14.2° | 9.7 | 0.0 | 0.0000 | 0.14 / 7.2 | 173 |
| blind: IK legs, foot moved + turned, other foot pulled down 150 mm | stretch | 10.0 | 0.0 | 0.0000 | 0.09 / 4.6 | 147 |

- **No freeze.** Every 10 mm drag moved 9.6-10.0 mm, every 200 mm drag 192-200 mm (`dragged_per_frame` in the json: no dead frames).
- **No snap of untouched limbs.** First-frame move of joints outside the dragged chain: 0.0 mm in every start. Largest frame of those joints during a 200 mm drag: 3.2-5.2 mm (ordinary follow). Mesh, first frame: 3.8-4.0 mm for a 200 mm drag.
- **Do no harm.** A touch changes no channel (0.0000) in all 23 starts. The out-of-limit joint stays as posed: violation before / after the large drag 21.6 / 21.5°, 20.4 / 20.0°, 14.2 / 13.9°, 15.4 / 15.4° (Rigify ORG map).
- **Plain rig:** its automatic map has wide limits; none of the 10 starts left them. Every number equals v5.3.
- Two small things remain, both not window bugs: kicked leg + both feet pinned + hips down: the hips go 37 of 100 mm and the kicked foot slips 13.5 mm (the solver holds the leg at its limit). Deep crouch: the hips cannot go lower (0.8 mm), the knees are at their 150° stop, same as v5.3.
- **IK legs with a stretched leg:** the pinned stretched foot slides 69 mm while the hips go down. That is finding 4 (kit), not fix A.

**The 40° chest twist (the CloudRig 269 mm snap): measured on Rigify, it is not a snap here, it is a miss.** Hand drag 150 mm forward after a hand-made twist:

| twist (Rigify `chest` control) | press-read loss | first frame, whole body / mesh | hand misses the mouse at release | feet pinned: slip |
|---|---|---|---|---|
| 0° (rest) | 0 mm | 2.9 / 3.0 mm | 0.5 mm | 0.0 |
| 20° | 0 | 5.9 / 5.9 | 1.8 | 0.0 |
| 40° | 57 | 7.7 / 7.7 | 12.3 | 0.0 |
| 55° | 211 | 7.3 / 7.4 | 31.7 | 0.0 |
| 40° on `spine_fk.003` | 194 | 6.8 / 6.8 | 33.5 | 0.0 |

v5.3 and v5.5 give the same misses. The cause is the press read clamping spine3 to the map's twist box (`puppet.py:448`, box ±0.45 rad per spine joint in the map). Rigify's relative writer keeps it a miss; CloudRig's chest read carries the whole twist, so it snapped there. **Scope: map (twist range) and kit (the clamp), not the window.** The window cannot help without reading unclamped, which v5.4 proved freezes the solver.

Proof that the map can fix it: a copy of the ORG map with the spine twist (local y) range widened to ±1.0 rad on spine1-3 (`review\maps\rigify_readorg_twist10.json`, `out\q1\q1_rigify_twist10.json`): press-read loss 0 mm at 40° and 55°, hand miss 3.0 / 3.7 mm (was 12.3 / 31.7), pins 0.7-1.1 mm. Not checked: what the wider twist does in extreme pulls (the CloudRig review saw the chest twist to 57° in T02). I do not recommend changing the map before the try; tell the animator to twist the chest with the tool, not by hand past about 30°.

### Q2. Fix B (pins and hand edits)

Scripts `q2_pins.py` (cases), `q6_random.py` (random sessions, instrumented). Out `out\q2`, `out\q6`.

**What works as designed** (Rigify ORG map; plain gives the same numbers):

| case | result |
|---|---|
| FK body (`torso` / `Hips`) moved 128 mm, feet pinned | pins stay planted (moved 0.0 mm on re-entry), message "2 pins held away ... 128 mm" |
| next drag (hand) | each foot is pulled back exactly 6.0 mm per mouse move: 3 moves 18 mm (110 mm still away), 12 moves 72 mm, then a 30-move drag closes the rest (0.0 mm) |
| undo 2, redo 1 around it | pose and pins exact (random sessions below) |
| leg posed on purpose (FK thigh 35°, IK `foot_ik` moved) | the pin follows (505 / 170 mm), next drag moves that foot 0.0 / 0.1 mm, the other foot 0.0 |
| IK legs, body moved | feet do not move, nothing is away |
| frame change, no animation | pins hold (0.0 mm) |
| torso animated 1-20, auto key, drag on 20, back to 1 | pins planted again on 20 (feet moved by the drag 0.0 mm); back on frame 1 the feet are on the original plant (0.0 mm) |
| tool re-entry, nothing changed | nothing moves, no message |

**The builder's 65.6 mm: found.** I instrumented every pinned joint of every random drag (`q6_random.py`: away at press, ramped, gap before and after). 60 sessions, 459 drags, 252 pinned-joint rows. Every pinned joint that moved more than 2 mm was a pin that was already away at press and was being pulled back by the ramp: 4 on plain (worst 69.6 mm, gap 69.6 mm closed to 0.0), 11 on Rigify (worst 72.0 mm = 12 moves x 6 mm, gap 351 mm). **0 pinned joints moved that were not away.** The pins were made away by hand edits with the rig's body controls (plain `Hips`; Rigify `torso`, `hips`, `chest`). So the builder's guess is right, and it is not a slip.

**Problems with the rule** (most severe first):

1. **Whole-character move: every pin holds far away and the next drags drag the character back** (finding 2, must-fix, patched).
2. **Rig controls the map does not know count as "not posed".** Rigify heel roll (`foot_heel_ik.L` 30°): the foot is away 85 mm and held; the next hand drag undoes 75 mm of the roll. Rigify `hips` control tilted 25° (FK legs): feet held 461 mm away, pulled 72 mm per 12-move drag. Rigify `chest` control: a chest pin is held 17 mm / 23° away. Not window-patchable in general (the map does not name these controls). Warning for the animator; long term, list such controls in the map, or decide by geometry (the joint moved against its limb root).
3. **The frame rule is too wide.** `check_pins` re-plants every away pin when the armature has any action (`puppet_window.py:406`, `:417`). With only an arm animated, a torso moved by hand (not animated) and both feet planted, one frame change re-plants both feet 128 mm off the plant (`B8b`). The plant is lost although the torso is not animated. Better: re-plant only pins whose joint the frame change moved (compare with the joint positions of the last check).
4. **Trunk pins are not consistent.** On Rigify a chest (spine3) pin follows a `torso` move (its chain reaches the anchor spine2), on the plain rig it holds (`B6`). On Rigify the head pin holds while the chest pin follows, so the next 12-move hand drag bends the neck from 2° to 22°. Hips follows on both.
5. **The pull runs during any drag.** An away pin is pulled 6 mm per solved mouse move whatever is dragged (`advance_ramp`, `:127-139`; `RAMP_MM`, `:42`). In a window the solver runs about 30-60 steps a second while the mouse moves, so a 128 mm away foot slides home in roughly 0.4-0.7 s of the next drag (estimate from step rates, not measured in a window). It is visible as skating feet. It is predictable only if the animator can read the message, which v5.5 does not draw while a joint is hovered (finding 1).
6. Small: after the frame rule re-planted pins on frame 20, going back to frame 1 says "pins moved with their limbs (you posed that limb)" (`B8c`). The animator did not.

My judgement: the rule is right for its main case (body moved, feet stay), and the builder's two choices are defensible: re-planting on frame change of an animated rig avoids keying a foot into another frame's place, and trunk pins following the body control is reasonable. They need finding 1 fixed so the animator sees it, finding 2 fixed, and the frame rule narrowed (should-fix). Tell the animator: after moving the whole character use C (clear all) on the unpatched build; after heel roll or Rigify `hips` / `chest` edits, press X on the pins that say AWAY.

### Q3. Fix C and D (revert / open, register, meta-rig): hold

Script `q3_file.py`, out `out\q3\q3_main.json`, `q3_savedcheck.json`.

| check | result |
|---|---|
| register twice | 1 handler of each kind (undo, redo, load, save, depsgraph), timer once |
| unregister | 0 handlers, timer gone, Core off |
| revert (same file) | handlers and timer present, tool on, pins come back from the file, pin, drag, Ctrl+Z: pin vs joint 0.0 mm |
| tool left, Ctrl+Z / redo | meta-rig visible, no `_puppet_hid` left |
| tool active, Ctrl+Z x2 | meta-rig hidden again by the next tick |
| save while active | file written with the meta-rig visible, no `_puppet_hid`; opened fresh: visible. Session hides it again at the next tick |
| open another file | tool off, nothing hidden or shown there |

Small issues (nice-to-fix):
- **Save As, then File > Revert switches the tool off** (`load_post` compares with the path at setup, `:958`). Update `CORE.filepath` in a `save_post` handler.
- **The session is dirty right after every save** (the hide flags flip around the save): quitting always asks to save. Harmless.
- Reopening the first file after another one leaves the tool off until the launcher runs again (console message only).
- The pins property (1285 bytes, `_puppet_pins_v55`, hidden from Custom Properties) is saved in the file. A later session's undo to the loaded state brings those pins back (finding 6 of v5.4, not addressed).

### Q4. Fix G: who is right about the `readorg` map, and why

**Both measured correctly; they measured different situations. The earlier reviewer is right about the map. Keep `readorg` for `-Rig rigify`.**

Why the builder saw no gain:
- **The window remembers the solver's pose between its own drags** (`Core.get_pose`, `puppet_window.py:271-272`, `from_mem`). The rig is read only when the remembered pose no longer fits: after Ctrl+Z, a hand edit, a frame change, re-entry, a file load. Only then does the DEF read lose the arm and thigh roll (the DEF bone carries half of it).
- The builder's `t_map.py` reset the pose before every drag (one drag per start) and counted the **joints named on the release line** (`len(result["unfollowed"])`, at least 1 per drag), not unfollowed moves. Its hand edits included spine, neck and head quaternions, which both maps read the same way, so every drag had 1-2 joints listed in both maps (40 / 40; 44 / 59 is noise).
- The earlier reviewer's harness (`rvr.py`) reads the rig at every press and counts per-move entries: exactly the case where the DEF read hurts.

Same tasks (T01-T17, two mouse routes, 84 drags), three ways (`q4_wtasks.py`, `rvr.py`; out `out\q4`):

| | DEF map | ORG map (`readorg`) |
|---|---|---|
| kit harness (`rvr.py`, read at every press): unfollowed moves | **1829** | **217** |
| same: T09 hand miss / T01 hand miss | 256 / 129 mm | 3.1 / 1.1 mm |
| same: pin capture offset, worst | 51.5 mm | 0.0 mm |
| **window pattern, press reads the rig** (as after Ctrl+Z / hand edit / re-entry): unfollowed moves | **1825** (19 drags) | **205** (4 drags, T02 and T07: spine) |
| same: press-read loss, worst | 215 mm | 56 mm (spine only) |
| same: hand miss T09 / T01 | 172 / 63.5 mm | 2.9 / 1.1 mm |
| same: pinned joint moved, worst (T17 lets the hips pin go on purpose, excluded) | 2.3 mm | 2.9 mm |
| window pattern, consecutive drags (remembered pose) | 0 unfollowed, T09 miss 3.1 mm | 0, 3.1 mm |
| `rtcheck.py` round trip (30 random poses) | FAIL: upper arm / thigh 17.2° (single control), 28.8° (random), clamp loss 203 mm | FAIL on the spine only (spine1 22.3°, spine2 11.2°: the known spine fact); limbs below 2° |
| steps (window pattern, read case), median / p95 / max ms | 12.7 / 23.4 / 60 | 11.2 / 22.1 / 63 |
| pops (rvw rule) | 43, worst 87 mm | 49, worst 87 mm |

Thanks to fix A the pins hold with both maps (≤ 3 mm), so the DEF map's damage shows as the dragged hand missing the mouse by up to 172 mm and a red "could not follow" line on most drags, after every undo or re-entry. The ORG map removes that. The remaining 205 unfollowed moves are the spine (T02, T07), the same in both maps.

**Recommendation: `-Rig rigify` = `rigify__biped_light__readorg.json` (as delivered). Keep `-Rig rigify_def` as the fallback.** Fix TRY_ME line 54 ("measured the same ... slightly worse in one"): it is measurably better after every Ctrl+Z, hand edit and tool re-entry.

### Q5. Launcher (fix E, H): holds; notes and default pins need care

Dry runs (`-DryRun`) from a copy of the launcher in a folder with spaces (`review\tmp\dry kit copy\`), out `out\q5\launcher_dryrun.txt`: `-Rig plain`, `-Rig rigify`, `-Rig rigify_def` and all six variety launch files print a correctly quoted command line. Headless load of each launch file on a copy (`q5_launch.py`, `out\q5\launch_*.json`):

| launch file | prepare | joints | drag (80 mm) | root pin moved | Ctrl+Z | notes: sidebar lines (38 chars) / overlay | default pins |
|---|---|---|---|---|---|---|---|
| arp | ok | 26 | 80.0 mm | 0.0 mm | exact (0.0) | 43 / 6 + pointer | key absent; forced: 4 pins, 0.0 mm |
| rigcreator | ok | 27 | 80.0 | 0.0 | exact | 48 / 6 + pointer | absent; forced: 4 pins |
| mixamo | ok | 27 | 80.0 | 0.0 | exact | 16 / 6 | absent; forced: 4 pins |
| cloudrig | ok | 26 | 80.0 | 0.0 | exact | 16 / 6 | absent; forced: 4 pins |
| quadruped | ok | 36 | 78.8 | 0.02 | exact | 28 / 6 + pointer | **absent**; forced: 8 pins (paws + ends), 0.0 mm |
| tube | ok | 13 | 79.6 | 0.03 | exact | 12 / 5 | none in the map |

- `default_pins` works (8 paw pins on the quadruped, exactly on the joints), but **no launch file sets it**. The quadruped notes say "the four paws are pinned by default": the animator starts with none. Add `"default_pins": true` to `variety\quadruped\launch.json` or change the notes.
- The tube notes recommend `maps/T12__tentacle.json` for an even bend, but the launch file loads `T12.json`.
- **The Notes box sits above the joint switches and the pin list** (`puppet_window.py:710-712`). With 43-48 lines (arp, rigcreator) the switches, Clear all and the pin list with "AWAY" are pushed below the bottom of a 900 px window. Make the box a collapsed sub-panel or put it last.
- `-DryRun` is not side-effect free: it copies the blend into `session\`, writes the launch json, creates the settings folder and runs one headless Bforartists to write the preferences (`launch_user_window.ps1:49`, `:50`, `:59`, before the dry-run return at `:65`).
- The script sets `BLENDER_USER_RESOURCES`, `TEMP`, `TMP`, `PYTHONDONTWRITEBYTECODE` in the caller's PowerShell session (`:53`, `:55`). Started with `.\launch_user_window.ps1` they stay set after it returns: a Bforartists started later from the same console would use the puppet's settings folder. Restore them at the end, or tell the animator to use a separate PowerShell window per launch (TRY_ME already says "one separate window per command").

### Q6. Random sessions with undo / redo: exact

`q6_random.py` (the v5.4 review's op mix plus instrumentation), out `out\q6`. A third of the sessions in Auto key.

| run | sessions | undo/redo checks | mismatches (pose, pins, keys) | handler ran | pinned joints moved > 2 mm (cause) |
|---|---|---|---|---|---|
| plain v5.5 | 30 | 165 | **0** | every time | 4, all away pins pulled back |
| Rigify v5.5, ORG map | 30 | 165 | **0** | every time | 11, all away pins pulled back |
| Rigify v5.5, DEF map | 20 | 119 | **0** | every time | 0 |
| plain, patch | 30 | 165 | **0** | every time | 4, same |
| Rigify ORG, patch | 30 | 165 | **0** | every time | 11, same |

Key counts were checked at 40-42 undo/redo steps with keys per run.

### Q7. Against v5.3 on the plain rig

`q4_wtasks.py` with the window clock pattern, v5.3 (`v5_3_window\code`) and v5.5 run at the same time (same load). Blind set W1-W7 (designed for this review: hand to the other hip, kneel, look back over the shoulder, hands on a table + hips back, kick back, hand to the floor at the side, shoulder shrug), 2 routes each, 24 drags; also T01-T17 (84 drags) and W with the press reading the rig (`clearmem=1`). Out `out\q7`.

| | v5.3 | v5.5 |
|---|---|---|
| W: step ms median / p95 | 8.0 / 18.6 | 8.0 / 18.6 |
| W: step ms worst (one frame) | 34.1 | 73.9 (one outlier; patch run 61.4; read-case run 36.3) |
| W: pops (all / in reach), worst | 19 / 9, 43.3 mm | 23 / 9, 43.3 mm |
| W: pin slip, worst frame / at release | 2.34 / 2.33 mm | 2.34 / 2.33 mm |
| W: first frame, worst joint | 0.69 mm | 0.69 mm |
| W: hand miss at release, median | 1.89 mm | 1.90 mm |
| W, press reads the rig: pops / slip | 17 / 2.34 mm | 31 / 2.34 mm |
| T01-T17: step ms median / p95 / worst | 7.8 / 17.5 / 45.6 | 7.8 / 17.4 / 47.1 |
| T01-T17: pops (in reach), worst | 42 (32), 74.2 mm | 42 (33), 82.6 mm |
| T01-T17: slip worst / at release | 2.62 / 2.42 mm | 2.64 / 2.43 mm |

Per task everything is equal to 0.1 mm except the pop count of W6 (hand to the floor at the side, out of reach most of the way). I ran W6 five times per version: v5.3 7, 9, 12, 12, 7 pops (worst 20-38 mm), v5.5 8, 9, 13, 16, 21 (worst 22-31 mm). The pops are timing-dependent (budgeted steps) and the ranges overlap; the worst size is not larger. **Nothing measurably worse on the plain rig.** v5.5 adds no work per step (the pin check runs at press, the ramp is idle without away pins).

## Findings (most severe first)

### 1. MUST FIX: the overlay draw stops at the hover label (v5.5 regression)
- **Cause:** `puppet_window.py:850`. The edit for "away n mm" moved `blf.size(0, 13 * s); w, h = blf.dimensions(0, t)` into the comment at the end of the line. `w` is then unbound at `:851`; the exception is caught at `:887` and the rest of the overlay is skipped. Printed once to the console ("puppet overlay error: UnboundLocalError").
- **When:** whenever `CORE.hover` is set: the mouse within 45 px of a joint, and during every drag (`invoke` sets `hover` to the dragged joint, `:511`).
- **What is lost:** key hint line, legend, the "pins held away / moved with their limb" messages, the red "could not follow" line, "release stopped early", step times, the notes and the title. Dots, pin markers, AWAY lines and the drag line are still drawn (they come before `:850`).
- **Measured** (`q8_overlay.py`: the real `_draw_overlay` with stand-ins for gpu / blf / context; out `out\q8`): no hover: 13-14 texts drawn, no error. Joint hovered or during a drag: **0 texts**, `UnboundLocalError`. Patch: 13-16 texts in all five cases (hover label included), no error.
- v5.1-v5.4 had the statement (grep: `v5_4_window\code\puppet_window.py:695`).
- **Fix:** one line (patch hunk 3).

### 2. MUST FIX: a whole-character move makes every pin hold far away and pulls the character back
- **Cause:** `limb_controls` / `limb_sig` (`:343-368`) know the limb's own controls and the body control, but not what carries the body control (Rigify `root`, through `MCH-torso.parent`'s Armature constraint) and not the object transform.
- **Measured** (`q2_pins.py` B4, Rigify ORG, feet and left hand pinned, character moved 300 mm sideways, then a 12-move and a 30-move hand drag):

| moved with | v5.5: pins on re-entry | next drag: pinned joints moved | after the 30-move drag: pins back toward the old place | hips dragged | patch |
|---|---|---|---|---|---|
| Rigify `root` | held 300 mm away | 72 mm each | 252 mm | 187 mm | pins follow 300 mm, next drags 0.0 mm, hips 5.5 mm (the dragged hand's normal follow) |
| armature object (Rigify) | held 300 mm away | 72 mm | 252 mm | 37 mm | same, 0.0 mm |
| armature object (plain) | held 300 mm away | 72 mm | 252 mm | 37 mm | 0.0 mm |

- **Patch** (hunk 2): every pin's signature also holds the object's `matrix_world` and the channels of every bone that carries the body control (parent chain and Armature / Child Of targets). Proven: B4 fixed on both rigs, every other q2 case unchanged (B1 feet still held; B2 still follows), 330 random undo/redo checks exact.

### 3. SHOULD FIX: the frame rule re-plants pins that the frame change did not move
See Q2 problem 3 (`:406`, `:417`, measured `B8b`: plant lost by 128 mm).

### 4. WARNING (kit): a pinned IK foot on a stretched leg slides
- **Measured** (`q9_ikstretch.py`, Rigify IK, `foot_ik.R` pulled down 0 / 50 / 100 / 150 mm, feet pinned, hips 100 mm down): stretched foot slides **0.1 / 22.6 / 45.7 / 68.8 mm** with location pins; **0.0-0.3 mm** with location + rotation pins (P and O). v5.3: identical.
- **Cause, proven:** the kit's relative IK-target write turns the lever "control head at press minus the model's foot at press" with the foot's rotation (`puppet.py:705-709`). On a stretched leg the lever is the stretch (the model has rest lengths); the free foot turns 26.7°. Predicted 2·lever·sin(θ/2) = 22.6 / 45.6 / 68.7 mm, measured 22.6 / 45.7 / 68.8 mm.
- **Workaround for the animator:** pin feet with P **and** O on Rigify IK legs. **Kit fix:** take the lever from the rig's joint at press (the window knows the offset), not the model's.

### 5. NICE (patched): a false "could not follow" line after every drag that starts from a pose the map cannot read
- The kit compares rig and solver absolutely (`puppet.py:898`, `:1459`). After a hand edit outside the limits every move is listed (13 of 13 moves, `out\q1`, `unfollowed_moves`), although the relative write followed.
- Patch hunk 1 keeps only joints whose change since press differs from the solver's (rig now vs solver pose minus the press offset); the kit's list stays in `unfollowed_kit`. Rigify ORG map, 13 starts x 7 drags (`out\q1\q1_rigify_v55org_b.json` vs `q1_rigify_patch.json`): drags with a red line 61 → 12. The 12 left are real: IK legs (shin 27-231 mm, the stretched foot 69 mm), and 6-15 mm misses after a twist or spine past the limits.

### 6. SHOULD FIX (notes): the quadruped's default pins, the tube's map, the Notes box position
See Q5.

### 7. NICE: rule details, file details, launcher details
Q2 problems 2, 4, 5, 6; Q3 small issues; Q5 dry-run side effects and environment variables.

## Must-fix vs nice-to-fix

Must-fix (both small, window-only, proven in `review\code_patch`):
1. Finding 1: restore `blf.size(0, 13 * s); w, h = blf.dimensions(0, t)` at `puppet_window.py:850`.
2. Finding 2: object transform and body-control carriers in the pin signature.

Should-fix before the variety try: quadruped `default_pins` or notes; Notes box below the pin list. Should-fix soon: the frame rule (finding 3).

Nice-to-fix: the relative red line (patched, finding 5); `save_post` to keep `CORE.filepath`; dirty flag after save; dry-run side effects; environment variables; TRY_ME wording on the ORG map; the frame-rule message; trunk pin consistency; a note in TRY_ME about pinning IK feet with P and O.

## Launch commands I consider safe for the animator

Only after the two must-fixes are applied to `v5_5_window\code\puppet_window.py` (the 3 hunks of `review\code_patch\puppet_window.diff`; hunk 1 is the nice-to-fix red line and may be left out). One new PowerShell window per command (the script leaves environment variables set in its console). Add `-DryRun` first if in doubt.

```
<work>/window/v5_5\launch_user_window.ps1 -Rig plain
<work>/window/v5_5\launch_user_window.ps1 -Rig rigify
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\arp\launch.json
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\rigcreator\launch.json
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\mixamo\launch.json
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\cloudrig\launch.json
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\tube\launch.json
<work>/window/v5_5\launch_user_window.ps1 -Launch <work>/variety\quadruped\launch.json   (after "default_pins": true is added, or tell the animator to pin the four paws with P)
```

`-Rig rigify_def` only as a fallback. Warnings to hand over with them: pin Rigify IK feet with P and O; after Rigify `hips` / `chest` / heel-roll edits press X on pins that say AWAY; do not twist the chest by hand past about 30° on Rigify (the next drag misses by 12-34 mm); an away pin slides home during the next drag of anything.

## TRY_ME vs measured

| TRY_ME says | Measured |
|---|---|
| "Rigify no longer freezes or snaps ... a 10 mm drag moves 10 mm" | True: 13 Rigify starts, 9.6-10.0 mm, 0.0 mm first-frame move of untouched joints. |
| "Pinned hands and feet no longer jump on the first frame" | True: first frame ≤ 0.51 mm. But a pinned foot on a stretched IK leg slides up to 69 mm during the drag (finding 4). |
| "The overlay says which of the two happened" | Not readable: the overlay text is skipped while a joint is hovered and during every drag (finding 1). |
| "If you move the body by hand ... the feet pins stay where they were planted" | True for `torso` / `Hips`. Also true, wrongly, for `root` and the object (finding 2). And Rigify `hips` / `chest` / heel roll edits are treated as not posed (Q2.2). |
| "at most 6 mm of the pin's place per mouse move" | True (6.0 mm each move). In a window that is a fast slide of the foot (Q2.5). |
| "Frame change with animation: pins are planted again" | True, also when only another part is animated (finding 3). |
| "The new Rigify map ... measured the same as the old one ... slightly worse in one" | Wrong: after every Ctrl+Z, hand edit or re-entry it is far better (Q4). |
| "`default_pins` ... (quadruped: the four paws)" | Works, but the quadruped launch file does not set it. |

## What I did not test

- Anything in a real window: the drawing itself (my overlay test uses stand-ins for gpu / blf), the real mouse rate (the ramp speed in a window is an estimate), the Notes box height, Load UI after reload.
- The real launcher start (dry run only; launch files loaded headless with `window_setup.prepare`).
- Library-overridden or linked rigs.
- The patch's whole-character signature on the variety rigs other than plain and Rigify (it walks parents and Armature / Child Of targets of the map's body control; rigs without a `translate` entry get only the object transform).
- A geometric "posed on purpose" rule (proposed only).
- `tests_headless.py` on the patch (my own q1, q2, q6, q8 runs cover the changed code).
