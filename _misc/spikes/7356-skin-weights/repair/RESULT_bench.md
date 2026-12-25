# 🧪 Repaired automatic weights on the test bench (#7356)

> The repair run through the first bench. Not reviewed on its own. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 1️⃣ What and why

The repaired version of "With Automatic Weights" was run through the bench on all 32 cases, three ways: default, "every loose piece alone", and "centre" on. It was compared with today's method. The default repair ends the total failures on tiny and 540,000 point meshes and weights the hidden pieces. It does not repair characters that stand far from the world origin. Only "centre" does that. On one far case the default hides the failure: every point is tied to its nearest bone and the numbers look excellent.

## 2️⃣ For the artist

### 🎯 Why

Today some characters come out with no weights, or bend wrong, mostly when they are tiny, very dense or far from the middle of the scene.

### ✅ What you get

| Situation | Today | Default repair | With "centre" |
|---|---|---|---|
| 🐜 Tiny character | nothing weighted | same as full size | same |
| 🧱 540,000 points | nothing weighted | weighted, about 1.5 to 2 minutes, 4 GB | same |
| 📦 Hidden pieces under the skin | stay behind | follow the spine | same |
| 📍 8 m or 100 m away (body, hand) | bends badly, no warning | **no change** | as good as at the origin |
| 📍 Light biped 100 m away | nothing weighted, no warning | **every point glued to one bone**, no warning | as good as at the origin |
| 👕 Clothes, holes, cut neck, touching limbs | weighted | unchanged | unchanged |

### 🔧 How

"Every loose piece alone" changes three meshes that had no failure. A shirt joined into the body then weights like a separate shirt. Buttons, eyes and teeth move differently: some gain, some sink into the body. The bird wing gets a little worse. Advice until a native fix exists: put the character at the world origin before parenting.

## 3️⃣ Technical details

Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless. 96 runs (3 variants x 32 cases), all measured, no contract problem, no exception. Variants are copies of the patched method with one default changed. Full tables: `tables_with_repaired.md`; differences: `differences_with_repaired.json`.

Cells hold one value when all four agree. Otherwise the order is **today / default / every piece alone / centre**. "fail" means no point got a weight.

