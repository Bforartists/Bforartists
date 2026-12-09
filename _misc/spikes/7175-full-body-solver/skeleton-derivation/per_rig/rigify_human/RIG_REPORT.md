# RIG_REPORT: rigify_human

## The rig in three lines
- A Rigify human metarig with face and fingers, generated, armature object `rig`, one stand-in mesh `GEO-rigify_human`.
- 706 bones, 160 deform, 120 weighted; 1360 vertices; height 1.98 units; 198 simple drivers.
- The mesh is a set of cones with automatic weights, not a character. Armature modifier binding.

## Truth (blind, written before derive ran)
- `truth.json`, sha256 `566297de67d28cc547ed11973d168cf824c959b7cf597c3dfeb6ac2bdd935155`. Never changed. No revision made.
- 52 joints: hips (DEF-spine, pelvis and breast bones ride), 2 spine, chest, neck (spine.005 rides), head (all 90-odd face, ear, jaw, tongue, lid bones ride),
  per side: shoulder, upper arm, forearm, hand (palm bones ride), 15 finger joints, thigh, shin, foot, toe. Twist (.001) bones ride.
- Doubts: a rigger might draw two neck joints; the stand-in mesh gives most finger segments no weight, but the truth keeps them.

## Score (frozen derive, check, score; seeds fixed)
| item | value |
|---|---|
| truth joints | 52 |
| derived joints | 96 |
| matched | 30 |
| missing | 22 |
| extra | 66 |
| wrong parent | 2 |
| truth bones on the right joint | 36 / 160 = 22.5 % |
| joint recall | 57.7 % (precision 31.3 %) |

54 deform bones were ignored: 22 finger bones (outer segments) and 32 small face bones (lids, brows, lips with no weight). `unassigned` was empty.
The bone percentage is low mostly because 52 face joints, 8 palm joints and 4 twist joints are counted against a truth that collapses them.

## Check (24 poses, 96 joints)
- Joint position error: median over poses 0.09 % of height for the typical joint; worst joint 0.80 % (median over poses).
- Over 1 % in at least one pose: 47 of 96 joints; over 3 %: 28 joints. Worst single value 9.9 % (right palm, pose 4).
- By pose size: 0.1 rad: median 0.24 %, max 2.7 %; 0.2 rad: 0.40 %, max 9.9 %; 0.35 rad: 0.95 %, max 7.6 %.
- Vertex error: mean 0.50 %, median pose worst vertex 2.6 %, worst 10.2 %. Rotation error median 18 deg (not meaningful for tiny face and palm bones).
- Worst joints: hands, palms, finger bases (6.5 to 9.9 %), forearms (7 to 9 %), chin and jaw (3 %), feet (3.9 %), breasts (3.4 to 4.5 %).
- Not rigid flags: both upper arms and forearms (stretch 19 to 21 %, bendy 10 segments), all spine bones (bendy 8), thighs and shins (bendy 10, stretch 3 to 4 %), finger bases, many face bones.
- Stretch or bend versus wrong tree: the arm chain is right in the tree (shoulder, arm, forearm, hand all match truth), so the arm and hand error is the rig stretching and bending
  (IK hands lag behind, rider off-rigidity 2 to 3 % of height at the forearms). This is an inference from tree agreement, not a separate experiment.
  Where the tree is wrong (face, pelvis chain), the error is small (1 to 3 %) because those parts move little.
- Cost: derive 246 evaluations, 16 s wall (rough, ten other testers running); check 52 evaluations, 1.0 s. Restore error 0.0.

## The misses explained
1. 22 missing finger joints (all `.02`, `.03` segments, pinky `.01`, both hands). They are in the rig and have vertex weight 0 to 1.35 (sum), the pinky `.01` 3.6 against about 14 on other bases.
   The method ignored them as "lone tip under 0.15 %" or "controls no vertex". Verified from the weights and the ignored list. Stand-in mesh effect: yes, this is mostly because the cones
   give the outer finger segments almost no surface. A real hand mesh would carry them. Variant v2 (see below) found 2 of them.
2. Root and pelvis. The truth root DEF-spine, DEF-pelvis.L and DEF-pelvis.R all have the same pivot (0, 0.055, 1.01) and move as three bodies. The method cannot tell their order
   and chose a chain pelvis.L (root) > pelvis.R > spine > ... . Result: the spine, both legs and arms hang under the glute bones; the left leg is under pelvis.L, the right leg under pelvis.R.
   Verified from `skeleton.json` parent evidence ("measured pivot, residual 0.000%"). Why pelvis.L won the tie: guess (dependents / rig-parent-chain / mass ordering for co-pivoted bodies).
   This causes both "wrong parent" entries (thighs have no matched ancestor) and the 2 extras DEF-pelvis.L/R.
3. 52 face joints (forehead, temple, jaw, ear, tongue, nose, lip, cheek, brow, lid, chin). The method has no rule to fold a mass of small face bones into the head, and the bones are
   deform bones driven by their own controls, so each is its own body. 49 of them are extras, all hang under DEF-spine.006 (the head). The jaw is labelled "limb", ears "digit"/"end", lips "wing". Expected failure case 7. Verified from skeleton.txt.
