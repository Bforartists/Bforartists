# Independent review: puppet skeleton derivation (method and development results)

Reviewer run on 2026-12-07, against the frozen scripts and the pruned rigs in `rigs\`. Nothing in `per_rig\` was opened.
All my scripts and raw outputs: `review_method\scripts\`, `review_method\runs\`, my truth tables in `review_method\truth\`.
The frozen files were never edited. Experiments that change the rig (visibility, Mirror, properties) do it in memory
through a wrapper that imports the frozen `derive.py` (`scripts\wrap_derive.py`). The within-reach check is a patched
copy of the frozen check (`scripts\make_check_reach.py` writes `check_reach.py`; it adds one posing step and changes nothing else).
Errors are in % of the character's height, as in the report.

## Verdict per check

| # | check | verdict |
|---|---|---|
| 1 | Reproduction, hashes, determinism | **holds** |
| 2 | Rule audit (no names, no generator branches) | **partly**: no names, but a real dependency on how the file was saved, and almost every threshold was tuned on these three rigs |
| 3 | Truth tables / my blind bird truth | **partly**: scores barely move under my truth, but two author truth tables contain errors |
| 4 | Fairness of `check.py` | **partly**: Jack's big errors come from unrealistic poses, not from the tree. The check cannot see extra joints or bendy bones |
| 5 | Causes of the reported weak spots | **partly wrong**: the bird's "no weight" claim is wrong (Mirror modifier). The other causes are confirmed, two with a different root cause |
| 6 | Rig left exactly as it was | **holds** |
| 7 | Cost | **partly**: the counts are right; the "vertex reading dominates" claim is wrong; the analysis grows with the square of the deform-bone count |

## 1. Reproduction (holds)

- SHA-256 of `code\derive.py`, `check.py`, `score.py` match `FREEZE.txt`. The working copies in `code\` are byte-identical.
- Rerun on the pruned copies in `rigs\` (`runs\run1`, `runs\run2`): skeleton structure (joints, parents, bones, roles, kinds, ignored bones)
  is **identical** to `dev\` for all three rigs, and `score.json` gives exactly the reported numbers (sky 31/50/31/0/19/4, 68.9 %;
  Jack 52/48/40/12/8/2, 69.0 %; bird 36/30/23/13/7/4, 54.5 %).
- Check numbers for Jack and bird match the report to the last digit. Sky differs slightly: the pruned sky has the same meshes and vertex counts,
  but its raw extent is 1.314 instead of 1.257 (an object transform differs between the files). All sky percentages shift by that 4.5 %
  (worst joint median 1.28 vs 1.34 %, vertex 2.95 / 10.68 vs 3.08 / 11.16 %); the counts (8 of 50, 6 of 26) are the same.
- Two runs per rig give identical skeletons and identical check numbers: deterministic.

## 2. Rule audit (partly)

**Names.** I read every line of `derive.py`. Names are only used to look things up: vertex group name to bone (this is how Blender's
Armature modifier binds), `parent_bone`, IK `subtarget`/`pole_subtarget`, and driver paths `pose.bones["..."]`. There are no prefixes,
no `DEF`/`ORG`/`MCH`, no collection names, no custom property names and no per-generator branches. **Holds.**

**Indirect dependencies on how the file was saved** (these are real):
- *Bone visibility* (`bone.hide`, collection `is_visible_effectively`) selects the "visible" stage, which is the primary stage on Jack and the bird.
  It is UI state, not structure. Measured in memory, nothing else changed (`runs\var`):
  - sky was saved with only the 8 scarf bones visible, so its result actually comes from the "free" stage. Showing the animator collections: same 50 joints, wrong parents 4 to 6.
  - bird was saved with "FK Controls" hidden. Showing them: **30 to 43 joints**, extras 7 to 21, matched 23 to 22. With the Mirror fix (section 5) as well: **69 joints, 41 extras**.
  - Jack: 48 joints in every case; wrong parents 2 to 0 with all collections shown.
- *Custom properties are not reset* (IK/FK switches, stretch). Jack in FK mode: same joints, wrong parents 2 to 0.
- The 60 % "primary stage" test is met by any visible root control (root moves 100 % of the surface on Jack and the bird). It does not measure whether the limbs were articulated.
- *Binding* comes from the base mesh. Modifiers before the Armature modifier (Mirror, Mask) are not seen, nor are other deformers (bendy-bone
  curvature, Lattice, Mesh Deform). Hidden meshes count fully toward mass and height (bird: 130k of 136k vertices are hidden feather meshes).
  Weights on non-deform bones would count, though Blender ignores them at deform time.
- "Height" is the largest extent of all bound meshes at rest. On the bird it is 0.245 (0.163 for the visible meshes, per the manifest) and becomes
  0.339 (the wing span) once the Mirror half is seen, so every threshold shifts by 38 %.

Is visibility fair evidence? As a proxy for "what an animator moves" it is reasonable. But the bird shows the result depends on which
collections happened to be shown at save time. It must not decide structure on its own.

**Thresholds** (all in `P` unless noted; "tuned" = the report or the variant table shows it was set on these rigs):

| threshold | value | origin |
|---|---|---|
| poses per stage / rot / loc / bone chance | 40 / 0.5 rad / 1 % h / 0.6 | 40 tuned (bird noisier at 20); others not justified |
| percentile over poses | 85 | tuned (bird, IK stretch) |
| rigid_pos / rigid_ang | 0.2 % h / 1.5 deg | **never active**: 0 merges on all three rigs (clusters = candidates: 52, 71, 86) |
| pivot_tol / pivot_tol2 (loose) | 0.2 % / 0.75 % h | loose tuned (bird 16 to 23 matched) |
| informative motion | 0.5 % h | not justified |
| twist_swing / twist_min / twist_mass | 0.06 rad / 0.02 / 3 % | tuned (Jack 17 extras without) |
| twist position/fraction (code) | tpar -0.1..1.25; t 0.03..0.97, res 0.04 | hard-coded, not justified |
| helper_mass + containment | 0.6 % area; lateral 0.75, t -0.25..1.1 | tuned (sky, bird) |
| fan_count / fan_mass | 7 / 0.4 % | tuned to bird feathers |
| min_mass_free (lone tips) | 0.15 % | tuned; sits inside Jack's fingertip range (below) |
| zero_mass / mass_eps | 1e-4 / 1e-5 | not justified |
| min_moved (primary stage) | 60 % | tuned (sky visible = 6 %) |
| stage move test (code) | 0.5 % h | hard-coded |
| `rigid` flag (code) | stretch < 2 %, rider < 0.5 % h, bbone <= 1 | not scored |
| kind (code) | +-1 joint, 35 % length, 0.4-2.5x mass, wing >= 6 ignored, tail dot < 0.3 | not scored |

With three rigs and more than 20 tuned values, the development scores are in-sample.

**The "rigid bodies" step does nothing on any development rig.** Two bones merge only if they stay together in every stage, and the
"all" stage rotates every bone, deform bones included. So nothing ever merges. Each deform bone becomes its own body, and the skeleton
is "deform bones minus the twist/helper/fan/tip/zero-weight rules". The pose evidence acts only through the parent (pivot) test.

## 3. Truth tables and my bird judgement (partly)

My bird tree (`truth\bird_A_core.json`, from bone positions, rig parenting and the weights after Mirror): body, chest, neck, head, tail 1-4;
per side wing1, wing2; thigh, shin, foot, 4 toes x 2. Two differences from the author:
- **No "wing3".** The wing has two bone segments, and Wing2 reaches the tip. `DEF-Wing_Feathers` is a stretchy bendy bone. Its head sits behind the
  shoulder, on Wing1's frame (rig parent `ORG-Wing1`), and its tail is blended along the wing. It is a deformation helper riding on wing1, not a joint.
- Variant B (`bird_B_face.json`) keeps jaw (`Beak_Lower`) and both eyes as joints, which a puppet needs in order to open and aim them.

| bird, same derived skeleton | truth J | matched | missing | extra | wrong P | bones right | recall |
|---|---|---|---|---|---|---|---|
| author truth | 36 | 23 | 13 | 7 | 4 | 54.5 % | 63.9 % |
| my truth A (core) | 34 | 21 | 13 | 9 | 2 | 50.0 % | 61.8 % |
| my truth B (with face) | 37 | 24 | 13 | 6 | 2 | 54.5 % | 64.9 % |

The truth choice moves the bird by only a few points. The Mirror bug (section 5) moves it far more.
Errors in the author's other truth tables:
- **sky**: the truth puts fingers2 under the hand. In the rig fingers2 is a child of fingers1, and its head is fingers1's tail. Corrected: **2 wrong parents, not 4**.
- **Jack**: the truth contains 6 ring-finger joints (and `palm.03`) that carry **no weight at all**. No weight-based method can find them.
  Corrected (`truth\jack_noring.json`): 46 truth joints, recall **87.0 %** (40/46), bones on the right joint **77.8 %**. The 6 left missing are the fingertips (section 5).
- `score.py` matches greedily by bone overlap. A 2-bone derived joint (`Beak_Lower`+`Beak_Upper`) takes the truth "head" before `DEF-Head`, which is then counted as extra.

## 4. Is check.py fair? (partly)

**What it tests**: whether a rigid tree with fixed offsets can reproduce the *bone matrices* of the deform bones, for poses drawn the same way
the derivation draws them (it reads the primary stage from `skeleton.json`). Limits:
- It is not independent evidence: same posing stage, same kind of generator, same save-state dependency.
- It cannot penalise extra joints. One joint per deform bone fits almost perfectly. Sky with 50 joints: 8 of 50 joints over 1 %. The
  hand-made 31-joint truth tree on the same poses: 13 of 31.
- Its vertex error skins both target and fit with whole-bone matrices. Bendy-bone curvature, lattices and correctives are on neither side,
  so the deformation a rigid joint loses there is invisible.
- In Jack, the hand and foot IK controls are never translated. The translated set is the IK constraints' subtargets, which in this rig are
  hidden `MCH` bones; only the poles and the root move. `hand_ik`/`foot_ik` are only rotated. Rotating the torso, chest or shoulders then pulls
  the arm up to **2.0x its rest length** (left 1.59x). No animator would make such poses.

**Jack: stretch or wrong parent?** Two experiments.
1. The author's hand-made tree, fitted on the same poses (`runs\truthfit`), gives the same errors as the derived tree. Median of the per-joint
   worst error at 0.35 rad: 17.36 vs 17.46 %. Worst vertex: 31.8 vs 32.0 %. The tree is not the cause.
2. Per pose, the hand-joint error tracks how far the hand lies beyond the arm's rest length (correlation 1.00 for both arms, 0.85-0.95 for the legs).
   Poses where the hand overshoots by more than 0.5 % h: median error 4.0-6.0 %. All other poses: 0.17-0.36 %.

**Within reach** (`runs\reach_*`): after the random pose, each active IK target is moved through its nearest posable control to 55-90 % of its chain length.

| rig / tree | joints > 1 % (worst pose) | poses with a joint > 3 % | worst-pose joint error by amp 0.10/0.20/0.35 | vertex median / worst / mean |
|---|---|---|---|---|
| Jack derived, frozen check | 36 of 48 | 10 of 24 | 1.45 / 5.03 / 17.46 | 2.68 / 31.95 / 1.40 |
| Jack derived, within reach | **9 of 48** | **0 of 24** | **0.51 / 0.52 / 0.70** | **1.92 / 3.48 / 0.28** |
| Jack truth tree, within reach | 8 of 52 | 0 of 24 | 0.44 / 0.52 / 0.65 | 1.56 / 3.48 / 0.30 |
| bird derived, frozen / within reach | 20 / 17 of 30 | 8 / 8 of 24 | 0.68/0.99/1.84 vs 0.68/0.87/0.84 | 3.04 / 9.79 / 0.17 both |
| sky derived, frozen / within reach | 8 of 50 both | 6 of 26 both | 0.00 all | 2.95 / 10.68 / 0.13 both |

Jack's tree carries the rig within about 1 % once the poses are realistic. What is left is the legs, up to 3 %.
The bird's worst joints are the bendy feather and Wing_Feathers bones (6.3 %), which stay the same. Sky is unchanged: its arms are in FK mode,
and its worst joints are the feet (instep/toes, 4.5-6.6 %). I did not find the cause of those.

## 5. The reported weak spots (partly wrong)

- **Bird, right shin/foot/toes "carry no weight": wrong.** `GEO-bird_feet` has Mirror before Armature (981 to 1962 vertices). After the Mirror,
  `Foot.R` has 235 weighted vertices, `Knee.R` 137 and the toes 95-159 each, exactly like the left side. `derive.py` reads the base mesh, where the
  `.R` groups are empty. The left feathers are the same story the other way round (`GEO-bird_wings`: Mask, then Mirror, base side = right).
  That explains the left/right asymmetry. Run with the pre-armature modifiers applied in memory (`runs\var\bird_mirror`): matched 23 to **30**,
  missing 13 to 6, bones on the right joint 54.5 to **70.5 %**, recall 63.9 to **83.3 %**. Extras go 7 to 15 (now both sides' feather
  and Wing_Fold bones). `check.py` has the same base-mesh blind spot.
- **Bird, Wing_Feathers on the chest: confirmed, cause differs.** Its `parent_evidence` is "attached to nearest joint (no measured parent)".
  No pivot passed. In the saved file the FK wing controls are hidden, so the visible stage barely articulates the wing. In the free and all
  stages, `ORG-Wing1` (which carries Wing_Feathers) and `FK-Wing1` (which aims DEF-Wing1) are rotated independently, my reading of why no
  pivot holds there. With "FK Controls" shown, Wing_Feathers hangs on **wing1** by a measured pivot (residual 0.000 %), which is what I consider right.
  Wing1 itself then loses its measured parent and falls back to the nearest joint.
- **Bird toe tips missing: confirmed, plus a logic flaw.** The tips carry 0.061-0.070 % of the area, under 0.15 %. The bases are lighter still
  (0.018-0.050 %) but are kept. The lone-tip rule treats every body as the start of a chain, so the last segment of any light digit is cut
  even when the digit has look-alike siblings.
- **Jack, missing fingertips: confirmed, threshold on a knife edge.** Area shares: thumb.03 0.145 %, middle.03 0.138 %, pinky.03 0.127 % (cut),
  index.03 0.177 % (kept). The cut-off is 0.15 %. These tips carry 38-70 weighted vertices each, as many as the other segments.
  The ring finger carries no weight (confirmed).
- **Jack, right leg labelled "tail": confirmed, the root cause is upstream.** `DEF-pelvis.L`, `DEF-pelvis.R` and `DEF-spine` have a pivot residual
  of 0.0 against each other: in animator poses they are one rigid piece. They never merge because the "all" stage rotates them separately. The
  co-pivot ordering then makes pelvis.R the root (index tie-break), thigh.R hangs alone under it with no twin, and the classifier calls it a tail.
- **Sky, 19 extra joints: confirmed, but they are not noise.** The extras are 7 scarf bones, 2 eyes, and per hand hand_middle (no weight),
  hand_middle.cup, fingers1.cup, fingers2.cup and forearm_cap. Each has a measured pivot (residual about 1e-7), so each really articulates.
  The cups follow a visible "cup" control. They escape the helper rule by containment, sometimes narrowly: the eye sits 0.105 from the head axis
  against a limit of 0.101. The method has no notion of primary versus secondary articulation.
- **Sky, fingers under the forearm (the 2 real wrong parents):** the zero-weight `hand_middle` shares the wrist pivot with the hand. The
  "co-pivoted means siblings" rule puts it next to the hand instead of under it, so the fingers no longer follow the hand.

## 6. Rig left as it was (holds)

`scripts\wrap_derive.py --audit` snapshots 438 (sky) to 1639 (bird) items before and after `derive()` and compares them:
pose channels, rotation modes, custom properties, constraint mute and influence, IK stretch, bone hide and selection, active bone,
bone-collection visibility, object hide/select/matrix, modifier switches, collection flags, action, action slot, NLA, drivers, frame, mode
(the bird is saved in Pose Mode), plus hashes of the evaluated pose and of every visible deformed mesh. **0 differences** on all three rigs,
both from the saved state and from a non-rest start (random control pose, bones selected, active bone, a custom property changed, frame moved).
The derived skeleton is also independent of the starting pose. Not covered: the UI undo stack, and physics caches that a visibility toggle might reset.

## 7. Cost (partly)

| rig | bones / deform | derive evaluations / seconds | check evaluations / seconds | within-reach check |
|---|---|---|---|---|
| sky | 151 / 52 | 246 / 1.8-1.9 | 56 / 0.3 | 200 / 0.5 |
| Jack | 346 / 71 | 246 / 3.5-3.9 | 52 / 0.4 | 196 / 0.6 |
| bird | 759 / 86 | 246 / 8.9-10.0 | 52 / 3.5-4.2 | 196 / 5-6 |

The evaluation count is fixed (3 x 40 x 2 + 6). On the bird, the profiler puts reading 136k vertices at **0.75 s of 11 s**, not "6-7 s of 9 s".
The time goes to evaluations (2.7 s), the Python pose reset over 759 bones x 120 poses (2.3 s) and the pair analysis (percentiles and transforms, 3.8 s).
Scaling (synthetic rigs built in memory, every deform bone with 2 helper children, `runs\scale`):

| deform bones / all bones | 56 / 168 | 105 / 315 | 210 / 630 | 420 / 1260 | 700 / 2100 |
|---|---|---|---|---|---|
| derive seconds (246 evaluations) | 2.7 | 9.9 | 33.4 | 128 | **345** |
| joints found (every deform bone is a real joint here) | 56 | 105 | 210 | 420 | **500** |

At 700 deform bones, all 200 leg-tip bones are dropped as "lone end bone". Each bone's area share is 1/700 = 0.143 %, under the 0.15 % cut.
The same leg loses its foot on a longer creature: area-share thresholds depend on how many bones share the surface.

The cost is in the pairwise pivot and rigidity loops over deform bones (numpy calls per pair, per stage). It grows with the square
of the deform-bone count: doubling 210 to 420 deform bones took 33 to 128 s. At 420 deform bones, evaluating poses was 0.7 s of that and
the Python tree rules about 5 s. On a real 2000-bone rig, the per-update evaluation (bird: about 0.04 s for 759 bones) adds roughly
246 x 0.1 s = 25 s. The derivation is then limited by its deform-bone count: a few minutes from about 500 deform bones up.
That is fine for a one-time bake, but not for an interactive step.

## 8. Judgement

Pose evidence is the right *kind* of evidence for parents and pivots. "Does the child's pivot stay fixed in the parent's frame under
evaluated poses" sees through constraint networks of any generator, and here it gives exact pivots (residuals around 1e-7). It is also
clean (exact restore) and deterministic. As implemented, the method is **not yet a sound base**. Its three structural weaknesses:
1. **What gets posed decides the answer, and nothing principled chooses it.** The visible stage depends on saved UI state (bird 30 to 43 joints).
   The free and all stages tear mechanisms. Because rigidity has to hold in every stage, the tearing stage vetoes all grouping (0 merges on
   all rigs, Jack's pelvis split, bird wing pivots lost).
2. **The binding and the scale are read from the wrong place.** The base mesh instead of the mesh the Armature modifier receives
   (bird right leg lost), hidden helper meshes in mass and height, and "height" = largest extent (shifts 38 % on the bird).
   All thresholds are fractions of that height or of area.
3. **Joint or not is decided by area thresholds and tree-shape rules, with no symmetry and no primary/secondary notion.** Fingertips and toe
   tips fall either side of 0.15 %, and on a 700-bone centipede every foot falls under it. Scarf, cups and eyes become body joints. Co-pivoted children become siblings. Left and right are judged separately.

Tunable, not structural: the individual thresholds, the kind labels, the percentile.

**What I would change first:** read weights from the mesh as it reaches the Armature modifier (and skip non-deform bones). It is cheap
and recovers 7 bird joints. Next, replace "rigid in every stage" with "rigid in the stages that do not tear the rig". Detect tearing directly:
in a valid pose, bones adjacent at rest stay adjacent and the deform bones' chain lengths do not change. Then pose animator controls
within reach (IK targets moved through their controls), and vote left against right.

**Pose evidence versus rest positions, constraints and weights.** Use each for what it is good at. Weights (after the modifiers before the Armature)
tell which bones matter, and shared vertices tell which bones are neighbours. Rest heads give candidate pivots without posing. Constraints and the
rig hierarchy are generator-specific (CloudRig's and Rigify's deform bones form parallel hierarchies, so the rig-parent fallback found
nothing on the bird); they are useful only as weak tie-breakers. Motion under realistic poses is the only one of the four that says what moves
relative to what, so it should decide grouping and parenting. But it is only as good as the poses, and in this version the poses are the weakest part.

## Safe to rely on

- The frozen scripts are what was run; results are deterministic and reproduce from the pruned rigs.
- Deriving leaves the rig exactly as it was (0 differences over up to 1639 state items, evaluated mesh included).
- No bone names, add-on properties or per-generator branches decide structure.
- Pivot positions and the parent test where a pivot was measured (residuals around 1e-7); on Jack, the derived tree carries the rig within
  about 1 % once poses keep IK limbs within reach, the same as a hand-made tree.
- The cost figures for these sizes: 246 evaluations, 2-10 s per rig.

## Do not rely on

- The bird results, the "right leg has no weight" explanation and the left/right feather asymmetry: all come from not seeing the Mirror modifier.
- Any result whose primary stage is "visible" being a property of the rig: it depends on which bone collections were shown when the file was saved.
- The "rigid bodies" grouping: it merged nothing on any rig.
- Fingertip, toe-tip, helper and fan decisions near their thresholds (fingertips at 0.127-0.177 % around a 0.15 % cut). On a synthetic
  centipede with 700 deform bones, every leg's last segment is dropped, because area shares shrink as bones are added.
- The development scores as estimates for new rigs: the thresholds were tuned on these rigs and two truth tables have errors (sky 2 of 4 wrong
  parents are truth errors; Jack recall is 87 %, not 77 %).
- `check.py` as proof of structure: it shares the derivation's poses, does not penalise extra joints, ignores bendy bones in the vertex
  error, and its large Jack errors come from overstretched arms (up to 2.0x), not from the tree.
- The report's cost explanation (vertex reading is 0.75 s of 11 s on the bird) and any extrapolation to large rigs beyond the measured scaling.
