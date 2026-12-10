# Independent review: Auto-Rig Pro light biped with puppet kit v5.3

Subject: the already-generated ARP light biped (`split\rigs\arp__biped_light.blend`, add-on never run), tested by the variety-round tester in `variety\arp\`. Everything here was measured headless (`bforartists.exe -b --factory-startup -t 1`, fresh user-resources and temp folder per run, deleted after it), on copies of the rig, with the tester's harness call pattern (`v5_3\review\scripts\rvw.py`: mouse events every 16.7 ms, `step()` per coalesced event, `settle()` / `polish()` from the 8 ms timer, `release(250)`, every shown frame measured on the evaluated rig). No window was opened, no add-on was run, no process I did not start was touched. Other jobs' Bforartists processes were running the whole time and most of my own runs ran up to ten at a time, so **step times in this review are not clean timing numbers**. The one timing-sensitive test (finding 7) ran with nothing else of mine running.

Scripts (all in `review\scripts\`): `rvw_rev.py` (the tester's `rvw_arp.py` copied, review hooks marked `REVIEW`: window write mode, deterministic clock, budget override, window-memory press), `rev_tests.py` (the review's tests), `facts_rev.py` (what the rig itself carries), `chestdbg.py` / `chestdbg2.py` / `chestdbg3.py` (chest drag, solver only), `draw_rev.py` + `draw_rev_sheets.py` (pictures). Results in `review\results\<test>\`, logs in `review\logs\`, map variants in `review\maps\` (each changes only what its name says).

## Verdict

**Yes, with warnings, but the warnings list is longer than the tester's and two cheap fixes should come first.** Arms, hands, feet and the hips work well on this rig: reaching, stepping, pinning, a 30-drag session with pins on and off, keys and playback all hold up (no drift, no odd Euler values, keys replay to 0.0 mm). What an animator will notice first:

1. **The waist never bends when the chest is dragged.** With the feet pinned the whole body tips from the ankles like a plank; with the hips pinned the chest does not move at all (1.3 mm of 100 mm). This is a kit bug in the map's spine share rule and it is the same on the Rigify biped (finding 1). The tester's explanation ("only two spine joints") is wrong.
2. **A knee will not bend when it is dragged** (5.5 deg), and with the hips pinned the knee cannot even be lifted (149 mm short).
3. **The squat stops about 190 mm short** of a 450 mm crouch, because of the map's ±50 deg ankle guess.
4. **The free arm swings up rigidly with a tilting chest** (the tester's T07 and T16 pictures).

Must fix before a hands-on try:

- Snap the other limb set at release, or at least warn. This needs only the kit's own writer and is proven here (finding 2).
- Ankle range ±80 in the map (finding 4).
- Correct the launch notes:
  - The stored IK file works as it is in the window's default "keep" mode (finding 8).
  - Avoid chest drags and hand-made poses past the map's limits (findings 1 and 3).

## Findings (most severe first)

### 1. Chest drag: the spine does not bend, on ARP and on Rigify (cause: the map's share rule in the solver). Contradicts the tester's cause.
Scripts: `chestdbg.py`, `chestdbg2.py`, `chestdbg3.py` (solver only, `move()`, nothing written), and `rev_tests.py t_limits` / `t_joints6` (window pattern).

- **Hips pinned (both), chest asked 100 mm.**
  - Moved 1.3 mm on ARP and 1.5 mm on Rigify, in all four directions and with both solver presets (`puppet` and `press_e+`).
  - The spine turns 0.08 deg.
- **Window pattern** (`limits`, map as is):

  | chest drag, feet + hips pinned | asked | missed by |
  |---|---|---|
  | toe-touch | 461 mm | 459.7 mm |
  | back-bend | 206 mm | 204.7 mm |
  | side-bend | 255 mm | 253.5 mm |

- **Feet pinned, hips free:** the chest gets there by sliding the hips 96 mm with 0.0 deg spine bend. That is the "chest moves as a block" the tester saw.
- **Cause, isolated by switching one map setting at a time:**
  - Not the spine limits: `spine2x` gives the same misses.
  - Not the stiffness (`spinesoft`), not `hold_orientation`, not the mass springs (spring 0 / 0.1 / 0.3).
  - Removing `share_groups` makes the chest move 80.8 mm, with spine1 and spine2 turning 22.68 and 22.67 deg.
  - Lowering `share_w` gives:

    | share_w | chest moves (of 100 mm) |
    |---|---|
    | 300 | 1.3 mm |
    | 30 | 3.1 mm |
    | 3 | 17.6 mm |
    | 0.3 | 59.1 mm |

    Rigify behaves the same.
  - Equal turns cost nothing under the share rule as written (`solve_puppet.py:260`, the cost is zero when every joint has the group mean). The solution without the rule *is* equal turns. So the rule should not change it, yet it stops the spine in proportion to its weight.
  - My reading, not proven: the rule's Jacobian (`solve_puppet.py:240-258`) uses the parents' world frames (`Wpb.T`), but its residual uses the rest frames (`S.Q[j]`). The solver therefore sees a cost increase that is not there.
- **Removing `share_groups` is not a clean stopgap.**
  - Head-down with the chest pinned gets worse: miss 112 → 225 mm.
  - Then the guessed spine limit (±0.45 rad = 25.8 deg per joint) is the next wall: toe-touch still misses 380 of 461 mm, both joints at 25.5 deg.
- Picture `rev_1_chest_cannot_bend.png`.

### 2. FK↔IK switch after posing: 232-551 mm jump in both directions. The kit can snap the other set in 4-7 ms. Confirms the tester (261 mm) and gives the fix.
Scripts: `rev_tests.py t_fk2ik`, `t_ik2fk`.

| case | jump without snap | jump after snap |
|---|---|---|
| FK → IK, crouch 300 | 232 mm | 0.07 mm |
| FK → IK, hand reach | 407 mm | 0.01 mm |
| FK → IK, foot step | 342 mm | 0.05 mm |
| FK → IK, crouch + hand to floor | 484 mm | 0.01 mm |
| IK ("keep" on the stored file) → FK, crouch | 285.5 mm | 0.01 mm |
| IK ("keep" on the stored file) → FK, hand | 550.6 mm | 0.0 mm |

- **The snap:** `R.clear_base(); R.fit(pose, "ik", items=<IK targets, poles, IK toe controls>)` while the switches stay in FK (and the mirror for FK controls).
  - It leaves the visible pose unchanged (0.0012 mm) and takes 4.2-6.7 ms, 2 updates.
- **To avoid the jump**, snap the other set at release, every release. It is cheap enough. If it is not wanted, warn in the overlay when the limb mode differs from the set that was written.
- The IK targets have Child Of `c_traj` and the poles Child Of `c_root_master.x` / `c_foot_ik`. The kit's writer handles that already.
- Picture `rev_3_fk_to_ik_switch.png`.

### 3. A pose made by hand past the map's guessed limits: the tool's skeleton sits up to 307 mm off the mesh, with a permanent red warning. New.
Script: `rev_tests.py t_handfk`, `t_ikstored` (hand-moved IK controls).

**Poses inside the limits and pure twists are read exactly.**
- Read vs rig 0.0 mm, touch writes 0.0 mm.
- A 30 mm drag moves only what it should: far joints 0.0 mm, miss ≤ 0.1 mm hand / foot.
- Upper-arm twist of 60 deg and thigh twist of 40 deg are read exactly too (the `read` bones `arm.l` / `thigh.l` carry the twist).

**The test pose past the limits**, set with the rig's own FK controls: spine 40 + 35 deg, neck 45, clavicle 35, wrist 80, ankle 65. What happens:

- **`read_pose()` clamps it to the map's limits.**
  - Clamp per joint: foot_L 18.9 deg, spine1 14.2, clav_R 11.8, hand_R 10.5, neck 9.4, spine2 9.1.
  - The solver's skeleton is then **307 mm** from the rig at hand_R.
- **The mesh is not damaged.**
  - The relative write moves only what the solver changes.
  - A touch writes 0.0 mm.
  - A left-foot drag moves the mesh 30 mm, as asked.
- **But:**
  - The dragged dot jumps to the clamped place at press: 304 mm for the hand, 234 mm for the head top.
  - The drag misses the mouse by that much (hand 304 mm, head 233 mm).
  - The rig-vs-solver gap stays at 307 mm, so **every** drag ends with the red line "the rig could not follow the solver: hand_R 308 mm", even a drag of the left foot.
- **The same happens in IK:** turning `c_foot_ik.l` 25 deg and raising it gives a 42 mm read error at the toe (clamp 9.9 deg) and a permanent red warning.
- **Cause:** `Rig.read_pose(clamp=True)` at press (`puppet.py:440-449`) against limits that this rig does not have (finding 4).
- **Fix options:**
  - Read without clamping, and let the solver start outside its box.
  - Or widen the guessed limits to what the rig really allows.
- Picture `rev_2_handposed_beyond_limits.png`.

### 4. Joint limits: all of them are the map's guesses; ARP carries none. The ankle guess is the one that bites today.
Scripts: `facts_rev.py` (results `facts_rev.json`), `rev_tests.py t_limits` with map variants.

**What the rig itself carries** (`facts_rev.py`):
- No LIMIT_ROTATION on any FK control or deform bone.
- The only rotation limits are in the IK foot-roll mechanism (`c_foot_bank_01/02`, `c_foot_heel`, `c_toes_end`).
- IK limits are off on every bone. `lock_ik` X/Y is set on the knee and elbow chains, and `lock_rotation` X/Y on `c_leg_fk` / `c_forearm_fk`. Those say "hinge about local Z", not a range.
- So ±50 deg is not read from the rig. It was copied from the Rigify map (the v4.1 engine report says so: `v4_1_engines\arp\ENGINE_PUPPET_V4_1.md:140`, "they are copied guesses").

**What each guess does to reach** (miss at release; ten far-reaching drags per map variant):

| guess | effect |
|---|---|
| Ankle ±50 | Crouch 450 mm with the feet pinned misses 187.7 mm. With ±80 it misses 3.3 mm. Confirms the tester (290 → 497 mm on a 500 mm crouch). |
| Spine ±0.45 rad per joint | Invisible today (finding 1). Once the share rule is fixed it will limit a toe-touch: both joints at 25.5 deg, 380 mm short. |
| Neck / head ±0.6 / ±0.8 rad box | Head drags end with neck and head on these limits (34.4 deg). The in-reach head pops of finding 6 happen there. Widening them (`neck2x`) does not change the head-down miss (112-114 mm). |
| Clavicle ±0.4 rad | Hand high overhead 1.2 → 0.5 mm. Negligible. |
| Wrist ±1.2 rad | A wrist bend with the elbow pinned: 1.3 mm in all variants. No effect in what I tried. |
| Toe hinge ±0.8 rad, elbow and knee hinge 0-150 deg | Not limiting in my tests. |

Picture `rev_4_reach_walls.png` (crouch with ±50 and with ±80).

### 5. Knee: does not bend when dragged, and cannot be lifted with the hips pinned. Confirms the tester and extends it.
Script: `rev_tests.py t_joints6` (left knee, 0/1/2/4 pins).

| pins | knee bend | miss |
|---|---|---|
| none | 5.5 deg | 7.1 mm |
| right foot | 5.5 deg | 9.8 mm |
| right foot + hips | 5.5 deg | 149 mm |
| right foot + hips + both hands | 5.5 deg | 149 mm |

- In the last two rows no limit is hit, so it is not the thigh box.
- The tester's T14 foot drag does bend the knee (78 deg). Only knee drags do not.
- Picture `rev_4_reach_walls.png`.

### 6. An erratic real hand: bigger pops than the tester's smooth paths, a settle twitch up to 81 mm, and the same path giving different results run to run.
Script: `rev_tests.py t_erratic`.
- **The paths:** reversals, zigzags, 35-60 mm-per-event bursts, one-event flicks, pauses of 40-400 ms, and 3 mm 9 Hz tremor at the end. Six drag kinds × 3 seeds, run twice (`erratic`, `erratic2`).
- **In-reach pops at ordinary mouse speed (1-15 mm per event):**
  - Up to **81-96 mm** in the left-elbow drag with the feet pinned. The clavicle swings 17-28 deg in single frames (`erratic2.log`, frames 106-111).
  - The tester's worst was 73-76 mm.
- **After a one-event flick of 230-380 mm,** the body lands up to 124-259 mm in one frame. That is the catch-up after a flick, not a reach failure.
- **Settle / polish twitch after the mouse stops:** up to **81 mm** at the end of a hand drag (hips or feet pinned), not after a flick.
- **Shown vs exact:** up to 258 mm (the flick catch-ups).
- **Pins:** slip ≤ 0.94 mm. No stretch, no limit violation, `unfollowed` none.
- **Run to run, same seed and path:**
  - Hand R with hips pinned, seed 2: one 259 mm pop in the first run, worst 11.7 mm in the second.
  - Left elbow, seed 0: 95.8 mm, then 81.4 mm.
  - This is finding 7 again.

### 7. "Same drag, different pose": the cause is timing, proven; the rig is deterministic. Confirms the tester's guess.
Script: `rev_tests.py t_repeat` (4 repeats × 4 variants × 3 cases, run with nothing else of mine running).

| case | real clock, budget (as the window) | fixed clock 12 ms, budget | real clock, no budget | fixed clock, no budget |
|---|---|---|---|---|
| hand, hips pinned | 0.1 / 5.0 / 0.6 mm | 0.004 / 1.1 / 0.02 mm | 0.3-0.55 mm | **0.000 mm** |
| head top, feet + hips pinned | 15.1 / 0.07 / 0.3 mm | 0.2-0.4 mm | 0.0-0.03 mm | **0.000 mm** |
| hips, feet pinned | ≤ 0.004 mm | 0.000 mm | ≤ 0.004 mm | **0.000 mm** |

Numbers are mesh max distance to the first repeat.

- **Two timing sources, each enough on its own:**
  - Which mouse events get solved depends on how long the calls really took (coalescing). With the real clock, the call pattern differs in every repeat.
  - Inside `step()` the solve stops at a wall-clock deadline (`puppet.py:1409`, budget 35 ms on this rig).
- **The rig is deterministic.**
  - Writing the same pose twice from rest gives 0.0 mm.
  - Write rounds never reach the cap (max 3 of 6).
  - `release()` never stopped early.
  - The only drivers on written controls are the `stretch_length` scale drivers, which stay at 1.
- **Why the head differs most:** the end pose depends on the path because the head/neck problem has a flat valley at the guessed neck and head limits. The hips drag is well posed and ends within 0.004 mm whatever the timing.
- **Fix direction:** either accept it and say so, or make the end pose path-free, for example a fixed-iteration tight solve from the press pose at release.

### 8. The file as stored (IK limbs): the window's default "keep" mode works. Nothing is flipped or said. The tester's FK switch was not needed.
Script: `rev_tests.py t_ikstored` (8 drags, in "keep" on the original IK file and in FK).

- **Same mesh as FK:**
  - Hand, crouch, foot step, chest, elbow and hand-to-chest end 0.0-0.1 mm from the FK result.
  - Head-down 2.0 mm, knee-up 0.4 mm.
- **Fewer write rounds than FK:** 1-2 instead of 2-3.
- Gap ≤ 0.30 mm, `unfollowed` none, pose read at press 0.0 mm off.
- **Nothing is damaged, and the overlay says nothing about IK or FK.** The animator gets keys on the IK controls without knowing it. Switching to FK afterwards jumps (finding 2).
- **Launch notes:** the tester's notes say the copy "has the four ik_fk_switch values set to 1.0 (FK)". That is fine, but not required.

### 9. A long session of 30 drags: no drift, no odd values. New, positive.
Script: `rev_tests.py t_session30`. It emulates the window:
- `W5Session` copied from `puppet_window.py:54`.
- Pins captured at placement, as the window does.
- The remembered pose is used while the rig state key is unchanged.
- 30 drags of 7 joints, with the feet, a hand and the hips pinned and unpinned in between.

Results:
- **Remembered pose vs rig at press:** 0.001-0.19 mm. It is bounded, and falls back to 0.11 mm.
- **At the end:** read vs rig 0.004 mm.
- **Pins:** hold within 0.06 mm on in-reach drags, 0.7-1.1 mm on the four out-of-reach drags.
- **Controls:**
  - Euler components stay within ±80 deg. None wound past 180, none flipped to the other Euler triple.
  - Locked rotation and location channels stay 0. The writer respects the `[T,T,F]` locks of `c_forearm_fk` / `c_leg_fk`.
  - Scale stays 1, no `unfollowed`.
- **The four big misses** are findings 1, 4 and 5 again:
  - hand up with the hips pinned, 125 mm
  - hips down 150, 71 mm
  - chest forward-down, 91 mm
  - knee up, 129 mm
- Picture `rev_5_long_session_and_keys.png`.

### 10. Keys through the kit's key path play back as posed. New, positive.
Script: `rev_tests.py t_keys`.
- **Setup:** 3 drags keyed at frame 1 and 5 drags keyed at frame 20, with `key_controls(..., switch_props='changed')` as `Drag.finish` does with auto key.
- **Playback:** frame 1 and frame 20 replay to 0.0 mm.
- **No Euler winding:** no component travels more than 180 deg between the keys. The largest control turn is 53 deg (`c_head.x`).
- **In between:** the Euler curves stay within 1.54 deg of the shortest rotation. The mesh at frame 10 is 19.5 mm from a slerp of the same controls. That is ordinary Euler interpolation; nothing is odd.
- **Ease:** per-frame mesh steps rise and fall smoothly (5 → 57 → 6 mm).

### 11. Six joints × 0/1/2/4 pins.
Script: `rev_tests.py t_joints6`.

| dragged joint | 0 / 1 / 2 / 4 pins |
|---|---|
| hand R | Clean in all four: worst pop 12.6 mm, miss 0.3 mm. |
| foot R | Clean in all four: no pops, miss 0.7 mm. |
| elbow L | Fine with 0-2 pins. With 4 pins it misses 72 mm and the shown pose is 31 mm off exact. |
| head top | In-reach pops 96 mm (hips pinned) and 69 mm (4 pins), shown vs exact up to 219 mm. Neck and head sit on their guessed limits (finding 4). |
| chest | Finding 1. |
| knee | Finding 5. |

### 12. Smaller points

**Tester claims checked:**
- **Pop totals:** "78-81 pops, 59 in reach" is right only without the tester's T17. The full `tasks2` table says 88 pops / 63 in reach. T17 (pin let go mid-drag) has 531 / 722 ms lag p95 / max.
- **"Rig-versus-solver gap ≤ 0.30 mm"** is the kit's convergence tolerance (`DRAG_TOL_MM = 0.3`), not a property of this rig. With a pose past the limits it is 307 mm (finding 3).

**Kit and map notes:**
- **`check_map` note** "2 written control(s) overridden by a constraint: c_arm_fk.l/.r" is misleading. Their only constraint is Copy Location, the tool writes their rotation, and the writer handles them correctly.
- **The free arm in the tester's T07 picture** sticks up about 45 deg above the shoulder while the other hand reaches the floor (rigid carry). The caption does not mention it, and an animator will.

## The tester's "facts the tool had to be told", checked against the map

**The tester's list matches the map:**
- 26 joints.
- 4 twist `read` bones.
- `c_root.x` + `c_root_master.x`.
- 21 FK controls.
- `ik_fk_switch` (fk 1.0 / ik 0.0) on `c_hand_ik` / `c_foot_ik`.
- IK targets and poles.
- Hinge axes.
- Ankle ±50.
- `mesh_follow` (67 entries).
- Pins / stiffness defaults.

**In the map but missing from the list:**
- `frame` (up, forward from foot → toe pairs) and `size` (root, ground, ratio, normalise).
- Every ball-joint box limit, not only the ankle: spine, neck, head, clavicle, wrist, thigh, hips ±3. All are guesses (finding 4).
- Elbow and knee hinge range (0-150) and the elbow axis rule `chain_normal`. Toe hinge ±0.8 rad.
- Solver settings:
  - `hold_orientation` hips, `hold_w`.
  - **`share_groups` / `share_w`, which is what freezes the spine (finding 1).**
- IK extras: `c_toes_ik.l/.r` for the toes in IK.
- `ik_stretch`: how to switch stretch off (`auto_stretch` property and constraints) and what to report.
- Default pins `foot_L` / `foot_R`, pin parts, orient pins.
- `roles` and `scenarios` (test helpers).

**Not in the map but needed:**
- Which control set to snap on a mode switch (finding 2).
- That the file is stored in IK and "keep" works.
- That the fingers are not posed (they ride with the hand via `mesh_follow`).

**What the tool could find by itself** (from `facts_rev.json` and `rig_inspect.txt`):

| fact | how it could be found |
|---|---|
| IK/FK switch property and polarity | 132 drivers read `ik_fk_switch`. The `rotFK` / `scaleFK` / `locFK` influences use expression `var` (so 1 = FK) and the `rotIK` ones the complement. |
| FK controls | Follow the `rotFK` Copy Rotation targets (`arm_fk.l` and so on) to their first control parent (`c_arm_fk.l`), in the visible "Main" collection. |
| Read (blend) bones | The bones that carry both `rotIK` and `rotFK` constraints (`arm.l`, `thigh.l`, `forearm.l`, `leg.l`). |
| IK targets and poles | From the IK constraints (`forearm_ik_nostr`: target `c_hand_ik`, pole `c_arms_pole`; leg: target `foot_ik_target` under `c_foot_ik`, pole `c_leg_pole`). Walk up to the unparented control. |
| Hinge axes | `lock_rotation [T,T,F]` on `c_forearm_fk` / `c_leg_fk` and `lock_ik` X/Y on the IK chains: local Z. The map's explicit knee axis agrees. |
| `mesh_follow` | The mesh's vertex groups and their deform parents. |
| Frame and size | The rest pose. |
| Toe IK control | Naming plus Copy Transforms `toes_01_ik` → `c_toes_ik`. |

**What must be authored or defaulted:**
- Joint limits. The rig has none; a tool default would do, but it must not clamp hand-made poses (finding 3).
- Which control is "the body": `c_root_master.x` versus `c_pos` / `c_traj`. That is a design choice.
- Stiffness, share and hold settings, default pins, carry mode.

## What the rig description must carry for this rig

- **Joint list with deform and read bones:** the upper arm and thigh are read from `arm.l` / `thigh.l` (the twist-split deform bones do not carry the full turn). The elbow and knee use the `*_stretch` bones.
- **Control map:**
  - FK: `c_*_fk`, `c_spine_0x.x`, `c_neck.x`, `c_head.x`, `c_shoulder.*`.
  - Hips: `c_root.x` rotation and `c_root_master.x` location.
  - IK: `c_hand_ik` / `c_foot_ik` targets, `c_arms_pole` / `c_leg_pole` poles, `c_toes_ik` toes.
  - Twist and hinge locks as the rig has them.
- **Limb switch:** `ik_fk_switch` on `c_hand_ik.*` / `c_foot_ik.*`, 1 = FK. Plus which set to snap on a switch.
- **Stretch:** `auto_stretch` and `stretch_length` (leave at 0 / 1). The FK scale drivers read `stretch_length`.
- **Limits written as "authored defaults, not from the rig":** ankle ±80, not ±50. A spine range that allows a forward bend. Never used to clamp a pose read from the rig.
- **A spine description that bends:** share rule fixed, or no share group for this rig until it is.
- **Notes for the window:**
  - Works in the stored IK state ("keep").
  - Fingers are not posed.
  - `c_traj` / `c_pos` move everything and are not written.

## Pictures

**Mine** (all evaluated rig mesh, each under 100 KB, looked at):
- `rev_1_chest_cannot_bend.png`: chest drags with the hips pinned. The map as is: no movement. With `share_groups` removed: 81 mm, then at the spine limit. Plus back-bend, and the window-pattern drag.
- `rev_2_handposed_beyond_limits.png`: hand-made poses past the limits. The solver skeleton (dark lines) is far from the mesh hand and head. The same pose inside the limits is on the mesh. Hand-moved IK controls are 42 mm off.
- `rev_3_fk_to_ik_switch.png`: no snap, the arms leap to the IK targets left at rest (232 / 407 mm). Snapped: no visible change.
- `rev_4_reach_walls.png`:
  - The straight knee with the hips pinned.
  - Crouch 450 with ankle ±50 (short) and ±80 (reaches).
  - The head drag with neck and head on their limits.
- `rev_5_long_session_and_keys.png`: the session after 10 / 20 / 30 drags with feet pins, and frame 10 between keys against the slerp in-between.

**The tester's five pictures** (`variety\arp\pictures\`, all looked at):
- They match the tester's captions.
- Not captioned: in `arp_2` T07 and `arp_4` "crouch limit", the free left arm points up about 45 deg above the shoulder while the right hand reaches the floor. That is rigid carry.
- In `arp_2` T11, the chest drag tips the whole body from the ankles with a straight waist. That is finding 1, not the joint count.
- Nothing looked twisted or folded in their sheets.

## Not tested

**Window and timing:**
- A real window: everything is headless. Viewport drawing cost and real event timing were not measured.
- Timing on an idle machine. Other jobs were running throughout.

**Not re-run here:**
- The tester's tasks T01-T17. I used their `tasks2` numbers.
- Carry modes `hang` / `room`.
- Pin fade, and toggles during a drag.
- Release while moving.

**Kit fixes:**
- A real fix of the share rule in the solver. I only measured map variants, and did not patch the kit.
- The snap-at-release inside the window: only the kit call was proven, headless.

**Other gaps:**
- Keyed animation made in "keep" (IK) mode.
- Fingers, IK stretch on, other ARP characters (heavy, tail, realistic bodies).
- The ±80 ankle map on the tester's full task set.
- Rigify was used only for the chest check (`chestdbg*.py`), nothing else.