4. 8 palm joints. Each DEF-palm.0x is a body of its own (the Rigify palm bones have bendy-bone stretch), fingers hang under them. Real Rigify shape; same as Jack. Verified.
5. 4 twist extras: DEF-thigh.L/R.001 and DEF-shin.L/R.001. Debug copy printed swing 0.0 rad (pure twist) for all four, so the twist test passed, but their mass share is 4.4 to 6.6 %,
   above the 3 % limit (upper arm and forearm .001 are 1.5 to 1.9 % and were folded in). Verified with `scripts\derive_dbg.py` (prints). The stand-in cones make leg segments heavy; on a real mesh the share
   would probably still be near 3 to 4 %, so this is partly the mesh, partly the threshold.
6. Breasts (2 extras): breast bones are separate bodies, rotate on their own, 1.2 % of surface each. Truth has them riding on the chest. The method has no rule for soft volume bones (not a helper: not a leaf inside the parent span). Guess.
7. DEF-spine.005 and DEF-spine.006 are separate joints (truth: .005 rides on the neck, a doubt in the truth). Counted as 1 extra (.005); .006 was matched to the truth head.
8. Kinds: arms are labelled "wing" (limb with 6 or more attached ignored bones, the fingers); left leg "tail", right leg "limb" (left and right differ because of the pelvis chain). Weak guess, as the method report says.

## Usability judgement (would a solver give a sensible pose?)
- Torso: yes, spine joints are right, just with two pelvis bones above. Dragging a hip or foot gives a sensible pose.
- Arms and legs: shoulder, elbow, wrist and knee, ankle, toe are all present and correctly parented. Good.
- Hands: a finger can be grabbed only at its base; no knuckle or finger bend (outer segments missing). Mostly the stand-in mesh.
- Face: 49 tiny joints. A user would see a cloud of joints on the head and could drag lips and brows by accident. Bad as is.
- Left and right differ in tree position (left leg under pelvis.L, right under pelvis.R) and kind labels; the solver would treat the legs differently if it used kinds.
- Hand corrections to get the truth tree (counting each joint operation as one): 2 merges (pelvis.L/R into the root), 4 merges (leg twist), 2 merges (breasts), 8 merges (palms into hands) = 16; face: 49 merges one by one, or 1 "merge subtree into head"
  if the tool offers it; 22 added finger joints (a stand-in mesh effect, they could not be grabbed anyway). Without the finger joints: 16 + 1 bulk face merge = 17 operations, or 65 one by one. Also re-root: swap the root order (1).

## Which expected failure cases showed up
- Case 7 (many large face bones): yes, 49 face joints.
- Lone tips / unweighted bones ignored: yes, finger segments (known from Jack).
- Co-pivoted bodies ordering (method report section 1 step 4): yes, pelvis. New in degree: here three bodies and the wrong one became the root.
- Palm bones kept as joints: same as Jack.
- Case 9 (IK hands, check numbers large in strong poses): yes, the hand error up to 9.9 %.
- New: twist rule fails on a heavy but pure twist piece (thigh, shin .001 at 4.4 to 6.6 % mass). Not seen on the three dev rigs because their pieces were lighter.
- New: breast bones as separate bodies.
- Not seen: cases 1 to 6, 8, 10, 11 (not applicable to this rig).

## Optional variants (copy `scripts\derive_copy.py`, `PSK_OVERRIDE` thresholds; general, no names; same truth)
| variant | derived | matched | extra | missing | wrong parent | bones right |
|---|---|---|---|---|---|---|
| frozen | 96 | 30 | 66 | 22 | 2 | 22.5 % |
| v1 twist_mass 0.03 to 0.08 | 92 | 30 | 62 | 22 | 2 | 25.0 % |
| v2 v1 + min_mass_free 0.0015 to 0.0003 | 100 | 32 | 68 | 20 | 2 | 26.3 % |
| v3 v1 + helper_mass 0.006 to 0.02 | 92 | 30 | 62 | 22 | 2 | 25.0 % |
- v1 removes the four leg twist extras as predicted. v2 finds two finger joints but makes six more extras than v1 (face bones). v3 changes nothing on this rig.
- Not tried: a rule for co-pivoted bodies (pelvis) or folding face bones into the head. Those would be the real fixes. A one-run test each; no repeat with other seeds.
- I did not run the check on the variants.

## What I did not check
- A real character mesh: all weight-based findings (finger loss, mass of twist pieces, breasts, face share) depend on the cone mesh.
- Whether the Rigify driver and IK properties (FK/IK switch, finger sliders) hide motion; only the method's own poses were used.
- Why exactly pelvis.L (not R or the spine) won the tie.
- Whether the arm error is stretch or bend separately from tree errors by a controlled experiment.
- Left/right symmetry was only read from the output, not scored.
- Timings are rough (ten other Blender runs in parallel).

## Files
`per_rig\rigify_human\`: truth.json, out\ (skeleton.json/txt, stats.json, check.json/txt, score.json), logs (derive.log, check.log, score.log), scripts\ (inspect.py, make_truth.py, derive_dbg.py, derive_copy.py), var_v1 to var_v3, out_dbg.
