# 🧪 Test bench for automatic weights, version 2 (#7356)

> Record of bench version 2, the one shipped here. Its new cases and measures had no review of their own; the last review (of the merged method) re-ran 11 cases and recounted the results. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 1️⃣ What and why

The first bench could give a good score to bad weights, and it hardly tested parts that touch. Version 2 fixes what the review asked for: 52 cases, measures marked with how far they can be trusted, a list of what worked before any number, side by side pictures, and a check that runs deliberately bad methods against today's. Four methods have been run through it: today's "With Automatic Weights", envelope weights, the repair, and the repair with "centre" on. The volume method is not run yet. **The bench is fit to find what is broken. It is not fit to declare a winner from one number.**

## 2️⃣ For the artist

### 🎯 Why

We are about to decide whether a new way of making weights is worth building. The test must punish a stiff elbow, a leaking finger and a crash, or it will send us the wrong way.

### ✅ What the scoreboard can tell you

- **Did it work at all.** No weights, a crash, or a silent "stick every point to the closest bone" show as ❌, with no numbers beside them.
- **Is a joint dead.** A knuckle or elbow that no longer bends is counted.
- **Does weight leak** to the next finger or the other leg.
- **Does the same character give the same weights** after it was moved, turned, resized, or saved with an unapplied scale.
- **What it looks like.** Ten cases show the methods next to each other: front, side and the left hand.

### ⚠️ What it cannot tell you

- **Whether the blend is beautiful.** No person's hand-painted weights are available here to compare with.
- **Stiff weights with no blend at all** get past every ✅ measure. Only two ⚠ measures and your eyes catch them.
- **A winner from one number.** A method is better only if it loses on no ✅ measure, on neither "points to repaint" nor "all or nothing borders", and looks right in the pictures.

### 🔧 What today's weights get wrong, and what the repair does

| Situation | Today | Repair | Repair with "centre" |
|---|---|---|---|
| 🐜 Character 100 times smaller | nothing weighted | ✅ fixed | ✅ |
| 🧱 540,000 points | nothing weighted | ✅ fixed, about 2 minutes and 4 GB | ✅ |
| 📦 Hidden pieces under the skin | 16 points stay behind | ✅ fixed | ✅ |
| 📍 Light biped 100 m from the origin | nothing weighted | ❌ every point glued to one bone | ✅ only this fixes it |
| 📍 Body 8 or 100 m away | 23 to 25 of 42 joints dead | no change | ✅ only this fixes it |
| 📍 Hand 2 or 5 m away | 35 % and 87 % of points change | no change | ✅ only this fixes it |
| 📍 Head 0.5 m away | 15 % of points change | no change | ❌ no change (too close for "centre") |
| 🔃 Face normals pointing inwards on an arm and the head | 12 % of points change | no change | no change |
| 👕 Clothes, holes, cut neck, turned, touching parts, unapplied scale | weighted | same weights | same weights |

Envelope weights always give something and never care where the character stands, but most joints are dead and most of the surface needs repainting.

## 3️⃣ Technical details

Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless, one process per case and method. The bench starts from the review's patched copy. Applying the review's diff to the first bench reproduces that copy exactly, the joint radius fix included; only the default output folder of the runner differed.

### 🧩 What changed against the review's copy

| Change | Note |
|---|---|
| Real contact cases | `female_legs_touch`: legs pressed flat together, 8.2 % of leg surface within 2 mm (old case 0.3 %). `heavy_arm_touch`: upper arm and forearm pressed onto the body, 3.5 % within 2 mm and 6.7 % within 5 mm (old case 0.9 % and 2.3 %); hands moved out whole, 30 % of the hand within 10 mm |
| `hand_closed` | The little finger now swings 5.5 degrees at the palm bone (before: 39.5 at the knuckle, it looked broken). It touches the ring finger only near its base (0.3 % within 2 mm). Index and ring against middle: 2.6 to 3.0 % within 2 mm |
| Distance | head and hand moved 0.5, 2 and 5 m along each axis |
| Turned | female body turned 7 and 30 degrees about a vertical and a tilted axis; the fixed poses turn with it |
| Artist files | unapplied object scale 0.01 (mesh and armature), flipped normals (left arm and head), two vertex groups of no bone, old wrong weights in the deform groups |
| Measures | "all or nothing borders", fill and fallback counts, NaN weights fail a case, "points to repaint" includes border points |
| Tables | trust mark in every title, medians per character and per situation (none over all cases), table of same character moved or stored differently, `†` where a number is not valid |
| New files | `compare.py` (pictures), `sanity.py` (bad against reference), `touch_check.py` |

