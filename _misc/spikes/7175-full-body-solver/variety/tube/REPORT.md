# Rig variety round: tubes, tails and other plain chains (no control rig, automatic map)

Kit under test: v5.3 (frozen, unchanged), preset `puppet`, window call pattern of `v5_3/review/scripts/rvw.py` (copied into `scripts/tl.py`, made generic). Headless only, one fresh user-resources folder per run, nothing of anybody else touched. Date of the runs: 9 Dec 2026. Other jobs were working on the machine while I ran (their jobs may have disturbed my timings); the big task runs (`run_tasks_all.sh`, six subjects one after the other) had no other job of mine running beside them.

## 1. Overview (one paragraph)

On a chain with nothing but bones the tool already feels like a puppet: dragging the tip, the middle or the root of a 2 m tentacle or a 2.4 m snake follows the mouse (solver time per event: median 2.5 to 5.4 ms, 95th percentile under 15 ms, worst 73 ms), pins hold to 0.05 to 2.5 mm in the task drags, nothing stretches (segment length error 0.000 mm in every frame), a press without movement, a cancel, a repeat and keyed frames are all exact (0.000 mm), and one drag gives the same pose whatever route the mouse takes (spread 0.09 to 0.19 mm). The "limbs first, trunk for what the limb cannot reach" idea does not exist on a chain: the automatic map finds no limb, so the whole chain becomes "trunk" (root rotation 300 times stiffer, every other joint 30 times, each held in place by a weak mass spring), and the result is a **bell-shaped bend**: stiff base, stiff tip, most of the bend in the middle (e.g. 12 bones, tip pulled to 0.5 L at 90 degrees: 1 7 24 35 35 26 15 8 4 2 1 0 degrees per joint). No kit setting gives a natural tail (stiff base, loose tip); a share group gives a perfectly even "tentacle" bend but loses reach (median miss over my 44 tentacle drags 5 mm -> 24 mm, 16 -> 382 out-of-reach pops). Four faults need attention before an animator's hands-on try on a chain: (1) the kit **crashes** (ZeroDivisionError) on a chain that lies flat, because the character height is measured along +Z (fixed in the map by choosing `frame.up` along the chain; 13 lines in `auto_map2`); (2) the **root bone's stiffness** stops a chain from straightening toward a mouse far off its axis (3-bone arm stops at 0.76 L); (3) on a **Y rig the automatic map picks one limb as "trunk" by a tie-break** and the two limbs then behave differently (miss 11 to 13 mm and the body moves 80 to 150 mm when limb A is dragged, miss 0.4 to 0.7 mm and the body stays still for limb B); (4) with the head pinned, the same mouse point can give **two shapes 1 m apart** (the chain buckles up or down). Verdict: yes with warnings for a hands-on try on tentacles, tails and arms; not yet for snakes with pinned ends or for forked rigs.

## 2. For the animator: what it feels like to pose a plain chain

