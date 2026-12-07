# Rig report: spider (CloudRig), frozen puppet skeleton method

## The rig
- A spider. Eight legs, each a three-bone IK chain. No spine, no tail. Body is a chain of three bones plus an abdomen bone.
- Generator: CloudRig. 494 bones, 55 deform flags, 17 bound meshes, 3828 vertices, 8 IK constraints, 311 drivers.
- Size: 0.07 units tall (Z). The frozen script measures height as the largest extent (0.1716, the X span), so all "% of height" below are against 0.1716.

## Blind truth (written before running anything)
- File: per_rig\spider\truth.json, sha256 `5769090f39cda88bdd91c56a98b621f54c0f35660260bcdde37ff680198e6efd` (unchanged; no revision file needed).
- 28 joints: thorax (root, DEF-Body1), abdomen (DEF-Back), neck (Body2), head (Body3 with eyes, eye rings, moustaches), and 8 legs x 3 joints (coxa Leg_0, femur Leg_11+12, tibia Leg_21+22).
- Judgement calls: Body_Root has no weight and is only the rig root, so it is no joint. The two bones per segment (11/12, 21/22) point the same way, so one joint each. The foot tip has no joint. LTC-Body_Top/Bot (weighted non-deform helpers) ride on the thorax.
- Doubts: is Body2 a real joint? Is the 5 % long coxa a joint a solver needs? I kept both.

## Score (frozen method)
| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 28 | 50 | 28 | 0 | 22 | 15 | 31/56 = 55.4 % | 100 % |

Precision 56 %. Wrong parent: 8 coxae and the abdomen have no right parent; 6 tibiae of legs 2-4 have no parent (derived parent None).

## Check results (frozen skeleton, 24 poses)
- Joint position error: median 4.14 %, p90 10.4 %, max 24.7 % of height. 44 of 50 joints are over 1 %, 33 over 3 %.
- Rotation error: median 61 degrees (this is bad, because many joints have the wrong parent).
- Vertex error: mean 1.39 %, worst vertex per pose median 11.0 %, max 23.6 %. Worst: Leg1_22 (the lower leg bone hanging off the moustache).
- By pose size (0.10 / 0.20 / 0.35 rad): median joint error 2.0 / 2.7 / 3.9 %.
- Per joint, median over poses: median 0.875 %, worst joint 7.5 %.
- Flagged not rigid: 45 joints (bendy bones: Body bones have 5 to 14 segments, legs 6 to 13).
- Cost: derive 246 evaluations, 3.7 s; check 52 evaluations, 0.7 s. Rough, the machine was loaded by other testers. Restore error 0.0.

## The misses explained
1. Coxa (Leg_0) joints have no measured parent (all 8). VERIFIED. The leg roots hang on DEF-Body1 through an Armature constraint, and DEF-Body1 is a bendy bone with 14 segments. The Armature constraint follows the curved bone. In a small experiment, hip position versus the rigid Body1 frame was off by 3.0 % (p85, visible bones posed) and 8 to 10 % (all bones posed). With Body1 set to 1 segment in memory the error was 0.000 %. So the pivot test fails (tolerance 0.75 %), the legs fall to "attached to nearest joint": Leg 1 under the neck, legs 2-4 under the root Body_Root. This is the biggest failure.
2. Split segments (VERIFIED in debug.json). In each leg the two bones of one segment (11 and 12; 21 and 22) are almost one rigid body. They are "mutual": each one's pivot stays fixed in the other. The rule says the heavier bone goes above, but the lighter one is the one that found a real parent first. The heavier one (12, or 22) is left with no parent and is attached to the nearest joint. Result: 14 extra leg joints in six full legs (legs 2-4) plus both Leg1_22 bones. Only Leg 1_12 was absorbed as "twist". This is an ordering bug of the sibling rule, not a rig fault.
3. Leg1_22 under the moustache (guess, follows from 2): nearest joint by distance in rest pose at the moment it had no parent, a point near the head. The tibia of leg 1 and the moustache bone are not connected in any way.
4. Head not collapsed: Body3, 2 eyes, 2 eye rings, 2 moustaches stay separate joints (extra 8 together with Body_Root, LTC-Body_Bot). Eye and moustache bones are weighted, move freely, and have sizeable surface (eyes 12 % of vertices each). Method has no "face" notion. Matches the known limit on head/face (case 7). Eye_Highlight bones were ignored correctly (no weight).
5. Body_Root is the derived root (extra). It has no weight (VERIFIED, 0.00) but is the rig root and moves everything; the method keeps it as the root body. Truth put the root at the thorax. Harmless but one joint too many.
6. Abdomen (DEF-Back) hangs under LTC-Body_Bot, not the thorax (wrong parent). LTC-Body_Bot is a weighted non-deform helper (child of FK-Body1) that sits in the root. Guess: the Back head and Body1 head are the same point (co-pivot), but the helper was found first. Not tested.
7. LTC-Body_Top was ignored as "detached tiny cluster". Fine, I had it riding on the thorax; counts as 1 bone miss.

