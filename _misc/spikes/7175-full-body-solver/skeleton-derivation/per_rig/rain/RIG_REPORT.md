# RIG_REPORT: rain (CloudRig, heavy biped)

## The rig in three lines
- Human girl, standing, biped with fingers, jaw, eyes, ears, ponytail, scarf, shoes. Rain from Blender Studio, CC-BY, built with CloudRig.
- 2166 bones, 392 with the deform flag (55 of them carry no weight). 51,719 vertices on 20 bound meshes. Height 1.649 m, scale 1.
- Full bendy-bone face grid (about 270 face deform bones), each limb segment split in two bendy halves, stretch-to chains everywhere, IK/FK. About 90 ms per update (manifest).

## 1. Blind truth (written before the first derive run)
- File: `truth.json`, sha256 `0d4fa36a39d016786de4083e86bfa616101a9b2065afe684d85327b69592529d` (unchanged after scoring; re-checked).
- 61 joints: pelvis (root), spine1-3, neck, head, jaw; per side clavicle, upperarm, forearm, hand, thumb 3, four fingers x 4 segments, thigh, shin, foot, toe.
- 355 bones assigned. Hair and scarf ignored (9 bones). Zero-weight bones listed nowhere.
- Judgement calls: the two bendy halves of each limb segment (Upperarm1/2, Forearm1/2, Thigh1/2, Shin1/2) are one joint. COR (corrective) bones ride on their segment. Jaw is a joint; lower lip, lower teeth, tongue ride on it. Eyes, eyelids, brows, nose, cheeks, ears, upper teeth ride on the head (as in sky). Pelvis is root, Spine1 its child (in the rig they are siblings under STR-Spine1).
- Doubts: Index1 starts inside the hand, so it may be a metacarpal and the finger may have only 3 phalanges; eyes and tongue as joints; COR-Thumb bones on the hand is a guess.

## 2. Score (frozen derive, check, score; no override)

| truth joints | derived joints | matched | missing | extra | wrong parent | truth bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 61 | 178 | 47 | 14 | 131 | 11 | 59 / 355 = 16.6 % | 77.0 % |

Precision 26.4 %. Bones: 59 correct, 119 on the wrong joint, 177 truth bones ignored by the method (mostly face), 8 truth-ignored bones (hair, scarf) made joints.

Scoring artifact: the truth "head" joint (about 100 bones) was matched greedily to a derived face joint, so the real derived `DEF-Head` joint appears in the "extra" list. The real head joint exists and has the right main bone. Joint recall is therefore probably 1 joint too generous or too low; I did not change the scorer.

## 3. Check results (24 random poses, 52 evaluations)
- Typical joint: median over poses of the median joint = 0.24 % of height; worst joint on that measure 1.29 %. Joints whose median error is over 1 %: 7.
- Worst pose per joint: median over joints 1.20 %, 90th percentile 8.1 %, worst 12.9 % (right pinky).
- Joints over 1 % in their worst pose: 104 of 178. Over 3 %: 41. Poses where some joint is over 3 %: 18 of 24. Median pose's worst joint: 4.3 %.
- By amplitude: 0.1 rad: median 0.51 %, max 4.9 %; 0.2 rad: 0.97 %, 10.3 %; 0.35 rad: 1.07 %, 12.9 %.
- Vertex error: mean 0.60 %, 99th percentile 12.7 %, worst vertex 13.2 % (right pinky base). Median pose's worst vertex 6.2 %.
- Rotation error of the hand joints up to 134 degrees (left hand) in the worst pose.
- Ignored bones stray up to 32 % of height in the worst pose (which bones: see check.json `ignored_stray`; I did not look).
- By region (worst-pose max joint error): trunk 0.41 %, legs 2.4 to 3.3 %, head/face 4.9 %, jaw group 3.0 %, left arm 10.3 %, right arm 12.9 %.
- Cost (rough, ten other testers were running): derive 246 evaluations, 126 s; check 52 evaluations, 11.5 s. Restore error 0.0. Method report's dev rigs: 2 to 9 s, so this rig is 14 x the slowest dev rig.
- Not rigid (flag): almost every body joint and all bendy face bones. 160 of 178 joints.

Separating "rig stretches" from "tree wrong":
- Rig stretches or bends (verified from constraints): the arm chain. `IK-Arm_Stretch` is a STRETCH_TO bone to the IK hand; the upperarm shows stretch 17 to 18 %, `IK-Arm_Stretch` 22 to 24 %; Spine, Neck and Pelvis report stretch too (Pelvis 60 % is a measurement artifact of a bone with a TRANSFORM constraint, guess). Forearm and hand errors of 5 to 12 % are partly this.
- Tree wrong: the hand hangs under `IK-Arm_Stretch`, finger chains are broken at Ring2/Pinky2, so the fingers get 5 to 12 % errors and up to 175 degrees rotation error. The trunk, legs and head are fine (under 3.3 %).
- I did not separate the two for the arm with an experiment (see "not checked").

