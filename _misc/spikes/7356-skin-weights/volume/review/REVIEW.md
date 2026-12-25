# Review of the Volume Weights prototype (#7356, step 3)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

**Verdict: sound after patches.** The heat balance, the solver and the inside/outside test are right. Three things around them are not ready: the bone sources (a line one cube thick), the read-back under the "centre" rule, and the "centre" rule itself. All three have a fix that was tried here. With them, the method reaches the level of today's automatic weights on most clean bodies and keeps its advantage on broken ones.

## 🎨 For artists
- ✅ **Every point gets weights**, also on inverted, holed, nested and overlapping shapes. Confirmed.
- ⭕ **The soft joints are not a law of the method.** A bone is treated like a thin hot wire in a thick arm, so its pull is weak. Give the bone a core about half as thick as the arm, and the elbow bends as today: volume lost near a 90 degree bend is 9 % today, 26 % in the prototype, 9 % with the core.
- ✋ **Fingers.** The proposed "centre" rule does separate the fingers of the dressed body, but on a small gap it is luck: move the grid half a cube and two tubes that leaked 0 % leak 18 %. Cutting a link where the line between two cubes leaves the body gave 0 % for every real gap tried.
- 🔁 **Turn the hand by 7 degrees and 13 % of its points change by more than 0.1.** With the core and the patches: 2 %.
- 🤝 **Fewer self intersections is not a real advantage.** It comes from the soft joints. With joints as tight as today, the count is back at today's level.

## 📏 The two design rules
1. **Heat balance only, no distances through the volume: respected.** Every place that walks over cubes was read:

| Place | What it does | Judgement |
|---|---|---|
| `flood_outside` | yes/no: reached from the border | allowed |
| `Cubes.heated` | layer by layer flood, only yes/no is kept, the layer number is never used | allowed |
| `Stencil` | which of 8 cubes are linked, yes/no | allowed |
| `nearest_cubes` | straight-line nearest cube to a point | allowed; but it ignores gaps and walls |
| `solve_region` | region from a coarse heat solve, grown by one block | allowed; off by default |
| `bone_sources` clamp, `thickness` | straight line, straight ray | allowed |

2. **Numpy only: respected** in the imports. (`mathutils` ray tree and `bpy` ship with the program. scipy is used only in a check outside the method.)

The core tried here uses the straight-line distance to the bone only to decide which cubes are tied to it. The weights still come only from the heat balance.

## 🔎 Findings, most serious first

**1. The bone is a wire, so the blend is wide, drifts with the cube size, and is unstable.** (`vh_graph.bone_sources`)
- Heat from a line falls off with a logarithm of its thickness. The finer the cubes, the thinner the wire, the weaker its pull. There is no final answer to converge to.
- Own model of a round tube (direct solve), blend width in radii: wire 1/8 = 3.4, 1/16 = 3.9, 1/32 = 4.3, 1/64 = 4.7, 1/128 = 5.1. It keeps growing.
- The method, 32 / 64 / 128 / 256 / 400 cubes: touch 4.24 / 4.38 / 4.55 / 4.70 / 4.88, centre 2.65 / 3.50 / 4.03 / 4.50 / 4.74. "4.4 radii" is what this range of cube sizes gives, not a constant. It looks constant because "touch" also thickens the body on coarse grids, which hides the drift.
- **Short bones never win.** Own weight at the end of a child bone 4 / 2 / 1 / 0.4 radii long: 0.95 / 0.77 / 0.51 / 0.24. The record does not mention it. It fits the weak foot and toe results.
- **The joint snaps to half cubes.** Joint at 0.010 or 0.020 of a 0.0625 cube grid: blend centre stays at 0. "0.500 at the joint" holds because the test is symmetric and the grid is centred on it. Error up to about a third of a cube.

**2. "Centre" depends on where the grid falls.** Two tubes, 64 cubes, leak in % with the grid moved 0 / 0.25 / 0.5 / 0.75 cube:

| Gap in cubes | centre | centre + cut links (patched) |
|---|---|---|
| touching | 13 / 20 / 24 / 20 | 13 / 0 / 0 / 0 |
| 0.13 | 0 / 20 / 23 / 20 | 0 / 0 / 0 / 0 |
| 0.32 | 0 / 13 / 19 / 13 | 0 / 0 / 0 / 0 |
| 0.64 | 0 / 0 / 19 / 0 | 0 / 0 / 0 / 0 |
| 0.96 | 0 / 0 / 10 / 0 | 0 / 0 / 0 / 0 |

