# Rig report: dragon (frozen puppet-skeleton method, held-out rig)

## The rig
- Winged four-legged dragon, a glTF import (red_dragon, Ziggertron). 81 bones, all deform, no controls, no constraints, no drivers.
- 2 meshes with Armature modifier, 1863 vertices. Plain bone tree (Bip01 biped names plus wing bones). 40 imported actions.
- Size: character 498 units tall (Z), but the wing span is 1013. The method takes height = largest extent, so it used 1013. All "% of height" below are of 1013 (error in % of 498 is about 2x larger).

## Blind truth
- Written before any derive run, from bone list, rest positions and summed weights only. Script `scripts\inspect.py`, log `logs\inspect.log`.
- `truth.json` sha256: 7ffd6f8f2a494de467bae2a33fe763164a8e55224188df7ab55001c556c18b96
- 77 joints: pelvis as root, 4 spine, 5 neck, head, jaw; per side clavicle, upper arm, forearm, hand, one finger (5); per wing 5 chain bones + 4 wing fingers of 3-4 bones (20); hind leg thigh, calf, "HorseLink", foot, toe (5); tail 5.
- Ignored: the three scene root bones and Bip01_1 (no weight).
- Doubts I wrote down: thighs and tail drawn on the pelvis (the rig parents them on Spine_3); clavicles drawn on the last spine bone (rig: Neck_7); jaw kept as joint; bone tails are not chained to heads (import), so geometry may disagree with the tree.
- `truth_revised.json` (sha256 8108a420071889b0471243299ed12a7483f0a94fe4451d2a6361f57c4d1ad08e) only changes those 5 parents (see below).

## Score (frozen derive.py, score.py)
| | original truth | revised truth (5 parents) |
|---|---|---|
| truth joints | 77 | 77 |
| derived joints | 78 | 78 |
| matched | 75 | 75 |
| missing | 2 (both toes) | 2 |
| extra | 3 (rootJoint, Scene Root_0, Bip01_1) | 3 |
| wrong parent | 5 | 0 |
| bones on right joint | 75/77 = 97.4 % | 97.4 % |
| joint recall | 97.4 % | 97.4 % |
| joint precision | 96.2 % | 96.2 % |

## Check (check.py, 32 poses: 8 action frames + 24 random)
- Cost: derive 246 evaluations, 3.4 s (script-reported), check 68 evaluations, 0.3 s. Wall time with 4.1 s and 1.0 s including start-up. Rough, machine was loaded. Restore error 0.0.
- Random poses (24, amp 0.1 / 0.2 / 0.35 rad): median joint error 0.00 %, worst joint in any pose 0.68 %, worst vertex per pose median 0.25 %. Skeleton carries the rig exactly there.
- Action frames (8): median joint error 7.9 %, max 18.8 %, 76 of 78 joints over 1 %. Worst vertex 19 %. 7 of 32 poses have a joint over 3 % (all action frames).
- Whole set: mean vertex error 0.76 %, p99 16.8 %, rotation error median 48 deg (only action frames, see below).
- Not rigid: only both feet (flag NOT RIGID, rider off 1.5 to 1.75 %): the toe riding on the foot.
- Stretch: stretch ratio about 0 everywhere. No bendy bones. This rig does not stretch or bend.

## Misses explained
1. Both toes missing (`Bip01LToe0_68`, `Bip01RToe0_73`): carried as "helper" of the foot. Reason, from the code (derive.py lines 738-765): a leaf with area share under 0.6 % that lies inside the parent bone span is a helper. The toe is a real joint (it rotates about its own pivot), the feet were then flagged not rigid. Verified: setting helper_mass to 0.001 (variant below) turns both toes into joints, 77 of 77 matched. The method flagged the problem itself (NOT RIGID on the feet).
2. Three extra joints at the top: `GLTF_created_0_rootJoint`, `Scene Root_0`, `Bip01_1`. These are unweighted bones above the pelvis. Rule: a body is ignored only if nothing below it controls a vertex; here the whole character is below them, so they stay as ancestors. They are real kinematic parents in the rig (Bip01_1 is the animation hip/centre bone: it carries the translation in the actions). My truth dropped them; Bip01_1 is arguably a correct root. Guess: a rigger would keep Bip01_1 and drop the two scene bones. (Root_79, a zero-weight leaf, was ignored correctly.)
3. Five wrong parents (clavicles under Neck_7, thighs and tail under Spine_3): my truth was wrong, not the method. Verified: these bones' pivots stay fixed only in the frame of the rig parent (residual 0.000 %); the thighs hang 25 units from the pelvis pivot. Revised truth gives 0 wrong parents. Neck_7 itself got "rig parent chain" evidence (weak, the strict pivot test found nobody) and the right parent anyway.

