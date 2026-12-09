# REVIEW: rigify_human (independent check of RIG_REPORT.md)

Rig: generated Rigify human with face and fingers, armature `rig`, 706 bones, 160 deform, stand-in mesh of 85 cones
(only DEF bones longer than 0.04 got a cone, per manifest), 1360 vertices, height 1.98.
All my runs: frozen scripts unchanged (sha256 match FREEZE.txt), `-b --factory-startup`, own `review\res`, timeouts.
Scripts: `review\scripts\exp.py` (loads frozen derive.py as a module, runs check.py with runpy), `run.sh`, `facerule.py`.

## 1. Reproduction: HOLDS
- Two reruns: skeleton.json byte-identical to each other and to the tester's `out\skeleton.json`. check.txt identical except seconds.
- Score identical: truth 52, derived 96, matched 30, missing 22, extra 66, wrong parent 2, bones right 36/160 = 22.5 %, recall 57.7 %.
- Cost (rough, machine loaded): derive 246 evaluations, 15.8 s; check 52 evaluations, 0.9 s. Restore error 0.0.
- Not stable across seeds (variant, module `P['seed']` changed, nothing else): seed 1 = 99 joints, 3 wrong parents;
  seed 2 = 93 joints; seed 3 = 97 joints. Face joints vary 46 to 52. Matched 30 in all. The tester ran one seed only.

