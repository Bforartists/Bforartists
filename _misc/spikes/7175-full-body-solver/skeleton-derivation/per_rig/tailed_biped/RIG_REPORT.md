# Per-rig report: the tailed biped

## The rig in three lines
- A custom hand-built heavy biped with a long tail, 2 arms with 5 fingers each, 2 legs with a toe, ears, jaw, a full face rig.
- 383 bones, 192 with the deform flag (only 120 carry weight), one mesh (21,523 vertices), 111 drivers. Most deform bones copy a control or a tweak bone through COPY_TRANSFORMS / STRETCH_TO. The deform layer is hidden, the control layer is visible.
- Body 2.08 high, but the tail makes the largest extent 3.04. All "% of height" below use 3.04 (what the scripts use). Multiply by 1.46 for % of the body height.

## Blind truth
- File: `per_rig\tailed_biped\truth.json`, written from bone lists, weights and rest positions before any derive run. Never changed.
- sha256: `d308fc22e8ede2ff8fbe01a5f88bbef8f255062d7add3ca6bef0538f0a16e7b1`
- 59 joints: pelvis (root), 2 spine, neck, head (face collapsed in: eyes, ears, jaw, teeth, tongue, lips, cheeks, brows, lids, nose); per side shoulder, upper arm, forearm, hand, 15 finger joints (thumb + 4 fingers, 3 segments), thigh, shin, foot, toe; 8 tail joints on the pelvis.
- Judgement calls and doubts:
  - Two-piece limb bones (.001/.002) are one segment each (bendy halves).
  - The hand has no weighted bone. The joint "hand" is the zero-weight wrist bone, with the four palm bones as riders. Doubt: the palm bones fan a little by themselves.
  - Jaw and ears could be argued as joints. I put them in the head.
  - The pelvis bone is the root. The legs' own rig parent (a zero-weight base bone) is not the root.
- I do not think the truth is wrong in a way that changes the story. I made no revision.

## Score (frozen method, no overrides)

| truth joints | derived joints | matched | missing | extra | wrong parent | bones on right joint | joint recall |
|---|---|---|---|---|---|---|---|
| 59 | 56 | 36 | 23 | 20 | 0 | 44 / 122 = 36.1 % | 61.0 % |

Notes on the table:
- "wrong parent 0" is misleading. The score only counts parents of matched joints, and the broken parts (head, hand, legs) are matched through extras. See the explanation below for the real tree errors.
- The 122 truth bones include 57 weighted face and finger bones that the method ignored (57 "truth joint but derived ignored").
- Matching glitch: truth joint "head" matched the brow body, not `DEF.Head`, so `DEF.Head` is counted as extra.

## Check results (frozen check.py, 24 random poses)
- Cost: derive 246 evaluations, 14 s (rough, machine under load). check 52 evaluations, 2 s (rough). Restore error 0.0. Both runs finished with exit code 0, no timeout.
- Posing stages: visible (161 bones), free (119), all (383). All three moved 100 % of the surface.
- Joint error (% of 3.04 height): median over poses and joints 0.035 %. Worst joint median over poses 0.35 %. Max 5.4 %. 9 of 56 joints go over 1 % in their worst pose, 2 over 3 %.
- By pose size (median joint error): 0.07 % at 0.1 rad, 0.17 % at 0.2, 0.25 % at 0.35.
- Poses where any joint is over 1 %: 6 of 24. Over 3 %: 1 of 24.
- Vertex error: mean over all vertices and poses 0.12 %. Worst vertex per pose: median 1.06 %, worst pose 6.9 %, 99th percentile 4.9 %.
- Worst joints: right foot (5.4 %, up to 39 degrees rotation error), right shin (5.1 %), left foot (2.9 %), left shin (2.7 %), toes (1.2 %). These are the IK legs.
- Not rigid (flagged): head (STRETCH_TO, stretch 14 %), both upper arms, both thighs and shins (stretch 5.6 to 6.5 %), jaw, the two brow bodies, right forearm.
- The tail (8 joints) has 0.00 % error in every pose. It is a rigid chain.
- Ignored bones that stray: 32 ignored bones move more than 1 %. The worst are the unweighted FK foot and toe controls (up to 16 %). They carry no surface, so this does not matter for the mesh.

Stretch or wrong tree?
- Legs, head: the error comes from the rig stretching or bending (STRETCH_TO, IK). The tree there is right (pelvis > thigh > shin > foot > toe is derived, only the parent is a buttock bone, see below).
- Face, ears, palms, fingers: the error is small. The problem there is the tree, not the motion.