A first version of `heavy_arm_touch` also flattened the hands into the thigh. That alone made 6 finger joints dead for today's method. It was the case's fault and was changed before the final runs.

### ▶️ Run a new method

From the bench folder, any Python 3 with numpy:

```
python run_bench.py --method <method.py> --cases all --no-pictures
python make_tables.py --methods native_auto,repaired_default,repaired_centre,<name> --ref native_auto
python sanity.py --bad <name>
sh run_bfa.sh compare.py --methods native_auto,repaired_centre,<name>
```

The volume method, once finished:

```
python run_bench.py --method ../volume/methods/volume_heat.py --cases all --no-pictures
python make_tables.py --methods native_auto,repaired_default,repaired_centre,volume_heat --ref native_auto
python sanity.py --bad volume_heat
sh run_bfa.sh compare.py --methods native_auto,repaired_centre,volume_heat
```

`sanity.py` is named for bad methods but works as a per case "worse, equal, better than today" count for any method. A full run of one method took 5 to 11 minutes on a shared machine.

**The method contract is unchanged.** What the bench checks after a method ran is stricter than in the first bench. It now also flags a change of: active object, objects in the file, visibility, deform flags, pose, material count, other modifiers, and vertex groups that belong to no bone. A case is ❌ when the method raised, when the real Armature modifier poses it differently (over 0.1 % of height), when 10 % or more of points lack weight, when 10 % or more were only tied to the nearest bone, or when any weight is NaN. The reply keys `points_filled`, `points_from_nearest_bone`, `points_from_nearest_cube` and `fallback_used` are shown. Two traps for a new method: meshes may carry an object scale (use world positions), and `female_groups_stale` already has deform groups, which goes beyond the contract's entry promise (a method that calls `vertex_groups.new` there will leave the old weights in place).

### 📊 The four methods

Counts over all 52 cases:

| | today | envelope | repair | repair + centre |
|---|---|---|---|---|
| ❌ not solved | 4 | 0 | 1 | 0 |
| ⚠ solved with a problem | 1 | 1 | 0 | 0 |

Medians per character over the cases all four solved (number of cases in brackets). "Unrelated" is weight from the next finger or other leg.

| character | dead joints: today / envelope / repair / centre | unrelated %: today / envelope / repair / centre | points to repaint %: today / envelope / repair / centre |
|---|---|---|---|
| light biped (9) | 0 / 4 / 0 / 0 | 0.10 / 15 / 0.10 / 0.10 | 0.8 / 51 / 0.8 / 0.8 |
| heavy biped (5) | 0 / 36 / 0 / 0 | 0.50 / 40 / 0.50 / 0.50 | 2.0 / 80 / 2.0 / 2.0 |
| male body (10) | 0 / 34 / 0 / 0 | 0.24 / 14 / 0.24 / 0.24 | 3.4 / 68 / 3.4 / 3.4 |
| female body (7) | 0 / 38 / 0 / 0 | 0.31 / 32 / 0.31 / 0.31 | 2.2 / 87 / 2.2 / 2.2 |
| hand (9) | 0 / 15 / 0 / 0 | 0.70 / 41 / 0.70 / 0.63 | 1.9 / 66 / 1.9 / 1.3 |
| foot (1) | 1 / 10 / 1 / 1 | 1.48 / 25 / 1.48 / 1.48 | 4.2 / 44 / 4.2 / 4.2 |
| dog (2) | 0 / 20 / 0 / 0 | 0.03 / 25 / 0.03 / 0.03 | 14 / 70 / 14 / 14 (almost all border points) |
| wing (1) | 0 / 12 / 0 / 0 | 0.62 / 23 / 0.62 / 0.62 | not valid |
| head (4) | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0.1 / 0 / 0.1 / 1.5 |

