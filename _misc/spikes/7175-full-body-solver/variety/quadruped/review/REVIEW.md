# Quadruped (dog) review

Reviewer's own scripts in `review/scripts/`, results in `review/out/`, pictures in `review/pictures/`, patched kit copy in `review/code_carrier/` (changed lines marked `VAR`). Everything ran headless (`bforartists.exe -b --factory-startup -t 1`, own user-resources folder per run, `scripts/run.sh`). No window, no add-on, no network, no git, no original touched. Some of my short probe runs overlapped the later batteries, and other jobs may have been using the machine, so the timing numbers are indicative only. The 13-task runs of the three maps ran one at a time.

## Verdict

- **Plain dog, hand-corrected map: hand over, with warnings (tester confirmed).** My rerun reproduced the tester's numbers. But the tester's explanation of the bow miss is wrong. The bow target is reachable: a stiffness-free solve reaches it exactly, and that pose was written to the rig and read back. The 106 mm the drag leaves is caused by the map's guessed leg limits, not by reach. Rear-up really is out of reach, by 189 mm.
- **Plain dog, reviewer's automatic map (auto2, zero hand lines): hand over as the default instead of the hand map.** Its structure is identical to the hand map's. On the same 13 tasks it does as well or better:

  | measure (13 tasks) | auto2 | hand map | old auto |
  |---|---|---|---|
  | pops (in reach) | 17 (12) | 41 (29) | 100 (38) |
  | hock / stifle flips | 0 | 0 | 350 |
  | worst pin slip | 0.94 mm | 1.75 mm | 1.04 mm |
  | step median | 9.9 ms | 9.5 ms | 20.0 ms |
  | carpus bent backwards | 0 frames | 982 frames | – |

  Caveats: its default limit values were tuned during this review, on Q12 and on the plain biped, so those results are not blind. On the plain biped the same rules still leave three sideways cases short (F6).
- **Rigify dog: no (tester confirmed).** The cause is proven: muting the one 0.5 Copy Transforms on `MCH-pivot` removes the drift (F3). The map format cannot express this coupling.

**Must fix before a hands-on try (plain dog):**
1. When the rig's pose cannot be read into the map (for example an elbow turned by hand past straight or sideways), the tool must say so at press, or read it differently. Today it slips pins by more than 100 mm for the rest of the session, without a word (F2).
2. Hinge end stops: the stifle and hock straighten fully, so a rear-up stands on stilts (F7).
3. Ship the auto2 rules as the plain auto map. Today's automatic map is unusable on this dog (F1).

## Findings, most severe first

### F1. Q1: the automatic map. A better default gets the hand map's quality with zero hand lines (tester's "automatic map not usable" confirmed for the old map)

`scripts/auto_map2.py` (the original `plain.py` / `plain5.py` is untouched) decides everything from the deform bones and the mesh. `scripts/make_auto2.py` runs it, loads the map in the frozen kit and prints what the solver derives. Rules and results:

| rule | how | dog | plain biped A | tubes C1-C4 |
|---|---|---|---|---|
| twist halves | a child whose rest bend is under 0.2 deg, same length within 10 %, connected, the only child, and the joints before and after bent at least 3 deg (a lone straight joint between two bends) | 12 merged, 56 → 36 joints = hand map | 0 merged. Spine1 (0.33 deg between 0.8 and 1.1 deg) was wrongly merged by my first version with 0.5 / 0.5 deg thresholds | 0 (runs of straight joints are never merged) |
| shared vertex weights (asked) | measured (`out/skel_*.json`) | **does not separate** twist pairs (overlap 0.06-0.64) from spine joints (0.14-0.35) or the elbow (0.39) | – | – |
| spine path | from the root, follow the **midline** child (x = 0 plane) with the biggest subtree. The old "biggest subtree" rule ran down the left front leg (5 segments beat the 3 neck segments) | spine.004 … spine.011 | Hips … HeadTop_End | no midline child: old rule |
| chest | the path joint (not the root) where the most limbs branch, at least 2; ties go to the head end | spine.008 (hand: chest); the old map took spine.005, where the hind legs branch | Spine2 (same as before) | none, so no stages are written (kit default, as before) |
| marker bones | single leaf bones off the trunk path fold into their parent | pelvis.L/R → spine.005, breast.L/R → spine.008 (= hand mesh_follow) | none | – |
| head | last path segment that has skin weights | spine.011 | Head (HeadTop_End has no weights) | – |
| stages | g4 = root, g3 = path up to the chest, g2 = neck + girdle (first joint of a chest limb with 4+ segments) | **identical to the hand map** | identical to the old map | unchanged |
| limb class | paired (mirror chain) = limb, unpaired midline chain = tail | 4 legs + tail | 4 limbs | – |
| hinges | a limb joint between limb root and foot with a rest bend of at least 3 deg becomes a `chain_normal` hinge, 0-150 deg in the rest-bend direction. Below 3 deg: 3 axes, ±150 deg about the joint's x axis, ±20 deg otherwise (direction unknown) | elbow 17 deg, carpus 4.6 deg, stifle 66 deg, hock 48 deg (hand: same, but the carpus is a ±34 deg box) | elbow 6.3, knee 5.5, toe 22.6 deg (all bend the right way, checked) | – |
| foot | in a limb whose tip touches the ground plane (z = 0 band, 3 % of size, only if the lowest vertex is there): the joints within 6 % of the size above the ground are the foot. Its first joint keeps 3 axes; the pin part is the whole foot + tip, pinned by default | 4 paws pinned by default (= hand) | Foot keeps 3 axes. As a hinge (v1) it locked sideways hips: T03 6 → 99 mm short | not on the ground, so no default pins |
| limits by class (final v3) | root free, spine ±20, neck/head (35, 45, 35), girdle ±30, limb root (110, 60, 60), foot / end (80, 45, 45), tail (50, 57, 50) deg | | | none (no classes without a chest) |
| size | longest dimension of the joint box. K = 1 unless that is outside 0.25-10 m; scale_m = 0.7 x longest | 1.34 m, K = 1, scale 0.94 (hand 0.86) | K = 1 | K = 1, only scale_m changes |

Honest caveat: the class numbers started as copies of the tester's guesses (spine 20, neck 35/45, tail 50/57, girdle 23). They changed during the review:
- v1 → v2: limb root 75 → 110 deg, after Q12 missed 68 / 168 mm.
- v2 → v3: foot rule, then foot box 45 → 80 deg and limb root (110, 60, 60), after the biped checks.

Only v1 was blind on the 13 dog tasks: 31 pops (16 in reach), 0 flips, slip 0.94 mm, only Q12 failed.