The record's zeros come from the odd, centred grid, which always puts a cube centre in the middle of a symmetric gap. On the dressed heavy body the fingers did stay apart at 256 and 320 cubes also with the grid moved (0 to 0.09 %).

**3. "Centre" cuts off single-sheet parts.** A one-sheet wing growing from a thick body: wing weight jumps from 0.00 to 1.00 within one step at the root (touch: 0.06, 0.24, 0.43, 0.72, 0.89). The shell cube between body and sheet is thrown away. No warning. **Patched:** 0.07, 0.25, 0.43, 0.73, 0.89.

**4. "Centre" reads the skin badly.** Points without a usable cube take one nearest cube. That value is a real solution of the balance, but it is the same for all points near that cube, and it can come from across a gap. On a turned tube, points of one ring differ by 0.23 (touch 0.04). **Patched** by reading slightly below the skin, where heat is the same because none leaves through the skin: 0.08, no nearest-cube points on the tube. The ring difference falls about threefold when cubes are halved.

**5. Stability.** Points that change by more than 0.1 (%), same cube size:

| | hand, half cube | hand, 7 degrees | dog, half cube | dog, 7 degrees |
|---|---|---|---|---|
| touch, as delivered | 17.0 | 13.4 | 12.9 | 8.5 |
| centre, as delivered | 27.8 | 20.9 | 25.3 | 17.3 |
| centre, patched | 21.2 | 15.3 | 21.7 | 13.4 |
| touch + core | 4.3 | 2.8 | 2.4 | 0.8 |
| centre + core, patched | 4.0 | 2.4 | 4.6 | 2.9 |

- One step of resolution (4 cubes): hand 5 to 6 %, dog 1 to 12 % (touch). The light body is much calmer (0.3 to 2.7 % with "touch").
- Moving one ordinary point by 0.1 % of the size: no visible change. Moving the **highest** point by one cube shifts the whole grid: 6 % (hand) and 10 % (dog) of the points change by more than 0.1. So "position does not matter" is true, but turning and editing do matter.
- Mirror: light body and dog are symmetric to 0.001 (all points mirrored). Good.
- In a pose the effect on the hand at 7 degrees is 0.23 % of its size on average, 5.8 % at worst.

**6. The 4-bone cut.** It throws away 6 to 8 % of the weight on average, up to 47 % at one point (dog 8.0 %, one point in twenty over 34 %). In an even pose that moves points by up to 1 % of the body size (hand 4.3 %), and the 1 % most stretched edges go from 1.14 to 1.21 times on the dog. Visible as small dents on the torso, not as tears. It is mostly a result of finding 1: with the core 0.8 to 2.2 % is thrown away.

**7. Smaller defects**
- Old weights: a group that already exists keeps its values where the new weight is 0; sums reached 2.0. **Patched.** A locked group is overwritten; decide this with "Protect".
- Sharpness below 1 makes a visible step, because values under 0.005 are removed first: at 0.5 the first kept value is already about 7 %. Not patched.
- One stray vertex far away makes the cubes larger than the body (400 units away: cube 2.1 for a body 0.5 thick) and the reply still says ok. One invalid (not a number) position stops the script with an error. Not patched.
- A trough (top third of a tube missing) loses 22 % of the inside; weights off by up to 0.11. Known in the record.

## ✅ What is right
- **Balance and limits.** The system was rebuilt from the solid cubes and solved directly. Largest difference: hand 0.0002, dog 0.0005, heavy body at 160 cubes 0.0007. Direct sums are 1 within 1e-14 and values stay in 0 to 1. The delivered solver leaves this range by at most 0.0003 and the points are cleaned to a sum of 1.
- **Inside/outside** was correct on: inverted faces, 5 to 50 % of the faces flipped, one missing face with up to 20 % flipped, tube in tube, hollow tube, overlapping tubes with one inverted, a cup, shirts over a body. No silent failure found with "touch", except lost volume at large openings.
- **Contract:** nothing else in the scene changed; second run identical; mirrored and unevenly scaled objects give the same weights; pieces with only edges or no points do not fail.