## The misses explained
Verified = read from `debug.json` or the bone data. Guess = reasoned, not tested.

1. Finger segments missing (23 missing joints: every .002 and .003, finger E, finger C on the right).
   - Verified: each finger segment carries 0.009 to 0.015 % of the surface (`skeleton.json` area share). The "lone tip" rule drops a single end chain under 0.15 %. All finger segments are below that.
   - Verified: with the threshold lowered to 0.005 % (a variant, below) all 23 come back and recall is 100 %.
   - Why some `.001` survived: they are 0.04 % but also under the limit. Guess: the rule runs once, when the `.001` still has a child, and only the leaf is dropped. That also explains left/right differences (finger C on the left survives, on the right it does not).
   - Also: the finger controls are visible bones with locked axes, and `.003` copies the rotation of `.002`. So the 3 segments never bend independently. Only a size rule, not a motion rule, dropped them.
2. Buttocks in the tree (2 extra joints, legs and tail hang off them).
   - What it is: two volume bones (28 weight each, no constraint) parented to the pelvis.
   - Verified (`debug.json`): for both thighs and the tail, the pivot stays fixed in the pelvis frame and in both buttock frames (residual 0.0). The script takes the nearest one, which is a buttock bone.
   - Result: left thigh under left buttock, right thigh under right buttock, and the whole tail under the RIGHT buttock only. Left and right differ.
3. Head and face tree is a mess (extras: lips, brow bodies, ears; `DEF.Head` shown as extra).
   - Verified: `DEF.Head` stays fixed in the neck frame, is right, and has nine children. But the eyes, ears, lips and brows have several zero-residual parent candidates (`DEF.Head`, teeth, brow mechanism bones). The "nearest" rule picks a brow mechanism bone (a non-deform zero-weight bone, but it still moves the DEF brow bone through COPY_ROTATION), so the ears and eyes hang from a brow body, which hangs from `MCH.EyeBrowMid.L`, which hangs from the head.
   - The right ear hangs from the left brow chain (`EyeBrowOut.R` under `EyeBrowOut.L`). Left and right fused in the tree.
   - Face parts that were ignored as "zero mass below" (lids, cheeks, nose, tongue, teeth) were correct to ignore: they ride on the head.
4. Hand: no hand joint, palms chained, forearm split on the left.
   - What it is: the wrist bone `MCH.Hand` has no weight and is not a deform bone. The method only sees the four weighted palm bones. Each palm bone fans slightly (a COPY_ROTATION of 26 % from a control), so they stay as four bodies.
   - Verified: the palms all pivot at the wrist, the tree picks one as the top (the one with a rig parent chain or more dependents) and nests the others under it (e.g. `Palm.002.L` > `Palm.001.L` > `Palm.003.L` > `Palm.004.L`). The fingers then hang from different palms.
   - Left forearm second half (`ArmB.L.002`) is an extra joint because it has children. Right `ArmB.R.002` was dropped as a lone tip. Same bone, different result (guess: same leaf-order effect as in 1).
   - Cause: a weighted but non-deform-flagged bone is not a problem here, the issue is that no weighted bone is the wrist.
5. Kind labels (not scored): spine labelled "wing", neck and head and all arm bones "digit", left leg "tail", right buttock "spine", last tail joint "head". The tree-shape guess fails when the root is the pelvis with a buttock level in between.
6. Things that went right:
   - Spine, neck, head, shoulders, arms, upper and lower halves of arms and legs (twist), feet, toes, 8 tail joints. The `.002` halves of arm and leg are carried as twist (4 bones). Hidden mechanism bones with no weight were ignored.
   - All 8 tail joints are in order and rigid.

## Usability judgement
Would a solver posing this skeleton give a sensible full body pose? Mostly yes for the big parts, no for the hands and head.
- Works: trunk, neck, head as one body, both arms to the wrist, both legs and feet, toes, tail (all 8 joints).
- A user would notice:
  - Hand: no clear hand joint. Four palm bones are stacked in a chain. Dragging a finger bends a palm chain. Three fingers per hand have one joint instead of three (thumb, 3 fingers have just the base), finger E (the pinky) cannot be grabbed at all, finger C on the right too.
  - Face: ears hang from eyebrow bodies, so dragging the head moves them correctly (they follow), but the ear chains and brow bodies show up as dozens of small joints to grab.
  - Tail and legs hang from buttock bones. The tail follows the right buttock only. With the buttocks being rigid on the pelvis in all tested poses, the pose is right, but the structure is odd: left and right differ.
  - Left forearm has two joints, the right has one.
