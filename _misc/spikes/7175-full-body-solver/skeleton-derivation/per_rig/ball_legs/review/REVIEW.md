# Review: ball_legs (tester report RIG_REPORT.md)

Everything below was rerun or measured by me. Folders: `out1`, `out2` (frozen reruns), `exp\<name>` (experiments, each with
derive/check/score), `scripts\`, `logs\`. Experiments use a copy `scripts\derive_exp.py` (env switches; with no switch its
skeleton.json is byte-identical to the frozen one) or hand-edited copies of the frozen skeleton.json checked with the frozen check.py.
None of them is a result of the frozen method.

## 1. Reproduction: holds
- Frozen derive, check and score rerun twice. skeleton.json, skeleton.txt and score.json are byte-identical to the tester's.
  check.json differs only in `seconds` (0.11 vs 0.12). Run 1 and run 2 are identical. Restore error 0.0.
- Score: 9 truth / 16 derived / 9 matched / 0 missing / 7 extra / 2 wrong parent / bones 9/18 = 50.0 %. Same as reported.

## 2. Truth table: holds, one small fix
- sha256 `7bbbd71c...f37c` matches. truth.json (15:10:44.7) is older than skeleton.json (15:10:45.6). The gap is one second,
  so the time stamps only prove the order. The content is the better evidence: it disagrees with the output exactly where that
  costs the score (one torso joint, feet under the shin, DEF_foot listed), so it was not fitted to the result.
- The tree is fair. I checked the rig: the six DEF-torso bones are squash handles under `torso.squash` (volume bones, ride on
  the body), legs hang from `leg_master` under `torso_assistant`, the shin cap is a helper with Copy Scale, toe is a digit.
- One disagreement: `DEF_foot.L/R` have no deform flag and no weight (mechanism bones, like the IK/FK bones the tester left
  out). No derivation can place them, so they only lower bones % (2 of 18). `truth_reviewer.json` drops them; nothing else changes.
- Bias: slightly against the method (bones 50.0 % instead of 56.3 %). Joints and parents are not affected.

## 3. The tester's explanations
| claim | verdict | evidence |
|---|---|---|
| Feet on the torso because the foot bone is reversed and the pivot test only looks at heads | **wrong as the cause** | `exp\v1_tails`: tails added as pivot candidates, tree unchanged. The instep tail (ankle) has a residual of 2.63 % h in the shin frame. |
| (real cause, part 1) | verified | The ankle *is* fixed in the shin frame (spread 0.000 % over 40 poses), but 2.6 % h beyond the shin tail (t = 1.11). The shin's Stretch To has a stale rest length (0.2018 vs bone length 0.1816), so DEF_shin is scaled 0.9 even at rest (its tail sits 1.8 cm above the ankle, `logs\probe_ankle.log`). No head or tail is the pivot. Solving for the fixed point would find it. |
| (real cause, part 2) | verified | The fallback attaches orphans only into the root's *measured* subtree, computed once (derive.py 814-829). Here that subtree is the root alone, so every orphan (feet, thighs, 5 torso bones) goes to the root. It is not "nearest joint". In `exp\v6` (ball controls not posed) the thighs are measured under the root and the same fallback then puts the feet under the shin cap: 0 wrong parents. |
| Feet errors 41-43 % come from "posed about the wrong point" | **mostly wrong** | Feet re-parented to the shin, pivot left at the ball: worst 10.3 %. Pivot moved to the ankle: 7.6 %. The parent accounts for about 33 of the 43 points, the pivot point for about 3. |
| Torso bones split because no scale is posed | **wrong** | `exp\v2_scale` (random scale on every posed bone): still 16 clusters. The DEF-torso bones are visible and unconstrained, so each one is rotated on its own in all three stages. `exp\v3` (these six not posed): they merge into one torso joint (bones 14/16 under my truth). |
| Shin caps stay joints because they exceed the helper limit | **wrong** | Cap mass is 0.52 % of area, under the 0.6 % limit. The cap reaches to t = 1.2 of the shin, outside `contain_t_hi` 1.1. `exp\v4` (helper_mass 5 %): no change. `exp\v5` (contain_t_hi 1.3): both caps become helpers. |
| Thighs unparented because the legs come from FK/IK chains rooted at `master` | **wrong** | The chains hang from `leg_master` under `torso_assistant`. The hip is not fixed in any deform body because `torso.squash` (visible) and the handles move the ball relative to `torso_assistant`. `exp\v6` (those 7 bones not posed): both thighs get a measured pivot on the torso. |
| Torso extras labelled `limb` by the look-alike rule | plausible | Not tested. Five similar one-joint chains from the root fit the rule. |

## 4. Usability and correction count: partly
- 9 corrections is right: 2 feet re-parented to the shin with the pivot moved to the ankle, 5 torso merges, 2 cap merges.
- "Only the 2 foot fixes are essential" is **wrong**. The five extra torso joints carry about 50 % of the measured surface
  (the root carries 12 %). They are labelled limbs and pivot on the ball surface, so a drag on the ball would bend half of it
  about a surface point. Check with only the feet fixed: torso joints still 11-23 %, worst vertex 31.9 %, 16 of 24 poses over 3 %.
  With the torso merged as well: 2.5 %. **Essential: 7** (feet 2, torso 5). The caps are cosmetic (same 5 % error either way).
- First thing a user notices: grabbing a foot does not move the leg, and bending a knee leaves the foot behind at the ankle,
  because the foot hangs on the ball. Next: grabbing the top or side of the ball bends that patch instead of moving the ball.
- Left and right have the same structure. Under the correct tree the right foot errs more (7.6 vs 4.6 %) because the rig itself
  differs: the right Stretch To targets `ankle.R` (left targets `IK_ankle.L`) and `IK_instep.R` has inherit scale NONE_LEGACY.

## 5. Check numbers: separating rig motion from tree errors
The check poses the 30 visible bones: the 6 squash handles, `torso.squash`, IK feet (moved 2 % h), poles, instep rolls, toes.
FK bones have no effect (IK = 1.0). Rotating squash handles ±0.35 rad is unusual for an animator but within the rig. Stretchy
shins are a feature of this rig. Frozen check on hand-corrected trees (`exp\fix_*`):

| tree | joints | typical joint | worst joint | poses >3 % | vertex worst pose median / worst / mean |
|---|---|---|---|---|---|
| frozen derived | 16 | 1.49 % | 43.5 % | 22/24 | 15.6 / 50.9 / 3.96 % |
| feet fixed only | 16 | 0.51 % | 22.7 % | 16/24 | 6.0 / 31.9 / 1.73 % |
| torso merged only | 11 | 2.39 % | 43.1 % | 19/24 | 12.5 / 50.6 / 2.75 % |
| truth tree, foot pivot at ball | 9 | 1.50 % | 10.3 % | 13/24 | 5.4 / 20.8 / 1.09 % |
| truth tree, foot pivot at ankle | 9 | 0.56 % | 7.6 % | 9/24 | 3.7 / 10.8 / 0.79 % |

- Tree errors: feet and toes 41-43 % and torso extras 11-23 % (verified above). The tester's "wrong tree" label was right for
  both but unverified for the torso. It now is.
- Rig motion, left over under the correct tree: ball 2.5 % (handles rotated on their own), thighs 3.4-3.8 % (`torso.squash` moves
  the ball against the hips), shins 4.5-5.0 % (stretchy IK shin, unchanged by any tree fix), feet 4.6-7.6 %, toes 2.4-4.9 %.
- Rotation errors (median 71°, max 179°) are tree effects. Under the correct tree: median 17°, max 51°.
- The root's NOT RIGID flag (stretch 13 %) is not squash. It comes from the fallback-attached children, whose pivots are not fixed
  in the root. In `exp\v3` the flag stays at 11.6 % (feet, thighs still orphans).

## 6. Rig left as it was: holds
`scripts\restore_test.py` runs frozen `derive()` in-process and compares before/after across 206 keys: pose transforms, rotation
modes, custom properties (`IK`, `Master / Torso / Foot`), constraint mute/influence/enabled, driver mute/validity, bone and
pose-bone select/hide, bone collection visibility, object hide/select/matrix, mode, active object, frame, action/NLA. **0 differences**,
evaluated pose diff 0.0. The hidden cage stays hidden.

## 7. What the tester missed or got wrong
- Vertex count: 1434 is not "the cage". It is the cage (738) plus the five leg meshes (696). The method does not see `GEO-Ball`
  (3010 base vertices, 68 % of 4444), not "3 of 4".
- Mesh Deform: the ball is bound (`is_bound` True) and follows the cage (test pose: ball moved 0.095, cage 0.097). Ball vertices
  lie a median 1.6 cm (2 % h, max 4.6 %) from the nearest cage vertex. For structure the cage is a faithful proxy, since it carries
  the same six bone weights the ball gets. Check vertex errors are measured on the cage, slightly outside the visible surface.
  What it implies: masses are cage areas (the root choice was a near tie, Bottom 0.1161 vs Top 0.1160 of area), and a posing mode
  could not map a click on the visible ball to a joint without reading the Mesh Deform binding. The script ran only because the
  cage has an Armature modifier. A cage bound any other way would hit the report's case 2.
- Failure-case mapping: case 6 did not show up as written (scale is not involved, see v2). Case 4 (spinners) does not apply to
  the caps (containment rule). The reversed-bone "new failure case" is not the cause. The real new cases: a pivot fixed off every
  bone end (stale Stretch To), deform bones that are themselves animator handles, and the root-only fallback.
- The check poses the deform handles directly. The tester did not note that this is where the torso error comes from.
- No variant was passed off as a frozen result. The cost numbers hold (246 evaluations, 0.3 s; check 52, 0.1 s).

## Corrected score line
- Tester's truth: 9 / 16 / 9 matched / 0 missing / 7 extra / 2 wrong parent / bones 9/18 = 50.0 % / recall 100 % / precision 56.3 %. Unchanged.
- Reviewer truth (`truth_reviewer.json`): same except bones 9/16 = 56.3 %.
- Hand corrections 9, of which **7 essential** (not 2).

## Safe to rely on
- The reproduction, determinism, cost and 0.0 restore error (also verified bone by bone, 206 keys).
- The score numbers and the list of extras and wrong parents.
- Usability: feet hang on the torso, so legs cannot bend at the ankle. 9 corrections in total.
- Shins are flagged NOT RIGID for a real reason (stretchy IK shins). Their 5 % check error is the rig, not the tree.

## Do not rely on
- The reversed bone / heads-only explanation for the feet (tails do not help; stale stretch scale plus the root-only fallback do).
- "No scale posed" for the torso split (independently posed visible handles), "above the helper limit" for the caps
  (containment), "chains rooted at master" for the thighs (`torso.squash` moves the ball against the hips).
- "Only 2 corrections essential" and "torso extras are no harm" (they carry half the ball; the check confirms 11-23 % errors).
- "Feet posed about the wrong point" as the source of the 43 % (the wrong parent is about 33 of the 43 points).
- "Method sees only the cage, 3 of 4 vertices unseen" (it sees cage + legs; 68 % unseen).

## 8. What this rig teaches
The method measures what the rig allows, not what the character is. Here the deform bones of the body are themselves visible
handles, and a squash control moves the whole ball against the hips. Rotation evidence therefore splits one body into six and
finds no hip pivot. It cannot tell a deformer handle from a limb, and no amount of scale posing changes that (v2). Second,
the pivot test checks rest heads only. That is weaker than it looks: a joint can be perfectly fixed in the parent frame without
lying on any bone end (a stale Stretch To rest length puts the ankle 2.6 % h past the shin tail). Solving for the fixed point
would be robust where adding tails is not. Third, one missing measurement high in the tree (the hips) cascades: the orphan
fallback only searches the root's measured subtree, so feet three joints further down end on the root. Growing that set as
orphans attach (or attaching nearest-first) would have put the feet on the legs (v6). Finally, Mesh Deform bodies are measured
through their cage. That is fine for structure, but the visible surface is not mapped, which matters for a drag-to-pose mode.
