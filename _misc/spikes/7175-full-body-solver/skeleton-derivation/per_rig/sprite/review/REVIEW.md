# Review: sprite (CloudRig heavy biped with cap), tester's RIG_REPORT.md

All runs: frozen scripts, `-b --factory-startup`, no autoexec, timeouts, `res\` here. Rig never saved. Experiments change the rig
in memory only, through a separate pre-script; they are tests of a cause, not results of the frozen method.
Scripts in `review\scripts\`, outputs in `review\out_*`, `review\chk_*`, `review\limb\`.

## 1. Reproduction: holds
- Two fresh derive runs (in parallel): `skeleton.json` byte-identical to each other and to the tester's `out\skeleton.json`.
- check.json identical except `seconds`; score.json identical. 246 evaluations; 47 s per derive here (machine loaded), check 3.3 s.
- Score (tester's truth): 43 truth, 66 derived, 17 matched, 26 missing, 49 extra, 8 wrong parents, bones 19/185 = 10.3 %, recall 39.5 %.

## 2. Truth table: plausibly blind; fair except the cap
- sha256 `fd9b0f3a…5859` matches. Times: inspect.txt 15:10:35, truth.json 15:11:47, first derive output 15:12:24. Plausibly blind.
- 43 joints = 5 trunk/head + 2 x 8 leg/toe + 2 x 11 arm/finger. Deform bones support it: fingers have only segments 2 and 3,
  Toe1..4 are separate FK-controlled toes riding on DEF-Toes. Neck + head as two joints is fair (two visible FK head controls).
- Disagreement: the cap is not a removable prop. It is a big deforming body part (9 deform bones, 59 % of the area the method
  measures, incl. the hidden melted-cap meshes), has its own control FK-Cap, and the file's walk cycles (Walk_Jolly/_Skip/_Sneaky)
  key FK-Cap and Cap_Edge. Reviewer truth `review\truth_reviewer.json` = tester's truth + one `cap` joint under the head (rim bones ride).
- Score under reviewer truth: 44 truth, 66 derived, 18 matched, 26 missing, 48 extra, **10 wrong parents**, bones 21/194 = 10.8 %,
  recall 40.9 %, precision 27.3 %.
- Bias: the tester's truth hid two parent errors (spine hangs under the cap; cap not under the head) because ignored cap joints are
  skipped when parents are compared. So it flattered the tree on parents (8 vs 10) and cost one match. Small, but in the method's favour.
- score.py artefact (tester noted it, holds under both truths): truth `head` is matched to DEF-Eyelid_Upper4.R and the real head
  joint DEF-Head_Top counts as extra. With the right match: 7 wrong parents (tester truth), 9 (reviewer truth); matched unchanged.

## 3. The stated causes
**(1) Twist sections ordered upside down: holds, with corrections.** Captured all three posing stages of the frozen run
(`out_capture`, wrapper only, identical output). Thigh1/Thigh2: relative motion p85 0.0 % h (visible), 0.44 (free, below the 0.5 gate),
1.04 (all); pivot residual 0.0 both ways in "all". So the mutual (co-pivoted) evidence comes from the "all" stage, not the visible
stage as the report says; the visible stage is skipped for these pairs. Thigh2 then outranks by dependents (knee). Same for
UpperArm1/2, Forearm1/2, Knee1/2. Also Thigh1's head in DEF-Spine misses the strict tolerance (0.26 % vs 0.2 %, spine stretch).
Tester's V2 rerun: identical output, wrong parents 8 -> 3. But cause (1) explains 5 wrong parents (thighs, forearms, shin R),
not "7 of 8": the **upper arms stay wrong in V2** because the visible shoulder control P-ROOT-UpperArm (no deform bone) moves the
arm root against the chest (alone, 0.3 rad: 1.6 % h motion, pivot 1.56 % h off). The 8th is the score artefact.
**(2) Cap wins the root by area: partly.** The numbers are off: DEF-Cap alone is 22.5 % and is itself a separate parentless body;
the winning fragment is the cap rim/base chain, subtree 40.9 %, against the spine fragment 18.0 %; all cap bones 59.3 %.
Area only decides because the tree is in pieces. The cap never gets a pivot in the head: the visible head controls move the cap
against DEF-Head_Top (FK-Head_Top alone: 17 % h motion, cap head 1.9 % h off; visible stage p85 32 % / 3.8 %). Hiding the four
head-squash controls in memory did not reconnect it (cap then hung under a gum bone; root still the cap rim). Tester's V1 (hidden
meshes skipped) did not move the root either. So: heavy disconnected cap fragment + area rule, with disconnection the real cause.
**(3) Fingers do not move: holds; area cutoff: partly.** The finger FK controls sit in hidden collections ("Layer 6"/"FK Controls");
the file was saved with only Layer 1 and Layer 4 visible (IK controls and face). No curl property; the IK/FK switches do not move
fingers. In the free/all stages the fingers move (4.5 % h p85) but their head is 3.0 % h off the wrist (torn), so no parent.
Test, Layer 6 made visible in memory: all 8 finger base joints found under the wrists (matched 18 -> 26, reviewer truth); the 8
tips still die by the lone-tip area rule (0.065 % < 0.15 %). Toes differ from the report: Toes do move (visible foot roll) and get
a measured parent (Foot, residual 0.0); they die by the area rule alone (0.106 %). Toe1..4 become helpers or detached either way.
With Layers 6+7 (finger and cap FK) shown: 25 matched, root still the cap rim.

## 4. Usability and corrections: holds
- I agree: a solver on this tree gives no sensible pose. Root is a cap-rim bone; spine, both thighs, right upper arm, right shin
  and jaw are attached "to the nearest joint" of the cap tree (15 such joints); the left upper arm hangs under the left forearm;
  limb pivots sit mid-segment; no fingers or toes; ~30 face joints in a nonsense chain (eyes under the evil-eyebrow chain).
  Ignored bones are also carried wrongly (all left fingers ride on the root cap bone).
- My count against the reviewer truth: 47 merges/deletes, 26 adds, 14 limb fixes (pivot move + re-parent per broken segment),
  re-root 1, cap re-parent 1 = **89**. "About 90" holds; ~20 with group operations.
- What a user notices first: grabbing the head or cap drags legs and arms with it (they hang off cap bones), and the hands have no fingers.

## 5. Check numbers: reproduced; tree and rig separated here
- Random poses rotate all 95 visible controls, incl. face controls, eye targets and head-squash controls. Fine for the body,
  extreme for the face. Corrected skeletons under the same 24 poses (frozen check.py):
  | skeleton | typical joint | worst joint/pose, median / max | joints >3 % | vertex worst/pose median / max |
  |---|---|---|---|---|
  | derived (frozen) | 1.61 % | 10.6 / 30.8 % | 52 of 66 | 20.7 / 55.7 % |
  | reviewer truth | 0.08 % | 4.5 / 16.3 % (face moving inside the head joint) | 20 of 44 | 4.6 / 16.7 % |
  | reviewer truth, face bones not fitted | 0.07 % | 1.2 / 5.3 % | 19 of 44 | 5.1 / 14.3 % |
- With a correct tree the left arm reaches 4.7-5.3 % (IK stretch: upper arm + forearm lengthen up to 5.1 % h; correlation of
  error with stretch 0.99) and legs 2 %. So the derived tree's 30.8 % (eyes), 19 % (cheek), 13.6 % (left upper arm) are tree errors.
- **Non-rigid flags: 51 of 66, not 50.** 21 are flagged only because the bone has B-Bone segments. Of the 26 "stretch" values most are
  between wrongly paired bodies (cap rim -> forearm 18.6 %). Measured limb B-Bone curvature (segment joints vs straight bone,
  evaluated pose): <= 0.1 % h in random poses, walk and run; kink between the two sections <= 0.5 %. **Limb non-rigidity here is
  plain stretch, not bending** (rubber-hose mode is off). The report's "CloudRig stretches and bends every limb section" is half
  wrong. Bending shows only in the head (Head_Top up to 1.8 % h under the squash controls). Note: check.py never sees B-Bone
  curvature (it uses bone matrices, also for vertices).

## Walk and run (asked): a rigid tree can carry this rig's real animation
Frozen check.py with ANI-Sprite_Walk assigned in memory (8 frames of 0-273) and a review copy `check_frames.py` (only change:
40 frames). The walk travels 1.86 m. Errors in % of height, over action frames only:
| skeleton, action | typical joint | worst joint/frame median / max | vertex worst/frame median / max |
|---|---|---|---|
| derived, walk (40 fr) | 0.56 | 14.0 / 15.9 (left arm on the cap) | 32.3 / 35.7 |
| reviewer truth, walk (40 fr) | 0.49 | 3.9 / 5.7 (feet) | 5.4 / 7.6 |
| derived, Run_Cute (40 fr) | 1.41 | 16.7 / 22.3 | 32.7 / 33.6 |
| reviewer truth (face not fitted), Run_Cute | 0.86 | 4.7 / 6.2 (feet) | 6.6 / 8.6 |
- The corrected skeleton's leg errors are leg stretch: thigh lengthens by 2.0 % h on median in the walk (max 2.9), shin 1.1-1.4;
  foot error vs stretch above it: correlation 0.97-0.99. Arms 0.3-0.6 %. No bending.
- So a rigid puppet skeleton represents the walk within ~0.5 % for a typical joint; the feet drift 4-6 % h (8-12 mm on a 20.6 cm
  character) unless joints may scale along the bone. Bendy curvature needs no modelling on this rig; per-segment stretch does.
- The derived skeleton cannot carry it: the left arm is wired through the cap rim (14-16 % every frame).

## 6. Restore: holds
Wrapper around the frozen derive compared 1351 state items before/after (pose loc/rot/scale/mode, pose-bone custom properties,
constraint mute/influence, bone hide/selection, collection visibility, object hide/select/matrix, mode, active object, action,
driver mute, frame, object/armature props, shape-key values): 0 differences; evaluated pose identical (max diff 0.0).

## 7. What the tester missed or overstated
- Cause (1) evidence comes from the "all" stage, not the visible one; upper-arm parents need the shoulder-control explanation.
- Cause (2) area numbers (22 % vs 59 % / 40.9 %); cap disconnection from the head is the root of it.
- Toes are not a "no motion" case; only the area rules drop them.
- 51 non-rigid, not 50; "bends every limb section" not measured and not true here.
- check.py with an action: random poses run after the action frames inherit animated custom properties (IK/stretch switches),
  so they are not the same poses as an action-free run (corrected skeleton, left arm worst 2.5 % vs 5.3 %). Compare random
  numbers only from action-free runs. Not a tester error, a check.py property worth knowing.
- V2 is a variant, correctly labelled as one. Nothing else presented as frozen that is not.

## 8. What this rig teaches
Sprite shows that the method's evidence is only as good as the one posing stage that does not tear the rig, and on a production
CloudRig file that stage is whatever the animator left visible when saving: here IK and face, so fingers, cap FK and FK limbs are
never moved, while the "free" and "all" stages pose stretch and mechanism bones and destroy every pivot they touch. Two production
patterns then break the parent test, not the clustering: segments split into co-moving sections (ordered by dependents, so
upside down), and visible controls with no deform bone of their own (shoulder root, head squash) that move a child's root against
its parent. Once the tree falls into pieces, "largest area" picks a heavy deformable body part (the cap, inflated by hidden
alternate meshes) as root and hangs the limbs off it by distance. The walk shows the target is fine: a correct rigid tree carries
real production animation within ~0.5 % typical and 4-6 % worst, all from leg stretch. The failure is in deriving the tree, and
the fix must come from posing what the animator can pose (show all control collections, or pose FK controls) and from ordering
sections by geometry, not from more thresholds. Per-joint stretch is the one representation gap.

## Safe to rely on
- Frozen numbers (score, check) and determinism; restore is exact.
- Fingers missing because their controls were hidden; with them shown, finger bases are found and tips die by the area rule.
- Twist-section inversion and the head-on-tail tie break (V2: 8 -> 3 wrong parents, tester truth).
- Usability "not usable", ~90 corrections. Joint tree of 43 (44 with cap) as truth.
- A correct rigid tree carries the walk and run within ~0.5 % typical, 4-6 % worst (leg stretch only).

## Do not rely on
- "Cap is 22 % and wins by area" as the whole root story; the cap is disconnected from the head and carries 59 %.
- "Cause (1) explains 7 of 8 wrong parents" (5; upper arms are a shoulder-control problem).
- "Bendy limbs" as a source of error on this rig; and the `rigid: false` flag as a measure of anything (it fires on B-Bone count).
- Toes as a "no motion" case. Random-pose check numbers taken after action frames.