- Hand corrections to make it right (frozen result):
  - Finger segments to add: 23 (each with its parent).
  - Merges: 2 buttocks into the pelvis (then legs and tail attach correctly), 6 palm bones into one hand (3 per side), 1 forearm half (left), 5 in the head (lip, three brow bodies, plus a re-parent of the ears). About 14 merges or re-parents.
  - Total: about 37, of which 23 are finger joints. Without the fingers: about 14.

## Expected failure cases from the method report
- Showed up: 10 (small features, absolute thresholds: fingers are 0.01 to 0.04 % of the surface each); 7 (big facial rig leaves many small joints); 9 (IK-heavy legs: the check shows 5 % error in the right foot, flagged as stretch); 5 (partly: stretchy bones, `rigid:false` on 11 joints).
- Method report said left/right can differ: yes (tail under the right buttock, the left forearm has two joints, finger C).
- Did not show up: 2 (mesh binding is a plain Armature modifier), 3 (no spider), 4 (no spinner), 6, 8 (scale 1), 11 (21k vertices: 14 s).
- New failure case: ties in the parent choice. When several bodies fit the pivot with residual 0.0 (pelvis, two buttock bones, brow mechanism bones), the "nearest member head" wins, and that is often a small volume or mechanism bone. The tree is then valid for motion but wrong as a skeleton.
- New failure case: a weighted hand with no weighted wrist bone. No hand joint exists, the palm bones become a chain.
- New failure case: the character's height is dominated by the tail (3.04 vs 2.08 body). Every threshold in % of height is then 1.46 times looser for the body. Fingers fall below the tip cutoff, and the pivot tolerance (0.2 % = 6 mm) is large next to a finger segment (1 % = 3 cm).

## Optional variants (copies of derive.py or the PSK_OVERRIDE env, run once each, not part of the frozen method)
Both are general (no names), scored with the same truth and the same check.

| variant | derived | matched | missing | extra | bones on right joint | check (vertex median pose max / joint median max) |
|---|---|---|---|---|---|---|
| frozen | 56 | 36 | 23 | 20 | 36.1 % | 1.06 % / 0.35 % |
| A: tip cutoff `min_mass_free` 0.15 % to 0.005 % | 83 | 59 | 0 | 24 | 54.9 % | joint errors unchanged (0.27 % median) |
| B: among parent candidates at residual 0, take the heaviest body within 4 % of height of the nearest, not the nearest | 48 | 35 | 24 | 13 | 41.0 % | 0.30 % median |
| A + B | 73 | 59 | 0 | 14 | 60.7 % | 0.28 % median |

- A alone brings back all 59 truth joints (recall 100 %) but adds more extras (lips, teeth, forearm halves).
- B alone removes the buttock parents (legs and tail go to the pelvis) and the brow mechanism parents (ears now under the head). It removes 7 extras but not the missing fingers.
- A + B: recall 100 %, 14 extras left (6 ear joints which my truth put in the head, 1 forearm half, 6 palm bones, 1 right forearm half). Legs and tail hang from the pelvis. The head joint is `DEF.Head` with ears as children.
- The check numbers for A+B are within noise of the frozen run. The variants change the tree, not the motion.
- Caution: B is not tested on the dev rigs. A lower tip cutoff might add hair or cloth joints on other rigs. Both are suggestions for a later version.
- The variant outputs are in `per_rig\tailed_biped\var_A`, `var_B`, `var_AB`. The code is in `scripts\derive_varB.py`.

## What I did not check
- The pivot of each palm bone against a real hand joint (my hand joint is a judgement).
- Whether the leaf-order effect (guess in 1 and 4) is the real reason for the left/right differences. I did not step through the tip rule.
- Why `DEF.Buttock` bodies never move away from the pelvis in the measurement. I only read the candidate table.
- Variants on the other rigs. Variant seeds (one run each).
- Whether the fitted skeleton can drive the rig. Shape keys and corrective drivers were not looked at (the rig has 111 drivers, they all passed the load check).
- Timings are rough: ten other testers ran at the same time.

## Files
- `truth.json`, `scripts\` (inspect.py, make_truth.py, probe.py, derive_varB.py, bones.txt), `out\` (frozen run: skeleton.json/txt, stats.json, check.json/txt, score.json, logs), `out_debug\` (same derive with --debug), `var_A`, `var_B`, `var_AB`, `res\`.
