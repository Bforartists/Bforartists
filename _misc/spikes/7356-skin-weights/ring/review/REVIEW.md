# Review of the artist's controls: ring, cut, protect, clothes (#7356, step 5)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

**Verdict: sound after patches, as a base on simple limbs.** Cut, protect and the clothes copy do what the record says once small faults are fixed (done in `patched/`). The joint ring is a real control on an elbow, a knee or a finger. **At joints where several bones meet (hip, palm) it does not work yet: a bigger ring there does nothing useful or gives a narrower blend.** On rigs from real rig builders many joints get no ring at all. The method itself is still worse than today's automatic weights, now confirmed on 50 of the 52 bench cases.

> Rig makers are named here only to say which test rigs were used. Where numbers are bad on a rig, the fault is in our method, not in the rig.

## 🎨 For artists
- ⭕ **Elbow, knee, finger:** drag, and the bend follows. Good.
- 🦴 **Hip and palm:** pulling the palm ring to 4 times its size makes the blend *smaller* and moves 199 of 831 points of the hand. The hip barely answers.
- 🔗 **Short bones and twist bones:** the ring stops early. As delivered, a wide ring also changed the joint next to it. Patched.
- 🧍 **Real rigs:** on Rigify rigs only 45 % of the deform bones got a ring. No ring at shoulder and hip. Patched: 98 %. The others still miss 2 to 28 %.
- ✂️ **Cut:** a thin line works. A painted band, which is what a brush makes, cut nothing and said nothing. Now it warns.
- 🔒 **Protect:** paint is kept exactly. But points marked and never painted ended up with **no weights at all**. Patched.
- 👕 **Clothes:** keep "one body" as the default. The copy tears a skirt between the legs.

![skirt with one leg lifted 90 degrees: today, one body, copy](../../pics/skirt.png)

## 📏 Design rules
**Respected: heat balance only, no distances through the volume** in `vh_ring.py`, `vh_marks.py`, `vh_clothes.py` or the new parts of `ring_heat.py`.

| Control | Where | Judgement |
|---|---|---|
| Narrow ring | `vh_ring.add_rings` | Inside the rule. One more link per cube, targets sum to 1. The zone is a straight distance. At very small rings the answer is in effect "which side of the plane", so geometry decides and heat only softens it |
| Wide ring | `releases`, `core_terms` | Inside. Core links are removed by straight distance |
| Cut | `vh_marks.cut_links` | Inside. Link weights become 0 |
| Protect | `hold_values`, `inward` | Inside as a boundary value. The held values are paint, not a solve; the record says so |
| Softer ring near protect | `protect_taper` | Inside, but it is a falloff by straight distance. It acts on the strength of a link, not on a weight. The record does not mention it |
| Clothes copy | `vh_clothes.copy_from_skin` | **Not a solve**: nearest skin plus one averaging pass. The record describes it correctly, but "one heat balance per bone" should say "except copied clothes" |

Numpy only: respected (the ray tree ships with the program).

## 🔎 Findings, most serious first

**1. The ring works backwards or not at all where bones branch.** Blend between the two bones of the joint (share of space both own, in ring units), other rings at size 1:

| Ring size | 0.25 | 0.5 | 1 | 2 | 4 |
|---|---|---|---|---|---|
| Elbow, light biped | 0.35 | 0.76 | 1.61 | 3.49 | 4.04 |
| Shoulder | 0.39 | 0.88 | 1.65 | 1.95 | 1.96 |
| **Hip** | 0.41 | 0.38 | 0.30 | 0.19 | 0.17 |
| **Palm (index)** | 2.86 | 3.12 | 3.47 | 2.19 | 0.42 |
| Thumb root | 20.9 | 21.1 | 21.4 | 20.6 | 20.6 |

Counting the child against *all* other bones: the hip is almost flat (1.74 to 1.97), the palm still falls (9.5 to 4.6). Reason: a wide ring removes the pull of its two bones, and the neighbour bones, which keep theirs, take the space. At the thumb root the measured ring is far too small (the joint is close to the skin), so no size changes anything. **Not patched; it needs a design answer**, for example one ring for all bones that meet at a joint.

**2. Many joints of real rigs get no ring.** `find_joints` only walks up to a deform parent. Rig builders hang deform bones under control bones. 79 rigs:

| Rig builder | With ring | Patched |
|---|---|---|
| Rigify | 45 % | 98 % |
| CloudRig | 72 % | 72 % |
| Auto-Rig Pro | 70 % | 74 % |
| Rig Creator | 89 % | 93 % |
| Mixamo | 98 % | 98 % |