The cases behind a median include moved copies, so a median can hide a distance failure. Read the per situation tables too: for 8 to 100 m away, points to repaint are 36 / 66 / 36 / 1.3.

**Time and extra memory** (shared machine, rough):

| case | today | envelope | repair | centre |
|---|---|---|---|---|
| male body | 1.7 s, 19 MB | 0.1 s | 1.3 s, 19 MB | 2.4 s, 13 MB |
| 219,000 points | 31 s, 1.2 GB | 1.2 s, 58 MB | 45 s, 1.2 GB | 26 s, 1.2 GB |
| 540,000 points | fails after 7 s | 2.7 s, 169 MB | 121 s, 3.9 GB | 133 s, 3.9 GB |

**Every loose piece alone** (`repaired_pieces_always`, 7 cases, against the default repair): no change on the separate shell, the dressed biped, the eyes and the hidden pieces. It changes 10.7 % of points on the joined shell, 13.0 % on the loose teeth and buttons, and 19.2 % on the bird wing, with no measure marked ✅ moving by more than 0.01 %. Only pictures can judge it.

### 🧨 Deliberately bad methods against today's

Run on the 44 single piece cases that are not dense (the small ones on 4 cases). "Worse / better" counts cases where today solved.

| bad method | loses on | still wins on (open defect) |
|---|---|---|
| all weight on the first bone of each part | dead joints 40/0, points to repaint 41/1, borders 44/0, wrong segment 39/0, worst edge 44/0 | ✅ unrelated 3/33, neighbour finger 1/27, other leg 3/14; ⚠ volume change 10/29 |
| nearest bone, no blend | points to repaint 40/3, borders 44/0, worst edge 44/0, roughness 44/0 | ✅ **no ✅ measure clearly loses**: dead joints 2/8, unrelated 9/15, neighbour 18/10; ⚠ weakest joint 3/37, wrong segment 1/35, volume 6/29 |
| gives up on 45 % of points | ❌ on all 44 | none |
| noise on every weight | worst edge 4/0, roughness 4/0 | equal on every ✅ measure |
| 30 % of middle finger given to ring | unrelated 4/0, neighbour 4/0, repaint 4/0 | none |
| 30 % of forearm given up the limb | wrong segment 4/0, repaint 4/0, volume 4/0 | none |
| crashes, or leaves junk in the file | ❌ on all 4 | none |
| NaN on 5 % of points | ❌ on all 4 (was only ⚠ before this version) | none |

The cases where a bad method "wins" points to repaint (`hand_far100`, `body_male_far8`, `body_male_far100`) are cases where today's weights are truly broken.

**So, for the three methods the review built:** "gives up" loses everywhere. "First bone only" loses clearly on dead joints (✅), points to repaint and borders (⚠). "No blend" loses clearly on points to repaint, borders and worst edge (all ⚠), but **not on any ✅ measure**. That defect is open: the ✅ measures alone would let it through.

### 📏 Every measure

"Weighted" means the point's deform weights add to 0.0001 or more. Weights are made to sum to 1 before measuring. "Home" is the body part of a point, labelled from skeleton and surface only. "Segment" is one bone, with both halves of a split limb bone counted as one.