## 2. Truth table: HOLDS (fair, blind)
- sha256 566297de...5155 as reported. truth.json 15:10:53, written by `scripts\make_truth.py` from bone names only
  (reads `out\bones.json` from the tester's inspect run); first derive output 15:11:12. No earlier derive output exists. Plausibly blind.
- Follows the stated calls: pelvis, breast, twist, palm bones ride; all 87 face deform bones in the head; 3 segments per
  digit; one toe. All 160 deform bones assigned. I agree with it and did not write a `truth_reviewer.json`.
  Only real doubt is the tester's own: DEF-spine.005 as a second neck joint (worth 1 extra either way).
- Bias: strict. Folding face, palms, breasts and twist pieces creates 66 extras; keeping the 22 outer finger segments
  that the method drops by design lowers recall. Both follow the conventions, so the bias is against the method but fair.
- Scorer quirk the tester misread: the truth "head" is matched to the DEF-forehead.R.002 joint (3 shared bones beat
  the 1.5 of DEF-spine.006), so DEF-spine.006 is counted as an extra, not matched. Counts are unaffected.

## 3. The tester's explanations
| claim | verdict | evidence |
|---|---|---|
| 22 missing finger joints "mostly the stand-in mesh" | WRONG | Realistic stand-in (below): 20 still missing. Distal two segments of a finger carry 0.08-0.15 % of the surface, under the 0.15 % lone-chain cutoff. Only the pinky base comes back. |
| Pelvis: three co-pivoted bodies, ordering "guess" | VERIFIED, cause found | Printed the ordering keys: rig-parent 0 for all, dependents pelvis 2 / spine 1, so a glute bone always beats DEF-spine; between the glutes, mass decides: L 4.31 % vs R 3.85 % (auto weights are not symmetric). |
| 52/49 face joints, no rule folds them | VERIFIED, one detail wrong | 43 face joints hang on DEF-spine.006, but the jaw group (jaw, chin, chin.001, 3 lower lips = 6) hangs on the neck DEF-spine.005 by the "nearest joint" fallback. |
| 8 palm joints | VERIFIED | |
| 4 leg twist extras: mass over 3 % | VERIFIED; "real mesh ~3-4 %" PARTLY | Stand-in: thigh .001 5.3 % (still extra), shin .001 2.7 % (folded). |
| Breasts: separate bodies | VERIFIED, but missed the parent | Breasts have no measured parent and are attached to DEF-spine.002, not the chest DEF-spine.003. |
| Arm error is stretch, "inference from tree agreement" | NOW VERIFIED | See 5. |

Why the pelvis and palm.01 become separate bodies at all: in the animator stage ("visible") pelvis.L and pelvis.R move as one
(relative rotation 0.0 deg, 85th pct) and palm.01 is rigid with the hand (0.0 deg). They split only because the "free" and "all"
stages rotate the unconstrained DEF bones directly (52-58 deg). The method requires rigidity in every stage.

## Stand-in test (point a)
In memory only (never saved): removed the cone binding, built a tube per deform bone, all 160 bones weighted, 12 sides x 6 rings,
blended skin at the head end, 11520 vertices. Surface: face 3 %, hands 5.3 %, body 91.7 % (anatomically plausible; per-finger distal
pair 0.08-0.15 %). Frozen derive + check + score:
| run | derived | matched | missing | extra | wrong parent | bones right |
|---|---|---|---|---|---|---|
| frozen, cone mesh | 96 | 30 | 22 | 66 | 2 | 22.5 % |
| frozen, better stand-in | 97 | 32 | 20 | 65 | 2 | 25.0 % |
- Fingers: 20 of 22 still missing (lone-chain cutoff, see 3). Face: 50 joints (more face bones now carry weight). Pelvis: pelvis.R root
  (masses equal), legs still under glute bones. Shin twist folds, thigh twist does not. Check: typical 0.11 %, worst 9.7 % (hands, stretch).
- So the mesh explains little of the result. What it does change: which glute wins, and kinds (head labelled "digit", neck "wing").

## 4. Usability and correction count: PARTLY
What a user would notice first: turning the head leaves the jaw, chin and lower lip behind (jaw group is on the neck), and a cloud
of ~49 face joints. Next: bending the torso drags the right leg along but not the left (spine and right thigh both hang on
pelvis.R, left thigh on the root pelvis.L); flipping a mesh's weights flips which leg. Breasts stay with the lower spine when the
chest bends. No finger bends (base joints only). Arms, legs, spine, feet otherwise sensible.
Tester: "arms correctly parented, good". Partly: both shoulders have no measured parent; they reach the chest only by the nearest-joint
fallback. With seed 1 the left shoulder hangs under the right shoulder (loose pivot 0.75 %).
Corrections to reach the truth tree (frozen result):
- merge pelvis.L, pelvis.R into hips (2; also fixes root and legs), merge spine.005 into neck (1, missed by the tester),
  breasts into the chest, not their current parent (2), palms (8), leg twists (4) = 17
- face: 2 bulk "merge subtree into head" (head subtree plus the jaw subtree on the neck; tester said 1), or 49 one by one
- fingers: 22 added joints. The tester excluded them as a mesh effect; they are not (stand-in test), so they count.
- Total: 19 with bulk face and no fingers; 41 with fingers; 88 one by one. Tester: 17 / 65.

## 5. Check numbers: PARTLY (now separated)
Posing visible bones (frozen check, same skeleton). Rigify limb properties changed in memory only:
| setting | typical joint (median of medians) | worst joint | poses with a joint > 3 % | hands worst |
|---|---|---|---|---|
| as shipped (IK, stretch on) | 0.089 % | 9.93 % | 9 of 24 | 9.5 % |
| IK stretch off | 0.089 % | 4.48 % (breast.R) | 2 | 1.05 % |
| FK | 0.019 % | 4.48 % (breast.R) | 2 | 0.27 % |
| FK, tweak collections hidden | 0.011 % | 3.84 % (chin) | 1 | 0.07 % |
| stretch off + 3 re-parents (breasts to chest, jaw to head) | 0.087 % | 2.57 % (chin) | 0 | 1.05 % |
- In the check poses the shoulder-to-wrist distance reaches 1.36x rest (right) and 1.27x (left); 11 and 6 of 24 poses stretch
  over 5 %. The IK hand stays behind while the torso turns. These are not poses an animator would keep. Legs stretch at most 7 %.
- So about 8.5 of the 9.9 % is IK stretch, not the tree. Verified, and derive under FK gives the identical tree (arm stretch 0 %).
- The tester's "where the tree is wrong the error is small (1-3 %)" is wrong: with stretch removed, the worst errors of the whole
  check are the tree errors (breast 4.5 % from the wrong parent, chin 3.5 % from the jaw on the neck).
- Truth tree as a skeleton (all face bones riding on the head): stretch off, worst 2.9 % at the head (face riders), 0 poses > 3 %.
  Folding the face costs about 3 % of height at the jaw and lips; acceptable for body posing.

## 6. Rig left as it was: HOLDS, one small exception
Snapshot before and after frozen derive (pose channels, rotation modes, custom properties on bones/object/armature, constraint
mute/influence/enabled, drivers, bone select/hide, bone collections, mode, active object, frame, evaluated pose matrices, evaluated
mesh): identical (matrix diff 0.0), also from a posed start with IK_FK = 0.3. Exception: the bound mesh object is deselected
afterwards (hiding it and updating the view layer drops its selection; confirmed in isolation). check.py does the same.

## 7. Missed by the tester
1. Shoulders, breasts and the jaw have no measured parent at all ("attached to nearest joint"). Breasts land on spine.002, the jaw group on
   the neck. Not counted as wrong parents only because those joints are extras in the score. They cause the largest non-stretch errors.
2. Finger loss is the lone-chain threshold, not the mesh.
3. The pelvis order is decided by left/right asymmetric automatic weights (mirroring the weights swaps the root to pelvis.R).
4. Seed sensitivity (93 to 99 joints, a third wrong parent with seed 1).
5. Object selection side effect.
6. The tester's variants v1-v3 are clearly labelled as variants; no variant is presented as a frozen result. That holds.

## 8. What this rig teaches
Rigify's deform layer is a flat set of DEF bones copied from ORG, MCH and tweak bones, so for many bones neither the rig's
parent chain (it never reaches another deform bone) nor the pivot test (the bendy DEF spine is not the chest frame the shoulder,
breast and jaw really follow) finds a parent; the nearest-joint fallback then decides, and it is wrong for the breasts and the
jaw. The extra posing stages that rotate unconstrained DEF bones directly create bodies no animator can separate (glutes, first
palm), and ties among co-pivoted bodies are then broken by surface mass, i.e. by the mesh, not by the rig. Surface share
thresholds sit at real anatomical sizes (a finger's distal pair 0.1-0.15 % against a 0.15 % cutoff; a thigh's lower half 5 % against
a 3 % twist limit), so they decide anatomy rather than filter noise. Large IK stretch dominates the check unless the limbs are put in FK.

## Point d: folding the face without names (offline test on derived trees, `scripts\facerule.py`)
- Containment works on this rig: of all joints with 5 or more descendants, only DEF-spine.006 has every descendant bone inside its
  own span box (the helper rule's box: along -0.25..1.1 lengths, sideways under 0.75 lengths): 100 % on both meshes. Hands 33-38 %,
  everything else 0-10 %. The jaw subtree lies 100 % inside the head box and 0 % inside the neck box.
- Rule that would fold all ~49 face joints: (1) a subtree whose bones all lie in the parent's box is carried by the parent, no mass
  limit; (2) a body with no measured parent attaches to the body whose box contains it before falling back to the nearest joint.
- Mass and count criteria do not work: face subtree is 10.1 % of the surface on the cone mesh, 2.7 % on the stand-in; hands also have
  many small joints under one parent.
- Not tested: other rigs, a short or forward-pointing head bone, a jaw the user wants as a joint. One rig, one offline calculation.

## Corrected score line
Under the tester's truth (I keep it): matched 30, missing 22, extra 66, wrong parent 2, bones right 22.5 %, recall 57.7 % (unchanged;
reproduced). Real tree errors not in the "wrong parent" count: breasts x2, jaw group x1 (3 more). With a better stand-in mesh: 32 / 20 / 65 / 2 / 25.0 %.

## Safe to rely on
- The numbers reproduce exactly; the frozen run is deterministic for a fixed seed.
- Spine, arm and leg chains (shoulder, upper arm, forearm, hand, thigh, shin, foot, toe) are found; arm and hand check errors are IK stretch.
- Arm and forearm twist pieces fold; derive leaves the rig's pose, properties, constraints and drivers untouched.
- Face over-segmentation (about 49 joints) and the palm joints are real method behaviour, not mesh artefacts.

## Do not rely on
- "Finger loss is a stand-in mesh effect" and "17 hand corrections" (19 without fingers, 41 with).
- "Arms correctly parented" as measured evidence (shoulders attach by fallback); breast and jaw parents.
- Which glute bone is the root, the exact joint count (seed dependent), kind labels.
- "Where the tree is wrong the error is small" and the 9.9 % worst error as a measure of the tree.