## Usability for a solver
- Everything a user wants to grab exists: 4 legs-and-wings-and-tail chains, head, jaw, spine, both arms, all 40 wing finger joints, tail 5, hind legs. Left and right come out the same (wing trees identical, feet both flagged).
- What the user would notice:
  - Three unweighted joints above the pelvis. A drag on the body moves the whole chain from rootJoint; harmless but the "root" is not the hips. Pulling the pelvis needs the translation of Bip01_1, which is a non-root joint (see below).
  - Toes cannot be posed (merged in the foot).
  - `kind` labels are wrong: neck bones labelled digit/end, head and clavicles "digit", wings "limb", tail "limb". Not scored; the solver should not use them here.
  - The tree follows the rig's own odd parenting (thighs on the first spine bone, clavicles on the neck base). That is what actually moves the mesh, so it is right for posing.
- Hand corrections to make it right: 2 (split the two toes out of the feet) + 1 (drop the two scene root joints, make Bip01_1 root) = 3. Counting only joints that a user must fix to pose the body: 2.

## Why the action frames fail (main finding)
- All 8 action frames fail, all random poses pass. I replayed the action with rotation only (copy of check.py, `scripts\check_rotonly.py`): action error drops to max 0.07 % (verified).
- Cause: the animation moves bones by translation, not only rotation: Bip01_1 up to 26 units (2.6 %), tail up to 7, thighs up to 5.6. The skeleton joints only rotate; only the root (here the zero-weight `rootJoint`) is free to translate. Keeping only the Bip01_1 translation reproduces the full error (7.9 % median, 18.8 % max); keeping only tail and thigh translation leaves 1.6 % max (verified, `exp_keep_*`).
- So this is "the tree has the wrong root for translation", not "rig stretches". The error is a property of the tree top: the free root is a dead scene bone and the real hip-translation bone is a normal child. With the pelvis or Bip01_1 as root this would likely be small (guess, not run).
- Random poses do not exercise this because check.py translates only parentless bones, and rootJoint is the only one.

## Expected failure cases from the method report
- 10 (height from largest extent): showed up. Height 1013 (wings) vs 498 character; tolerances scale with it, which probably also lets the toes (small) fall under the helper rule. Guess for the toes, the code path is verified.
- 8 (scale): armature scale 1, unit scale fine, not an issue (rig is large, 498 units).
- 9 (IK in check): not applicable, no IK.
- 4 (spinners merged as twist): not seen. 7 (big face): not seen; jaw detected as joint.
- Not seen: 1, 2, 3, 5, 6, 11.

## New failure cases
- A. Zero-weight scene/root bones above the real root are kept as joints, and the free root of check.py then is a dead bone. Real translation bones (hips/COM) end up below it, so animation frames fail.
- B. Small real joints (toe) swallowed by the helper rule when the character is small against its largest extent.
- C. Imported glTF bones: head/tail not chained; the method still worked because it uses measured pivots, not bone ends.

## Optional variant (one, not frozen)
- `PSK_OVERRIDE={"helper_mass":0.001}` on frozen derive.py (output `var_helper\`): derived joints 80, matched 77/77 (missing 0), extra 3, wrong parent 5 (original truth), bones correct 100 %. Check numbers almost the same (vertex mean 0.76 %). Generic threshold change, not name-based; it would need testing on sky/Jack/bird (helper rule gave less extras there, 21 extra without it on sky).
- Variant for the root (drop unweighted ancestors): not tried.

## Not checked
- Whether the rig can be driven by the fitted skeleton (other direction).
- The other 39 actions, only the assigned one's 8 frames.
- Whether the toe merge is caused by the height ratio (not tested by scaling).
- The `kind` labels and left/right consistency were only read, not scored.
- Variant on the other rigs.
- Timings rough (ten other testers running).

Files: `truth.json`, `truth_revised.json`, `skeleton.json/txt`, `check.json/txt`, `score.json`, `score_revised.json`, `logs\`, `scripts\`, `exp_rotonly\`, `exp_keep_*\`, `var_helper\`.
