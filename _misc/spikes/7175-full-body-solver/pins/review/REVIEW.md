# Review of "Pins and locks anywhere on the body" (plain biped)

8 December 2026. Independent review. Every number below comes from my own scripts in `review\scripts\`. I did not reuse the tester's test code. I imported the frozen kit (`wp_d_puppet\v4_1\code\`, hashes checked against `FREEZE.txt` before and after: all OK) and, separately, the tester's solver copy (`wp_g_pins\code\solve_gen_x.py`). My own solver changes are in a third copy (`review\code\solve_rv.py`, 19 changed lines, `out\solve_rv_changes.diff`, every change marked `REVIEW-COPY`).

Subject: plain biped A (`wp_f_plainchain\blends\A.blend`, 25 bones, 30 puppet joints, height 1.854 m). Map built by my own script from the bones. Two forms: "limits on" (the tester's guessed limits, kept as data so the claims can be checked; hinges at elbows and knees) and "limits off" (every joint a free ball joint).

Units: mm of movement in the world from the start of the drag, degrees of turn. "Miss" = distance from the dragged point to its target at release. "Other hand" = the hand that is not dragged.

## 1. Overview

The tester's measurements reproduce exactly: with the kit defaults, hips pinned and the hand pulled 300 up and 300 forward, the head moves 224 mm, the chest 112 mm, the other hand 143 mm, miss 1.5 mm (same numbers on the rig after write-back). Pins on any joint hold, but to 0 to 3 mm, not 0 to 1.3 mm. The stiffness table is ignored by the default form, exactly as the tester says (line 297 of the solver). The trailing problem is worse than the report says: targets inside arm reach still swing the head 178 to 651 mm, and the joint limits hide part of it (head 332 mm becomes 704 mm with limits off). The tester's position-spring idea is the right family: only a term that holds free body parts in the room can give "the body gives like a puppet". But the tester's weights are wrong in shape, not only in size: at half, normal and double strength it refuses every hands-and-feet-pinned weight shift (8 of 8 targets over 10 mm) and misses 82 mm when nothing is pinned and the hips are pulled down. Springs weighted by body mass, soft (one thirtieth of the drag weight), with the dragged limb left free, keep the gains and pass the weight shift like the kit does. Joint-space alternatives (a stiffness table scaled by inertia, a weighted damped solve) do not work, for a structural reason: they cannot make a free part lag, and their weights assume the hips are the fixed end, which is wrong when a foot is pinned. A hierarchy-ordered solve (limb first, trunk only when the limb cannot reach) gives a perfect "only the arm moves" when the target is in reach, and the kit's flailing when it is not. The combination, hierarchy order plus mass springs, was the best on every scenario I ran, with one setting for both "nothing pinned" and "hands and feet pinned". Its visible side effect: free arms keep their place in the room when the body drops (arms seem to float). Locks: the tester's finding that most locks equal "nothing" is true for the kit, but it is a property of the kit (free parts are always carried rigidly), not of locks. In a solver where free parts trail, locks change most drags. Four switches cover the owner's examples: PIN location, PIN rotation, LOCK stop, LOCK rotation. Undo by restoring channels is exact (0.0 on 19 drags).

## 2. Artist level: what you would see

Pictures: `review\pictures\`. Every sheet: pale ghost = before, solid blue = after, green dot = where the drag started, orange star = target, black x = where the dragged point ended, orange arrow start to target. Round red-brown marker = PIN (dot = location, ring = rotation, ring with dot = both). Blue square = LOCK (filled = stop, open = rotation, open with dot = both); thick blue bones = what a lock freezes. Top row = front view (character's left on the right), bottom row = side view (character faces right). Captions under each column, in mm.

The seven columns of the comparison sheets (`CMP_*.png`):
- **kit default**: the kit as it ships.
- **tester X**: the tester's position springs.
- **inertia joint prior**: the kit's own stiffness table switched on, values computed from the mass hanging below each joint.
- **weighted DLS**: each joint's step damped by the mass hanging below it.
- **hierarchy order**: limbs and head first; clavicles and neck only if the target is still missed by 2 mm; then the spine; then hips and body position.
- **mass springs**: every body part is held softly where it was in the room, by its mass. The dragged limb is free.
- **hierarchy + mass springs**: both.

What you would see per approach:
- **Kit default**: the hand always arrives. The rest of the body swings around the hips, often more than the hand moved. Pull the hand up and forward with hips pinned: the trunk bends sideways and the head swings 224 mm (`CMP_S1.png`). Nothing pinned: the doll pivots on its hips and both legs fly back 709 mm (`CMP_S6.png`). Elbow pinned: the whole body folds over, head 1148 mm (`CMP_S4.png`). Even a target well in reach moves the head: hand 400 mm inward, head 651 mm.
- **Tester X**: the body stays calm. Arm-only sweeps look right (`CMP_S3.png`). But anything that must move the trunk is refused: hands and feet pinned, the hips will not go down (miss 34 mm on a 120 mm drag, `CMP_S5.png`); nothing pinned, the hand stops short (59 mm, `CMP_S6.png`).
- **Inertia joint prior / weighted DLS**: look like the kit with the trunk a bit stiffer. The head and the other arm still swing with the trunk (S1 head 206 / 260 mm). With a foot pinned, the whole body tips over the pinned foot when the other foot is lifted (S7 head 255 / 249 mm, `CMP_S7.png`).
- **Hierarchy order**: when the limb can reach, only the limb moves, nothing else (0 mm: `CMP_S3.png`, `CMP_S7.png`, `CMP_N5.png`). When it cannot, it becomes the kit default (S1 head 221, S6 feet 709, S4 head 918 mm).
- **Mass springs**: the body leans toward the pull and the head and free arm lag a little, like a loose doll. Hands and feet pinned: the hips go down and the knees and elbows bend, as in the kit (`CMP_S5.png`). Nothing pinned: the body leans 257 mm at the chest, the feet move 75 mm, the hand arrives (3 mm) (`CMP_S6.png`).
- **Hierarchy + mass springs**: the arm alone when it can reach; a gentle lean of the trunk when it cannot; the weight shift of the kit when hands and feet are pinned. Visible side effect: free arms stay where they were in the room when the body drops (hips pulled down 300 mm with nothing pinned: the hands move only 70 mm, so the arms rise relative to the body, `CMP_N10.png`; also `LOCK_E4_foot.png`, last two columns).

Spring strength (`SENS_S5.png`, `SENS_S6.png`, `SENS_N7.png`, `SENS_N1.png`): the tester's X at half, normal and double strength all refuse the weight shift; the mass springs at 0.3, 1 and 3 all accept it. Mass springs change smoothly with strength: stronger = calmer body, more miss.

Locks and pins (`LOCK_E*.png`):
- Hold the wrist's angle while dragging the arm (`LOCK_E1_wrist.png`): with nothing set, the hand already stays straight on the forearm in both solvers. PIN rotation keeps the hand pointing the same way in the room (the wrist bends 15 to 28 deg to allow it). LOCK rotation on the wrist changes nothing here.
- Lock the neck and sweep the body (`LOCK_E2_neck.png`): in the kit the head already rides rigidly on the chest; the lock changes nothing. In the recommended solver the head lags (neck bends 16 deg) unless you lock it; with the lock it rides along.
- Lock a shoulder so only the arm works (`LOCK_E3_shoulder.png`, `LOCK_E3_shoulder_inreach.png`): in the kit you need LOCK stop at the shoulder even for targets in reach (without it the head swings 317 mm). In the recommended solver, in-reach targets already move only the arm; LOCK stop is needed only to stop the body helping when the target is out of reach (then the hand stops 135 mm short and the body stays at 0 mm).
- Pin a foot by location so it can roll (`LOCK_E4_foot.png`): a location pin on the ankle point lets the foot pivot about the ankle, and the toes sink below the floor (33 deg; the ball of the foot moves 92 mm, down into the floor). A location pin on the ball of the foot gives the roll an animator means: the heel lifts 43 deg.
- Drag the locked part itself (`LOCK_E5_headtop.png`): pulling the top of the head with the neck locked keeps the neck straight and moves the body instead.

**Recommendation: prototype "hierarchy order + mass springs"** (in `review\code\solve_rv.py` plus the stage wrapper `Staged` in `review\scripts\rv_core.py`; name `HFx1`). One setting (spring strength 1 = one thirtieth of the drag weight, by body mass). Before shipping it, fix the floating free arms (they need something like a gentle hang toward the pose they had relative to the body; not tested), and add a floor for location pins on the feet.

## 3. Details

### 3.1 How it was run
- `scripts\bfa_export.py` (Bforartists 5.4 Alpha build of the hash in `CONTEXT.md`, `-b --factory-startup`, own `BLENDER_USER_RESOURCES` and `TEMP` in `review\tmp`): builds my map (`out\maps\A_lim.json`, `A_nolim.json`), constructs the kit's `Rig`, captures the skeleton spec the kit builds, writes it with the rest mesh and skin weights (`out\spec_*.json`, `out\mesh_A.npz`).
- Solver studies run in plain Python 3.11 with numpy (single thread). They import the kit's `skel_gen.py`, `solve_gen.py`, and the tester's copy, read only.
- `scripts\bfa_rig.py` (Bforartists, headless): 19 drags through the kit's own `DragSession`, write-back and fit, measured on the rig. Rig joints against solver joints: at most 0.002 mm. My skinning (used for every picture) against the evaluated Bforartists mesh: at most 0.002 mm. So the solver-level numbers and pictures are what the rig shows. `out\rig_checks.json`, `logs\rig.log`.
- Drag: 40 mouse moves on a smooth path (ease in, ease out), start = rest pose (S8 and the rig sequence: the pose left by the previous drag). Kit settings as `puppet.DEFAULTS` and `press_e`; drag clamp 0.10 times the kit's size formula (1.014 m). The tester used its own size (1.32 m); this only matters when the miss is above 100 mm (S3 "Bh": my worst miss 416 mm, tester 286 mm).
- Scenarios: S1 to S8 re-coded from the report text (same pins, same targets; my S1 to S7 numbers match the tester's to the mm, see 3.3). New: N1 to N10 (`scripts\rv_scen.py`), E1 to E5 for locks (`scripts\rv_locks.py`), own targets for claims 1 to 3 (`scripts\rv_claims.py`).
- Solve time (plain Python, four runs in parallel on the machine, mean of scenario means / worst single move): kit 9 / 27 ms, tester X 14 / 25 ms, mass springs 13 / 37 ms, hierarchy + mass springs 25 / 100 ms (up to four solves per move).

### 3.2 Verdict per claim

| # | Claim | Verdict | Tester | Mine |
|---|---|---|---|---|
| 1 | pins any joint, several at once, 0.0 to 1.3 mm | holds with limits | 0.0 to 1.3 mm (3.2 mm on S2 in its own table) | 0.00 to 1.98 mm on 9 own cases (knee, both knees, wrist, neck, chest, ankles only, 5 parts at once, elbows+knees, out of reach); S2 2.72 mm; on the rig after release 0.00 to 1.76 mm |
| 2 | kit defaults trail too much (S1: head 224, chest 112) | holds, understated | head 224, chest 112, other hand 143, miss 1.5 | identical (solver and rig). Own targets, hips pinned: hand forward 300 + in 150 (in reach): head 178, other hand 290; hand in 400: head 651, other hand 765. Limits off: S1 T1 head 235, T2 head 704 (limits on: 332) |
| 3 | stiffness table ignored in the default form; switched on, only mu*k matters and it buys less trailing with miss | holds | table 3000 or 300000, stiff off: same to the last digit; miss 1.5 -> 70 / 83 / 110 | 0.000000 mm difference with the table at x1 and x100, stiff off; table/10 with mu x10 gives identical numbers; Bs/B/Bh miss 69.9 / 83.0 / 111.2, head 73 / 31 / 3 |
| 4 | position spring X is the better trade; fails with hands and feet pinned; body barely moves with nothing pinned; tuned after two sweeps | holds with limits (the idea yes, the weights no) | S1 T1 miss 21, head 27; S3 head 13, miss 1.7; S5 8 of 8 over 10 mm | identical. Half / double: S5 8 of 8 at all three; S6 T1 miss 10 / 18 / 29 mm. New targets: N1 miss 20, N6 23, N7 27, N8 31, N9 38, N10 82 mm. Mass-weighted springs pass S5 (3 of 8, as the kit) |
| 5 | locks not in the kit; a lock usually changes nothing; it matters when the locked part is dragged or when it cuts off the body | holds for the kit only | head-top pull: head turn 36 deg -> 0; shoulder lock: body 0 mm; shoulder pin: head 324, other hand 422 | head top pull (E5): neck lock changes the pose by 130 mm; shoulder LOCK stop: body 0 mm; shoulder PIN, out of reach: head 189, other hand 350. In a trailing solver locks change 5 of 6 lock cases by 7 to 126 mm |
| 6 | six kinds give three behaviours; LOCK rotation (world) = PIN rotation; other locks = nothing in V1 to V3 | holds for the kit, but partly by construction | 0.00 to 0.06 mm | kit: LOCK rotation / stop / both = nothing (0.00 mm) on E1, E2, E2b, E4. LOCK rotation (world) = PIN rotation 0.00 mm everywhere because both are the same code (the kit's hold_orientation at weight 3000) |
| 7 | restoring the stored channel values gives the pose back exactly | holds | 532 drags, 0.0 | 19 drags on the rig (15 from rest, 4 in a sequence from posed starts, kit and recommended solver): joints 0.0, mesh 0.0, channels 0.0 |

### 3.3 Claim 3 in detail: why the table is ignored, and what else interacts
- Code (`solver\solve_gen.py`): `_p()` sets `stiff=False` for every preset built from it, `press_e` included (line 34, 59). `Rig.make_solver` (puppet.py line 277 to 287) reads the map's `solver.stiffness` into `stiffness=` but never passes `stiff`. In the solver the table is stored (`k_all`, `kcol`, lines 91 to 114), but the step uses `kvec = self.kcol if self.use_stiff else np.ones(...)` (line 297) and the cost uses `kk = self.k_all if self.use_stiff else np.ones(S.N)` (line 179). So the Rigify map's table (hips 20, spine 8, neck and clavicles 3) is read and never used. Only the presets `press_c`, `press_bc`, `press_abc` switch it on.
- mu and k appear only as the product `mu * k` (lines 186, 447). Measured: identical rows (`out\claims_lim.json`, key `claim3`).
- More than the table: in the default form the whole posture prior hardly matters. With mu = 0 (no prior at all) S1 T1 gives head 228 instead of 224 mm. The step damping (`lam_min` 0.01, identity) is larger than mu (0.003). The trailing comes from the least-squares step itself: it gives each joint motion in proportion to its lever arm, so the spine and hips, with the longest lever arms, take the largest share.
- Return magnet (`HomeMemory`, the "remembered pose" of version 3): off by default in the operator (`drag_op.py`, `magnet = False`). When on, it blends the solved pose with a stored pose when a drag comes back near a visited place; it never reads the table. The remembered pose (`memory=True`) only sets the press pose; the prior then pulls toward that pose. No interaction with the table.
- Other settings on S1 T1 (head mm): `start="press"` 215 (miss 0.8); `max_iter` 100: 228; `root_w` 0: 224 (hips pinned anyway); `hold_dragged` off: 224 (the drag is on a tip, so it does nothing here).

### 3.4 Comparison of approaches (limits on)

Per scenario: worst miss (mm) / targets over 10 mm / worst movement of the body parts that are neither dragged nor pinned (mm). Files: `out\cmp_lim_<approach>.json`, `.npz`; full tables `logs\summary_lim.txt`, `out\summary_lim.json`.

| approach | S1 hips pin | S2 hips+head | S3 shoulders, sweep | S4 elbow pin | S5 hands+feet | S6 nothing | S7 one foot | S8 sequence |
|---|---|---|---|---|---|---|---|---|
| kit default | 139/1/332 | 239/2/94 | 1/0/238 | 14/1/1175 | 96/3/123 | 4/0/709 | 1/0/392 | 10/1/1270 |
| tester B (rot. tiers) | 250/2/47 | 257/2/26 | 30/7/201 | 44/5/270 | 97/8/70 | 24/2/258 | 51/2/143 | 37/5/163 |
| tester X | 136/2/159 | 240/2/33 | 2/0/13 | 32/1/143 | 96/8/86 | 59/2/217 | 3/0/5 | 83/2/105 |
| X half | 138/2/163 | 240/2/34 | 1/0/32 | 20/1/181 | 96/8/134 | 36/2/241 | 2/0/4 | 80/3/151 |
| X double | 139/2/146 | 240/2/32 | 3/0/3 | 50/1/126 | 96/8/68 | 90/2/184 | 21/1/35 | 28/3/69 |
| inertia joint prior (c=3) | 137/2/333 | 239/2/74 | 6/0/130 | 15/4/424 | 96/8/127 | 14/1/412 | 28/2/255 | 11/2/481 |
| weighted DLS | 156/1/384 | 253/2/80 | 0/0/115 | 6/0/453 | 96/3/144 | 0/0/467 | 0/0/249 | 0/0/386 |
| hierarchy order | 139/1/332 | 240/2/96 | 1/0/0 | 14/1/918 | 96/3/123 | 4/0/709 | 1/0/0 | 8/0/1190 |
| mass springs 0.3 | 139/1/185 | 239/2/35 | 1/0/112 | 8/0/225 | 96/3/118 | 1/0/262 | 1/0/70 | 8/0/201 |
| mass springs 1 | 138/1/161 | 239/2/34 | 1/0/33 | 8/0/197 | 96/3/115 | 3/0/257 | 1/0/31 | 9/0/97 |
| mass springs 3 | 137/1/161 | 239/2/34 | 1/0/24 | 8/0/177 | 96/4/110 | 10/0/251 | 1/0/15 | 10/2/96 |
| **hierarchy + mass springs 1** | 138/1/161 | 239/2/34 | 1/0/0 | 8/0/193 | 96/3/115 | 3/0/257 | 1/0/0 | 9/0/96 |

Notes on the table: S1 T2 and S2 are out of reach with the hips pinned for every approach (miss about 136 to 139 mm and 237 to 240 mm). S5 has three targets no approach can make with the anchors fixed (miss 47, 70, 96 mm in the kit). "Worst movement" includes motion that is wanted (in S5 the head must follow the hips). The first-target numbers that matter most:
- S1 T1 (hand up 300 + forward 300, hips pinned): kit miss 1.5, head 224; X 20.8 / 27; inertia prior 23.9 / 206; weighted DLS 1.6 / 260; hierarchy 1.5 / 221; mass springs 3.2 / 50; hierarchy + mass springs 3.2 / 49.
- S6 T1 (same pull, nothing pinned): kit miss 0.2, head 191, feet 222; X 17.8 / 14 / 17; mass springs 1.1 / 10 / 25; hierarchy + mass springs 1.4 / 11 / 23.
- S7 (one foot pinned, other foot up 250 + forward 400): kit head 392; inertia prior 255 (miss 28); X 2 (miss 3.4); hierarchy + mass springs 0 (miss 0.7).

New scenarios N1 to N10 (worst miss / worst movement of free parts), `logs\summary_lim.txt`:

| approach | N1 feet, reach low | N2 feet, overhead | N3 feet+L hand | N4 hips, head top | N5 nothing, kick | N6 feet, chest back | N7 feet+R hand, hips back | N8 head, hips fwd | N9 feet, hand to knee | N10 nothing, hips down |
|---|---|---|---|---|---|---|---|---|---|---|
| kit default | 0/665 | 0/376 | 0/366 | 30/77 | 1/618 | 4/143 | 9/238 | 15/147 | 2/931 | 0/300 |
| tester X | 20/265 | 1/15 | 1/2 | 33/32 | 3/16 | 23/75 | 27/38 | 31/31 | 38/342 | 82/220 |
| inertia joint prior | 8/561 | 1/179 | 1/10 | 32/56 | 21/260 | 26/126 | 10/185 | 17/143 | 30/804 | 0/300 |
| weighted DLS | 0/604 | 0/218 | 0/50 | 30/78 | 0/290 | 0/144 | 9/190 | 15/147 | 0/765 | 0/300 |
| hierarchy order | 2/685 | 1/0 | 1/0 | 30/77 | 1/0 | 4/143 | 9/238 | 15/147 | 0/927 | 0/300 |
| mass springs 1 | 2/191 | 0/38 | 0/37 | 30/59 | 1/50 | 3/95 | 10/65 | 15/74 | 6/308 | 8/294 |
| **hierarchy + mass springs 1** | 2/196 | 1/0 | 1/0 | 30/59 | 1/0 | 2/95 | 10/65 | 15/74 | 5/332 | 8/294 |

(N4, N7, N8: about 10 to 30 mm of the target is out of reach for every approach. N10: the whole body must move 300 mm; 294 means the free hands lag.)

Which looks most natural per scenario (my reading of the pictures and numbers):
- S1, S2: mass springs and hierarchy + mass springs (trunk leans, head lags 49 mm, hand within 3 mm). X is calmer but misses 21 mm.
- S3, S7, N2, N3, N5: hierarchy order and hierarchy + mass springs (only the limb moves, 0 mm elsewhere).
- S4: hierarchy + mass springs, mass springs and X (body still); kit and hierarchy order fold the body over.
- S5: kit, weighted DLS, hierarchy, mass springs (all equal within 5 mm); X, inertia prior and B refuse.
- S6: mass springs and hierarchy + mass springs (lean toward the pull, feet 75 mm). The kit's swing of the legs (709 mm) is the "big sweep", but not a natural one.
- S8: hierarchy + mass springs and mass springs (worst head 77 / 84 mm against the kit's 706).
- N10: kit and joint-space approaches (rigid slide); the spring approaches leave the hands behind (arms float).

Why the joint-space approaches fail (structure, not tuning): (a) a part with no task has a zero column in the drag's Jacobian, so a joint-space solve can only carry it rigidly; it can never lag. To keep the head still, it must refuse to move the trunk, so the hand misses (B, inertia prior). (b) Weights from "mass below the joint" assume the hips are the fixed end. With a foot pinned the pinned leg's joints carry the whole body but are cheap, so the body tips over the pinned foot (S7: inertia prior head 255, weighted DLS 249). World-space springs do not have either problem.

Why X fails S5 and N10 at every strength: its weights sit on the trunk (3 per trunk joint, about 15 in total against a drag weight of 30). Dragging the hips or chest has to move the trunk; the trunk springs pull back. Mass weights put about 0.15 of a total of 1 on the trunk joints, so they barely resist.

One setting for "nothing pinned" and "hands and feet pinned": yes, for the mass-spring forms with strength 1 (S5: 3 of 8 over 10 mm, the same three as the kit; S6: miss 3.4 mm, lean 257 mm; N5: kick with the body still; N10: miss 8 mm). The behaviour changes with the pins by itself, because the springs measure movement in the room. Not for X (S5 fails at all three strengths, S6 misses 10 to 90 mm) and not for the joint-space forms. Caveat: with nothing pinned, the mass springs give a smaller "sweep" than the kit (S6 T2 chest 257 against 319 mm, feet 75 against 709 mm). If the owner wants the whole doll to swing on its hips, that is a different behaviour and needs its own setting.

Sensitivity of the mass springs (0.3 / 1 / 3): S3 free-part movement 112 / 33 / 24 mm; S6 worst miss 1 / 3 / 10 mm; S5 targets over 10 mm 3 / 3 / 4; N10 miss 2.5 / 8 / 21 mm. No sharp edge; 1 sits in the middle. I chose 1 after seeing 0.3, 1, 3 on these scenarios, so it is also a choice made after looking.

Two variants that did not help: springs on the free limbs at 0.2 of their mass (`HFy1`): the arms still float (N10 hands 44 mm of 296). No springs on free limbs (`HFz1`): no floating (N10 rigid), but the free arm swings with the trunk again (S8 other hand 858, N1 567 mm). The floating arms need another fix (not tested).

### 3.5 Limits on against limits off
`logs\summary_nolim.txt`, `out\summary_nolim.json`, `out\claims_nolim.json`.
- Kit default: limits hide trailing. S1 worst head 332 -> 704 mm, other hand 304 -> 688 mm; S1 T2 miss 139 -> 41 mm (the spine limits stopped the reach). S4 head 1148 -> 1011; S6 feet 709 -> 578; S3 head 238 -> 62. The tester's "head 224 to 332" is a lower bound.
- Tester X: S4 miss 32 -> 1.4 mm and free-part movement 143 -> 5 mm (its S4 trouble came from the elbow hinge range); S1 T1 head 27 -> 59 mm; S5 still 8 of 8 over 10 mm.
- Inertia prior: S7 head 255 -> 52 mm, S4 424 -> 76 mm (it leaned on limits).
- Hierarchy + mass springs: S1 worst head 104 -> 284 mm (T2 becomes reachable and the trunk goes further), S4 head 89 -> 16 mm, S8 head 77 -> 43 mm; S3, S5, S6, S7 and N1 to N10 within 30 mm of the limits-on numbers, except N9 (free-part movement 332 -> 243 mm).
- The ranking of the approaches does not change with limits off.
- Locks with limits off (`out\locks_nolim.json`, `logs\locks_nolim.log`): the same pattern. Kit: LOCK rotation, stop and stop+rotation equal "nothing" (0 mm) on E1, E2, E2b, E4; the recommended solver changes E2 by the same 12 to 126 mm. Two differences: in E1, PIN rotation also equals "nothing" with limits off, because the elbow is then a ball joint and the kit's rule "the dragged ball joint keeps its world orientation" already holds the forearm and the hand; in E4 with the pin on the ball of the foot, the heel lifts 49 deg and the miss drops from 31 to 1 mm (the ankle limit had stopped the roll).

### 3.6 Locks and pin kinds
`scripts\rv_locks.py`, `out\locks_lim.json` (with a `diffs` table: largest joint difference of each kind against "nothing" and against PIN rotation), `logs\locks_lim.log`.

My definitions: PIN location (point held in the room), PIN rotation (world orientation held, the kit's hold at weight 3000, position free), LOCK rotation (the joint's own rotation not solved), LOCK stop (every joint on the far side of the joint, seen from the drag, is frozen, body position included), LOCK stop+rotation (both), and the tester's LOCK rotation "world reading".

Largest joint difference against "nothing" (mm), kit / recommended:

| case | LOCK rotation | LOCK stop | LOCK stop+rot | PIN rotation |
|---|---|---|---|---|
| E1 wrist, elbow dragged | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 57 / 65 |
| E2 neck, feet pinned, chest or hips dragged | 0.00 / 60 | 0.00 / 12 | 0.00 / 126 | 0.00 / 60 |
| E2b neck, nothing pinned, hand pulled | 0.00 / 28 | 0.00 / 7 | 0.00 / 55 | 196 / 37 |
| E3 shoulder, hand pulled | 67 / 17 | 306 / 140 | 358 / 355 | 676 / 232 |
| E4 ankle, hips dragged | 0.00 / 43 | 0.00 / 2 | 0.00 / 46 | 0.00 / 47 |
| E5 neck, head top dragged | 130 / 14 | 73 / 69 | 79 / 76 | 93 / 36 |

- The tester's finding reproduces in the kit: a lock on a part with no task equals "nothing" to 0.00 mm. The reason is in the kit's cost, not in locks: no term pulls on a free part, so the kit always carries it rigidly. In a solver where free parts lag, the same locks change the pose by 7 to 126 mm.
- LOCK rotation "world reading" equals PIN rotation to 0.00 mm in every case. It is the same code in the tester's run and in mine. This is a naming fact; one of the two names should go.
- In the recommended solver the dragged limb is carried rigidly by design (no springs on it), so a lock on the wrist while dragging the elbow still changes nothing (E1). PIN rotation is what makes the hand keep its direction in the room.
- Animator cases and the kind each needs (`LOCK_E*.png`):
  - hold the wrist's angle while dragging the arm: PIN rotation on the hand (direction in the room). Keeping the wrist straight needs nothing (default).
  - lock the neck and sweep the body: LOCK rotation on neck and head (stop+rotation at the neck). Needed only in a solver where the head lags.
  - lock a shoulder so only the arm works: LOCK stop at the shoulder joint. Kit: needed for every target. Recommended solver: needed only for targets out of reach.
  - pin a foot by location so it can roll: PIN location on the ball of the foot (toe base joint): heel lifts 43 deg (hips down 150 mm; miss 31 mm with limits on, because the joint limits of the foot stop the roll; with limits off 49 deg and 1 mm). On the ankle point the foot pivots and the ball of the foot moves 36 to 92 mm, down into the floor.
- **Smallest set**: four switches per joint. PIN location, PIN rotation (both on = the kit's pin with orientation), LOCK stop, LOCK rotation (both on = the joint and everything past it rigid). That gives the six named kinds as combinations, and drops "LOCK rotation, world reading" (= PIN rotation).

### 3.7 The tester's picture sheets
- They show what the captions say where I checked (SHEET_S1, S3, K4, V1, V3): the sideways bend of the trunk in S1 D, the body turning around the shoulder pins in S3 D, the arm-only sweep in S3 X, the body swing with a shoulder pin in K4.
- One caption is wrong: V3 and the report say "PIN location: the foot rolls 26 to 33 deg (onto its toe)". The picture shows the toes pointing down through the floor line: the foot pivots about the pinned ankle point. My E4 gives the same 33 deg, toes 92 mm down.
- Readability: the V and K sheets use small panels (about 190 to 430 px) with 40 to 60 % white space; V3 shows legs only; labels clip ("LOCK rot (loca"); the caption text is about 8 px. S sheets show one target of up to 8; the S3 "sweep" is not visible as a sweep. Front views hide the forward part of each pull (side views carry it). File sizes 62 to 147 KB: fine.
- My sheets: 22 files, 1600 px wide, 102 to 192 KB (`out\picture_sizes_*.json`).

### 3.8 Wrong or too-strong statements, with corrected wording
1. "holds a pin to 0.0 to 1.3 mm" -> "Pins hold to 0 to 3 mm. They are soft (weight 100 times the drag): a pin slips about 1 mm when the drag pulls 100 mm beyond reach; the drag clamp caps it near 1 to 3 mm."
2. "With the kit's own defaults the un-pinned rest of the body trails a lot" -> "With the kit defaults the body swings around the hips, often more than the hand moves, also for targets in reach (head 651 mm for a hand moved 400 mm inward). Joint limits hide part of it (head 332 mm becomes 704 mm with limits off)."
3. "The per-joint stiffness numbers of the map do nothing" -> correct, and stronger: "in the default form the whole posture prior hardly matters (mu = 0 changes the head from 224 to 228 mm); the step of the solve itself decides how the motion is shared."
4. "A soft position spring per joint ... the better trade" -> "World position springs are the right idea; the tester's weights are not. Trunk-heavy weights refuse every trunk drag at half, normal and double strength. Mass-weighted springs with the dragged limb free keep the gains and pass the hands-and-feet-pinned weight shift."
5. "In most drags a lock changed nothing" -> "In the kit a lock changes nothing on a part that has no task, because the kit carries such parts rigidly. In a solver where free parts lag, locks change most drags."
6. "LOCK rotation in the world reading is the same behaviour as PIN rotation (0.06 mm apart)" -> "Both names were implemented with the same code (a world orientation hold); they are one kind."
7. "PIN location: the foot ... rolls 26 to 33 deg (onto its toe)" -> "pivots about the ankle point; the toes sink below the floor. A roll onto the toe needs the pin on the ball of the foot."
8. Table 3.4 "S3 Bh worst 285.7 mm": depends on the drag clamp; with the kit's own size formula it is 416 mm.

### 3.9 Not tested
- A real Ctrl+Z, keys, pins or locks stored on the rig or over time.
- The Rigify light biped or any rig with controls; any other character.
- Floor contact and gravity (the floating arms and sinking toes need them); a fix for the floating free arms.
- Per-joint user overrides of the spring strength (only one global strength was tested).
- Interactive feel and frame time in Bforartists (times above are plain Python, four runs in parallel).
- Mid-bone pins (claim S9 of the report) and knee hinge pins beyond the one knee case.
- Whether an animator prefers the recommended look: not asked.

### 3.10 Files
- `REVIEW.md` (this file).
- `scripts\`: `run_bfa.sh`, `bfa_export.py`, `rv_map.py`, `bfa_rig.py` (Bforartists); `rv_core.py`, `rv_scen.py`, `rv_compare.py`, `rv_claims.py`, `rv_locks.py`, `rv_summary.py`, `rv_draw.py`, `rv_sheets.py`, `rv_locksheets.py`, `smoke.py` (plain Python).
- `code\solve_rv.py`: my copy of the kit solver; `out\solve_rv_changes.diff`.
- `out\`: `maps\`, `spec_*.json`, `mesh_A.npz`, `cmp_<lim|nolim>_<approach>.json/.npz`, `summary_*.json`, `claims_*.json`, `rig_checks.json`, `locks_*.json/.npz`, `picture_sizes_*.json`.
- `logs\`: `summary_lim.txt`, `summary_nolim.txt`, `claims_*.log`, `locks_*.log`, `rig.log`, `export.log`.
- `pictures\`: `CMP_S1` to `CMP_S8`, `CMP_N1`, `CMP_N5`, `CMP_N9`, `CMP_N10`, `SENS_S5`, `SENS_S6`, `SENS_N1`, `SENS_N7`, `LOCK_E1_wrist`, `LOCK_E2_neck`, `LOCK_E3_shoulder`, `LOCK_E3_shoulder_inreach`, `LOCK_E4_foot`, `LOCK_E5_headtop` (all `.png`).
- `tmp\`: user-resource folders made by Bforartists.