## 4. The misses, explained

Missing (14), all fingers: index3, index4, middle3, middle4, ring2, pinky2, thumb3, both sides.
- Cause (verified from skeleton.txt): the rule "lone end bone under 0.15 % of the surface" ignored them. Each of these bones has an area share of 0.06 to 0.08 %. The rule looks at a chain of single children and the sum of its mass. `DEF-Index3` + `DEF-Index4` is 0.12 %, so they are dropped; the same for Middle3/4, Ring2, Pinky2, Thumb3.
- Ring2 and Pinky2 are single-bone "chains" and ignored, which leaves Ring3 and Pinky3 hanging from the hand (wrong parent, 8 of the 11 wrong parents, verified).
- With threshold 0.0004 instead of 0.0015 (variant A below) all 14 come back. That is a verified fix of this miss.

Wrong parents (11):
- Hand L/R under clavicle (verified): the derived tree is Clavicle > IK-Arm_Stretch (zero weight, deform flag set) > Hand. `IK-Arm_Stretch` starts at the shoulder and stretches to the IK hand; its pivot equals the upperarm pivot, and the wrist stays fixed in its frame (residual 0.000 %). The forearm, a bendy stretchy bone, is a worse fit, so it loses. The real Forearm is a sibling of this stretch bone. Which means: a hidden IK mechanism bone left behind in the tree (method report failure case 9/1). Why the stretch bone beats the forearm is a guess.
- Ring3/4 and Pinky3/4 under the hand, 4 per side (verified): the pivot test failed (residual 2.5 % of height) and the method fell back to the rig's own parent chain (non-deform FK bones), then to the hand. Cause of the 2.5 % residual unknown (guess: finger curl is driven by a control or driver that moves the bones without a rotation about the parent's tail).
- Jaw (truth) matched to `DEF-Tongue1`, which hangs under the Neck instead of the Head (verified: "attached to nearest joint, no measured parent"). The lower-face group (Tongue1/2, Teeth_Bot, Lip_Bot, 11 joints) has no measured parent; the tongue root has an Armature constraint, no normal parent. Neck chosen as nearest segment.

