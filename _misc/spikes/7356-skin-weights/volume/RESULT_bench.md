# 🧊 Volume Weights, first version, on the second test bench (#7356)

> The **first** volume prototype (before its review's fixes) run through bench version 2. Not reviewed on its own; that code is not shipped. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 1️⃣ What and why

The first version of Volume Weights was run through all 52 cases of the second bench, three ways: as it is, with the "centre" fill rule, and with "centre" plus sharpness 2. Nothing was tuned. All three gave every point a weight on every case, also where today's method gives nothing. But all three break when parts touch: on the closed hand and on the arm pressed to the body the mesh is torn into spikes, while today's method and the repair pose cleanly. Turning the character changes the weights, and old vertex groups leak through. **As built today, no variant can replace today's method or the repair.**

## 2️⃣ For the artist

### 🎯 Why
We want to know whether filling the body with cubes gives better weights than what we have, before anyone builds it for real.

### ✅ What gets better
- Every point gets a weight: tiny size, 540,000 points, hidden pieces.
- The character can stand 100 m away and get the same weights. The repair with "centre" does this too.
- Head moved 0.5 to 5 m, or flipped face directions: weights hardly change. Today and the repair change 12 to 15 % of the points in some of these.

### ❌ What breaks
- ✋ **Closed hand:** move only the middle finger and the fingers next to it are torn into spikes. All three.
- 💪 **Arm resting on the body:** lift the arm and it drags flank and thigh with it. All three. This is the worst result.
- 🔃 **Turned character:** 4 to 22 % of the points get different weights just because the character was turned.
- 🗑️ **Old vertex groups** of the same names are not cleared. On that case the posed mesh is destroyed (edges stretched hundreds of times).
- 🦶 **Toes:** 2 to 3 dead joints on the foot, today 1.

### 👀 What the pictures show

| Sheet | What is seen |
|---|---|
| Closed hand, middle finger bent | Today and repair: a clean curled finger. All three volume: spikes and crossed faces on the fingers around it. Default is the worst. |
| Arm on torso, arm raised | Today and repair: clean. All three volume: long shards from hip and thigh follow the arm. |
| Legs touching, thigh weight | Volume centre spreads the thigh bone wide into the hip and along the leg. Sharpness 2 is closer to today. (Default is not on this sheet.) |
| Elbow 90, male body | Grey shape looks alike for all five at this size. Weight colour: default and centre spread the forearm much further than today; sharpness 2 is in between. |
| Elbow 90, light biped | All five look alike; the sheet is too small to judge the elbow. |
| Turned female body, elbow 90 | All five look alike in grey, although the weights differ by turn. |
| Open hand to fist | Today and repair are cleanest. Volume has a lumpy palm and creases at the thumb; sharpness 2 makes the creases hard. |
| Shell over the body, kick | Volume default and centre show blocky, jagged patches at the hip (centre also at the chest). Today and repair are smooth. |
| Dressed heavy biped, crouch | Volume centre is jagged at waist and chest. Sharpness 2 and today look smooth. |
| Male body 8 m away, kick | Today's hand bends wrongly. Repair and volume close it. Volume centre is blotchy at hip and chest. |
| Hand 8 m away, fist | Today's hand collapses. Repair and both volume variants shown are fine. |
| Light biped 100 m away | Today has no weights. Repair and both volume variants shown are fine. |

### 🧭 Verdict per situation

| Situation | Against today | Against repair + centre |
|---|---|---|
| Clean, at the origin | default worse; centre and sharp 2 not decidable | default worse; centre and sharp 2 not decidable |
| 8 to 100 m away | better (sharp 2 has more hard borders) | default worse; centre not decidable to worse; sharp 2 not decidable |
| A few mm to 5 m away | default worse; others not decidable | default worse; others not decidable |
| Tiny and huge | better where today fails (tiny); on huge: default worse, others not decidable | default worse; others not decidable |
| Turned | **worse** | **worse** |
| Touching parts | **worse** (pictures) | **worse** (pictures) |
| Closed hand | **worse** | **worse** |
| Loose pieces | weights everything; quality: default worse, others not decidable | default worse; others not decidable |
| Holes | not decidable (default loses points to repaint) | not decidable |
| Clothing shells | default worse; others not decidable on numbers, pictures worse for centre | same |
| Flipped normals | default, centre worse; sharp 2 not decidable | same |
| Unapplied scale | default worse; others not decidable | same |
| Old vertex groups | **worse** (broken on the female body) | **worse** |
| Dense, 500,000 points | better: today fails | time and memory better; default, centre lose quality; sharp 2 not decidable (see below) |

## 3️⃣ Technical details

Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless. The method code was not changed: three small wrappers import it and change only `solid_rule` and `sharpness`. Every result file records the options it ran with (`options_used`). No case crashed, timed out, raised, left the scene changed or printed a warning. The bench's posing matched the real Armature modifier within 0.018 % of height.

**Read the times with care.** The 50 non-dense cases ran three variants side by side on a shared machine, so their seconds are too high (the prototype's own record has 5.6 s for the light biped and 23 s for the dressed heavy one). The two dense cases ran one at a time. Today's and the repair's numbers are from the earlier bench runs.

### 1. What worked (all 52 cases)

✅ solved. ❌ not solved. ⚠ solved with a problem the method itself reports. For the two centre variants the number is the points that found no filled cube around them and copied the nearest one.

| count | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|
| ❌ | 4 | 0 | 0 | 0 | 0 |
| ⚠ | 1 | 0 | 2 | 52 | 52 |

| case | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|
| biped_light | ✅ | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| biped_heavy | ✅ | ✅ | ✅ | ⚠ 2509 of 4466 (56 %) | ⚠ 2509 of 4466 (56 %) |
| body_male_realistic | ✅ | ✅ | ✅ | ⚠ 5731 of 10582 (54 %) | ⚠ 5731 of 10582 (54 %) |
| body_female_stylized | ✅ | ✅ | ✅ | ⚠ 6477 of 12502 (52 %) | ⚠ 6477 of 12502 (52 %) |
| hand_realistic | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| foot_realistic | ✅ | ✅ | ✅ | ⚠ 868 of 1497 (58 %) | ⚠ 868 of 1497 (58 %) |
| quad_dog | ✅ | ✅ | ✅ | ⚠ 355 of 590 (60 %) | ⚠ 355 of 590 (60 %) |
| wing_bird | ✅ | ✅ | ✅ | ⚠ 481 of 738 (65 %) | ⚠ 481 of 738 (65 %) |
| head_stylized | ✅ | ✅ | ✅ | ⚠ 2113 of 4118 (51 %) | ⚠ 2113 of 4118 (51 %) |
| biped_light_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| biped_light_huge | ✅ | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| body_male_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ 5731 of 10582 (54 %) | ⚠ 5731 of 10582 (54 %) |
| body_male_huge | ✅ | ✅ | ✅ | ⚠ 5731 of 10582 (54 %) | ⚠ 5731 of 10582 (54 %) |
| body_male_eyes | ✅ | ✅ | ✅ | ⚠ 6106 of 11674 (52 %) | ⚠ 6106 of 11674 (52 %) |
| body_male_face | ✅ | ✅ | ✅ | ⚠ 5716 of 10582 (54 %) | ⚠ 5716 of 10582 (54 %) |
| biped_light_loose | ✅ | ✅ | ⚠ 8 of 830 (1 %) | ⚠ 477 of 830 (57 %) | ⚠ 477 of 830 (57 %) |
| biped_light_floating | ⚠ 16 points have no weight | ✅ | ⚠ 8 of 682 (1 %) | ⚠ 423 of 682 (62 %) | ⚠ 423 of 682 (62 %) |
| biped_light_holes | ✅ | ✅ | ✅ | ⚠ 410 of 649 (63 %) | ⚠ 410 of 649 (63 %) |
| body_male_neckcut | ✅ | ✅ | ✅ | ⚠ 4101 of 7256 (57 %) | ⚠ 4101 of 7256 (57 %) |
| biped_heavy_dressed | ✅ | ✅ | ✅ | ⚠ 2643 of 6388 (41 %) | ⚠ 2643 of 6388 (41 %) |
| body_male_shell_sep | ✅ | ✅ | ✅ | ⚠ 6139 of 11885 (52 %) | ⚠ 6139 of 11885 (52 %) |
| body_male_shell_joined | ✅ | ✅ | ✅ | ⚠ 6139 of 11885 (52 %) | ⚠ 6139 of 11885 (52 %) |
| biped_light_legs_together | ✅ | ✅ | ✅ | ⚠ 395 of 666 (59 %) | ⚠ 395 of 666 (59 %) |
| biped_light_arm_on_torso | ✅ | ✅ | ✅ | ⚠ 427 of 666 (64 %) | ⚠ 427 of 666 (64 %) |
| biped_heavy_dense200k | ✅ | ✅ | ✅ | ⚠ 117446 of 218738 (54 %) | ⚠ 117446 of 218738 (54 %) |
| biped_heavy_dense500k | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ 290011 of 540146 (54 %) | ⚠ 290011 of 540146 (54 %) |
| biped_light_far8 | ✅ | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| biped_light_far100 | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| body_male_far8 | ✅ | ✅ | ✅ | ⚠ 5730 of 10582 (54 %) | ⚠ 5730 of 10582 (54 %) |
| body_male_far100 | ✅ | ✅ | ✅ | ⚠ 5731 of 10582 (54 %) | ⚠ 5731 of 10582 (54 %) |
| hand_far8 | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| hand_far100 | ✅ | ✅ | ✅ | ⚠ 481 of 831 (58 %) | ⚠ 481 of 831 (58 %) |
| hand_nudged | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| biped_light_nudged | ✅ | ✅ | ✅ | ⚠ 413 of 666 (62 %) | ⚠ 413 of 666 (62 %) |
| hand_turned | ✅ | ✅ | ✅ | ⚠ 485 of 831 (58 %) | ⚠ 485 of 831 (58 %) |
| hand_closed | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| female_legs_touch | ✅ | ✅ | ✅ | ⚠ 6651 of 12502 (53 %) | ⚠ 6651 of 12502 (53 %) |
| heavy_arm_touch | ✅ | ✅ | ✅ | ⚠ 2425 of 4466 (54 %) | ⚠ 2425 of 4466 (54 %) |
| head_off0p5 | ✅ | ✅ | ✅ | ⚠ 2113 of 4118 (51 %) | ⚠ 2113 of 4118 (51 %) |
| head_off2 | ✅ | ✅ | ✅ | ⚠ 2113 of 4118 (51 %) | ⚠ 2113 of 4118 (51 %) |
| head_off5 | ✅ | ✅ | ✅ | ⚠ 2113 of 4118 (51 %) | ⚠ 2113 of 4118 (51 %) |
| hand_off0p5 | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| hand_off2 | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| hand_off5 | ✅ | ✅ | ✅ | ⚠ 480 of 831 (58 %) | ⚠ 480 of 831 (58 %) |
| female_turn7_up | ✅ | ✅ | ✅ | ⚠ 6501 of 12502 (52 %) | ⚠ 6501 of 12502 (52 %) |
| female_turn7_tilt | ✅ | ✅ | ✅ | ⚠ 6681 of 12502 (53 %) | ⚠ 6681 of 12502 (53 %) |
| female_turn30_up | ✅ | ✅ | ✅ | ⚠ 6436 of 12502 (51 %) | ⚠ 6436 of 12502 (51 %) |
| female_turn30_tilt | ✅ | ✅ | ✅ | ⚠ 6606 of 12502 (53 %) | ⚠ 6606 of 12502 (53 %) |
| male_objscale | ✅ | ✅ | ✅ | ⚠ 5731 of 10582 (54 %) | ⚠ 5731 of 10582 (54 %) |
| heavy_flipped | ✅ | ✅ | ✅ | ⚠ 2511 of 4466 (56 %) | ⚠ 2511 of 4466 (56 %) |
| dog_groups_other | ✅ | ✅ | ✅ | ⚠ 355 of 590 (60 %) | ⚠ 355 of 590 (60 %) |
| female_groups_stale | ✅ | ✅ | ✅ | ⚠ 6477 of 12502 (52 %) | ⚠ 6477 of 12502 (52 %) |

### 3. Decision rule, case by case

better = loses on no ✅ measure, not on *points to repaint* or *borders*, and wins on at least one. worse = the other way round. mixed = wins some and loses some. Smallest difference that counts: 0.5 dead joints, 0.05 percentage points of leaked weight, 0.5 % of points to repaint, 1 % of borders. Counts are better / worse / mixed / same.

**Against today**

| situation | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|
| clean at origin | 2/6/1/0 | 1/4/3/1 | 2/3/4/0 |
| 8/100 m away | 4/0/1/0 + 1 today fails | 4/0/1/0 + 1 today fails | 1/0/4/0 + 1 today fails |
| mm to 5 m away | 1/3/1/3 | 2/4/2/0 | 1/3/4/0 |
| tiny and huge | 0/2/0/0 + 2 today fails | 0/1/1/0 + 2 today fails | 1/0/1/0 + 2 today fails |
| turned | 0/5/0/0 | 0/5/0/0 | 0/4/1/0 |
| touching | 0/4/0/0 | 0/3/1/0 | 0/3/1/0 |
| closed hand | 0/1/0/0 | 0/1/0/0 | 0/1/0/0 |
| loose pieces | 0/3/1/0 | 0/1/3/0 | 1/0/2/1 |
| holes | 0/1/1/0 | 0/0/2/0 | 1/0/1/0 |
| clothing | 0/3/0/0 | 0/1/2/0 | 0/1/2/0 |
| flipped | 0/1/0/0 | 0/1/0/0 | 0/0/1/0 |
| unapplied scale | 0/1/0/0 | 0/0/1/0 | 0/0/1/0 |
| old groups | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 |
| dense | 0/1/0/0 + 1 today fails | 0/1/0/0 + 1 today fails | 1/0/0/0 + 1 today fails |

**Against repair + centre**

| situation | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|
| clean at origin | 2/6/1/0 | 1/4/3/1 | 2/3/4/0 |
| 8/100 m away | 0/6/0/0 | 0/2/4/0 | 2/0/4/0 |
| mm to 5 m away | 2/5/0/1 | 2/2/4/0 | 1/3/4/0 |
| tiny and huge | 0/4/0/0 | 0/2/2/0 | 2/0/2/0 |
| turned | 0/5/0/0 | 0/5/0/0 | 0/4/1/0 |
| touching | 0/4/0/0 | 0/3/1/0 | 0/3/1/0 |
| closed hand | 0/1/0/0 | 0/1/0/0 | 0/1/0/0 |
| loose pieces | 0/4/0/0 | 0/2/2/0 | 1/0/2/1 |
| holes | 0/1/1/0 | 0/0/2/0 | 1/0/1/0 |
| clothing | 0/3/0/0 | 0/1/2/0 | 0/1/2/0 |
| flipped | 0/1/0/0 | 0/1/0/0 | 0/0/1/0 |
| unapplied scale | 0/1/0/0 | 0/0/1/0 | 0/0/1/0 |
| old groups | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 |
| dense | 0/2/0/0 | 0/2/0/0 | 2/0/0/0 |

### 4. Measures per situation (medians unless said)

**clean at origin** (9 of 9 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**8/100 m away** (5 of 6 cases; left out because today fails: biped_light_far100)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**mm to 5 m away** (8 of 8 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**tiny and huge** (2 of 4 cases; left out because today fails: biped_light_tiny, body_male_tiny)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**turned** (5 of 5 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**touching** (4 of 4 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**closed hand** (1 of 1 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**loose pieces** (4 of 4 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**holes** (2 of 2 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**clothing** (3 of 3 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**flipped** (1 of 1 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**unapplied scale** (1 of 1 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**old groups** (2 of 2 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**dense** (1 of 2 cases; left out because today fails: biped_heavy_dense500k)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

### 5. Measures per character family (medians unless said)

**biped_light** (9 of 11 cases; left out because today fails: biped_light_tiny, biped_light_far100)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**biped_heavy** (5 of 6 cases; left out because today fails: biped_heavy_dense500k)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**body_male_realistic** (10 of 11 cases; left out because today fails: body_male_tiny)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**body_female_stylized** (7 of 7 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**hand_realistic** (9 of 9 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**foot_realistic** (1 of 1 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**quad_dog** (2 of 2 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**wing_bird** (1 of 1 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

**head_stylized** (4 of 4 cases)

| measure | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|

### 6. Better / worse counts from the bench's sanity check

Cases where the variant is **worse / equal / better**.

**Against today (48 cases today solves)**

| measure | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|
| points without weight (%) ✅ | 0 / 47 / 1 | 0 / 47 / 1 | 0 / 47 / 1 |
| dead joints ✅ | 2 / 39 / 7 | 2 / 39 / 7 | 2 / 39 / 7 |
| unrelated part weight (share) ✅ | 36 / 7 / 5 | 24 / 18 / 6 | 9 / 29 / 10 |
| neighbour finger or toe (share) ✅ | 27 / 0 / 5 | 14 / 1 / 17 | 8 / 1 / 23 |
| other leg (share) ✅ | 16 / 15 / 3 | 15 / 16 / 3 | 6 / 24 / 4 |
| points to repaint (%) ⚠ | 33 / 4 / 10 | 36 / 2 / 9 | 19 / 12 / 16 |
| all or nothing borders (%) ⚠ | 0 / 43 / 5 | 6 / 37 / 5 | 24 / 21 / 3 |
| weakest joint ⚠ | 20 / 15 / 9 | 20 / 15 / 9 | 12 / 13 / 19 |
| wrong segment (share) ⚠ | 36 / 0 / 7 | 36 / 0 / 7 | 20 / 13 / 10 |
| worst stretched edge, limb turns ⚠ | 30 / 6 / 12 | 35 / 8 / 5 | 40 / 8 / 0 |
| volume change, mean (%) ⚠ | 35 / 2 / 7 | 34 / 2 / 8 | 5 / 16 / 23 |
| roughness, 99th percentile ⚠ | 10 / 0 / 38 | 27 / 9 / 12 | 36 / 1 / 11 |

**Against repair + centre (52 cases)**

| measure | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|
| points without weight (%) ✅ | 0 / 52 / 0 | 0 / 52 / 0 | 0 / 52 / 0 |
| dead joints ✅ | 2 / 50 / 0 | 2 / 50 / 0 | 2 / 50 / 0 |
| unrelated part weight (share) ✅ | 45 / 7 / 0 | 27 / 25 / 0 | 9 / 35 / 8 |
| neighbour finger or toe (share) ✅ | 34 / 0 / 0 | 15 / 1 / 18 | 8 / 1 / 25 |
| other leg (share) ✅ | 19 / 17 / 2 | 18 / 18 / 2 | 6 / 29 / 3 |
| points to repaint (%) ⚠ | 45 / 1 / 5 | 46 / 1 / 4 | 26 / 13 / 12 |
| all or nothing borders (%) ⚠ | 0 / 45 / 7 | 4 / 43 / 5 | 25 / 24 / 3 |
| weakest joint ⚠ | 25 / 21 / 2 | 25 / 21 / 2 | 13 / 17 / 18 |
| wrong segment (share) ⚠ | 47 / 0 / 0 | 47 / 0 / 0 | 24 / 20 / 3 |
| worst stretched edge, limb turns ⚠ | 32 / 9 / 11 | 38 / 10 / 4 | 41 / 11 / 0 |
| volume change, mean (%) ⚠ | 46 / 2 / 0 | 45 / 2 / 1 | 5 / 24 / 19 |
| roughness, 99th percentile ⚠ | 4 / 0 / 48 | 23 / 15 / 14 | 38 / 1 / 13 |

### 7. Time and memory

| case | today | repair + centre | vol. default | vol. centre | vol. centre sharp 2 |
|---|---|---|---|---|---|
| hand_realistic | 0.0298 s | 0.0254 s | 0.319 s, +8 MB | 1.98 s, +46 MB | 1.81 s, +46 MB |
| biped_light | 0.0104 s | 0.0533 s | 7.59 s, +365 MB | 6.75 s, +326 MB | 6.74 s, +324 MB |
| body_male_realistic | 1.68 s, +19 MB | 2.42 s, +13 MB | 59.1 s, +794 MB | 58.8 s, +852 MB | 60 s, +870 MB |
| body_male_face | 1.66 s, +19 MB | 3.37 s, +17 MB | 182 s, +907 MB | 204 s, +932 MB | 176 s, +936 MB |
| head_stylized | 0.345 s, +19 MB | 1.23 s, +19 MB | 139 s, +1642 MB | 158 s, +1810 MB | 178 s, +1812 MB |
| biped_heavy_dense200k | 31.1 s, +1172 MB | 25.9 s, +1232 MB | 61.2 s, +771 MB | 64.9 s, +713 MB | 51.9 s, +727 MB |
| biped_heavy_dense500k | ❌ fails after 7.45 s, +981 MB | 133 s, +3934 MB | 74.9 s, +1595 MB | 57.1 s, +1523 MB | 63.9 s, +1525 MB |

### 8. Findings and defects

1. **Parts fuse when they touch.** Worst stretched edge with a limb turned: closed hand 4.0 / 10.6 / 11.9 (today 1.6), arm on torso 10.9 / 8.9 / 8.1 (today 1.4), legs touching 10.2 / 5.9 / 6.6 (today 1.7), for default / centre / sharp 2. There are no walls in this version.
2. **The ✅ measures understate it.** Sharpness 2 looks close to today on leaked weight (arm on torso case: 0.86 % against 0.49 %, next finger 0.59 % against 0.89 %) and is destroyed in the picture. Worst edge (⚠, not in the decision rule) is what shows it. The same applies to the dense case, where sharp 2 passes the rule with a worst edge of 21 times against 1.5.
3. **Not the same when turned.** Points whose weights change by more than 0.1: hand turned 8.5 / 20.5 / 22.3 %, female body turned 7 and 30 degrees 3.7 to 10.8 %, largest single change 1.00. Today and repair: 0 to 0.2 %. The likely cause is that the cube grid follows the world axes; this was not tested.
4. **Old groups leak** (`female_groups_stale`): 95 to 97 % of points differ, 37 to 42 dead joints, worst edge 379 times. The method only writes values above zero and never clears a group. Today and repair are unaffected.
5. **Centre rule: many points have no filled cube next to them** and copy the nearest one: 41 to 65 % of the points. That is why every centre case is marked ⚠. On clean cases it still leaks less than the default.
6. **Head:** one bone lies outside the mesh and was moved to the nearest cube (all three variants).
7. **Unapplied object scale** (`male_objscale`): weights identical to the clean body (0.0 %). The method uses world positions.
8. **Loose pieces:** default copies the nearest cube for 8 points on the loose and floating cases. No point is left empty.
9. **Sharpness 2** lowers leaks and points to repaint but adds hard borders and raises the worst edge (worse on 40 of 48 cases against today, better on none).

### 🖼️ Sheets opened
Bench sheets (`bench2/results/compare`, four methods, no volume default): `hand_closed` grey and bone, `female_legs_touch` bone, `heavy_arm_touch` grey, `biped_heavy_dressed` grey, `biped_light_far100` grey, `hand_far8` grey, `body_male_far8` grey.
Extra sheets (`compare_extra`, five methods, made by `compare_extra.py`): `body_male_realistic` grey and bone (elbow), `biped_light` grey (elbow), `female_turn30_tilt` grey (elbow), `body_male_shell_sep` grey, `hand_realistic` grey, `heavy_arm_touch` grey, `hand_closed` grey.

### 🗂️ Files
`methods/` three wrappers; `run_all.sh`, `logs/`; `analyse.py`, `write_record.py`; `tables_volume.md` (the bench's full tables), `sanity_vs_today.md`, `sanity_vs_repair.md`; `before/` (the bench's tables, sanity report and sheets as they were). In the bench: `results/volume_default`, `results/volume_centre`, `results/volume_centre_sharp2`; `results/tables.md`, `tables_differences.json`, `sanity.md` and `results/compare/` were rewritten by the bench scripts.

### 🚫 Not checked
- Nothing was viewed in a window or animated. Sheets not listed above were not opened.
- No blend was judged against hand-painted weights; there are none.
- Cause of the turning difference; cube size, fill rule or sharpness values other than these.
- Repeat runs of the same case.
- Dense cases: no pictures; posing not compared with the real modifier above 60,000 points.
- Plain Blender. Real rigs with bendy bones.
- The bench's new cases and measures have had no independent review.
