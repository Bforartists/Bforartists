# Review: packbot (frozen puppet skeleton method)

Reviewer files: `review\` (scripts in `scripts\`, logs in `logs\`). Rig file not modified, nothing saved.
Every number below comes from a run in this folder unless marked "inferred".

## 1. Reproduction: holds
- Frozen derive, check and score run twice (`repro1`, `repro2`): `skeleton.json` byte-identical across both runs and identical to the tester's `out\`.
  `check.txt` identical except seconds. Score identical: 37 truth, 9 derived, 8 matched, 29 missing, 1 extra, 3 wrong parent, bones 19.2 %, recall 21.6 %.
- The tester's variants rerun from their scripts (`var1..var3`): skeletons, checks and scores identical to `out_var1..3`.
- Cost: derive 246 evaluations, 2.6 to 3.4 s (about 14 ms per evaluation: derive hides every other object, so the 127 ms of the manifest, which includes mesh modifiers, does not apply). Rough, machine loaded.

## 2. Truth table: blind yes, fair partly
- sha256 `4e07c90b...d562` matches. `truth.json` 15:11:18.02, first derive output 15:11:24.58: written before the derive outputs. Plausibly blind.
- I measured which parts move against which under animator-style poses (visible controls, locks respected, 48 poses; `scripts\r_measure.py`, `r_rel.py`). Four tester calls do not match the rig:
  1. **Wheel motor and wheel are one joint in the tester's truth.** The wheel (Wheel + CON-Wheel) spins about its axle against the motor (DEF-Wheel, GEO-wheel_motor): 11.5 deg p85, up to 26 deg. The motor meets the leg in a ball joint at the leg tail. Two joints.
  2. **arm1 and arm2 are split, but they are one rigid body.** Arm1, IK-Arm2 and DEF-Arm2 show 0.0 deg relative motion; GEO-arm_slide_base sits fixed on the shoulder roll.
  3. **DT-Arm2 rides on arm2 in the tester's truth, but it slides.** GEO-arm_slide_upper moves along the base (head shift up to 1.9 % h) and rolls about its axis (9.8 deg). The hand pivots in DT-Arm2 (residual 0.000), so the hand hangs on the slide, not on the base.
  4. **Fingers rides on the hand, but it is a wrist roll.** It turns about its own axis against Arm3 (8.6 deg p85, axis = bone axis) and carries all fingers.
- My truth: `review\truth_reviewer.json`, 41 joints (the tester's 4 hip joints, head roll then hinge, Eye on the head and Torso root are kept).
- Scores under my truth (frozen score.py, `score_reviewer\`):

| run | truth | derived | matched | missing | extra | wrong parent | bones right | recall |
|---|---|---|---|---|---|---|---|---|
| frozen | 41 | 9 | 8 | 33 | 1 | 3 | 19.2 % | 19.5 % |
| v2 (tester variant) | 41 | 44 | 37 | 4 | 7 | 4 | 75.0 % | 90.2 % |
| v3 (tester variant) | 41 | 48 | 41 | 0 | 7 | 6 | 82.7 % | 100 % |

- Bias: for the frozen result the truth hardly matters (recall 21.6 vs 19.5 %). For the variants, the tester's truth made the result look worse on extras and bones (it counted the slide, the wrist roll and the motor as extras: 11 vs 7 extras, 71 vs 83 % bones). It also made it look better on parents (4 vs 6), because merging motor and wheel hid that the hands and wheels hang on the wrong parts.

## 3. The tester's explanations
| claim | verdict | evidence |
|---|---|---|
| Meshes are moved by an Armature object constraint, frozen script sees 2 meshes | **verified** | Census below. In 6 animator poses, each constraint-bound mesh followed its target bone to 1e-7 units (`r_attach.py`, `attach.json`). |
| 29 missing joints come from that blind spot | **verified** | var1/var2 rerun: counting those meshes brings 33 of 37 back. |
| v1 alone fails because the hidden floor/path meshes inflate the height | **verified** | var1 log: height 21.79. |
| Extra root Socket-IK-Spine ("guess") | **holds, mechanism found** | Torso's pivot is fixed in Socket-IK-Spine (0.000 % h), not the reverse (17-45 %). The socket rides on the animator's torso control, and Torso copies that control's location. Zero weight does not remove it because its subtree has mass. |
| Eye under Arm0.L: "the pivot test passes for any co-moving body" | **partly wrong** | Arm0 does move against Head_X (2-8 deg). The Eye pivot residual in Arm0.L is 0.199 % (visible stage) and 0.086 % (free stage), just under the 0.2 % tolerance, because Arm0 moves only through the arm IK there. Head_X also passes (0.000). The deciding rule is the tie-break "nearest bone segment": Arm0.L is 2.1 cm from the Eye pivot, Head_X 5.7 cm. L wins over R on residual (0.086 vs 0.103). Experiment: with pivot_tol 0.08 % (`exp_pivtol`), Eye becomes a helper on Head_X. |
| Left/right differ by tiny numerical differences | **verified for Eye** | see above. |
| Arm1 folded in as twist | **verified** | Arm1 turns only about its own axis (axis·bone = 1.00 in every stage), 2.5 % of the surface, under the 3 % limit. |
| v2 also folds DT-Arm2 (the slide) in as "twist" of Arm0 | **not reported** | `var2\skeleton.json`: Arm0.L carries DT-Arm2.L, Arm1.L, IK-Arm2.L as twist. A sliding part disappears. |
| Wheel.R under the left leg because "any leg looks fixed" | **wrong** | No leg passes: the wheel pivot residual is 10-15 % h in the leg frames (visible/all stages), 1.7 % (free). The wheels' real parent is the floor chain (Root > Move > Floor_Wheel > IK-Wheel), which has no deform or weighted bone, so no candidate exists. CON-Wheel.L gets "attached to nearest joint (no measured parent)", and the nearest is the left leg. In the free stage both wheel groups move together (residual 0.000), so the right wheel group hangs on the left wheel. |
| Head_X on Spine4 | **cause not given; found** | Head_Y is a pure roll whose axis passes through Head_X's pivot, so that pivot is fixed in both Head_Y and Spine4 (both at distance 0). Derive also ignores rotation locks, which swings Head_Y about its locked axes (Head_X residual in Head_Y 2.1 % in visible/all stages, 0.002 % when locks are respected). Inferred, not run: even with locks respected, the residual tie-break (0.000 vs 0.002) would still pick Spine4. |
| Legs stretch ("ROBO-X-Thigh stretch 11-13 %, IK makes the leg length change") | **wrong** | Leg bones keep scale 1.000 in every pose of every stage (ik_stretch = 0 on the leg bones). The 13.4 % flag is the varying distance between the leg pivot and its misattached child, the wheel. What really happens: the 2-bone leg IK misses its target, so the leg comes off the wheel. The gap is median 0.3 % h and up to 2.8 % in animator poses, up to 13 % in derive's poses. |
| Arms stretch (9-12 %) | **partly** | IK-Arm2 does scale 0.78-1.12 (animator poses), but it carries no mesh. DEF-Arm2 stays at scale 1. What you see is the slide translating. No part of the mesh stretches. |
| Wheel errors of 67-69 % are "a rig property, not a tree fault per se" | **wrong** | 68.7 % reproduced in var2. With a hand-made correct tree fitted by the same check (`ideal_reviewer`: motor under the leg at the leg tail, wheel under the motor), the wheel errors are 1.9-2.5 % and the worst joint anywhere is 4.2 % (the slide). The 69 % comes from the tree: the motor hangs under the other, spinning wheel with a 0.35-unit lever. |
| Tester's variants are "both general" | **v1, v2 mostly; v3 no** | See section 7. |

## 4. Usability and hand corrections: holds
- Frozen: 9 joints (spine, head block, one arm stump with the eye). No leg, wheel, hand or finger can be grabbed. A user would notice first that only the spine lights up. Under my truth that is 33 joints to add, 3 parents to fix and the root to replace: about 37 corrections, which means rebuilding. The tester's "about 34" is the same verdict.
- v3 (not a frozen result): every part can be grabbed. A user would notice first that dragging the right wheel moves the left leg and both wheels, and that the hands hang from the shoulder and do not follow the slide. Corrections under my truth: 7 merges/deletes (2 root sockets, 2 CON-Wheel, 2 DEF-Arm2, Eye) and 7 re-parents (4 wheel parts, Head_X, 2 hands). That is 14, close to the tester's 15. The slide also needs a translation DOF that a rotation-only skeleton cannot hold.

## 5. Check numbers: reproduced, but rig vs tree was mis-split
- The frozen check covers 961 vertices (hip base and sensor) and says nothing about the character. The tester said so.
- The check poses are realistic for this rig: visible controls, locks respected, up to 0.35 rad. Turning PVT-Move spins the wheels through the rig's drivers, as an animator would.
- Separation, by experiment:

| tree fitted by check (binding-aware copy) | worst joint % h | median-of-worst % h | vertex mean / worst % h | poses with a joint > 3 % |
|---|---|---|---|---|
| var2 (derived) | 68.7 | 0.97 | 6.0 / 79.7 | 21 of 24 |
| tester's truth as tree (wheel+motor on the leg, pivot at wheel centre) | 8.5 | 0.71 | 0.74 / 13.6 | 6 of 24 |
| reviewer truth as tree | 4.2 | 1.22 | 0.30 / 9.2 | 1 of 24 |

- Rig part (the floor for any rigid tree): the slide translation (hand and fingers up to 4.2 %) and the leg coming off the wheel (wheel motor about 2.5 %). Tree part: everything above that, mainly the wheels.

## 6. Derive leaves the rig as it was: holds
- Snapshot before and after the frozen derive in the same process (`scripts\r_snap.py`, `restore\diff.json`): **0 differences**. Checked: pose channels of all 81 bones, pose-bone and armature custom properties, constraint mute and influence, driver mute and validity, bone selection and hide, bone collection visibility, evaluated bone matrices, object visibility, selection and world matrices of all 95 objects, mode, frame, active object. Derive's own restore error is 0.0.

## 7. What the tester missed
- **Attachment census** (`inspect.json`, `attach.json`). No bone parenting and no Child Of anywhere.
  - 51 visible meshes: object-parented to the rig and moved by an active Armature object constraint (one bone, weight 1).
  - 2 visible meshes: Armature modifier with weights (GEO-sensor; GEO-hip_base, whose Armature constraint is muted).
  - 2 hidden helper meshes: Armature constraint to Root.
  - 26 meshes (7,383 vertices, 16 % of the visible bound vertices): parented to another mesh (shells, finger joint covers, lettering). Not seen by any variant.
  - 12 Armature modifiers with an empty object field: inert.
- **v3 is shaped to this rig.** The frozen derive on the dev rig jack, with twist_mass 0.005 (`jack_twist\`), gives 56 joints instead of 48. The 8 new joints are all twist segments (DEF-upper_arm/forearm/thigh/shin .001). A general fix would test what a twist piece carries, not lower the mass limit. Untested idea: merge a light pure-twist body only if its twist is a fraction of its child's twist. A roll joint such as Arm1 passes all of its twist on.
- **v1 is general in kind but incomplete.** It takes the first constraint target and ignores mute, weights of multi-target constraints, Child Of / Copy Transforms, and meshes parented to bound meshes. **v2** (skip hidden) drops anything an animator hides with the eye icon. Height from visible-or-renderable meshes with a fallback would be safer.
- Derive ignores rotation locks while check respects them. The evidence therefore comes from poses an animator cannot make (Head_Y, Wheel, Arm0 swung about locked axes).
- Minor: the Floor_Wheel shrinkwraps are muted; only Floor_Tilt follows the floor mesh. "Six" empty-object Armature modifiers are 12 (5 on the rig's direct children).

## 8. What this rig teaches
Packbot is a machine, and it breaks the method's two quiet assumptions: that a body is a skinned surface, and that joints are rotations about fixed points. The frozen script's binding reader saw 2.5 % of the character and still returned a plausible-looking skeleton with no warning. A coverage check ("N of M objects that move with the rig were measured") has to come before any structure step. Once all parts are counted, the remaining errors are not noise; they come from mechanical joint types:
- **pure roll joints** (shoulder pitch Arm1, head roll Head_Y, wrist roll Fingers, waist Spine1, wheel spin): the pivot test cannot place their children, because a pivot on the roll axis is fixed in both the roller and the roller's parent. The twist rule swallows light rollers, and even a sliding part.
- **a prismatic slide** (the telescoping arm): a rotation-only puppet cannot hold it at all.
- **ground-anchored wheels**: their real parent is the floor/move chain, which has no deform bone, and the legs close a loop onto them through IK that can fail to reach.
A creature skeleton gets by with ball and hinge joints hanging off a spine. A mechanical character needs per-joint DOF types read from the rig (hinge axis from rotation locks, roll, slide), rigid one-bone parts taken at face value, and the wheels as ground contacts with spin coupled to travel, attached to the leg end (the motor) and not to the floor chain.

## Safe to rely on
- Frozen numbers are reproducible and deterministic; the frozen result on this rig is unusable (9 joints, 2.5 % of the vertices, wrong height 0.561).
- Cause of the collapse: Armature object constraints not read (verified).
- Derive restores the rig exactly.
- v1+v2 (counting constraint-bound meshes, ignoring hidden helpers) recover 37 of 41 (my truth) / 33 of 37 (tester's truth) joints on this rig.

## Do not rely on
- "Legs stretch": they do not; the leg separates from the wheel.
- "69 % wheel errors are a rig property": they are a tree error; a correct tree gives about 2.5 %.
- The wheel-under-left-leg explanation and the Eye explanation as written (real causes above).
- v3 (twist limit 0.5 %) as a general change: it adds 8 twist joints on jack.
- The tester's truth for the arm and wheel (slide, wrist roll, motor/wheel split, arm1 = arm2).
- Any check number from the frozen run as a statement about the character.
