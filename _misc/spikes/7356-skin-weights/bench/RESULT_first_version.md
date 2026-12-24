# 🧪 Test bench for automatic weights (#7356)

> Record of the first bench, **superseded** by [version 2](RESULT.md). [Its review](review/REVIEW.md) led to version 2. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 1️⃣ What and why

We want to compare today's "With Automatic Weights" with a repaired version and a new method. A comparison is only fair if every method gets the same characters, the same poses and the same measurements. This folder is that bench. It has 32 cases, fixed poses, numbers and pictures, and one command to run a method through it. The first baselines are in: today's automatic weights, and envelope weights.

## 2️⃣ For the artist

### 🎯 What today's automatic weights handle

**Fine on clean characters standing at the world origin.** Biped, male body, female body, hand, foot, dog and bird wing all get every point weighted. Little weight lands on the wrong body part. Extra eyeballs, loose teeth and buttons, deleted patches, a cut neck, clothing shells, legs almost touching and arms against the torso also came out fully weighted, at about the same quality.

### ⚠️ What they do not handle

| Situation | What you see | Does Bforartists warn? |
|---|---|---|
| Character 100 times smaller | No point gets any weight | yes |
| Very dense mesh (540,000 points) | No point gets any weight | yes |
| Light biped 100 m from the origin | No point gets any weight | **no** |
| Body or hand 8 m or 100 m from the origin | Weighted, but badly wrong | **no** |
| Closed piece hidden just under the back skin | Those 16 points stay unweighted | **no** |

The distance problem is the nasty one. The character looks rigged, then bends wrong. On the hand at 8 m, about 39 % of each point's weight sits on the wrong finger or part (about 4 % at the origin).

### 🖼️ Pictures

The picture sheets are not included.

### 📦 And envelope weights?

Envelope weights reach nearly every point, at any size and any distance. But they are very unsharp: about a third of all weight sits on the wrong part (up to 80 % on hand and foot). Note that the test skeletons keep the default envelope sizes. Nobody tuned them. This is "envelope as you get it", not envelope at its best.

### ▶️ How to try your own method

Write one Python file with `compute_weights` (see `METHOD_CONTRACT.md`, it has a template). Then, from this folder:

```
python run_bench.py --method methods/my_method.py --cases all --out results
python make_tables.py --results results --methods native_auto,native_envelope,my_method --ref native_auto
```

Add `--no-pictures` to save disk. `--cases hand_realistic,body_male_realistic` runs only some. Two methods need different file names. A new run replaces that method's old files for the cases it runs.

## 3️⃣ Technical details

Run with Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless, one process per case and method. All 64 runs finished and were measured. No method broke the contract.

### 📊 Key numbers

Weight from the wrong part (mean, %) and share of a limb's points that follow a 30° turn (middle limb, 1 is best).

| case | wrong part, auto | wrong part, envelope | follows, auto | follows, envelope |
|---|---|---|---|---|
| biped_light | 0.65 | 33.2 | 0.98 | 0.82 |
| biped_heavy | 0.92 | 57.2 | 0.98 | 0.00 |
| body_male_realistic | 0.69 | 34.5 | 0.98 | 0.00 |
| body_female_stylized | 0.51 | 50.9 | 0.96 | 0.00 |
| hand_realistic | 3.88 | 77.4 | 0.95 | 0.00 |
| foot_realistic | 5.42 | 80.2 | 0.89 | 0.00 |
| quad_dog | 0.26 | 33.7 | 0.98 | 0.75 |
| wing_bird | 1.32 | 26.9 | 0.96 | 0.69 |
| head_stylized | 0.01 | 0.6 | 0.97 | 1.00 |
| biped_light_far8 | 5.46 | 33.2 | 1.00 | 0.82 |
| biped_light_far100 | failed | 33.2 | 0.00 | 0.82 |
| body_male_far8 | 7.72 | 34.5 | 0.63 | 0.00 |
| body_male_far100 | 53.8 | 34.5 | 0.43 | 0.00 |
| hand_far8 | 39.5 | 77.4 | 0.60 | 0.00 |
| hand_far100 | 62.3 | 77.4 | 0.65 | 0.00 |

Medians over cases that no method failed (auto): 99th percentile edge stretch over all poses 1.12, worst edge 2.71, limb segment volume change 7.9 % (worst segment 36 %).

Time of automatic weights: under 2 s for every case up to 12,500 points; about 24 s and about 1.2 GB extra memory at 219,000 points; at 540,000 points it gives up after about 8 s. The machine was shared, so treat times as rough.

All measures for all cases: `results/tables.md`. Difference between methods per case (weights, and posed positions in mm and % of height): same file and `results/differences.json`.

### 📍 Where the characters stand (read this before comparing with older numbers)

* **Every case now stands at the origin**: bounding box centred in X and Y, lowest point on Z = 0, mesh and bones moved, transforms applied. Distance is its own case family (`far8`, `far100`: +8 m and +100 m on each axis).
* **No earlier bench number was taken "in place".** The rig files hold the characters in a row, 8 to 14 m from the origin. The bench already removed that row offset when it built the plain skeleton. Earlier runs were therefore within a few cm of the origin (at most about 17 cm sideways) and, for some, a few cm above the floor. The 100 times larger cases had that small offset scaled up with them (up to 6 m, on a character about 180 m tall).
* Both sets are kept: `results/tables_before_recentre.md` (older placement, without the far cases) and `results/tables.md` (current). For automatic weights, the 26 shared cases match within small thresholds (2 % relative, 0.0005 for wrong part) on points without weight, wrong part, follow and stretch.
* Use `results/tables.md`. Do not compare with copies of an older bench: they lack the far cases, the current joint radius, the limb-only volume measure and the fixed placement.