| case | no weight % | wrong part % | stretch p99 | worst edge | volume mean/worst % |
|---|---|---|---|---|---|
| biped_light | 0.00 | 0.65 | 1.11 | 2.20 | 7.6 / 27 |
| biped_heavy | 0.00 | 0.92 | 1.15 | 2.99 | 6.1 / 28 |
| body_male_realistic | 0.00 | 0.69 | 1.09 | 2.71 | 7.9 / 36 |
| body_female_stylized | 0.00 | 0.51 | 1.11 | 3.18 | 8.6 / 35 |
| hand_realistic | 0.00 | 3.88 | 1.38 | 2.89 | 7.6 / 36 |
| foot_realistic | 0.00 | 5.42 | 1.27 | 2.63 | 6.4 / 24 |
| quad_dog | 0.00 | 0.26 | 1.13 | 2.74 | 9.8 / 34 |
| wing_bird | 0.00 | 1.32 / 1.32 / 1.42 / 1.32 | 1.11 / 1.11 / 1.07 / 1.11 | 2.59 / 2.59 / 2.38 / 2.59 | 9.9 / 20; 9.9 / 20; 13.5 / 26; 9.9 / 20 |
| head_stylized | 0.00 | 0.01 | 1.40 | 11.95 | - / - |
| biped_light_tiny | 100.00 / 0.00 / 0.00 / 0.00 | fail / 0.65 / 0.65 / 0.65 | fail / 1.11 / 1.11 / 1.11 | fail / 2.20 / 2.20 / 2.20 | fail; 7.7 / 27; 7.7 / 27; 7.7 / 27 |
| biped_light_huge | 0.00 | 0.65 | 1.11 | 2.20 | 7.6 / 27 |
| body_male_tiny | 100.00 / 0.00 / 0.00 / 0.00 | fail / 0.69 / 0.69 / 0.69 | fail / 1.09 / 1.09 / 1.09 | fail / 2.71 / 2.71 / 2.71 | fail; 8.0 / 36; 8.0 / 36; 8.0 / 36 |
| body_male_huge | 0.00 | 0.69 | 1.09 | 2.71 | 8.0 / 36 |
| body_male_eyes | 0.00 | 0.63 | 1.08 | 2.71 | 7.9 / 36 |
| body_male_face | 0.00 | 0.64 | 1.09 | 2.71 | 7.9 / 36 |
| biped_light_loose | 0.00 | 0.52 | 1.07 | 2.20 | 7.6 / 27 |
| biped_light_floating | 2.35 / 0.00 / 0.00 / 0.00 | 0.65 / 0.77 / 0.77 / 0.77 | 1.11 | 2.20 | 7.6 / 27 |
| biped_light_holes | 0.00 | 0.72 | 1.09 | 2.17 | 11.0 / 29 |
| body_male_neckcut | 0.00 | 0.93 | 1.12 | 2.71 | 7.9 / 36 |
| biped_heavy_dressed | 0.00 | 0.80 | 1.15 | 3.03 | 6.1 / 28 |
| body_male_shell_sep | 0.00 | 0.62 | 1.10 | 2.71 | 7.9 / 36 |
| body_male_shell_joined | 0.00 | 0.62 | 1.08 / 1.08 / 1.10 / 1.08 | 2.71 | 7.9 / 36 |
| biped_light_legs_together | 0.00 | 0.66 | 1.11 | 2.26 | 7.7 / 27 |
| biped_light_arm_on_torso | 0.00 | 0.72 | 1.12 | 2.23 | 5.5 / 14 |
| biped_heavy_dense200k | 0.00 | 1.02 | 1.16 | 2.94 | 6.8 / 38 |
| biped_heavy_dense500k | 100.00 / 0.00 / 0.00 / 0.00 | fail / 1.02 / 1.02 / 1.02 | fail / 1.16 / 1.16 / 1.16 | fail / 2.93 / 2.93 / 2.93 | fail; 6.8 / 37; 6.8 / 37; 6.8 / 37 |
| biped_light_far8 | 0.00 | 5.46 / 5.46 / 5.46 / 0.65 | 1.21 / 1.21 / 1.21 / 1.11 | 2.20 | 12.3 / 51; 12.3 / 51; 12.3 / 51; 7.6 / 27 |
| biped_light_far100 | 100.00 / 0.00 / 0.00 / 0.00 | fail / 0.00 / 0.00 / 0.65 | fail / 1.03 / 1.03 / 1.11 | fail / 5.54 / 5.54 / 2.20 | fail; 9.3 / 32; 9.3 / 32; 7.6 / 27 |
| body_male_far8 | 0.00 | 7.72 / 7.72 / 7.72 / 0.69 | 1.13 / 1.13 / 1.13 / 1.09 | 3.42 / 3.42 / 3.42 / 2.71 | 33.2 / 89; 33.2 / 89; 33.2 / 89; 7.9 / 36 |
| body_male_far100 | 0.00 | 53.81 / 53.81 / 53.81 / 0.69 | 1.59 / 1.59 / 1.59 / 1.09 | 6.94 / 6.94 / 6.94 / 2.71 | 32.1 / 91; 32.1 / 91; 32.1 / 91; 7.9 / 36 |
| hand_far8 | 0.00 | 39.46 / 39.46 / 39.46 / 3.88 | 1.71 / 1.71 / 1.71 / 1.38 | 3.31 / 3.31 / 3.31 / 2.89 | 49.3 / 96; 49.3 / 96; 49.3 / 96; 7.6 / 36 |
| hand_far100 | 0.00 | 62.25 / 62.25 / 62.25 / 3.88 | 1.68 / 1.68 / 1.68 / 1.38 | 3.42 / 3.42 / 3.42 / 2.90 | 47.5 / 97; 47.5 / 97; 47.5 / 97; 7.6 / 36 |

### ⏱️ Time and memory