Extra (131), grouped:
- Face (about 90 joints under Head, plus 8 more in the jaw group): eyelids, brows, lips, nose, cheeks, forehead, FaceRing, laugh lines, ears. These are bendy-bone grid bones driven through STRETCH_TO and Armature constraints; they move relative to each other under posing, so the rigid test splits them and the 0.15 % rule is too small to ignore them. 100+ face joints is the largest failure by count. Eyes (2) and ears (6) are real but I called them head riders.
- Real jaw: `DEF-Jaw` itself is not a joint. It is carried by `DEF-Head` as a "helper" (small leaf inside the parent's span). Head then reports rider off-rigidity 6.2 % of height (verified in skeleton.json). So the jaw cannot be grabbed, while its lower lip, teeth and tongue pieces (the real jaw content) float as separate joints.
- Legs (12 joints): Thigh2 and Shin2 are not merged as twist (stretch ratio 7 %, bbone), plus COR bones (Shin_Top, ShinCap, Shin_Bot, Thigh_Back) each become a joint. The COR bones have no parent in the rig (Armature + Transform constraints), so they were posed as free roots and the pivot search put Thigh2 below `DEF-COR-Shin_Top` (verified in the tree: Thigh1 > COR-Shin_Top > Thigh2 > Shin1). Not verified: why the twist rule failed (probably the swing limit of 3.4 degrees is exceeded because the bendy halves are bent).
- Arm: `IK-Arm_Stretch` L/R (2), `DEF-COR-Upperarm_Top.L` (1, hung under the Neck).
- Hair (5) and scarf (3): joints, truth says ignored. Not real errors if the user wants cloth/hair; they are a few bones each.
- Head_Top, MSTR-Head_Upper, Root_Ear: cap and mechanism bones as joints.

Wrongly attached bones: 119 on the wrong joint. Most are face bones, which the truth puts on the head but the method splits into 100 joints (the score counts each as wrong).

## 5. Usability judgement
Would a solver give a sensible pose?
- Trunk, spine, neck, legs, feet, toes, clavicles: yes. Errors under 3.3 % of height even in strong poses.
- Arms: the shoulder, upperarm and forearm joints are fine, but the hand is hung under the zero-weight IK stretch bone, which sits at the shoulder. The solver would move the hand through a bone that the user never sees as an arm segment, and 5 to 12 % error is shown. The user would notice the hand and fingers pull away from the arm.
- Fingers: each hand misses 7 joints, and ring and pinky finger tips hang from the palm. Fingers would be too stiff or tear.
- Face: 100 small joints. A grab on the face would move one eyelid or a cheek point. The jaw is not a grab-able joint.
- Left and right differ in the jaw group: `Teeth_Bot_1.L/2.L` are joints, the right ones are ignored (verified in the ignored list). The rest of the face I did not compare.
- Hair and scarf: 8 extra joints that a user would simply never grab.

Hand corrections to make it right (my count, derived from the score and tree):
- Face: about 100 joints into Head (1 operation if "merge subtree" exists, about 100 single merges otherwise).
- Jaw group: reparent Tongue1 to Head and merge the other 10 joints into one jaw joint: 11. Plus make the jaw a real joint: included.
- Hands: reparent Hand L/R to Forearm, delete IK-Arm_Stretch L/R: 4.
- Fingers: add 14 joints (index3/4, middle3/4, ring2, pinky2, thumb3 x2), reparent ring3/4 and pinky3/4: 8. Total 22.
- Legs: merge 12 (Thigh2, Shin2, 4 COR bones per leg).
- Upperarm COR bone: 1.
- Hair, scarf: 8 deletes.
- Total about 158 single operations; about 59 if the face (104 joints, one bulk merge) counts as one.
- Body only (without face, hair and scarf): 4 + 22 + 12 + 1 + 11 = 50.

## 6. Method-report expected failures, seen or not
- Case 1 (hidden or property-only controls): seen in a milder form. The all-bones stage was used (moved 100 % in all three stages). The IK stretch bone is a left-behind mechanism that becomes a joint (case 9 as well).
- Case 4 (spinners merged as twist): not seen. The opposite: bendy twist halves (Thigh1/2, Shin1/2) were not merged.
- Case 5 (bendy chains): seen. Every bendy face bone and limb half is flagged not rigid.
- Case 7 (big face rig): seen, the strongest failure: about 100 face joints. The method report said "dozens"; here it is over a hundred.
- Case 9 (IK in check): seen. The arm stretches 17 to 24 %.
- Case 10 (tolerances in fractions of height): seen. The finger phalanges (0.06 % of the surface) fall under the 0.15 % lone-tip rule.
- New failure case A: a zero-weight deform-flag bone (IK-Arm_Stretch) becomes a joint and takes the child (hand) from its real parent.
- New failure case B: a chain of equally thin single bones (finger distal bones) is dropped by the "lone chain" rule although it is not a tip: the chain is the finger.
- New failure case C: parentless corrective bones (COR) with Armature/Transform constraints sit between Thigh1 and Thigh2 and become the parent. They split the leg.
- New failure case D: the lower-face group has no measured parent, and "nearest joint" picks the Neck, not the Head.
- Not seen: cases 2, 3, 6, 8, 11 (this rig has a normal Armature binding, scale 1, 51k vertices; reading was fast).

## 7. Optional variants (copies of derive.py in `scripts\`, thresholds only, no names)
Each variant was run with the frozen check.py and score.py against the unchanged truth. Timings rough.

| variant | change | joints derived | matched | missing | extra | wrong parent | bones right | check: vertex err p99 / max |
|---|---|---|---|---|---|---|---|---|
| frozen | none | 178 | 47 | 14 | 131 | 11 | 16.6 % | 12.7 / 13.2 % |
| A | `min_mass_free` 0.0015 to 0.0004 | 199 | 61 | 0 | 138 | 11 | 20.6 % | 12.7 / 13.2 % |
| B | candidates = weighted bones only (drop zero-weight deform-flag bones) | 180 | 47 | 14 | 133 | 9 | 16.6 % | 13.0 / 15.6 % |
| A+B | both | 207 | 61 | 0 | 146 | 9 | 20.6 % | 13.0 / 15.6 % |

- A fixes all 14 missing finger joints. Ring3/4 and Pinky3/4 still hang under the hand, because the parent evidence fails there (wrong parent still 11). Extras rise by 7 (more small bones become joints: probably the hair and teeth).
- B moves the hand under the forearm (2 wrong parents gone: 11 to 9), but the check gets slightly worse for the worst vertex (15.6 %), and truth bones missing from the derived skeleton rise to 27 (some weighted bones with tiny weight are dropped; not investigated). Verified only by the score and check numbers.
- None of these fix the face (about 100 extra joints) or the jaw, which are the largest errors by count. I did not try a third variant.
- These are suggestions for a later version, not results of the frozen method.

## 8. Not checked
- I did not verify why the Ring and Pinky pivot test fails (2.5 % residual), nor why the twist rule did not merge Thigh1/2 and Shin1/2.
- I did not separate arm stretch error from arm wrong-parent error with an experiment (for example: re-run check with the hand reparented).
- Left/right symmetry of the face joints was not counted.
- `kind` labels were not scored (in the tree, many face bones got kinds like wing, limb, digit; Neck and spine got 'spine').
- No pose with the rig's real actions (19 actions are in the file) was tried.
- No repeat with another seed; one run each. Differences of one or two joints in the variants are within noise.
- The scoring artifact for the head joint (section 2) was not corrected.
- Output files: `out\` (skeleton.json/txt, stats.json, check.json/txt, score.json, logs); `var_A\`, `var_B\`, `var_AB\`; scripts in `scripts\`.
