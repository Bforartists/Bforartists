# Kit v6.1 fix report (puppet posing research prototype)

Folder `<work>/kit/v6_1\`: `code\` (kit v6.1 = copy of `v6\review\code_patch`, i.e. kit v6 + the reviewer's "stops" patch, plus the changes below, each marked `# V61 (item N): why`; SHA-256 of the four changed files in `code\V61_SHA256.txt`), `tests\` (scripts; the deterministic harness `dh.py` and friends copied from the review and re-pointed to this folder, new: `tw_cases.py`, `tc.sh`, `twsuite.sh`, `w.sh`, `fade.sh`, `chk.sh`, `dog.sh`, `plainauto.sh`, `table61.py`, `tables61.py`, `draw61.py`, `window_check\`), `results\` (raw json / logs / tables, diffs `diff_v61_vs_patch.diff` and `diff_v61_vs_v6.diff`), `pictures\`. Nothing outside `v6_1\` was written; no process I did not start was touched; headless only.

## Overview

| item | result |
|---|---|
| 1 patch reproduces the review | PASS: every number of the review table, to the last digit (below) |
| 2 straight sideways pull twists, hips pinned | PASS: twist 50 deg (was 2 to 15), lean 3-4 deg (was 45-50), head travel 41-59 mm (was 518-670), largest sample 29-32 mm (was 58-72). Cost: the point stays 61-65 mm short of the mouse (was 34-42) |
| 3 hips dragged with chest pinned | PASS: hips move 83-88 mm of 100 (was 1.3-1.9) on all six bipeds; feet-pinned variant 32-34 mm of 60 |
| 4 chest pull, hips pinned: no S curve | PASS on the stated numbers (same sign, even, no counter bend); open question: the head now travels 258-340 mm for a 100 mm chest pull (was 85-90), see below |
| 5 release 100 ms into an unpin fade | PASS: release jump 0.00-0.28 mm (was 31.6 plain, 8.6 Rigify, v6 65.4) |
| 6 automap midline | PASS: bare Mixamo at x = 4.5 m maps identically to a copy at x = 0. Limit numbers re-tuned: no change is better (sweep below) |
| 7 check_map limb roll test | PASS: fails Rigify DEF-read (17.2 deg, 8.8 / 58.1 mm), Rig Creator `rc_spine1` and `rc_deformread` (8.6 / 11.2 deg, 3.9 / 37.9 mm); passes Rigify readorg, ARP, Mixamo, Rig Creator `rc_read`. No false alarm; `restored: true` on all |
| 8 T07 hand to floor reach | NOT DONE (left, 111 mm short on Rigify): the cheap candidate reaches (15 mm) but costs pops on three rigs (70 to 74, 66 to 68, 53 to 60). Kept as a switch, off |
| 9 snake | PARTIAL: bend miss 22.8 to 6.8 mm, wide-pull reach 0.969 to 0.999 L; the 39 pops on the wide pull are unchanged and the largest frame of that pull rose 154 to 185 mm |

Battery T01-T17 (84 drags per rig, deterministic harness): **v6.1 is bit-identical to v6 + patch on all six rigs** (in-reach pops, worst pop, slip, miss, unfollowed, GN iterations). The items change only the cases they target. Where a count rose: plain C5 (chest arc sideways, hips + feet pinned) 0 to 1 in-reach pop of 5.6 mm (the chest now follows: tilt 0 to 35 deg), dog Q11A one more out-of-reach pop of 3.1 mm (dog in-reach pops stay 10, worst 20.0 mm). Both come from item 4.

## Per-rig table (T01-T17, 84 drags, deterministic budgeted harness, simulated clock; `tests\table61.py`, raw `results\bud_final\`, v5.3 / v6 / patch from `v6\review\out\bud_*`)

