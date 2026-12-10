# Independent review: puppet kit 4.1 on the Auto-Rig Pro light biped

8 December 2026. Rig: a copy of `split/rigs/arp__biped_light.blend` (`review/blend/rig_copy.blend`, sha256 equal to the original, never saved). Headless only: `-b --factory-startup -t 1`, a fresh user-resources folder per run inside `review/userres/`, temp inside `review/tmp/`, no autoexec, the add-on not loaded. Build: Blender 5.4.0 Alpha core (daac4b00d943).

Every start, drag and measurement here is this review's own (`scripts/`). The frozen kits are imported unchanged: v4.1 from `v4_1/code`, v3 from `v3/code`. None of the tester's scripts or start lists were used. Every result file records the sha256 of the `puppet.py` it imported (v4.1 `e52bbbcf…`, v3 `4c1f254e…`, both equal to their FREEZE files).

Maps: v4.1 runs use the tester's `arp__best_read.json`. v3 runs use `arp__best_asbone.json` (v3 does not know `read`). To separate code from map, v4.1 was also run on the as-bone map: all final joints agree with the read map within 0.0023 mm. So every v3 / v4.1 difference below is the code.

## Terms

- **H**: character height, 1788 mm.
- **Drag**: press on a puppet joint, 10 moves with a write after each, release (fit), as the operator does. Hand: right hand 107 mm forward and 36 mm up. Hips: 89 mm down. Chest: 89 mm forward, 18 mm down. Foot: left foot 72 mm forward and 72 mm up, right foot pinned. Feet pinned otherwise.
- **Tiny drag**: the same in the drag's direction, 0.1, 1 or 2 mm long. In a window, a click with one pixel of mouse jitter is a drag of about 2 mm, not a touch.
- **Touch**: zero-length drag. In 4.1 it writes nothing by construction.
- **Miss**: the rig's dragged joint against its press position plus the drag. **Pinned moved**: largest move of the pinned ankle or toe. **Clamp**: how far the puppet's joint limits change the pose read from the rig.
- **Location lost**: change of the location channel of controls the tool writes by rotation. **Body turn lost**: change of the body control's (`c_root_master.x`) own rotation.
- **Reach gap**: distance between where an IK target puts its joint and where the rig's joint is, at press.
- **Keyed drags**: animation with keys at frames 1, 11, 21, 31, 41; drag at frame 21 (a key) or 16 (between keys), then auto key as the operator does it. All 41 frames are compared with two baselines made without the tool: **keyonly** (the same controls keyed at that frame with their values unchanged: what keying alone does) and **ref** (the same controls set to the tool's final pose, written continuous with the curve by this review's own rule, then keyed: a careful hand key). **tool − ref** is the damage measure.
- Variants: `v3`, `v41`; `v41n` = v4.1 with every puppet limit opened (diagnosis only); `SAMEB=0` = v4.1 with its "same basis, leave alone" skip switched off by its own environment switch.

## 1. Frozen kit and the tester's patch

- `v4_1/code/FREEZE.txt`: 23 of 23 files match. `v3/code/FREEZE.txt`: 20 of 20.
- The tester's `scripts/keyskit/rig_tests.py` differs from the frozen `rig_tests.py` in one block only (`key_start`, 4 lines added, 1 removed): the quaternion case uses `c_arm_fk.l` switched to quaternion in memory; the axis-angle case uses the same control. `restore_rotmodes()` puts the mode back at each start. As stated.
- `arp__tester.json` is byte-equal to the v3 tester's map. `arp__best_asbone.json` is byte-equal to the v3 review's result-bone variant. `arp__best_read.json` differs from it only in the 4 joints (`bone` back to the deform bone, `read` added) and the note. As stated.

## 2. Verdict per claim

