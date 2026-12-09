# Review: spider (CloudRig), frozen puppet skeleton method

Reviewer's own runs are in `review\` (r1, r2 = frozen reruns; rv_v1..v3 = tester variants rerun; bb1_* and *_bboff = B-Bone
experiments; exp\ = experiment logs; scripts\ = my scripts). Nothing outside `review\` was changed; the rig file was never saved.

## Corrected score line
| truth | derived | matched | missing | extra | wrong parent | bones on right joint | recall | precision |
|---|---|---|---|---|---|---|---|---|
| tester truth.json (frozen) | 50 | 28 | 0 | 22 | 15 | 31/56 = 55.4 % | 100 % | 56 % |
| reviewer truth_reviewer.json (frozen) | 50 | 28 | 0 | 22 | 15 | 31/54 = 57.4 % | 100 % | 56 % |
| reviewer truth, tester v3 (not frozen) | 34 | 28 | 0 | 6 | 1 | 46/54 = 85.2 % | 100 % | 82 % |

## 1. Reproduction: HOLDS
- Frozen derive, check, score rerun twice: skeleton.json, skeleton.txt, score.json byte-identical to the tester's `out\` and to each
  other; check.json differs only in `seconds`. Restore error 0.0. Deterministic.
- Tester variants v1, v2, v3 rerun: skeleton.json byte-identical to the tester's. Tester experiments exp_pivot / exp_pivot_nobb rerun:
  same numbers (hip vs rigid Body1 p85 3.06 % visible, 8.1-9.6 % all; 0.000 % with Body1 at 1 segment).
- Note on the headline "typical joint error 4.1 %": that is the median over joints of each joint's WORST pose. The statistic the
  method report calls "typical" (median over poses; median / worst joint) is **0.875 % / 7.46 %** here (dev rigs: 0.00-0.38 / 0.99-1.41).
  All % are of 0.1716 (X span); against the real height 0.0707 multiply by 2.43.

## 2. Truth table: PARTLY (blind: holds; content: one error)
- Blind: sha256 5769090f...6efd matches; truth.json 15:11:03, first derive output 15:11:12, all derived files later. The note uses only
  bone list / weight / position facts. Plausibly blind.
- Fair for full body posing: thorax root, abdomen at the thorax head, Body2 neck (own FK control and mesh), coxa (own FK-Leg_0 control),
  femur 11+12 and tibia 21+22 as one joint each (verified: the two halves differ only by twist), chelicerae ("Moustache", mesh
  GEO-spider_chelicerae), eyes, eye rings collapsed into the head per the face rule. Agreed.
- Wrong: LTC-Body_Top / LTC-Body_Bot as thorax riders. They are non-deform lattice-hook bones; their vertex groups sit on the
  **chelicerae** mesh and are stale: posing them moves 0 vertices (control: an FK chelicera control moves 3.2 mm). They deform the body
  only through a hooked Lattice the method cannot see. My truth lists both as ignored (`review\truth_reviewer.json`, sha256 1794...441e).
- Bias: the tester's truth was slightly harsh on the method (2 bones), nothing else. Bigger bias is in score.py: (a) it does not check the
  parents of extra joints (foot pieces on the chelicera / neck / root are unscored); (b) in the frozen result it matched truth "head" to
  DEF-Moustache1.L (2 shared bones beat Body3's 1 + bonus), so DEF-Body3 is listed as extra. Totals are the same either way.

## 3. The tester's explanations
1. **Coxae have no measured parent because Body1 is a 14-segment B-Bone: VERIFIED, and sharpened.** Each leg root (ROOT-P-Leg*_0, no
   parent) has an Armature constraint on DEF-Body1, so it follows the curve. Hip vs rigid Body1 frame, derive's own visible poses:
   p85 3.3 / 3.5 / 3.2 / 1.8 % (legs 1-4). Hip vs the B-Bone segment frame at the hip's own position: **0.000-0.001 %**. So the evidence
   is there, at segment level; the method only looks at bone matrices. Only one visible control causes it: FK-Body2 (neck) roll about
   its own axis, 0.35 rad -> hips move 3.3 / 3.6 / 3.3 / 1.9 %; neck yaw 0.3-0.55 %; body pitch, abdomen, root: 0.00 (Body1 ease is 0,
   the end handle's roll twists the thorax, hips sit 15-20 mm below the bone axis).
   BUT "with 1 segment the error is zero" is only the residual. Frozen derive with Body1 at 1 segment (bb1_body1): coxae 1-3 under Body1,
   coxae 4 under LTC-Body_Bot, still 22 extras, outer pieces of legs 2 and 4 hang on legs 1 and 3. Wrong parents 15 -> 5 by score.
   It is the main cause of the check error and of wrong coxa parents, not of the broken legs.
2. **Split segments, heavier half orphaned: VERIFIED, mechanism sharper.** 11/12 and 21/22 are halves in series; each head stays fixed
   in the other (residual < 0.001 %) = pure relative twist. The sibling rule lets only the heavier take the lighter as parent. The distal
   half has no other candidate, so when it is heavier it is orphaned: 22 in all 8 legs (area 0.0155 vs 0.0101), 12 in legs 2-4 (0.0048
   vs 0.0026-0.0032). In leg 1 the femur halves are painted the other way round (11 = 0.0040 > 12 = 0.0035), so 12 becomes a twist rider.
   "Ordering bug" is the wrong word: it is the mass tie-break of the sibling rule meeting twist-only pairs, before the twist rule runs.
3. **Leg1_22 under the chelicera ("nearest joint"): VERIFIED + a defect the tester missed.** The fallback attaches orphans only to the
   tree that was connected BEFORE any orphan was attached (`connected` is computed once). Leg1_21 (0 mm away) was itself in an orphan
   subtree, so the nearest allowed joint was the chelicera 46 mm away. Same reason EyeRing.L/R hang on the chelicerae.
4. **Head not collapsed, "no face notion, sizeable surface": PARTLY WRONG.** In the frozen run Eye.L/R and EyeRing.L/R have NO measured
   parent at all. ROOT-Eye.L/R are visible, parentless controls (Armature constraint on DEF-Body3), so derive translates them 1 % h;
   that moves the eye pivot off the head (p85 1.1 %, unchanged by B-Bone segment frames or 1 segment). Tester's v1 (do not translate
   such bones) gives Eye -> Body3 "measured pivot 0.000 %" and EyeRing -> Eye. The tester wrote "v1 changed nothing": the score did not
   change, the structure did. The chelicerae do find Body3 as parent (rigid child of ORG-Body3); they stay joints because they are
   real articulated chains.
5. **Body_Root kept as root: HOLDS.** Zero weight, but the zero-weight rule skips parentless bodies, and it has the biggest subtree.
6. **Abdomen under LTC-Body_Bot: mechanism PLAUSIBLE-VERIFIED (debug cands), framing wrong.** Back and Body1 share the head (mutual), so
   Body1 is excluded in the first pass; non-mutual bodies holding the pivot are Body_Root (12.2 % away), LTC-Body_Top (16.3 %),
   LTC-Body_Bot (4.0 %); nearest wins. The real fault is that LTC-Body_Bot is a candidate at all (stale vertex group, point 2).
7. **LTC-Body_Top ignored: correct by the method** (my truth agrees).

## 4. Usability and corrections: HOLDS
- No sensible full body pose. Rotating the thorax leaves all eight legs behind (no coxa hangs on the thorax: front pair on the neck,
  the rest on the zero-weight root). Every foot (outer half-shin DEF-Leg*_22) is a separate joint hung elsewhere: legs 1 on the
  chelicera, legs 2 on the neck, legs 3-4 on the root. Legs 2-4 also break in the middle of the femur. **First thing a user notices:
  grab a foot and the leg does not follow (the shin tip swings alone); turn the body and the legs stay where they were.**
- The eight legs do NOT come out alike: three patterns (leg 1 / leg 2 / legs 3-4), caused by a weight-paint mass tie-break and by
  distance in the fallback. Left and right ARE mirrored exactly, also in the face; the tester's "moustache and eye rings treated
  differently" left/right is a score.py matching artefact, not the derived tree.
- Corrections, counted on the derived tree: remove Body_Root 1, merge LTC-Body_Bot into thorax 1 (this also fixes the abdomen),
  re-parent 8 coxae, merge 6 Leg_12 and 8 Leg_22, 6 face merges = **30** (31 if the abdomen is counted separately; 24 without face).
  Tester's "about 31" holds.

## 5. Check numbers: PARTLY (rig bend vs tree now separated)
- Poses: 96 visible controls incl. both FK and IK sets (IK is on for all 8 legs), eyelids, property bones (no effect), IK targets moved
  only 1 % h. Moderate and realistic except that neck roll up to 0.35 rad twists the whole thorax.
- check.py builds skin from bone matrices only: B-Bone curvature of the mesh is invisible to it; B-Bones enter only through bone heads
  that follow a curve (the hips). Disabling all B-Bones in memory therefore isolates exactly that.

| skeleton | B-Bones | worst-pose median | median over poses: median / worst joint | vertex mean |
|---|---|---|---|---|
| frozen | on | 4.14 % | 0.875 / 7.46 % | 1.39 % |
| frozen | all off | 4.66 % | 0.80 / 7.69 % | 1.39 % |
| v3 (tree nearly right) | on | 2.08 % | 0.13 / 1.39 % | 0.52 % |
| v3 | Body1 only off (= all off) | 0.34 % | 0.11 / 1.39 % | 0.46 % |

- Frozen: the error is the tree, not bending (unchanged with B-Bones off). Right tree: ~85 % of the remaining joint error is the thorax
  twist carrying the hips (Body1 alone); leg B-Bones contribute nothing measurable here.
- Tester's guess "remaining tibia error (4.2 %) is B-Bone curve": WRONG. Unchanged with all B-Bones off; it is the four LEFT tibiae in one
  pose (pose 14), right tibiae <= 0.5 %. A rig effect (twist between the tibia halves), tree is mirrored. No single control reproduces it
  (sweep of all 96 controls); cause not pinned down. LTC-Body_Bot (6.7 % max) is the other remaining error: a wrong joint.

## 6. Rig left unchanged by derive: HOLDS
Snapshot before/after an in-process frozen `derive()`: evaluated pose matrices (max diff 0.0), loc/rot/scale/rotation mode, custom
properties of object/armature/bones/pose bones, bone and pose-bone selection/hide, bone collection visibility, constraint mute/influence,
372 driver states, action/NLA, object visibility/selection, mode, active object/bone, frame, mesh and evaluated mesh coordinates
(diff 0.0): all identical.

## 7. Missed by the tester
- Weighted non-deform bones with STALE vertex groups count as skin (LTC on the chelicerae). This created the LTC-Body_Bot joint, stole the
  abdomen, and (bb1 run) coxae 4. The method report flagged this path as untested; here it fails.
- The nearest-joint fallback cannot attach to other orphans' subtrees (defect, item 3.3).
- Parentless visible controls with an Armature constraint are translated during posing; this orphaned the eyes (item 3.4).
- v1 was reported as "changed nothing"; it fixed the eye parents.
- score.py matched the head to the left chelicera; extras' parents are unscored, so 15 wrong parents understates the tree damage.
- "Typical joint error 4.1 %" is not the method report's "typical" (0.875 %).
- Variants are clearly labelled as variants. v2's vertex mean ("not read") is 0.76 %.

## Variants: general or rig-family shortcut?
- v2 (orphan takes its mutual partner): general wording, fixes the split legs. Risk: it also changes co-pivoted siblings (palm bones),
  the case the sibling rule was built for. More principled: run the twist test on mutual pairs before the sibling rule.
- v3 (parent = Armature / Child Of target): **a shortcut, not measured evidence.** It works because CloudRig attaches leg roots and eyes
  with an Armature constraint straight onto a DEF bone. In parent-switch setups (here Parents_TIP-IK-MSTR: [root 1.0, FK-Body1 0.0];
  Rigify does the same to MCH/ORG bones) the targets are not candidates and it does nothing, or it takes the first weighted target.
  It fixes topology only: the coxa joint still carries the 3.0 % pivot residual. The general fix is measured: test the child's pivot
  in the frame of the parent's B-Bone SEGMENT at the pivot's rest position (residual 0.000-0.001 % here).
- Bendy anchor for a rigid puppet: livable. Hang each leg on the thorax joint at the hip's rest position (legs 1-4 map to segments
  13.0 / 11.4 / 8.1 / 4.1 of 14, i.e. different points of the curve). Record the thorax as non-rigid with its one coupling: neck roll
  twists the thorax and moves the hips up to 3.6 % (front legs most, leg 4 about half). The solver should keep neck roll still or
  treat it as coupled; the fit back to the rig will otherwise move the hips.

## 8. What this rig teaches
The method measures bodies with bone matrices, but this rig (and its mesh) moves at B-Bone segment level: every limb and the eyes hang
on a bendy deform bone through an Armature constraint, the standard Blender way to follow a curve, so the rigid pivot test fails although
the segment frame holds the pivot exactly. Second, a limb segment split into deform bones in series gives twist-only "mutual" pairs; the
sibling rule (made for co-pivoted palm bones) then orphans whichever half is heavier, so eight legs built identically come out in three
patterns because of how one femur was weight-painted. Third, the fallbacks turn a small split into an absurd tree (feet on the
chelicerae) because orphans may not attach to other orphans. Fourth, a non-deform bone with a stale vertex group is taken as skin.
None of the dev rigs had bendy anchors, twist-split segments or stale groups; a fix should measure at segment level and test twist
before the sibling rule, not read constraint targets.

## Safe to rely on
- Frozen numbers reproduce exactly and deterministically; derive leaves the rig untouched.
- Coxae orphaned by the 14-segment Body1 (Armature constraint follows the curve); segment-level frames recover the pivot exactly.
- Split-segment orphans (12 in legs 2-4, 22 in all legs) via the sibling rule's mass tie-break; leg 1 differs because of weights.
- No sensible solve from the frozen tree; about 30 hand corrections; legs mirrored L/R but three different leg patterns.
- v2/v3 numbers as reported (v3: 34 joints, 6 extra, 1 wrong parent, median 2.08 %, vertex mean 0.52 %).

## Do not rely on
- "Typical joint error 4.1 %" as comparable to the dev rigs (use 0.875 % / 7.46 %).
- "Face not collapsed because of no face notion" (eyes are orphaned by translating their root control) and "v1 changed nothing".
- "Left and right differ in the face" (score artefact).
- "Remaining tibia error is B-Bone curvature" (it is not; left side, one pose).
- "With 1 segment the error is zero" read as "the frozen method then works" (it still gives 22 extras and misplaced pieces).
- LTC-Body_Top/Bot as body helpers, and v3 as a general method.
