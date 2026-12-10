# Review: Puppet Pose on the Rig Creator light biped (variety round)

Reviewer's own scripts in `review\scripts\` (`rvr.py` = the tester's `rvc.py` plus lines marked `REVIEW`: Rigify map from `MAPFILE`, a blind task set, a T02-then-next-drag set, `long`, `handstart`, `keyplay`, `ikswitch`; `rtcheck.py` = the proposed check; `insp.py` = rig inspection; `sumr.py`, `pops09.py` = summaries; `drawrv.py` = pictures, reusing the tester's `drawrc.py` drawing code). All runs headless (`rb.sh`, fresh user resources, copies of the rigs in `review\rig\`, no add-on run, kit v5.3 frozen and untouched). Up to eight of my runs ran in parallel and other jobs may have been running: **no millisecond number in this review is a timing claim**.

## Verdict

**Yes with warnings, after two warnings are written into the launch notes** (the tester's verdict holds, the warnings are new and stronger than the report says):

1. **Do not run the try with the Rig Creator add-on installed** (or check the switch first). The file stores the add-on's own switch values `arm_ik_fk_L/R = 1.0` and `leg_ik_fk_L/R = 1.0`; the drivers feed these straight into the influence of the `rot_*` "Copy Transforms.001" constraints to the `ik_*` bones. Without the add-on the drivers are invalid and the limbs stay FK; with it, by the drivers as stored, all four limbs would be IK, and in IK the tool moves nothing (finding 3).
2. **One hips-and-head-pinned trunk twist (T02 type) breaks the session**: from then on every drag starts with a jump (up to 147 mm) and the rig stays 146 mm away from the solver in every later drag I tried (finding 1). The animator must be told to avoid it, or to reset the spine controls if it happens (the reset itself was not tested).

What an animator will notice first: the wrist and shoulder flick when a hand is placed around a pinned elbow (real, many small flicks), and the stuck figure after a twist with hips and head pinned.

## Findings (most severe first)

### 1. The spine fault does not stay in T02: it poisons every later drag (new)
- Script: `rvr.py tasks taskset=t02x [x02more=1]` (T02 exactly as the tester ran it, then more drags in the same session). Results `out\x02_read`, `out\x02m_read`.
- In T02 drag 3 (hand pulled back to 0.8 arm length, a point well in reach) the hand stops 102-105 mm short, the chest and left arm do not move at all (free joints 0.0 mm), rig-solver gap 163-167 mm. The release itself does not jump (0.01 mm): the tester's "the release can jump" is not what happens; the jump comes at the next press.
- Next drag, left hand 30 mm up (hips pinned): the hand jumps 145-150 mm on the first frame and then stays 145-150 mm from the mouse to the end (11-14 unfollowed moves). Three more drags (hips down with feet pinned, right hand, head): gap 146.6-146.7 mm in every one, unfollowed 15 / 20 / 16, the right hand misses 114 mm with a 112 mm frame jump. The session does not recover.
- Cause: the rig's spine3 ends 13 deg outside the puppet's box after the unfollowed twist, the press read clamps it (`puppet.py:448`), and every later press starts from a pose that is not the rig's.
- The harness's pop rule misses these jumps: the first-frame "mouse step" is measured from the solver's clamped press position, so a 145 mm read error counts as a 167 mm mouse step and is excluded (`rvc.py:234`, `pops()` at `rvc.py:329`). Several tasks show frame jumps of 60-205 mm that are not in the pop counts; most are the harness's deliberate mouse jumps, but T02 drag 3 frame 0 (135 mm) is not.
- Picture `pictures\rv_1_t02_spine_twist.png`.

### 2. The spine fact is real, share groups cannot say it, and no other map fact the kit has works (subject question 2)
- Rig fact, measured (`insp.py`, 40 random poses of `hips`, `shoulders` and the four `rot_spine_*` controls): `def_spine.002` (spine1) is a Stretch To bone; its twist relative to the pelvis bone is **0.000 deg in every pose** while it swings up to 43 deg. spine2's twist is half-way between its neighbours (`cont_subspine.001` copies 0.5 of the upper chain): `rot_spine_UP.001` turned 30 deg gives spine2 15 and spine3 15. So "these joints turn together" is not quite it: **spine1 has no twist of its own (it goes with the pelvis) and spine2's twist is the mean of spine1's and spine3's.**
- The map's share group `[spine1, spine2, spine3]` (`solve_puppet.py:240-264`: every joint's change pulled to the group mean) says the opposite for spine1: it hands spine1 a third of every trunk twist, which the rig cannot show. Share groups are part of the cause, not a way to say the fact.
- What I tried (all pass the kit's checker, `out\chk_*`; full 17 tasks each, `out\tasks_*`):

| map variant | kit check | my round-trip check: press-read loss | T02 last drag miss | unfollowed (17 tasks) | what goes wrong |
|---|---|---|---|---|---|
| `rc_read` (tester) | passes, reach angle 6.2 deg | 168 mm | 104 mm | 95 | finding 1 |
| spine1 twist box `[0,0]` (`rc_read_tw0`) | passes, 0.05 deg | 0.01 mm | 1 mm | 0 | spine nearly rigid: T07 hand 303 mm from the floor target (was 5), T16 293, T12 75 (was 10), chest moves 1 mm in T12 (was 91) |
| same, share `[spine2, spine3]` | passes | 117 mm | 29 mm | 156 | T02 and T07 unfollowed again |
| spine1 as a hinge about its bone X (`rc_read_hg`) | passes, hinge axis 0.0 deg | 0.05 mm | 1 mm | 0 | pops 109 -> 183, T07 hand 405 mm off, shown-vs-exact up to 872 mm (solver unsettled) |
| hinge, share `[spine2, spine3]` | passes | - | 32 mm | 180 | T02, T07 unfollowed |

- Why the zero-width twist box stiffens the whole spine: the active set freezes **all three** columns of a joint that touches any limit (`solve_puppet.py:629-630`, `for j in hit: free[c0_:c0_ + kk_] = False`), so spine1 is frozen on nearly every step and the share group then holds spine2 and spine3 to it.
- Answer: it is a map fact, the kit cannot say it today. Needed (proposed, not built): a joint property such as `"twist": "parent"` (swing-only ball joint: the solver drops the twist column, the read keeps it at 0), and a twist-split relation (`"twist_mean_of": [below, above]`) instead of share groups for twist. Keep `rc_read` for the try and warn (finding 1).

### 3. IK switch after posing: the limbs snap back, then the tool silently does nothing (subject question 5)
- Script `rvr.py ikswitch` (`out\misc_read`). The add-on was not run. I posed the right arm (hips pinned) and the left leg (step) with the tool in FK, then set what the add-on's switch drives (the seven `rot_*` "Copy Transforms.001" influences to `ik_*`) to 1, without any snap.
- Hand jumps 358 mm, foot 335 mm, mesh up to 462 mm: the limbs go back to the IK controls, which the tool never wrote (they sit at rest). Picture `pictures\rv_3_ik_switch_after_posing.png`.
- Dragging the hand afterwards: the hand moves 0 mm, 42 moves `unfollowed`, gap 270 mm. The tool only records this in `unfollowed`; an animator sees a frozen arm.
- The map cannot name the switch (it is an add-on property group stored as an ID property on the object, `RGC_Armature_GrupsProps[0]`, not a bone property), so neither the writer nor the checker knows the limb is in IK.
- Not tested: whether the add-on offers an FK-to-IK snap. If it does, using it before switching would avoid the jump. If it does not, an animator who wants IK afterwards has to re-pose the IK controls by hand.
- The stored values `arm_ik_fk_* = 1.0`, `leg_ik_fk_* = 1.0` (see the verdict) mean that the tester's "stored state FK" holds only without the add-on. This is a reading of the drivers, not a test with the add-on.

### 4. Read bones: claim confirmed, and a check that catches it (subject question 1)
- Mechanism confirmed (`insp.py`): `fk_arm_R.001` rolled 40 deg gives `rot_arm_R.001` 40 deg and `def_arm_UP_R.001` 20 deg. For the leg it is less than half: `fk_leg_R.001` rolled 40 deg gives `def_leg_UP_R.001` 14 deg (35 %). A hand roll of 40 deg also puts 16 deg into `def_arm_DOWN_R.002`. The `rot_*` bones carry the full rotation in all cases.
- The kit's checker passes both maps (my own run, `out\chk_spine1`, `out\chk_read`: `problems []`). Its reach pose shows `angle_max` 6.21 deg **in both maps**. The tester calls it "the hint", but it is the **spine1 twist**, not the limb read: it drops to 0.05 deg when spine1's twist is removed (`out\chk_tw0`, `out\chk_hg`). So nothing in today's checker points at the limb fault.
- **Proposed check** (`scripts\rtcheck.py`): write poses, read them back, compare by rotation and by the press read the tool really uses.
  - (A) The checker's own single-control poses (0.3 rad about x, y and z of each joint), compared by the rotation of every joint in degrees, not only by position. A roll of a straight arm moves no joint, which is why today's checker is blind to it.
  - (B) 30 random combined poses inside the map's limits (twist included, share groups obeyed): write with `R.fit`, then compare (i) rotation, read vs written, per joint, and (ii) the clamped press read against the rig (`read_pose(clamp=True)` positions vs `joint_world`).
  - Thresholds: 2 deg and 1 mm.
- Proof on both maps (`out\rs_*.json`):

| map | (A) limb rows failing | (B) worst limb rotation error | (B) press-read loss | spine |
|---|---|---|---|---|
| `rc_spine1` | uarm L/R roll 8.6 deg (loss 3.9 mm), thigh L/R roll 11.2 deg (loss 37.9 mm) | uarm 13.9, thigh 18.6 deg | 158 mm (feet, hands) | spine1 22.3 deg |
| `rc_read` | none | 0.06 deg | 153 mm, spine only | spine1 22.3 deg |
| Rigify v5.3 map (DEF read) | uarm and thigh roll 17.2 deg (loss 8.8 / 58.1 mm) | uarm 28.2, thigh 28.8 deg | 203 mm | spine1 22.3 deg |
| Rigify readorg map (ORG read) | none | below 2 deg | 168 mm, spine only | spine1 22.3 deg |

  - It catches the limb fault on both rigs, passes the fixed limbs, and also flags the spine fault (finding 2) that the tester's map still has.
  - Residual: the rig's half-way spine2 twist shows as 3-8 deg of rotation with no position effect. A pass rule should allow a rotation error that moves nothing (the press-read loss is the number that matters).
- The tester's numbers hold on my rerun of T01, T02, T06 and T09 (`out\rerun_read`): unfollowed 100 (tester 95, all T02), capture offset 0 except T02 5.3 mm. One small correction: "95 of 5624" mixes runs; the read-map run has 5815 steps, and the base run has 5624.
- Hand-made start pose (`rvr.py handstart`, `out\misc_base`, `out\misc_read`): limbs rolled and bent with the rig's own controls, and the `hips` and `shoulders` controls turned.
  - First map: press read 70 mm off the rig, hand 70 mm from the mouse, 36 unfollowed, hips-drag pins captured 64.5 mm off.
  - `rc_read`: 1.6 mm, 2.5 mm, 0, 1.6 mm.
  - The `hips` and `shoulders` rotations set by hand are left untouched by the tool.
  - Picture `pictures\rv_5_hand_made_start.png`.

### 5. Rigify: the same cause, and the kit already has the fix (subject question 1, second part)
- Work on a copy: `review\rig\rigify__biped_light.blend`. Maps: the v5.3 map, and the kit's own `rigify__biped_light__readorg.json` (from v4: 16 joints read from `ORG-` bones), both copied to `review\maps\`. Results `out\rig_def`, `out\rig_org`, `out\rigall_def`, `out\rigall_org`.
- Pin capture offset, DEF read -> ORG read:

| task | DEF read | ORG read |
|---|---|---|
| T03 | 20.9 mm | 0.0 mm |
| T06 | 51.5 mm | 0.0 mm |
| T07 | 34.8 mm | 0.0 mm |
| T13 | 12.3 mm | 0.0 mm |
| T05, T10, T11 | 2.1-4.3 mm | 0.0 mm |

- Unfollowed moves over all 17 tasks: **1803 -> 211**. The v5.3 harness did not record `unfollowed`, so the v5.3 review could not see them.
- T01 hand miss 81 mm -> 1 mm; T09 hand miss 256 mm -> 1 mm.
- What remains with ORG read is the spine, as on Rig Creator: T02 138 unfollowed (gap 32 mm) and T07 73.
- **Read-bone change that removes Rigify's offset: read the 16 limb and clavicle joints from the `ORG-` bones (the existing `__readorg` map).** Not touched: `v5_4_window\`.
- Picture `pictures\rv_2_rigify_def_vs_org_read.png`.

### 6. Hand around a pinned elbow: real; "worse than Rigify" was a Rigify artifact (subject question 3)
- My rerun (`out\rerun_read`): T09 49 pops, 48 in reach (tester 52 / 51).
- Worst in reach is 23 mm on my run, not 57: the tester's 57 mm (route B, drag 1) is a single frame that did not repeat. Other runs of mine with the same limb setup gave 32-55 mm. It changes from run to run and depends on timing.
- What they are (`pops09.py`): mostly small rotation flicks of the wrist (`hand_R`) and of the clavicle and upper arm (`clav_R`, `uarm_R`), median 3-8 mm and 5-9 deg per frame, while the hand is in reach and the rig follows the solver within 0.3 mm. They are in the solver's own pose, not the write-back.
- They cluster in drag 2 (hand up around the elbow: 11+9) and drag 3 (hand across, elbow bent 120-148 deg: 12+11).
- Why Rigify looked calmer: Rigify's v5.3 map cannot reach drags 2 and 3 (miss 48 / 256 mm, 354 unfollowed moves, gap 257 mm, all from its DEF read). With the ORG read, Rigify reaches (miss 0.7 / 0.8 mm) and gives 28 in-reach pops, worst **84 mm**.
- Fair comparison (both rigs read correctly): Rig Creator has about 1.7 times as many in-reach pops (48-53 vs 28), but they are smaller (worst 23-57 vs 84 mm). Plain biped: about 30.
- Cause of the extra small flicks: not isolated (not the read, not the write rounds).
- My blind elbow task U07 (elbow pinned where it is, the hand sweeps forward, up, across and down) gives the same picture: 23 in-reach pops, worst 25 mm.

### 7. Blind results (subject question 4)
- Not blind:
  - T01, T02, T06 and T09: the map was tuned on these.
  - The other 13 tasks: they were run with the first map before the change was chosen. They were not used to choose it but are not blind either.
  - **No result in the tester's report is blind.**
- My own blind set U01-U08 (`blind_tasks()` in `rvr.py`, 2 routes, `out\blind_read`, `out\blind_base`), never used for any map change:
  - hand to mouth and to the other ear
  - hand behind the back
  - kick and set down
  - hand high and over the head
  - shoulders twist with hips and feet pinned
  - lunge
  - elbow pinned at rest with the hand sweeping
  - head turning with hips and feet pinned
- `rc_read`:
  - 0 unfollowed, capture offset 0.0 mm everywhere.
  - 47 pops, all in reach, worst 35 mm: U07 23, U04 10, U02 8.
  - Misses at release 0-12 mm, except U05 shoulder twist (53-90 mm short) and the U06 lunge hips (89-96 mm). Both with 0 unfollowed, so these are the solver's choice or limits, not the write-back.
- First map on the same blind set: 212 unfollowed moves, U01 hand 88 mm from the mouse, U04 36 mm. The read fix holds blind.
- Rerun of the tester's own tasks (T01, T02, T06, T09; `out\rerun_read`): totals match within run-to-run spread (above).
- Looks odd in the blind set (`pictures\rv_4_blind_tasks.png`):
  - U02 (hand behind the back): the whole upper body bows forward and the head travels 271 mm.
  - U04 (hand over the head): a strong side lean, head 255 mm.
  - U05: the chest hardly turns.

### 8. Long session, keys, do-no-harm: confirmed
- **Long session** (`rvr.py long`, 30 drags in a row, 10 drag kinds, pins changing every drag, `out\misc_read`):
  - Press-read loss 0.00-0.01 mm at every press, capture offset 0.0, 0 unfollowed: no accumulation.
  - Controls at the end: all quaternions of unit length, none on the negative cover, largest turn 81 deg. Nothing flipped or wound up.
  - Single bad frames on the way: elbow drag (drag 7) 81 mm in reach, head drag (drag 15) 132 mm, mostly out of reach.
  - The session contained no hips-and-head-pinned twist; finding 1 is what happens when it does.
- **Auto key** (`rvr.py keyplay`):
  - Pose and key at frame 1 (66 keys), pose and key at frame 20 (63 keys).
  - Playback at frames 1 and 20 matches the posed meshes (0.006 mm).
  - In between, the motion is smooth: the distance from frame 1 grows steadily, and the largest gap to a straight blend of the two meshes is 51 mm (normal arcs, no flip).
- **Do no harm** (`rvr.py harm`, the tester's test rerun):
  - Touch: 0.0 mm and 0 keys (5 cases).
  - Cancel: 0.0 mm (15 cases).
  - Keyed frames: 0.0 mm.
  - Same drag repeated: hand 1.17 / 1.05 mm (tester 1.96 / 1.88), hips 0.01, head 0.29 / 0.09 mm.

### 9. Report table and smaller corrections
- The per-task columns of the report's main table are **route B only**: T01 "1 (1)", T09 "25 (24)" are route B. The totals line and the Rigify column are both routes (T09 Rigify 21 (13)), so the table compares one route against two. Both routes, `rc_read`: T01 3 (3), T02 6 (2), T06 8 (6), T09 52 (51).
- "The deform bone carries only half of the twist": true for the upper arm, 35 % for the thigh.
- T14 end pose (tester's picture 3): the body leans far back and the lifted foot points up; it reads as "falling backwards", not "foot onto a step". The tester lists T14 as fine.

## What the rig description must carry for this kind of rig
Confirmed from the tester's list:
- Read bones for every twist-split segment (`rot_*`).
- The body control `Root_hip`: moved, never rotated by the tool.
- The four spine controls and which one writes which joint.
- The elbow hinge as an explicit axis.
- Quaternion controls.

Corrected:
- **spine1 is swing-only.** Its twist always equals the pelvis twist (0.000 deg measured).
- **spine2's twist is half-way between its neighbours.**
- The share group `[spine1, spine2, spine3]` is wrong for this rig. The kit has no working way to say the two facts above (finding 2).
- The thigh deform bone carries 35 % of the roll, the upper arm 50 %.

Added:
- **The add-on's switch values and their meaning.** The stored `arm_ik_fk_* = leg_ik_fk_* = 1.0` would mean IK through the drivers. The map must be able to name a switch that lives in an add-on property group (an ID property path on the object) and its FK value. Until it can, the launch notes must say "without the add-on".
- **The rig's own `hips` and `shoulders` controls.** They pivot at the waist (`hips` head at 1.21 m), feed `rot_spine_DOWN.*` and `rot_spine_UP.*` through Copy Rotation (BEFORE, local), and the tool never writes them. Hand-set values are kept and read correctly (finding 4).
- **The press read must not clamp a pose the rig really shows**, or the tool must say so. After finding 1 every press is wrong. A press-read loss above about 5 mm should be reported to the animator.
- **What the tool could have found by itself:**
  - Read bones: for each FK control, the non-deform bone that copies it with full rotation; the proposed round-trip check finds the faulty joints automatically.
  - spine1's missing twist: random poses of the rig's own controls; `insp.py` does it in one second.
  - The stored add-on switch values: an ID property on the object.

## Not tested
- The add-on itself: IK mode as the add-on sets it, any FK/IK snap it offers, and its own controls. Fingers, face.
- A kit patch for a swing-only joint (proposed only).
- Recovery from finding 1 by resetting the spine controls.
- The cause of Rig Creator's extra small elbow-pinned flicks.
- Timing (parallel runs).
- Rigify with the ORG read in the window (`v5_4_window` not touched).
- The other six Rig Creator bodies, a real window.

## Files
- Review: `review\REVIEW.md`, `review\scripts\`, `review\out\`, `review\maps\` (copies and variants: `rc_read_tw0`, `rc_read_tw0s23`, `rc_read_hg`, `rc_read_hg23`, `rigify`, `rigify_readorg`), `review\logs\`.
- Pictures, all under 75 KB, `review\pictures\`:
  - `rv_1_t02_spine_twist.png`
  - `rv_2_rigify_def_vs_org_read.png`
  - `rv_3_ik_switch_after_posing.png`
  - `rv_4_blind_tasks.png`
  - `rv_5_hand_made_start.png`
- Tester's four pictures, all looked at:
  - `rc_4_went_wrong.png` shows the first-map fault clearly.
  - T07: the free arm swings up.
  - T16: the free arm flies overhead.
  - T14: the body leans back (finding 9).
  - T06: the arm crosses the body.
  - No twisted limbs, no sideways knees, no stretched mesh seen.
