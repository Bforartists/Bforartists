# REVIEW: snail (CloudRig snail, RIG-snail)

Reviewer reruns and experiments are in `review\` (scripts in `review\scripts\`, logs next to them). Rig file untouched
(sha256 equal before and after all runs). The frozen scripts were not edited. Variants are labelled as such.

**Read every % below against h = 0.138**, which is what derive/check use. That is the Z extent *including four hidden
meshes* (a belt, a bundle and a ribbon on top of the shell, plus a shrinkwrap helper). The visible snail is 0.124 long and
0.094 tall. So the tolerances were about 46 % looser than intended, and in % of the real height every error is 1.46 times bigger.

## 1. Reproduction: holds
- Ran frozen derive twice and once with `--debug`. All three `skeleton.json` files are byte-identical in content to the tester's,
  and `skeleton.txt` is identical. Check reran twice, once with `PSK_DUMP`. Both are identical to the tester's `check.json` (apart from seconds).
  `score.json` is identical too. Derive: 246 evaluations, 3.7 s (rough, machine loaded), restore error 0.0.
- Starting derive from a posed rig in Pose mode gives the same skeleton. The method does not depend on the start pose.

## 2. Truth table: partly holds (fair, slightly generous)
- Blind on the evidence: the sha256 matches. truth.json was written 15:10:40 and derive started 15:10:44 (log creation time).
  No snail derive output exists anywhere under `the work folder` before that. Odd but harmless: `mk_truth.py` is 4 s newer
  than the truth.json it writes, and the whole session (inspect to report) took 77 s. The truth's "tongue parent Head1 vs
  Body2" doubt matches what derive later did, but you can read it off the rest positions (both bones start at the same point).
- The tree follows the rig. Body1, Tail1 and Shell really are siblings in the rig: all three hang off the non-deform `root` bone.
  The shell's parent switch is set to `root`, so in any deform-only tree the root is a choice. ORG-Tongue1 is a child of
  ORG-Head1, so Tongue1 under Head1 is right. The lips and mouth are bound to DEF-Head1, so riding on Head1 is right.
- Where I disagree: (a) **eyes as joints** breaks the stated rule ("face collapsed into the head"; the dev truths put the eyes on
  the head). (b) The tester put the **eyelids on the eye**, but the rig hangs them on Tentacle2 (MSTR-UpperEyelid's parent is ORG-Tentacle2), not on the eye.
  (c) The **14 pads** are deforming sole helpers that the rig binds (Armature constraint) to Tail2, Tail1, Body1 or Body2.
  They should ride on that segment, not be ignored. My version is `review\truth_reviewer.json`: 14 joints.
- Bias: the tester's truth flatters the method a little. Precision is 40 % against my 35 %, bones on the right joint 37.2 % against 31.6 %.
- Are eyelids and the mouth "real articulations"? In the rig they are bendy strips that shape the lid and lip contour
  (stretch-to, b-bone handles), not posing joints. Collapsing them follows the rules. Sensitivity check
  (`truth_face_sensitivity.json`: eyelids and mouth as 25 extra joints): matched 31, **missing 10** (cut lid chains, Mouth_Lower2),
  extra 9, **wrong parents 9** (lips and mouth hang on the shell). The tester's guess ("matched 31, extras 9") left out the 10 missing joints and 5 extra wrong parents.
- One measured caveat on (a): the eyes aim at a target. An eye riding on its stalk leaves 1.9-2.2 % mean, 4-6 % worst surface error
  on the eyeball in body poses. The rule may need an exception for aimed eyes. I kept the rule, for comparability with the dev rigs.

## 3. Explanations of the misses
| Tester claim | Verdict | Evidence |
|---|---|---|
| Shell became root on subtree mass, no pivot | **holds, but misses the cause** | Shell mass 0.563 vs Tail1 tree 0.387 (instrumented copy, logic unchanged, identical output). 35 % of all surface is the hidden props, 100 % weighted to DEF-Shell. Visible meshes only: Shell 0.36, everything else 0.64. Variant v1 (hidden props unbound in memory, frozen code): Tail1 is root and Shell hangs under Body1. |
| Tail1 got no parent, attached to the nearest joint (Shell) | **partly wrong** | The attach step only searches `connected = live_subtree(root)`. That set is computed once and never grows (derive.py l.814-829). With Shell as root it holds only the Shell, so *every* unparented piece (Tail1 tree, 9 pads, 7 mouth joints) lands on the Shell whatever the distance. This is a code defect, not "nearest". |
| Co-pivot rule put Body1 under Tail1 (untested) | **verified** | Mutual pivot residual 0.000. Rig-ancestor 0/0, dependents 1/1, then mass: Tail1 0.047 > Body1 0.038. |
| Pads: helper and lone-tip rules missed them (0.1 % each) | **wrong mechanism** | Those rules only run on bodies that have a parent. The pads had none, so the detached-root step decided: mass >= 0.15 % makes a joint (9), below that "detached tiny" (Leg1.L). Leg0, Leg1.R and Leg_Back got a pivot on Tail2 (0.00-0.72 %) and became helpers. Leg1.L (0.78 %) just missed the 0.75 % tolerance. That is why left and right differ. |
| Pads move on their own via shrinkwrap/sole logic (guess) | **wrong** | Each pad is bound by an Armature constraint to a *bendy* body bone and follows its curve. Pivot residual in its target's frame: 0.2-5.5 %. With the target's b-bone segments set to 1 (in memory): **0.00 %** for all 14. Muting the Action constraint changes nothing (its driver reads ACT-Slide_Legs scale X, which is never posed). Shrinkwrap is a mesh modifier and cannot move bones. |
| Eyelids pivot about the eyeball centre | **wrong detail** | The lid chains start at the inner eye corner (x = +-0.0008), 9 mm from the eye centre. Their measured parent is Tentacle2, as in the rig. "Siblings of the eye" holds. The lone-tip rule cutting Upper4 and Lower2-4 holds. |
| Mouth: stretch bones driven by controls, not rigid on Head1 (guess) | **plausible, incomplete** | Same cause as the pads: MSTR-P-Lips is bound to DEF-Head1's b-bone shape. Lips residual on Head1 is 2.14 %, and 0.00 % with 1 segment. They hang on the Shell because of the `connected` defect. |
| Tongue1 under Body2 by loose pivot 0.66 % | **holds** | Truth (Head1) is right per the rig. The two pivots are 2 mm apart, so the practical effect is nil. |

## 4. Usability and hand corrections: partly holds
- The main line is right: Tail2-Tail1-Body1-Body2-Head1-Head2, tentacles, eyes and tongue. With the base fixed (Body1 root, rig parents),
  frozen check gives the body chain **0.00 %** error in its poses, and 0.00 % median / 2.2 % worst in my 12 body-only poses.
- "Upside down at the base" is overstated. Shell root and body root are both approximations of a rig whose root is a non-deform bone
  with two pivots 1.3 cm apart. Measured on body-only poses: Shell root (correct attachments) leaves the tail and body joints at
  3.6-3.8 % and the pads at up to 5.7 %. Body1 root moves the error onto the shell (joint 2.2 %, shell surface 3.4 % worst).
  Body1 root is the better choice, but the gap is a few %, not a disaster.
- **What a user notices first**: bend the body and the lips, the mouth and 9 sole pads stay with the shell. The face floats away
  by up to 25 % of h (36 % of the real height), and the sole pads stick out under the shell. This is the `connected` defect plus the hidden-prop root.
- The count of 28 (4 re-parents + 24 merge/delete) is right under the tester's truth. Under mine it is **30** (4 + 26: the eyes also merge).
  "13 if face joints count" is **wrong**: with eyelids and mouth as joints you need 9 re-parents, 10 added joints and 9 deletions, so 28 again.

## 5. Check numbers: partly holds; the stretch/tree split was not done and is now done
- Check poses: 85 visible controls, 40 % of them per pose, +-0.1 to 0.35 rad on all three axes (body twist included), root moved by 2 % h.
  The posed set includes **5 lattice handles**, the eye target, and the eyelid and mouth controls. It **never stretches anything**,
  although squash and stretch is this rig's main purpose. So it over-tests the face and under-tests the soft body.
- Check's target is a linear blend of the bones' own matrices, so b-bone curves, lattices, shrinkwrap and corrective smooth are
  invisible to it. On the visible meshes, the floors no skeleton can beat: b-bone curves 0.07 % mean / 1.15 % per-pose worst
  (median) / 4.2 % max. Lattice and other modifiers in the check poses: 1.16 / 2.2 / 8.2 %. Body-only poses: 0 (lattice handles not touched).
- Tree against rig, same frozen check poses (vertex columns on the visible meshes):

| skeleton | joint err: median worst-pose / max | joints > 3 % | vertex mean / per-pose worst / max |
|---|---|---|---|
| derived (frozen) | 2.61 / 24.9 % | 20 | 0.57 / 9.0 / 26.0 % |
| same 40 joints, parents as the rig binds them, Body1 root | 1.10 / 4.1 % | 3 | 0.24 / 4.5 / 12.1 % |
| same, Shell root | 1.98 / 7.3 % | 11 | 0.23 / 4.7 / 13.0 % |
| reviewer 14-joint tree (riders attached) | 0.00 / 3.7 % (shell) | 1 | 0.67 / 2.4 / 7.7 % |

  So in the tester's check, **nearly all of the large error is the tree**: the 24 % mouth, 7-18 % pads and 3-4 % body chain are
  attachment and root errors. What remains (pads up to 4 %, mouth 2.5 %, shell 3.7 %) is rig structure: pieces bound to b-bone curves,
  and the shell's separate pivot.
- Stretch that no rigid tree can carry, measured with 8 poses that stretch or squash one FK control to 1.2 or 0.85: even the
  corrected 14-joint tree leaves 2.2 % mean, 6.2 % per-pose worst and 9.3 % max surface error (derived: 2.3 / 14.6 / 20.7 %). That is
  the real soft-body limit, and the frozen check never exercises it.
- Wrong in the report: "Tail1 stretch 52 %" is an artefact. Tail1's child Body1 has the *same* pivot point, so the ratio std/mean divides by ~0.
  "Shell stretch 9.9 %" is the mouth and pads hanging on it (a tree symptom). "28 of 40 NOT RIGID" mostly means "28 are b-bones":
  the flag is false for any bone with more than one b-bone segment, and only 7 joints show stretch >= 2 %.
- "Mean vertex 0.5 %, main surface carried": against the real final surface the derived skeleton scores 1.58 % mean in the check poses
  and 0.88 % mean / 19 % worst in plain body poses (on the body mesh: 1.7 % mean).

## 6. Rig left as it was: holds
In one process: put the rig in Pose mode with 3 selected bones and 2 posed controls, take a snapshot, run frozen `derive()`, take a
snapshot again. Compared 976 items: transforms in all rotation modes, custom properties, constraint mute and influence, driver mute and
validity, bone hide and selection, bone collection visibility, object hide, select and modifier flags, shape keys, active object, mode,
frame, action and NLA, evaluated pose and evaluated mesh vertices. **0 differences.**

## 7. What the tester missed
1. Hidden prop meshes (35 % of the surface) set both the root and the height. Visible-only variant v1: max joint error 24.9 -> 4.1 %,
   worst vertex 26 -> 8.1 %, pads land on their right body bones. But eyelid chains are then kept whole (52 joints) and the mouth goes under Tongue3.
2. The `connected` set never grows (above). Variant v2 (code fix alone) puts the mouth under Tongue3 and Leg5 under Leg4: "nearest
   head" is not a good parent rule either (max 30.9 %). Neither variant is a result of the frozen method.
3. Bones bound by an Armature constraint to a b-bone (a CloudRig pattern) never pass the pivot test against the parent the rig names.
4. The check target ignores b-bone curves and lattices, and the check poses include lattice handles but no stretch.
5. The derive posing ignores rotation and location locks (check respects them). No effect on this rig (tested), but it is a difference.

## 8. What this rig teaches
The snail shows the method trusting the wrong inputs more than the wrong motion. Three hidden prop meshes tied 100 % to one bone made
that bone 56 % of the "surface". So it became the root, and the height and every tolerance were scaled to a bundle nobody sees.
A one-time attachment set then hung every unparented piece (the face and the sole pads) on that root, whatever the distance.
Strip those two faults and the body chain fits exactly in the check poses. The real limits of a rigid tree on a soft body only show
when the snail is actually stretched, which neither derive nor check does. A CloudRig habit adds a quiet failure: bones bound to the
*curve* of a bendy bone have no fixed pivot in its frame, so the pivot test cannot see a parent the rig spells out. Also, the rig's
true root is a non-deform bone with two pivots (body and shell), and a deform-only tree cannot represent that exactly. The method
needs a virtual root joint, should measure only visible geometry (or say what it counted), and needs stretch poses in the check.

## Corrected score lines
- Tester's truth (reproduced): truth 16, derived 40, matched 16, missing 0, extra 24, wrong parent 4, bones 16/43 = 37.2 %, recall 100 %, precision 40 %.
- Reviewer truth: truth 14, derived 40, matched 14, missing 0, extra 26, wrong parent 4, bones 18/57 = 31.6 %, recall 100 %, precision 35 %.
- Face-as-joints sensitivity: truth 41, matched 31, missing 10, extra 9, wrong parent 9, bones 72.1 %.
- Hand corrections: 28 under the tester's truth, 30 under mine, 28 with face joints (not 13).

## Safe to rely on
- Reproduction, determinism and the tester's score and check numbers. Rig restore is exact.
- The main chain (tail-body-head-tentacles-tongue) is found with correct pivots. The body chain is not split or merged by its b-bones.
- The tongue mis-parent is harmless. The co-pivot ordering Tail1 over Body1 comes from mass.

## Do not rely on
- "Shell is root because it is heaviest": it is heaviest only because of hidden props.
- "Attached to nearest joint": the attachment only searches the root's initial subtree.
- The pad and mouth mechanism guesses (shrinkwrap, "driven by controls"): the cause is binding to b-bone curves.
- "Tail1 stretch 52 %", "28 not rigid" as evidence of stretch, and "body errors are bendy": all tree or artefact.
- The % values as % of the snail's height (multiply by 1.46). The check as a test of soft-body fidelity (no stretch poses, blind to lattice and b-bone curves).
- "13 corrections if face joints count."