Order: today / default / every piece alone / centre. Shared machine, rough. 0 or - means too small to see.

| case | time s | extra memory MB |
|---|---|---|
| biped_light | 0.01 / 0.05 / 0.05 / 0.03 | 0 / 1 / 1 / 1 |
| biped_heavy | 0.13 / 0.21 / 0.63 / 0.21 | 14 / 16 / 16 / 16 |
| body_male_realistic | 0.73 / 1.14 / 1.33 / 0.83 | 0 / 16 / 16 / 14 |
| body_female_stylized | 0.73 / 0.72 / 1.19 / 1.01 | 43 / 45 / 43 / 44 |
| hand_realistic | 0.02 / 0.03 / 0.05 / 0.02 | 0 / 0 / 0 / 0 |
| foot_realistic | 0.05 / 0.08 / 0.05 / 0.11 | 0 / 1 / 1 / 2 |
| quad_dog | 0.01 / 0.02 / 0.02 / 0.02 | 0 / 1 / 0 / 0 |
| wing_bird | 0.02 / 0.02 / 0.06 / 0.02 | 1 / 1 / 1 / 1 |
| head_stylized | 0.43 / 0.28 / 0.29 / 0.29 | 17 / 20 / 20 / 21 |
| biped_light_tiny | 0.01 / 0.02 / 0.02 / 0.02 | 0 / 1 / 1 / 0 |
| biped_light_huge | 0.01 / 0.03 / 0.02 / 0.03 | 0 / 1 / 1 / 1 |
| body_male_tiny | 0.14 / 0.54 / 1.22 / 0.73 | 0 / 16 / 14 / 16 |
| body_male_huge | 0.48 / 0.65 / 1.50 / 0.82 | 0 / 14 / 16 / 14 |
| body_male_eyes | 0.55 / 0.69 / 0.75 / 0.80 | 0 / 16 / 14 / 14 |
| body_male_face | 1.76 / 1.11 / 1.33 / 1.27 | 0 / 15 / 15 / 15 |
| biped_light_loose | 0.02 / 0.02 / 0.05 / 0.02 | 0 / 1 / 2 / 1 |
| biped_light_floating | 0.01 / 0.02 / 0.04 / 0.02 | 0 / 1 / 2 / 1 |
| biped_light_holes | 0.01 / 0.02 / 0.02 / 0.02 | 0 / - / 0 / 0 |
| body_male_neckcut | 0.45 / 0.38 / 0.34 / 0.40 | 0 / 6 / 5 / 5 |
| biped_heavy_dressed | 0.25 / 0.21 / 0.54 / 0.25 | 14 / 17 / 17 / 18 |
| body_male_shell_sep | 0.92 / 0.52 / 0.89 / 0.81 | 19 / 14 / 16 / 14 |
| body_male_shell_joined | 0.61 / 0.76 / 2.32 / 0.92 | 0 / 21 / 25 / 20 |
| biped_light_legs_together | 0.01 / 0.02 / 0.02 / 0.02 | 0 / 1 / 1 / 1 |
| biped_light_arm_on_torso | 0.01 / 0.02 / 0.02 / 0.02 | 0 / 0 / 0 / 1 |
| biped_heavy_dense200k | 23.71 / 22.16 / 26.17 / 26.98 | 1182 / 1236 / 1223 / 1226 |
| biped_heavy_dense500k | 7.52 / 103.75 / 86.43 / 89.09 | 983 / 3920 / 3921 / 3918 |
| biped_light_far8 | 0.01 / 0.02 / 0.02 / 0.02 | 0 / 0 / 1 / 1 |
| biped_light_far100 | 0.01 / 0.04 / 0.05 / 0.02 | 0 / 2 / 2 / 1 |
| body_male_far8 | 0.62 / 1.39 / 1.07 / 0.87 | 0 / 16 / 15 / 14 |
| body_male_far100 | 0.45 / 0.96 / 1.02 / 0.77 | 0 / 11 / 17 / 14 |
| hand_far8 | 0.02 / 0.04 / 0.03 / 0.03 | 0 / 0 / 0 / 0 |
| hand_far100 | 0.01 / 0.04 / 0.03 / 0.04 | 0 / 0 / 0 / 0 |