The 13 tester tasks, routes A and B, window call pattern (`scripts/qvw_r.py`, the tester's harness; its generic part is identical to `rvw.py` by diff). Run solo, `scripts/cmpq.py`:

| | hand map | auto2 v2 | **auto2 final (v3)** | old auto |
|---|---|---|---|---|
| pops (in reach) | 41 (29) | 44 (18) | **17 (12)** | 100 (38) |
| flipped stifle / hock frames | 0 | 0 | **0** | 350 |
| pin slip max | 1.75 mm | 0.94 | **0.94** | 1.04 |
| carpus bent the wrong way, frames | 982 | 0 | **0** | 0 |
| step median | 9.5 ms | 9.7 | 9.9 | 20.0 |
| misses at release, route A (mm) | Q01 4/66/5, Q12 2/1 | Q01 4/1/2, Q12 11/2 (27 pops) | Q01 4/1/2, Q12 3/3 (0 pops) | Q01 3/1/2, Q12 2/1 (239 flip frames) |

All other misses are within a few mm of each other. Picture: `pictures/q1_three_maps.png`.

The hand corrections that the rules now make automatically:
- twist merge;
- role names (chest/hips) and trunk stages;
- marker folding;
- paw pin parts and default pins;
- hinges for stifle, hock and elbow, with direction from the rest bend;
- box limits by class.

Not automatic, and still guesses:
- the limit numbers;
- the bend direction of a joint that is straight at rest;
- forward = −Y.

Size needed no change: K = 1 is already what the old auto map does. The kit's default rule would give K = 2.06, which made the bow worse (135 mm vs 106 mm, F4).

### F2. A start pose made by hand that the map's hinges cannot represent is read wrong and never repaired (new; affects the hand map and auto2 alike)

`scripts/start_pose.py`, `out/start_pose_*.json`. Turning one FK control by hand before using the tool:

| hand turn | effect on the read pose |
|---|---|
| neck, head, tail, hips | read exactly (0.00 mm) |
| elbow −35 deg about its x axis (past straight, outside the 0-150 hinge) | clamped read is **110 mm** from the rig (paw tip) |
| elbow +20 deg about z (sideways) | **122 mm** off |
| elbow +35 deg, stifle ±30 deg | 0.00 mm |

Then a 30-drag session with pins added and removed, starting from that pose (`out/session_*_badelbow`):
- pins slip up to **112 / 113 mm** on the rig;
- **30 of 30 (hand) / 26 of 30 (auto2)** drags end "unfollowed";
- 715 / 685 frames count as flipped bends.

The relative write keeps the part the hinge cannot hold. Nothing tells the animator.

The same session from a hand-made pose that the map can represent (elbow +35 deg instead) is clean:

| 30-drag session, valid start | hand map | auto2 v2 |
|---|---|---|
| read vs rig, start and end | 0.0 mm | 0.0 mm |
| pin slip max | 0.6 mm | 0.48 mm |
| flips | 0 | 0 |
| rig vs solver gap | ≤ 0.04 mm | ≤ 0.04 mm |
| controls wound past 150 deg, negative quaternion w, off-unit length | none | none |
| pops | 9 (worst 32.5 mm) | 19 (worst 120 mm: one front paw pinned, elbow dragged; and 90 mm on a stifle drag) |

Cause: `puppet.py:448` (`read_pose` clamps) and the relative write (`puppet.py:700-702`). Fix: at press, compare the clamped read with the rig. If they disagree, say which joint and offer to straighten it, or read that joint as a ball for this session.

### F3. Q4: the Rigify dog. The 0.5 coupling is confirmed as the cause of the drift. It is not the cause of the Rigify biped's pin offset

Constraints (`scripts/inspect_cons.py`, `out/cons_rigify_dog.json`): `MCH-pivot` copies `spine_fk.007` at 0.5, in world space.

Probe: turning `spine_fk.007` by 17.2 deg turns the scapulae and front legs by 8.6 deg, while DEF-spine.008 (the chest, the puppet's root) does not turn. Turning `hips` spreads 17 / 13 / 9 / 4 deg along spine.004-.007 (`MCH-spine.004-.007` copy `hips` at 0.25, in LOCAL space). `MCH-ROT-neck` copies `torso` at 0.5.

Writer probe (`scripts/wr_probe.py`): chest pulled 200 mm down, 4 paws pinned, 10 moves:

| writer probe | as generated | `MCH-pivot` constraint muted |
|---|---|---|
| rig-vs-solver gap | grows 1.1 → **9.3 mm** (at `fth_L`) | **0.02-0.2 mm** |
| rig pin slip | 9.3 mm | 0.01-0.22 mm |
| unfollowed at release | `fth_L` 9.3 mm | nothing |
| write rounds per move | 4-6 | still 3-6 |

So the drift comes from the pivot alone. The rounds come from the other partial constraints: `MCH-spine.004-.008` and `MCH-ROT-neck` are what the writer's predictor reports as "constraint it does not know" (`puppet.py:479`).

The scapula's **position** moves with the half-turned pivot. A rotation-only FK write cannot correct a position, so the error stays.

Rigify biped (`rigify_light.blend`, same constraint family: `MCH-spine*` at 0.5 LOCAL, `MCH-pivot` at 0.5 from `spine_fk.001`, `MCH-ROT-neck`):
- **2 rounds per move.** The first round is 9-54 mm off, the second 0.00-0.01 mm.
- Rig pin slip 0.01 mm. Nothing unfollowed.

So the biped's extra round has the same mechanism as the dog's rounds (the predictor cannot carry fractional, local-space copies). But on the biped the coupling does not contradict the map. The biped's constant 21-51 mm pin offset (v5_3 review F9) is **not** explained by it: in my probe the biped's pins hold to 0.01 mm. Not investigated further.

Could the map express it? A field such as `"couple": {"control": "spine_fk.007", "turns": ["scap_L", "scap_R"], "about": "MCH-pivot", "share": 0.5}` is easy to write. But the write-back alone cannot follow, because the puppet must also know about it: as a tree with rigid offsets, it puts the scapula root on the chest. The solver would need a geared joint (pivot rotation = 0.5 × spine3, a shared column in the Jacobian). Then the writer writes only `spine_fk.007` and lets the rig do the half. Not proven (not cheap).

Original IK state (`rig/src_rigify_quad_dog.blend`, mode `keep`, front paw lifted):
- the switches are left at IK;
- the tool writes the hidden FK controls;
- the paw does not move (gap grows to 156 mm);
- the only message is the release result's `unfollowed` list.

### F4. Q2: bow, rear-up, stretch. One is reachable, one truly is not, and the solver leaves 20-110 mm on the table

The oracle (`qvw_r.py t_reach`): the same skeleton, the same limits (clamp) and the same pins (paw position + orientation, toe tip). Almost no posture prior (mu 1e-7), no stages, a 40-step continuation. Its pose was written to the rig's FK controls and read back: 0.00 mm off, pins 0.00-0.12 mm. So it is a real FK pose of the rig. Then a window drag from rest (`out/reach_*`):

| case (from rest, tester pins) | oracle: out of reach by | drag to tester target (hand map) | drag to oracle point | soft trunk (m_lo 3,3,3,3) | K = 2.06 | hind carrier | auto2 map (v2) |
|---|---|---|---|---|---|---|---|
| R1 bow, chest −0.30 up +0.10 fwd, 4 paws | **0.0 mm (reachable)** | **106 mm** | 106 | 106 | 135 | 106 | **18** |
| R1b bow, chest −0.26 / +0.14 / +0.06 left | 0.0 | 69 | 70 | 70 | 88 | 70 | 13 |
| R2 rear up, chest +0.50 up −0.15 fwd, hind paws | **189 mm** | 248 | **68** | 76 | 83 | 69 | 78 |
| R2b rear up half, +0.30 / −0.05 | 37 | 72 | 35 | 53 | 37 | 35 | 45 |
| R3 stretch, hips +0.25 up −0.12 fwd, front paws | 0.0 | 20 | 20 | 16 | 15 | 19 | 20 |

- **Bow**: reachable. The miss is set by the hand map's leg limits, which together trap the staged solve:
  - changing the carpus box to a hinge alone: 100 mm;
  - the paw hinges to balls alone: 79 mm;
  - the limb-root box alone: 106 mm;
  - **all three: 18 mm** (`maps/hand_v_*`).

  A softer trunk does not help (106 mm), even though the pelvis then turns 11 deg instead of 2 deg. The bow the solver makes is still not a play bow: the hips sink and the hind legs crouch. The oracle's bow keeps the hips high. `pictures/q2_reach_bow_rearup.png`.
- **Rear up**: 189 mm of the 248 mm really is out of reach with these limits: every spine joint sits at its ±20 deg stop and the hind legs go straight. The solver leaves another 59-68 mm even when aimed at a reachable point. It tilts the pelvis 4-9 deg where the oracle tilts it 11-16 deg (the hips group is the stiffest, m_lo 300).
- **Stretch**: reachable from rest. The solver stops 15-20 mm short. The tester's 236 mm miss (Q11, third drag, from the stretched pose with the hips pinned) was not rebuilt here (not tested).
- K = 2.06 (the kit's default size rule) makes all of these worse.

### F5. Q3: one carrier. A hind carrier is needed for the tail. For free hind legs a rigid carry is not the answer

Patch: `code_carrier/solver/solve_puppet.py` (`HIND_CARRY`, lines marked `VAR` in `PuppetStaged.frame_carry`). On trunk-side drags, every non-trunk joint not under the chest rides in the frame of the trunk joint it hangs from. Carry cases (`out/carry_hand` vs `out/carry_carrier`, hand map):

| case | v5_3 | patch |
|---|---|---|
| C4 chest down 200, hind paws pinned: hips drop 78-83 mm, tail end drops | **11 mm** (the tail curls up) | **70 mm** (the tail goes with the hips) |
| C3 chest up-forward, nothing pinned: hips rise 142-146 mm, tail end rises | 46 mm | 131 mm |
| C3: hind paw moves forward | 69 mm (the leg hangs straight down) | **258 mm** (the leg swings forward with the tilted pelvis: looks worse) |
| C1, C2, C5, C6 (hips drags or paws pinned) | | unchanged within 7 mm |

13 tasks with the patch:
- the same misses, pops 40 vs 41;
- **one new 90 mm pop** of a free hind paw in Q11 (stretch).

Plain biped with the patch (old auto map):
- feet-pinned tasks: same misses and the same pop count (16);
- worst pop up 22 → 83 mm (T07) and 40 → 86 mm (T16);
- **free legs change**: C6, chest forward-down with nothing pinned: legs vs pelvis 16.2 → 0.0 deg, feet moved 80 → 164 mm.

So the biped is unchanged only while its feet are pinned.

Recommendation:
- a hips carrier for the tail (rigid);
- "hang" for free legs (the hip joint rides, the leg keeps its direction in the room);
- no carry for a limb whose end is pinned.

Not built (not tested).

### F6. Q1 check on the plain biped. The structure rules hold; the limit numbers do not fully

`scripts/rvw_map.py` (a copy of `rvw.py` plus a map option and two free-leg carry cases), tasks T03 / T05 / T07 / T11 / T14 / T16 and carry C1-C7, old auto map vs auto2 (`scripts/cmpb.py`):
- stages, limbs and arm roots: identical to the old map;
- hinges bend the right way;
- default foot pins on both feet.

| version | T03 | T07 | T16 | C1 | C2 | C4 | C5 | T14 |
|---|---|---|---|---|---|---|---|---|
| old auto (no limits) | 6/6/2 | 3/9/1 | 26/39 | 25.6 | 3.1 | 2 | 14 | worst pop 7 mm |
| auto2 v1 (ankle hinge) | **99**/49/1 | | 130/146 | 130 | | 99 | 51 | |
| auto2 v2 (foot rule, ankle box ±45) | fixed (6/6/2) | 98/13/4 | | | **66** | fixed (2) | | |
| auto2 final v3 (ankle box 80 deg) | 6/6/2 | 3/10/1 | **122/137** | **123** | 3.1 | 2 | **51** | worst pop 95 mm (once) |

Totals for v3: pops 10 vs 16, slip 0.66 vs 0.71 mm, step 7.4 vs 10.6 ms. Still worse in v3:
- T16 and C1, hips sideways with the left hand pinned: 122-137 mm short, against 26-39 mm (the arm and girdle boxes);
- C5, chest arc sideways with the hips pinned: 51 vs 14 mm (spine boxes);
- a single 95 mm pop in T14.

`pictures/q1_biped_check.png`.

Conclusion: the rules give the right *structure* on both bodies. Default *limit numbers* by class need tuning on several bodies, or should be wide everywhere except where they prevent a flip.

### F7. Q5: anatomy of the poses (per shown frame, `anat` in `qvw_r.py`)

- **Stifle and hock straighten completely.** The 0-150 deg hinge allows 0.
  - Q04 rear up: stifle 1.5 deg, hock 0.0 deg. The hind legs are straight columns ("stilts") in both maps.
  - Q01 sit: the stifle sits at the 150 deg stop.

  A dog's stifle and hock never straighten. `pictures/q5_closeups.png`.
- **Carpus (front wrist) bends backwards with the hand map**: its ±34 deg box allows it. 982 frames over the 13 tasks (Q03 paw lift 165, Q05 head down 398), down to −30 deg. The auto2 hinge from the 4.6 deg rest bend never does (0 frames; it flexes up to 29 deg).
- **Elbow** never bent the wrong way in any map with a hinge (0 frames). It flexes up to 127-132 deg, which is the dog's limit.
- **Spine**: hand and auto2 joints reach their ±20 deg stops in bow / rear-up / stretch. The largest sum of the four spine joints in one drag is 44 deg (Q05). No single sharp fold.
  - Old auto: the chest joint kinks **70 deg** (Q04B), spine2 −41 deg, and the stifle folds backwards (−237 deg, Q12).
  - A dog's thoracic spine (spine3/chest) is much stiffer than the lumbar part. One ±20 deg box for all four is a guess, and too loose at the front.
- **Neck / head**: the head joint stays between 13 and 80 deg (rest 50), neck2 up to +23 deg past rest. No "broken neck". Q05 puts the head on the ground with a long, straight neck.
- **Free hind legs** float in Q11 (stretch, hind paws not pinned): the dog looks airborne at the back. This is how the task was set up, but the animator will see it. `pictures/q5_anatomy.png`.

### F8. Do no harm (auto2 v2 map, `out/misc_auto2`)

- Press without movement writes nothing: 5 / 5 cases, 0 keys.
- Cancel is exact: 12 / 12 cases, 0.0 mm.
- The same drag repeated gives the same pose: ≤ 0.0001 mm.
- Keyed frames are untouched: 0.0 mm at frames 1/11/21/31, 115-150 keys written.
- Toggles with the mouse still move nothing, except one case: **unpinning a front paw while the mouse rests out of reach moves the free leg 162 mm in one frame** (236 mm in all). The hand map moves 7.6 mm (38 mm in all) in the tester's run.
- Revisit (same mouse point, same pose): ≤ 3.2 mm on arrival, ≤ 0.44 mm polished.

### F9. The tester's numbers

**Reran hand map** (twice), same harness:

| number | tester | my reruns |
|---|---|---|
| pops | 41 | 41 / 41 |
| pins in reach | 30 | 33 / 29 |
| slip max | 1.75 mm | 1.75 mm |
| misses | | identical to 1 mm |
| gap | ≤ 0.05 mm | 0.05 mm |
| rounds | 1 | 1 |
| flips | 0 | 0 |
| step median | 10.3 ms | 9.7 / 9.5 ms |

The worst pop depends on timing: 27-70 mm (tester 48 mm).

**Reran old auto map:**

| number | tester | my rerun |
|---|---|---|
| pops | 113 | 100 |
| flipped frames | 349 | 350 |
| step median | 20.6 ms | 20.0 ms |

Old-map structure confirmed (`review/maps/dog_struct.json`):
- the chest is placed at spine.005;
- the thighs and pelvis are in g2 (as "clavicles");
- the "front limb" is spine.007 → spine.008 → shoulder.L;
- no hinges, no limits.

**Rigify battery: not rerun.** My probe reproduces the mechanism, not the tester's 92.7 mm.

**Blind or not:** all 13 tasks were designed by the tester together with the hand map, so they are not blind for it. For auto2, only v1 was blind.

## What the rig description must carry for this kind of rig (the tester's list, checked line by line against `maps/dog_plain.json`)

| fact | tester | now |
|---|---|---|
| twist halves merged | hand | **automatic** (geometric rule; weights do not work) |
| role names, trunk stages (hips / spine + chest / neck + scapulae) | hand | **automatic** (midline path + limb branch count) |
| paw pin parts and default pins | hand | **automatic** (ground plane + foot band) |
| hinges for stifle, hock, elbow (and carpus) | hand | **automatic** for axis and direction (rest bend ≥ 3 deg) |
| hinge **end stops** | hand (0-150) | **must be told**: 0 lets the legs go straight (F7) |
| box limits | hand guesses | class defaults: still guesses, and they cost the biped 50-130 mm in sideways moves (F6) |
| size rule "opened" | hand | nothing to tell: K = 1 is already the auto map's; the kit default would be worse |
| **missing from the tester's list:** marker bones (pelvis, breast) follow the trunk | in the map, not listed | automatic (fold) |
| **missing:** root / body control (`translate`, `rotates`) | in the map, not listed | automatic (root bone) |
| **missing:** forward / up | in the map, not listed | assumed −Y / +Z: must be told if the rig faces elsewhere |
| **missing:** one deform root | the tester re-parented 11 bones and flipped the tail to build the plain rig | must be told, or the tool needs a rule (attach a second root chain to the nearest trunk joint). Neither map handles two roots |
| **missing:** bend direction of a joint straight at rest (under 3 deg) | – | must be told (none on this dog) |
| **missing:** spine stiffness by region (lumbar vs thoracic) | – | not in the bones |
| **Rigify:** controls ↔ joints, FK mode | hand | hand |
| **Rigify:** "spine_fk.007 also turns the front body by 0.5 about MCH-pivot" | named | **no field in the format**; needs a geared joint in the solver (F3) |

## Pictures (mine, all read and checked)

- `review/pictures/q1_three_maps.png`: the same drags with the hand map, auto2 and the old auto map.
  - The old auto map folds the stifle backwards in Q12 and flips the hock in Q13; its joint lines stick out of the body.
  - auto2 and the hand map look alike.
  - In Q02, all three crouch at the hips instead of a real play bow.
- `review/pictures/q2_reach_bow_rearup.png`:
  - the oracle's bow, with the hips high, reaches the target (the oracle's free head and legs flail, because it has no springs);
  - the hand-map drag crouches, 106 mm short;
  - auto2 ends 18 mm short;
  - rear-up: even the oracle stops 189 mm below the target, standing on straight hind legs.
- `review/pictures/q3_hind_carrier.png`: with the patch the tail follows the hips (C4). But the free hind leg swings forward with the tilted pelvis (C3) and floats higher in Q11.
- `review/pictures/q5_anatomy.png` and `q5_closeups.png`:
  - stilt-straight hind legs in the rear-up (both maps);
  - the carpus bent backwards in Q05 / Q02 (hand map);
  - the old map's 70 deg chest kink.
- `review/pictures/q1_biped_check.png`: auto2 on the plain biped matches the old map in T03 / T07. It stays 122 mm short in T16 and 51 mm short in C5.
- The tester's seven pictures look as the tester says. One more observation: in `plain_poses_3.png` (Q11) the free hind legs float, and in Q02 the "bow" is a crouch.

## Not tested

- A real window.
- The auto2 final (v3) map in the 30-drag session, toggles and do-no-harm (those ran on v2; v2 → v3 only widened the boxes).
- The tube subjects' tasks with auto2: only the structure was checked, and it is identical to the old map except scale_m.
- The tester's Q11 third drag rebuilt by the oracle.
- The geared-joint map field (F3).
- A "hang" carrier for free legs.
- The cause of the Rigify biped's pin offset.
- A rig whose tail or legs are a second deform root.
- Auto-key playback beyond the keyed-frames check.
