# RIG_REPORT arp_human (frozen puppet skeleton method)

## The rig
- Human, Auto-Rig Pro 3.72.37 human preset + Match to Rig. Armature `rig`, 335 bones, 67 deform, 65 hidden "_ref" bones. 241 bones are hidden (all collections except Main/Secondary).
- Mesh: one stand-in `GEO-arp_human`, 592 vertices, cones with automatic weights. Height 1.757.
- Deform bones: ARP splits each limb segment into two half bones (twist half + stretch half, 5-segment bendy bones with STRETCH_TO). Fingers: palm base bone + 3 phalanges, thumb 3.

## Truth (blind, written before derive)
sha256 of `truth.json`: 40f77bdb01e3102791701587403539efd1e9c0e22a5fc5c25a62411e7db5bbf9
Made from names, parents, weights, rest heads only. 51 joints: hips, spine1, spine2, neck, head; per side shoulder, upper arm, forearm, hand, 5 fingers x 3 (thumb 3), thigh, shin, foot, toes.
Judgement calls: stretch+twist halves ride together; palm base bones ride on the hand; hips and spine1 are two joints with the same pivot. Doubt written in the file: finger 2/3 and thumb 2/3 bones carry ZERO weight on this stand-in, so no weight-based method can see them. I kept them in truth because a rigger would draw them. A revised truth is in `truth_revised.json` (see below).

## Score (out\score.json)
| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 51 | 37 | 25 | 26 | 12 | 4 | 27/67 = 40.3 % | 49.0 % |

Precision 67.6 %.

Revised truth (made AFTER seeing the result, so favourable; original is kept): drops the 20 zero-weight joints (finger 2/3, thumb 2/3, both hands) and counts the 4 palm base bones per hand as joints. 39 truth joints, 37 derived, 31 matched, 8 missing, 6 extra, 2 wrong parent, bones 33/47 = 70.2 %, recall 79.5 %.
I consider the revised truth fairer to the method for this mesh, but the original is the blind result.

## Check (out\check.txt)
- 24 poses, 52 evaluations, 0.35 s check; derive 246 evaluations, 3.4 s (rough, machine under load). Restore error 0.0.
- Joint error: median 0.32 % of height over all poses and joints, worst joint 12.8 %. Median over poses: median joint 0.05 %, worst joint 2.0 %.
- 12 joints over 1 %, 6 over 3 %. 22 of 24 poses have a joint over 1 %, 12 over 3 %.
- By amplitude (worst joint): 4.8 % at 0.1 rad, 9.2 % at 0.2, 12.8 % at 0.35.
- Vertex error: worst vertex 13.9 %, p99 12.1 %, mean 0.26 %, median pose worst vertex 3.0 %.
- All big errors are in the legs: thigh_twist (12.8 %, rotation error up to 166 deg), thigh_stretch 9.4 %, leg_stretch 6.4 %. Arms, spine, head and hands are under 0.7 %.
- Not rigid (flagged): spine_01.x (stretch 57 %), root.x, spine_02.x, the four leg twist bones (5 bbone segments), forearm_stretch (rider off 3.4-4.3 %), c_middle1_base.
- Ignored bones stray at most 2.4 % (the zero-weight fingers: harmless because they move nothing).

## The misses explained
Verified = tested by experiment or read from rig data. Guess = reasoning only.

