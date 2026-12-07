# Rig report: ball_legs

## The rig
- A ball with two legs (thigh, shin, foot, toe per side). Hand built, 60 bones, 16 deform, unit scale 0.01, height 0.765.
- Armature `RIG-Ball.legs`. The legs have IK and FK chains, pole bones and COPY_TRANSFORMS deform bones.
- The ball is deformed by squash and stretch: six `DEF-torso.*` bones under `torso.squash`. The visible `GEO-Ball` uses Mesh Deform on a hidden cage (`GEO-Ball.meshcage`, Armature modifier). The method only sees the cage (1434 vertices, not 4444).

## Blind truth
- Written before derive was run, from bone list, weights, rest positions and constraints. File: `truth.json`.
- sha256: `7bbbd71c5a241827c8d7142aabad7396d35d89793ca8b73f778c0b2f1bb9f37c`
- 9 joints: one root `torso` (the six DEF-torso bones ride on it), per side thigh, shin (+ shin_cap), foot (DEF_instep + unweighted DEF_foot), toe.
- Doubts (also in the file): a rigger might keep the six torso bones as separate squash axes. DEF_instep is a reversed bone (head at the ball of the foot, tail at the ankle), so the foot joint sits at its tail.
- Truth was not revised.

## Score (frozen derive, check, score; logs in this folder)
| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 9 | 16 | 9 | 0 | 7 | 2 | 9/18 = 50.0 % | 100 % (precision 56 %) |

Extras: 5 torso bones (Top, R, L, Back, Front) and the 2 shin caps. Wrong parent: both feet (`DEF_instep.L/R`) hang on the torso instead of the shin.

## Check
- 24 poses, 16 joints. Typical joint: median over poses of the median joint 1.49 % of height. Worst joint (median over poses) 8.9 %.
- Joints over 1 % in the worst pose: 15 of 16. Poses with any joint over 3 %: 22 of 24. Worst joint error 43.5 %.
- By amplitude (0.10 / 0.20 / 0.35 rad), median joint error of the worst pose: 3.6 / 9.4 / 11.6 %.
- Vertex error (worst vertex per pose): median 15.6 %, worst 50.9 %. Mean over all vertices and poses 3.96 %. This is on the 1434 cage vertices.
- Rotation error median 71 degrees, max 179 degrees (feet, toes, shin caps).
- Not rigid, flagged by derive: torso root, both feet, both shins (stretch 12 to 17 %).
- Cost (rough, machine is loaded): derive 246 evaluations, 0.3 s in script (about 1 s with startup); check 52 evaluations, 0.1 s.

## The misses explained
1. Feet hang on the torso, with length 0.0 % (verified from `parent_evidence`: "attached to nearest joint (no measured parent)").
   - The foot body is only `DEF_instep`. Its head is at the ball of the foot, not at the ankle. The ankle is its tail.
   - The method tests only bone heads as pivots. The bone that has its head at the ankle (`DEF_foot`) has no weight and no use as a body, so it is not a candidate.
   - So no pivot fits in the shin frame, and the fallback attaches the foot to the nearest joint. Verified by the evidence text and by the toe being a measured child of the instep. The "heads only" cause is my reading of the code (lines 511-523, 592), not tested by a change.
   - This is the cause of both wrong parents and of the worst check errors (toes 41 %, feet 43 %): the foot is posed about the wrong point.
2. Five torso bones are separate joints, and so are the two shin caps.
   - Torso: the bones are free to rotate by themselves in the rig, so random rotations move each one alone. Rotation-only evidence cannot see that they are one ball driven by squash and scale. The method report lists this under expected failure 6 (ball, squash and stretch). Guess for the reason: no scale is posed.
   - Shin cap: it has a COPY_SCALE constraint and carries 1.2 % of vertices, pivot at the ankle end of the shin. It is more than the helper limit (0.6 % and inside parent span), so it stays a joint ("end"). Not tested by changing the limit.
3. Why the five torso extras all attach to the root and are labelled `limb`: no measured parent (same fallback). The kind guess calls five identical short bones from one hub "limbs". That is the lookalike rule, as expected.
4. Thighs also had no measured parent (attached to nearest joint, the torso). They came out right only because the nearest joint is the right one. Probably because the legs are driven by COPY_TRANSFORMS from FK/IK chains rooted at `master`, so the thigh pivot does not stay fixed in the torso frame. Guess.

## Usability for a solver
- A user dragging the ball would see six small bones in the torso instead of one body. That is not a harm: they are tiny sub-bodies near the center, but a solver may rotate them against each other and tear the ball.
- Dragging a foot would rotate it about the toe base, not the ankle, and the shin would not carry the foot. This is a real problem: legs would not bend at the ankle.
- Legs, knees and left/right are symmetric: both sides came out the same.
- Hand corrections to make it right: 2 re-parents (feet to shin, also moving the pivot to the ankle), 5 merges of torso bones into the root, 2 merges of shin caps into shins. Total 9. Of these only the 2 foot fixes are essential.

## Check separation: stretch or wrong tree
- Feet and toes: wrong tree (pivot at the wrong place). Errors 41 to 43 % cannot come from stretch alone.
- Torso bones (11 to 23 %): wrong tree, because they are separate bodies in the derived skeleton while in the rig they move together. Not verified by a fit of a merged tree.
- Shins (5 %): partly stretch (flagged NR, stretch 12 to 17 %, from the IK/STRETCH_TO of the leg). Not separated further.
- Root: flagged not rigid (stretch 13 %) from the squash.

## Expected failure cases from the method report
- Showed up: case 6 (ball with scale/squash: many bodies instead of one).
- Showed up in part: case 4 (a bone that only spins / a helper kept as a joint), shin caps.
- Case 9 (IK-heavy rig, large check errors): partly, but here the errors are mostly the tree.
- Not met: no hidden-control tearing, no spider-style pairing issue.

## New failure cases
- Reversed bone: the joint is at the bone's tail, the pivot test looks only at heads. A foot bone drawn from toe to ankle is attached by fallback.
- Mesh Deform: the visible ball mesh is invisible to the method; only the hidden cage was measured, and 3 of 4 of the vertices are not covered by the score or the check. The method report listed this (case 2) as "script stops", but here it ran with the cage only.
- Truth 9 joints against 16: joint recall 100 % hides precision 56 %.

## Optional variants
Not done. A general fix (add bone tails as pivot candidates) needs pseudo-bone indices through the whole pipeline; I did not do it in a copy. A scale-aware merge for the torso was not tried either.

## Not checked
- Whether adding tails as pivots fixes the feet.
- Whether a merge test with scale would join the torso bones.
- Check results on the full Ball mesh (only the cage).
- Repeats with other seeds.
