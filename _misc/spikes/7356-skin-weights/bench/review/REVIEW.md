# 🔎 Review of the skin weight test bench (#7356, step 1)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

## Verdict: ⚠️ fit after patches

The machinery is sound: posing, repeatability and the baseline numbers all hold. The **scoreboard** is not yet fit for a go or stop decision. A method whose elbows, knees and knuckles never bend scores a perfect 0 % wrong part and 1.00 follow. A method that crashes can be listed as measured. And the thing the new method exists for, parts that touch, is hardly in the bench. Patched copies are in `patched/`, the change is `patch.diff` (not applied to the bench).

## 🎨 For the artist

**Why it matters.** The bench decides whether we build a new way to make weights. If it rewards the wrong thing, we build the wrong tool.

**What is wrong.** Today's numbers mostly ask "did weight land on a foreign body part?". They do not ask "does the elbow bend?". Soft hips and thumbs are counted as errors, stiff joints are not. The hand has its fingers spread, so nobody sees what happens when they touch. When I closed the fingers, today's automatic weights stayed the same, and the current unfinished volume prototype tore the fingers apart. The bench as it stands does not show that.

**What to do.** Use the patched tables: first a list of what worked, then "points to repaint", "dead joints" and "real leaks". Look at pictures side by side before deciding. Do not decide on one number.

## 🔧 Findings, ranked by how much they can bend the decision

### 1. No measure notices a dead joint (high)
"Limb follows" turns only the first bone of each limb, and "wrong part" treats a whole arm as one part. Deliberately bad method: every point 100 % on the first bone of its body part.

| case | method | wrong part % | follow | dead joints (new) | points to repaint % (new) |
|---|---|---|---|---|---|
| hand | today's automatic | 3.88 | 0.95 | 0 of 15 | 1.3 |
| hand | dead joints | **0.00** | **1.00** | 10 of 15 | 27.0 |
| biped_heavy | today's automatic | 0.92 | 0.98 | 0 of 42 | 2.0 |
| biped_heavy | dead joints | **0.00** | **1.00** | 28 of 42 | 36.7 |
| body_male | dead joints | **0.00** | **1.00** | 28 of 42 | 34.9 |

Moving 30 % of the forearm, shin and second knuckle weight up the limb changes wrong part, follow and the 30 degree stretch by nothing at all (biped_heavy). Only volume (5.7 to 10.5 %) and the new wrong-segment measure (0.01 to 3.7 %) react.
Patch: every limb joint is turned alone (`joint_response`), and weight on the wrong segment of the same limb is measured.

### 2. "Wrong part" mostly measures how wide a blend is (high)
Weight of a joined part is wrong beyond 2 joint radii. On the hand, 3.26 of the 3.88 points come from joined parts (thumb base, wrist) and only 0.63 from unrelated ones. In the pictures the red patches are the ball of the thumb, chest beside the armpit, crotch and ball of the foot: places where many artists blend on purpose. Weights without any blend (nearest bone, 100 %) **beat** today's method everywhere I ran it: 1.44 against 3.88 (hand), 0.47 against 0.92 (biped_heavy), 0.26 against 0.69 (body_male).

