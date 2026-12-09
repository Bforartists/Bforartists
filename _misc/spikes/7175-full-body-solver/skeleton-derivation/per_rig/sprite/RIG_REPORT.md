# Rig report: sprite (CloudRig heavy biped)

## The rig in three lines
- Small chibi biped (Blender Studio "Sprite"): big head, cap (hat), big ears, full face rig, mitten hands with 4 two-segment fingers, 4 toes per foot.
- Generator: CloudRig. 1190 bones, 194 deform, 25 bound meshes (11 of them hidden alternates: melted cap, evil eyebrows, spare teeth). Height 20.6 cm, scale 1.
- Limbs use bendy "section" bones (Thigh1/2, Knee1/2, UpperArm1/2, Forearm1/2) driven by stretch (STR) bones. All deform bones have the deform flag.

## Blind truth (written first)
- File: `per_rig\sprite\truth.json`. sha256 `fd9b0f3a9a9d7bff89a220a603639669704ebb8343e218aa12b1440e48055859`.
- Made from my own bone list (`scripts\rig_bones.py`, `inspect.txt`: names, parents, weights, rest heads) before I ran derive. Not changed afterwards. No `truth_revised.json`.
- 43 joints: spine, ribcage, chest, neck (DEF-Head), head (DEF-Head_Top); per side thigh, shin, foot, toes, 4 toes, upper arm, forearm, hand, 8 finger joints.
- Face, jaw, tongue, teeth, eyes, brows, ears, nose are all bones of the head joint. The cap and its edge bones are ignored as a prop (9 bones).
- Doubts, written in the file: (1) one head joint or two (I drew neck + head); (2) the cap is big (about 2000 weight units) and has its own FK control, a rigger might keep it; (3) UpperArm_Bridge on the upper arm or on the chest; (4) individual toes under the toes joint (their heads sit 0.7 cm ahead of the toes pivot).
- If the cap were a truth joint, 9 of the "extra" joints would become matches. It would not change the story.

## Score (frozen derive.py, check.py, score.py; no changes)

| truth joints | derived joints | matched | missing | extra | wrong parent | truth bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 43 | 66 | 17 | 26 | 49 | 8 (of 17 matched; 9 right) | 19 / 185 = 10.3 % | 39.5 % |

- Precision 25.8 %. 118 truth-joint bones were ignored by the method, 9 cap bones became joints.
- Scoring artefact: the truth joint "head" was matched to a face bone (DEF-Eyelid_Upper4.R) because the head joint lists all face bones. The real head joint (DEF-Head_Top, derived [27]) is correct and counted as extra. Fair recall is about 18/43 = 42 %.

## Check results (check.py, 24 random poses)
- Evaluations 52, 2.9 s (rough; ten other testers were running). Derive: 246 evaluations, 31.8 s (rough, under load). Restore error 0.0.
- Typical joint: median over poses and joints 1.6 % of height. Worst joint (median over poses) 7.4 %.
- Joints over 1 % in their worst pose: 58 of 66. Over 3 %: 52 of 66. Every one of 24 poses has a joint over 3 %.
- Median worst joint per pose: 10.6 %. Worst single pose 30.8 % (right eye).
- Vertex error: mean 2.3 %, worst vertex per pose median 20.7 %, worst 55.7 %.
- By pose size (median joint error): amp 0.10 rad 2.9 %, 0.20 rad 4.4 %, 0.35 rad 6.4 %. Even small poses are bad.
- Rotation errors (median 103 deg) are meaningless here: the fit uses a wrong tree.
- 50 of 66 joints are flagged NOT RIGID (stretch 0 to 21 %, bendy segments 8 to 20 per bone). This is real: CloudRig stretches and bends every limb section.
- Stretch versus tree: the biggest errors are on joints that are NOT flagged non-rigid and are rigid by construction (eyes 30.8 / 26.5 %, cheek 19 %, jaw line 18 %, wrist 7 to 8 %). Those are tree errors (they hang on the wrong parent). Limb section joints (Thigh2, Knee2, UpperArm2, Forearm2) are both flagged non-rigid and wrongly parented, so the two causes mix there. I did not separate them with a check on the V2 tree (see variants: its check was better, median 1.2 %).

## The misses explained

