# Review: the tailed biped

Reviewer reruns and experiments are in `per_rig\tailed_biped\review\` (scripts in `scripts\`, outputs in the folders named below).
The rig file was never saved; all changes in experiments were in memory only. "% h" = % of the script's height (3.04,
set by the tail); body height is 2.08 (manifest), so multiply by 1.46 for % of body height.

## 1. Reproduction: holds
- Frozen derive, check, score rerun twice (`run1`, `run2`). skeleton.json, check.json (minus seconds) and score.json are
  byte-identical to the tester's `out\` and to each other. Deterministic. Derive 246 evaluations, 15 s (rough), restore 0.0.
- The tester's variants A, B, A+B also reproduce exactly (`A`, `B`, `A+B`: 83/59/0/24, 48/35/24/13, 73/59/0/14).

## 2. Truth table: partly
- Blind: plausible. sha256 `d308fc22...e7b1` matches. truth.json (15:11:03) and the script that generated it predate the
  first derive output (15:11:24; derive takes ~15 s). It was generated from a bone/weight list, by name patterns.
- Fair joint tree: mostly. Pelvis root with buttocks as riders, spine, neck, head, clavicles, two-piece limbs as one
  segment, 8 tail joints, 5x3 fingers, hand on the unweighted wrist bone: all fair calls.
- I disagree on the ears. Each ear is 25 cm long, has three deform bones driven by visible FK controls, and its base piece
  carries 3-5 % of all vertices. By the brief's rule (tails, wings, extra legs are chains) they are posable appendages, not
  face. `truth_reviewer.json`: ears as earA > earB, earA > earC per side (65 joints). Jaw stays in the head (dev convention).
- Bias of the tester's truth: it made the score look worse on extras and better on parents. Ears in the head turn 6
  correct ear joints into "extra" and hide 2 real parent errors (the ears hang on brow mechanism bodies, see 3).
  33 tiny face bones sit in the truth head; derive drops them but attaches them to the head, and score.py counts every
  dropped bone as wrong. Counting a dropped bone by the joint it is attached to, bones on the right joint are 84/122 = 68.9 %,
  not 36.1 %.
- Score glitch: truth "head" is matched to the jaw joint (3 shared bones), not "the brow body" as the report says.

| truth | joints | derived | matched | missing | extra | wrong parent (score.py) | bones right | recall |
|---|---|---|---|---|---|---|---|---|
| tester's | 59 | 56 | 36 | 23 | 20 | 0 | 36.1 % | 61.0 % |
| reviewer's | 65 | 56 | 42 | 23 | 14 | 2 (both ears) | 41.0 % | 64.6 % |

Own parent measure (`scripts\tree_measure.py`): for each truth joint, take the derived joint holding its main bone and look
at the first derived joint above it that belongs to another truth joint. Result under the tester's truth: 0 wrong
ancestors, 27 clean, 8 hang on an extra piece of the right parent (left hand on the second forearm half; 4 fingers on a
second or third palm; both thighs and the tail on buttock bones), 23 not joints. Under my truth: 0 wrong ancestors,
10 on extra pieces (the two ears through 2-3 brow mechanism joints; the right ear through the LEFT brow chain).
So the tester is right that "0 wrong parents" hides broken structure, but it is inserted joints, not wrong ancestors.

## 3. The explanations of misses
- Finger segments dropped by the lone-tip rule: **verified**. Segments carry 0.008-0.027 % of the surface, rule cutoff 0.15 %.
  Not a stand-in artefact: fingers are modelled (17-54 vertices per segment, spanning each bone's length, radius ~1.5 cm).
- "The .001 survive because they are 0.04 % / leaf-order effect": **wrong**. A .001 is not heavier than its .002 (0.011 vs
  0.012 %). It survives because its parent body has another small child (the rule's sibling test); .002+.003 below it have
  no sibling, so they go. FingerE and right FingerC .001 go because each is the only child of its palm body.
- Left/right differences: **cause wrong in the report**. It is a tolerance knife-edge, read from debug.json: palm-to-palm
  residual 0.196 % h on the right vs 0.203 % h on the left against the 0.2 % tolerance. On the right the three palms then
  point at each other in a cycle; cycle breaking leaves the right hand "attached to nearest joint (no measured parent)",
  the second forearm half becomes a leaf and is dropped as a lone tip, and Palm.002.R keeps one child, so FingerC goes.
  On the left the palm root falls back to the rig parent chain and keeps the forearm half as a joint.
- Buttock ties: **verified**, with one correction. Thighs take the buttock because it is nearest (1.7 vs 3.5 % h). The tail
  root is exactly equidistant to both buttocks (0.09121 m each); the right one wins on floating-point noise in the residual.
  Why the buttocks are bodies at all: they are hidden and unconstrained, so only the "free" and "all" stages move them,
  while the pivot test accepts a zero residual from any one stage (the "visible" stage, where they ride the pelvis).
- Face: ties with brow mechanism bones **verified** (several zero-residual candidates; nearest wins).
- "No weighted wrist bone, palms nest" (tester: partly a guess): **partly right**, tested. With the wrist bone made a
  candidate in memory (`exp_hand`), both hands become symmetric (same forearm, hand and palm structure on both sides), the
  hand joint exists with a measured pivot and right FingerC comes back. But the palms still nest two deep (each palm head is fixed in a neighbour's
  frame, nearest wins). Root cause: no candidate's head sits on the wrist pivot, so no palm passes the strict pivot test
  against the forearm (residual 0.33-0.5 % h).
- "Head NOT RIGID, STRETCH_TO, stretch 14 %": **wrong cause**. The head never changes length (1.000 in all check poses). The
  14 % is the jaw pivot drifting 0.7 % h in the head frame; derive's stretch measure reads children's pivots.

## 4. Usability and corrections: partly
- A solver would pose trunk, neck, head, arms, legs and the tail sensibly. The tail bends up to 58 degrees at its root (tip moves up to
  one full height) in the check with 0.00 error, a real result.
- What a user notices first: the hands. Each finger has one grabbable joint (the base), the little finger and right middle
  finger none, and the dropped tips do not follow: they stray up to 1.34 % h (4 cm, a whole segment) in the check poses.
  Next: about a dozen grab points on the face and ears, with the right ear carried by the left brow.
- Buttock joints: harmless in the check (they never move there), but if the solver or user rotates one, a leg and the whole
  2.5 m tail swing about a point beside the hip.
- Correction count: under the tester's own truth it is **43 (20 without fingers)**, not 37/14: they left out the jaw merge
  and the 6 ear merges their truth requires. Under my truth 37 (14): 23 finger joints, 5 head merges (jaw, upper lip, three
  brow bodies; the ears then sit on the head), 6 palm merges, 1 forearm half, 2 buttocks.

## 5. Check numbers: holds, with the split the tester did not prove
- Numbers reproduce: median joint error 0.035 % h (0.05 % of body height), worst 5.41 % h (7.9 % of body), 9 joints over 1 %,
  2 over 3 %, vertex mean 0.12 %, worst-vertex median 1.06 %, worst 6.9 %.
- Legs = rig stretch, verified (`scripts\check_poses.py` on a pose dump): thigh and shin lengths vary up to x1.17; the foot
  error follows the leg stretch with correlation 1.00 on both sides. The tree there is right.
- Partly a scale artefact: check moves IK targets by 2 % of the tail-inflated height (6 cm), 1.46x more than for the body.
- Tree, not stretch: right brow body (1.05 %), palms (0.3-0.4 % pivot error, no wrist pivot), ears (ear stretch bones too).
- The check cannot see the buttock problem: in its visible-control poses the buttock never rotates against the pelvis (0.0 deg).

## 6. Rig left as it was: holds
In-process run of the frozen derive (`exp_state`, same skeleton.json) with a full before/after snapshot: evaluated pose and
all evaluated meshes (incl. shape keys) differ by 0; pose channels, rotation modes, locks, bone custom properties,
selection and hide flags, constraints (mute, influence, targets), 90 drivers, object visibility and selection, mode, active
object and bone, frame, bone collections, modifiers: identical. The rig has no action, so the action restore path was not exercised.

## 7. Missed by the tester
- The tail carries 81 % of the surface; 74 % is 268 separate 15-vertex strips layered about 5-6 deep. Every area threshold (tip 0.15 %,
  helper 0.6 %, twist 3 %, "controls no vertex" 0.01 %) is 4-5x stricter for the body. Yet deleting the strips in memory
  (`exp_nocards`) brings back only one finger joint: the cutoff fails on real fingers even without the tail.
- The report blames the tail's height for the finger loss; the tip cutoff is a surface share, not a height share. Body-scaled
  height tolerances (`exp_height`) make it slightly worse (35 matched, 22 extra). The tail's height only rescales the % numbers
  and the check's IK target moves.
- Variant B alone also loses a joint (left FingerD.001: 35 matched, not 36).
- "Controls no vertex" is printed for lip, cheek and brow bones that do carry weight (under 0.01 % each). The label is wrong.
- Minor: an active Mask modifier hides 524 torso vertices that derive still counts; 15 driven shape keys are not seen.

## Variants: are they general? (dev rigs, scored with dev truths, `dev_<rig>_<variant>`)
| rig | frozen | A (tip cutoff 0.005 %) | B (heaviest near candidate) | A+B |
|---|---|---|---|---|
| sky | 31 m / 19 x / 4 wp | same | 31 / 21 / 4: shin caps become joints, feet hang on them | as B |
| Jack | 40 / 8 / 2 | 46 / 8 / 2: 6 finger tips back | 40 / 8 / 2, but left thigh now hangs on the RIGHT pelvis bone, palms nest deeper | as A, plus B's damage |
| bird | 23 / 7 / 4 | 27 / 8 / 4: toe tips, right shin back, +1 feather | 23 / 9 / 4: net 2 more feather joints | 27 / 9 / 4 |
(m = matched, x = extra, wp = score.py wrong parent.) A helps on all four rigs at small cost. But 0.005 % is below the
0.01 % zero-mass rule, so A all but switches the lone-tip rule off. B fixes this rig's ties and harms all three dev rigs:
it is not general. Its 4 %-of-height window is also 4x a finger segment's length.

## Safe to rely on
- The frozen numbers on this rig (score, check), determinism, and exact restore of the rig state.
- Trunk, arms, legs, tail chain found with correct ancestors; the 8 tail joints correct and rigid.
- Leg errors in the check are rig stretch (IK legs), not a wrong tree.
- Finger segments are lost to the lone-tip size rule on a real, modelled hand.
- Parent ties with zero-residual volume/mechanism bones (buttocks, brow mechanism) put joints on wrong pieces.

## Do not rely on
- "0 wrong parents" (8-10 joints hang on inserted pieces; 2 wrong parents for the ears under a chain truth).
- The tester's correction count 37/14 as stated (43/20 under their own truth).
- The leaf-order explanation of left/right differences, and "tail under the right buttock because it is nearer".
- The head's NOT RIGID flag as head stretch; the claim that the tail's height causes the finger loss.
- 36.1 % bones on the right joint as a method measure (scoring artefact; 68.9 % by attachment).
- Variant B as a general fix; A's numbers as "a lower cutoff" (it is close to the rule switched off).

## What this rig teaches
A real production mesh breaks the method's idea of "mass": surface area is dominated by geometry that is not body (here
layered tail strips, 81 %), so every area threshold silently shifts, and a long tail sets the height scale for every
distance tolerance. Even so, the decisive failures are not scale: real fingers are simply below a fixed lone-tip cutoff,
and the parent choice is fragile in two ways the dev rigs did not expose so clearly: exact ties (zero residual to several
bodies that ride together in one stage, broken by nearest distance or float noise) and knife-edges (a 0.007 % h difference
around the 0.2 % tolerance flips a whole hand's structure between left and right). The check cannot catch either, because
it only poses visible controls, and the passive pieces that cause the ties never move there.
