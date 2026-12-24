# 🧪 Surface weights, with the volume solve as a filter (#7356)

> **Not independently reviewed.** This line of work is closed. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 1️⃣ What and why

Today's automatic weights (repaired) work well on the surface, but give a little weight to unrelated parts.
The volume solve gives less of that, but fails on thick clothes. The idea: keep the repaired weights, and use
the volume solve only to remove bones that are far away in the skeleton. **It fails the first test: a thick
sleeve joined near the chest loses part of its forearm weight. The line is closed. The full bench was not run.**

## 2️⃣ For the artist

### 🎯 Why
A little less weight on the next finger or the torso, without losing what the surface solve does well.

### ✅ What was tried
For each point, the volume solve names the bone it belongs to. Repaired weight on bones two or more steps
away from that bone is removed. The rest is scaled to 100 %. A parent or child bone is one step, a sibling two.

### ❌ What happens
A jacket sleeve is fixed to the skin near the chest. The volume solve cannot reach into the loose cloth, so it
says the whole sleeve belongs to the chest. The forearm is two steps from the chest. So it is removed.

| Forearm weight on the lower sleeve | Result |
|---|---|
| Today, and repaired | 85.6 to 86.0 % |
| With the filter | 44.8 to 45.0 % |
| Volume solve alone | 0 % |

55 % of the lower sleeve points end with less than half their weight on the forearm. No message warns about it.
45 % is left only because of a safety net: where the filter would remove nearly everything, the point stays
as repaired.

## 3️⃣ The rule, fixed before any result

- Repaired weights ("repair + centre"). Volume weights from the patched candidate, no rings, cut, protect or
  clothes copy. No distance through cubes. Only skeleton steps are counted.
- A parent of a bone is its nearest deforming ancestor. Strongest volume bone = dominant bone.
- **Variant A:** remove a bone 2 or more steps from the dominant bone.
- **Variant B** (the form the earlier review replayed): the same, but only if the volume gives that bone no
  weight at all.
- A point stays as repaired if less than 5 % of its weight would be left, or the volume gives it nothing.
- Stop rule: forearm weight on a lower sleeve below 50 %, where today has 75 % or more.

One shape was added to the plan before the first run: a sleeve on a three bone chain (chest, upper arm,
forearm). The older sleeve shape has only two bones. No bone there can be two steps away, so the filter
**cannot fail it**. Nothing in the rule was changed after results.

## 4️⃣ Gate result

Sleeve: arm radius 40 mm, sleeve 8 mm thick, gaps of 2, 5, 10 and 20 mm, cut 2 mm into the skin where joined.
Forearm weight on the lower sleeve, worst run, range over the four gaps, in %:

| Shape | Today | Repaired | Volume | A | B |
|---|---|---|---|---|---|
| 2 bones, joined on the upper arm | 85.4 to 86.0 | same | 0 | 85.4 to 86.0 | 85.4 to 86.0 |
| 2 bones, free all round | 85.3 to 85.5 | same | 100 | 85.3 to 85.5 | 85.3 to 85.5 |
| 3 bones, joined on the upper arm | 85.3 to 85.9 | same | 0 | 85.3 to 85.9 | 85.3 to 85.9 |
| **3 bones, joined at the chest** | 85.6 to 86.0 | same | 0 | **44.8 to 45.0** | **44.8 to 45.0** |

Other shapes. "Leak" is mean weight on the wrong part, in % of all weight, mean of the runs.

| Shape | Today | Repaired | Volume | A | B |
|---|---|---|---|---|---|
| Tubes pushed in 1 mm, leak | 0.00 | 0.00 | 3.89 | 0.00 | 0.00 |
| Tubes pushed in 2 mm, leak | 0.00 | 0.00 | 6.41 | 0.00 | 0.00 |
| Tubes pushed in 5 mm, leak | 0.00 | 0.00 | 12.86 | 0.00 | 0.00 |
| Pressed legs, leak to other leg | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Heavy biped, arm on torso, unrelated parts | 0.49 | 0.49 | 0.35 | 0.27 | 0.43 |

- No point was left without weight in any run.
- Tubes: the filter left the repaired weights good. In some runs of variant A, 100 points were saved only by
  the safety net.
- Pressed legs: there was nothing to gain. Variant A still changed up to 3,742 points and removed the
  strongest bone of up to 325. Variant B changed up to 973 and removed the strongest bone of none.
- Arm on torso, the one gain seen: 0.22 % of weight (A) or 0.06 % (B) less on unrelated parts. A removed the
  strongest bone of up to 74 points, B of 2.

Volume and filter rows are 7 runs (5 grid shifts including none, 2 turns). Today and repaired are 3 runs
(as built and turned).

## 5️⃣ Bench, stability

**Not run.** The plan and the stop rule say so after a failed gate. So there are no case counts, no lines per
character, and no stability numbers for the filter.

## 6️⃣ Time and memory

Not measured in this step. From the earlier records: the volume solve takes 18 to 115 s on the detailed
bodies and the head, the repair 0.7 to 3.4 s. The filter needs both. Its own extra step was not timed.

## 7️⃣ Verdict

**Not worth a place next to the repair.** The filter trusts the volume solve about which part a point belongs
to. That is exactly what the volume solve gets wrong on worn clothes. It only removes bones, so it cannot add
leak, but it can remove the right bone. The one gain seen here is below a quarter of a percent of the weight.

The earlier replay (35 of 50 cases) did not include a worn sleeve on a chain longer than two bones.

## 🚫 Not verified

- The 52 bench cases, stability and time with these two methods.
- Real rigs where deforming bones hang under mechanism bones: the parent rule may count steps wrongly there.
- Other thresholds (3 steps) or other ways to pick the dominant bone. Not tried, on purpose.
- A sleeve with real geometry, a skirt or a hood. The shapes are simple tubes.
- No window, no pictures, no independent review.
- Checked on one case only (arm on torso): the two inputs of the filter equal the stored bench weights
  (largest difference 0.00000003).