| rig | kit | in-reach pops (all) | worst in-reach pop mm | pin slip max mm | miss median mm | unfollowed | GN iterations | step ms median / p95 (sim) |
|---|---|---|---|---|---|---|---|---|
| plain | v5.3 | 94 (105) | 288 | 2.63 | 2.5 | 0 | 31975 | 5.4 / 10.5 |
| plain | v6 | 96 (105) | 288 | 2.63 | 2.5 | 0 | 32362 | 5.4 / 10.7 |
| plain | v6+patch | 96 (105) | 288 | 2.63 | 2.5 | 0 | 32362 | 5.4 / 10.7 |
| plain | v6.1 | 96 (105) | 288 | 2.63 | 2.5 | 0 | 32362 | 5.4 / 10.7 |
| rigify | v5.3 | 57 (83) | 61 | 3.28 | 5.0 | 6 | 35066 | 8.3 / 11.9 |
| rigify | v6 | 91 (117) | 113 | 2.20 | 2.7 | 0 | 44399 | 8.6 / 15.8 |
| rigify | v6+patch | 70 (94) | 70 | 3.07 | 4.1 | 0 | 34534 | 8.3 / 12.4 |
| rigify | v6.1 | 70 (94) | 70 | 3.07 | 4.1 | 0 | 34534 | 8.3 / 12.4 |
| arp | v5.3 | 63 (83) | 73 | 1.69 | 3.0 | 0 | 32573 | 6.4 / 10.6 |
| arp | v6 | 86 (103) | 65 | 2.41 | 2.8 | 0 | 42495 | 7.4 / 13.7 |
| arp | v6+patch | 66 (93) | 74 | 1.69 | 3.0 | 0 | 31744 | 6.3 / 10.6 |
| arp | v6.1 | 66 (93) | 74 | 1.69 | 3.0 | 0 | 31744 | 6.3 / 10.6 |
| mixamo | v5.3 | 59 (79) | 70 | 1.91 | 3.1 | 0 | 32113 | 4.3 / 7.8 |
| mixamo | v6 | 93 (112) | 101 | 2.20 | 2.8 | 0 | 40941 | 5.5 / 11.3 |
| mixamo | v6+patch | 62 (83) | 78 | 1.91 | 3.1 | 0 | 31174 | 4.3 / 8.0 |
| mixamo | v6.1 | 62 (83) | 78 | 1.91 | 3.1 | 0 | 31174 | 4.3 / 8.0 |
| cloudrig | v5.3 | 53 (82) | 62 | 4.71 | 4.9 | 17 | 36636 | 6.3 / 10.9 |
| cloudrig | v6 | 88 (111) | 112 | 2.20 | 3.7 | 16 | 43027 | 6.6 / 14.2 |
| cloudrig | v6+patch | 53 (84) | 74 | 4.83 | 4.2 | 15 | 36057 | 6.6 / 11.0 |
| cloudrig | v6.1 | 53 (84) | 74 | 4.83 | 4.2 | 15 | 36057 | 6.6 / 11.0 |
| rigcreator | v5.3 | 85 (99) | 44 | 5.41 | 5.4 | 4 | 33976 | 4.6 / 8.6 |
| rigcreator | v6 | 108 (134) | 76 | 2.01 | 4.4 | 0 | 43472 | 6.1 / 11.5 |
| rigcreator | v6+patch | 86 (99) | 44 | 1.99 | 5.0 | 0 | 32879 | 4.6 / 8.6 |
| rigcreator | v6.1 | 86 (99) | 44 | 1.99 | 5.0 | 0 | 32879 | 4.6 / 8.6 |