The gap was in how our method looked for joints, not in the rigs.

Missing on the Rigify body: spine root, both shoulders, upper arms, hips, the whole face. The prototype's tests cannot see this: the bench rebuilds clean skeletons with deform parents. The patch treats a control bone that lies exactly on a deform bone as that bone. 17 of the 1203 Rigify joints then point to a parent further away than its own length; not looked at one by one.

**3. Protect leaves points without weights.** Points in `weights_protect` with no deform weights: 209 of 209 stayed empty while the reply said `ok` and 0 lost. **Patched** (solved like the rest, with a warning). The opposite fault: paint that sums to 0.3 was reported as lost, although it deforms normally. **Patched.**

**4. One ring changes its neighbour, and the live preview then lies.** `releases` divides a bone between its two rings by their *size*. On a chain with joints 2 radii apart and the next ring at 3:

| This ring | 0.75 | 0.9 | 1 | 1.5 | 2 | 4 |
|---|---|---|---|---|---|---|
| Width as delivered | 1.66 | **2.73** | 2.18 | 1.86 | 1.86 | 2.22 |
| Width patched | 1.34 | 1.65 | 1.80 | 2.01 | 2.01 | 2.01 |

With all rings of the hand at 2, dragging the wrist to 0.25 gave a local result off by up to 0.32 from a full solve (71 points over 0.05). **Patched:** each ring has its own fixed share of the bone, and the local box covers the old size too. Now at most 0.013, except the thumb root (0.16). Price: the largest blend is smaller (chain 2 radii apart: 2.0 instead of 3.0 radii; light biped elbow 2.7 instead of 4.0).

**5. Blend width: proportional on the prototype's tube, less so elsewhere.** The "within 2 %" holds at 8 cubes per limb radius. The automatic cube size gives 4 to 7. Width in limb radii, promised / measured:

| Limb | ring 0.125 | 0.25 | 0.5 | 1 | 2 | 4 |
|---|---|---|---|---|---|---|
| Straight | 0.20 / 0.42 | 0.40 / 0.46 | 0.81 / 0.88 | 1.61 / 1.80 | 3.23 / 3.32 | 6.45 / 6.51 |
| Tapered | 0.20 / 0.42 | 0.40 / 0.46 | 0.81 / 0.87 | 1.61 / 1.71 | 3.23 / 3.24 | 6.45 / 6.25 |
| Flat 2:1 | 0.13 / 0.42 | 0.25 / 0.43 | 0.51 / 0.61 | 1.02 / 1.81 | 2.04 / 2.45 | 4.07 / 4.37 |
| Bone half a radius off centre | 0.18 / 0.42 | 0.35 / 0.45 | 0.70 / 0.81 | 1.40 / 2.84 | 2.81 / 3.74 | 5.61 / 6.21 |
| Rest pose bent 90 degrees | 0.20 / 0.36 | 0.40 / 0.54 | 0.80 / 1.14 | 1.61 / 2.26 | 3.21 / 3.39 | 6.42 / 6.61 |
| Child bone 2 radii long | 0.20 / 0.43 | 0.40 / 0.47 | 0.81 / 0.88 | 1.61 / 1.80 | 3.23 / 2.61 | 6.45 / 2.86 |
| Child bone 1 radius long | 0.12 / 1.12 | 0.24 / 1.12 | 0.49 / 1.29 | 0.97 / 1.79 | 1.94 / 1.81 | 3.89 / 1.87 |

- **It always grows with the ring on a single limb**, which is what matters for dragging. The number is only right on round, straight, centred limbs. "1.62 times" should be called a tube value.
- For a bone off centre the blend jumps from 1.36 to 2.84 between ring 0.75 and 1. The maps assume one natural width, and there the natural width is almost twice that.
- Below about 0.25 the cube size sets the width. Above that, short bones stop first.
- Tubes were measured after the prototype's last fix. That fix is what caps short bones, so the record's tube numbers stand, but not for limbs with short bones.

**6. A painted band does not cut.** One vertex row: leak 0.91 % to 0.05 %. Three or five rows: 0.91 %, unchanged, no message. A fully marked face is read as a wall lying in the skin, right for touching parts, useless for webbing. **Patched:** a warning. Better: two separate marks, or a drawn line.

