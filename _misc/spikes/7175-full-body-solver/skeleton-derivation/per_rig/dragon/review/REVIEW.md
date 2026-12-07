# Review: dragon (frozen puppet-skeleton method)

Reviewer folder: `per_rig\dragon\review\`. Scripts in `scripts\`, logs in `logs\`. The rig file was never saved; frozen scripts unchanged
(sha256 matches FREEZE.txt). Variant skeletons below are hand edits of the frozen output, used only to test explanations with the frozen `check.py`.

## Corrected facts about the rig
- 81 bones, all deform, no constraints, no drivers, all quaternion, no locks. 2 meshes, 1863 vertices. 40 actions.
- **The dragon is about 238 units tall, not 498.** The rest pose lies on its side (glTF Y-up). The file stands it up with a static
  -90 deg X pose on the zero-weight bone `Root_79` (not keyed). With that pose: bbox 1013 (wingspan) x 498 (head to tail) x 238 (height), feet at z 0.1
  (`standing` log). 498 is the length. All "% of height" in both reports are % of 1013 = 4.3x the standing height.

## 1. Reproduction: holds
- Two fresh runs of frozen derive: `skeleton.json` byte-identical to each other and to the tester's. check.txt identical (except seconds).
  Score identical: 77 truth / 78 derived / 75 matched / 2 missing / 3 extra / 5 wrong parent / 97.4 % bones. Revised truth: 0 wrong parents.
- derive 246 evaluations, 3.5-3.6 s; check 68 evaluations, 0.3 s (rough, machine loaded).

## 2. The truth table: original holds, the revision is wrong
- Blind: plausible. inspect.log 15:10:32, truth.json 15:10:56, first derive output 15:11:04; sha256 7ffd6f8f... matches. Its note already lists the
  thigh/clavicle doubts that the tester later "resolved" against it.
- The 5 disputed parents (thighs and tail: pelvis vs Spine_3; clavicles: Spine3_6 vs Neck_7). This is the Biped export layout: the rig parents
  thighs/tail on the first spine bone and clavicles on the neck, and **every action carries location keys that pin them to the pelvis and chest**
  (`insp\inspect_anim.txt`, all 40 actions, every frame):
  - thigh/tail heads in the pelvis frame drift <= 0.71 units in 36 actions (<= 3.3 / 9.4 in the 4 land/takeoff actions);
    in the Spine_3 frame they drift up to 25 (thighs) and 74 (tail) units.
  - clavicle heads in the Spine3_6 frame drift <= 0.06 units; in the Neck_7 frame up to 4.1 units.
  - Location keys exist only on Bip01_1 (up to 281), tail (74), thighs (25), clavicles (4.1), Spine_3 (0.34).
- Test with the frozen check (Bip01_1 as root in both, to remove the root issue):

| tree | assigned action (batr) max | fly max | land max | idle max | random poses max |
|---|---|---|---|---|---|
| derived parents (`v1_root_bip01`) | 1.63 % | 9.11 % | 9.58 % | 1.13 % | 0.68 % |
| tester's original truth parents + toes (`v3_truth_tree`) | 0.005 % | 0.12 % | 0.29 % | 0.009 % | 7.26 % |

  The original truth tree carries the character's own animation almost exactly; the derived (rig-hierarchy) tree does not.
  It only wins on check.py's random poses, which rotate Spine_3 / Neck_7 with no counter-keys, i.e. poses the animators never made.
- Verdict: the tester's "verified, my truth was wrong" is circular. The 0.000 % residual came from derive's own rotation-only poses of the
  rig hierarchy, which can only confirm that hierarchy. The 5 wrong parents are real method errors for this character.
- My truth: `review\truth_reviewer.json` (sha256 7578d578...) = original joints and parents, reviewer note added. Score under it = original
  score. The revised truth biased the score **in the method's favour** (5 wrong parents hidden). Judgement call kept: Bip01_1 counted as an extra.
  It carries all root translation, so a rigger could make it the root; that would give 1 extra fewer, which is minor.

## 3. The tester's explanations of the misses
- Toes carried as helpers: **mechanism verified.** Area share 0.16 % < 0.6 % helper threshold, and the toe bone lies inside the foot bone's span.
  The toes are real joints: they rotate up to 74 deg against the foot (fly, land, flybreathefire; median over actions 5 deg).
  Splitting them (`v5_derived_toes`) drops the random-pose worst error from 0.68 % to 0.0001 %, so all random-pose error was the toes.
  The tester's guess that the inflated height lets the toes fall under the helper rule is **wrong**: the helper rule uses area share and
  bone-span containment only, never height (derive.py 738-765).
- 3 extra joints (rootJoint, Scene Root_0, Bip01_1): verified, unweighted ancestors kept because the whole body hangs below them.
- 5 wrong parents "truth wrong": **wrong**, see 2.
- Missed by the tester: `Root_79` is ignored with the reason "controls no vertex, nor does anything below it". That is false: in the rig it
  is the parent of everything and holds the file's -90 deg standing orientation. The measured tree hangs Scene Root_0 directly on rootJoint
  (same pivot), so no DoF is lost, but the reason text is wrong.
- Missed: 3 parents are not measured at all. Neck_7 and both Wing5 bones got "rig parent chain (pivot residual 900 %)". The bones are 6-9 units long, so
  under +-0.5 rad they move less than the 0.5 % x 1013 = 5 unit "informative" floor and every stage is skipped. The inflated height causes this.
  The tester mentions Neck_7 only.

## 4. Usability and hand corrections: partly
- What holds: every limb, wing finger, tail segment, head and jaw exists; left and right are identical.
- The correction count of 3 is too low. To pose this character like its animation: split 2 toes, re-root at Bip01_1 or the pelvis
  (drop 2 scene joints), and re-parent 5 joints (2 thighs, tail to the pelvis; 2 clavicles to Spine3_6). That makes **8** corrections.
- What a user notices first: the root pivot is a dead scene bone at the origin, on the ground under the hind feet, not the hips. Then bending the lower back
  (Spine_3) swings both hind legs and the whole tail with it, and bending the neck base moves both arms. The toes cannot be posed.

## 5. Check numbers: partly
- Random poses (+-0.1 to 0.35 rad, 40 % of bones) are fine for an FK rig, but tautological here. They are drawn in the same rotation-only
  parameterisation as derive's poses, so they only show that the tree equals the bone hierarchy. They cannot see the parent problem.
- No stretch (ratio ~0) and no bendy bones. The only NOT RIGID flags are the feet, from the merged toes. Nothing is "the rig stretches".
- Action frames: the tester's cause (root) is **verified** (`v1_root_bip01`: batr 18.8 % -> 1.63 % max, median 7.9 % -> 0.001 %). Two corrections:
  - The worst joints are the **wings** (Lwing10 18.9 %, Lwing5 rot err 87 deg), which carry no translation at all. Bip01_1 moves at most
    34 units (3.3 %) in the check frames. check.py fits each joint's rotation about the inherited (wrong) pivot, top-down, so a
    3.3 % root offset is amplified 5-6x along the 9-joint wing chain. The 7.9 % / 18.8 % figures are mostly a fit artifact on top of a 3.3 % root error.
  - The residual after the root fix is the tree being wrong (thighs/tail/clavicles), not stretch. It is 1.6 % in batr but 9-10 % in fly/land.
    The derived skeleton cannot carry this character's animation even with the root fixed. Frozen derived tree on fly / land / idle: 43 % / 34 % / 13.7 % max.
- In body-height terms (238) all numbers are 4.3x larger, e.g. the 0.2 % pivot tolerance is 0.85 % of the standing height.

## 6. Rig left as it was: partly
- Exact: pose channels, evaluated pose (max diff 0), action, action slot, NLA, custom properties, bone/pose-bone selection and hide,
  bone collections, active object/bone, mode, frame (`restore\restore_test.txt`, derive run in-process via runpy).
- Not restored: **object selection**. The 4 objects derive hides for speed (Object_87, Object_88, Mesh_80, Mesh_80_correction) come back
  deselected. check.py uses the same hide/unhide and has the same effect. The tester's "restore error 0.0" covers only the evaluated pose.

## 7. Missed by the tester
- The real height (238), the circular parent "verification", the wing-chain amplification in check.py, the height guess for the toes,
  Root_79's false ignore reason, the 3 unmeasured parents, lost object selection (all above).
- **Trivial case:** the derived tree differs from the rig's bone hierarchy in 0 parents (Root_79 collapsed, toes merged). Each of the 81 bones is its
  own rigid cluster. A naive baseline that copies the bone hierarchy (`baseline_rigtree\`) scores better than the method under the original truth:
  77/77 matched, 0 missing, 4 extra, 5 wrong parents, 100 % bones (method: 75, 2 missing, 3 extra, 5 wrong, 97.4 %).
- Variants are labelled as variants by the tester (helper_mass, exp_keep/rotonly check copies). None is presented as a frozen result.

## Corrected score line
| truth | derived | matched | missing | extra | wrong parent | bones right | recall |
|---|---|---|---|---|---|---|---|
| tester original = reviewer (77) | 78 | 75 | 2 (toes) | 3 | 5 (real) | 97.4 % | 97.4 % |
| tester revised (do not use) | 78 | 75 | 2 | 3 | 0 | 97.4 % | 97.4 % |

Check (frozen): random poses max 0.68 % of 1013 (toes); action frames 7.9 % median / 18.8 % max. Behind that: a 3.3 % root translation
(gone with Bip01_1 as root), then 1.6 % max from the wrong parents in batr (9-10 % in fly/land); the rest is check.py's chain amplification.

## Safe to rely on
- Frozen derive is deterministic and reproduces the tester's output byte for byte. Pose, action, slot and props are restored exactly.
- Mechanisms: toes lost by the helper rule (area < 0.6 %, inside the foot span); unweighted scene bones kept above the body; root translation
  on a non-root joint causes the action failure (root fix: 18.8 % -> 1.6 % on batr).
- No stretch or bendy bones; the random-pose error is the toes only.

## Do not rely on
- "0 wrong parents" / `truth_revised.json`, and the claim that the 5 parents were truth errors.
- "498 tall" and every % read as % of body height (it is % of the 1013 wingspan; the body is 238 tall).
- "3 hand corrections" (8 are needed); "with Bip01_1 as root the error would be small" holds for batr only (9-10 % in fly/land).
- 7.9 % / 18.8 % as the size of the skeleton's error (the wing errors are a check.py fit artifact).
- The toe/height explanation; "restore exact" for object selection.
- This rig as evidence that the measurement works: the method returned the bone hierarchy, and copying the hierarchy scores better.

## 8. What this rig teaches
The dragon is the clean FK case: all deform bones, no constraints, every bone its own body. Rotation-only probing of such a rig can only
return the bone hierarchy, and it did, with zero differences; copying the hierarchy scores better. But this rig shows that the bone hierarchy
is not the character's skeleton. Game rigs exported from 3ds Max Biped parent the thighs and tail on the first spine bone and the clavicles
on the neck. Their animation then uses translation keys to keep these pinned to the pelvis and chest, and the COM bone (Bip01) carries all root
translation below zero-weight scene bones. That knowledge lives only in the rig's own actions, which the method never looks at. The check's
random poses share the method's blind spot; only the action frames reveal it. A pivot test run on the rig's own action frames (when there are any) would have found
the pelvis/chest parents and the translating root. The rig also shows two more problems. "Height = largest extent" breaks on an imported rest pose
that lies on its side with spread wings (1013 vs 238); it loosens every tolerance and skips the pivot test for short bones. And check.py's top-down
fit inflates a single root error several-fold along long chains, so its worst-joint numbers mix "tree wrong" with fit artifact.
