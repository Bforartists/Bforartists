# RIG_REPORT: snail (CloudRig snail)

## The rig
- Soft-bodied snail, no legs. 460 bones, 57 deform. Chain of bendy bones (Tail2, Tail1, Body1, Body2, Head1, Head2), one shell bone, two ocular tentacles with eyes, a tongue, a face with lips and eyelids, 14 tiny sole pads.
- Generator: CloudRig. Meshes use Armature plus Lattice, Corrective Smooth, Shrinkwrap, geometry nodes. 4221 vertices.
- Size: manifest says 0.0944 high. derive/check measured 0.138 (largest extent, probably body length). All % below use 0.138.

## Truth (blind, written before derive ran)
- `truth.json` sha256: `dfa1a0247b4307cf8d95f5525283de9da0476946dc7a65ceb49e0a16875be1f3`. Not changed afterwards. No `truth_revised.json` made.
- 16 joints: body1 (root), tail1, tail2, body2, head1, head2, tentacle 1 and 2 per side, eye per side, tongue 1 to 3, shell.
- Judgement calls: Body1 and Tail1 start at the same point, I chose Body1 as root. Shell is one joint on Body1. Eyelids, lips, mouth ride on eye / head1. The 14 Leg* pads (3 mm bones, tiny weight) ignored.
- Doubts: shell as joint or prop; eyelids are real articulations in this rig, so collapsing them is arguable; pads could be wanted as sole joints; tongue parent Head1 vs Body2.

## Score (score.py, frozen)
| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 16 | 40 | 16 | 0 | 24 | 4 | 16/43 = 37.2 % | 100 % |

Precision is 40 %. Bone detail: 15 bones on a wrong joint, 12 truth-joint bones ignored by derive (eyelid tips, highlights, lower mouth), 13 bones that truth ignores became joints.

## Check (check.py, frozen, 24 poses)
- Joint error, median over joints and poses: 0.025 % of height. Median joint over its worst pose: 2.6 %. Worst: 24.9 %.
- Joints over 1 % in their worst pose: 36 of 40. Over 3 %: 20.
- Poses with any joint over 3 %: 18 of 24. Worst-joint error per pose, median 6.1 %.
- By pose size (median of worst-pose joint error): 0.71 / 1.10 / 2.61 % at 0.10 / 0.20 / 0.35 rad.
- Vertex error: mean 0.49 %, worst vertex per pose median 9.0 %, worst 26.0 % (mouth joint Mouth_Upper2.R).
- Rotation error median 16.9 deg (largely from the tiny pads and mouth joints, see below).
- Flagged NOT RIGID: 28 of 40 joints (bbone and stretch).
- Cost (rough, machine loaded): derive 246 evaluations, 3.4 s; check 52 evaluations, 0.5 s; restore error 0.0.

## The misses explained
No joint is missing. 24 extras and 4 wrong parents.

Extras:
1. Nine pad bones (Leg2..5 both sides, Leg_Front) became joints, attached to the root "nearest joint, no measured parent". Cause: they carry 0.1 % of the surface each, so the helper rule (inside parent span) and lone tip rule (under 0.15 %) did not catch most. Three more (Leg0 L/R, Leg1.R, Leg_Back) were absorbed as helpers of Tail2, Leg1.L ignored as "detached tiny cluster". So the same kind of pad is treated four ways. Verified in skeleton.txt. Why they move on their own: guess, they are driven by the shrinkwrap/sole logic, no stable pivot to any body.
2. Eight eyelid joints (Upper1 to 3, Lower1 per side). They pivot about the eyeball centre, so derive put them as siblings of the eye under Tentacle2 (measured, residual 0.000 %). This is arguably correct for the rig and my truth is the arbitrary part. The other eyelid bones (Upper4, Lower2 to 4) were dropped as lone tips, so the lid chain is cut halfway. Verified from the listing.
3. Seven mouth joints (Lips, Lower1, Upper1, Upper2 left and right). Face detail; the brief says collapse to head. They have no measured parent ("attached to nearest joint", Shell root), which is why they hang off the shell. Guess: they are stretch/bendy bones driven by controls, not rigid on Head1.