| Claim (tester) | Verdict | Why (this review's drags) |
|---|---|---|
| Location of written controls no longer zeroed (54 mm → 0 on touch) | **Holds** | After every drag, the moved location of `c_spine_01.x`, `c_spine_02.x`, `c_neck.x`, `c_root.x`, `c_shoulder.r`, `c_head.x` (25 to 50 mm) is kept exactly: 0.00 mm change in 32 drags (v3: 29.5 to 50.0 mm lost). Touch 0.000 mm (v3 36.1 to 104.3 mm). 20 tiny drags of 0.1 to 2 mm: 0.00 mm lost. |
| Hand drag after such a move: 54.03 → at most 3.05 mm | **Holds with limits** | 0.04 mm (spine1 40 mm, root 50 mm), 1.67 mm (spine2 30 mm + neck), 2.25 mm (FK pose + spine2 40 mm + shoulder 25 mm). Not the limits (same with limits opened), not the puppet (puppet miss 0.04 to 0.07 mm). The new failure F1 (explicit write mode `ik`) is not covered by this claim. |
| Body control rotation kept | **Holds**, also tilted | Yaw 40 + tilt 20 deg (FK and IK), tilt 25 + roll 15 deg (IK), yaw 170 + tilt 10 deg (IK), IK pose + yaw 30 / tilt −15 deg, combined start: body turn lost 0.000 deg in all drags and tiny drags (v3: 29.1 to 170.0 deg lost). |
| Poles no longer jump (321 and 755 mm → 0) | **Holds, wording too broad** | In FK the poles hang on the body control and are not written: v3 swings them 310 to 419 mm in world space, v4.1 at most 3.0 mm. In IK the poles are written every step, so their world position was already right in v3 (equal to 0.1 mm in my IK starts). What jumped in v3 in IK is the pole's location channel: 266 to 495 mm. In v4.1 the channel change equals the real world move. See correction C1. |
| Keys past 180 deg no longer spin (Euler, quaternion, axis-angle; at and between keys) | **Holds** for drags of every size | tool − ref at most 0.008 mm over all 41 frames, in 90 keyed rows (80 drags, 10 touches; NLA not counted): Euler XYZ (Bezier, linear, constant), Euler in IK with body and feet targets turning 150 to 310 deg, quaternion and axis-angle (Bezier, linear), controls keyed on some channels only, a combined dirty start. v3: up to 1826.9 mm. The largest turn between neighbouring frames of any written control, pole or IK target equals the careful hand key's in every case (v3: up to 177.5 deg per frame). 0.1 mm and 1 mm drags: tool − ref at most 0.005 mm. |
| A touch adds no keys | **Holds, too narrow to be useful alone** | Touch: 0 keys added in all 10 keyed cases (v3: 162 to 201 added). But any drag, even 0.1 mm, keys 9 to 10 controls × location, rotation, scale: 72 to 93 new keys; a real drag 27 to 147. See C2. |
| `read` bones fix the twist (22.37 → 0.036 deg) | **Holds, but it is a map fix, not a 4.1 fix** | Twisted FK start (upper arm 30 deg, thigh 25 deg about their long axes): tester map clamps 40.5 deg, hand miss 1.59 mm, hips drag moves a pinned foot 0.85 mm; read map 0.0 deg, 0.03 mm, 0.00 mm. v3 with the as-bone map gives the same as v4.1 with `read`. See C3. |
| Not fixed: IK target out of reach (88 mm) | **Attribution holds** | Pinned foot moved = reach gap at press: 19.04 / 59.03 / 87.99 mm for gaps 19.0 / 59.0 / 142.0 mm (capped by the 89 mm hips move). `auto_stretch` 1: 0.01 to 0.02 mm. New start, same mechanism: body tilted 25 + rolled 15 deg in IK leaves an 18.9 mm gap; the hips drag moves that foot 18.91 mm. |
| Not fixed: in-between switch (80 mm) | **Attribution holds; number depends on the value** | Hand miss 84.80 mm at 0.5, 49.46 mm at 0.75, 3.22 mm at 0.25, 0.04 mm at 0 and 1. Legs 0.3 / 0.7 on an IK pose: pinned foot 26.62 / 20.88 mm. Same in v3. Puppet miss 0.04 mm: the rig does not follow because only one side is written. |
| Not fixed: scale | **Attribution holds** | `c_root.x` scaled 1.2: hips drag pinned foot 17.61 mm, foot drag miss 19.66 mm. With live lengths on: 0.00 and 0.53 mm. Same in v3. |
| Not fixed: clamped reads (372.74 mm) | **Attribution holds** | `c_leg_fk.r` turned −200 deg (clamp 154.5 deg): hips drag pinned foot 372.74 mm; limits opened: 0.00 mm. +200 deg (clamp 15.5 deg): 46.32 → 0.01 mm. |
| Not fixed: foot hold, drift | **Not re-checked** | Not re-measured here. The v3 review traced the FK slip and retime rows to test design. |
| Slightly worse: FK fit 0.0027 → 0.0166 mm | **Holds; cause now isolated** | Own absolute FK fit of 8 solved poses: v3 0.0009 to 0.0025 mm, v4.1 0.0007 to 0.0103 mm. With the same-basis skip off (`SAMEB=0`): 0.0009 to 0.0025 mm, equal to v3. See C4. |

## 3. Tester's number against this review's number

Starts differ: mine are made by hand with the rig's controls (`scripts/t_drag.py`, `scripts/t_keyed_build.py`, `scripts/t_misc.py`).

| Item | Tester v3 → v4.1 | This review v3 → v4.1 (own start) | File |
|---|---|---|---|
| Moved location, touch (mesh) | 54.225 → 0.000 mm | 40.00 → 0.000 (spine1 40 mm); 47.17 → 0.000 (FK pose + spine2 + shoulder); 104.28 → 0.000 (root 50 mm, IK); 36.06 → 0.000 (combined start) | `out/drag_tiny_*` |
| Moved location, lost on a drag | 54.004 → 0 mm (touch) | 29.5 to 50.0 → 0.00 mm, 32 drags and 20 tiny drags | `out/drag_loc_*`, `out/drag_animator_*`, `out/drag_flip_*`, `out/drag_tiny_*` |
| Moved location, hand drag miss | 54.03 → ≤ 3.05 mm | 30.0 to 49.3 → 0.04 to 2.25 mm (FK); 5.41 → 5.50 mm (IK, the clean IK pose itself misses 3.92 mm) | `out/drag_loc_*` |
| Body turn lost | 35 / 90 → 0 deg | 29.1 to 170.0 → 0.000 deg (yaw, tilt, roll; FK and IK) | `out/drag_body_*` |
| Poles | 321 / 755 → 0 mm | FK, world: 310 to 419 → ≤ 3.0 mm. IK, channel: 266 to 495 mm → equal to the world move. IK, world: equal in both | `out/drag_body_*`, `out/drag_twist_*` |
| Keys past 180, over the keyed range | 2309.4 → 0.000 mm (touch) | tool − ref 1397 to 1827 → ≤ 0.004 mm (Euler); 536 to 697 → ≤ 0.008 mm (quaternion, between keys); 1714 to 1827 → ≤ 0.005 mm (axis-angle) | `out/keyed_k_*` |
| Same, 0.1 mm drag | not tested | 1332.6 to 1801.7 → ≤ 0.005 mm | `out/keyed_k_*` |
| Keys added | touch 195 curves / 199 keys → 0 / 0 | touch: 162 to 201 → 0; 0.1 mm drag: 72 to 93 keys in v4.1 | `out/keyed_k_*` |
| Twist (map) | 22.37 → 0.036 deg (fit angle) | twisted FK start: clamp 40.5 deg (tester map) → 0.0 deg (read map), same in v3 and v4.1; own fit angle 0.71 → 0.034 deg | `out/drag_twist_*`, `out/misc_m_*` |
| IK target out of reach | 87.99 mm | 87.99 mm (gap 142 mm); pinned = gap: 19.04 / 59.03 mm | `out/misc_m_*` |
| In-between switch | 80.45 mm | 84.80 (0.5), 49.46 (0.75), 3.22 (0.25) mm | `out/misc_m_*` |
| Scale 1.2 | 17.61 / 22.49 mm | 17.61 / 19.66 mm; live lengths 0.00 / 0.53 mm | `out/misc_m_*` |
| Clamped read | 372.74 mm | 372.74 mm (clamp 154.5 deg); limits opened 0.00 mm | `out/misc_m_*` |
| FK fit position | 0.0027 → 0.0166 mm | 0.0025 → 0.0103 mm; skip off 0.0025 mm | `out/misc_m_v3`, `_v41`, `_v41_sameb0` |
| Clean starts equal | — | largest final-joint difference v3 vs v4.1 over 24 clean drags: 0.045 mm | `out/SUMMARY.json` |

## 4. What got worse in 4.1

- **Drags, clean and dirty:** 176 static rows (116 normal drags, 60 tiny drags and touches) and 99 keyed rows compared. No row where v4.1 misses more, or moves a pinned foot more, than v3 by over 0.5 mm. The largest v4.1 increase is 0.09 mm (hand miss 5.41 → 5.50 mm, IK pose with shoulder and head moved); in the keyed rows 0.013 mm.
- **Clean starts** (rest and posed, FK, IK, mixed; 24 drags): final joints of v3 and v4.1 agree within 0.045 mm.
- **F1 (new):** flip to IK after a location move, zero-length drag: mesh 36.06 → 54.30 mm. See section 5.
- **FK fit:** 0.0025 → 0.0103 mm. Cause: the same-basis skip. Harmless size.
- Nothing else found.

## 5. New failures

**F1. Explicit write mode `ik` on an FK limb, after a written control's location was moved.** Start `combo` (arms FK, legs IK; `c_spine_02.x` moved 30 mm and turned 15 deg, `c_root.x` moved 20 mm, body yaw 35 and tilt 10 deg, an FK arm pose). The tool flips the arms to IK. A zero-length drag moves the left elbow 53.9 mm, the right elbow 41.8 mm, the right hand 36.0 mm; mesh 54.30 mm (v3 36.06 mm). A real hand drag misses 36.26 mm in both versions. The same flip with no location offset (`pose_fk->ik`) moves the mesh 0.01 mm. Inferred cause, not proven: the flipped limb's IK target and pole are placed from the puppet's joints, and the puppet cannot hold the location offset. File: `out/drag_flip_v41_flip.json`, `start combo->ik`. The default mode `keep` is not affected (`combo->fk` touch 0.00 mm).

**F2. Flip to IK from an elbow bent backwards** (`pose_fk_hyper`, left elbow 20 deg the wrong way, clamp 12.9 deg): zero-length drag moves the left hand 52.0 mm, mesh 97.18 mm. Same in v3. Clamped-read family. File: `out/drag_flip_*`.

**F3. Foot roll stops a hips drag.** IK pose with the left foot-roll cursor moved and the right foot banked 20 deg: hips drag stops 55.10 mm short, chest drag 39.90 mm short. Puppet miss equals rig miss. Limits opened: 0.72 and 8.35 mm. So the copied foot limits stop it, not the write. Same in v3. The tester listed foot roll as not tested. A second foot-roll start (cursor moved the other way) is clean (0.45 mm). File: `out/drag_animator_*`, `start footroll_ik`.

**F4. Body turned in IK leaves the IK targets out of reach.** Yaw 40 + tilt 20 deg: right hand target 178 mm from the hand; hand drag misses 23.20 mm (puppet 0.04 mm). Tilt + roll: left foot gap 18.9 mm, hips drag moves that foot 18.91 mm, foot drag misses 19.63 mm. Same in v3. This is the "target out of reach" family reached by a common edit (turning the body), not by moving a target. Files: `out/drag_body_*`.

**F5. Ordinary IK hand poses miss 3 to 4 mm.** My IK pose moved the hand targets in and down; the rig's hands stay 21 to 30 mm from their targets (ARP's IK arm does not reach them). Hand drags then miss 3.92 mm (3.00 mm in the mixed start). Same in v3. Not a 4.1 regression.