## Usability: would a solver give a sensible pose?
No, not with the frozen result.
- Legs 2-4: the coxa is a root child, the femur is split into two joints, and the tibia hangs off the second femur piece. Dragging a foot would drag legs that are not attached to the body.
- Leg 1: the coxa hangs under the neck (one joint away from the thorax), the lower tibia bone hangs under the moustache. Dragging the front foot would swing the face.
- Eyes and moustaches are loose joints in the head. Left and right differ: the moustache twin and the eye rings are treated slightly differently.
- The body chain itself (Body1 > Body2 > Body3) is correct.
Hand corrections to make it right: 9 re-parents (8 coxae, abdomen), 14 merges (12 into 11, 22 into 21 in each leg, the two Leg1_22), 6 face merges (eyes, rings, moustaches into head), 2 removals (Body_Root as root, LTC-Body_Bot): about 31. Without the optional face merges, 25.

## Motion carried (check.py)
Separation of "rig stretches or bends" from "tree is wrong", partly verified:
- Tree wrong (dominant): after fixing parents (variant 3 below) the median joint error falls from 4.1 % to 2.1 %, vertex mean from 1.39 % to 0.52 %, and joints over 3 % from 33 to 10.
- Bendy / stretch (remaining): the spider legs and body have 5 to 14 bbone segments, and 31 joints are still flagged not rigid. The worst joints after the fix are tibia pieces (about 4.2 % max). Only guessed to be bbone curve; not separated further.

## Method report's expected failures: which showed up
- Case 3 (spider, many legs): the pairing did not even happen; "kind" shows legs as limb/end but the heaviest chain is not called spine (the body is). The eight legs came out in equal pairs, but without parents they matter little. Not the failure described there.
- Case 5 (bendy chains): YES. Bendy Body1 broke the hip pivot (above). This is the main cause.
- Case 7 (many head bones): YES, mildly (8 extra joints).
- Case 9 (IK-heavy rigs in check): partly, the leg tibia errors.
- Case 10 (absolute tolerances): yes. 0.2 % of height tolerance on a character whose height is taken as the X span while the real height is 0.07 changes nothing for ratios, but small bones (coxa 5 % long) are close to the 0.75 % tolerance.
- NEW: the mutual (co-pivot) sibling rule leaves the heavier twin without a parent (dev rigs did not have a pair that is almost one body but not merged).
- NEW: parent given by a constraint (Armature / Child Of) is not used as evidence; only the rig's parent chain is.

## Optional variants (copies of derive.py in scripts\; none is the frozen method)
All three are general, no names. Rows: derived joints / extra / wrong parent / bones right / check median joint error / vertex mean error.
| variant | joints | extra | wrong parent | bones right | joint err median | vertex mean | folder |
|---|---|---|---|---|---|---|---|
| frozen | 50 | 22 | 15 | 31/56 | 4.14 % | 1.39 % | out |
| v1: do not translate parentless bones that carry an Armature, Child Of, Copy Location or Copy Transforms constraint | 50 | 22 | 15 | 31/56 | 4.14 % | 1.39 % | var_v1 |
| v2: v1 + an orphan with a mutual partner that has a parent takes the partner as parent | 36 | 8 | 9 | 45/56 = 80.4 % | 3.00 % | not read | var_v2 |
| v3: v2 + a body without a pivot parent takes the body targeted by an Armature / Child Of constraint on its bone or rig ancestors as parent | 34 | 6 | 1 | 46/56 = 82.1 % | 2.08 % | 0.52 % | var_v3 |
- v1 changed nothing here: the translation of the leg-root parents was not the problem (the bendy Body1 was).
- v2 fixes the split segments (the 12/22 bones become twist riders). v3 fixes all 8 coxa parents. Remaining in v3: abdomen under the helper, Body_Root and LTC-Body_Bot extra, head split into eyes and moustaches.
- Not run on the other rigs. They could change the dev rigs' scores; that must be re-tested before any use.

## Not checked
- Whether Back's wrong parent comes from the helper or from the co-pivot order (guess).
- Whether the remaining tibia error in v3 is bbone curvature (guess).
- Left and right consistency was not scored. The derived structure in the frozen run is mirrored in legs, not in moustache joint count (Moustache1.R extra, L matched).
- Mesh part names were not used. No second seed. The truth uses my judgement on Body2 and on the coxa.
- No mapping to the rig controls, no IK fit of legs.