Window pattern on the wall clock (`dh.py clock=real`, run alone, one rig after the other, tasks + harm; `results\real_final\`, `tests\sumreal61.py`). v5.3 / v6 / patch from the review (`v6\review\out\table_real.md`). Pop counts move with machine load on a wall clock (the review's own repeat of identical code differs by several), so the deterministic table above is the one to compare:

| rig | in-reach pops (all) v5.3 / v6 / patch / **v6.1** | worst in-reach mm v5.3 / v6 / patch / **v6.1** | step ms median / p95, **v6.1** (patch) | touch / cancel / keyed mm, keys | repeat mm v6.1 (patch) |
|---|---|---|---|---|---|
| plain | - / - / - / **95 (108)** | - / - / - / **83** | 7.8 / 17.3 | 0.00 / 0.00 / 0.00, 0 | 0.10 |
| rigify | 58 / 96 / 68 / **69 (90)** | 70 / 88 / 51 / **85** | 11.3 / 22.2 (11.4 / 23.5) | 0.00 / 0.00 / 0.00, 0 | 0.20 (0.47) |
| mixamo | 59 / 96 / 65 / **61 (80)** | 60 / 101 / 79 / **81** | 8.3 / 16.0 (8.4 / 16.2) | 0.00 / 0.00 / 0.00, 0 | 0.24 (0.16) |
| cloudrig | 55 / 91 / 56 / **57 (90)** | 90 / 125 / 71 / **86** | 9.7 / 23.5 (10.1 / 25.1) | 0.00 / 0.00 / 0.00, 0 | 1.03 (4.73) |
| arp | 65 / 89 / 61 / **64 (99)** | 73 / 199 / 74 / **78** | 10.3 / 20.0 (10.7 / 21.5) | 0.00 / 0.00 / 0.00, 0 | 15.40 (15.07) |
| rigcreator | - / - / - / **83 (101)** | - / - / - / **128** | 15.9 / 29.2 | 0.00 / 0.00 / 0.00, 0 | 1.87 |

Do no harm holds on the wall clock: touch, cancel, keyed frames 0.00 mm and 0 keys on all six. The ARP repeat 15.4 mm is the load dependent number the review already saw on the patch (15.1) and on v5.3 in the builder's run; not a v6.1 change (deterministic repeat is 0). Rig Creator worst in-reach 128 mm on the wall clock vs 44 mm deterministic: the one wall-clock outlier, not seen in the deterministic run (same code, bit-identical there).

## Item 1: the patch reproduces the review (pass)

Copy = `v6\review\code_patch` (`LIMIT_MODE = "stops"`, `solve_puppet.py:58,184-228`, map option `puppet.py` `solver.limit_mode`). Deterministic budgeted harness, in-reach pops: Rigify 70, ARP 66, Mixamo 62, CloudRig 53, Rig Creator 86 (review: 70 / 66 / 62 / 53 / 86); worst pops 70 / 74 / 78 / 74 / 44; pin slip 3.07 / 1.69 / 1.91 / 4.83 / 1.99; GN iterations 34534 / 31744 / 31174 / 36057 / 32879: all as in the review table. Hand-made poses (`tests\acc.py`, results `results\acc\`): read gap 0.00 mm on Mixamo forearm 10 / 20 deg off its plane, knee twisted, forearm twist 90, elbow hyper 60; Rigify arm back 115, head 80, wrist 100, chest twist 40 / 55, plain forearm roll 60, chest twist 55; deep crouch 0.06 and kick 0.01 mm. Touch writes 0.00 mm everywhere. 10 mm drag moves 9.71-10.00 mm (chest twist 55: 9.71, 40: 9.82). 150 mm hand drag miss 0.29-0.68 mm, Rigify chest twist 40 / 55: 4.91 / 3.70 mm. Deep crouch hips-down miss 99.4, kick 76.2 (review: same). (The Mixamo hand-made starts need the FK copy `mixamo__biped_light_FK.blend`; on the IK-stored file the control names do not exist and every row is the rest pose.)

## Item 2: straight sideways pull of an off-axis chest point (pass, with a cost)

Cause (measured, not the suspected prior): `PUPPET_SHARE_W=0` (no share rule) already twists (45 deg); the twist weight `TWIST_K` makes no difference (0.001, 1.0 give the same lean). The objective itself prefers lean: the target of a straight 150 mm pull lies 192 mm from the spine axis, the point swings on a circle of 120 mm, so twist alone can only close it to 72 mm; lean closes it, and the equal-bend share rule gives lean three joints at once. A 150 mm pull costs 30 x 0.15^2 = 0.68 of drag cost, lean 60 deg costs 0.03 of prior: lean wins. The trace shows twist rising to 6 deg then unwinding as lean takes over (miss 10 to 34 mm).

Change: `solve_puppet.py:67-70` (constants `GRAB_BEND_K` 100, `GRAB_TAN_LO/HI` 0.70 / 0.90, `GRAB_R0`), `:1034-1043` (PuppetStaged.solve: when a grab point on a spine joint that is in a share group is pulled mostly along the tangent of its swing circle, i.e. cos(angle) between the pull and the tangent from 0.70 to 0.90 (smoothstep), and the point is more than 3-6 % of the body height off the axis, the BEND part of the spine prior is multiplied by 100; the twist part keeps `TWIST_K`), `:187,328,743,429` (per-solve `bend_k` in the inner solver: prior cost and Hessian block `diag(bk, tk, bk)`). Depends only on press pose and target, so it is continuous (no pop at a switch); a pull that is not along the tangent (up, forward, back) is untouched.

Hips pinned, skin point 120 mm in front of the spine pulled straight sideways 150 mm, before = v6+patch, after = v6.1 (`results\tables61.md`, `tests\tw_cases.py`, pictures `v61_1_twist_by_straight_pull.png`):

| rig | twist before / after deg | lean before / after deg | twist per spine joint after | miss mm b/a | head travel mm b/a | hands relative to chest mm | hips slip mm b/a | largest sample mm b/a |
|---|---|---|---|---|---|---|---|---|
| plain | 50.3 / 50.3 | 7.6 / 7.6 | -3.1/-3.5/-43.7 | 3.3 / 3.3 | 48 / 48 | 0.0, 0.0 | 0.03 / 0.03 | 32.9 / 32.9 |
| rigify | 2.0 / 50.3 | 50.0 / 4.0 | -16.8/-16.8/-16.8 | 33.6 / 61.3 | 604 / 54 | 0.0, 0.0 | 0.34 / 0.61 | 71.5 / 31.5 |
| arp | 14.6 / 50.3 | 44.9 / 2.8 | -25.1/0.0/-25.1 | 41.7 / 64.8 | 542 / 41 | 0.0, 0.0 | 0.42 / 0.65 | 58.4 / 31.6 |
| mixamo | 1.9 / 50.3 | 50.0 / 4.0 | -16.8/-16.8/-16.8 | 33.6 / 61.3 | 670 / 59 | 0.0, 0.0 | 0.34 / 0.61 | 71.4 / 31.5 |
| cloudrig | 8.0 / 50.0 | 44.7 / 3.6 | -25.0/0.0/-25.0 | 35.2 / 62.2 | 518 / 50 | 0.0, 0.0 | 0.35 / 0.62 | 59.8 / 31.6 |
| rigcreator | 2.0 / 50.3 | 50.0 / 4.0 | -16.8/-16.8/-16.8 | 33.6 / 61.3 | 604 / 54 | 0.0, 0.0 | 0.34 / 0.61 | 66.8 / 29.3 |

Twist is shared evenly over the spine joints that carry it (ARP and CloudRig have two, the middle one is the unused slot). Hands and head ride rigidly in the chest frame (0.0 mm relative). Plain is unchanged by design: its spine joints are independent (no share group), it already twisted 50 deg with 7.6 deg lean and reached the mouse (3.3 mm); the stiffening there cost reach (miss 57 mm) for no gain, so it is only applied with a share group (`:1035`).

Length sweep (v6.1, hips pinned, twist total / lean total deg / miss mm; `results\tables61.md`): 20 mm pull: 9.4 / 0.3 / 1.4 (Rigify); 50 mm: 22.5 / 0.8 / 8.4; 100 mm: 39.4 / 2.1 / 30.5; 150 mm: 50.3 / 4.0 / 61.3 (small pulls give small motion: 20 mm of mouse is 9 deg). Feet pinned 150 mm: twist 49.7, lean 1.2, miss 3.4, hips slide 69 mm (before 43 deg, 64.5 mm: same behaviour, unchanged in kind). Arc 40 deg, hips pinned: twist 39.9, lean 1.1, miss 0.7, head 2.4 mm (before 38.7 / 0.3 / 0.9 / 14.0): arcs unchanged. Touch with a grab: 0.0 mm, 0 keys on all six. Grab 5 mm: miss 0.1 mm, largest sample 11.9-12.8 mm (as before 11.3-12.3).

What failed or was left: (a) the point is 61-65 mm short of the mouse at 150 mm: the mouse is not reachable by a twist; this is the intended trade, the animator sees the skin point swing round while the mouse goes straight. (b) A straight pull BACK through the spine axis (150 mm, hips pinned) is not changed: ARP / Mixamo / CloudRig / Rig Creator still have one sample jump of 744 / 944 / 744 / 911 mm (the solve flips about the axis; same numbers before). A forward or upward pull of the chest point leans (miss 78-122 mm, out of reach). Not fixed, not asked, but it will be seen in a window.

## Item 3: hips dragged with the chest pinned (pass)

Cause: the share rule (equal spine bends) plus both orientation holds (hips, pinned chest) allow only "no bend". `solve_puppet.py:71` (`HIPS_NOSHARE`), `:481` (rule off for this solve), kw at `:1086` (`no_share`: dragged joint in the hips group AND a spine joint pinned; with hips + hands pinned and no spine pin the rule stays: switching it off there made the CloudRig hands slip 10-16 mm, T03 / T16 slip 0.3 to 10.6 mm, found and fixed on the first battery).

Hips 100 mm forward, chest (position + orientation) pinned (`results\w_final3.txt`, picture `v61_2_hips_drag_chest_pinned.png`): hips moved before / after: plain 87.7 / 87.7 (plain was already free), Rigify 1.9 / 87.7, ARP 1.3 / 83.1, Mixamo 1.9 / 87.7, CloudRig 1.9 / 87.7, Rig Creator 1.9 / 87.7 mm; miss 18-23 mm; pin slip 0.18-0.23 mm; spine bends +19.9 / +0.5 / -20.4 deg (Rigify; the two bends that cancel at the pinned chest), largest sample 4.4-4.6 mm. Sideways 100 mm: 86.9 mm (ARP 82.0). Hips 100 mm back: 86.1. Chest + feet pinned, hips 60 mm forward (feet variant): 32.0-33.9 mm, miss 26-28, pin slip 1.4 mm. Hips straight down 60 mm with chest + feet pinned: 1.4 mm (miss 59): physically blocked (the spine length is fixed). Hips dragged with the head pinned: 98 mm already before. Hips with chest + feet pinned, back-down (W6): 1.6 to 35.7 mm.

## Item 4: chest pull, hips pinned: no S curve (pass on the stated numbers, one open question)

Cause (measured): not the share rule. The dragged chest joint kept a world-orientation hold at weight 300 (`hold_w`), so the lower spine bends one way and the chest joint cancels it. Any hold weight from 0.003 up brings the counter bend back (0.003: +11.8, 0.03: +21.5, 300: +23.6 deg); with no hold it is 0. Change: `solve_puppet.py:72-73,75` (`CHEST_HOLD_W` 0, `CHEST_SHARE` 1, `CHEST_ALWAYS` 0), `:475-477` (hold weight of the dragged spine joint), `:480-486` (the joints below the dragged one keep the share rule among themselves), kw `chest_free` at `:1086`: applied when a spine joint is dragged AND the hips are pinned (the case asked for). With feet pinned only (T11, W3) V6 behaviour stays: the all-cases variant (`PUPPET_CHEST_ALWAYS=1`) adds one in-reach pop of 0-3 mm on ARP and Rig Creator in T11A, so it is off.

Chest 100 mm forward, hips pinned, bend per spine joint (deg, forward) before -> after (picture `v61_3_waist_bend_share.png`): Rigify / Mixamo / Rig Creator +17.6 / +6.0 / -23.6 -> +13.5 / +13.5 / 0.0; ARP +24 / 0 / -24 -> +24 / 0 / 0; CloudRig +20.6 / 0 / -20.6 -> +20.6 / 0 / 0; plain +17.6 / +6.0 / -23.6 -> +17.5 / +6.2 / 0.0. Same sign, even over the joints that can move the chest (the chest joint itself adds nothing: its own turn does not move its own position). Chest reach miss 22-27 -> 22-27 mm (Rigify 22.3 -> 23.9).

Open question: the head still rides rigidly in the chest frame (0.0 mm relative), but the torso now tilts 27 deg like a bow, so the head travels 258-340 mm for a 100 mm chest pull (before 85-90 mm, the S curve held the head level) and the largest single sample is 13.8-18.4 mm (before 4.4-4.8). If the animator should keep a head that moves only as much as the chest, the dial is `CHEST_HOLD_W` between 0 (bow) and 300 (S curve), e.g. 0.003 gives +11.8 deg counter bend and 187 mm head travel; I chose 0 because "same sign" was the stated target. Sideways chest dot with hips pinned (G3) changed the same way (head 110 -> 437 mm on Rigify).

## Item 5: release 100 ms into an unpin fade (pass)

`puppet.py:71` (`FADE_RELEASE`, default "shown"), `:1516` (release): while a fade is in progress `release()` freezes it and writes the pose that was last shown instead of running the tight solve of the newest target (that solve was the jump: the fade problem changes at every call, so the shown pose is always a little behind its minimiser). Harness `dh.py fade`, variant release 100 ms into the fade, simulated clock (`results\fade_a` = before on the same code, `results\fade_final`), release jump mm (before -> after):

| case | plain | Rigify |
|---|---|---|
| out of reach, Hips both | 2.69 -> 0.0 | 2.13 -> 0.22 |
| out of reach, Hips loc | 2.75 -> 0.0 | 3.97 -> 0.0 |
| out of reach, LeftHand both | **31.6 -> 0.0** | 0.0 -> 0.0 |
| out of reach, Spine1 loc | 6.56 -> 0.0 | 2.06 -> 0.23 |
| out of reach, LeftLeg loc | 0.0 -> 0.0 | **8.57 -> 0.28** |
| in reach, all five | 0.0-1.6 -> 0.0 | 0.19-0.73 -> 0.0-0.08 |

(v6 itself: 65.4 mm Rigify hips loc, review.) The WYSIWYG release is less converged: miss at release plain LeftHand out of reach 144.8 -> 153.9 mm, the other cases equal. Cancel during a fade stays 0.0 mm. The window v5.7 test 17 calls-until-faded moved by 1-6 calls only (timing).

## Item 6: automap midline and the widened limit numbers (pass)

`automap.py:80-81` (midline x = x of the root joint, the bounding box centre when the root is more than 5 % of the size away from it), `:115` (midline child), `:167` (mirror test about the midline), `:177` (tail class). Bare Mixamo skeleton at x = 4.5 m (`mixamo__biped_light_BARE_skeleton.blend`): before 30 joints, 25 ball + 5 tip, g2 = LeftShoulder / LeftArm / LeftForeArm, the Neck a limb, no hinges; after 30 joints, 19 ball + 6 hinge + 5 tip, g2 = Neck / both shoulders, four limbs; the map equals the review's x = 0 copy in joints, parents, kinds, boxes, roles, frame, size, fk, limbs, pins (`results\automap`). The maps of dog, plain A, T12, C1, C2, C4, SN are byte-identical before and after (only the bare file changes).

Limit numbers, stops patch, dog (13 tasks x routes A, B = 72 drags, `qvw_det.py`, deterministic) and plain biped sideways-hips cases (automap, T03, T16, C1, C5; `PUPPET_AUTO_LIM` multipliers per class, `results\dog\dl_*`, `results\pl_*`); dog in-reach pops / worst mm / sum of misses mm; plain T16 miss drag 2 / C1 miss:

| numbers (class multipliers) | dog | plain T16 / C1 miss mm |
|---|---|---|
| current (spine 50, girdle 90, limb root 176/96/96, end 120/68/68) | 10 / 20.0 / 2077 | 43.7 / 25.6 |
| spine x0.7 | 10 / 20.0 / 2150 | 58.0 / 37.6 |
| girdle x0.67 | 10 / 20.0 / 2077 | 53.5 / 32.1 |
| limb root x0.7, end x0.75 | 10 / 20.0 / 2077 | 43.7 / 25.6 |
| all four narrowed | 10 / 20.0 / 2150 | 67.3 / 46.6 |
| limb root x0.6, end x0.65 | 11 / **58.3** / 2090 | 43.7 / 25.6 |
| limb root x0.5, end x0.5 | 12 / 20.0 / 2154 | 43.7 / 25.6 |
| limb root x1.15, end x1.15 | 10 / 20.0 / 2077 | 43.7 / 25.6 |
| spine x1.2, girdle x1.2 | 10 / 20.0 / 2049 | 38.6 / 25.6 |
| spine x1.4, girdle x1.4 | 10 / 20.0 / 2034 | 38.6 / 25.6 |

Result: no change. Narrowing the spine or girdle makes the plain sideways-hips cases worse; narrowing the limb numbers below x0.7 makes the dog worse (hind leg, Q12 58 mm pop at x0.6); widening helps neither the dog's pops nor by much anything else (plain T16 43.7 -> 38.6 mm, dog miss sum -2 %) and accepts more of the absurd poses the review listed. The current numbers are the best compromise with the stops patch. Dog with the current numbers: 10 in-reach pops (13 -> 14 total, item 4), worst 20.0 mm, slip 0.94, 0 unfollowed (review: 10 / 20.0 / 0.94); plain T03 1.7-6.2, T16 25.6 / 43.7, C1 25.6, C5 7.9 mm (v6: 26 / 43 / 26 / 8).

## Item 7: `check_map` limb roll read-back test (pass)

`check_map.py:124` (`limb_roll_check`), `:337-342` (in `_run`, result `limb_roll`, failures go to `problems`, trunk rotation errors that move nothing go to `notes`). Every FK control of the map is turned alone 0.3 rad about each axis of its joint (hinge axis for hinges), the pose is written with `fit()` and the rig's joint rotations are compared with the written ones (the existing round trip compares the rig with the press read of the same bones, so a self-consistent wrong read passes it). FAIL when a joint ends more than 1 mm from the clamped press read, or a limb joint rotation is off by more than 2 deg; a trunk rotation error that moves nothing (half-way spine twist) is a note only (the trunk twist check covers it). `results\chk\f_*\check_map.json`, `tests\chksum.py`:

| map | limb_roll | fails |
|---|---|---|
| Rigify DEF-read (`rigify__biped_light.json`) | **FAIL** | upper_arm_fk L/R 17.2 deg, 8.75 mm; thigh_fk L/R 17.2 deg, 58.1 mm |
| Rig Creator `rc_spine1` | **FAIL** | fk_arm L/R.001 8.6 deg, 3.9 mm; fk_leg L/R.001 11.2 deg, 37.8-37.9 mm |
| Rig Creator deform-read (`rc_deformread`) | **FAIL** | same four controls |
| Rigify readorg | PASS | |
| Rig Creator `rc_read` | PASS | |
| ARP (`arp_light_fk_ankle80`) | PASS | |
| Mixamo (`mixamo_puppet`) | PASS | |
| CloudRig LIKOR / LIKORch_tw / LIKORfix | FAIL | trunk controls HipsLower-Spine, FK-Spine 8.6 deg, 2.8-14 mm (the known CloudRig read bone fault; the existing twist check flags the same controls) |
| Rig Creator `rc_fixspine` | FAIL | rot_spine_DOWN.002 x / z, 214-247 mm press read loss (a real fault of that experimental map) |

All runs `restored: true` (rig channels and properties as before), no crash. Not flagged by this test and not claimed: the Rig Creator `rc_read` spine fault (the reviewers' part B measured 153 mm press read loss on the spine with random combined poses; the same random test also gives the good Rigify readorg map 168 mm, so it cannot separate good from bad maps without a rule that has not been settled; left to the trunk twist check).

## Item 8: T07 hand to floor (not done, left as it is)

T07 on Rigify, hand to the floor, miss mm per drag (3 drags): patch / v6.1 95.9 / 111.5 / 127.6 (route A), CloudRig 95.9 / 206 / 181, Rig Creator 91 / 16.4 / 5.4, ARP, Mixamo, plain fine. v6's soft limits reach (60 / 11.8 / 1.9) but pop. Candidates tried (`PUPPET_TUNING=1 PUPPET_LIMIT_MODE=...`, T07 only): `stopsc` (per component stops) 73.7 / 12.1 / 1.9 with 1 + 1 pops of 10 / 3 mm (route A), `hinge` and `soft` pop 113 mm. New hybrid `stopsr` (`solve_puppet.py:191,757`: the stops, but the ankle rule component held per component): Rigify 73.7 / 15.0 / 5.5, CloudRig 73.1 / 16.7 / 8.5, Rig Creator unchanged; full battery with `stopsr` (`results\bud_sr`): in-reach pops Rigify 70 -> 74, ARP 66 -> 68, CloudRig 53 -> 60, Mixamo 62 -> 59, Rig Creator 86 -> 85, plain equal. Three rigs worse, so not adopted (rule: keep only if no rig gets worse); it stays as a switch (map `solver.limit_mode` = `stopsr`, default off). Side finding for the owner: `stopsr` also cuts pin slip (Rigify 3.07 -> 1.91, CloudRig 4.83 -> 1.90 mm). The hand still stops 111 mm short on the Rigify and 206 mm on the CloudRig hand-to-floor drag.

## Item 9: snake (partial)

Cause: the two one-bone jaws on the snake's head made `derive_stages` see "two limbs", so the snake was a body (root 10 times stiffer, no chain springs). `solve_puppet.py:833-838` (`LIMB_DEPTH`): a branch counts as a limb only when it is at least 3 joints deep (a limb has root, middle, end). `t_chain6.py` on SN.blend (plain automatic map), before -> after: bend at 0.5 L / 90 deg: bend max 23.4 -> 20.2 deg, miss 22.8 -> **6.8 mm** (tentacle T12: 3.9); 0.7 L / 60: miss 16.6 -> 4.8 mm; wide pull 1.5 L / 90: reach 0.969 -> 0.999 L, angle off 4.3 -> 1.9 deg; wide 45: 0.993 -> 1.000; fade release jump 0.7-32.7 -> 0.0 mm (item 5). **Not fixed:** pops on the wide pull 40 -> 39 and 22 -> 26 (T12 has 33 / 16, the same kind), and the largest frame of the 1.5 L / 90 pull rose 154 -> 185 mm because the snake now reaches further. T12, C1-C4 chains: unchanged (bend, reach); the humanoids and the dog are unchanged (their limbs are at least 3 joints deep).

## Behaviour changes a window would notice (public API unchanged)

API: `DragSession.press(..., grab=)`, `grab_from_world`, `dragged_world`, `grab_world`, `automap.auto_map`, `check_map.run` and all map options are unchanged; new internal keyword arguments `bend_k`, `no_share`, `chest_free` of the inner solver only. New map option values only: `solver.limit_mode` = `stopsr`. The v5.7 window `tests_headless.py` (copy, review `window_v57\code_patch` with the kit files replaced, `tests\window_check\`) runs on plain and Rigify with no error; pins, toggles, cancel, undo, autokey and return-error numbers equal to the patch run to rounding, only timing numbers differ (calls until faded 108 -> 104 etc.).

1. Release in the middle of an unpin fade writes the last shown frame (no more solving): no jump, but the pose can be a few percent less converged (item 5).
2. A grab-point drag of the chest skin along the sideways tangent (the surface drag): the torso twists, lean about 4 deg; the grabbed point stays up to 61-65 mm behind the mouse on a 150 mm pull with the hips pinned (it was 34-42 mm short but with 45-50 deg of lean and a 520-670 mm head swing). The overlay line grab point to mouse will be longer.
3. Hips dragged with the chest (or a spine joint) pinned now move (83-88 of 100 mm); before they were frozen.
4. Chest (spine joint) dragged with the hips pinned: the torso leans like a bow with an even bend; the head and the free arms travel with it (head 258-340 mm per 100 mm of chest). Before: S curve, head 85-90 mm. The largest single frame is 13.8-18.4 mm (was 4.4-4.8).
5. `check_map` reports new problems for read-bone limb roll faults (Rigify DEF-read, Rig Creator spine1 / deform read maps) and notes for trunk rotation errors.
6. The automatic map of a skeleton that is not centred on x = 0 now works; a chain with two one-bone branches (a snake with jaws) is treated as a chain.
7. New tuning switches (environment, only with `PUPPET_TUNING=1`): `PUPPET_GRAB_BEND_K`, `PUPPET_GRAB_TAN_LO`, `PUPPET_GRAB_TAN_HI`, `PUPPET_GRAB_R0`, `PUPPET_HIPS_NOSHARE`, `PUPPET_CHEST_HOLD_W`, `PUPPET_CHEST_SHARE`, `PUPPET_CHEST_ALWAYS`, `PUPPET_LIMB_DEPTH`, `PUPPET_FADE_RELEASE` (this one in `puppet.py`).
8. Unchanged on purpose: all other drags (the 84-drag battery is bit-identical to v6 + patch), the window's Ctrl "twist" / R "trackball" decision of the review (question 9) is still open; a window using `grab=` gets items 2 and 4 automatically.

## Not tested

A real window (picking a skin point, overlay, GPU); a real user session; the grab point on ARP / Rig Creator IK limbs and on the tentacle; a bent-elbow forearm roll; the bow map option with the new chest rule; T01-T17 with the dog map by hand; the dog mesh after the map change; the check_map limb roll test on a rig in IK or with switches in other states; Rigify IK-stored / CloudRig FK copy poses; other machine load for the wall-clock pop numbers (deterministic runs are bit-identical between runs); `acc.py` on ARP (no hand-made starts defined for it); the pull straight BACK through the spine axis (not fixed, see item 2); user rigs; the window v5.8 being built in parallel (not touched).

## Open questions

1. Item 4: bow lean with a swinging head (`CHEST_HOLD_W` 0, chosen) or a partial counter bend (0.003 to 0.03) that keeps the head nearer the chest? 2. Item 2: accept a point that stays 61-65 mm behind the mouse when the pull is out of reach of a twist? An alternative is to let the lean come back gradually for the part of the pull beyond the circle; not tried. 3. Item 8: is a fix for the hand-to-floor reach worth 4-7 more small pops (`stopsr`), given it also lowers pin slip? 4. Pull back through the spine axis: a 744-944 mm one-sample flip on four rigs (pre-existing): fix before the hands-on?