Not failures of the tool, found on the way:
- A tiny drag between quaternion keys changes frames 22 to 25 by up to 17.9 mm. Keying the same controls at frame 16 with their values unchanged does exactly the same (keyonly 17.915 mm), and the tool equals the careful hand key (0.001 mm). Inserting a key between quaternion keys reshapes the curve. `out/keyed_k_v41_quat.json`.
- With the animation in an NLA strip and no active action, the tool keys into a new action, as Blender's own keying does. Frames away from the drag frame keep the strip's motion, with no spin (step 256.5 mm before and after). Plain keying gives the same values at frames 1, 16 and 31 (`scripts/diag_nla.py`, `logs/diagnla.log`). My `ref` baseline does not work in this case (Blender then freezes all frames), so there is no tool − ref number for NLA.

## 6. Statements that are wrong or too strong, with corrected wording

**C1** (claim 2, row 2, fixed item 2). "the poles and IK controls no longer jump (321.2 and 755.3 mm to 0.0)" → "In FK, where the poles hang on the body control and are not written, they no longer swing (v3: 310 to 419 mm in world space; v4.1 at most 3 mm). In IK the tool writes the poles every step, so their world position was already kept by v3; what changed in v3 was the pole's location channel (266 to 495 mm), which then goes into keys. In v4.1 the channel changes only by the real move."

