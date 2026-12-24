# Review: repair of today's automatic weights (#7356, step 2)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless. All numbers are from scripts in `scripts/`, results in `results/`.

## 🏁 Verdict

**Ready to publish as a research record after text corrections.** The method is sound and leaves the scene
clean. The position finding is real and correctly explained. Three things must change in the text:

1. The size half of the claim is overstated: it is mostly a side effect of where the test characters stand.
2. "A layer that covers the skin gets weights" holds only when no point of the layer sees a bone. A normal
   open sleeve still fails, and the method reports "none needed".
3. Native change 1 must compare **places**, not point numbers, or split seams stay broken.

## 📍 Do position and size change today's weights?

| Question | Answer |
|---|---|
| Does the **position** matter? | **Yes.** Proven without any rounding of the shape |
| Does the **size** matter? | **Partly.** Near the origin, times 10 changes three of five smaller characters by 0.012 or less. Detailed heads, hands and faces still change |
| Is the cause right? | **Yes.** A point's own faces stop its ray, because the small push off the skin is lost to rounding |
| Same in plain Blender? | **Yes**, every compared case is identical |
| Random from run to run? | **No.** Same on repeat, on one thread, and with points and faces in another order |
| Object moved, or data moved? | **No difference that matters**: the solver works in world space. Moving the objects, as artists do, is enough |

**How far before an artist sees it?** Feet on the ground, moved sideways and forward by the distance shown
(forward by 0.8 of it), against the same character at the origin. Largest shift of a point in a 90 degree bend, in % of
size / points whose weight changed by more than 0.05:

| Distance | light biped | hand | dog | heavy biped | head | realistic body |
|---|---|---|---|---|---|---|
| 0.5 m | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 % | **2.9 / 16 %** | 0.1 / 12 % |
| 2 m | 0.7 / 0.3 % | 0.5 / 4 % | 0 / 0.5 % | 0.1 / 15 % | 5.1 / 46 % | 0.2 / 31 % |
| 5 m | 0.7 / 0.6 % | **2.0 / 38 %** | 0 / 6 % | 0.7 / 38 % | 5.3 / 59 % | 0.6 / 38 % |
| 10 m | **1.2 / 13 %** | 2.0 / 56 % | **1.5 / 31 %** | **1.2 / 46 %** | 8.4 / 62 % | **1.1 / 45 %** |
| 20 m | 3.1 / 41 % | 2.0 / 56 % | 1.7 / 47 % | 5.1 / 62 % | 33 / 73 % | 1.7 / 56 % |
| 50 m | 6.4 / 55 % | 2.0 / 56 % | 1.6 / 47 % | 10 / 66 % | 66 / 78 % | 2.3 / 60 % |

Bold: first distance shown with a shift of 1 % or more. So: a **head from about half a metre, a hand from about 4 m (1.3 % there), a whole
body from about 10 m**. A character at the origin is mostly fine.
Moving along one axis only is much milder. Moving up as well is much worse: at (8, 8, 8) m the dog is off by 29 %, the heavy biped by 33 %.

**Proof of the cause**

- Shapes snapped to a grid on which a move by 8 m is exact, so mesh and bones keep every digit: weights
  still change by 0.74 to 1.0. Rounding of the shape is not the cause.
- An own numpy restatement equals the native result within 0.0001 in all 35 compared cases.
- With one change (skip own faces) at (8, 8, 8) m, the difference to the double precision solve falls from 0.96 to 0.0000 (light), 1.0 to 0.0000
  (dog), 0.97 to 0.22 on 1 point (hand), 1.0 to 0.14 (heavy), 1.0 to 0.0007 (head).
- Double precision alone cures it as well. A larger push does not: 1e-4 leaves up to 0.96, 1e-3 up to 0.89 (head).
- Control: the arm turned inside out, where own side faces cannot stop a ray, hardly changes (0.003 against 0.74).
- **What is left after the change** (an open question in the record): points where two bones are equally close.
  All 13 changed points at 8 m are such ties, and 36 of 47 at 100 m.

**Size.** From the origin, times 10 changes: light 0, hand 0.010, dog 0.012, heavy 0.14 (1 point above 0.05), head 0.67, realistic
body 0.57. The record's 0.08 / 0.33 / 0.47 (light, hand, dog) were measured on characters standing 8 to 14 m away.

## 🔎 Findings, most serious first

### 1. Normal clothes are not repaired, and the method says all is well (serious)

An arm with a 30 % wider sleeve in one mesh. `on_failure` (default) against the sleeve as its own object:

| Sleeve | Points that heat | Largest bend error, % of length | Message |
|---|---|---|---|
| Open, 90 % of the arm | 2 of 528 | **109 %** | none needed |
| Open, longer | 32 of 528 | 22 % | none needed |
| Closed, longer | 32 of 528 | 19 % | none needed |
| Open, 60 % | 73 of 528 | 10 % | none needed |

`always` gives 0 in all four. The record admits this for a shirt, but its table "What stops failing" promises the opposite.
Native change 3 has the same gap, because it acts only on pieces with no heat at all.

A possible middle rule, from the share of a piece's points that see a bone. **Few samples, not a tested rule:**

| Piece | Together | Alone |
|---|---|---|
| Clothes of the heavy biped (4 pieces) | 1 to 3 % | 100 % |
| Its fifth piece | 14 % | 100 % |
| Sleeves above | 0.4 to 14 % | not measured |
| Wing pieces, where `always` hurts | 19 to 93 % | 95 to 100 % |

"Ignore other pieces when fewer than about 15 % of a piece's points see a bone" would separate these. The margin (14 against 19 %) is thin.

### 2. Native change 1 by point number leaves split seams broken (serious for the plan)