Pictures are in `pictures\` (rig mesh evaluated after the real write-back; ghost = start, solid = end, red ring = pinned point, yellow x = last mouse target).

**Dragging a tip, a middle, a root, with 0, 1 and 2 pins** (12 bones, curled start pose, drag 600 mm sideways, files `results\matrix_T12_base.json`, summary `scripts\sum_matrix.py`; the same matrix ran on the snake, the 6-bone tail and the 3-bone arm):

| dragged | pins | what moves | miss mm | verdict |
|---|---|---|---|---|
| tip | none | tip 597, middle 223, root 13 | 4.0 | ✅ whole chain follows softly, root slides a little |
| tip | root | tip 597, middle 224, root 0 | 4.0 | ✅ the standard tentacle gesture |
| tip | middle | tip 195 (all that is reachable), root 10 | 20.9 | ⚠️ target beyond the pinned middle's reach in my design |
| tip | root + middle | only the part beyond the middle moves | 21.0 | ✅ as a hinge at the pinned middle |
| middle | none | middle and tip 592 (the tip rides with it), root 108 | 8.8 | ✅ |
| middle | root | middle and tip 583, root 0 | 25.3 (41.8 with root orientation pinned too) | ⚠️ the part beyond the dragged joint is carried rigidly, only the base side bends |
| middle | tip | middle 188, root 13 | 33.9 (target too far for the taut chain) | ⚠️ |
| middle | root + tip | middle 188 | 34.0 | ⚠️ chain is nearly taut, so the middle can only bow a little |
| root | none | everything moves 600, rigid (deviation 0.0 mm) | 0.0 | ✅ |
| root | middle | root 574, middle 0.4, tip swings 394 | 38.4 | ⚠️ the end beyond the pin flops (it has no spring to the old place that holds it) |
| root | tip | root 597, middle 443, tip 0 | 4.1 | ✅ |
| root | middle + tip | root 572, rest 0 | 42.3 | ⚠️ miss of 7 % of the move |

Straight start pose (all pins on a straight chain): pulling the tip inward works (miss 4.9 mm), pushing the middle sideways with both ends pinned on a taut chain moves it 82 to 86 mm of the 200 asked and the pins slip 4.8 mm (picture `tube_what_went_wrong_a.png`, panel C).

**Does it bend like a rope or a tail?** Neither. The default is a bell: with the base pinned and the tip pulled to a target at 0.5 L / 90 degrees, 12 bones bend 1 7 24 35 35 26 15 8 4 2 1 0 degrees (the 6-bone tail 0 24 44 48 33 14, the snake spine 1 5 1 7 14 19 23 25 22 18 12 7 4 2 0 2). The first bone and the last two hardly bend: a tentacle tip stays straight like a stick. Picture `tube_bend_T12.png` (four settings, same target) and `tube_bend_SN.png`. Settings I tried (table in section 4.3): a share group makes the bend even (6 / 10 / 14 / 20 degrees per joint, a good tentacle) but the tip then cannot reach tight curls; the stage split gives a stiff base but puts 37 to 64 degrees into one joint (a hinge); the per-joint stiffness table in the map is ignored by the `puppet` preset unless a flag is passed, and when it is, it only tilts the bell.

**Tasks** (10 on the tentacle `T12`, 11 on the snake `SN`, 10 on the 6-bone tail `C2`, 3-bone arm `C1`, 2-bone lamp `C3`, 8 on the Y `C4`; each 1 to 3 drags, two mouse routes, pins placed between drags, one pin switched on or off in the middle of a drag): ✅ base-pinned tip sweeps (`tube_T12_tasks_a.png`, G01, G02) are smooth: 0 to 4 small pops (largest 14 mm in one frame) per task, pin slip 0.05 mm. ✅ Swinging the tip around a post (G10): 16 pops of at most 16 mm, miss 4 mm. ✅ Nothing pinned (G06, S07): body follows, 0 pops. ⚠️ The first frames of any drag that starts from a perfectly straight chain jump 7 to 13 mm for a 1.2 mm mouse move (the tip leaves the straight pose: square-root amplification), T12 tasks G01, G02, G08, G10 start with such pops. ⚠️ Both ends pinned (G04, S06): the bow is small and the middle misses its target by 17 to 31 mm (T12) and 26 to 82 mm (snake S06) because the chain is nearly taut. ❌ Snake S01 (the head draws an S): 12 in-reach pops, the worst 365 mm / 58 degrees in one frame (joint s13 while the lower jaw turns 58 degrees; the dragged joint `jaw_up` is a bone head that keeps its orientation, so the spine has to turn the jaw around). ⚠️ Switching a pin in the middle of a drag (G08, S10): the shown pose is "pending" for up to 0.5 s after a pin goes off (lag p95 280 to 500 ms) and one frame can jump 100 to 130 mm. Pictures `tube_SN_tasks_a.png`, `tube_SN_tasks_b.png`, `tube_C2_tail_tasks.png`, `tube_C4_Y.png`.

**The root bone.** Dragging the root with nothing pinned moves the whole chain rigidly (largest deviation of any joint from the root's own move 0.0 mm, miss 0.0 mm, from straight and from curled starts, on the four chains of the matrix: tentacle, snake, tail, arm). Pinning the root holds it (slip 0.05 to 0.4 mm in the task drags with "loc", the same with "both"; in the matrix, where other pins on a taut chain also count, the worst pin slip is 4.8 mm tentacle, 6.2 mm snake, 2.1 mm tail, 0.8 mm arm; which also holds its orientation; with "both" a tip target can miss more: 48 mm against 27 mm for the 12-bone tentacle pulled up 600 mm, because one joint then takes 68 % of the bend). A drag of the tip with nothing pinned slides the root 13 to 139 mm (the body gives way a little, it is not rigid).

**Stretch.** The chains cannot stretch and never do: segment length error 0.000 mm in every frame of every drag, tip radius never above 1.0000 of the chain length, no pop at 1.0 L when the mouse goes straight out (0.0 degrees off the axis: 0 pops), the tip stays on the sphere and keeps pointing at the mouse (0.3 to 2 degrees off for the tentacle and snake at rays up to 90 degrees). Two blemishes: ⚠️ a chain that is nearly but not exactly straight "snaps" straight as the mouse crosses full length: a ray 0.05 degrees off the axis gave a 137 mm / 25 degree pop of one joint in one frame (12 bones), 104 mm (tail), 96 mm at 5 degrees, 58 mm at 30 degrees, 32 mm in a single 0.8 L -> 1.4 L jump. ❌ At a wide angle the tip does not reach full length: mouse far away at 90 degrees from the axis, root pinned: tip stops at 0.95 L (12 bones), 0.97 L (snake), 0.87 L (6-bone tail) and **0.76 L (3-bone arm, direction error 16 degrees)**, picture `tube_what_went_wrong_a.png` panel A. Cause found: the root joint sits in the stiffest group (`derive_stages`: `g4 = [0]`, stiffness 300 against 30 for the rest, `solve_puppet.py:922`); with the root put into the 30 group by a map entry (`solver.stages`) the same pulls reach 0.98 to 0.999 L (direction error 0.4 to 1.4 degrees), but the arm then gets a 282 mm pop in the task set and the tail 14 instead of 2 in-reach pops, so it is not a free fix. The old "drag exactly along the axis does not move" stall is still there: a perfectly straight chain dragged exactly inward along its axis without any hand noise does not move (miss 599 mm on 12 bones, 270 mm on 6, 210 mm on 3); with the hand-like noise of the window pattern it never occurred.

**Twist.** A tube hides twist, so I measured it. Tip drags in cones (2 revolutions), figure eight, a 180 degree sweep behind the base and a 3-turn spiral on the 12-bone tentacle: twist about a bone's own axis at most 0.4 degrees in a cone, 1.0 in the figure eight, 1.3 in the spiral (roll of a bone against a parallel-transport frame: at most 2.3, 7.0, 8.6 degrees, always back to 0.0 at the end); 6-bone tail 0.6 / 2.0 / 2.3. ❌ On the snake it depends on what is dragged: dragging `jaw_up` (a bone head, the joint keeps its orientation) twists spine bones 16 degrees in a cone, 23 in the figure eight, 32 in the spiral (roll 19 / 55 / 49 degrees); dragging the leaf `jaw_up.tip` the local twist is 1.6 / 4.5 degrees, dragging `head` 5 to 8 degrees. So: drag a tip, not a bone head.

**Same mouse point / many poses.** Inside one drag the pose depends only on the mouse (reference = pose at press): six routes to the same point (direct, left, right, over, through the base side, a flick) end 0.19 mm (12 bones), 0.16 mm (tail), 0.09 mm (snake) apart. Going A -> B, still, C, B, still: after the still period the pose at B is the same to 0.05 to 0.6 mm (snake with root and middle pinned 2.3 mm); at the moment of arrival, before the settle, 4 to 30 mm apart. Between drags the shape depends on the start pose (it should): the same tip point B from six different start poses ends up with shapes that differ by 360 mm (12 bones), 489 mm (tail), 674 mm (snake) in joint position and 26 to 64 degrees in a joint. ❌ One case is not acceptable: snake with the head pinned and the tail dragged toward it from a straight pose: the chain has to buckle and buckles up on one visit and down on another; the same mouse point gives two shapes 1015 mm apart (picture `tube_what_went_wrong_b.png`).

**Do no harm** (all ✅): a press without movement writes nothing (0.000 mm of mesh, 0 keys, on tip, middle and root, with 0 or 1 pins, from rest and from a curled pose); cancel is exact (0.000 mm, 16 cases per subject incl. a pending jump, a fading pin, during polish); the same drag three times gives the same pose (0.000 to 0.125 mm; the snake tip 0.125 mm); a short animation keyed at frames 1, 11, 21, 31 is untouched by a drag at frame 16 or 11 (0.000 mm on the other keyed frames and after the last key, also when released while pending); switching a pin, rotation pin or lock ON with the mouse still moves at most 0.4 mm (T12), 0.8 mm (SN), 1.7 mm (C4). ⚠️ Switching a pin OFF with the mouse still is a different thing: the chain relaxes toward the mouse (fade): up to 17 / 35 mm per frame and 150 to 210 mm in total on the tentacle, 22 / 37 mm and 180 to 240 mm on the snake, then a 75 to 370 mm jump at release. That is the designed fade, but on a chain it is a lot of movement.

**Carry modes** `rigid / hang / room`: no difference at all (0.0 mm between the three) on trunk-side drags of the tentacle, the snake and the Y: everything is "trunk" and there is no free arm to carry. They do not apply to this kind of character.

## 3. Technical details

### 3.1 What the automatic map decided

`plain5.auto_map` (kit side, unchanged) + one addition (`auto_map2` in `scripts\tl.py`, marked VAR in its docstring): the frame.

| | T12 tentacle | SN snake | C2 tail | C1 arm | C3 lamp | C4 Y |
|---|---|---|---|---|---|---|
| bones / joints | 12 / 13 | 19 / 21 | 6 / 7 | 3 / 4 | 2 / 3 | 7 / 9 |
| root (the only deform bone without deform parent = the first bone the author drew) | t01 | s01 (the tail end) | tail1 | upper | arm1 | root1 |
| frame.up chosen | chain axis +X | chain axis (-Y) | +Y | +X | +Z | +Z |
| height used by the kit (extent along up) | 2.0 m | 2.64 m | 0.9 m | 0.7 m | 0.48 m | 0.78 m |
| trunk (`g3`, stiffness 30) | all 11 joints after the root | s02..s16 + head | tail2..6 | fore, hand | arm2 | A1..A3 |
| root group `g4` (stiffness 300, body position 300) | t01 | s01 | tail1 | upper | arm1 | root1 |
| `g2` (neck, clavicles, stiffness 3) | empty | jaw_up, jaw_low | empty | empty | empty | empty |
| limbs found (`limb_chains`) | none | none | none | none | none | **B1-B3 (limb); limb A becomes trunk** |
| map lines (generated, hand-written 0) | 202 | 290 | 136 | 103 | 92 | 158 |

What the "limbs first, trunk only for what the limb cannot reach" preset turns into on a chain: stage 0 (limb alone) freezes every joint except the dragged one, so it never reaches; at once the continuation lets all groups join with finite stiffness `m_lo = (3, 30, 300, 300)` (g2, g3, g4, body position; `solve_puppet.py:733`), and every free joint is held to its place in the room by a mass spring (`spring x mass x mask`). So the default of a chain is: **uniform soft body (30), stiff root (300), springs by mass** (mass falls toward a tapered tip, so the tip is held least; the first bone is stiff). That is a sensible guess for a tail's base but it produces the bell, not a rope. For a fork (snake head with two jaws, the Y) the rule "a joint with two or more non-tip children is the chest" makes the head a chest and the jaws `g2` (loose, stiffness 3), and `top` = head. For the Y it finds no chest (the root is excluded) and walks the biggest subtree, a tie, first child wins: limb A = trunk, limb B = limb (`derive_stages`, `solve_puppet.py:688`). Result (`results\asym_C4.json`, mirrored moves, root pinned): limb A miss 11 to 13 mm, the dragged limb bends 2.8/5.0/35/34 degrees from the root, limb B miss 0.4 to 0.7 mm; with nothing pinned dragging A moves the root 80 to 150 mm and the other limb 26 to 119 mm, dragging B moves the root 0 to 1 mm and the other limb 0 to 1 mm. Limb B behaves like an arm on a body, limb A like part of the spine. Nothing in the bones says which one is which.

Facts the tool had to be told (the important list): (1) **which end is the root** - not told, taken from the bone hierarchy (the snake's root is its tail only because the author drew it first); (2) **up / forward / size** - the kit measures height along `up`; with `up = +Z` a flat chain has height 0 and the first press dies with ZeroDivisionError at `solve_puppet.py:866` (`pin_tol` = 0.00054 x height; found with `scripts\probe0.py`, `logs\p0_T12.log`), and a nearly flat one (the snake, 0.068 m) gets tolerances of 0.07 mm; told through `frame.up` = axis from the root to the farthest joint (rule in `auto_map2`, 13 lines) - not in the bones as such, it is a guess; (3) joint kind (all ball: a lamp's hinge or an elbow cannot be known; not tested here beyond PLAINCHAIN); (4) joint limits (none); (5) which joints may be pinned: the automatic parts are one per leaf bone (`pin:<leaf>`), useless on a tube; my tests pinned joints through `pin_specs` as the window does; (6) which chains are limbs: none declared; (7) the **intended feel (tail, tentacle, rope)**: not in the bones, no map field gives it (see 3.3); (8) which of two equal branches is the trunk (Y); (9) stiffness table / share groups / stage groups: all optional, empty. Minutes of work: map 0 by hand (generated in milliseconds); `auto_map2` frame rule 15 minutes (found the crash, wrote the rule); checker patch 5 minutes (below); lines hand-written in a map: 0. The tentacle option map is the automatic map plus 2 lines (`maps\*__tentacle.json`).

### 3.2 Map checker (`check` result, in every switch state)

The chains have no switches, so the three states the checker sweeps (stored, all FK, all IK) are identical. Kit `check_map.py` unpatched, on the automatic map: stops with `KeyError: 'reach'` after the name, skeleton, rest and single-joint FK rows (its pose rows need the biped scenarios `reach`, `crouch`, `step`; `logs\map_T12.log`, key `kit_check_auto_map` in `results\map_*.json`). With three one-line scenarios added in `maps\<S>__check.json` it then stops with `ValueError: min() iterable argument is empty` (`check_map.py:176`, no limbs, no constrained control). Patched copy `code_patch\check_map.py` (one line, marked VAR: `default=` arguments) runs through on all six subjects: `problems = []`, `warnings = []`, rest vs deform bone 0.0 to 0.000000 mm (max 5.9e-5 mm C3), single-joint FK rows worst 0.0003 mm, fit rows (reach, crouch, in the three states) 0.0001 to 0.0005 mm. SN, C1..C4 note "height outside 1.0 to 2.6 m, not rescaled" (informational). Results in `results\map_<S>.json`.

### 3.3 Bend distribution and the stiffness settings (`results\bend_*_a.json`, `_b`, `_c`, `_d`, `scripts\t_bend.py`, `scripts\sum_bend.py`)

Tip dragged from straight to four targets (distance x L at an angle from the axis), root pinned, window pattern; bend per joint in degrees, tentacle (12 bones, the 12th value is the last bone):

| setting | target | miss mm | bend per joint | max share | cv | pops |
|---|---|---|---|---|---|---|
| default (`puppet`) | 0.95 L @ 20 | 2.6 | 0 1 3 5 6 7 8 7 6 5 3 2 | 0.14 | 0.54 | 0 |
| default | 0.85 L @ 45 | 7.8 | 1 8 10 12 13 13 11 9 7 5 3 2 | 0.14 | 0.53 | 2 |
| default | 0.70 L @ 60 | 8.5 | 0 6 14 19 22 20 16 12 8 5 3 1 | 0.17 | 0.71 | 4 |
| default | 0.50 L @ 90 | 12.3 | 1 7 24 35 35 26 15 8 4 2 1 0 | 0.22 | 0.98 | 5 |
| share group, `share_w` 300 | 0.85 L @ 45 | 8.6 | 2 10 10 10 10 10 10 10 10 10 10 10 | 0.09 | 0.24 | 0 |
| share group | 0.50 L @ 90 | 23.1 | 11 20 20 20 20 20 20 20 20 20 20 20 | 0.09 | 0.13 | 8 |
| share group, `share_w` 1 | 0.50 L @ 90 | 16.2 | 1 21 23 24 22 20 18 16 15 15 15 16 | 0.11 | 0.34 | 3 |
| stages split in 3 (g4 first third, g3 middle, g2 last) | 0.50 L @ 90 | 14.4 | 10 11 10 9 64 31 13 4 5 1 0 0 | 0.40 | 1.31 | 4 |
| stiffness table 8 -> 1 + `stiff=True` | 0.50 L @ 90 | 17.0 | 1 15 22 27 28 25 20 15 10 6 4 2 | 0.16 | 0.64 | 3 |
| stiffness table 60 -> 1 + `stiff=True` | 0.50 L @ 90 | 62.6 | 1 18 22 24 24 22 19 16 13 11 9 13 | 0.12 | 0.41 | 4 |
| map stiffness table, no flag | any | = default (same numbers to 0.1) | | | | |
| `spring` 0.1 | 0.50 L @ 90 | 1.9 | like default | 0.16 | 0.66 | 4 |
| `spring` 5 | 0.50 L @ 90 | 58.7 | like default, tip loses | 0.28 | 1.22 | 4 |
| old solver `press_e+` | 0.50 L @ 90 | 0.1 | 6 14 20 24 26 24 21 17 13 9 5 2 | 0.14 | 0.52 | 1 |

Findings: (a) the map's `solver.stiffness` table is **ignored by the `puppet` preset** (identical numbers) because its inner solver is `press_e` with `stiff = False` (`solve_puppet.py:107`); it only acts when `make_solver("puppet", stiff=True)` is called, which the map cannot ask for. (b) With the flag, a table that is 8 times stiffer at the base than at the tip only flattens the bell; stronger tables (60 to 1) cost reach (miss 63 mm) and at 5x scale break the solve (miss 534 to 1356 mm, 109 to 114 pops). (c) `solver.stages` gives three steps (3 / 30 / 300), not a gradient: a joint at the boundary takes 37 to 64 degrees. (d) Share groups give an even bend (max share 0.09 and cv 0.08 to 0.28 on 12 bones; on the snake spine 0.06 to 0.12 / 0.02 to 0.26), `share_w` from 1 to 3000 changes it little. (e) The price of the share group on my task set (`results\tasks_*_share.json`, `_sharew1.json`): tentacle median miss 5.0 -> 23.7 mm (300) / 12.2 mm (w 1), pops 86 (16 out of reach) -> 403 (382) / 99 (90), worst pop 132 -> 554 / 296 mm; snake median miss 9.6 -> 19.9 mm, pops 57 -> 330. In-reach pops vanish (70 -> 0 / 2). Even bend and reaching an arbitrary point do not go together, as the plain-chain report found for the old solver. (f) The old solver is more even (max share 0.14 against 0.22 at the sharp curl) and exact (miss 0.1 mm) but pops more on the snake (13 to 20 per target) and is not the window's preset.

**Proposed default for plain chains.** Keep `puppet` with the automatic map for reach (a base-pinned drag misses 2 to 12 mm). Treat "rope / tentacle" and "tail" as two named styles of the map, not as tuning of numbers: **tentacle** = share group over the run of single-child joints after the root with `share_w` 1 to 3 (cv 0.1 to 0.34, in-reach pops almost gone, reach cost 4 to 8 mm in the median); **tail** = a per-joint stiffness (graded) that the staged solver does not offer: it needs `kscale` per joint from the map's `solver.stiffness` (the hook exists: `PuppetStaged.run`, `kscale`), today only 3 group values. An auto map can detect "a run of at least 3 joints with exactly one child each" without any guess (all six subjects have one) and propose the tentacle style; the tail style must be chosen by the animator.

### 3.4 Task numbers

Per task the table gives the worst of the two routes where two numbers are shown. Pops: the kit's definition (one frame moves a joint more than 5x the mouse step and more than 3 mm, or turns it more than 4 degrees for a mouse step under 10 mm); "in reach" = the dragged joint was within 10 mm of the mouse; "out" = not. Miss at release = distance of the dragged joint from the last mouse point after `release()`; a large number is a target beyond reach in my design (not separated drag by drag, except by this miss pattern; I did not compute reachability for each pin set). "Behind mouse" = distance of the shown dragged joint from the live mouse (large when the target is unreachable). Write rounds per move: 1 in every drag (plain rig, one write is enough); `unfollowed`: none in 244 drags. Release time: 1 to 40 ms. Step time of all drags together: median of medians T12 3.7 ms, SN 5.4, C2 2.8, C1 2.5, C3 2.5, C4 4.1; worst call 29 / 73 / 27 / 39 / 41 / 44 ms (snake S05 73 ms). Pin slip max in the drags: T12 1.97 mm, SN 2.48, C2 0.54, C1 0.42, C3 0.41, C4 1.17 mm (a pin on the middle joint while the end is dragged beyond reach is the worst: G05, S05, Y07, G09). Result files: `results\tasks_<S>_base.json` (per drag: the full summary), `table_tasks_<S>.md`, `caps_<S>_base.npz` (pictures). Tentacle T12:

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| G01 base pinned: tip arcs up, over the side, down | 1 | 2 (2+0) / 2 (2+0) | 11 / 2 | 0.05 | 4 | 3.7 / 4.4 / 13.0 | 4 / 13 | 7 | 0.052 | 17 |
| G02 base pinned: curl in toward the base, then back out | 2 | 4 (4+0) / 3 (3+0) | 14 / 2 | 0.06 | 8 5 | 3.4 / 5.2 / 10.8 | 5 / 11 | 9 | 0.058 | 16 |
| G03 curl, then pin the tip and move the root | 3 | 3 (3+0) / 3 (3+0) | 14 / 3 | 0.07 | 4 1 1 | 5.8 / 6.6 / 18.0 | 7 / 18 | 5 | 0.068 | 6 |
| G04 both ends pinned: bow the middle | 3 | 2 (2+0) / 2 (2+0) | 13 / 2 | 0.40 | 3 31 17 | 6.5 / 7.2 / 19.3 | 8 / 19 | 41 | 0.053 | 8 |
| G05 middle pinned: sweep the tip, then the root | 3 | 7 (7+0) / 3 (3+0) | 20 / 6 | 1.10 | 5 467 61 | 6.1 / 8.2 / 29.2 | 8 / 29 | 506 | 0.083 | 14 |
| G06 nothing pinned: tip over, middle up, root across | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 9 21 0 | 6.5 / 7.1 / 17.6 | 7 / 18 | 23 | 0.047 | 4 |
| G07 reach past full length and back | 1 | 2 (0+2) / 0 (0+0) | 4 / 1 | 1.07 | 4 | 4.1 / 7.3 / 25.8 | 8 / 36 | 816 | 0.055 | 21 |
| G08 pin switched in the middle of a drag | 2 | 18 (6+12) / 5 (4+1) | 132 / 23 | 1.16 | 241 4 | 5.0 / 5.8 / 14.9 | 320 / 557 | 278 | 0.041 | 82 |
| G09 S curve: pin both ends, push two joints alternately | 3 | 3 (2+1) / 2 (2+0) | 16 / 3 | 1.97 | 4 87 254 | 6.9 / 8.5 / 24.9 | 12 / 25 | 287 | 0.056 | 8 |
| G10 swing the tip around a post (1.25 turns) | 1 | 16 (16+0) / 9 (9+0) | 17 / 6 | 0.06 | 4 | 3.7 / 4.3 / 9.7 | 4 / 10 | 7 | 0.016 | 62 |

Snake SN (the dragged "tip" is `jaw_up`, the snout joint; "untouched body moved" is not a useful number on a chain: the jaws ride with the head by design, 238 to 2367 mm):

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 tail pinned: the head draws an S | 1 | 12 (12+0) / 3 (3+0) | 365 / 58 | 0.05 | 3 | 5.4 / 6.3 / 22.4 | 6 / 39 | 7 | 0.165 | 397 |
| S02 tail pinned: rear up like a cobra | 2 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.62 | 49 4 | 6.4 / 9.7 / 14.0 | 10 / 18 | 64 | 0.198 | 30 |
| S03 curl, then head pinned: drag the tail around | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 1.39 | 9 110 4 | 7.6 / 15.0 / 30.4 | 29 / 55 | 138 | 0.209 | 31 |
| S04 jaws: open, snap shut, tilt (head pinned) | 3 | 3 (1+2) / 4 (4+0) | 113 / 90 | 0.95 | 67 10 91 | 5.1 / 7.7 / 12.4 | 8 / 12 | 104 | 0.101 | 106 |
| S05 middle pinned: swing the head, then the tail | 3 | 6 (0+6) / 2 (0+2) | 39 / 4 | 2.48 | 6 11 413 | 8.2 / 12.6 / 73.3 | 19 / 103 | 448 | 0.204 | 48 |
| S06 both ends pinned: push the middle out | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.97 | 4 26 82 | 9.1 / 10.5 / 12.2 | 11 / 18 | 114 | 0.164 | 18 |
| S07 nothing pinned: head forward, middle up, tail across | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 17 10 0 | 6.2 / 7.7 / 10.5 | 8 / 11 | 19 | 0.148 | 4 |
| S08 coil: head circles inward, tail pinned | 1 | 6 (6+0) / 4 (4+0) | 9 / 2 | 0.05 | 14 | 5.5 / 6.4 / 13.3 | 6 / 13 | 14 | 0.075 | 44 |
| S09 reach past full length and back | 1 | 7 (0+7) / 4 (0+4) | 11 / 1 | 1.42 | 6 | 6.2 / 10.9 / 30.0 | 16 / 165 | 874 | 0.176 | 28 |
| S10 pin switched in the middle of a drag | 2 | 5 (5+0) / 1 (1+0) | 120 / 12 | 0.36 | 6 6 | 8.0 / 9.7 / 19.8 | 325 / 566 | 8 | 0.105 | 116 |
| S11 jaws with the body free: open the upper jaw, nothing pinned | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 2 | 4.8 / 5.2 / 14.1 | 5 / 14 | 3 | 0.255 | 0 |

6-bone tail C2:

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| G01 base pinned: tip arcs up, over the side, down | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.13 | 6 | 2.9 / 3.4 / 15.8 | 3 / 16 | 13 | 0.009 | 5 |
| G02 base pinned: curl in toward the base, then back out | 2 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.14 | 10 7 | 2.6 / 3.2 / 16.8 | 3 / 17 | 14 | 0.013 | 10 |
| G03 curl, then pin the tip and move the root | 3 | 1 (0+1) / 1 (0+1) | 15 / 4 | 0.14 | 10 3 2 | 4.7 / 6.3 / 25.7 | 15 / 26 | 14 | 0.014 | 5 |
| G04 both ends pinned: bow the middle | 3 | 1 (0+1) / 0 (0+0) | 14 / 4 | 0.34 | 11 36 30 | 3.7 / 5.1 / 25.2 | 18 / 25 | 41 | 0.014 | 7 |
| G05 middle pinned: sweep the tip, then the root | 3 | 17 (0+17) / 0 (0+0) | 41 / 13 | 0.52 | 8 7 186 | 5.2 / 6.7 / 8.3 | 7 / 8 | 213 | 0.014 | 51 |
| G06 nothing pinned: tip over, middle up, root across | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 5 9 0 | 3.3 / 3.7 / 15.2 | 4 / 15 | 9 | 0.012 | 0 |
| G07 reach past full length and back | 1 | 4 (0+4) / 5 (0+5) | 15 / 4 | 0.48 | 12 | 3.2 / 5.2 / 7.9 | 5 / 8 | 380 | 0.017 | 14 |
| G08 pin switched in the middle of a drag | 2 | 18 (1+17) / 1 (1+0) | 20 / 8 | 0.54 | 6 6 | 2.6 / 3.1 / 24.5 | 428 / 554 | 18 | 0.013 | 34 |
| G09 S curve: pin both ends, push two joints alternately | 3 | 2 (0+2) / 3 (0+3) | 16 / 5 | 0.53 | 12 158 162 | 6.8 / 9.7 / 23.9 | 18 / 43 | 181 | 0.018 | 11 |
| G10 swing the tip around a post (1.25 turns) | 1 | 10 (0+9) / 18 (0+17) | 22 / 11 | 0.14 | 14 | 3.2 / 4.4 / 26.5 | 4 / 49 | 16 | 0.006 | 94 |

3-bone arm C1 (targets in units of the chain length; many are beyond the arm's reach, hence the out-of-reach pops):

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| G01 base pinned: tip arcs up, over the side, down | 1 | 6 (0+6) / 7 (0+7) | 6 / 6 | 0.38 | 9 | 2.5 / 4.7 / 16.9 | 5 / 17 | 39 | 0.001 | 5 |
| G02 base pinned: curl in toward the base, then back out | 2 | 9 (0+9) / 3 (0+3) | 8 / 7 | 0.37 | 26 12 | 3.5 / 4.4 / 16.9 | 4 / 17 | 43 | 0.000 | 6 |
| G03 curl, then pin the tip and move the root | 3 | 10 (0+10) / 6 (0+6) | 9 / 8 | 0.36 | 29 13 6 | 4.2 / 5.3 / 33.0 | 28 / 42 | 39 | 0.000 | 20 |
| G04 both ends pinned: bow the middle | 3 | 7 (0+7) / 7 (0+7) | 6 / 6 | 0.37 | 32 81 68 | 5.2 / 7.3 / 9.0 | 7 / 9 | 89 | 0.007 | 4 |
| G05 middle pinned: sweep the tip, then the root | 3 | 19 (0+19) / 15 (0+15) | 13 / 10 | 0.40 | 19 30 171 | 5.6 / 12.3 / 21.3 | 20 / 26 | 191 | 0.006 | 7 |
| G06 nothing pinned: tip over, middle up, root across | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 9 7 0 | 4.6 / 5.1 / 38.9 | 22 / 44 | 13 | 0.004 | 4 |
| G07 reach past full length and back | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.38 | 37 | 2.2 / 3.5 / 22.9 | 4 / 23 | 311 | 0.015 | 7 |
| G08 pin switched in the middle of a drag | 2 | 20 (0+20) / 18 (0+18) | 9 / 7 | 0.42 | 17 28 | 3.5 / 9.6 / 32.1 | 504 / 606 | 125 | 0.010 | 18 |
| G09 S curve: pin both ends, push two joints alternately | 3 | 8 (0+8) / 2 (0+2) | 14 / 8 | 0.38 | 34 148 148 | 4.8 / 12.6 / 27.9 | 28 / 43 | 165 | 0.010 | 18 |
| G10 swing the tip around a post (1.25 turns) | 1 | 30 (0+30) / 28 (0+28) | 10 / 22 | 0.39 | 130 | 3.4 / 10.4 / 38.1 | 17 / 64 | 209 | 0.001 | 59 |

2-bone lamp arm C3 (rest bent 40 degrees; a ball joint map: the lamp's hinge is not known to the tool):

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| G01 base pinned: tip arcs up, over the side, down | 1 | 1 (0+1) / 0 (0+0) | 0 / 8 | 0.41 | 154 | 3.3 / 8.4 / 36.5 | 9 / 59 | 184 | 0.001 | 75 |
| G02 base pinned: curl in toward the base, then back out | 2 | 8 (0+8) / 14 (0+14) | 194 / 75 | 0.40 | 33 30 | 2.9 / 10.1 / 34.8 | 10 / 48 | 381 | 0.001 | 582 |
| G03 curl, then pin the tip and move the root | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 53 30 92 | 4.6 / 10.0 / 38.2 | 10 / 50 | 110 | 0.000 | 36 |
| G04 both ends pinned: bow the middle | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 135 135 113 | 4.0 / 11.7 / 30.9 | 29 / 38 | 156 | 0.014 | 7 |
| G05 middle pinned: sweep the tip, then the root | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 30 14 196 | 3.3 / 11.2 / 41.1 | 38 / 177 | 218 | 0.000 | 149 |
| G06 nothing pinned: tip over, middle up, root across | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.00 | 8 0 0 | 2.1 / 3.9 / 19.8 | 4 / 20 | 9 | 0.000 | 1 |
| G07 reach past full length and back | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 306 | 2.5 / 5.6 / 37.6 | 6 / 42 | 345 | 0.018 | 58 |
| G08 pin switched in the middle of a drag | 2 | 3 (0+1) / 13 (0+0) | 49 / 6 | 0.39 | 40 11 | 2.1 / 10.8 / 18.4 | 447 / 586 | 117 | 0.000 | 56 |
| G09 S curve: pin both ends, push two joints alternately | 3 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 42 169 169 | 5.3 / 9.8 / 40.2 | 30 / 40 | 188 | 0.014 | 3 |
| G10 swing the tip around a post (1.25 turns) | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.41 | 204 | 3.4 / 7.7 / 9.2 | 8 / 9 | 266 | 0.000 | 34 |

Y rig C4 (limb A = trunk, limb B = limb by the automatic map):

| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |
|---|---|---|---|---|---|---|---|---|---|---|
| Y01 root pinned: limb A tip arcs up and over | 1 | 1 (0+1) / 0 (0+0) | 363 / 100 | 0.22 | 8 | 2.7 / 3.4 / 17.2 | 3 / 17 | 19 | 0.027 | 372 |
| Y02 root pinned: limb B tip, the same moves (trunk vs limb) | 1 | 2 (2+0) / 2 (2+0) | 22 / 5 | 0.01 | 1 | 4.7 / 6.3 / 25.6 | 6 / 26 | 1 | 0.019 | 45 |
| Y03 B tip pinned: drag limb A tip | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.03 | 4 | 3.7 / 4.4 / 29.1 | 6 / 64 | 6 | 0.013 | 8 |
| Y04 A tip pinned: drag limb B tip | 1 | 0 (0+0) / 1 (1+0) | 8 / 3 | 0.04 | 0 | 7.0 / 10.3 / 35.7 | 15 / 89 | 14 | 0.026 | 31 |
| Y05 both limb tips pinned: drag the root | 1 | 0 (0+0) / 1 (0+1) | 26 / 6 | 0.93 | 17 | 7.6 / 10.5 / 43.7 | 47 / 74 | 148 | 0.011 | 64 |
| Y06 nothing pinned: limb A tip, then limb B tip, then root | 3 | 5 (1+3) / 1 (0+1) | 28 / 5 | 0.00 | 7 16 0 | 6.0 / 8.4 / 42.0 | 29 / 66 | 20 | 0.020 | 25 |
| Y07 limb A pinned: limb B tip loops, then middle joint B2 | 2 | 0 (0+0) / 0 (0+0) | 0 / 0 | 1.17 | 166 157 | 7.2 / 10.1 / 18.1 | 15 / 18 | 212 | 0.014 | 23 |
| Y08 reach past full length (limb A) and back | 1 | 0 (0+0) / 0 (0+0) | 0 / 0 | 0.71 | 14 | 2.8 / 4.4 / 12.7 | 4 / 13 | 844 | 0.032 | 11 |

Same-mouse-point and routes: `results\revisit_<S>_base.json`; pin matrix: `results\matrix_<S>_base.json` (T12, SN, C2, C1; 64 to 68 drags each, from straight and curled starts); stretch: `results\stretch_<S>_base.json` (+ `_rootsoft`); twist: `results\twist_<S>_*.json`; do-no-harm: `results\harm_<S>_base.json`; carry: `results\carry_<S>_base.json`; asymmetry of the Y: `results\asym_C4.json`.

### 3.5 Kit changes

None to the kit files. Own copies: `code_patch\check_map.py` (one line, marked VAR). The frame rule and the harness are in my scripts (`scripts\tl.py`, `auto_map2`). Findings that would need a kit change: (1) `puppet.py:318` height along `up` and `solve_puppet.py:866` division by `pin_tol`: guard with a minimum height (the bounding-box diagonal) so that a chain that lies flat does not crash; (2) `derive_stages` (`solve_puppet.py:673`): the root always in the stiffest group, ties between equal subtrees broken by order; (3) map `solver.stiffness` not used by the `puppet` preset; (4) `check_map.py` needs the biped scenarios and non-empty limb / constraint lists.

### 3.6 What got worse than on the two bipeds

- A crash where the biped worked: flat chain, `ZeroDivisionError` (needs the frame fix).
- Reach at wide angles (the base cannot swing: 0.76 L on the 3-bone arm); on the biped the trunk group exists to take that up.
- Pops near full extension (up to 137 mm / 25 degrees at 0.05 degrees off the axis) and at the start of a drag from a straight chain (7 to 13 mm for a 1.2 mm mouse move): the biped's arm has a 14 mm natural bend that avoids the singular straight pose.
- Two shapes for one mouse point (buckling, 1015 mm) on a chain with pinned ends; on the biped the trunk dominates the answer.
- Twist of 16 to 32 degrees per bone on the snake when a bone head, not a leaf, is dragged (a ball-joint orientation rule).
- Fade after switching a pin off (150 to 240 mm of creep) is larger because every joint follows the chain.
- The map's stiffness / mass inputs are not meaningful: mass comes from the mesh (taper), the table is ignored; the bell shape is a side effect of root stiffness plus mass springs.

### 3.7 What the rig description must carry for this kind of rig

1. The frame (`up` along the main axis, nonzero height) or the kit must handle flat chains (it crashes today).
2. Which end is the anchor (root) and which ends are free: default pins (none) are right for a tube, but the animator needs "pin the base" and "pin the tip" as one-click pins of the first and last joint; the automatic parts (`pin:<leaf>`) pin the last two joints of a leaf, not the root.
3. The intended style per chain (tentacle / tail / rope) as a map field, with the share group and a per-joint stiffness behind it.
4. Which of two equal branches is the trunk (or "no trunk": both limbs); for a fork like the Y, a flag "all branches are limbs".
5. Hinge or ball per joint and limits: not in plain bones (lamp C3; tested in PLAINCHAIN with the old solver, not repeated here).
6. For a chain with a bent rest pose: nothing extra found (C3 behaves like C1 within the bend).

### 3.8 Not tested

- Real IK controls, constraints, drivers, IK/FK switches (none exist on these rigs by design).
- Hinge joints and limits on the chains (the lamp as a hinge, PLAINCHAIN t7b), bone roll other than 0, rotation modes other than quaternion, keys past 180 degrees (PLAINCHAIN defects 5.3 and the lost location offset 5.1 are write-back facts of the v5.3 kit not repeated here).
- Two root bones, chains with unconnected bones, a snake whose root is the head, non-uniform scale, object scale other than 1, a chain bigger than 2.6 m after rescaling (K stayed 1 for all; the snake is 2.64 m).
- A real window, a real mouse, undo, selection.
- Reachability of every task target (reported by the miss pattern only).
- Mesh quality of the automatic weights (spheres at the bends, candy-wrapper twist visible only with a texture); the pictures show no stretched or folded mesh, all tubes stay smooth but the twist cannot be seen on a round tube.
- Timing under no other load: other jobs' jobs may have run during my "solo" run.
- The 3-bone head/jaw fork's jaws as the dragged part with the body free (only S11, one drag).
- Rest poses where the chain is not straight except C3 and C4's limbs.

## 4. Files

`rig\` (T12, SN built by `scripts\build_new.py`; C1..C4 unchanged copies; no change made to the files, no FK/IK switch exists), `maps\` (`<S>.json` automatic, `<S>__check.json` plus 3 scenarios for the checker, `<S>__tentacle.json` plus the share group), `results\`, `logs\`, `pictures\` (`tube_T12_tasks_a/b`, `tube_SN_tasks_a/b`, `tube_C2_tail_tasks`, `tube_C4_Y`, `tube_bend_T12`, `tube_bend_SN`, `tube_what_went_wrong_a/b`), `scripts\` (harness `tl.py`; tests `t_*.py`), `code_patch\check_map.py`, `launch.json` (tentacle), `launch_all.json` (all six), `run.sh`, `run_tasks_all.sh`.