**C2** (fixed item 6, summary "a touch adds no keys"). Add: "A drag of any length keys every control whose solved rotation changed by more than 2e-5 rad: 72 to 93 new keys (9 to 10 controls, location, rotation and scale) for a 0.1 mm hand drag, up to 147 for a 107 mm drag. Controls that had no animation get a constant curve. The keys equal a careful hand key (0.005 mm), but they reshape curves as any key does: between quaternion keys a 0.1 mm drag moved frames 22 to 25 by 17.9 mm, the same as keying without the tool."

**C3** (fixed item 8). "Twist at the upper arm and thigh joints: with the `read` field … 0.036 deg" → "The twist error is removed by the map: reading the upper arm and thigh from the result bones `arm.*` and `thigh.*`. v3 does the same with those bones as `bone` (0.035 deg). What 4.1 adds is that the check accepts them through `read`. It is not a fix of the write."

**C4** (worse item 1). "The reason for the small rise in FK fit error … was not isolated" → "The rise comes from the 4.1 same-basis skip: a control whose solved basis is within 2e-5 rad and 2e-6 m of its present basis is not written. With the skip off (`PUPPET_SAMEB=0`) the FK fit error is the v3 number (0.0009 to 0.0025 mm, own poses). With it on, up to 0.0103 mm."

