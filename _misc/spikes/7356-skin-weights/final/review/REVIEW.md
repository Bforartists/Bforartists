# Review of the merged Volume Weights candidate (#7356, last build step)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

**Verdict: the merge is faithful and the numbers are real, but do not ship it. Keep it as research. Ship the repair of today's method.** Two faults were fixed in `patched/`: rings on rigs with their own radii, and a solver stop that silently switches rings off.

## 🎨 For the artist

- ✅ **Fingers and toes** get less weight from their neighbours, in all 34 cases. The gain is small: 1.06 % instead of 1.40 % on the male body.
- 👕 **Skins that cross and thick sleeves come out wrong**, and the sleeve gives no warning. Today's method gets both right.
- 💪 **The long edges sit in two places:** the armpit and the web of the thumb. It is a handful of edges, not the whole bend.
- ⭕ **Rings on some rigs were nonsense.** A ring should count only when you dragged it. That is now built.
- ⚠️ **On some characters a wide neck ring did nothing**, and rings dragged after it did nothing either. No message. Fixed.
- 🩹 **The repair of today's method** gives most of the "works far away, works when tiny" gains, in 0.7 to 3.4 s instead of 18 to 115 s on the detailed bodies and the head.

## 🔎 Findings, most serious first

### 1. New fault: a wide ring can silently switch the solver off (patched)
Walls cut single cubes off the body. If such a cube lies in a bone core, only its core link holds it. A ring wider than 1 lets go of that link. The balance of that cube becomes 0 = 0, the solver divides by 0, and it stops for all bones at once. The method throws the residual away, so the reply says `ok` and "ring used as set".

- Neither line could show this alone: the ring line had no walls, the walls line had no rings. The delivered tests used only a light biped and a hand, which have no such cubes.
- One ring at 2 times its size is enough at: 2 of 72 joints of the female body (neck), 6 of 90 of the head (neck, tongue), 4 of 72 of the male body with a joined shell. 0 on the nine other cases scanned.
- Female body, neck ring to 2 times, then shoulder ring to 2 times:

| | rounds | points moved by more than 0.1 | reply |
|---|---|---|---|
| delivered | 0, then 0 | 0, then 0 | ok, 2 rings used as set |
| patched | 13, then 11 | 21, then 95 | ok, 2 rings used as set |

- Patch: cubes that no core feeds any more keep their natural value, and an unsolved ring balance is reported and sets `ok` to false.
- After the patch the drag differs from a new run by up to 0.030 here. The record's 0.007 holds for the light biped and the hand only.

### 2. `radii="auto"` on rigs with their own radii: confirmed (patched)

| Rig (light biped unless noted) | Rings read as set, delivered | Factor, smallest / median / largest | Edges with a jump above 0.5: auto / measured / patched |
|---|---|---|---|
| Rigify | 0 of 34 | | 157 / 157 / 157 |
| Mixamo | 0 of 24 | | 82 / 82 / 82 |
| Auto-Rig Pro | 49 of 59 | 0.13 / 0.59 / 1.68 | 345 / 303 / 303 |
| CloudRig | 20 of 20 | 0.03 / 0.05 / 0.06 | 198 / 126 / 126 |
| Rig Creator | 173 of 175 | 0.05 / 0.21 / 1.42 | 301 / 264 / 264 |
| CloudRig, male body | 48 of 48 | 0.02 / 0.03 / 0.06 | 704 / 274 / 274 |

- "Nearly every ring" is right for three of five rig makers, not for Rigify and Mixamo. "0.02 to 0.06" is CloudRig only.
- Rescaled copies: stored results are 38.1 % and 41.7 % of points. The tiny light biped was run again, identical.
- The dog and wing misreadings come from the test set. It reverses the tail bones and swaps their two radii. An artist who uses Switch Direction may meet the same; not tested.

**Built:** `radii="marked"`, now the default in `patched/`. The ring drag stores one custom property on the bone, `volume_ring`: the ring as a **factor** on the measured size. Only that counts. A factor is better than a flag, because the radius itself changes when a joint moves.

| Situation after dragging one ring to 2 times | auto | marked |
|---|---|---|
| Body made 1.3 times thicker | 3 rings kept: 0.77, 1.54, 0.77 | 1 kept: 2.0 |
| Next joint moved in Edit Mode | 2 kept: 2.8, 0.6 | 1 kept: 2.0 |
| Foreign radii, size 0.01 and 100 | 3 kept | only the dragged one |
| Shared radius touched in Edit Mode | all 3 siblings kept | only the dragged one |
| Dragged and put back | none kept | none kept, property gone |

- 12 bench cases with the new default, among them all 8 where "auto" misread rings: weights identical to the stored "measure" results. So the default now has the "measure" score (23 of 48, 25 of 52) and still keeps a dragged ring.
- Plain Blender 5.4.0 Alpha loads the file. The property survives load, Edit Mode, rename, subdivide, save and reload.
- **Default: "marked".** Keep "measure" as the button that forgets all rings.
- **The catch:** a radius changed with Blender's own envelope tool is ignored. That changes design option A ("the ring is the envelope radius") and needs the maintainer's yes.
- **Still open:** the method overwrites a rig maker's own radii on the first run (all 20 on the CloudRig light biped). With the property the radius is only display. Weights with `write_radii` off were identical on a tube. I would switch it off.