Wrong parents:
4. Root inversion (3 of the 4). Derived: Shell is root, Tail1 under Shell, Body1 under Tail1. Truth: Body1 root, Tail1 and Shell under it. Causes: (a) Shell has no pivot at any other bone head, the shell bone head is 9 % of height above the body bones, so nothing measured, it won on subtree mass and became root. (b) Tail1 got no measured parent, so it was attached to the nearest joint (Shell). (c) Body1 and Tail1 share the same head point; the co-pivot rule put Body1 below Tail1. Verified from skeleton.json parent_evidence and the bone positions; the choice inside the co-pivot rule is a reading of the method text, not tested.
5. Tongue1 under Body2 instead of Head1 (loose pivot, residual 0.66 % of height). Tongue1 head sits at Head1's head, so Body2 tip and Head1 root coincide. Ambiguous; my truth may be arguable.

## Usability judgement
A solver on this skeleton would be poor but workable for the main body.
- The spine line Body2 to Head1 to Head2, the tentacles and eyes, tongue, tail chain are all there and correct.
- The tree is upside down at the base: the shell is root, so dragging the head moves the tail and body through the shell. Posing "the snail" would pivot about the shell.
- The mouth, lips and 9 pad joints are loose pieces hanging off the shell with errors of 10 to 25 %; a user would see floating lip and foot bits that jump when the body bends.
- Eyelids appear as extra joints on the eyeball (harmless, even useful).
- Left and right are consistent here (the snail is symmetric in the output).
Hand corrections to make it right: 3 re-parents (Body1 to root, Tail1 and Shell under it; Tongue1 under Head1 = 4), plus merging or deleting 24 extras (7 mouth into Head1, 8 eyelids into Eye or accept them, 9 pads to delete). Count: 4 re-parents + 24 merge/delete = 28. If face joints and eyelids are accepted: 4 + 9 = 13.

## Check, stretch versus tree
- Stretch/bendy: Tail1 stretch 52 %, Eyelid_Upper1 23 to 25 %, Mouth_Upper1 16 %, Shell 10 %. All 28 NOT RIGID joints are bbone chains; this is the method report's case 5 (snail/bendy chains).
- Tree wrong: the 24 % mouth errors and 7 to 18 % pad errors come from joints with no measured parent, so a tree problem (verified: they have the "attached to nearest" evidence, guess that stretch also contributes).
- Body chain errors (Body1, Tail1, Body2 3 to 4 %) are bendy plus the inverted root; not separated.
- The mean vertex error is 0.5 %, so the main surface is carried; the damage is local.

## Expected failures that showed up (method report section 4)
- Case 5 snail/bendy: yes, NOT RIGID on 28 of 40, but chains did NOT merge: the 6-bone spine chain was found cleanly.
- Case 7 big face: yes in the small. 15 face joints plus 3 more ignored mouth/eyelid pieces.
- Case 3 many small legs: pads became unattached joints, handled four different ways.
- New: root chosen by subtree mass picks a heavy prop bone (Shell, 27 % of vertices) with no pivot. A bone with no measured parent can win the root.
- New: bones that never move rigidly (pads) are "attached to nearest joint", which is the root, giving large errors; no way to mark them unattached.
- New: lone-tip rule cuts eyelid chains in the middle (Upper4 gone, Upper1 to 3 kept).

## Optional variants
None run. I did not edit derive.py.

## Not checked
- No experiment to confirm why the co-pivot rule put Body1 under Tail1.
- No revised truth with eyelids and mouth as joints (it would raise matched to 31 and cut the extras to 9, a guess, not scored).
- `kind` labels not scored (eyes labelled digit, Tail2 labelled limb, Tentacle2 labelled end: shape guesses, wrong for a snail).
- Hidden meshes (belt, bundle, ribbon, shrinkwrap helper) not examined. Geometry nodes, lattice and shrinkwrap deformation are not seen by the method.
- Timings are rough, ten other runs were active.

Files: `truth.json`, `skeleton.json/txt`, `check.json/txt`, `score.json`, logs, `scripts\`.
