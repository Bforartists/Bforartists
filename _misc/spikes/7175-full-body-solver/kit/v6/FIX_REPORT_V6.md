# Kit v6 fix report (puppet posing research prototype)

Folder `<work>/kit/v6\`: `code\` (kit v6 = copy of `v5_3\code`, every change marked `# V6 (item N): why`), `tests\` (scripts, README.txt), `results\` (raw json / logs; `results\tuning\` = the experiments behind the choices, made on intermediate code states), `pictures\`, `window_check\` (window edition run on kit v6).

## Overview

Nine items were done in priority order, each measured before/after (v5.3 frozen kit vs v6) through the window call pattern (`tests\h6.py`, copy of `rvw.py`, every shown frame measured on the evaluated rig) or through the kit API. Results: joint limits are now a soft cost, and a pose made by hand reads exactly (read-back 0.0 mm; Rigify, Mixamo, quadruped hand-made poses all pass). The chest can be dragged with the hips pinned (1 to 2 mm of 100 mm before, 85 to 92 mm now, head follows the chest). A torso twists 36.5 to 40 deg of 40 deg by a grab point on the chest surface; the grab point is new API. The knee folds (174.5 to 114 deg). Chains reach wide angles (0.81 to 0.99 L), fade is time based and no longer thrown away at release (jump 638 to 0.2 mm), the IK foot no longer slides on a stretched leg (68.8 to 0.1 mm), the automatic map has the quadruped review's rules with settled limits, `check_map` runs on any map. **What got worse:** in-reach pops over T01-T17 rose on every biped (e.g. Rigify 60 to 95, Mixamo 59 to 87), worst in-reach pop on Rigify 68 to 109 mm, Mixamo 58 to 145 mm, dog 32 to 117 mm; the CloudRig 40 deg hand-made chest twist improved 214 to 16 mm but misses the < 2 mm target (what is left is a map/read-bone fact, not the clamp). Details below. The cause of the extra pops is the soft limit (see item 1, "what failed").

## Per rig: v5.3 vs v6, T01-T17 (84 drags = 17 tasks x routes A, B x 2-4 drags; window call pattern, 3 jobs in parallel for both kits, so timing and pop counts carry load noise, see below)