| measure | exact definition | trust |
|---|---|---|
| what worked | the ❌ and ⚠ rules above | ✅ |
| points without weights | % of points not weighted | ✅ |
| filled, nearest bone, fallback | what the method reports | ✅ as far as the method is honest |
| dead joints | each limb joint turned alone 30 degrees about its own X; points of that segment beyond 1 joint radius; dead when under half of them move at least half as far as a rigid turn | ✅ rewards stiffness, never punishes it |
| unrelated part weight | mean share on bones of a part neither the home nor joined to it, outside the joint zone (2 joint radii) | ✅ with the next rows; stiff weights score well |
| neighbour finger or toe, other leg | the same share, on those points only | ✅ likewise |
| same character moved or stored differently | % of points whose weights differ by more than 0.1 (half the summed difference) from the untouched character | ✅ |
| points to repaint | not weighted, or over 0.1 unrelated, or over 0.1 wrong segment, or on an all or nothing border | ⚠ lower bound; fixed limits, not tuned |
| places to repaint | connected areas of those points | ⚠ |
| all or nothing borders | of the edges whose two ends are led by different segments, the share across which over 0.9 of the weight changes hands | ⚠ depends on mesh density: dog 14 % (42 % at limit 0.7), 540,000 points 0 %. Compare methods on one case only. Does not catch a blend that is only too narrow |
| weakest joint | smallest share from "dead joints" | ⚠ no blend scores higher than today's |
| wrong segment | weight on another segment of the same limb where no joint between them is within 2 radii | ⚠ |
| worst stretched edge (limb turns, all poses) | longest edge after / before | ⚠ one edge decides; blind to dead joints |
| segment volume change | closed volume of a limb segment at single joint bends, one fan per opening | ⚠ no blend and stiff weights score well |
| self intersections | crossing face pairs, posed minus rest, up to 40,000 faces | ⚠ counts normal contact |
| roughness, 99th percentile | half the summed difference from the neighbours' average | ⚠ finds noise |
| left and right differ | mean difference between mirrored points | ⚠ symmetric meshes only |
| time | wall clock around the method | ⚠ dense cases only |
| joined part beyond the joint zone; torso on arm, arm on torso | blend width at joined parts | ⛔ often on purpose |
| wrong part as one number (mean, worst, over 10 %) | unrelated plus joined | ⛔ |
| limb follows, rest stays | first bone of each limb only | ⛔ |
| stretch 99th percentile, edges over 1.5 or under 0.5 | all poses | ⛔ misses hard edges |
| weight change along the surface | per 1 % of height | ⛔ |
| bones per point, sum not 1, negative, memory | | ⛔ information (memory: dense only) |

`†`: on the bird wing the joint zones are too small (flat mesh), so wrong segment and points to repaint are not valid and are left out of medians.

### 🖼️ Pictures

`results/compare/`, 20 sheets: grey and coloured by one bone's weight, for male body (at the origin and 8 m away), light biped 100 m away, legs touching, arm on torso, dressed biped, loose pieces, closed hand, hand 8 m away, bird wing. Magenta is no weight. Body cases show the left hand, coloured there by the first middle finger bone. Methods that were given nearest bone fill say so above the tile: the fill itself is not visible in colour.

Looked at: male body 8 m, hand 8 m, light biped 100 m (grey); legs touching, arm on torso, closed hand (weight). They agree with the numbers. "Centre" gives a real fist where today's flattens the hand; envelope weights drag the other leg and collapse the hand.

### 🧱 What is still missing

- **A real reference.** The review asks for a character with hand-made weights (the character from a commercial library of #7180). None is available here, so no measure is calibrated against what an artist would accept.
- The test shapes of #7301, results per body area, twist and joint collapse.
- A ✅ measure that catches a blend that is too narrow or absent.

### ⚠️ Known limits and defects

- Nine characters only; three of them (male body, light biped, hand) carry 31 of the 52 cases.
- `heavy_arm_touch` has pointed shoulders (arms swung 92 degrees by a simple rule).
- Dense labels are copied from the nearest coarse point (about 1.7 % wrong, the same for all methods).
- The new border limit (0.9) and the repaint limits were chosen, not tuned.
- Bad methods were not run on the multi piece or dense cases (they only weight the first object).

### 🚫 Not checked

- The volume method. Plain Blender. Real rigs with bendy bones.
- Repeat runs: identical weights were not re-verified in this version (the nudged cases give identical weights).
- The posing was compared with the real Armature modifier for the last pose only, up to 60,000 points (200 runs, largest gap 0.016 % of height).
- 14 of the 20 sheets were not opened. Nothing was viewed in a window or animated.
- The new cases and measures have had no independent review.