### 3. The thick sleeve fails without a warning
- Own rebuild, gaps 2, 5 and 20 mm, three positions each: 0.0 % forearm weight on the lower sleeve. With the clothes copy 100 %.
- The crossing warning reports **0 places in all of them**, although the sleeve cuts 2 mm into the skin. It ignores faces led by the same bone or by parent and child. The record does not say so.

### 4. The crossing warning
- Tubes pushed in 1 / 2 / 5 mm: leak 4.0 / 7.7 / 11.6 %, worst 5.9 / 8.5 / 12.8 %. Same as the record. It fires in all 21 runs.
- It also fires at 0.01 mm overlap, where the leak is already 2.4 % in one position. Good.
- Silent at gaps of 1 mm and 0.1 mm. Good.
- **False alarm at exact contact once the model is turned:** 11 places at 7 degrees, 1 place at 30 degrees, leak 0.07 % and 0.00 %. The prototype's output shows the same for the pressed legs: 0 places as built, 1 when turned. A minimum depth would cure it.

### 5. Wrong numbers in the record
| Record says | Output says |
|---|---|
| Ring factors 0.125, 0.5, 1, 2, 4 give widths 0.42, 0.79, **1.24, 2.08, 4.44** | 0.42, 0.79, **1.34, 2.87, 6.00**. The three last values belong to factors 0.9, 1.5 and 3 |
| "The natural blend width is 1.53 body radii" | 1.34 at the default cube size on the test tube; 1.49 to 1.57 only with finer cubes |
| Child bone of 2, 1, 0.5 radii: "natural width" 1.73, 1.35, 1.34 | These are the **widest** values a ring can reach. The natural width is 1.34 in all three |
| Caution marks: 1 to **345** points | Default: 1 to **138**. The 345 belong to wall tolerance 0.25 (male body with eyes; 2 points at 0.02) |
| Typical body 0.65 to 0.95 GB | Male body with cut neck: 1.12 GB |

The 345 stranded points are also a reason to keep 0.02 that the record misses.

## ✅ Merge faithfulness
Seven cases, both code paths, own script, one process per version. Largest difference to the walls version:

| Case | Core path | Controls path |
|---|---|---|
| foot, closed hand, light biped with loose pieces, flipped heavy biped, female body (none in the prototype's list) | 0.000000 | 0.000000 |
| hand | 0.000000 | 0.000000 |
| dog, "auto" | 0.120346, 43 points over 0.001 | same |
| dog, "measure" | 0.000000 | not run |

## ⚙️ The prototype's own choices

| Choice | Judgement |
|---|---|
| Ring as a factor on the natural blend | **Right.** An untouched ring adds nothing, and the plain solver can run |
| Maps measured again | Right to do. Output reproduced line by line. At the default cube size the real width is 6 % under the map at factor 2 and 12 % under it at factor 1 |
| One written radius for connected siblings | It does prevent false drags. But the shown ring can be far off: fingers of 0.0158, 0.05, 0.0158 all show 0.0158. With the property it is no longer needed for reading |
| `vh_solve.py` signature | Harmless. Identical to the reviewed ring version; default behaviour unchanged |
| `controls.py` | Sound apart from findings 1 and 2, and a global `ring_scale` that was applied twice after a drag (patched) |
| `vh_crossing.py` | Useful, with the limits in findings 3 and 4. Changes nothing |

**What the ring review had established still holds:**
- Drag up and down six times without going back, against a full solve: finger, elbow, knee at most 0.0050 (the smallest weight kept). Back at 1: within 0.0050.
- Hip, factors 0.25 / 0.5 / 1 / 2 / 4: 0.37 / 0.39 / 0.30 / 0.25 / 0.25. Palm: 1.64 / 1.81 / 2.47 / 1.77 / 1.17. Thumb root: flat. **Still backwards or without effect.** I measured again without division noise, because the older measure can jump in some states (it once gave -0.24 for the hip).
- A finger ring stops at 1.5 times its size, an elbow at 2 times.
- Cut and protect: output reproduced. A locked group is still overwritten.
- Clothes copy: only through the sleeve test.

## 📏 Design rules, new code read line by line

| Place | What it does | Judgement |
|---|---|---|
| `controls.py` `resolve`, `terms`, `drag` | Heat balance; `drag` box is a straight distance | allowed |
| `controls.py` `protect_taper` | Softens a link by straight distance | allowed |
| `vh_ring.py` | Links and released cores by straight distance | allowed |
| `vh_crossing.bone_hops` | Shortest steps between **bones**, for the warning only | allowed, no cubes, no weights |
| `vh_crossing.find` | Groups crossing faces, yes/no | allowed |
| `patched` `label_islands`, `fed` | Linked or not linked, yes/no | allowed |

Heat balance only, no distances through the volume. Numpy only, plus what ships with the program.

## 📊 Bench
- **11 of 52 cases run again** with the default: weights identical entry by entry, all 12 measures identical. They are: light biped 8 m away and tiny, male body, female body turned, hand 2 m away, foot, dog, wing, head 0.5 m away, heavy biped dressed and with arms pressed on.
- **Counts** written again from the stored files with own code: every worse / equal / better figure and 22 of 48, 23 of 52 match, for all three variants.
- **"Measure" table from 8 + 44 results: legitimate.** The 8 are exactly the cases with rings kept. The other 44 files are identical to the default's, and with no ring kept both settings run the same code. I ran "measure" on 2 of the 44: identical to the walls version.
- 0 of 11 on the male body, 0 of 9 on the hand, 0 of 6 on the heavy biped against the repaired method. These are three of the five detailed characters.
- **Where the long edges are** (all poses except stress, edges longer than 0.2 % of the height): over 2 times, female 54 (today 22) and male 42 (29) of about 20,000. Worst: thumb web 4.8 times, armpit 7.1 times on an edge of 5 mm.

## 🧪 Can something cheap change the verdict?
All from stored weights or existing options. Experiments, not methods. 50 cases without the two dense ones.

| Tried | Result |
|---|---|
| Thicker or thinner blends (`core` 0.35, all rings 1.5) | Hand passes. Male, female or foot get worse |
| No walls, or healing walls | Weakest joint of the male body 0.54 to 0.75 or 0.76, but repaint and borders still lose |
| 2 or 4 smoothing passes on the skin | 16 and 8 of 50 against the repaired method (25 without). No |
| **Repaired weights, minus bones the volume weights rule out** | 30 of 50. With only bones 2 or more skeleton steps away: **35 of 50**, and 31 of 32 on the five detailed characters |

The last row is the one to follow. Joints stay as good as in the repaired method (weakest joint never worse). The gain is small: male neighbour finger 1.40 to 1.33 %, heavy biped 0.89 to 0.61 %. It loses on the coarse meshes: light biped 2 of 11, dog 0 of 2, wing 0 of 1. It passes partly because it changes little. Three versions were tried on the same cases it is judged on. Crossing skins and the sleeve were not run with it. It should add no leak, because it only removes bones, but it could still take the forearm off the sleeve.

## 🧭 Go or stop
**Research only. Not a shipped option.**
- It fails the agreed rule in 26 of 48 cases, and in every case of three detailed characters.
- Clothes and crossing skins are normal in artists' files. Today's method handles both test shapes.
- It costs 18 to 115 s on detailed bodies and the head, where the repair takes 0.7 to 3.4 s. Part of that is Python; C++ was not tried.
- Its clear win, less weight on neighbours, is a third of a percent of the weight on the male body.

**The weakness that matters most:** it cannot tell "touching or worn" from "one body" once skins cross, and it says nothing in the sleeve case. An artist sees a hip pulled by an arm, or a sleeve that stays behind. Long edges can be smoothed; this has to be found first.

**Next cheap experiment:** "surface weights, volume as the judge". Run the repaired method, let the volume only remove far bones, and test the sleeve, the crossing tubes and the pressed arm first. Stop the volume line if the sleeve fails or the gain stays under 0.1 % of weight.

**The repair:** yes, it is still the part that has clearly earned its place. Against today, the default repair keeps the rule in 48 of 48 cases, and solves 3 of the 4 cases today fails. With "centre" it solves all 4 and keeps 46 of 48; the two losses are the head moved by 2 and 5 m. Open sleeves that see a few bones (repair review, finding 1) are still not repaired.

## 📝 The record: what to change before publishing
- **Overstates:** "It still works where today's method stops" and "moving the model far away does not change the result". The repaired method with "centre" does both, except for the head and flipped faces. Say it. "Better in 32 of 32 cases" is five characters; the walls review found 29 of them come from the core alone.
- **Overstates the harm:** "The surface stretches unevenly". It is a few edges at the armpit and thumb.
- **Understates:** no warning for the sleeve; false alarms at contact; radii of rig makers are overwritten; rings show the same size on unequal siblings.
- **Missing:** finding 1.
- **Correct:** finding 5. Also "No independent review of the merge itself" is out of date.
- Three third party rig makers are named beside bad numbers. The fault is in our method, not in their rigs.

## 🚫 Not verified
- No window, no undo, no real mouse drag. The hands-on test was not touched or looked at.
- 41 of 52 cases were not run again. The two dense cases and all times and memory were read from stored results only.
- The patch: 12 cases plus rings on hand, light biped, female body. A widened ring on the head after the patch was not run.
- The male body with the other four rig makers: only the prototype's output was read.
- Skirt, hood and tight sleeve; the pressed legs with a moved grid.
- Duplicated, mirrored or linked bones with the property.
- No pictures were made or looked at.

## 📁 Files
`patched/` (method and `patch.diff`; changed: `controls.py`, `vh_ring.py`, `volume_weights.py`), `tests/`, `replay/` (the experiments), `out/` (text output), `bench/` (copy of the bench), `rerun/`, `patched_bench/`, `opt_*/`, `replayed/` (results). Run: `sh run.sh tests/<file> <arguments>`.