## ⭕ How to get a joint as tight as today
Today's width is 1.62 radii. A wide blend is not inherent to a heat balance; it is inherent to thin sources. From the own model:

| Change | Blend width in radii | Judgement |
|---|---|---|
| Held core of 0.1 / 0.25 / 0.4 / 0.5 / 0.75 of the body radius | 3.2 / 2.3 / 1.7 / 1.35 / 0.65 | ✅ The right lever. No longer depends on the cube size |
| Sink: every cube tied to its own bone, rate 1 / 2 / 4 / 8 per radius squared | 2.7 / 2.1 / 1.55 / 1.1 | Works too, needs to know the owner of each cube, so it can leak over a gap |
| Less conductance along the bone, 1/2, 1/4, 1/8 | 3.2 / 2.2 / 1.6 | Needs a direction per cube; bad on slanted bones |
| Same conductance everywhere, but other value | no change | It cancels out |
| Sharpness 2 on the finished weights | about 2.1 | Hides the width, keeps the instability and short-bone problem |

**For the joint ring:** with a wire, leaving the zone at the joint free does almost nothing until it is wide (0 / 1 / 2 / 3 radii free: 3.8 / 4.0 / 4.3 / 4.8), and it can never make the joint tighter. With a core of 0.5 it is a real control (1.35 / 1.6 / 2.2 / 2.9); with 0.75 it runs from 0.65 to 2.5. **So the core has to come before the ring.**

**Tried in 3D** (`patched/vh_core.py`, option `core=0.5, tie=100`, off by default): thickness from straight rays around the bone, core cubes tied to the bone by one extra link of the balance, soft edge of one cube. Width 1.56 radii (centre). The joint sits within 0.04 cube of its place (measured with core 0.4). Volume lost within 2 radii of the joint at 45 / 90 / 120 degrees: today 3 / 9 / 13 %, delivered 8 / 26 / 39 %, sharpness 2 3 / 12 / 18 %, core 3 / 9 / 14 %. Light body, elbow and knee: today -0.11 and -0.28 l, delivered -0.23 and -0.61, sharpness 2 -0.14 and -0.36, core -0.13 and -0.33.

Bench, *today / touch / centre / centre patched / centre patched + core*:

| Case | Wrong part % | Limb follows | Volume change % | New self hits |
|---|---|---|---|---|
| hand | 3.9 / 7.6 / 6.6 / 6.5 / 4.9 | .95 / .93 / .93 / .94 / .94 | 7.6 / 11.3 / 8.5 / 8.8 / 8.9 | 302 / 209 / 230 / 231 / 294 |
| foot | 5.4 / 12.4 / 7.5 / 7.4 / 6.4 | .89 / .76 / .82 / .83 / .83 | 6.4 / 7.5 / 6.3 / 6.7 / 5.9 | 0 / 0 / 0 / 0 / 11 |
| light body | 0.65 / 2.4 / 1.6 / 1.6 / 0.26 | .98 / .94 / .95 / .95 / .96 | 7.6 / 7.0 / 7.2 / 7.2 / 8.0 | 64 / 4 / 8 / 8 / 47 |
| arm on torso | 0.72 / 3.2 / 1.9 / 1.8 / 0.61 | .98 / .99 / .95 / .99 / .96 | 5.5 / 6.3 / 6.1 / 6.0 / 7.4 | 46 / 82 / -15 / -15 / 23 |
| legs together | 0.66 / 3.2 / 1.8 / 1.7 / 0.34 | .98 / .92 / .92 / .93 / .96 | 7.7 / 5.4 / 6.9 / 7.1 / 8.0 | 36 / 31 / 34 / -10 / 27 |
| dog | 0.26 / 0.08 / 0.03 / 0.03 / 0 | .98 in all | 9.8 / 8.5 / 7.5 / 8.1 / 8.0 | 119 / 106 / 121 / 118 / 139 |
| bird | 1.3 / 1.8 / 1.7 / 1.7 / 1.2 | .96 / .96 / .95 / .96 / .96 | 9.9 / 5.3 / 4.8 / 6.0 / 7.7 | 119 / 111 / 124 / 122 / 112 |
| heavy, dressed | 0.80 / 5.1 / 1.5 / 1.3 / 0.60 | .98 / .95 / .95 / .97 / .97 | 6.1 / 9.5 / 7.8 / 7.7 / 6.2 | 1143 / 110 / 210 / 109 / 804 |
| realistic body | 0.69 / 3.6 / 3.0 / 3.0 / 0.99 | .98 / .94 / .96 / .94 / .97 | 7.9 / 11.1 / 8.9 / 8.6 / 7.6 | 821 / 276 / 338 / 520 / 815 |
| stylized body | 0.51 / 2.5 / 1.5 / 1.4 / 0.50 | .96 / .87 / .92 / .93 / .95 | 8.6 / 12.8 / 10.0 / 10.1 / 9.6 | 1859 / 1141 / 1486 / 1491 / 1951 |
| loose pieces | 0.52 / 2.4 / 1.8 / 1.8 / 0.23 | .98 / .94 / .94 / .94 / .97 | 7.6 / 6.9 / 7.0 / 7.0 / 8.0 | 55 / 7 / 4 / 4 / 36 |