### 🧍 Skeletons

The deform bones of the Rigify rigs became one plain armature. Parents follow the matching original bones; split limbs chain to each other; control bones are skipped; the tail of the dog and bird hangs from the hips. Bendy segments are 1. Envelope sizes are copied from the rig (all defaults). Face bones are removed from bodies, except in `body_male_face`; the head case keeps all its bones.

At rest the plain skeletons match the original rigs: bone gap at most 0.007 mm, bound mesh offset at most 0.0075 mm (all 10 bases). The bench poses the mesh with its own numpy skinning; against Blender's Armature modifier the largest gap was 0.015 % of height (at 100 m), usually far less (not checked on the dense cases).

### 🧩 How the cases were made

| family | cases | made how |
|---|---|---|
| base | 9 | the rig file's mesh, untouched, no subdivision |
| size | tiny, huge (2 characters) | mesh, bones and envelope sizes times 0.01 or 100 |
| distance | far8, far100 (3 characters) | moved +8 m or +100 m on X, Y and Z after standing on the origin |
| own pieces | eyes, face | eyeballs as separate objects; face bones kept |
| loose pieces | loose | 2 eyeballs, 6 teeth, 4 buttons in the same mesh, partly inside |
| hidden pieces | floating | 2 closed 22 mm cubes 8 mm behind the back skin, same mesh |
| open meshes | holes, neckcut | 4 face patches deleted; every face above the neck base deleted |
| clothes | dressed, shell separate, shell joined | hair, shirt, shoes, trousers as base meshes (thickness modifier not applied); torso copy pushed out 12 mm |
| touching | legs together, arm on torso | mesh and bones moved: inner leg gap 1.6 mm; arms swung about 87° down to 2 mm from the sides |
| dense | 200k, 500k | edges cut 6 or 10 times, flat: 218,738 and 540,146 points |

### 🕺 Poses

Fixed, written as data in `benchlib/poses.py`. Each major joint alone at 45° and 90° (elbow, knee, shoulder up, forward and down, hip, leg out, wrist, fingers curled, spine twist and bend, neck), plus full-body stress poses. Hand, foot, dog, wing and head have their own lists. Poses that would move nothing on a skeleton are skipped (the light biped has no finger bones).

### 📐 Exact definitions

* **Points without weights**: deform weights add up to less than 0.0001.
* **Sum not 1**: off by more than 0.01. Blender evens this out while posing, so it is not an error by itself. **Bones per point**: weights above 0.001.
* **Body parts**: labelled from the skeleton and the surface only, never from a method's weights. A point is seeded where its nearest part is closer than 0.6 times the second; labels then grow along surface edges. A point may use its own part, and a neighbouring part only within 2 times the joint's half thickness (median of 16 rays; mean of the 8 nearest points if rays miss).
* **Weight from the wrong part**: share of the point's normalised weight on parts it may not use. Reported: mean, worst point, points over 10 %. Pairs: neighbouring finger or toe, other leg, torso on arms, arm on torso.
* **Limb follows its bone**: turn the first bone of each limb 30° about its own X. Share of that limb's points (those that should move more than 1 % of limb length) moving at least half as far as rigid.
* **Rest stays**: share of other points, beyond 2 joint radii, moving less than 1 % of limb length.
* **Worst stretched edge**: longest edge length after divided by before, in those turns.
* **Edge stretch over all poses**: worst, 99th percentile, share over 1.5 times and under half. Edges shorter than 0.00001 of the height are ignored.
* **Segment volume change**: single-joint poses, limb segments only; largest connected patch of the segment, openings closed with a fan; flat patches skipped.
* **Smoothness**: weight difference across an edge (half the sum of absolute differences), scaled to an edge of 1 % of height; mean and 99th percentile. Lower is smoother, not automatically better.
* **Self intersections**: crossing face pairs without a shared point, posed minus rest, summed; only up to 40,000 faces.
* **Time**: wall clock around the call. **Memory**: peak working set above the level before the call, sampled every 20 ms.
* The "limb follows" and "stretched edge" definitions come from the earlier auto-rig comparison research; the code here is new.

### 🚫 What the bench cannot judge

* **Whether a deformation looks good.** There is no ground truth. Low wrong-part and low stretch can still look ugly.
* **Read numbers together.** A very rigid method (everything on the nearest bone) scores well on wrong part. A failed case shows stretch 1.00 and volume change 0, which looks perfect and means nothing: check "points without weights" first.
* In the difference table, a case one method failed shows a flat 0.50 weight difference. That is the failure, not a measurement.
* Wrong part says almost nothing on the head bust (only head and torso can be told apart; all face bones count as one part) and is weak on the trunk of the bird wing (very few torso points).
* Pair measures are empty where a skeleton has no such parts.
* The thumb-only and hole poses are approximations; in the thumb-only pose the thumb hides behind the palm.
* Self intersection counts can be negative and are not computed for dense meshes. Volume change is not computed for the head.
* Memory 0 or "-" means too small or too short to see.

### 🔍 Not checked

* Not every picture was looked at, only a sample.
* The cause of the distance failure was not verified by this bench. It was reported by a separate review of the solver; the bench only measures the effect.
* The cause of the 540,000 point failure was not looked into.
* Not run in plain Blender, only Bforartists.
* The repaired and new methods were not run through this bench yet.
* No animation playback, only fixed poses. No IK is used.