**7. Memory.** The new code keeps every bone for every cube in several full tables; the reviewed core avoided that on purpose. Head with 937,000 cubes and 91 bones: **3.8 GB** and 513 s. Body: 1.7 GB. Not in the record.

**8. Smaller**
- Cut with flipped normals: 0.71 % leak left instead of 0.05 %. **Patched** for marked points (0.08 %).
- Clothes copy used a fixed 1 cm: at a hundredth of the size 80 of 672 skirt points got other weights. **Patched**, 5 left.
- Clothes copy overwrote protected cloth points (by up to 0.82). **Patched.**
- `vh_solve.COARSEST = 300` at import: yes, a hazard. It also changes the plain volume method when both are loaded in one process (weights moved by up to 0.011, no clear change in speed). **Patched:** passed as an argument.
- Two connected children on one tip cannot keep two ring sizes. The next touch in Edit Mode makes them equal. "The child's head counts" is therefore not stable for siblings.
- A locked group is overwritten (known in the record).

## ❓ The envelope radius: measured, dragged or default?
**It cannot be known for certain without storing something. A rule without storage is right in the normal cases** and is built in `patched/` as `radii="auto"`:

1. Equal to a value Blender gives by itself: **default**, measure it. Those are 0.10 (new bone by script or import), 0.1 or 0.25 times the length (Add, Extrude), or the parent's default tail (0.05, or 0.05 / 0.1 times its length).
2. Within 1 % of what is measured now: **measured**, nothing to lose.
3. Anything else: **dragged**, keep it and report "N rings kept".

Tested at sizes 0.01, 1 and 100: first and second run keep 0 rings, after one drag the dragged ring survives.

**Where it fails, always towards keeping too much:** the body was made 1.3 times thicker after the first run: 3 of 3 old measurements count as dragged. Also, **moving a joint in Edit Mode rescales radii by the bone's new length**: one joint moved, and the ring at the *other* end of that bone went from 0.249 to 0.349. A ring dragged to exactly 0.1 counts as default. Many rig builders write their own radii (all CloudRig and most Auto-Rig Pro bones), and those would be kept as if an artist had chosen them.

**Recommendation:** use the rule, with a "Measure Rings Again" button and the count of kept rings in the reply. If that is not enough, the smallest stored hint is **one flag on the bone as a custom property, written only when a ring is dragged**. Plain Blender 5.4 kept such a property through load, Edit Mode, bone rename and save.

## 👕 Clothes: which default?
**One body, as decided. The record's advice to look again rests on two tight cases.** Own clothes on the light biped, sum or worst over three poses:

| Cloth | Measure | Today | One body | Copy |
|---|---|---|---|---|
| Skirt | cloth points under the skin | 102 | 79 | 68 |
| | longest edge | 2.6 x | 7.0 x | **18.9 x** |
| | largest jump between neighbours | 0.30 | 0.54 | **0.76** |
| Loose sleeve | under the skin | 8 | **0** | 5 |
| | longest edge | 1.9 x | **1.4 x** | 2.2 x |
| Tight sleeve, 5 mm | under the skin | 5 | 4 | **1** |
| | longest edge | 1.7 x | 1.6 x | 1.6 x |
| Hood | under the skin | 0 | 0 | 0 |

- The prototype's comparison is fair for what it tested: same poses, same solver. It counts only cloth going under the skin, which favours copying, and has no loose clothes.
- One body does not fail on tight clothes; it is a little behind there. Its cost is that the skin changes too: 0 to 17 points here, 634 on the prototype's dressed body.
- **Advice:** default one body, copy offered as "for tight clothes". Neither is good for a skirt; there today's weights stretch least.

## ⏱️ Drag speed and preview
Shared, busy machine. Six mouse moves per ring, slowest and fastest:

| | Finger | Elbow | Knee | Shoulder | Hip | Chest |
|---|---|---|---|---|---|---|
| Hand | 0.02 to 0.15 s | | | | | |
| Light biped | | 0.07 to 0.13 | 0.3 to 0.5 | 0.5 to 2.0 | 1.0 to 4.4 | 1.8 to 7.7 |
| Detailed body | 0.3 to 0.7 | 0.7 to 2.1 | 0.7 to 1.9 | **4 to 12** | **4 to 17** | **7 to 28** |

- "0.02 to 2.5 s" is reproduced for the joints the prototype chose. Shoulder, hip and chest were not in the record and are up to ten times slower.
- "At most 0.004" is reproduced (0.0038) while the other rings are near size 1. With wide neighbours it fails (finding 4). Patched, the preview can be trusted, thumb root apart.

