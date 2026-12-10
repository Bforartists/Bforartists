# CloudRig light biped: independent review (variety round)

Subject: `variety\cloudrig\` (tester's REPORT.md missing; claims taken from the review request). Kit v5.3 frozen, used read-only. Own scripts in `review\scripts\`, results in `review\out\`, logs in `review\logs\`, pictures in `review\pictures\`, map variants in `review\maps\`, patched kit copies in `review\code_patch\` (share-rule fix) and `review\code_swing\` (swing-only experiment), every changed line marked `VAR`.
Harness: `drg.py` = the window call pattern of `v5_3\review\scripts\rvw.py` (16.7 ms mouse events on a real clock, step / settle / polish, release(250)), every shown frame measured on the evaluated rig. Up to four of my headless runs ran in parallel and other jobs share the machine: timing numbers are indicative only.

## Verdict

**Hand over after three small fixes, not as delivered.**

1. Point `launch.json` at the stored (IK) file. It opens the FK copy now, which contradicts the tester's own advice. The FK spine also measures worse, see 5.
2. Add two map lines:
   - `"read": "Hips"` on the hips joint.
   - A chest twist range of ±1.0 rad on spine2.
3. Tell the animator that dragging the chest does not bend the waist. The alternative is to give them the one-line kit patch (finding 4).

What the animator will notice first:
- With the delivered map, a torso twist they made by hand past about 26° snaps the body at the first move: hand 180-200 mm off, mesh jump 230-270 mm.
- With a hip twist made by hand, both feet slide 16 mm.
- Pulling the chest goes nowhere when the hips are pinned.

## Findings (most severe first)

### 1. A trunk twist made by hand beyond the map's limit snaps the body at the first move (every biped map)
- **Script:** `hp40.py`, `cap40.py`, `twistchk.py`.
- **What happens:** the animator twists `CHST-Spine` (stored) or `FK-Spine` (FK) by hand, then drags the right hand 150 mm.

  | hand-made twist | first-move mesh jump | hand to mouse at release |
  |---|---|---|
  | 20° | 0.0 mm | 0.3 mm |
  | 40° | 269 mm stored / 230 mm FK | 182 / 203 mm |
  | 55° | 495 / 393 mm | 355 / 434 mm |

- **Cause:** the press reads the pose through `Rig.read_pose(clamp=True)` (`v5_3\code\puppet.py:440-448`). This clamps every joint to the map's `box_rad`, and spine2's twist is limited to ±0.45 rad (25.8°, limits copied from Rigify). On CloudRig the chest read carries the whole trunk twist, because DEF-Spine shows none. The solver therefore starts from a different pose than the rig shows, and the first solve pulls the rig onto it.
- **Proving patch (map only):** `review\maps\LIKORch_tw.json` sets spine2's twist range to ±1.0 rad.
  - Jump at 40° and 55°: 0.1 mm.
  - Hand to mouse: 10 / 24 mm.
  - Ordinary twists (TW1, TW3) are unchanged to 0.1 mm.
  - Cost: in the extreme T02 pull the solver now twists the chest to 57° (read-back 17 mm instead of 11 mm).
- **Same in every other map:** twisting a single trunk control 40° gives a 181-225 mm clamped read-back gap in all biped and quadruped maps (Rigify, ARP, Mixamo, Rig Creator, dog, Rigify quadruped).
- **Kit-side fix (not tested):** never clamp the press pose. Widen each joint's box so that it contains the value read at press.
- **Picture:** `rv6_handmade_twist40_snap.png`.

### 2. Spine twist fault: confirmed, and it is not limited to extreme pulls with the map as given
**Script:** `drg.py`, scenarios TW1-TW4 (ordinary torso twists), HD, T02 (the tester's extreme case), HP (hand-made start). Results in `out\d_*.json`.

Read-back = how far the pose read at the next press is from the rig, in mm.

| drag | LIKOR stored / FK | LIKORc stored / FK |
|---|---|---|
| TW1: right shoulder back 120 mm, hips pinned | **109 / 110** | 0.2 / 0.6 |
| same, then the third drag | **168 / 168** | 0.1 / 0.1 |
| TW3: left hand across, feet pinned | **154 / 154** | 0.4 / 1.2 |
| TW4: 4 pins, shoulder forward | 20 / 21 | 1.1 / 3.3 |
| T02 drag 1 (in reach) | **316 / 316** | 0.2 / 0.1 |
| T02 drag 2-3 (out of reach) | **941 / 1021** | 11.8 / 11.4 |

- **Rig against the solver during the next drag (LIKOR):** 105-154 mm, and the tool reports the joints as "unfollowed".
- **With LIKORc, ordinary twists are fine:** read-back ≤ 1.2 mm stored, ≤ 3.3 mm FK. Head-down drags (HD) show 5-7 mm stored and 15-24 mm FK; the FK numbers are finding 5, not twist.
- **Tester claims:**
  - "805 mm" is confirmed; I measured more (941-1021 mm).
  - "LIKORc cuts it to 140 mm in the most extreme case": my path gives 11-12 mm. The size depends on the path.
- **Cure:** read from a bone that shows the twist. Marking the joint swing-only is not the right cure.
  - Swing-only patch: `code_swing`, env `PUPPET_VAR_SWING`, which holds the twist of a listed joint at its press value with weight 1e4. On LIKOR it removes the read-back gap (≤ 1.3 mm), but it costs reach:

    | drag | swing-only miss | LIKORc miss |
    |---|---|---|
    | head aside after head-down, hips pinned | 79 mm | 1.5-2.5 mm |
    | T02 first drag | 66 mm | 6 mm |
    | TW4 shoulder | 57 mm jump | |

  - Swing-only also does nothing for a twist made by hand: the start read-back stays 29 mm.
  - Swing-only on spine1 combined with LIKORc loses the same reach. The share rule then pulls the chest twist down to spine1's zero.
- **Proposed checker test (`twistchk.py`):**
  - For every control the map writes for a trunk joint in the current switch state (plus the body control and trunk IK targets), turn it about its own bone axis by ±20° and +40°.
  - Read the pose as a press does, run the puppet's forward kinematics, and compare with the rig's joints.
  - FAIL when the twist adds more than 5 mm at ±20°. LIMIT when only the clamped read fails. The 40° row exposes finding 1.
  - Results:

    | map | state | result |
    |---|---|---|
    | LIKOR | stored | `CHST-Spine` FAIL (8.2 mm at 20°, 16.1 at 40°) |
    | LIKOR | FK | `FK-Spine`, `FK-Chest` FAIL |
    | LIKORc | both | chest **pass** (0.0) |
    | Rigify light biped | | pass |
    | Rigify read-ORG | | pass |
    | ARP fk, ARP best_read_v4 | | pass |
    | Mixamo FK, Mixamo IK stored | | pass |
    | Rig Creator rc_read, rc_spine1, rc_fixspine | | pass (rc_fixspine `rot_spine_DOWN.002` 3.7 mm at 20°, 7.0 at 40°: below tolerance) |
    | dog plain, Rigify quadruped | | pass |
    | tube T12 | | pass |

  - It also catches finding 3, which the kit's map checker misses as well.
- **Pictures:** `rv2_ordinary_twist_readback.png`. The dark solver lines leave the mesh with LIKOR.

### 3. New: the hips hide half their twist, so the feet slide 16 mm after a hip twist made by hand
- **Script:** `twistchk.py`, `drg.py` HP.
- **What happens:** twisting `HipsLower-Spine` 20° gives 16.5 mm read-back (33 mm at 40°), in both maps and both states.
- **Cause:** the map reads hips from `DEF-Hips`. Its parent `STR-Hips` copies `HipsLower-Spine` rotation at influence 0.5, and DEF-Hips itself is a Stretch-To bone. So the puppet sees half the hip twist, while the thighs (children of ORG `Hips`) take all of it.
- **Hand-made start** (chest 35°, hips -20°, neck and head 15°), stored, LIKORc:
  - Start read-back is 16.5 mm.
  - Both foot pins are captured 16.5 mm away from the rig's feet, and the feet slide 16.5 mm on the first drag.
- **Proving patch (map only):** `"read": "Hips"` (`review\maps\LIKORch.json`) brings start read-back and slip to 0.0 mm.
- **Tester claim:** the tester's list says "23 ORG read bones plus Chest". Hips is missing from it.
- **Picture:** `rv3_handmade_start.png`.

### 4. Q2: the spine share rule blocks chest drags. Actual cause found and patched
- **Script:** `exp_share.py` (solver only, exact, deterministic) and `drg.py` SH1-SH3 (through the rig, both states). Results in `out\share_*.json` and `out\q2_*.json`.
- **Confirmed on this rig:** with the hips pinned, pulling the chest (spine2) 100 mm forward:
  - Solver alone: 1.5 mm.
  - Through the rig: miss 98.6 mm in both states.
  - Rigify behaves the same (1.5 mm). That matches the "chest stops 125 mm short" in the v5.3 review, F6.
- **The suspected cause is not it.** Jacobian in parent world frames against residual in rest frames: a finite-difference check of `_share_rows` is exact (0.000) at the reference, with or without hips rotation. The error grows linearly with the bend (0.006 at 0.01 rad, 0.064 at 0.1, 0.19 at 0.25 per axis). That is the first-order approximation of the rotation-vector change, not a frame mix-up, and it does not block anything.
- **Actual cause:** `v5_3\code\solver\solve_puppet.py:369-371`.
  - The inner preset `press_e` holds the world orientation of the dragged ball joint (`hold_dragged`, weight `hold_w` 300).
  - When the dragged joint belongs to a share group, the hold says "the chest keeps its world orientation". Any bend of the lower spine must then be cancelled by an opposite chest bend.
  - The share rule (weight 300) says both bend alike. Together they allow only "no bend".
  - The plain biped has no share group, which is why it moves.
- **Patch:** `review\code_patch\solver\solve_puppet.py`, one condition on line 370 plus a switch (`PUPPET_VAR_HOLD_SKIP_SHARED`, `VAR`). A dragged joint of a share group gets no orientation hold.
- **Results:**

  | case | stock | patched |
  |---|---|---|
  | solver alone, chest 100 mm fwd, hips pinned | 1.5 mm, bends 0.1° / 0.0° | 86 mm, spine1 19.8° / spine2 19.8° |
  | through the rig, stored | miss 98.6 mm | miss 23 mm |
  | through the rig, FK | | miss 37 mm (see 5) |
  | Rigify, same drag | 1.5 mm | 87.5 mm, 13.3° on all three spine joints |

  - Head-down drags (three cases) give identical numbers to the stock kit. Only drags of share-group joints change, and the solver is deterministic.
  - Drags of other joints through the rig (TW1, TW3, HD) are unchanged within the run-to-run noise.
  - The plain biped's automatic map has no `share_groups` (`plain5.auto_map`, `solver={}`), so it is unchanged by construction.
- **Caveat for the animator:** the patched chest drag curls the whole trunk. On CloudRig the "chest" joint sits low (1.34 m), so a 100 mm pull tilts the chest 40° and moves the head about 400 mm. T11 (chest back, side, forward, feet pinned) changes from "upright block over bent knees" to a lean. Whether that is wanted is the animator's call. A softer share for the dragged joint would be the next thing to try (not tested).
- **Alternative tested:** removing the share rule gives an S-curve: the lower spine bends 20° forward and the chest 20° back, staying upright.
- **Picture:** `rv1_chest_pull_share_rule.png`.

### 5. FK state: the CloudRig FK spine shortens when it bends. The rig drifts from the solver over a long session
- **Script:** `drg.py`, `long.py`.
- **Short drags:** in FK, chest and head drags end 18-24 mm off the solver, against 6-7.6 mm in the stored state. In every one of them the gap equals the measured segment stretch.
- **Cause:** `FK-Spine` pivots at 1.215 m, halfway along DEF-Spine (1.09-1.34 m). A bend therefore shortens the lower spine (DEF-Spine is Stretch-To), and the puppet's segments are rigid.
- **30-drag session** (0/1/2/4 pins, pins set and cleared mid-drag, 30 % erratic paths):

  | state | rig vs solver | pin slip | feet drift (feet pinned) | odd control values |
  |---|---|---|---|---|
  | stored | ≤ 3 mm (one drag 5.4 mm) | | ≤ 0.7 mm | none |
  | FK | settles at 5-11 mm from drag 11 on | up to 11.8 mm | | none |

- **Picture:** `rv5_fk_spine_compression.png`.

### 6. Q3: one control, two joints, fixed ratio (FK-Spine 0.5 / 1.0)
**Short answer:** the existing format already expresses the ratio. What it cannot express is the shortening.

- **The ratio is already there.**
  - The share rule makes the two local bends equal. That is exactly 0.5 (lower spine) and 1.0 (chest) in world terms, and `FK-Spine` receives the chest's world change (`spine2 → FK-Spine`, relative write).
  - An explicit form also works: spine1 → `FK-Spine` gain 2.0, spine2 → `FK-Chest`. The writer gives `FK-Chest` the remainder because it is written after its parent. This is `review\maps\LIKORch_fk2.json`, and it gives numbers identical to within 0.3 mm.
  - Raising `share_w` to 3000 changes nothing (identical gaps).
- **What it cannot express:** the shortening from finding 5.
- **Smallest addition (sketch, not tested):** a per-joint `"pivot": 0.5` on spine1, meaning "this joint turns about a point halfway along the bone, and the segment length follows". Alternatively, refresh segment lengths from the rig after each write round instead of only at press (`refresh_lengths`, `puppet.py:396-408`, today only with `live_lengths`, at press).

### 7. Stored IK arms from a twisted start: the elbow leaves the solver
- **What happens:** after the hand-made start (HP), dragging the right hand puts the IK elbow 43-56 mm off the solver (reported as unfollowed `farm_R`). In FK it is 7 mm.
- **Also seen:** with the chest twisted 40° (wide-limit map) the elbow is 29-42 mm off.
- **Cause:** not found. Suspect: the pole is written from rest-pose coefficients (`pole_pos`, `puppet.py:579-603`), which do not hold once the chest is twisted. The tester's tasks start from rest and do not show this.

### 8. Q4: which state to open, switches, and the 4.6 mm "first drag"
- **Default state:** stored (all IK), with `mode=keep`.
  - The tool never changes switches in the window path: 478 custom properties, constraint mute and influence values, and IK-stretch values were checked before and after 8 drags (`sw.py`), with no change.
  - Stored wins on spine and long sessions (findings 4, 5). FK wins only on elbows from twisted starts (finding 7).
  - `launch.json` must be changed to the stored file.
- **Checker quirk confirmed.** Cause: `check_map.py:192/199` calls `reset_pose("fk")` before applying each state, so its `stored` row and every "<limb> switch=…" row run with all other limbs in FK.
  - The checker also ends with `reset_pose("fk")` (`check_map.py:209` and `:224`). It zeroes every pose channel and sets every limb FK. It must never be run on an animator's open file.
- **The 4.6 mm is not a "first drag" effect.** It is the wall clock.
  - Rerunning the tester's own do-no-harm test twice gave 4.7 mm on repeat 2 of HeadTop in one run and on repeat 3 in the other (4.2-4.7 mm). The hand drag gave 0.7-1.3 mm.
  - Exact replays through `move()` (no clock) are bit-identical.
  - Dropping one mouse event changes the end pose by 0.29 mm.
  - Window runs end 4.8-6.2 mm from the exact replay in the out-of-reach head-down drag.
  - **Cause:** which mouse events get solved depends on measured solve time (coalescing, budgets). The warm starts differ, and the tight solve at release stops in a flat valley when the target is out of reach (`CUM_ITERS` rule, `puppet.py:1419-1421`) at a path-dependent point.

### 9. Q5: the weak map T is reported, but not where the animator looks
- **What happens** (stored, T):
  - Ordinary drags end 35-176 mm from the mouse (TW1, TW3, HD), while the solver itself is 1-39 mm from it.
  - Head-down with the hips pinned: the head stops 176 mm short, and the solver's arm is 197 mm from the rig.
- **What the window shows:** only one red line after release, "the rig could not follow the solver: …", listing joints and mm (`v5_3_window\code\puppet_window.py:671`).
  - Nothing during the drag except the yellow "settling" line.
  - The `overridden` list (FK-Spine, FK-Chest) is stored in the result (`puppet_window.py:167`) but never drawn.
  - Nothing says why or what to do.
- **Verdict:** an animator would see a broken tool.
- **Needs:**
  - At press, name the overridden controls and the switch that causes it, e.g. "FK-Spine and FK-Chest are driven by Spine IK = on: the spine will not follow".
  - Keep a marker on the joints that are not following while the drag runs.
- **Picture:** `rv4_weak_map_T_stored.png`.

### 10. Tester's numbers
**Recomputed from `results\tasks\r_*.json`:**

| claim | result |
|---|---|
| pops 95 / 97 / 98 / 99 | confirmed |
| Rigify 92 pops | confirmed |
| T01 miss 1.2-1.3 mm | confirmed |
| T02 miss 528 / 756 / 126 / 140 | confirmed |
| T09 miss 3.0-3.5 | confirmed |
| step median "about 11 ms" | not reproduced: the median of the per-drag medians is 12.5-14.7 ms (how the tester pooled it is not known) |

**The Rigify comparison is shaky:**
- I reran Rigify T01 and T09 with the tester's harness (`rvw_cr.py`). T01 drag 2 does end 129 mm off (unfollowed `hand_end_R`), and T09 256 mm. So the tester's Rigify numbers reproduce.
- But the v5.3 review's own table (copied into `compare_tables.md` as "Rigify (REVIEW.md)") gives T01 miss 0.
- So "arms follow much better than on Rigify" rests on a Rigify baseline that disagrees with the v5.3 review for T01. It holds for T09. Not resolved here.

**Blind or not:**
- LIKORc was written after the first task run showed the T02 fault, so its T02 numbers are not blind.
- All my scenarios are blind for every map: TW1-TW4, HP, HP40, SH1-SH3, the long session, the switch check, and the cross-map twist check.

**Do-no-harm, rerun with the tester's harness (stored):**
- A touch writes nothing (0.0 mm, 0 keys).
- Cancel is exact in all 12 cases (0.0 mm).
- Keyed frames are untouched (0.0 mm).

**Keys** (`long.py`): a pose keyed at frame 1 and another at frame 20 through `Rig.key_controls` play back exactly (0.0 mm at 1, 20, 30). Frame 10 lies between them: 31-43 mm from the average of the two, no flip.

## Pictures (all checked by eye)

**Mine:**

| picture | what it shows | what looks wrong |
|---|---|---|
| `rv1_chest_pull_share_rule.png` | frozen kit vs patch | Frozen: chest pull does nothing; with feet pinned the upper body stays an upright block over bent knees. Patched: the waist bends, but the curl is strong (head swings far forward and down). |
| `rv2_ordinary_twist_readback.png` | LIKOR vs LIKORc | The meshes look the same; with LIKOR the solver's left arm and chest lines lie well off the mesh, so the next press starts from a wrong pose. |
| `rv3_handmade_start.png` | feet slide without `read: Hips` | Both feet pulled 16 mm; the elbow line is off the IK arm in both columns. |
| `rv4_weak_map_T_stored.png` | weak map T | Hands and head far from the mouse; with the head down the neck folds sharply. |
| `rv5_fk_spine_compression.png` | FK vs stored | FK solver lines lie off the chest and shoulders by 17-18 mm. |
| `rv6_handmade_twist40_snap.png` | 40° hand-made twist | Right arm swings 270 mm away from where the animator posed it. |

**The tester's (all looked at):**
- cr1/cr2/cr3:
  - T07 "crouch then hand to the floor": the trunk twists and the free arm sticks out sideways; the hand is 213-245 mm short.
  - T16 "hips sideways" (rigid carry): the free arm flies up.
  - The rest look plausible.
- cr4: matches finding 2.
- cr5: weak map T: the T06 body is folded sideways with the left hand far from the knee.
- cr6/cr7: plausible. Rigify T09 has the hand above the head, far from the mouse.

## What the rig description must carry for this kind of rig

The tester's list checked line by line against `maps\cloudrig__biped_light__LIKORc.json`.

**Confirmed (all present in the map):**
- 26 joints on first-segment deform bones.
- 24 read bones.
- Hinge axes (forearm `chain_normal`, knee/toe explicit; toe_L axis fixed).
- 20 FK controls incl. `HipsLower-Spine` (hips) and `FK-Spine` (spine2 only).
- Body control `TORSO-Spine`.
- Five switches on `Properties` (0 FK / 1 IK).
- IK targets and poles; spine IK target `CHST-Spine` on spine2 with the neck as extra.
- Limits, stiffness, share group.

**Corrected:**
- "Which controls a constraint overrides per state" is not told: the kit finds it at press (`replace_info`, `capture_base`).
- Limits are not harmless guesses. The spine twist range decides whether a hand-made pose is read at all (finding 1). On CloudRig spine2 needs about ±1.0 rad of twist, because it carries spine1's twist too.

**Added (missing from the list):**
- `"read": "Hips"` on hips.
- `mesh_follow`: the second twist segments (`DEF-*_2`) belong to the first-segment joints.
- The foot rule (lateral ±50°).
- Default pins and part pins, the forward frame from the feet, size normalisation.
- The `ik_stretch` recipe (only the checker uses it).
- Spine1 has no bone that shows its twist: say so, so that a reader knows its twist is absorbed by the chest read.

**Could the tool find these by itself?**
- Yes:
  - The read bone: a DEF bone with Stretch-To or a partial Copy Rotation, plus a same-named non-DEF bone at the same head.
  - Switch properties: custom properties on `Properties` that drive constraint influences.
  - IK targets and poles: from the IK constraints.
  - FK control to ORG bone: from the Copy Transforms chains.
  - Twist-split segments: from names and vertex groups.
  - Hinge axes: measured, the checker already does it.
  - The FK-Spine ratio and pivot: by probing.
  - Overridden controls: already found.
- No, must be authored: ranges of motion (twist included), stiffness, share groups, default pins, carry mode.

## Not tested
- A real window (the overlay and how the red line reads were checked in code, not on screen).
- The cause of the IK-elbow gap from twisted starts (finding 7).
- A press that widens limits instead of clamping (kit sketch, finding 1).
- The pivot / live-length addition (finding 6).
- A softer share for the dragged chest (finding 4 caveat).
- Swing-only on the hips.
- Carry modes and revisit tests: I did not rerun them.
- Timing in isolation from other jobs.