**C5** (worse item 4, "Nothing else"). → "No drag is worse by more than 0.5 mm. One flipped-mode start is worse: flipping FK arms to IK after a spine and root location move, a zero-length drag moves the elbows 54 mm (v3: 36 mm)."

**C6** (Not tested, "Flipped limbs … not run on this rig"). → "Flipped limbs, own starts: clean starts 0.00 to 0.01 mm on a zero-length drag; after a location move (write mode `ik`) 54.30 mm; from an elbow bent backwards 97.18 mm (both versions)."

**C7** (not fixed item 3). "In-between IK/FK switch: hand drag miss 80.45 to 82.02 mm" → add "The miss depends on the value: 84.8 mm at 0.5, 49.5 mm at 0.75 (FK written), 3.2 mm at 0.25 (IK written). The nearer side is written, but on this rig the blend is not linear in the switch value, so the nearer side does not always carry most of the pose."

**C8** (D-section notes and "touch" rows 1, 1b, 2, 2c, 3a to 3h, 3j, 10). These are touches, which write nothing in 4.1. Add once: "These rows show that a touch writes nothing. Drags of 0.1 mm and up confirm the same fixes: location lost 0.00 mm, body turn lost 0.000 deg, keyed tool − ref ≤ 0.008 mm."

## 7. What an animator on this rig would still run into with 4.1, most frequent first