## 🔒 The step at the protect border
It gets **larger with finer cubes**: half way down, the largest step is 0.13 / 0.25 / 0.32 at 8 / 16 / 32 cubes across the tube. Paint on the skin alone cannot hold the inside. "Right through" is smoothest (0.04 / 0.17 / 0.26) but carries the paint to the opposite skin. Odd sums (0.3, 1.6), a whole bone painted to another bone, and everything protected all behave.

## 📊 The bench, 50 of 52 cases
As delivered, after the last fix. The two dense cases were left out. Today fails three cases that the ring solves (both tiny characters and the light biped at 100 m). The other 47, worse / equal / better than today:

| Measure | All 47 | Without the far away cases |
|---|---|---|
| ✅ points without weight | 0 / 46 / 1 | |
| ✅ dead joints | 1 / 39 / 7 | 1 / 37 / 0 |
| ✅ unrelated part | 27 / 14 / 6 | 26 / 11 / 1 |
| ✅ neighbour finger or toe | 26 / 0 / 5 | **25 / 0 / 0** |
| ✅ other leg | 6 / 23 / 4 | 6 / 21 / 3 |
| ⚠ points to repaint | 25 / 5 / 16 | 25 / 3 / 9 |
| ⚠ all or nothing borders | 0 / 41 / 6 | 0 / 32 / 6 |

**By the bench's rule: not better than today.** Most wins are cases where today breaks far from the origin, which the small repair with "centre" already fixes.

| Touching case, today / ring | Unrelated % | Points to repaint % | Longest edge |
|---|---|---|---|
| Closed hand | 0.7 / 5.6 | 1.9 / 17.2 | 1.6 / 5.2 |
| Legs pressed together | 0.3 / 3.6 | 2.1 / 12.0 | 1.7 / 10.0 |
| Arms pressed to body | 0.5 / 3.4 | 1.8 / 12.9 | 1.4 / 13.4 |
| Legs together, light | 0.1 / 0.5 | 0.8 / 1.4 | 1.4 / 1.8 |

- Ring off gives nearly the same numbers on 9 cases, touching ones included. **The gap is the core and the missing walls, not the ring.** Confirmed.
- Turned characters: 1.5 to 3.4 % of points change by more than 0.1 (today 0 to 0.2 %). Moved, resized, unapplied scale, flipped normals: 0 to 0.5 % (today up to 96 %). That is the method's real strength.
- The 21 cases the prototype ran came out the same after the last fix (unrelated part differs by at most 0.000002). All counts: `out/bench_counts.md`.
- Patched copy on 9 cases: the four compared line by line (closed hand, turned hand, foot, legs touching) equal the delivered one. The patches cost nothing at default size, and gain nothing there.

## 📝 What the record gets wrong
- **Overstates:** "within 2 %" (own tube, finer cubes than the default); "only the bones around that joint" (finding 4); speed (three easy joints); the case for copying clothes; "marks one line" without saying that a brush stroke fails.
- **Missing:** joints without a ring on real rigs, the backwards hip and palm, memory, protected points without weights, the straight-distance softening near protect.
- **Unreliable:** 157 s with ring against 50 s without. On my runs the same body took 104 s with and 152 s without. The stage times inside one run are safer: 48 s plus 53 s, so **the ring about doubles the time**.
- **Small:** the end caps of the web and fused arm test shapes face inwards. With that put right the cut leaves 0.05 %, not 0.00 %, when only one side is marked.
- **Fair:** the verdict, the cut, protect and drag numbers for what was tested, the known defects, the open question.

## ✅ Next
1. Decide what a ring means where three or more bones meet.
2. Skip the ring pass while all rings are at their measured size: same result, half the time.
3. Solve the core and wall gap first. The controls cannot hide it.

## 🚫 Not checked
- Nothing in a window, no undo. No macOS or Linux. The two dense bench cases. No pictures from the bench.
- The patched copy on the other 41 cases, and any weights on a full generated rig with the newly found joints.
- The cut and the fused arm on a character; a cut that closes off a piece without a bone; ears, eyelids.
- Clothes in several layers; the clothes tests used one body and three poses each.
- Times come from a shared machine.

## Files
`patched/` and `patch.diff` (against `orig/`, the delivered files), `tests/`, `out/` (raw output, picture), `bench/` (copy of the second bench, results without the large arrays). Run: `run.sh <orig|patched> <script> [arguments]`.