### 1. 26 missing joints = every finger and toe segment (verified in part)
- Fingers: Finger_X2 are "detached tiny cluster, no measured parent"; Finger_X3 are "lone end bone".
- Verified from `debug_poses.npz` (primary stage = visible bones): the finger head stays exactly fixed in the wrist frame (residual 0.0 % h) but the finger never moves relative to the wrist (0.0 % h). Finger controls are not visible or are driven by sliders, so the "informative" gate (the child must really move in the stage) rejects the evidence. No parent candidate remains. This is the method report's case 1 (property-driven controls).
- Guess: the other two stages do move the fingers (rigid clusters came out as 194 of 194, nothing merged), but they tear the rig, so they give no usable pivot either. I did not save those stages.
- Then the area rule drops them: each finger piece has 0.06 % of the surface (limit 0.15 % for "lone" chains, 0.15 % for detached clusters). Verified in debug.json: Index2 mass 0.063 %, Index3 0.065 %.
- Toes: Toes.L has 0.106 % of the surface, lone end bone, ignored. Toe1..4 (0.095 %) "detached tiny cluster". Same reasons. Verified (mass, role and residual in debug.json).
- Cause in one line: on a character with a huge head and cap, hands and feet are under 0.15 % of the surface per bone. The absolute area thresholds (method report case 10) kill them.

### 2. Limb segments upside down and the wrong bone as the joint (verified)
- Each limb has two twist sections. In the primary stage they never move relative to each other (relative motion 0.0 % h, e.g. Thigh1 in Thigh2, UpperArm1 in UpperArm2, Forearm1 in Forearm2), and each head is fixed in the other's frame (residual 0.0 both ways).
- The method calls them "co-pivoted" and puts the one with more dependents on top. The distal section has the dependents (knee, wrist), so the distal section ends up as the parent of the proximal one. Thigh1, UpperArm1, Forearm1 then look like a lone tip (<0.15 %) and are ignored.
- Result: the joint is Thigh2 / UpperArm2 / Forearm2 / Knee2, whose pivot sits in the middle of the segment (mid-thigh at z 3.25 cm, not the hip at 4.18 cm). Its head is fixed in no body, so it has no measured parent and is attached "to the nearest joint".
- This explains 7 of the 8 wrong parents (thigh L/R, upper arm L/R, forearm L/R, shin R). The left upper arm even hangs under the left forearm.
- New failure case (not in the method report): twist sections that are rigid in the main stage get inverted order and lose their top part.
- Verified by variant V2 (below): a general rule "of two co-pivoted bodies, the one whose head lies on the other's tail is the child" gives Thigh1 > Thigh2(twist) > Knee1(Knee2 twist) and wrong parents drop from 8 to 3.

### 3. Root is the cap, torso hangs under it (verified)
- Method picks the parentless body with the biggest subtree area. The cap chain (Cap 22 % of the surface alone, plus edges and bases) is a connected tree and wins. The real root (DEF-Spine, subtree 18 %) is parentless but smaller.
- The torso, thighs, upper arms, jaw and others have no measured parent and are attached to the nearest joint of the main tree, which is a cap bone. Result: root = DEF-Cap_Edge2.L; Spine hangs under DEF-Cap_Base_Back; the right thigh, right upper arm and jaw also hang under a cap base; the left arm hangs under the cap edge via the forearm.
- Evidence: skeleton.txt and parent_evidence ("attached to nearest joint (no measured parent)" on 15 joints). Cap's mass share in debug.json 22.5 %.
- New failure case: a heavy prop with a clean pivot chain steals the root.
- Part guess: the hidden alternate meshes (cap.melted, evil eyebrows, diaper_alt) double the cap and brow mass. Variant V1 (skip hidden meshes) did change the numbers but did not move the root. So this is not the main cause.

### 4. 49 extra joints (verified from skeleton.txt)
- 9 cap bones (prop, my truth ignores them): Cap, Cap_Base.L/R/Back, Cap_Edge1/2.L/R. Real but not in truth.
- 6 ear bones (Ear, Ear1, Ear2, both sides) kept as joints (they hang off cap bases, a wrong parent).
- About 30 face bones kept as joints: eyes (2), evil eyebrows (6), eyelids (about 14), brow rings, cheeks (2), lip tops (3), teeth, nose tip, jaw (1), jaw lines (4), chin. They are small and they have a measured pivot chain, so the helper/fan/lone rules (tuned on sky, jack, bird) do not remove them. Case 7 of the method report (big face leaves dozens of joints).
- Also the left/right difference: right eyelids chain under cheek R, left under cheek L, some eyelid bones are "lone end" on one side and kept on the other.
- Eyes and eyelids hang off the evil-eyebrow chain (joint [34], [43], [45]): nonsense tree, from weak evidence.

### 5. Jaw, chin, tongue, lips
- Jaw is a joint with no sensible parent (attached to a cap base). Not a miss by truth (collapsed in head), but a user will see "jaw hanging off the cap".

