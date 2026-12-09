# Rig report: cat (frozen puppet skeleton method, blind truth)

## The rig
- Four-legged cat imported from glTF (Sketchfab, CC-BY). 21 bones, all deform, no constraints, no drivers, no control bones. Three meshes (2084 vertices) bound by Armature modifier.
- Bone parenting is already a sane tree: import root, pelvis (Butt_19), spine (Back_9), neck, head, jaw/mouth, two 3-bone front legs (with shoulder), two 3-bone back legs, a 3-bone tail. No toes, no fingers.
- Size: manifest height 0.393 (Z extent). The script measured "height" 0.705 (largest extent = body length, along Y). All percentages below are of 0.705.

## Blind truth
- Written from my own bone/weight/rest-position dump before running derive. File: `per_rig\cat\truth.json`.
- sha256: 616deeb9e1ecab6ac96269dd1a96211b122ff4bd11c051bcede4aaa3a1bb1973
- 19 joints. Judgement calls: `GLTF_created_0_rootJoint` has zero weight and sits at the origin, so ignored; pelvis (Butt_19) is the root. `Mouth_0` (jaw/muzzle, 196 weight) rides on the head by the "face collapsed" rule. DOUBT: a rigger could keep it as a jaw joint. Shoulders carry weight, kept as joints. Tail = 3 joints.
- Truth not changed after seeing the result; no truth_revised.json.

## Score (score.py, frozen)
| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 19 | 21 | 19 | 0 | 2 | 0 | 19/20 = 95.0 % | 100 % (precision 90.5 %) |

If Mouth_0 is accepted as a jaw joint (my doubt), the score would be 20 matched, 1 extra, bones 100 %. I give the original score as the result.

## Check (check.py, 24 poses)
- Joint position error: median, p90 and max all 0.0 % of height (largest 4e-5 %). Joints over 1 %: 0. Poses with any joint over 1 % or 3 %: 0.
- Rotation error: median 0.02 deg, max 0.026 deg.
- Vertex error: worst vertex 0.0001 %, mean 0.0 %. Ignored bones stray: 0.
- No joint flagged non-rigid. No stretch, no bendy bones.
- Cost: derive 246 evaluations, 0.3 s in script (1 s wall incl. start). Check 52 evaluations, 0.09 s. Rough, other testers were running.
- Restore error 0.0 in both.

## The misses explained
Two extras, no missing, no wrong parent, one wrong-bone attachment.
1. `GLTF_created_0_rootJoint` extra (root, zero weight). It is the import root, with no vertex weight. The method drops zero-weight bodies only when nothing below them controls a vertex. Here the whole body hangs below it, so it counts as the root with 0 % verts, and the pelvis becomes joint 1. VERIFIED by the skeleton text (root, verts 0.0 %, whole tree below) and the stats (bones_ignored 0). The reason is a reading of the rule, not a separate experiment.
2. `Mouth_0` extra, and the one "wrong joint" bone. In this rig the jaw moves on its own: it is a real rigid body with a fixed pivot on the head. The method has no rule that folds a big face bone into the head (9.3 % of vertices, far over the helper limit 0.6 %). So it is a joint. This is a judgement conflict with my own truth, not a method error as such. VERIFIED by the skeleton (pivot test passed, body is separate).
No guesses needed: the tree is the bone tree.

## Usability
- A solver posing this skeleton would give a sensible cat pose. All four legs, the tail, head and spine can be grabbed. Left and right are the same. The tail hangs off the pelvis, which is correct.
- What a user would notice: (a) an extra root joint at the origin under the pelvis, with no mesh; dragging the body drags the pelvis and the origin root would be the one holding the whole body fixed (or the solver root pivot sits at the ground origin, not at the pelvis); (b) a jaw joint on the head, which may be wanted; (c) `kind` labels are wrong: Back_9 "end", Neck and Head "digit", shoulders, arms and front paws "digit", tail "limb". Not scored.
- Hand corrections: 1 to 2. Drop the unweighted root (re-root on the pelvis) = 1. Merge Mouth into head = 1 more, only if no jaw is wanted.

## Method report failure cases
- Case 4 (spinners merged as twist): did not show.
- None of the expected cases (hidden controls, IK stretch, spider, snail, facial rig) occur. This is an easy rig: nothing to hide, nothing to stretch.
- New small case: an unweighted import root above the real root (common in glTF). Kept as root because its subtree is the whole body. Weak case: `kind` guess on a quadruped with 3-bone legs and no spine twin is poor.
- Not shown: "height" is the largest extent (0.705), not the 0.393 Z height. Tolerances scale with that, i.e. are 1.8 times looser than for the upright height here. Pivot tolerance 0.2 % of 0.705 = 1.4 mm. Not a problem here but it shows the case 10 effect on a long animal.

## Optional variants
Not run. The main failure (zero-weight root) is trivial; I did not test a change to fix it.

## Not checked
- Real animation (none in file).
- Whether the zero-weight root hurts a solver in practice.
- `kind` correctness in detail, left/right consistency beyond reading the tree.
- Thresholds on a rig with tiny fingers: none here.

## Files
`per_rig\cat\`: truth.json, derive.log, check.log, score.log, out\ (skeleton.json/txt, stats.json, check.json/txt, score.json), scripts\ (inspect.py, mk_truth.py), res\.
