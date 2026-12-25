# ⚖️ Skin weights: go or stop (#7356)

December 2026. Design: [`anim-rig-10-skin-weights.md`](../../anim-rig-10-skin-weights.md). What is in this folder and how to run it: [README](README.md).

## 🌍 Overview

We asked whether Bforartists can make automatic skin weights that need less painting. **Today's automatic weights depend on where the character stands, and to a lesser degree on how big it is** (the position fault is the same in plain Blender). They can fail outright far from the origin, when tiny or on a very dense mesh, and they leave hidden pieces without weights. **🩹 Repairing today's method is a GO:** it keeps the test bench's decision rule in 48 of 48 cases against today and solves 3 of today's 4 failures (with the "centre" option all 4, and 46 of 48). It is to be built in C++ as an own fix; nothing was compiled yet. **🧊 The new method, "With Volume Weights", is a STOP as a shipped option and stays research:** it keeps the rule in 22 of 48 cases. **🔀 A hybrid of both is CLOSED.** The hands-on test is [pending](#-hands-on-test-pending).

| Line | Outcome | Checked by an independent review |
|---|---|---|
| 🩹 Repair of today's method | ✅ **Go** | Yes |
| 🧊 With Volume Weights | ⛔ **Stop** as a shipped option, research only | Yes |
| 🔀 Hybrid: surface weights filtered by the volume | ⛔ **Closed** | **No** |
| 🧪 Test bench | Fit to find what is broken, not to crown a winner from one number | Version 1 yes; version 2 only in part |

---

## 🎨 For artists

### 📍 Where the character stands changes today's weights

*Reviewed.* A point's own faces can stop the ray that looks for a bone. The further from the world origin, the more often it happens. Nothing warns you. Until it is fixed: **put the character at the world origin before you parent with automatic weights.**

Feet on the ground, moved sideways by the distance shown and forward by 0.8 of it, against the same character at the origin. Each cell: largest shift of a point in a 90 degree bend, in % of the character's size / points whose weight changed by more than 0.05.

| Distance | Light biped | Hand | Dog | Heavy biped | Head | Realistic body |
|---|---|---|---|---|---|---|
| 0.5 m | 0 / 0 % | 0 / 0 % | 0 / 0 % | 0 / 0 % | **2.9 / 16 %** | 0.1 / 12 % |
| 2 m | 0.7 / 0.3 % | 0.5 / 4 % | 0 / 0.5 % | 0.1 / 15 % | 5.1 / 46 % | 0.2 / 31 % |
| 5 m | 0.7 / 0.6 % | **2.0 / 38 %** | 0 / 6 % | 0.7 / 38 % | 5.3 / 59 % | 0.6 / 38 % |
| 10 m | **1.2 / 13 %** | 2.0 / 56 % | **1.5 / 31 %** | **1.2 / 46 %** | 8.4 / 62 % | **1.1 / 45 %** |
| 20 m | 3.1 / 41 % | 2.0 / 56 % | 1.7 / 47 % | 5.1 / 62 % | 33 / 73 % | 1.7 / 56 % |
| 50 m | 6.4 / 55 % | 2.0 / 56 % | 1.6 / 47 % | 10 / 66 % | 66 / 78 % | 2.3 / 60 % |

Bold: the first distance shown with a shift of 1 % or more. So a **head is affected from about half a metre, a hand from about 4 m, a body from about 10 m**. Moving up as well is much worse. Size alone matters less: near the origin, ten times larger changes three smaller characters by 0.012 or less, but detailed heads, hands and faces still change.

![A biped 100 m from the origin: today gives no weight at all (magenta); the repair with centre and two settings of the first volume prototype pose it](pics/position_100m.png)

### 🩹 What the repair does

*From the bench runs. The last review recounted the results but did not rerun every row; the times and memory were only read.*

| Situation | Today | Repair | Repair with "centre" |
|---|---|---|---|
| 🐜 Character 100 times smaller | Nothing is weighted | ✅ Nearly as full size | ✅ |
| 🧱 540,000 points | Nothing is weighted | ✅ About 2 minutes and 4 GB | ✅ |
| 📦 Closed pieces hidden under the skin | 16 points stay behind | ✅ | ✅ |
| 📍 Light biped 100 m away | Nothing is weighted | ❌ Every point tied to its nearest bone, without warning | ✅ |
| 📍 Body or hand 8 m or 100 m away | Bends badly | No change | ✅ Close to the origin result |
| 📍 Head 0.5 m away | 15 % of points change | No change | No change (too close for "centre") |

*"Centre" moves a work copy to the origin. It is off by default in the wrapper because it also changes characters that showed no error.*

**What the repair does not cure** (*the clothes were reviewed; the bird wing, eyeballs and the look of open seams come from the repair's own record*):

- 👚 **Loose clothes joined into the body that are only barely seen.** An arm with a wider open sleeve in one mesh: the sleeve follows the wrong bones, up to 109 % of the arm's length off in a bend, and the method says nothing was needed. Solving every loose piece alone cures it, but made the bird wing a little worse.
- 👁️ Eyeballs are still bent by eyelid and brow bones.
- 🧵 Unwelded seams still open when posed.

### 🧊 With Volume Weights: what it does to a character

Heat spreads from each bone through small cubes inside the body. Walls follow the skin, a ring sets how soft a joint is, and cut and protect marks steer it.

**Better than today** (*reviewed*):

- ✋ Less weight on the neighbouring finger or toe: male body 1.06 % instead of 1.40 %. A small gain, in all 34 cases that have fingers or toes against the repaired method.
- 🐜 Every point gets weights, tiny and dense meshes included.
- 📍 Moving it far away changes nothing. The repair with "centre" does that too, except for the head and flipped faces.

**Worse** (*reviewed, except the turning and time rows: stored figures that the review only read*):

| What goes wrong | How it looks |
|---|---|
| 🤝 Skins modelled into each other | An arm that rests a millimetre or two inside the body pulls the hip. Two tubes pushed in 1 / 2 / 5 mm leak 4.0 / 7.7 / 11.6 % of their weight; today's method leaks none |
| 🧥 Thick sleeve joined at one end | The lower sleeve does not follow the forearm at all (0 %, today about 85 %), with **no warning** |
| 💪 Long edges | At the armpit and the web of the thumb: worst 7.1 and 4.8 times their length. A handful of edges, not the whole bend |
| 🔃 Turning the character | Hand: 4 % of points change (today none) |
| 🐢 Time | 18 to 115 s on detailed bodies and the head; the repair takes under 5 s there |

![Arm pressed on the body: today, the first volume prototype, thick bone core, core with walls](pics/arm_on_body.png)

**The controls** (*reviewed*):

| Control | Works | Does not |
|---|---|---|
| ⭕ Joint ring | Elbow, knee, finger | Hip, palm and other places where three or more bones meet: a bigger ring does little or runs backwards |
| ✂️ Cut | A single line of edges, or whole faces | A painted band cuts nothing (a warning says so) |
| 🔒 Protect | Painted weights are kept exactly | A locked vertex group is still overwritten |
| 👕 Clothes | Copy from skin helps tight clothes | A skirt breaks either way: longest edge 2.6 times today, 7.0 as one body, 18.9 copied |

![One ring size after another on the elbow of a light biped, and today](pics/ring_elbow.png)

![A skirt with one leg lifted: today, one body, copy from skin](pics/skirt.png)

### 🔀 Hybrid: closed

*Not reviewed.* It kept the repaired weights and let the volume solve remove bones far away in the skeleton. On a three bone sleeve joined at the chest, the forearm's weight on the lower sleeve fell from 85.6 to 86.0 % to 44.8 to 45.0 %. It failed its own gate, so the full bench was not run.

---

## 🔧 Technical details

Everything was run headless in Bforartists 5.3.0 (Blender 5.4.0 Alpha core) on Windows. All methods are Python; **no C++ was written or built.**

### 🧪 The bench and the decision rule

52 cases made from 9 characters (size, distance, turned, touching, loose pieces, holes, clothes, dense, files as artists have them). The cases are therefore not independent results, and one character (the realistic male body) is in the list many times.

A case **keeps the rule** when the method is no worse than the reference on each of: points without weight, dead joints, weight on unrelated parts, weight on the neighbouring finger or toe, weight on the other leg, points to repaint, all-or-nothing borders. Small steps count as equal (0.5 dead joints, 0.05 percentage points of weight, 0.5 % of points to repaint, 1 % of borders). Today's method fails 4 cases, so 48 can be compared with it. The wing's repaint number is not valid and is left out.

The bench cannot say that a bend looks good. There is no hand-weighted reference character. Weights with no blend at all pass every measure marked as trustworthy; only two weaker measures and the eye catch them.

### 🩹 Repair: numbers (*counts reviewed by the last review*)

| Against today | Keeps the rule | Today's 4 failures solved |
|---|---|---|
| Repair, default | **48 of 48** | 3 |
| Repair with "centre" | 46 of 48 (the two losses: the head moved by 2 and 5 m) | **4** |

Times, all from the bench runs and not rerun by a review. Detailed bodies and the head: 0.5 to 4.7 s by default, 0.2 to 3.4 s with "centre" (the last review quotes 0.7 to 3.4 s), today 0.2 to 1.7 s. Dense meshes take far longer, here with the default: 219,000 points 45 s and 1.2 GB (today 31 s); 540,000 points 121 s and 3.9 GB (today fails).

**Cause of the position fault** (*reviewed, reproduced*): a ray starts just off the skin and is stopped by any face it meets, **the faces at its own starting point included**; the push off the skin is lost to rounding far from the origin. Snapping shapes to a grid where a move is exact still changes weights by 0.74 to 1.0, so rounding of the shape is not the cause. With own faces skipped, the difference to a double precision solve at (8, 8, 8) m falls from about 1.0 to 0.0000 on the light biped and dog and 0.0007 on the head; 0.22 is left on one point of the hand and 0.14 on the heavy biped. What is left are points where two bones are equally close.

**Clean meshes** (*reviewed, and repeated on the code shipped here with the same result*): 38 of 50 character runs are identical to today, so "clean meshes do not change" is not quite true. The rest differ by up to 0.027 from the size repair, and up to 0.144 because the Python wrapper cuts weights above 1, which today's operator does not.

### 🛠️ Recommended C++ order

All in `source/blender/editors/armature/meshlaplacian.cc`, plus a call in `armature_skinning.cc`. Each hunk small and marked `/* BFA - why */`, new code in new functions, no DNA, RNA or file change, envelope weights untouched. *Order and notes are the review's, from reading the code; nothing was built.*

| Step | Change | Clean meshes | Watch out |
|---|---|---|---|
| 1 | **The solve cannot fail:** pin every group of points that no bone heats. **Fill** points without weight from neighbours, then the nearest surface | Unchanged: nothing runs where every point has heat and weight | Fill must run before the ray tree is freed, and only when parenting: in Weight Paint mode "no weight" can be the artist's choice |
| 2 | **Safe size:** if a real triangle is below the fixed tolerance, solve a copy scaled by a power of two | Changes ordinary realistic bodies slightly (they have 1 to 9 such triangles) | Limit the factor: one freak tiny triangle otherwise scales the copy so far that no point finds a bone. Do it inside `heat_bone_weighting`, after the triangles are made |
| 3 | **A ray skips faces at its own starting place.** Own pull request with before and after pictures | **Changes characters at the origin:** realistic body 543 of 10,582 points by more than 0.05 (up to 0.81, the tested bends hardly move); head up to 0.91, its bend by 1.7 % | Compare **places**, not point numbers, or split seams stay broken. Needs the maintainer's yes |
| 4 | **Heat for covered pieces** | Unchanged | Too narrow as first written: it only helps a piece with no heat at all. Settle the rule for barely seen layers first |

Moving a far character to the origin ("centre") helps a lot but only acts beyond twice the character's size, and is not a full cure (the head still differs by up to 0.91 on single points). Step 3 is the real fix.

### 🧊 Volume Weights: numbers

The method: a heat balance in cubes that fill the body. **Heat balance only, no distances through the volume.** A cube is solid if its centre is inside, each bone holds a core half as thick as the limb, walls cut the links where two skins have air between them.

Decision rule (*counts reviewed: recounted from stored results; 11 of 52 cases rerun with identical weights*):

| Setting of the joint rings | Against today | Against repair with "centre" |
|---|---|---|
| Envelope radius read as set ("auto") | **22 of 48** | 23 of 52 |
| Measured again every run, or only marked rings count | 23 of 48 | 25 of 52 |

The second row was run in full as "measured". "Marked" was run on 12 cases, with identical weights.

| Per character, "auto" | Light biped | Heavy biped | Male body | Female body | Hand | Foot | Dog | Wing | Head |
|---|---|---|---|---|---|---|---|---|---|
| Kept against today | 7/9 | 0/5 | 0/10 | 7/7 | 0/9 | 1/1 | 2/2 | 1/1 | 4/4 |
| Kept against repair | 8/11 | 0/6 | 0/11 | 7/7 | 0/9 | 1/1 | 2/2 | 1/1 | 4/4 |

Cases worse / equal / better than today: unrelated parts 3 / 20 / 25, neighbouring finger or toe 0 / 0 / 32, other leg 6 / 22 / 6, points to repaint 14 / 12 / 21, all-or-nothing borders 17 / 25 / 6, worst stretched edge 37 / 3 / 8.

**Joint rings** (*reviewed*): on a straight test tube, ring factors 0.125, 0.5, 1, 2 and 4 give blend widths of 0.42, 0.79, 1.34, 2.87 and 6.00 body radii; the natural width is 1.34. Short bones cap the width. Hip, factors 0.25 to 4: 0.37, 0.39, 0.30, 0.25, 0.25.

**Radii that a rig already carries** (*reviewed*). Read as set by hand ("auto"), on a light biped:

| Rig maker | Rings read as set | Median ring factor |
|---|---|---|
| Rigify | 0 of 34 | |
| Mixamo | 0 of 24 | |
| Auto-Rig Pro | 49 of 59 | 0.59 |
| CloudRig | 20 of 20 | 0.05 (almost no blend) |
| Rig Creator | 173 of 175 | 0.21 |

**The fault is in our method, not in these rigs:** a radius alone cannot tell a dragged ring from a radius a rig builder, a rescale or an Edit Mode move wrote. The reviewed code therefore also has a "marked" setting (a custom property `volume_ring`, stored only by a ring drag), and it is the default of the module shipped here. This departs from the decision of 19 December and is **open**. The hands-on package offers both.

**Cost** (*times and memory from the build runs on a shared, busy machine; only read by the review*): male body 31 to 52 s (with a face rig or rescaled up to 91 s), female body 18 to 24 s, head 97 to 115 s (today 0.2 to 1.7 s); extra memory 0.65 to 1.12 GB on a typical body, 1.6 GB on the head (today 15 to 40 MB).

**Also found** (*reviewed*): a wide ring could stop the solver for all bones without a message (fixed in the shipped code); the crossing-surfaces warning misses the thick sleeve, and raises false alarms at exact contact once a model is turned.

### 🔀 Hybrid: numbers (*not reviewed*)

| Forearm weight on the lower sleeve, three bones, joined at the chest | |
|---|---|
| Today, and repaired | 85.6 to 86.0 % |
| With the filter | 44.8 to 45.0 % |
| Volume solve alone | 0 % |

An earlier replay by the last review had kept the rule against the repaired method in 35 of 50 cases, but had no worn sleeve on a chain longer than two bones. It only removes bones, so it cannot add leak, but it can remove the right bone.

### 🚧 Limits, and what was never verified

- **No person has used any of it with mouse and keyboard yet.**
- No C++. The repair was measured as a Python wrapper around today's operator. Its position fix (step 3) was measured only in a re-statement of the solver, on single-segment bones.
- No hand-weighted reference character. Nothing says which weights an artist would accept.
- Plain Blender: only the position fault was compared. No macOS, no Linux.
- Bench version 2 had no review of its own. The last review reran 11 of 52 cases; the two dense cases and all times and memory were read from stored results.
- The repaired method with the review's two small fixes was run through the bench, but the review of the repair did not do that run itself.
- Hybrid: not reviewed. Hands-on package: not reviewed.
- Weight Paint mode, locked groups, mirrored weighting, sheared objects, bendy bones as such.
- Real thick clothes, ears, lips and eyelids. The clothes and crossing failures were shown on simple shapes and one arm-on-body case.
- The test rig files are not in the repository (see [README](README.md)).

### ❓ Open decisions for the maintainer

1. **How a ring drag is stored:** the bone's envelope radius (decided on 19 December 2026), or a marked factor on the bone (proposed by the last review).
2. **What a ring means where three or more bones meet.**
3. **Default for loose clothes with no bone inside.** Decided on 19 December: one body, copy as an option. The review of the walls proposes the copy for thick clothes.
4. **Whether the fix that skips a ray's own-point faces goes in.** It changes characters at the origin too.
5. **A hand-weighted reference character** does not exist. Should one be made?

---

## 🖐️ Hands-on test: pending

> ⏳ **PENDING.** The test package exists ([how to start](handson/TRY_ME.md)). The maintainer's notes are **not in yet**. Nothing above depends on them.

<!-- HANDS-ON NOTES: add them below this line. -->

| Question | Notes |
|---|---|
| 🦵 Elbow and knee against today's | pending |
| ✊ Closed hand | pending |
| 👕 Clothes | pending |
| 📍 A character away from the origin | pending |
| ⭕ Dragging a ring ("merged" against "rings marked") | pending |
| Verdict: does the go / stop above change? | pending |