The limit does not change the order of the methods, but it does change the size of the gap (volume prototype against today's method):

| zone | hand | biped_heavy | body_male |
|---|---|---|---|
| 1.5 radii | 9.75 / 4.71 | 5.56 / 1.19 | 5.38 / 1.72 |
| 2 radii (bench) | 7.58 / 3.88 | 4.76 / 0.92 | 3.60 / 0.69 |
| 3 radii | 3.93 / 2.24 | 4.08 / 0.60 | 0.89 / 0.30 |
| 4 radii | 3.17 / 1.90 | 3.90 / 0.50 | 0.44 / 0.24 |

The seed limit (0.45, 0.6, 0.8) moves 1 to 3 % of the labels and never changes the order.
Patch: split into "unrelated part" (a real leak) and "joined part, too wide" (information, not an error).

### 3. The touching cases barely touch (high, favours a volume method)
Share of surface close to the other part, 20,000 samples:

| case | nearer than 2 mm | nearer than 5 mm |
|---|---|---|
| legs_together, leg to leg | 0.3 % | 0.6 % |
| arm_on_torso, arm to torso | 0.9 % | 2.0 % |
| arm_on_torso, hand to leg | 0 (gap 25 mm) | 0 |
| hand_realistic, finger to finger | 0 (gap 6.5 to 9.6 mm) | 0 |
| new `hand_closed`, index and ring to middle | 2.4 to 2.7 % | 16 to 20 % |

The recorded 1.6 mm (legs) is true at one pair of points only. New case `hand_closed` (fingers swung together, mesh and bones), weight from unrelated parts: today's method 0.63 to 0.62 %, volume prototype **1.18 to 9.52 %**, worst stretched edge 2.4 to 11.8 times. The prototype was a snapshot of unfinished work without walls, so this judges the bench, not the method.
Weak spot of my case: the little finger swings 39.5 degrees and looks bent.

### 4. A crash or a half finished result can look good (high)
| what the method did | bench says | how it reads |
|---|---|---|
| put everything on one bone, then raised an error | "measured", no mark, message not in the tables | stretch 1.00, volume change 0 |
| gave up on the hardest 45 % of the points | not failed (limit is 50 %) | wrong part **improves** 3.88 to 0.63 % and 0.92 to 0.11 % |
| changed pose, deform flags, active object, materials, visibility, added objects and a modifier | no contract problem | same numbers as the clean run |

In the last row the modifier check did find a gap of 54 % of height, but no table shows it. The reply `ok: False` is not shown either. Failed cases also leave the median for all methods, so failing a hard case costs nothing and adding a method changes everybody's median.
Patch: first table "what worked" with the reason; ❌ in place of every quality number when it crashed, 10 % or more points lack weight, or the modifier gap is over 0.1 %; ⚠ for smaller problems; the median says how many cases it covers; the difference table says "not comparable" where it said 0.50; the contract check sees all the changes in the last row.

### 5. Volume change is computed wrongly for limb segments (medium)
All openings share one fan centre, so an open tube measures 0.667 of its real volume. The record says "openings closed with a fan", which hides this. Tube with a known answer: weights with no blend score 5.1 % (true 0.3), good weights with 5 % noise 0.9 % (true 3.9), so noise looked best.
On real cases, one centre to one centre per opening:

| case | today's | volume prototype | nearest bone, no blend |
|---|---|---|---|
| hand | 7.6 to 10.4 | 11.3 to 14.4 | 8.4 to 9.3 |
| biped_heavy | 6.1 to 5.7 | 8.5 to 11.2 | 8.4 to 4.2 |
| body_male | 7.9 to 8.0 | 11.1 to 11.7 | 10.2 to 7.3 |
| foot | 6.4 to 6.2 | 7.5 to 8.1 | 11.7 to 9.5 |

The no-blend method goes from worse to better than today's on three of four. Fixed in the patch. Even then, no blend scores well, so read it together with stretch.

### 6. "Rest stays" is wrong for the tiny and huge cases (medium, a plain bug)
Joint radii are not scaled with the character. Body_male shows 0.960 when huge against 0.997 at normal size, biped_light 0.994 against 1.000, and tiny cases show "-" for every method. With the radii scaled, the sizes match exactly (native huge, envelope tiny and huge). Fixed in the patch.

### 7. The grid is never tested off its axes (medium, favours a volume method)
All cases stand square to the axes, and T pose arms run along X. Mesh and bones turned 7 degrees: today's weights change by 0.0001 or less on average. The volume prototype changes by 0.057 (hand), 0.019 (biped_light) and 0.041 (dog); on the hand 12.5 % of the points differ by more than 0.1. Moving by a few mm does not change the scores of either. Patch: case `hand_turned`. Its average scores barely move (7.6 to 7.4 %), so compare weights, not only scores.
With points shaken by 0.05 % of height both are about equally stable (0.005 to 0.020).

### 8. Stretch and smoothness miss, or reward, the wrong things (medium)
On the tube:

| weights | stretch 99th | worst edge | smoothness mean | smoothness 99th |
|---|---|---|---|---|
| no blend | **1.00** | 14.87 | 0.015 | **0.000** |
| good ramp | 1.45 | 1.95 | 0.015 | 0.180 |
| too wide | 1.51 | 1.65 | 0.015 | 0.045 |
| good + 20 % noise | 22.86 | 51.93 | 0.323 | 1.752 |
| elbow dead | 1.00 | 1.00 | 0.000 | 0.000 |

The mean smoothness cannot tell a hard edge from a soft one. The 99th percentile misses a hard edge that sits on under 1 % of the edges. A leak of 30 % from middle to ring finger moves neither follow nor stretch on the hand; only wrong part sees it (3.88 to 6.82 %). Envelope weights on hand and foot have the best stretch of all (worst edge 1.06) because nothing bends. Patch: roughness (distance from the neighbours' average), which finds noise best: biped_heavy mean 0.052 to 0.080, body_male 0.022 to 0.071.

### 9. The medians are two characters (medium)
20 of 32 cases are biped_light or body_male_realistic, 10 each. There are 9 characters. Judge per family (clean, size, distance, pieces, touching, dense), never on one median.

### 10. Smaller points
* Dense labels are copied from the nearest coarse point in a straight line: 1.7 % of the labels are wrong, wrong part 1.02 instead of 0.86 % (dense200k). Same for every method. Clothing labels differ by 0 to 4 %, none on the wrong side.
* On the wing the joint "thickness" is 9 mm, the flat way through. The joint zone is too small there. My wrong-segment and repaint numbers (22 % for today's method) are not valid on the wing either.
* biped_light 8 m away has follow 1.00, better than 0.98 at the origin, while 3 of 12 joints are dead.
* Hand and foot count the root bone as a limb, which always gives 1.00.
* Memory reads 0 MB for body_male and 43 MB for body_female, which is similar in size. Use memory only for the dense cases.
* The volume work folder uses an older copy of the bench that differs in 7 files. Final numbers must come from this one.

## ✅ What holds
* **Posing**: my own check against the real Armature modifier, all poses, own algebra. Largest gap 0.0003 % of height near the origin, 0.022 % for the hand at 100 m (the record says 0.015 %, from one pose). Sums from 0.00001 to 1, random sums and the 219,000 point case: at most 0.00013 %.
* **Repeatable**: 16 baseline cases run again, weights identical to the last digit, including tiny, 8 m and 100 m. Tiny and biped_light at 100 m really get no weight, and the 100 m case prints no warning.
* **"Limb follows" and "worst stretched edge"** match the code of #7301 in method (30 degrees about X, half of the rigid movement, 1 % of limb length, 2 radii). The limbs come from bone labels, not from known true limbs, and the shapes are different ones. So 0.94 and 2.1 from the design **cannot** be compared with 0.98 and 1.49 here.

## 📏 Trust list
| Trust | With care | Do not decide on it |
|---|---|---|
| points without weight | worst stretched edge (finds hard edges, blind to dead joints) | wrong part as one number |
| neighbour finger and other leg pairs | volume change after the patch | limb follows, alone |
| difference between two solved methods (size, not quality) | self intersections (also counts normal contact) | stretch 99th percentile, smoothness mean |
| time on dense cases | points to repaint (new, uses fixed limits) | any median over all cases |

## 🧩 Missing for the decision
1. **A real reference.** The only independent one so far is the character from a commercial library of #7180 with its own weights (pose error 0.66 % for today's method, 0.06 % for the best tool). It is in the design's targets but not in the bench. Add it, at its own size too. Best addition of all.
2. **The test shapes of #7301**, asked for in step 1 of the design, are not in the bench.
3. **Painting left to do**: added as points and places to repaint. A lower bound only.
4. **Symmetry**: added. Today's method 0.004 on body_male, noise 0.075.
5. **Files as artists have them**: unapplied scale or rotation, flipped normals, existing groups. Not covered.
6. **Results per body area**: wrong part per part is easy to add; not done.
7. **Twist and joint collapse**: on the tube a 90 degree twist narrows every blended joint to the same 0.50 of its area, and a bend to 0.71, whatever the blend width. It belongs to the deformation, as the design says. Useful as a picture, useless as a score.

## 🖼️ Pictures
Ten baseline sheets opened. They agree with the numbers, and magenta is clear. Good enough for us, not yet for an artist:
* Body sheets are too small for hands. body_male_far8 looks fine, yet 23 of 42 joints are dead, mostly fingers. Add a hand close-up.
* The body "bone" sheet shows one knuckle, a few pixels. Show the upper arm or thigh.
* Dark red also marks good soft blends (finding 2). Colour only unrelated parts.
* One method per sheet, one camera. Put methods side by side with a second view from behind.

## 🚫 Not checked
* The 540,000 point case and envelope results were not run again in full; the cause of the distance failure was not looked at.
* The repaired methods were not judged. The volume prototype was used only as a test subject, on 10 cases.
* The wrong-segment, repaint and roughness limits are my choice and were not tuned or tested for sensitivity.
* The patched bench was not run on the dense cases. Its unchanged measures matched the record exactly (3,374 numbers).
* Plain Blender, real rigs with bendy bones, and the pictures of most cases.

## 📁 Files
`patch.diff` and `patched/` (bench copy), `methods/` (deliberately bad methods), `t1_tube.py` to `t5_wing.py` and `run.sh` (tests), `show.py` (side by side print), `out/bench/tables.md` (example of the new tables).