The core is not free of trouble: limbs still follow a little less than today, hand, foot and realistic body still have more wrong-part weight than today, and on the hand the 1 % worst edges stretch more (3.1 times, 2.4 without the core; own test pose). The values 0.5 and 100 are a first guess that was not tuned.

## 🧱 Recommendation on the solid rule
**Neither rule as it stands.** Use "centre" with the two patches **and cut every link whose straight line between two cube centres leaves the body.** The rays of the inside test already know this. It needs no threshold, and works on gaps smaller than a cube. On the heavy body it cut 2 to 29 links and took the last 0.09 % of finger leak to 0. It is written as a test only (`tests/t7_gap.py`), because walls are another step. Limits: it needs consistent face directions, it does not help where skins touch exactly on a cube centre (13 % left in one grid position) or where parts are fused into one skin.

## 🐢 Cost
- The form of the model (cubes x bones) holds roughly, the constant does not: 0.95 us at 29k cubes, 1.8 at 109k and 185k, 2.3 at 421k, on a machine busy with other work. The record says 0.65. Its seconds are best cases on a quieter machine.
- The solve is 80 to 90 % of the time on bodies. Each bone needs 8 to 10 rounds. The bounding box holds 16 to 18 times more cubes than the body.
- C++: a round is limited by reading and writing memory, by estimate 0.03 us per cube and bone for all rounds on one thread. A 10 to 20 times faster solve is plausible, so a heavy body in one to a few seconds. This is an estimate, not a measurement.

## 📝 What the record gets wrong
- **Overstates:** "the blend is about 4.4 times the radius" (drifts, see 1); "'centre' removes it" and "about one third of a cube was enough" (grid position); "0.500 at the joint" (symmetric test); fewer self intersections as a gain (side effect of soft joints); "where the character stands does not matter" is true but should say that turning does.
- **Understates:** what the method can do. Wide joints are listed as a property; they are a property of the thin source. "Volume kept 0.94" is over a tube 16 radii long; near the joint it is a loss of a quarter.
- **Missing:** short bones, joint snapping, the single-sheet seam, blotches with "centre", sensitivity to turning.
- **Fair and reproducible:** the comparison with today is made at the origin, where today works best. Elbow, knee and leg numbers of the light body were reproduced (within 0.01 litre; leg leak the same after rounding). The known defects list is honest.
- **For an artist:** "4 of 6 axis rays see a non-zero winding" and similar belong only in the technical part, and there they are. The artist part reads well.

## 🚫 Not checked
- The record's full bench of 32 cases was not run again as delivered; its stored numbers were used for "today", "touch" and "centre". The patched versions ran on 12 cases.
- Cut links together with the core; cut links on the bench; creases a cut may cause.
- Stability of the patched version on bodies (only hand and dog). The volume test on the tube ran before the last change to the "centre" fill.
- Other values of core and tie on characters, bones outside the body with a core, faces (the head only through the bench).
- Self-intersecting single meshes other than overlapping tubes; eyelids; ears.
- Memory use, threads, `region`, 100 m tests, real window, undo, other systems.
- C++ speed. No other weight tool was run or read.

## Files
`patched/` (method with fixes and the optional core), `patch.diff`, `tests/` (own scripts), `out/` (raw output, pictures), `bench/` (copy of the bench), `run.sh`. Run: `run.sh <orig|patched> <script> [arguments]`; `tests/axi.py` and `tests/direct.py` in a system Python with scipy.