## Usability judgement
A solver on this skeleton would NOT give a sensible full body pose.
What a user would see:
- Wrong root: the pelvis/spine hangs below a cap bone. Dragging the cap would move the whole body; dragging the foot would try to carry the cap.
- No hands: no finger joints, no toes. The hand is a joint (Wrist) hanging off the forearm piece, ok, but the rest of the hand is gone.
- Limb pivots in the middle of the segment (thigh pivot at mid-thigh, elbow joint is a mid-upper-arm piece). A pose would bend the leg in the wrong place.
- Left upper arm is below the left forearm; right arm and right leg are not connected to the torso at all but to cap bones.
- About 30 face and ear joints around the head, many wrongly parented. Dragging one eyelid would swing the face.
- Left and right differ: right face chains differ from left, the left arm is wired through the forearm and the right is not.
- What is right: the spine chain (Spine > RibCage > Chest > Head > Head_Top) is correct and measured; left leg Thigh2 > Knee1(+Knee2 twist) > Foot is a valid line (with the wrong top piece); wrist under forearm.

Hand corrections (a rough, honest count):
- 1 re-root to the spine.
- 49 extra joints to delete or merge (about 5 group actions if the tool allows selecting the face, ears, cap).
- 26 joints to add (16 finger, 10 toe), each also needing a parent.
- 8 re-parent actions for the limb roots and the left upper arm, plus 6 pivot moves from mid-segment to the segment head.
- Total: about 90 single corrections, about 20 if group actions are allowed. Clearly not usable without fixes.

## Which expected failure cases showed up
- Case 1 (controls only reachable by properties): yes, fingers and toes (no relative motion in the visible stage).
- Case 5 (bendy chains, rigid false everywhere): yes, 50 of 66 joints flagged non-rigid, 8 to 20 bbone segments per bone.
- Case 7 (big face leaves dozens of joints): yes, about 30 face joints.
- Case 10 (absolute thresholds): yes, hands, feet and fingers fall under 0.15 %.
- Case 9 (IK-heavy rigs in check): partly; check numbers are bad mostly because of the tree.
- Not seen: cases 2, 3, 4, 6, 8, 11 (derive read 11,014 vertices, 31.8 s under load).
- New failure cases:
  a. Twist section pairs ordered upside down; the proximal part is then thrown away as a lone tip and the joint pivot is in the middle of the segment.
  b. A heavy prop chain (cap) wins the root choice by subtree mass, and parentless body parts are attached to the nearest joint of that tree.
  c. Hidden alternate meshes that are bound to the armature count in the mass (verified only that the bound list holds 25 meshes, 11 hidden; the effect on the root is small).
  d. Primary stage with 95 visible bones: all 194 bones end as separate clusters (rigid clusters 194), so nothing is merged and the method relies entirely on pivot evidence.

## Optional variants (copy `scripts\derive_v.py`; not part of the frozen method)
Switches by environment variable. Scored against the same truth, same check.py. Each run once, deterministic.

| variant | derived | matched | extra | wrong parent | bones correct | recall | check: joints >3 % | vertex mean | median joint err |
|---|---|---|---|---|---|---|---|---|---|
| frozen | 66 | 17 | 49 | 8 | 10.3 % | 39.5 % | 52 | 2.31 % | 1.61 % |
| V1 skip hidden meshes | 104 | 29 | 75 | 20 | 16.8 % | 67.4 % | 88 | 2.27 % | 1.80 % |
| V2 head-on-tail orders co-pivoted pairs | 68 | 17 | 51 | 3 | 14.1 % | 39.5 % | 51 | 2.16 % | 1.23 % |
| V1 + V2 | 100 | 29 | 71 | 13 | 20.5 % | 67.4 % | 81 | 2.12 % | 1.50 % |

- V2 is the useful one: it fixes limb order (twist sections carried by the proximal bone, correct pivot at hip, shoulder, elbow, knee) and cuts wrong parents 8 to 3. Rule: when two bodies share a pivot and one has its head at the other's tail, the one with the head at the tail is the child. General, no names. It did not fix the root and the fingers.
- V1 raises matched joints (29) because the smaller totals let more small bones pass the mass rules, but extras go up too (75) and the check is worse. Not recommended alone.
- Not tried (ideas for a later version): pick the root by the torso evidence (the body with the most limbs hanging on it) rather than by subtree area; scale the area thresholds by the median bone mass, not by total surface; allow fingers as children of the wrist when their head stays fixed in the wrist frame even if the stage shows no relative motion.

## What I did not check
- The other two posing stages ("free", "all"): their matrices were not saved, so the claim that fingers move there and tear the rig is a guess.
- Whether the root fix alone (re-root to the spine) would remove the check errors; I did not run a manual tree through check.py.
- Why the eyes hang under the evil-eyebrow chain (guess: weak pivot evidence among many small face bones; not verified).
- Whether the hidden alternate meshes should count. I did not test removing the cap itself.
- Timings: noisy, many other testers were running.
- Files in `per_rig\sprite\`: `truth.json`, `out\` (skeleton, check, score), `out_debug\`, `out_v1`, `out_v2`, `out_v12`, `scripts\` (rig_bones.py, rig_bones2.py, make_truth.py, resid.py, derive_v.py), logs.
