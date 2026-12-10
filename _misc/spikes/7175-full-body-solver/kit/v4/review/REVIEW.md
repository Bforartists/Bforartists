# Independent review of puppet kit version 4 (Rigify light biped)

Date: 8 December 2026. Rig: a copy of `<rigs>\rigify__biped_light.blend` (`review\tmp\rig_copy.blend`, never saved; every run poses it in memory). Map: the v3 Rigify map (`v4\code\maps\rigify__biped_light.json`, sha256 equal in v3 and v4). Headless Bforartists 5.3 (Blender 5.4.0 Alpha core) only, `-b --factory-startup -t 1`, a fresh `BLENDER_USER_RESOURCES` folder per run under `review\`, no `--enable-autoexec`.

All starts, drags and measurements are this review's own (`review\scripts\`). The kit is imported unchanged from `v3\code` or `v4\code`. None of the kit's test scripts or start lists were used, except the kit's own map check in section 2.

## 1. Terms and how things were measured

- **H** is the character height, 1788 mm.
- **Touch**: press on a joint, move to where the joint already is, write, release (fit). Every one of the 22 non-tip joints is grabbed in turn, each from the same start. Result: largest vertex move of the evaluated mesh `RGF BIPED Light`, in mm, and the largest change of any pose channel of any bone.
- **Keyed touch**: the start is an animation with keys at frames 1, 9, 17, 25, 33. A touch at a key frame or between keys is followed by the tool's key step (`key_controls`). Frames 1 to 37 are compared with the animation before, and with a baseline where the same controls are keyed by hand at the same frame without the tool. Keying alone changes the mesh by 0.002 mm or less, so the baseline and "before" agree.
- **Drag**: 20 moves, write on every move, release. Feet pinned; a dragged foot is released. Hand: 0.07 H forward and 0.03 H up. Hips: 0.05 H down and 0.015 H forward. Chest: 0.05 H forward and 0.01 H down (`t_drag`), or 0.10 H forward and 0.02 H down (`t_family`). Foot: 0.04 H up and 0.04 H forward.
- **Miss**: the rig's dragged joint against the rig's joint at press plus the drag. **Puppet miss**: the same on the solved puppet. **Pinned moved**: the largest move of the pinned foot and toe joints on the rig. **Gap**: the largest difference, over all joints, between how far the rig's joint moved and how far the puppet's joint moved. A good write keeps the gap near 0, except where IK stretch shortens the legs (about 7 to 27 mm in every version).
- **Clamp**: how much the puppet's joint limits change the pose read from the rig. It is the largest per-joint difference between the unclamped read and the clamped read, in degrees.
- **Variants.** `v3` and `v4` are the frozen kits. `v4L` is v4 with `PUPPET_LIVE_LENGTHS=1`. `v4z` is v4 with the anchor offset of F1b forced to zero; it is a diagnosis switch made in `rvlib.py`, not a kit option. `nolimits` opens every puppet limit (box, hinge range, anatomical rules) for diagnosis only. `+readorg` uses the kit's `…__readorg.json` map.

## 2. Freeze and solver

- `sha256sum -c v4\code\FREEZE.txt`: all 23 files OK. Same for `v3\code\FREEZE.txt` (20 files).
- `v4\code\solver\skel_gen.py`, `solve_gen.py` and `ORIGIN.txt` are byte-identical to `v3\code\solver\` (`cmp`).
- Also identical between v3 and v4: `drag_op.py`, `drag_run.py`, `inspect_rig.py`, `make_tables.py`, `map_fix.py`, `rigtools.py`, `run_headless.py`, `solver_study.py`, and the v3 map. Changed: `puppet.py`, `check_map.py`, `puppet_tests.py` (one line), `rig_tests.py`, `run_kit.sh` (comment only), `run_bfa.sh` (default work folder only).
- Every result file of this review records the sha256 of the `puppet.py` it imported. It matches the FREEZE file of its version. The author's result files `results\v4_touch`, `results\v4_pinned` and `kit_v4\results\touch_rig_touch.json` also record hashes that match FREEZE.

## 3. Verdict per claimed fix

| Claim | Verdict | Why (this review's numbers) |
|---|---|---|
| FK control location no longer zeroed (5.1) | **Holds for touch. Holds with limits for drags.** | Touch: 0.0001 to 0.0019 mm on 6 starts with moved FK controls, some combined with a turned body (v3: 28.3 to 47.6 mm). A real hand drag still misses by 1.1 to 8.6 mm (v3: 2.8 to 36.4 mm). The puppet cannot hold the offset, so the parent's turn swings the offset. |
| Body control rotation and pole rotation no longer reset (5.2) | **Holds** | Torso turned 60 deg about an oblique axis, 90 deg (FK and IK) and 400 deg, plus combined starts: touch 0.0003 to 0.0012 mm (v3 up to 30.05 mm). Control turn change 0.000 deg on all 11 combined starts (v3: up to 90.0 deg, on 5 of them). Pole turned 45 deg and moved, with the torso at 120 deg: touch 0.0012 mm (v3 39.4 mm). |
| Euler keys past 180 deg no longer spin (5.3) | **Holds** | Head Z keyed 0 to 600 deg and shoulder Y 0 to 480 deg: at a key 0.001 mm (v3 1049.2 mm). Between keys 0.033 to 0.041 mm (v3 762.1 to 1078.4 mm). |
| Quaternion sign fixed (5.3) | **Holds at keys. Holds with limits between keys.** | Torso spun 0 to 480 deg about its own axis, IK hand turned 0 to 400 deg about an oblique axis: at keys 0.001 to 0.002 mm (v3 1168.2 mm). A touch at frame 21, between keys, changes frame 23 by 17.78 mm (v3 965.0 mm). Cause: the tool writes the quaternion at length 1. The keyed curve had length 0.9576 there. |
| Axis-angle continuity (the code says "axis-angle: axis sign"; the author did not test it) | **Does not hold** | `upper_arm_fk.L` in axis-angle, keyed 0, 120, 240, 360, 480 deg: a touch at the 240 deg key rewrites it as -120 deg. Frames between keys change by 1346.7 mm in v3 and v4. Between keys (frame 21): 947.4 mm in v3, 1295.2 mm in v4. |
| Gain prediction fixed (5.6) | **Holds for touch. Holds with limits for drags.** (in-memory model only) | Same model as the author's (head gain 2, Copy Transforms influence 0.5), own starts. Touch 0.0002 mm (v3 36.4 to 163.1 mm). A keyed Euler head with gain: other frames 0.000 mm (v3 348.3 mm). Head drag: the head joint misses 0.73 to 1.57 mm in both. But the head's direction after the drag is off: the head tip is 24.7 and 15.7 mm from the puppet on two hand-turned heads (v3 55.7 and 161.7 mm). It is 0.0 mm when all turns are about one axis. |
| Anchor offset (F1b) | **Holds on Rigify. Rigify-specific.** | Unwritten body controls moved: `hips` moved and turned, `tweak_spine.001` moved, `chest` turned and moved, and `FK_limb_follow` changed. Touch 0.0000 to 0.0003 mm (v3 0.42 to 15.95 mm). Torso scaled 1.2 and spine segment scaled 1.2: touch 0.0002 and 0.184 mm (v3 50.0 mm). It causes no lag and no drift (section 5). It does nothing on a map whose anchor is the puppet's root joint, which is the case for all four other engine maps (section 8). |
| Read bone accepted by the check (5.10) | **Holds** | The kit's own check, run here, gives 0 problems with the `read` map (rest 0.0008 mm). The same ORG bones given as `bone` are refused (16 problems). Touch with the ORG read: 0.0012 mm or less on all 11 combined starts. |
| Worst touch over all starts 221.17 → 0.096 mm | **Holds for poses at one frame. Too strong as a general statement.** | Static starts (11 combined plus 23 single-feature): v4 worst 0.184 mm (v3 199.3 mm). But keyed touches reach 1346.7 mm (axis-angle) and 17.78 mm (between quaternion keys). |
| Not improved: flipped limbs (5.11) | **Confirmed** | v3 and v4 agree to 0.01 mm on 7 own starts. Zero-length drag, rig joints: FK mixed to IK 422.8 mm, IK mixed to FK 385.9 mm, clean IK to FK 50.0 mm. |
| Worse: two hand drags from the hips control keyed 200 deg | **Confirmed that v4 can be worse. Not systematic. The cause can now be named.** | See section 6. 3 of 8 own hand drags got worse (by up to 29.3 mm), 5 got better (by up to 61.1 mm). Pinned feet: 169 to 189 mm in v3, 0.0 to 17.0 mm in v4. |
| Live lengths optional, off by default (5.7) | **Holds** | Thigh scaled 1.15 along the bone, hips drag pinned foot: 13.81 mm (v4) against 0.00 mm (v4L). Torso scaled 1.2, hand drag miss: 9.5 against 0.1 mm. Made worse by v4L on own starts: the hand drag on the body-and-spine start, 1.1 to 3.0 mm. |

## 4. Author's number against this review's number

The starts differ. Mine were made by hand with the rig's controls (`starts.py`, `t_family_starts.py`), often several edits at once.

| Item | Author v3 → v4 | Review v3 → v4 (own start) | File |
|---|---|---|---|
| FK location, touch | 51.61 → 0.0001 mm | 36.06 → 0.0003 (upper arm moved 36 mm); 28.31 → 0.0002 (spine moved 40 mm, body turned 30 deg); 36.12 → 0.0012 (combined FK start) | `out/family_v*.json`, `out/touch_static_v*.json` |
| FK location, hand drag miss / pinned | 40.0 / 30.0 → 2.9 / 0.99 mm | 36.4 / 0.00 → **8.6** / 0.00 (upper arm); 20.4 / 19.86 → 2.7 / 1.42 (spine, body turned) | `out/family_v*.json` |
| Body control turn, touch | 30.05 → 0.001 mm, 90 → 0 deg | 30.05 → 0.0006 mm (90 deg FK); 15.23 → 0.0003 mm (60 deg oblique); torso turn reset 41.2 deg → 0 (IK combined) | `out/family_v*.json`, `out/touch_static_v*.json` |
| Pole turn | 30.00 → 0.00 deg | pole turned 45 deg, body 120 deg: touch 39.40 → 0.0012 mm | `out/family_v*.json` (T2) |
| Euler past 180, over all frames | 1692.9 → 0.001 mm | 1049.2 → 0.001 mm at a key; 1078.4 → 0.041 mm between keys | `out/touch_keyed_v*.json` |
| Quaternion past 180, over all frames | 2584.1 → 0.0 mm | 1168.2 → 0.002 mm at a key; 965.0 → **17.78 mm** between keys | `out/touch_keyed_v*.json` |
| Axis-angle | not tested | 1346.7 → **1346.7 mm** at a key; 947.4 → **1295.2 mm** between keys | `out/touch_keyed_v*.json`, `out/diag_channels_v4.json` |
| Gain, touch | 21.55 → 0.0001 mm | 36.37 / 163.06 / 153.42 → 0.0002 mm | `out/worse_gain_v*.json` |
| Gain, drag | miss 9.03 in both | head miss same in both (0.73 to 1.57 mm); head tip off the puppet 55.7 / 161.7 / 152.9 → 24.7 / 15.7 / 0.0 mm | `out/worse_gain_v*.json` |
| Anchor offset: unwritten control touch | 89.19 → 0.001 mm | 15.95 / 6.01 / 0.42 / 13.58 → 0.0000 / 0.0001 / 0.0003 / 0.0003 mm | `out/family_v*.json`, `out/misc_v*.json` |
| Scale along the bone, touch | 20.03 → 0.096 mm | spine segment 1.2: 50.15 → 0.184 mm; torso 1.2: 50.03 → 0.0002 mm | `out/family_v*.json` |
| Worst touch, all static starts | 221.17 → 0.096 mm | 199.31 → 0.184 mm (34 starts × 22 grabs) | `out/family_v*.json`, `out/touch_static_v*.json` |
| Flipped limbs | 75.6 / 103.2 mm, both | 422.8 / 442.9 mm (rig / mesh), both | `out/worse_flip_v*.json` |
| Worse hand drags, hips FK control at 200 deg | 172.3 → 181.7; 122.6 → 148.5 mm | static 200 deg: 279.5 → 221.1, 165.0 → **194.3**; static 150 deg: 131.6 → 132.1, 108.9 → **130.3**; keyed 200 deg: 245.1 → 184.0, 199.8 → 178.0, 136.0 → 124.4, 131.5 → 129.4 mm | `out/family_v*.json`, `out/worse_worse_v*.json` |
| Hips drag, torso 90 deg in IK | 89.2 mm both, "read clamped by 160 deg" | 93.1 mm both, clamp 49.4 deg at `foot_L`; **1.4 mm with the limits opened** | `out/family_v*.json`, `out/family_v*+nolimits.json` |
| Live lengths, scale along the bone, pinned | 13.98 (v4) / 0.34 (v4L) mm | 13.81 (v4) / 0.00 (v4L) mm (thigh 1.15) | `out/family_v4.json`, `out/family_v4L.json` |

## 5. What the fixes might have broken

**Clean starts land where v3 landed.** Rest FK, rest IK and a clean IK start (clamp 0.4 deg), with drags of hand, hips, chest and foot: final rig joints of v4 minus v3 are 0.003 mm or less (`out/cmp_drag_all.json`). The absolute FK and IK fit (4 solved poses each, no press base) is identical to 0.0000 mm (FK 0.0011 to 0.0020 mm, IK 10.4 to 28.6 mm in both; the IK number is the stretch) (`out/fit_v*.json`). Combined starts with no location or scale edits (IK crouch, in-between switches, turns past 360, torso turned with crouch) give the same drag result in v3 and v4 to 0.002 mm.

**Does the anchor offset make the body lag?** No. In v4, on every start, the largest per-move miss during a drag equals the miss at the last move. v3 had transient jumps during drags: up to 271.5 mm (hand) and 515.0 mm (foot) on the combined FK start, 340.5 mm on the in-between start. In v4 these are 35.2, 48.2 and 48.5 mm (`out/drag_all_v*.json`, `lag_mm_max`, `lag_mm_last`).

**Do puppet and rig drift apart over repeated presses?** No. 50 cycles of out-and-back drags (hand, hips, chest, foot in turn, 100 drags) on 8 starts, with the press pose re-read each time or taken from memory as the operator does (`out/repeat_cycles_v*.json`):
- The rig–puppet anchor gap at press stays constant when memory is used: 1.23, 15.70 and 189.42 mm on three starts, first and last cycle equal. When the pose is re-read it changes by less than 2 mm on unclamped starts (0.28 → 1.84 mm). On the hips-at-200-deg start it changes by 25 mm (188.7 → 163.7 mm), because the pose itself changed.
- Joint drift after 50 cycles is the solver's own drift and the same as v3 on clean starts: rest FK 114.2 mm in both, feet 3.1 mm in both. On the scaled-torso start (anchor offset 50 mm) v4 drifts the same as from rest (113.9 mm). v3 ran away: 5042.9 mm, because every re-read press moved the body 50 mm.
- On clamped starts v4 still drifts the pinned feet: 152.7 mm on the combined FK start (v3 154.5), and 72.9 mm re-read / 34.6 mm memory on the hips-at-200-deg start (v3 17130 / 190 mm).

**Does the relative write pile up error over 200 touches on one frame?** No. After 200 touches, cycling through all grabs, the mesh moved 0.0031 to 0.0213 mm in v4 on 5 starts, re-read or memory alike. On keyed starts the at-frame change was 0.0030 to 0.0126 mm, and the between-key change stayed at its first-touch value (17.779 mm) without growing. v3 piles up when re-read: torso scaled 1.2, 10005 mm after 200 touches; hips at 200 deg, 37885 mm (`out/repeat_touches_v*.json`).

**Real drags after each start kind.** In v4 every drag's rig result matches the solved puppet within the IK-stretch gap, except in these cases:
- **FK location offsets** (5.1 residual): hand miss 8.6 mm for a 36 mm upper-arm offset; 2.7 mm and pinned feet 1.4 mm for a 40 mm spine offset with the body turned 30 deg.
- **Clamped reads**: joints the puppet reads beyond its limits, such as a twisted forearm, a back-bent knee or the hips control turned past 150 deg. Hand misses go up to 221 mm and gaps up to 414 mm (section 6).
- **In-between switches** (5.4, not addressed by v4): arm switch at 0.5, hand miss 58.2 mm; leg switch at 0.3, hips drag pinned foot 22.7 mm. The numbers are the same in v3.
- **Scale along a leg bone** without live lengths: pinned foot 13.8 mm.

Many hips and chest drags stop 74 to 93 mm short in **both** versions. The puppet itself stops there, so these are not write errors. Opening the puppet's limits brings the hips drags down to 0.4 to 1.4 mm and the chest drags back to their rest-start miss of 8.4 mm. The starts:
- IK crouch with a foot forward
- torso turned 90 or 120 deg in IK
- a knee straightened 12 deg past its rest bend (clamp 6.5 deg)
- an FK knee bent the wrong way (clamp 19.5 deg)

**Regressions (v4 worse than v3), with numbers:**

1. Axis-angle key, touch between keys: 947.4 → 1295.2 mm (frame 21). At the keys, v3 and v4 are equally bad (1346.7 mm). Files: `out/touch_keyed_v3.json`, `out/touch_keyed_v4.json`.
2. Hand drags from the hips FK control turned past the limits: 108.9 → 130.3 mm and 165.0 → 194.3 mm (static, 150 and 200 deg), 131.6 → 132.1 mm. The pinned feet in the same drags: 169.9 to 189.4 mm → 0.02 to 17.0 mm. File: `out/family_v3.json`, `out/family_v4.json`.
3. Hips drag from a scaled FK start (torso 1.1, thigh 1.15, a knee clamped 24.5 deg): miss 20.7 → 78.9 mm, while the pinned foot went 91.4 → 13.5 mm. v4 now follows the puppet, which itself stops at 78.9 mm. v3 reached the target only because the body jumped and moved the feet 91 mm. File: `out/drag_all_v*.json` (`D_scaled_fk|hips`).
4. Combined FK start with clamped knees, hips drag: pinned foot 42.6 → 43.9 mm, miss 28.5 → 30.9 mm. Chest drag: miss 84.3 → 89.1 mm, but pinned foot 4.7 → 0.6 mm. File: `out/drag_all_v*.json` (`A_fk_mixed`).
5. Live lengths on (v4L, not default): hand drag on the body-and-spine start 1.1 → 3.0 mm miss, pinned 0.24 → 1.53 mm. File: `out/family_v4L.json`.

No regression was found on unclamped starts without scale.

## 6. The two "worse" cases and the clamped-read family

Own reproduction: the hips FK control (`spine_fk`, quaternion) turned 150 or 200 deg about the axis (0.4, 0.4, 0.82), static. Also the same control keyed 0, 110, 200, 110, 0 deg at frames 1, 8, 15, 22, 29, dragged at frame 15 with the key step. Hand drags of both hands (`out/family_v*.json` W1, W2; `out/worse_worse_*.json`).

- **The v3 → v4 change comes from F1b.** With the anchor offset forced to zero (`v4z`), all 10 hand drags, the hips, chest and foot drags, and the touches give the v3 numbers to 0.1 mm.
- **The size of the miss comes from the puppet's limits.** With all limits opened, v3 and v4 both miss by 0.0 to 0.4 mm. The exceptions are two drags where the puppet itself cannot reach (84.8 and 107.3 mm, equal to the puppet's own miss).
- **The direction is not systematic.** 5 of 8 own hand drags got better in v4 and 3 got worse. The pinned feet are much better in v4 (169 to 189 mm → 0.0 to 17.0 mm).

So the author's attribution to the clamped-read family is right. The report's "not isolated" can be replaced by the two measured facts above.

Other members of the family, same cause by the same test (the limits opened):
- torso turned 90 deg in IK: hips drag 93.1 → 1.4 mm. The clamp is at the ankles (49.4 deg), not 160 deg.
- torso turned 120 deg with poles in IK: 92.8 → 1.4 mm.
- knee straightened 12 deg (clamp 6.5 deg): 89.2 → 1.3 mm.
- IK crouch with a foot forward: 88.2 → 0.4 mm.

The author's "within limits" split (clamp 2 deg or less) correctly puts these outside. Note, though, that a 6.5 deg clamp already stops a hips drag completely.

## 7. Is the touch test still too kind?

Yes. Start kinds it still lacks:

1. A touch **between keys**. The kit touches only at frame 11, which is a key. Between quaternion keys the tool changes the neighbouring frames by 17.78 mm (normalised quaternion).
2. **Axis-angle controls.** Any control can be switched to axis-angle by an animator. Keys past 180 deg spin: 1346.7 mm.
3. **Several keys before and after**, with the touch on a key and off a key, and turns past 360 deg on Euler and quaternion channels (these pass in v4).
4. **Real drags of chest and foot** from the wide starts. The kit's pinned test drags only a hand and the hips.
5. **Knees and elbows slightly hyperextended or twisted off the hinge** (clamp 6.5 to 30 deg). Touch passes, but a hips drag stops dead (89.2 mm).
6. **Repeated touches and repeated drags** on one start, with the operator's remembered pose. v4 passes; v3 grew without bound when re-read.
7. **Rigify's own follow and parent properties changed by hand** (`FK_limb_follow`, `neck_follow`, `head_follow`, `torso_parent`, `IK_parent`). v4 passes (0.0003 mm); v3 failed on `FK_limb_follow` (13.58 mm).
8. **Non-uniform scale on a parent of written controls**, and scale on the body control. v4 passes the touch (0.0003 mm). Drags are fine with live lengths and leave up to 9.5 mm without.

Not covered by this review either: linear or constant interpolation, NLA strips, keyed switch properties at in-between values during a drag, and auto-key in the operator.

## 8. Other-rig risk (code reading, no other rig was run)

Translate anchors in the engine maps (`<work>/puppet-round/record\engines\*\*.json`): Rigify `spine2`. Mixamo (`Ctrl_Hips`), Auto-Rig Pro (`c_root_master.x`), CloudRig (`TORSO-Spine`) and Rig Creator (`Root_hip`) all use `hips`, which is the puppet's root joint.

- **F1b (anchor offset) is Rigify-specific.** `capture_base` stores rig anchor minus puppet anchor. The puppet's root position is copied from the rig at every read, so on a map whose anchor is the root the offset is always 0. F1b then changes nothing. Every Rigify result that F1b produced will not repeat on the other four maps, neither as a fix nor as a regression:
  - the touch of unwritten controls 89.19 → 0.001 mm
  - `fk_loc|spine_fk.001` 19.99 → 0 mm
  - hips keyed 200 deg 221.17 → 0.001 mm
  - scale along the bone 20.03 → 0.096 mm
  - the v3 `fk_turn` 8.83 mm
  - the "worse" hand drags

  This is not a fault on those rigs. Their body control targets a joint that is read exactly, so the v3 chase did not exist there.
- **F1b assumes the offset is constant in world space during a drag.** If the offset comes from something the drag turns (an FK location offset under a turning parent, a clamped joint between root and anchor), the body should be placed with an error of about the turn times the offset. On the start with a 40 mm spine offset and the body turned 30 deg, hand drags move the pinned feet 1.4 mm in v4, 0.9 mm with the offset forced to zero, and 19.9 mm in v3. The cause of the 1.4 mm was not isolated. Larger offsets were not drag-tested with large spine turns.
- **5.1 (keep location)** is generic. The drag residual is about the parent's turn times the offset, because the puppet has no location joints: 8.6 mm for 36 mm here. Mixamo (8 FK controls with free location), Auto-Rig Pro (54 mm moves) and Rig Creator (shoulder, neck and head locations) will show it on hand drags.
- **5.2 (keep body rotation)** is generic. On CloudRig and Mixamo the hips FK control turns only pelvis and legs, and only the body control turns the whole body. v4 never writes the body control's rotation, as in v3, so whole-body turns still go into the spine and hips controls.
- **5.3 (continuity)** is generic for Euler (Mixamo and CloudRig controls are Euler XYZ) and quaternion (Rig Creator). Axis-angle is broken on every rig. Quaternion touches between keys renormalise. `make_continuous` reads the curves of the active action, collecting every channel bag. It does not see NLA results and may match a curve of another slot that has the same data path (not tested).
- **5.6 (gain)** relative write: the change since press is scaled by the gain about its own axis. That is exact only for turns about one axis (model: 15.7 to 24.7 mm head-tip error otherwise). CloudRig's gain 2 comes from a pivot in the middle of a Stretch-To bone, not from a scaled angle. In its stored IK spine state the gained control is overridden by Copy Transforms, which is the case where an earlier one-line patch broke (152 to 353 mm). That case was not run with v4. A gained control in a limb whose mode is flipped has no press basis (`Bb` is filled only for unflipped controls) and falls back to scaling the whole local rotation. This was found by reading the code and not measured.
- **5.10 (read)** is generic. The absolute write and `virtual_matrix` still take rest offsets from `bone`, not `read`. That is harmless while the check's rest test (below 0.5 mm) holds.
- **5.7 (live lengths)**: `refresh_lengths` runs at every read and press and overwrites the puppet's segment offsets for the rest of the session. On rigs with IK stretch that changes with the pose (Rigify, Auto-Rig Pro auto-stretch), the puppet's lengths change from press to press. Off by default.

## 9. Statements in PUPPET_REPORT_V4.md that are wrong or too strong

1. §1: "Only the write-back from the puppet into the rig's controls changed (`code/puppet.py`, plus small edits in `check_map.py`, `puppet_tests.py`, `rig_tests.py`)." → "…plus small edits in `check_map.py`, `puppet_tests.py`, `rig_tests.py`, and a comment and the default work folder in `run_kit.sh` and `run_bfa.sh`." (minor)
3. §3 table, row 5.3 quaternion, Status "fixed on Rigify" → "fixed at key frames on Rigify. A touch between keys rewrites the quaternion at length 1 and changes the neighbouring frames (review: 17.78 mm on a fast torso spin)."
4. §4c "Changed: `Rig._set_basis` (… axis-angle: axis sign)" and §8 "Axis-angle rotation mode (the code path exists; no Rigify control uses it)" → "Axis-angle is not fixed. `_set_basis` keeps the axis sign but makes the angle negative, and `make_continuous` skips axis-angle. A key at 240 deg is rewritten as -120 deg and the part spins between keys (review: 1346.7 mm in v3 and v4; 1295.2 mm against 947.4 mm in v3 when touched between keys). Any Rigify control can be switched to axis-angle by the animator."
5. §3 last row and §5 "0 starts over 1 mm" → "On the 327 starts, all touched at one frame, worst touch 0.096 mm. Keyed touches between keys or on axis-angle controls are not covered and fail (17.78 and 1346.7 mm in the review)."
6. §4a "Real drags … 0.99 mm and 2.9 mm in v4" → "Real drags from these starts: pinned part 0.99 mm and dragged joint 2.9 mm in v4. The puppet cannot hold a location offset, so a drag that turns the offset's parent misses by about the turn times the offset (review: 8.6 mm for a 36 mm upper-arm offset with the elbow bent 40 deg)."
7. §4a, F1b paragraph: add "F1b acts only when the map's translate anchor is not the puppet's root joint. On all four other engine maps the anchor is the root (`hips`), the offset is always 0, and F1b changes nothing."
8. §4b "a hips drag after the torso was turned 90 deg in IK misses by 89.2 mm in both versions (… the read is clamped by 160 deg, see 5.9)" → "…misses by 89.2 mm in both versions. Cause: the puppet's joint limits (the IK feet stay forward and the legs read beyond the copied limits). With all limits opened the same kind of start gives 1.4 mm (review; clamp 49.4 deg at the ankle on the review's start)."
9. §4d "fixed for the touch and the prediction; a real drag is unchanged (miss 9.03 mm in both)" → "fixed for the touch and the prediction. A real drag gives the same joint miss in both versions, but from a head turned about another axis the head's direction differs from the puppet's by 15.7 to 24.7 mm at the head tip in v4 (55.7 to 161.7 mm in v3). The gain is applied about the change's own axis, which is exact only for turns about one axis."
10. §7.2 "The cause of the larger miss was not isolated; it is in the clamped-read family (5.9)." → "The cause is isolated. With the anchor offset forced to zero, v4 gives the v3 numbers to 0.1 mm. With the puppet's limits opened, both versions miss by 0.0 to 0.4 mm, except where the puppet itself cannot reach. The clamped read is the cause and F1b changes the direction of the error. On the review's own starts 3 of 8 hand drags got worse (up to 29.3 mm) and 5 got better (up to 61.1 mm), while the pinned feet went from 169 to 189 mm to 0.0 to 17.0 mm."
11. §7.3 "No touch start is worse in v4" → "No touch start of the kit is worse in v4. On the review's keyed axis-angle start, a touch between keys is worse (947.4 → 1295.2 mm)."
12. §1: "Every statement below is about the Rigify light biped only." Correct. Add: "The anchor-offset results (F1b) cannot carry over to maps whose anchor is the root joint."

## 10. Kit bugs that testers on other rigs must know

1. **Axis-angle keys past 180 deg spin** (1346.7 mm). Set no control to axis-angle, or expect this failure.
2. **A touch or drag between quaternion keys renormalises the key** and changes the neighbouring frames (17.78 mm on a fast spin, 0.37 mm on a slow one).
3. **F1b does nothing when the map anchors the body control at the root joint**, as all four other maps do. Do not expect Rigify's F1b numbers.
4. **FK controls with moved location**: touch clean, but drags miss by about the turn times the offset (8.6 mm for 36 mm).
5. **Gain write is exact only for turns about one axis.** Flipped limbs with a gained control fall back to the old absolute scaling (code reading).
6. **Puppet limits stop drags fully** from common poses, in v3 and v4 alike: IK crouch with a foot forward, body turned 90 deg in IK, a knee straightened about 12 deg past rest. The hips stop 74 to 93 mm short; with the limits opened it is 0.4 to 1.4 mm. The limits are Rigify's, copied into every map.
7. **In-between IK/FK switch values** are unchanged (hand miss 58.2 mm at 0.5).
8. **Live lengths** rewrite the puppet's offsets at every read. Keep them off unless testing them, and report both.
9. The kit's touch test keys only at a key frame. Add between-key touches and the hand-keyed baseline before trusting a clean touch result.

## 11. Not tested

- Any rig other than the Rigify light biped. Section 8 is code reading only.
- A window, the modal operator with real mouse events, undo, and auto-key through the operator. The key step was called directly with `switch_props=False`.
- A rig with a real gain, such as CloudRig's spine or its stored IK spine state.
- Write modes `fk` and `ik` with real drags; only zero-length flips were run.
- Linear and constant interpolation, NLA, drivers on written channels, slotted actions shared by several objects.
- Live lengths with a tweak control moved sideways (the author's worse case); only a forward tweak move was run.
- Large anchor offsets combined with large spine turns during a drag (the constant-offset assumption of F1b).
- Speed.

## 12. Files

- Scripts: `review\scripts\` (`rvlib.py` harness and variants, `starts.py` and `t_family_starts.py` own starts, `t_touch.py`, `t_drag.py`, `t_family.py`, `t_repeat.py`, `t_worse.py` worse/flip/gain, `t_fit.py`, `t_misc.py`, `t_diag_channels.py`, `cmp_drag.py`, `inspect_ctl.py`, `run.sh`).
- Results: `review\out\` (one JSON per test and variant; every file carries `info` with the version, puppet.py sha256, map sha256 and build). The kit's own check: `review\out\check_readorg\`, `review\out\check_orgnoread\`.
- Logs: `review\logs\<test>_<variant>.log`.
- Rerun one test: `bash review/scripts/run.sh <v3|v4|v4z|v4L> <tag> review/scripts/<test>.py <args>`. Set `PUPPET_DIAG=nolimits` to open the limits, or `PUPPET_MAP=<map>` to use another map.