Hand cut into strips with doubled points, at (8, 8, 0) and (8, 8, 8) m: today off by 0.79 and 1.0. Skipping faces that hold the
same point **number**: still 0.53 and 0.69. Skipping faces with a corner at the same **place**: 0.22 on one point (a tie). Same size of change in the code.

### 3. Change 1 also alters characters at the origin (for the maintainer)

Realistic body: 543 of 10,582 points by more than 0.05, up to 0.81; the five tested bends hardly move (0.001 %). Head: up to 0.91, bend 1.7 %.
Light biped and dog: nothing. It is a correction, but existing users will see it.

### 4. "Clean meshes do not change" needs a footnote

- The bench counts are right: 15 of 22 identical, the rest within 0.0355.
- My 25 characters at two places: 38 of 50 identical. The rest differ by up to 0.027 from scaling, and up to **0.144** (winged dragon) because Python cuts weights above 1. That cut also hits both winged dragon runs, not only the dog.
- Realistic bodies **at normal size** already have 1 to 9 triangles under the tolerance. So native change 5 will change ordinary realistic
  characters slightly. It is not only a small-character fix.

### 5. Unlimited scale factor (small, patched)

One freak triangle of 1e-16 m scaled the copy by 4e12. The solver's distance search starts at 1e10, so all 531 points lost their heat
and were filled (arm off by up to 0.31). With faces turned inside out, where today works, 1e-14 m was enough (0.53). Native change 5 needs the same limit.

### 6. Old weights and second runs (small, patched)

A group that already exists keeps old values where the new weight is 0 (up to 0.9 left, 231 of 528 points). A second run adds a second
Armature modifier, so the mesh deforms twice. Both are outside the contract, both happen to an artist.

## 🩹 The repairs and the contract

| Part | Result |
|---|---|
| Scale | Works. Tiny arm equals full size (0.0000), also with Subdivision Surface |
| Pieces, `on_failure` | Works for pieces with no heat. Misses finding 1 |
| Pieces, `always` | Cures finding 1. The record measured it worse on the bird wing (1.34 to 1.76 %); I did not repeat that |
| Fill | Works as a safety net |
| `centre` | Large help, but only acts beyond twice the character's size, so a head half a metre away is not helped |
| Contract | Followed, lists included |

29 awkward inputs: shape keys, Subdivision Surface, Mirror and Solidify, uneven and negative scale, rotated parent, constraints, posed or
hidden armature, hidden mesh, switched off collection, empty mesh, edges only, shared data, broken point. **No crash, nothing left
behind, nothing moved.** Transfer by point index held in every case with a reference (0.0000), apart from finding 6.

## 🛠️ The native plan against the real code

| # | View |
|---|---|
| 1 | Correct place, small, stable code (that ray code dates from 2010, watertight test 2015). Compare places, not numbers |
| 2 | Correct. Pinning a stray group in the restatement gave the arm its normal weights (0.0001) and the stray 0. The worry about obtuse triangles is small: the right-hand side is 0, so the answer is 0 unless the block is exactly singular |
| 3 | Correct but too narrow, see finding 1 |
| 4 | Correct. It must run before the ray tree is freed, and only when parenting. "No weight" can be the user's choice in Weight Paint mode |
| 5 | Correct, needs the limit of finding 5. Better inside `heat_bone_weighting` after the triangles are made: before the call, they would be made twice |

**"Changes 2 to 5 leave clean meshes byte-identical": believable for 2, 3 and 4** where every piece has heat and every point ends with weight, because nothing runs.
**For 5 only if no triangle is under the tolerance**, which is not true for the realistic bodies. Reasoned from the code, not built.

**Order I would ship**

1. Changes 2 and 4 together: ends the total failure, touches only what is broken.
2. Change 5 with the limit.
3. Change 1 by place, as its own pull request with pictures. Largest gain in quality, and the best one to offer to Blender.
4. Change 3, only after the rule for barely seen layers is settled.

## 📝 What the record should say differently

- **Overstated:** "how big it is" as an equal cause; the times 10 row; the covered layer row; "Meshes that need no repair come out as today".
- **Understated:** a head is affected from half a metre; change 1 also changes characters at the origin; Blender has the same behaviour; it is repeatable.
- **Missing:** its reference characters ("own size") stand 8 to 14 m away and are already affected.
- **Unclear for an artist:** say it as advice: "Until this is fixed, put the character at the world origin before you parent with automatic weights."

## 🔧 Patch

`native_repaired.py` and `native_repaired.diff`: limit on the scale factor, old weights cleared, existing modifier reused. Rerun: all 50 character
cases give the same recorded numbers as the prototype's version, the awkward inputs still pass, findings 5 and 6 are gone. Finding 1 is **not** patched: it needs a decision.

## 🧪 Reproduce

`sh run.sh bfa scripts/<name>.py` (`bl` for plain Blender; add `patched` for D, E and F).
A position and size (last argument is a free label), B cause, C distance and order, D clean meshes, E awkward inputs, F edge cases and seams, G sleeves and pinning, H share of heated points.

## Not checked

- Nothing was built in C++. Byte identity is reasoned.
- No picture was looked at and nothing was tried in a window. Bends are one joint at a time, on 2 to 5 joints per character; they are computed, and the formula was checked against the Armature modifier on one bend.
- The restatement covers single-segment bones. The cause was not isolated on the full realistic body, only change 1 at the origin.
- The bench, the 200k and 540k cases, times, memory, eyeballs and the 500 spheres were not rerun. I checked the stored bench comparison only.
- Weight Paint mode, mirrored weighting, locked groups, sheared objects.
- The patched method was not run through the bench.