(`results\table_battery.md`, raw `results\base53\`, `results\v6\`)

| rig | kit | pops in reach (all) | worst pop mm (in reach) | pin slip max mm | miss median / max mm | unfollowed | step ms median / p95 | touch / cancel / keyed mm, keys | repeat mm |
|---|---|---|---|---|---|---|---|---|---|
| plain A | v5.3 | 89 (101) | 83 (83) | 2.63 | 2.5 / 93 | 0 | 7.7 / 17.6 | 0 / 0 / 0, 0 | 1.99 |
| plain A | v6 | 94 (102) | 83 (83) | 2.63 | 2.5 / 93 | 0 | 8.0 / 17.8 | 0 / 0 / 0, 0 | 1.03 |
| Rigify readorg | v5.3 | 60 (88) | 103 (68) | 2.63 | 5.1 / 191 | 6 | 11.0 / 21.7 | 0 / 0 / 0, 0 | 0.36 |
| Rigify readorg | v6 | 95 (117) | 214 (109) | 2.20 | 2.7 / 168 | 0 | 11.4 / 30.0 | 0 / 0 / 0, 0 | 1.27 |
| ARP | v5.3 | 64 (87) | 84 (73) | 1.68 | 3.0 / 165 | 0 | 9.8 / 19.5 | 0 / 0 / 0, 0 | 15.1 |
| ARP | v6 | 93 (124) | 92 (92) | 2.41 | 2.8 / 149 | 0 | 11.3 / 26.5 | 0 / 0 / 0, 0 | 0.10 |
| Mixamo (IK stored, keep) | v5.3 | 59 (78) | 58 (58) | 1.91 | 3.0 / 191 | 0 | 8.0 / 14.9 | 0 / 0 / 0, 0 | 0.08 |
| Mixamo | v6 | 87 (101) | 145 (145) | 2.20 | 2.8 / 170 | 0 | 8.0 / 19.5 | 0 / 0 / 0, 0 | 2.09 |
| CloudRig (stored) | v5.3 | 55 (88) | 101 (86) | 5.27 | 4.9 / 232 | 19 | 10.8 / 24.8 | 0 / 0 / 0, 0 | 0.61 |
| CloudRig | v6 | 99 (126) | 173 (71) | 2.20 | 3.7 / 170 | 16 | 10.0 / 31.3 | 0 / 0 / 0, 0 | 6.25 |
| Rig Creator | v5.3 | 78 (107) | 110 (38) | 5.32 | 5.7 / 219 | 4 | 16.9 / 31.7 | 0 / 0 / 0, 0 | 3.04 |
| Rig Creator | v6 | 83 (112) | 61 (61) | 2.01 | 4.4 / 209 | 0 | 16.6 / 37.1 | 0 / 0 / 0, 0 | 9.46 |
| Mixamo with the bow map option | v6 | 76 (135) | 174 (72) | 1.93 | 3.0 / 166 | 0 | 7.8 / 18.1 | - | - |

Dog (13 tasks, routes A, B, `dog_auto2_final` map with v5.3 / automap map with v6): pops 18 (in reach 12) to 19 (17), worst in-reach 32 to 117 mm, pin slip 0.94 to 0.94, sum of misses 2383 to 2072 mm. Tentacle / tail / arm chains (`tests\t_chain6.py`) in item 5.

Reading: do-no-harm is clean on all rigs (touch, cancel, keyed frames 0.0 mm, keys 0). Pin slip, misses and "unfollowed" improve (6 to 0, 4 to 0 on Rigify, Rig Creator). Pops in reach increase everywhere (a hand reaching its target now counts as in reach where it used to lag: lagging pops 11 to 12 / 19 to 14 hardly change, but in-reach pops grow). Pop counts move with machine load (deadline-based steps): the same Rigify subset gave 63 / 58 / 80 in-reach pops for identical code in three runs; deterministic runs (`PUPPET_BUDGET_MS=300`, `results\tuning\dfull_*`) on Rigify route A: base 24 pops / worst 57 / sum of misses 740, v6 (limit weight 3, before the later changes) 44 / 163 / 533. "Repeat" values are noisy under load (ARP v5.3 15 mm).

## Item 1: soft limits (pass, with a cost)

What changed: `puppet.py:464` `read_pose(clamp=None)` reads exactly as the rig has it (`clamp=True` = V5.3 read); `solve_puppet.py:56-58` switches `PUPPET_SOFT_LIMITS` / `PUPPET_LIMIT_W`; `:181-235` `_lim_setup/_lim_viol/_lim_cost/_lim_rows`: one-sided quadratic cost per limited coordinate (ball box, hinge range, anatomical rule) with the bounds widened to the press value, so a coordinate that starts outside may stay or come back and is charged only for going further out; no clamp, no active set (`_apply`, n_pass = 1), rows added to the normal equations (`~:562`); hinge turn composed with the part of the rotation that is out of the hinge plane (`_apply`), `skel_gen.py:169` unchanged (`clamp` kept for the old solver), `S.limit_excess()` added for reports. Map options `solver.limit_w`, `solver.limit_w_hinge`, `solver.soft_limits` (false = V5.3 clamp for that rig). Default weight 30 per rad^2 (ball and hinge).

Hand-made poses (`tests\t_soft6.py`, `results\table_soft.md`; press read gap, 150 mm hand drag miss, v5.3 to v6):

| case | v5.3 | v6 |
|---|---|---|
| Mixamo forearm 10 / 20 deg off the hinge plane: read gap | 55.0 / 109.5 mm | 0.00 / 0.00 mm (hand miss 55 / 110 to 0.4) |
| Mixamo knee twisted 10 deg, forearm twist 90 deg | 49.3, 8.0 mm | 0.00, 0.00 |
| Quadruped elbow turned back 35 / sideways 30 deg | 110.4 / 181.2 mm | 0.00 / 0.00 |
| Rigify arm 115 deg back, head 80, deep crouch (read gap of the clamped read), kick 135, wrist 100 | 0 / 0 / 126 / 329 / 46 mm | 0.0-0.06 mm; every 10 mm drag moves 9.99-10.00 mm (no freeze) |
| Rigify chest twisted 40 / 55 deg: read gap, hand miss | 57 / 211 mm, 58 / 212 | 0.00, 3.0 / 3.7 mm |
| press without move (touch) | 0.0 | 0.0 mm on every start |
| CloudRig chest twisted 40 / 55 deg (original LIKOR map) | gap 214 / 374 mm, hand miss 209 / 374 | gap 16.1 / 21.8, miss 24.4 / 40.0 mm: **target < 2 mm not met** |

CloudRig: the clamp part is gone, what remains is the rig/map fact of the CloudRig review (finding 2/3: the chest read carries the twist the read bone does not show; the new `check_map` twist test flags `CHST-Spine`, `FK-Spine` with the review's numbers 8.2 mm at 20 deg, 16.1 at 40). Fix is in the map (read bone / twist range), not the kit.

What failed / cost: soft limits give more small pops near straight limbs (the elbow may go a few degrees past straight then comes back; an in-reach pop is a frame jump over max(5x mouse, 3 mm)). Weight sweep on Rigify T02/T06/T07/T09/T12 (`results\tuning\bis_*`, noisy): weight 300 gave one 285 mm pop and a HeadTop repeat error of 62-124 mm; 3000 stiff walls made misses 3 to 8 times worse; 3 gave a repeat error up to 124 mm in one run; 30 gave repeat 1.1 mm and the best compromise, so 30 is the default. A hard limit run of the same kit (`PUPPET_SOFT_LIMITS=0`) has fewer pops but loses items 1 acceptance. The v5.4 freeze does not occur (10 mm drags from outside the limits move 9.5-10.0 mm).

## Item 2: waist, stiffness table (pass)

`solve_puppet.py:59-60,443`: while a joint of a share group is dragged the share rule is off (`PUPPET_SHARED_DRAG=noshare`, default); the dragged chest keeps its orientation hold. The CloudRig reviewer's patch (no hold, share kept, `=nohold`) was measured as well: chest reaches but tilts 40 deg and throws the head 414-503 mm. Also `DJ_EXEMPT` (`:62`, `:~955`): the dragged joint keeps its own prior instead of the group stiffness (T12 head down miss 28 to 4 mm).

Chest pulled 100 mm, hips pinned (`tests\t_trunk6.py`, `results\table_trunk.md`, chest reach / head moved mm, v5.3 to v6): plain 86/86 to 90/90; Rigify 2/2 to 90/90; ARP 1/2 to 85/85; Mixamo 1/2 to 90/90; CloudRig 1/2 to 90/90; Rig Creator 1/2 to 90/90. Sideways pull the same (91/91). Bend per spine joint e.g. Rigify 17.6, 6.0, 23.6 deg (S curve). Picture `pictures\v6_waist_bend.png` (v5.3, v6, reviewer patch).

Stiffness table: chosen = the per-joint `solver.stiffness` table is not used by the puppet preset (confirmed: the staged solver multiplies the prior of whole groups, a table multiplied on top broke chains: tube review). Instead the map may carry `solver.group_stiffness` = `{g2, g3, g4, body}` (neck+clavicles, spine, hips, body position; default 3 / 30 / 300 / 300), read in `puppet.py:384` and handed to `PuppetStaged(m_lo=...)`; `check_map` warns when the old table is present. Bow option (Mixamo, feet pinned, head 350 forward / 300 down): default spine 4.1 x 3 deg, neck 34 deg; map with `hold_orientation: []` and `group_stiffness {30, 10, 30, 300}`: spine 10.2 x 3, neck 10, pelvis tilt 6 deg, hips back 64 mm. Not made default: T01-T17 on Mixamo with that map has 76 in-reach pops (vs 87) but 37 out-of-reach and worst in-reach 72 (vs 145), mixed, and the T11/T12 effect the Mixamo reviewer saw (neck head-down miss) was not isolated; left as a map option.

## Item 3: torso twist and grab point (pass for the chest and the nose, shoulder measured)

Grab point API (below). `solve_puppet.py:238,409,443,~623` drag target may be a point attached to a bone; no orientation hold on a grabbed bone, share rule kept so the twist is shared. Twist is cheap only while a grab or a shoulder is dragged (`TWIST_K` 0.05 spine, 0.15 neck and head, upright bones only; `inner(dj, tw)`, `:900`): with the ease on for every drag T12 got 163 mm pops. `FRAME_CARRY_LIMB_ROOT` (`:786`): other limbs and head ride in the chest frame when a shoulder is dragged.

| task (hips pinned) | v5.3 | v6 |
|---|---|---|
| chest twist +-40 deg by a grab point 120 mm off the axis (front of chest), reached twist | not possible | plain 40.0, Rigify 36.5, ARP 36.6, Mixamo 36.5, CloudRig 36.5, Rig Creator 36.5 deg; arm local rotation change 0.0-0.1 deg; hips moved 0.0 mm; hand carried 460-540 mm (rigid carry), largest frame 17.6-24 mm |
| shoulder pulled back 120 mm (joint drag): chest twist | 6-13 deg | 25.6-28.9 deg; arm local change 23-27 deg, free hand carried 330-350 mm |
| head turned +-40 by grabbing the nose (feet and hips pinned) | not possible | head turn 30.1 (plain, Mixamo) to 33.5 deg (Rigify, ARP, CloudRig, Rig Creator), arms 0 |
| forearm roll 60 by a point 40 mm off the axis, elbow and wrist position pinned | not possible | plain (ball elbow) 58.2 deg, elbow and wrist 0.0 mm; hinge elbows read 56.9-57.3 deg (measured on the rig, the hinge model itself has no roll dof: treat as "not guaranteed") |

Pops: largest single frame during the twist 17.6-24 mm for a 40 deg sweep; `unfollowed` 0. Pictures `pictures\v6_torso_twist_grab.png`.

### Grab point API

```python
R = pp.Rig(map_path, tmp); solver = R.make_solver("puppet")          # grab needs the puppet preset
pose = R.read_pose()[0]
off  = R.grab_from_world(pose, "spine3", hit_point_world)             # offset in the BONE's frame (puppet units); joint = name or index
sess = pp.DragSession(R, solver, "keep", pinned=[]).press(pose.copy(), R.S.idx["spine3"],
           pin_specs=[dict(joint="hips", kind="both")], locks=[], authored=False, grab=off)
sess.step(mouse_world_point)        # where the grabbed point should go (scene units)
sess.dragged_world()                # the grab point now (scene units); R.grab_world(pose, joint, off) for any pose
sess.release()
```
`grab=None` (default) = the joint itself, existing calls unchanged.

## Item 4: knee (pass)

`solve_puppet.py:855` (`MID_CARRY`): a dragged knee or elbow keeps the springs of the joints below it, carried. Knee dragged up/forward with the other foot pinned, interior angle: 174.5 to 114.0 deg on Rigify, Mixamo, CloudRig, 113.9 on ARP (the Mixamo review's 114), plain 102; frames over 12 mm 32 to 24, largest frame 47 to 22 mm. T14 / T15 unchanged in the battery. `check_map.py:65`: warning "joint X is straight at rest, give it a small bend" (threshold 3 deg, tested with 7 deg on Mixamo). No bend direction is guessed. Picture `pictures\v6_knee_fold.png`.

## Item 5: chains (pass)

`puppet.py:277,323` size guard; `solve_puppet.py:774-782` equal branches at the root: root alone is trunk, no neck group, branches are limbs; no limb found: root joins the normal group (g3); `puppet.py:41,~395` mass springs 0.3 on chains (`solver.spring`). Tube T12 (v5.3 with the reviewer's tilted map, v6 with the plain automatic map, up +Z):

| case | v5.3 | v6 |
|---|---|---|
| T12 tip to 0.5 L at 90 deg: largest bend deg / spread / miss | 35.4 / 12.9 / 12.3 mm | 30.2 / 10.4 / 3.9 mm (bell flatter, not flat) |
| T12 wide pull 1.5 L at 90: reach, angle off | 0.949 L, 4.8 deg | 0.998 L, 1.2 deg |
| C1 arm chain wide pull: reach, angle off | 0.813 L, 23.6 deg | 0.990 L, 4.0 deg |
| C2 tail wide pull | 0.878 L, 9.1 deg | 0.988 L, 2.6 deg |
| C4 Y, tip A3 vs tip B3 bends (0.5 L at 90) | 74.8 / 64.9 / 35.7 vs 103.5 / 12.3 / 86.1 (asymmetric) | 103.8 / 12.6 / 86.0 vs 103.5 / 12.3 / 86.1 |

Flat chain no longer crashes with the automatic map. Pops on the 1.5 L pull remain (T12 34 vs 30). Spring 0.1 / 0.2 gave a slightly flatter bend (spread 8.9 / 9.7) with the same pops; 0.3 kept (the tube reviewer saw more pops at 0). Picture `pictures\v6_tentacle_bend.png`.

## Item 6: unpin fade (pass)

`puppet.py:70,1321-1330,1509`: fade is time based (`FADE_MS` 700, two decades in the first quarter, `DragSession.clock_fn`, default `time.perf_counter`), `release()` freezes the fade where the last shown frame was instead of dropping it. Tentacle, pin off, release after the wait (jump at release mm, wait 0 / 150 / 300 ms): T12 637.8 / 417.2 / 74.3 to 0.2 / 2.0 / 18.2; C2 135.7 / 53.2 / 20.9 to 0.0 / 0.2 / 0.8; C1 36.1 / 11.2 / 3.5 to 0.0 / 0.1 / 0.0. Plain biped 6 mm variants (`results\fade6f`, v5.3 `results\tuning\fade53`): see json. Window test 17 counts 84-106 solving calls to the end of the fade instead of 34 (headless calls take ~7 ms, in a window ~25 calls).

## Item 7: IK foot lever, "could not follow" (pass)

`puppet.py:671,737` lever from the rig's own joint at press; `:927,1505` compare relative to the press offset. Rigify IK, foot pulled 0 / 50 / 100 / 150 mm, hips 100 mm down, feet pinned by location: pinned foot slide 0.1 / 22.6 / 45.7 / 68.8 mm to 0.1 / 0.3 / 0.1 / 0.1 mm. Unfollowed lines over T01-T17 on Rigify 6 to 0, Rig Creator 4 to 0; the stretched IK shin remains listed (123-197 mm, real).

## Item 8: automatic map (partial)

`automap.py` = `auto_map2.py` rules, entry `automap.auto_map(arm, mesh_names, subject)` (same call as `plain5.auto_map`). Limits settled to spine 50, girdle 90, limb root (176, 96, 96), end (120, 68, 68) deg (quadruped values were 20 / 30 / (110, 60, 60) / (80, 45, 45)). Plain biped sideways hips cases (miss mm, old plain5 map v5.3 / auto2 final numbers on v6 with soft limits and the quadruped numbers / new numbers): T16 26, 39 / 148, 179 / 26, 43; C1 26 / 120 / 26; C5 14 / 72 / 8; T03 6, 6, 2 unchanged. So soft limits alone did not resolve it, wider numbers did. The dog with the new map: structure identical to the hand-checked auto2 map (36 joints, same stages), but pops 18 to 19 and worst in-reach 32 to 117 mm (item 1 cost; the quadruped numbers were not re-tuned). Second carrier at the hips for tails with "hang": not done, open.

## Item 9: `check_map.py` (pass)

Runs on maps without scenarios, limbs or biped roles (tube T12, dog: no problems, no crash); added `straight_at_rest`, `twist_check` (twistchk.py), `roundtrip_check` (rtcheck.py), warning for the unused stiffness table; `run()` snapshots every pose channel and property and restores them (`restored: true` on all runs, the file on disk md5 unchanged, `results\check\`). Results: Rigify, Mixamo, dog, tube pass; CloudRig fails the twist test on `HipsLower-Spine`, `FK-Spine` and the round trip (18-22 mm, same as the reviews) and shows the three known problems.

## What a window must change

Nothing for compatibility: the unchanged `v5_6_window\tests_headless.py` + `puppet_window.py` run on kit v6 (`window_check\code`, `window_check\out`; plain and Rigify, no errors; toggles 0.0 mm, cancel 0.0, autokey 220 / 227 keys, return error 0.002 / 0.203 mm, same as v5.3). The window's press offset code (`puppet_window.py:85,141,252,793`) now stays at zero (harmless). To use the new features: `puppet_window.py:99` pass `grab=` to `sess.press`, `:440` take `d.sess.dragged_world()` for the picked point, `window_setup.py:47-56` call `automap.auto_map` instead of `plain5.auto_map`; for a different fade nothing (clock default).

## Not tested

A real window (picking a skin point, overlay), GPU; tube blind tasks (8 tasks x 2 routes) and the snake / SN tube; Rigify IK-stored and CloudRig FK copy poses; the grab point on ARP IK / Rig Creator; second carrier (open); mesh on the dog after the map change; the user's rigs; a different machine load for the pop numbers; reading from a "better" CloudRig bone (map side).

## Open questions

1. Are the extra in-reach pops (limit weight 30) acceptable for the soft limit, or should hinge limits be stiffer for straight elbows? 2. Make the bow map option default? 3. Hinge elbows have no roll dof: add a twist dof for forearms?