1. **Finger joints missing (26 of 26 missing joints in the original truth).** Verified.
   - pinky/ring/index 1 are "lone end bone under 0.15 % of the surface" (rule `min_mass_free`). On this cone mesh the fingers have almost no surface. Experiment: `min_mass_free = 0` in a copy (var1) brings them back: matched 31, missing 20, bones right 49 %. Not rig-specific code, but it is a trade (sky's scarf, bird's feathers).
   - finger 2/3 and thumb 2/3 have weight 0.00 on every vertex: "controls no vertex, nor does anything below it". Nothing in the method could find them. This is a stand-in mesh effect (a real mesh weights them), not a method fault.
   - thumb1 is carried as a "helper" of c_middle1_base (small leaf lying inside the parent's span). Verified in skeleton.txt. The thumb joint is lost, and middle1 then looks like a wrong parent in the score (an artifact of matching).
2. **Extras: thigh_twist.l/r, leg_twist.l/r, c_arm_twist_offset.l/r (6).** Verified from rig data. ARP cuts each segment in two halves. thigh_twist is the upper half (hip to mid-thigh), thigh_stretch the lower half, leg_stretch the upper shin, leg_twist the lower shin. c_arm_twist_offset and arm_stretch are the two halves of the upper arm. The halves move as different bodies (stretch bones copy location/rotation of other bones, twist bones are 5-segment bendy bones), so each half got its own joint. The twist rule only merges a piece that is pure twist AND under 3 % surface; these halves carry 4-8 %. This is the "twist/helper" rule failing for ARP's half bones.
3. **Extras: c_pinky1_base, c_ring1_base, c_index1_base (6).** Palm bones. My truth puts them on the hand; the method makes them joints because they pivot on their own and carry 1.4-3 % of the surface. A judgement call (many riggers do draw metacarpals). Revised truth counts them as joints.
4. **Hips and spine1 swapped (2 wrong parents).** Verified. root.x and spine_01.x have the same pivot (0,-0.001,1.065). The method's co-pivot rule puts above the one with more dependents. spine_01.x has the whole upper body, root.x only the legs, so spine_01.x became the tree root and root.x its child (legs hang on root.x). Anatomically the pelvis is the root. This is the "co-pivoted siblings" rule from the method report working as designed but giving the wrong answer.
5. **Hip joint sits below the thigh half.** Verified from rig data and skeleton.json. thigh_twist (pivot at the real hip z 0.936) is a CHILD of thigh_stretch (pivot z 0.732, mid-thigh), and thigh_stretch has "attached to nearest joint (no measured parent)". The real hip rotation is carried by the lower half's child. A user grabbing the thigh would rotate about mid-thigh. Also leg_stretch (knee) is a sibling of thigh_twist under thigh_stretch, not a child of it in the anatomical sense.
6. **Same shape in the arm:** c_arm_twist_offset (real shoulder-arm pivot) -> arm_stretch (mid upper arm, "attached to nearest joint") -> forearm_stretch (elbow) -> hand. The elbow and the wrist are correct. Arms are correct apart from the extra mid-arm joint.

## Hidden reference bones
65 `_ref` bones (non-deform, in hidden collection `Reference`). They carry no weight, so they are not candidates: no joint, no ignored entry, no effect on the tree. They do not appear in skeleton.txt. They are posed in the "all" stage only; I saw no sign they harmed the result (restore error 0.0, 100 % of the surface moved by the first stage). They also did not help: nothing in the method reads them. The other hidden bones (241 incl. mch_*, controls) were posed by stages 2 and 3 and produced no stray effect here. Guess: since all 67 deform bones sit in the hidden `Deform` collection, only stage "free"/"all" move them. The first stage ("visible", 94 bones) already moved 100 % of the surface through the visible controls, so the result is a good measure of what an animator can do. Failure case 1 of the method report (hidden controls) did NOT break this rig.

## Does the stand-in mesh limit the result?
Yes, in two ways.
- Finger and thumb bones 2/3 have zero weight, finger 1 has almost no surface. So 20-26 missing joints are mostly a mesh effect. On a real character the fingers would be weighted and the lone-tip rule would matter less. The remaining joint problems (twist halves, hips swap, palm bones) come from the rig, not the mesh, and would repeat on a real mesh.
- Cones have no real shape, so vertex errors (worst 13.9 %) only measure the bones, not skin quality. The rule thresholds based on surface share (0.15 %, 3 %) depend on the mesh and can shift on a real mesh.
I did not test on a real mesh.

## Usability (would a solver give a sensible pose?)
Mostly yes for the torso, head and arms. Not for legs, hips and hands.
What a user would notice:
- Head, neck, spine_02, shoulders, arms, forearms and hands: correct and rigid (errors under 0.7 %). Left and right are alike.
- Hips: the root is the spine_01 bone, with the pelvis bone below it and the legs on the pelvis. Moving the hips works about the right point, but the "root" is wrong.
- Thighs: the hip joint is a child of a mid-thigh joint, so a thigh drag turns about the wrong point; the check shows the worst errors here (up to 12.8 % height, rotation errors up to 166 deg). Shins likewise have an extra mid-shin joint. Legs look doubled: 6 joints per leg instead of 4 (thigh, shin, foot, toes).
- Upper arm has one extra joint (mid upper arm).
- Fingers: no finger can be grabbed at all (only middle1 as a joint; thumb is folded into the middle finger). Palm bones are joints (4 per hand), which is more than needed.
Hand corrections to make it right (against the original truth):
- 2 swap/re-parent (hips root, spine1 under it);
- 4 merges of the half bones in the legs (thigh_twist into thigh, leg_twist into shin; both sides), plus the re-parent of the hip pivot;
- 2 merges (arm halves);
- 8 merges of palm bones into the hand (or accept them);
- 26 finger joints to add (13 per hand: 3 x 4 fingers + thumb 2/3 + thumb1, minus middle1), of which 20 are un-weighted on this stand-in.
Count: about 14-16 edits for the body without fingers (2 + 4 + 2 + 8, minus palm if accepted: 8), and about 26 more for the fingers.

## Expected failure cases from the method report
- Case 7 (big face of ARP): did not show. The generated rig has no deforming face bones.
- Case 1 (hidden controls): did not break it (see above).
- Twist/helper rule (twist pieces): showed up, new form: the bone halves of ARP are not twist-only, they are bendy half segments of 4-8 % surface.
- Lone tips rule: showed up with the fingers (stand-in mesh).
- Co-pivoted siblings by dependents: gave the wrong root (hips below spine_01). Also seen on Jack (pelvis).
- IK-heavy check (case 9): the leg errors are probably stretch/bend of the half bones, not the tree: thigh_twist is a 5-segment bbone STRETCH_TO a control, and the check cannot model that. Guess, not isolated (I did not run a test that separates the two).
New failure cases:
- A segment cut in two halves that both carry real mass, with the real joint on the first half's head and the second half pivoting at mid-segment: the tree puts the joint under the mid-segment.
- Palm bones (metacarpals) become joints.

## Optional variant (copy of derive.py, `scripts\derive_var.py`, PSK_OVERRIDE only)
| variant | derived | matched | missing | extra | wrong parent | bones right |
|---|---|---|---|---|---|---|
| frozen | 37 | 25 | 26 | 12 | 4 | 40.3 % |
| min_mass_free = 0 (lone tips kept) | 43 | 31 | 20 | 12 | 4 | 49.3 % |
Result: the three finger-1 joints per hand return. The remaining misses are the zero-weight finger bones. The variant would also keep scarves/feathers on other rigs; I did not test those. I tried only this one change (the other two allowed were not run).

## Not checked
- A real character mesh on this rig; the zero-weight cause of fingers 2/3 is the stand-in, which I did not replace.
- Which leg errors are the bendy bones and which are the tree (not separated).
- `kind` labels (they read "digit" for most joints here: the shape guess fails on a tree with the pelvis below spine_01) were not scored.
- Left/right symmetry was not scored but both sides came out identical.
- Timings are rough (ten other Blender instances were running).
- The variant fixes for the twist halves and the hips swap (not tried).

## Files
`truth.json`, `truth_revised.json`, `out\` (skeleton.json/txt, stats.json, check.json/txt, score.json, score_revised.json), `var1\`, `inspect.txt`, logs, `scripts\`.