### 📏 Weights against the same character at its own size, at the origin

Difference per point, 0 is the same, 1 is entirely other bones.

| case | today | default | centre |
|---|---|---|---|
| light biped tiny | failed | max 0.0000 | max 0.0000 |
| male body tiny | failed | max 0.055 | max 0.055 |
| light biped 8 m | max 1.0, 41 % of points over 0.1 | same as today | max 0.0000 |
| light biped 100 m | failed | 43 % over 0.1 (nearest bone) | max 0.0001 |
| male body 8 m | 41 % over 0.1 | same as today | max 0.028 |
| male body 100 m | 96 % over 0.1 | same as today | max 0.20, 0.01 % over 0.1 |
| hand 8 m / 100 m | 87 % / 92 % over 0.1 | same as today | max 0.011 |

### 🧍 Cases where today already works

- Default against today: identical (max 0.0000) on light and heavy biped, female body, hand, foot, dog, wing, head, huge biped, huge male, loose pieces, holes, neck cut, dressed, legs together, arm on torso, biped and hand at 8 m, hand at 100 m.
- Within 0.0018 (posed 0.01 % of height): male body, eyes, both clothing shells, male 8 m and 100 m, 200k points (0.0004). "scaled x2" fired.
- Male body with face bones: max 0.0275, no point over 0.1.
- Hidden pieces: only the 16 formerly empty points differ.
- "Every piece alone" also changes: joined shell (10.7 % of points over 0.1, max 1.0, posed up to 14.0 % of height), loose pieces (13.0 %, max 0.84, 9.1 %), bird wing (19.2 %, max 0.92, 9.7 %).
- "Centre" changes nothing on any case at the origin.

### 🖼️ Sheets looked at (grey, posed)

| case | compared | seen |
|---|---|---|
| light biped 100 m | today, default, centre | today all magenta and still. Default and centre both move and look almost alike; default has a harder crease in the spine twist |
| 540k | today, default | today magenta and still; default clean in the crouch |
| male body tiny | default | all weighted, poses clean |
| hidden pieces | default | no magenta; hidden cubes themselves are not visible |
| hand 8 m | today, centre | clearly better: today the palm collapses and fingers flatten; centre gives a real fist |
| male body 100 m | today, centre | clearly better: today arm and leg bend like hoses; centre has proper joints |
| joined clothing shell | default, every piece alone | no clear difference at this size |
| bird wing | default, every piece alone | slightly worse alone: wing tip folds flatter, leading edge and membrane part more in the fold pose |
| loose pieces | default, every piece alone | slightly different: some buttons sink into the body in the spine twist |

### ⚠️ Where the bench misleads

- **Nearest bone fallback looks excellent.** Light biped 100 m, default: wrong part 0.00, stretch p99 1.03, better than any real solve. The method reports success and "666 points filled". The bench does not show the fill count. Worst edge (5.54 against 2.20) is the only hint.
- The difference table compares with today's result on the same case. Where today fails or is broken (tiny, far, 540k) a large difference is the repair, not an error.
- Wrong part cannot see changes inside one body part. On loose pieces 13 % of points change and the value is identical to the last digit (eyes and teeth move between head and neck, buttons between chest and spine bones).
- Unweighted points are left out of the wrong part mean, so weighting them can raise it (hidden pieces 0.65 to 0.77).
- No case stands 0.5 to 5 m away. "Centre" only acts beyond twice the character size, so the bench cannot judge it there.
- A run overwrites `results/tables.md` and `differences.json`. The baseline copy is `tables_baseline.md`.

### 🚫 Not checked

- Only the sheets above, grey only; no weight colour or wrong part sheets, nothing in a window, no animation.
- Default sheets for the other cases were written but not opened. Centre and every piece alone have sheets only for the six cases above.
- Option combinations (centre with every piece alone). Plain Blender. Repeat runs for time and memory.
- The native C++ plan: nothing was built.