1. **Every drag keys.** With auto key on, even a 2 mm click-jitter drag keys 9 to 16 controls on location, rotation and scale. Unanimated controls get a constant curve. No spin and no damage beyond normal keying, but curves fill up, and between quaternion keys the extra key moved the hand up to 17.9 mm on other frames.
2. **IK targets the rig cannot reach.** Turning or tilting the body in IK, or posing hands where ARP's IK arm does not reach, leaves gaps of 19 to 178 mm. Pinned feet then drop by the gap on a hips drag (19 to 88 mm), and hand drags miss 3.9 to 23.2 mm. `auto_stretch` 1 removes the foot case.
3. **Foot roll and other poses near the copied limits stop drags.** One foot-roll pose stopped the hips 55 mm short. Turned-around bodies (yaw 170 deg in IK) stop the hips 85.8 mm short. Folded knees move a pinned foot up to 372.7 mm. All go away with the limits opened.
4. **The chest drag stops about 8.4 mm short** from any start (the puppet stops there too; same in v3). A hips drag of 1 mm misses by 0.33 mm and moves some vertices up to 6.3 mm (same in v3; cause not investigated).
5. **Moved spine, neck, head or shoulder controls.** The move is kept, but a hand drag misses 1.7 to 2.3 mm for 30 to 40 mm offsets.
6. **In-between IK/FK switches** (while blending): hand misses 3 to 85 mm, pinned feet 21 to 27 mm.
7. **Scaled controls:** 17.6 mm pinned foot, 19.7 mm foot miss, unless live lengths are on.
8. **Explicit write mode `ik` after location moves or from a bent-back elbow:** limbs jump 54 to 97 mm on a zero-length drag. Only if the animator picks that mode.

## 8. Not tested

- A window, the modal operator with real mouse events, undo, the operator's remembered pose.
- Foot hold, drift, magnet, the memory test (20 of 28 edits): not re-measured.
- NLA against a working reference baseline; layered actions; shared actions; drivers on written channels.
- Live lengths beyond the scaled-pelvis start; `c_stretch_*` tweak controls moved sideways.
- `c_thigh_ik` (Euler ZXY, the rig's only non-XYZ control) keyed past 180: it is not written by the map, so not tested.
- Other ARP bodies; speed.

## 9. Faults in my own test, found and fixed

- The first keyed run showed 77.7 mm at frame 31 after a 0.1 mm drag. Cause: my animation keyed the head at exactly 180 deg on a key frame; this rig skins with preserve volume (dual quaternions), and a relative turn of exactly 180 deg is singular there. A hand edit of −0.01 deg on the head gives 82.7 mm without the tool (`scripts/diag_dqs.py`). The keys were changed to avoid exact 180 deg on sampled frames (arm 0, 125, 245, 365, 485 deg; head up to 160 deg).
- A custom property set from Python (`ik_fk_switch`, `auto_stretch`) does not reach the rig's drivers with `view_layer.update()` alone: 0.00 mm against 366 mm (`scripts/diag_drv.py`). All runs were redone with a channel re-set after each property edit.
- My first FK pose bent the left elbow backwards (clamp 12.9 deg). It is kept as the start `pose_fk_hyper`; the clean FK pose was corrected.
- The `ref` baseline fails in the NLA case (section 5).
- The step metric first counted helper bones with track constraints (`c_toes_track.*`, which flip with no mesh effect). It now counts only the map's written controls, the body control, poles and IK targets.

## 10. Files (all under `review/`)

- `scripts/`: `rvlib.py` (harness and measurements), `t_drag.py` (static starts: groups clean, loc, body, animator, tiny, flip, twist), `t_keyed_build.py` and `t_keyed.py` (keyed starts and the two baselines), `t_misc.py` (fit, switch, scale, clamp, reach), `summary.py`, `cmp_static.py`, `inspect_ctl.py`, `diag_f31.py`, `diag_dqs.py`, `diag_k.py`, `diag_nla.py`, `diag_drv.py`, `run.sh`, `batch_static.sh`, `batch_keyed.sh`, `batch_misc.sh`.
- `out/`: `drag_<group>_<variant>_<group>.json` (variants v3, v41, v41a = as-bone map, v41n = limits opened, v3t / v41t = tester map), `keyed_k_<v3|v41>_<case>.json`, `misc_m_<variant>.json`, `SUMMARY.json` and `summary_tables.txt` (all tables), `inspect_controls.json`.
- `logs/`: one log per run.
- Rerun: `bash review/scripts/run.sh <v3|v41> <tag> <script> [args]`; `PUPPET_MAP`, `PUPPET_DIAG=nolimits`, `PUPPET_SAMEB=0`, `PUPPET_LIVE_LENGTHS=1` select the variants.
