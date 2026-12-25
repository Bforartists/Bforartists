<!-- What it is: the result record of the merged "With Volume Weights" candidate (issue #7356).
     Must never: claim a test that was not run. -->
# With Volume Weights: the merged candidate

> **Read with [the review](review/REVIEW.md).** Where the two differ, the review's number counts. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

> **What the review changed in the reading of this record:** the repair with "centre" also works where today's method stops and after a move far away (except the head and flipped faces); the long edges are a few, at the armpit and the thumb web, not an uneven surface in general; a thick sleeve fails without any warning; the method overwrites radii that a rig already carries; unequal sibling bones show one ring size.

## ⚖️ What and why

Bforartists can make skin weights automatically. Today's method works on the surface of the body and fails on some common meshes. The candidate spreads "heat" from the bones through small cubes inside the body instead. It now also has walls along the surface, joint rings, cut lines, protected parts and clothes handling in one method. **It is not better than today's method by the agreed rule.** It is better on several measures, mostly fingers, toes and weight on unrelated parts. It is worse where limbs bend, where two surfaces cross each other, and on rigs that carry their own envelope radii.

## 🎨 For the artist

**Why try it**
- Less weight on the neighbouring finger or toe: better in 32 of 32 cases that have them.
- It still works where today's method stops: a tiny body, a mesh with 500,000 points, and a model far from the world origin.
- Moving the model far away does not change the result.

**What you get**
- Weights for every point. In the 52 test cases the method never failed to run.
- A ring at each joint. Its size is the envelope radius of the bones. A wider ring gives a softer joint.
- Cut lines where weight must not cross.
- Protected parts that keep your painted weights.
- Clothes: by default they are solved together with the body. Copying from the skin below is an option.
- A warning that counts the places where surfaces of different parts cross.

**How it can bite you**
- **Rigs from rig generators:** many write their own envelope radii. The method takes those as your choice. On one generator the joints then get almost no blend. Use the "measure" variant on such rigs.
- **Skins pushed into each other:** today's method keeps two crossing tubes apart. The candidate does not.
- **Bent limbs:** the surface stretches unevenly. The worst edge is often much longer than with today's method.
- **Thick sleeves joined only at one end:** the lower part of the sleeve gets no weight from the lower arm bone, unless you use the clothes copy option.

## 🔧 Technical details

### What the method is

- A heat balance in cubes that fill the inside of the body. Heat balance only, no distances through the volume.
- A cube is solid if its centre is inside. The core of each bone is held fixed (core 0.5, tie 100).
- Walls along the surface stop heat between parts that are close but not joined (wall tolerance 0.02).
- A ring changes the blend at one joint by a factor: ring radius divided by the measured radius. A factor of 1 adds nothing.
- Connected sibling bones are written one common radius, so that a change in Edit Mode is not read as a drag.
- Rings at their measured size, no cuts and no protected points: the plain solver runs. Otherwise a second path keeps the whole weight field in memory.

### Does the merge keep what was reviewed?

| Check | Result |
|---|---|
| Rings, cuts, protect and clothes unused, against the walls version, 7 cases | largest difference 0.0 on both code paths |
| Same, dog, radii left on "auto" | largest difference 0.120; 43 points differ by more than 0.001, because 4 rings are read as set by hand |
| Same, dog, radii "measure" | 0.0 |
| Ring width on test tubes | grows with the ring size on every tube tested |
| Ring drag on a simple biped and a hand, against a full new solve | largest difference 0.007 |
| Protected painted weights | changed by 0.000 |
| Second run on the same rig | 0 change, 0 rings read as dragged |

The reviewed ring version was built without walls and with a different core size. The ring maps were therefore measured again. The natural blend width is 1.34 body radii at the default cube size on the test tube (1.49 to 1.57 only with finer cubes). *(Corrected after the review.)*

### Joint rings

- On a straight tube the blend width (in body radii) for ring factors 0.125, 0.5, 1, 2 and 4 is 0.42, 0.79, 1.34, 2.87 and 6.00. *(Corrected after the review.)*
- Below about half a cube the cube size limits the width.
- Short bones cap the width. With a child bone of 2, 1 and 0.5 body radii the widest blend a ring can reach is 1.73, 1.35 and 1.34; the natural width is 1.34 in all three. *(Corrected after the review.)*
- A ring above about 1.5 to 2 times the measured size stops changing much on short bones.
- **The hip ring still works backwards.** Ring factors 0.25 to 4 gave a blend of 0.37, 0.40, 0.36, 0.30, 0.26.

### Cut lines, protect, clothes

| Test | Result |
|---|---|
| Leak across a web with no cut (mean / largest) | 0.78 % / 5.4 % |
| Line on one side | 0.01 % / 1.1 % |
| Lines on both sides | 0.00 % / 0.00 % |
| Line that stops at 80 % / 50 % | 0.20 % / 4.3 % and 0.36 % / 4.3 % |
| Painted band instead of a line | cuts nothing (0.78 %); two warnings |
| Weight step at a protected border (8 / 16 / 32 cubes across) | 0.07 / 0.23 / 0.29 |
| Vertex group locked by the artist | **is overwritten** |

| Skirt on a simple biped, hip turned 90 degrees | Points under the skin (worst) | Largest cloth stretch |
|---|---|---|
| today | 33 (45 mm) | 2.55 |
| one body | 30 (25 mm) | 3.81 |
| copy | 16 (18 mm) | 18.93 |

In a crouch the largest stretch with "one body" was 7.03 (today 2.25). A loose sleeve solved as one body changed 17 skin points by more than 0.1 (largest 0.28).

### Test set

52 cases made from 9 characters. So each case is not an independent result. The tables give both counts. "w / e / b" means worse / equal / better. Today's method failed 4 cases, so only 48 can be compared with it. The repaired method is today's method with its repair step, in the "centre" variant.

**The rule:** better only if no must-have measure, repaint count or border count gets worse, case by case.

| | against today | against repaired |
|---|---|---|
| Cases that keep the rule | **22 of 48** | **23 of 52** |

| Character | light biped | heavy biped | male body | female body | hand | foot | dog | wing | head |
|---|---|---|---|---|---|---|---|---|---|
| kept vs today | 7/9 | 0/5 | 0/10 | 7/7 | 0/9 | 1/1 | 2/2 | 1/1 | 4/4 |
| kept vs repaired | 8/11 | 0/6 | 0/11 | 7/7 | 0/9 | 1/1 | 2/2 | 1/1 | 4/4 |

| Measure | against today, w / e / b | against repaired, w / e / b |
|---|---|---|
| points without weight | 0 / 47 / 1 | 0 / 52 / 0 |
| joints that do not bend | 2 / 39 / 7 | 3 / 49 / 0 |
| weight on unrelated parts | 3 / 20 / 25 | 4 / 24 / 24 |
| neighbouring finger or toe | 0 / 0 / 32 | 0 / 0 / 34 |
| other leg | 6 / 22 / 6 | 7 / 25 / 6 |
| points to repaint | 14 / 12 / 21 | 22 / 10 / 19 |
| all-or-nothing borders | 17 / 25 / 6 | 17 / 27 / 8 |
| weakest joint | 23 / 13 / 8 | 31 / 16 / 1 |
| wrong segment | 21 / 12 / 10 | 26 / 18 / 3 |
| worst stretched edge in limb turns | 37 / 3 / 8 | 39 / 3 / 10 |
| volume change | 2 / 16 / 26 | 3 / 23 / 22 |
| roughness | 30 / 6 / 12 | 29 / 6 / 17 |

24 cases carry a caution mark: some points took their weight from the nearest heated cube (1 to 138 points with the default wall tolerance). *(Corrected after the review.)*

### Two other settings

**Wall tolerance 0.25 instead of 0.02.** The same rule counts: 22 of 48 and 23 of 52. Against 0.02 it is better in one case each on other leg, stretched edge, volume and roughness, and worse in one case on stretched edge. Against today it has one case fewer that is worse on unrelated parts, stretched edge, volume and roughness. **The difference is too small to choose by.** The default stays 0.02.

**Radii "measure".** Rings are measured again on every run. The rule counts become 23 of 48 and 25 of 52. Joints that do not bend: 0 / 41 / 7 against today. It cannot keep a ring that was dragged by hand. These figures are put together from 8 new runs and 44 runs of the default, which took the identical code path in those 44.

### What it does better than today

Share of weight, median per character (candidate, then today):

| | heavy biped | male body | female body | hand | foot |
|---|---|---|---|---|---|
| neighbouring finger or toe | 0.0031, 0.0089 | 0.0106, 0.0140 | 0.0121, 0.0164 | 0.0097, 0.0124 | 0.030, 0.040 |
| unrelated parts | 0.0029, 0.0050 | 0.0020, 0.0024 | 0.0025, 0.0031 | 0.0055, 0.0070 | 0.0113, 0.0148 |

- Model moved far from the origin, or armature offset: difference 0.0 % of points (today up to 96 %).
- Flipped faces: 0.3 % of points differ (today 12 %).
- Stale or foreign vertex groups: no effect.
- Volume change in limb turns is lower in 26 cases and higher in 2.

### What it does worse than today

| Median per character (candidate, today) | male body | female body | hand | head |
|---|---|---|---|---|
| worst stretched edge | 3.17, 1.52 | 4.68, 1.67 | 2.72, 1.61 | 2.67, 1.28 |
| weakest joint (higher is better) | 0.54, 0.73 | 0.61, 0.70 | 0.70, 0.81 | |
| points to repaint | 4.49 %, 3.39 % | 2.27 %, 2.2 % | 3.0 %, 1.93 % | 0.29 %, 0.07 % |
| roughness | 0.219, 0.200 | 0.182, 0.146 | 0.289, 0.224 | 0.385, 0.265 |

- Other leg, heavy biped: 0.0040 (today 0.0029).
- All-or-nothing borders: male body 1.31 % (today 0), hand 3.09 % (today 0), head 0.46 % (today 0.09 %).
- Wrong segment: male body 0.040 (today 0.016), female body 0.013 (today 0.0066).
- Worst stretched edge is also higher on the heavy biped (2.03, today 1.43) and foot (1.59, today 1.37).
- A turned model changes the result: hand 4.0 % of points (today 0), female body 1.8 to 3.5 % (today 0 to 0.2 %).
- **A rescaled model, radii "auto":** tiny and huge copies differ at 38 to 42 % of points, by up to 1.00, because all rings are read as set by hand. With "measure" they match.

### Where it fails

**Rigs that carry their own envelope radii.** Counted on real rigs from rig generators:

| Rig | Rings read as set by hand | Ring factor |
|---|---|---|
| Rigify, two rigs | 0 of 34, 0 of 159 | |
| Mixamo, two rigs | 0 of 24, 0 of 64 | |
| Auto-Rig Pro | 49 of 59 | median 0.6, smallest 0.13 |
| CloudRig, two rigs | 20 of 20, 48 of 48 | 0.02 to 0.06 (almost no blend) |
| Rig Creator, two rigs | 173 of 175, 175 of 175 | 0.04 to 4.21 |

All of these numbers are with radii "auto". The fault is in how our method reads radii, not in these rigs. On one CloudRig rig, 198 edges had a weight jump above 0.5 with "auto" and 126 with "measure". A possible repair: only honour a radius that the drag tool has marked. It is not built.

Other cases where a radius is misread:
- The body was edited after the first run (1.3 times thicker: 3 of 3 rings read as set).
- A joint was moved in Edit Mode.
- A ring was dragged to exactly a default value: it is ignored.

**Crossing surfaces.** Two tubes, radius 45 mm, length 0.5 m, pushed into each other. Today and repaired: no leak, no lost points, in 3 positions each. Candidate, 7 grid positions and turns, 5.5 mm cubes:

| Pushed in | Leak, mean / worst | Points with more than 10 % leak, worst | Points below 50 % own bone, worst |
|---|---|---|---|
| 1 mm | 4.0 % / 5.9 % | 15.9 % | 4.8 % |
| 2 mm | 7.7 % / 8.5 % | 26.2 % | 4.9 % |
| 5 mm | 11.6 % / 12.8 % | 35.8 % | 14.4 % |

Automatic cube size gave similar figures. The warning reported 1 place in the last run of each size.

**Thick sleeve.** Arm radius 40 mm, sleeve 8 mm thick, gaps of 2, 5, 10 and 20 mm. Forearm bone weight on the lower sleeve:

| | today and repaired | candidate | candidate with clothes copy |
|---|---|---|---|
| sleeve joined at its upper end | about 85 to 86 % | 0 % (all lower sleeve points) | 100 % |
| sleeve free all round | about 85 % | 100 % | 100 % |

**Pressed legs, grid shifted by up to half a cube and turned:** 0.0 % weight from the other leg for today, repaired and the candidate. No points without weight.

**Also**
- The ring at the hip and at the palm has little effect or works backwards.
- A painted band does not cut. Use a line.
- The walls findings on thin parts and toes from the earlier walls review still apply.

### Times and memory

Measured on a shared, busy machine with two test runs side by side. A later repeat of some cases was clearly faster (male body 25 to 31 s instead of 37 to 83 s). Read the times as upper figures, not as a benchmark.

| Mesh | Candidate | Today | Repaired |
|---|---|---|---|
| light biped, 666 points | 5 to 6 s | 0.0 s | 0.1 s |
| hand, 831 points | 1 to 1.4 s | | |
| male body, 10,600 points | 31 to 52 s (two variants of this body 48 and 71 s) | 1.7 s | 2.4 s |
| female body, 12,500 points | 18 to 24 s | 1.2 s | 2.4 s |
| head, 4,100 points | 97 to 115 s | 0.3 s | 1.2 s |
| rescaled models (second code path) | 11 to 91 s | | |
| 200,000 points | 24 s | 31 s | 26 s |
| 540,000 points | 34 s | fails | 133 s |

| Extra memory | |
|---|---|
| typical body | 0.65 to 1.12 GB (today 15 to 40 MB), corrected after the review |
| head | 1.6 GB |
| second code path, largest seen | 1.67 GB |
| 200,000 points | 0.89 GB (today 1.17 GB) |
| 540,000 points | 1.87 GB (repaired 3.9 GB) |

Ring measuring takes up to 1.4 s. The crossing check takes up to 0.12 s on typical meshes, 0.52 s at 200,000 points and 0.91 s at 540,000 points (2.7 % of the run). It is on by default.

The crossing warning fired on: an arm pressed into a heavy body (4 places), a head (2, at the lips), a wing (2), an arm on the torso (2), legs pressed together (1), the shell cases (1), one face case (1) and the turned female body (1). Whether each of these is useful to an artist was not judged.

### What was not verified

- No hands-on test. No window was opened, no undo, no real dragging.
- The merge itself had no review when this was written. It has one now: [review](review/REVIEW.md).
- No pictures were made for the 52 cases, so the weights were not looked at.
- Only the control tests named above were run. Not all tests of the earlier reviews were repeated.
- Generated rigs: only run on a simple biped; no quality judgement. All ran with no point left without weight (radii "measure"): 4 to 20 s. Some bones lay outside the body (up to 103 of 188).
- Clothes turned inside out were not tested with the copy option.
- Rings were not tested on several turns and grid positions.
- Only Bforartists 5.3.0 (Blender 5.4.0 Alpha core) on Windows. Not plain Blender, macOS or Linux.
