# REVIEW arp_human (Auto-Rig Pro human, stand-in cone mesh)

Reviewer runs are in `review\` (scripts in `review\scripts\`, BLENDER_USER_RESOURCES = `review\res`). Frozen scripts unchanged
(hashes match FREEZE.txt). Rig file never saved; all mesh/visibility changes were in memory only.
`derive_instr.py` is a copy of frozen derive.py with print-only additions; it gives the byte-identical skeleton.json.

## 1. Reproduction: HOLDS
- Two frozen derive runs (`run1`, `run2`) and the tester's `out\skeleton.json`: same sha256 (13c78980...). Deterministic.
- check: identical to the tester's check.txt except seconds. score: 51 / 37 / 25 / 26 / 12 / 4, bones 27/67 = 40.3 %, recall 49.0 %.

## 2. Truth table: PARTLY fair
- Blind: plausible. sha256 40f77bdb... as reported; truth.json written 15:11:02, first derive output 15:11:05, no earlier output in
  the folder. `derive_var.py` is byte-identical to frozen derive.py (variant via PSK_OVERRIDE, as stated).
- Fair on: twist halves riding on their segment, palm base bones on the hand (same call as the dev Jack truth), zero-weight finger
  2/3 kept as joints (the brief says all finger segments are joints; see 3 for why that is not unfair to the method).
- Wrong on one point that matters: the thigh's `main` is `thigh_stretch` (head at MID-thigh, z 0.732) and the upper arm's is
  `arm_stretch` (head mid upper arm). The articulation is the head of the other half (`thigh_twist` at the hip z 0.936,
  `c_arm_twist_offset` at the shoulder). score.py gives a +0.5 bonus to the main bone, so the derived mid-thigh joint was matched as
  "thigh" and the inverted thigh (hip hanging under mid-thigh, knee under mid-thigh) scored as correct parents.
- `review\truth_reviewer.json` (sha256 cd35dcd8...): same 51 joints and bones, only those two `main` fields changed.
  Score of the frozen run: **51 / 37 / 25 / 26 / 12 / 6 wrong parents** (+ shin.l, shin.r under hips), bones 40.3 %, recall 49.0 %.
- Bias: the original truth favoured the method (2 real wrong parents hidden). The revised truth (79.5 %) favours it much more: it was
  written after the result, drops 20 joints on a reason that does not hold (see 3a) and turns 8 extras into matches. Do not use it.
- score.py artefact the tester half-saw: derived `c_middle1_base` (carrying thumb1 as helper) is matched to truth `thumb1`, so the
  thumb counts as matched although it has no joint, and middle1 shows a wrong parent "thumb1". Real reading: 23 matched, 28 missing.

## 3. The tester's explanations
(a) "Fingers: 20 of 26 missing are a stand-in mesh effect": **WRONG** (tested).
  I built a dense stand-in in memory (6902 verts, a 12-sided tube on every one of the 67 deform bones, real finger and palm
  geometry, every bone weighted; once with rigid weights, once blended at the joints). Hand+palm 1.37 %, fingers 0.96 % of the
  surface per hand (Lund-Browder hand: about 2.5 %), phalanges 0.036-0.106 % each. Frozen derive on it: 45 joints, score under the
  tester truth 31 / 20 missing / 14 extra / 2 wrong parents, bones 49.3 %, recall 60.8 % (rigid and blended weights: same tree).
  Only 6 of the 26 missing come back (ring1, index1, thumb2 per hand). 20 stay missing: every phalanx is below the lone-tip
  threshold (0.15 %), so the rule eats the last 2 segments of every finger, the whole pinky, and thumb3. With `min_mass_free=0`
  on the dense mesh all 51 truth joints are found (recall 100 %, 14 extra, 2 wrong parents, bones 79.1 %). So the finger loss is the
  method's lone-tip rule; the stand-in only removed 6 more joints.
(b1) "Half bones are not merged because they carry 4-8 % (twist rule), so the hip pivot ends under a mid-thigh joint": **PARTLY**.
  - Not merged: true for the shin (leg_twist is pure twist, swing 0.0 deg, mass 6.2 %; with twist_mass=0.10 it merges, run `e1`).
    The thigh never merges even at 10 %: thigh_twist is the UPPER half, its pivot lies at -1.0 of its "parent" segment (tpar), so
    the twist rule's "continues the parent" test fails too.
  - The hip under mid-thigh is NOT caused by the missing merge (with leg_twist merged, the thigh is still inverted, `e1`). Cause
    (instrumented run `instr`): both thigh halves STRETCH_TO the same knee control, so each holds the other's pivot fixed (residual
    0.000 % both ways) = co-pivoted. The tie-break (dependents 1 = 1, then mass) puts the heavier half on top; on the cone mesh
    thigh_stretch is heavier (7.4 % vs 4.5 %). thigh_stretch's only pivot is mid-thigh, which moves in the pelvis frame, so it gets
    no parent and is "attached to nearest joint" at mid-thigh.
  - Why the hip itself has no parent: `c_thigh_b` (visible "Secondary" hip-shift control) lets the hip slide in the pelvis frame
    (residual 1.5 % > 0.2 % tolerance). Experiment `e2` (c_thigh_b hidden in memory, cone mesh): legs come out hip > mid-thigh >
    knee > mid-shin > foot > toes, 0 leg wrong parents. Dense mesh `e4`: equal half masses (5.138 % each) and the order is decided by
    the last tie-break (cluster index): correct, but by luck.
(b2) "Hips and spine1 swapped because spine_01 has the whole upper body": **WRONG mechanism, right symptom**.
  The rule compares dependents, not subtree mass: root.x had 0 (the hip pivots slide, see above), spine_01 had 1 (spine_02).
  With c_thigh_b hidden (`e2`, `e6`) root.x gets 2 dependents and becomes the root; spine_01 under it; 0 wrong parents.
  Note: in ARP the spine is not a child of c_root.x either (both hang on c_root_master), so the swap changes which joint carries the
  whole body, not the poses a solver can reach.
(c) "thumb1 carried as helper of c_middle1_base": verified. Why: thumb1's head is 1.7 cm from both hand and middle base; in the
  middle base's frame its residual is 0.13 % (< 0.2 %), and the parent pick prefers the nearer segment. On the dense mesh thumb1 is a
  joint but still hangs under c_middle1_base (rotating the middle metacarpal moves the thumb).
(d) "Palm bones pivot on their own and carry 1.4-3 % of the surface": joints yes; 1.4-3 % is the vertex share. Area share 0.16-0.64 %.
(e) Arms "correct apart from an extra joint": holds, but arm_stretch also has no measured parent (c_arm_twist_offset is posed as a
  control); it lands right only because the nearest joint is the shoulder half's tail.

## 4. Usability and correction count: PARTLY
- First thing a user notices: dragging a foot or knee bends the leg 20 cm below the hip; the real hip (thigh_twist) is a dead-end
  stub that swings the upper thigh on its own. Then: no finger can be grabbed except the middle base/first segment; no thumb.
- Torso, neck, head, shoulders, arms: sensible. Hips swap: harmless for reachable poses, odd for "grab pelvis = move body".
- Minimum to make the body sensible: 5 edits (re-root 1; per leg 2 re-parents: thigh_twist under pelvis, thigh_stretch under it).
  The tester's "4 merges of half bones" would not fix the hip: a merged thigh still pivots at mid-thigh. To match the truth fully:
  + 6 merges (thigh, shin, upper-arm halves) + 8 palm merges = 19 body edits; fingers 28 joints to add (26 + thumb1 x2).

## 5. Check numbers: tester's leg reading WRONG (tested)
- Poses are fair for this rig: visible controls only, 0.1-0.35 rad, IK targets moved 2 % h. Limb lengths never change in them
  (thigh, shin, upper arm, forearm length ratio 1.0000 in all 24 poses: auto-stretch is 0, IK is the no-stretch chain).
- check.py skins with bone matrices only; it never sees bendy-bone curvature. So no part of the leg error is bbone shape or stretch.
- Same 24 poses, hand-corrected trees (`k1`, `k2`, `k3`, frozen check.py):
  | tree | worst joint % h | poses > 3 % | worst vertex % h |
  |---|---|---|---|
  | frozen derived (tester) | 12.83 | 12 | 13.9 |
  | + 2 leg re-parents per side (k1); also the e2-derived tree | 1.49 | 0 | 1.45 |
  | + re-root (k2) | 1.49 | 0 | 1.45 |
  | + halves merged, truth-like (k3) | 2.74 | 0 | 2.36 |
  | dense mesh, frozen derive + check (e4) | 1.48 | 0 | 1.50 |
- So about 11 of the 12.8 points are the wrong tree. The remaining 1.5 % at thigh_twist is the hip sliding in the pelvis (measured up
  to 1.36 % h, from c_thigh_b), not stretch. Merging the halves costs about 1.2 more points (the twist split between halves).
- False non-rigid flags: spine_01 "stretch 57 %" divides by the 0 distance to its co-pivoted child root.x; root.x "stretch 6.3 %"
  is the mid-thigh child moving because of the wrong tree.

## 6. Rig left as it was: PARTLY (tested, `restore\restore_report.json`)
- Identical after derive: evaluated bone matrices and mesh (max diff 0.0), all 335 pose bones (loc/rot/scale/mode/props/constraint
  mute and influence), bone hide and selection flags, 16 collection visibilities, 194 drivers (mute, validity, expression and
  targets unchanged), object mode, active object, frame, every object's matrix and visibility.
- Changed: the bound mesh `GEO-arp_human` was selected before and is NOT selected after (derive hides it with hide_viewport and
  unhides it; Blender drops the selection). check.py does the same. Small, but not "exactly as it was".

## 7. Missed by the tester
- The real cause of the inverted thigh and of the root swap (c_thigh_b + co-pivot tie-break), see 3b.
- Leg check errors attributed to bendy/stretch without a test; they are the tree (section 5).
- Finger loss attributed to the mesh without a test; it is the lone-tip rule (3a).
- The thigh order depends on mesh weights (mass tie-break), and on an equal-mass mesh on bone index order.
- The truth's main-bone choice hid 2 wrong parents; the score.py thumb artefact counts thumb1 as matched.
- The selection side effect. The false 57 % stretch flag.

## 8. What this rig teaches
ARP cuts every limb segment into two halves that Stretch-To the same target, so each half holds the other's pivots fixed: the motion
evidence cannot say which half is above, and the method falls back to dependents, then mesh mass, then bone index. Add one small
visible control that lets the hip slide 1-2 cm in the pelvis (c_thigh_b) and the strict 0.2 % pivot test loses the hip; the same
missing dependents then also flips the torso root. One ordering error produced 12.8 % check error; fixing it leaves 1.5 %. The
lesson for the method: co-pivoted pairs and slightly sliding joints need a motion-based order (which body's pivot is the segment's
proximal end, which pivot stays fixed in the parent within a looser, scale-aware tolerance), not a mass tie-break; and the lone-tip
mass threshold must be relative to siblings, because no realistic human phalanx reaches 0.15 % of the body surface.

## Safe to rely on
- Reproduction and determinism; restore of pose, constraints, drivers, visibility (selection excepted).
- Torso, neck, head, shoulders, arms and wrist order on this rig; the hidden _ref bones did no harm.
- On a properly weighted mesh: legs, arms, torso within 1.5 % h in the check (worst joint), 0 poses over 3 %.
## Do not rely on
- The revised truth and its 79.5 %. The "20 of 26 missing are a mesh effect" claim (true number: 6).
- "Hip under mid-thigh because the twist rule needs < 3 %", "spine on top because it carries the upper body", "leg errors are
  bendy-bone stretch". The thigh order on any ARP rig: it hangs on a mass tie-break.
- The parent of thumb1 and the "rigid" flags of co-pivoted joints. `kind` labels (all "digit" on the stand-in).
