# Review of the CloudRig puppet test (kit v3, light biped)

8 December 2026. Independent check of `v3_engines\cloudrig\ENGINE_PUPPET.md` with my own scripts (`review\scripts\`). The kit was used only as the thing under test, from a byte copy (`review\frozen\`, all 20 lines of `FREEZE.txt` OK; the shared `v3\code\` still checks 20 of 20 OK). Rig: a copy of `cloudrig__biped_light.blend` (`review\tmp\rig_copy.blend`), add-on not loaded, scripts in the file not run. Build 5.4.0 Alpha daac4b00d943, headless `-b --factory-startup -t 1`, own user resources under `review\tmp\`, no autoexec. No other process was touched. Every number below comes from my runs. Units mm unless stated; character height 1788 mm; "mesh" is the evaluated mesh, "rig" the deform bone heads and tails.

Map names used below (all in `review\maps\`, made by `scripts\make_maps.py` and small inline edits from the tester's map, which was not changed):

| name | spine part of the map | rest |
|---|---|---|
| T | tester's map: spine1 FK-Spine gain 2, spine2 FK-Chest gain 2, spine switch forced to FK | as tester |
| G1 | same controls, gain 1 | as tester |
| NS | no spine control written | as tester |
| S1F | spine1 FK-Spine gain 1, spine2 not written | as tester |
| S2F | spine2 FK-Spine gain 1 (FK-Spine turns DEF-Chest 1:1); spine1 and FK-Chest not written; FK switch | as tester |
| S2I | spine2 CHST-Spine gain 1; no spine switch (stays in the stored IK state) | as tester |
| LIK | S2F in FK, plus: the spine limb gets `ik.target` = CHST-Spine on joint spine2 and `extra` FK-Neck; `Spine_ik` chooses | as tester |
| LIKO | LIK, plus limb, neck and head joints read from the ORG bones (`UpperArm.L`, `Forearm.L`, `Thigh.L`, ...) instead of `DEF-*_1` | |
| PJ | spine joints on the FK control bones (FK-Spine head 1.215 m, FK-Chest head 1.42 m, not deform bones), gains 1; IK spine via CHST-Spine target | as tester |
| PJO | PJ plus ORG limb joints | |

"T + fix G" is the tester's map run on `review\code_fix\`: the frozen code with one line changed in `puppet.py` (see K1). It is a diagnosis, not a proposal.

## Verdict

The tester's measurements reproduce to the 0.01 mm, but the main conclusion does not hold. The spine is not what fails. Most of the large failures (FK fit 57 / 100 / 139 mm, hand drag 20.6 mm from rest, touch up to 103 mm, rig drift 1393 mm, memory 198 mm) come from a kit defect. Any control with a gain other than 1 is predicted at its unscaled angle. So FK-Chest is written against an FK-Spine that is turned half as far as it really is, and the whole upper body ends up bent by one extra spine bend. A gain other than 1 also forces the old absolute write. When I change that one line, the tester's own map drops from 100.2 to 6.3 mm. A map inside the format with gain 1 and no code change does the same, and on every spine start the touch drops from 48 to 103 mm to 0.00. The best map I found (LIKO) gives, with the frozen kit: 151 kit touch starts at 0.23 mm worst, against the tester's 112.25. Hand drags have a median miss of 0.25 mm (tester 18.31). Memory edits move the rig 0.00 mm (tester 198). The fit is 6.3 mm in the FK spine state and 2.2 mm in the stored IK spine state. An FK-only map with joints on the control pivots (PJO) fits to 0.00 mm, but the kit's check refuses it. Three failures remain on every map:
- A turned body control is reset to no rotation on any touch (kit defect, 65 mm at 30 degrees).
- An IK foot whose target is beyond reach slides with the hips (88 mm). The rig alone does the same: 89.4 mm with no puppet.
- Euler values beyond 180 degrees are rewritten and flip the keyed curves (up to 401 mm between keys).

The remaining small misses come from spine twist that CloudRig's Stretch-To spine bones do not show (7 to 13 mm), and from the tester's box limits.

## What holds

| claim | tester | mine | how |
|---|---|---|---|
| limb FK, IK target, pole, toe, body-move starts: zero-length drag changes nothing | 0.01 | 0.00 to 0.01 (T and every variant) | `e2_eval.py` touch, own mesh/deform measure |
| FK fit T: reach 0.25 / 0.5 / 1.0, twist 0.5 | 56.98 / 100.20 / 139.23, 38.57 | 56.98 / 100.20 / 139.23, 38.57 | `e2_eval.py fit` (same absolute fit as the check) |
| diagnostic gains: gain 1 / no spine | 42.3 / 118.1 | 42.34 / 118.15 | maps G1, NS |
| hand drag from plain rest (FK) | 20.6 | 20.61 (feet 0.00) | `e2_eval.py drag` |
| touch by start, T: FK-Spine Z / HipsLower Y / FK-Spine Y / FK-Spine X / FK-Chest Z | 102.99 / 58.58 / 51.64 / 48.74 / 47.68 | identical | own touch, 21 grabs per start |
| rig drift through the rig, T: remembered hand / foot, re-read hand / foot | 50.0 / 91.3, 1393.0 / 355.1 | identical | kit `rigdrift` on my copy |
| keep, T, FK keys: all joints at 11 / 5 / 16 | 134.1 / 83.9 / 40.4 | identical | kit `keep` |
| hips drag with IK foot target moved down 0.08 H: pinned foot | 87.99 | 87.99 on every map | own and kit |
| spine control fractions (FK-Spine: DEF-Spine 0.5, above 1.0; FK-Chest: DEF-Chest 0.5) | yes | yes, and the same 0.5 / 1.0 for CHST-Spine in the IK state | `e1_spine_facts.py` |
| stretch off as stored; off steps change nothing | 0.00 | 0.00 | own stretch runs |
| toe_L check reports 0.0 deg from an axis that turns the joint 0.000003 deg | yes | yes (check on T: Y axis 3e-6 deg, angle 0.0; X axis 2.31 deg) | own check run |

## What changes (my number against the tester's)

| item | tester | mine | why |
|---|---|---|---|
| "the spine cannot be written back" | spine is the failure | the spine can be written within the format: S2F/LIK fit 6.33 mm, PJO 0.00 mm; touch 0.00 on all 22 of my spine starts | K1 below; gain 2 hit a kit defect |
| gain 2.0 the right choice | "not exact" | worst choice among the honest ones: 100.2 against 42.3 (gain 1), 6.33 (S2F), 0.00 (PJO). The same map with K1 fixed: 6.33 | K1 plus forced absolute write |
| hand drag from rest | 20.6 | 0.25 (S2F, LIK, LIKO, frozen code); 0.07 (PJO) | K1 |
| kit touch worst, all starts | 112.25 (144 starts) | 0.23 (LIKO, 151 starts) | K1 and absolute write |
| kit pinned hand: miss median / max, starts over 5 mm | 18.31 / 108.61, 79 | 0.25 / 19.82, 11 (LIKO) | K1; what is left: clamps and IK targets beyond reach |
| memory: which edits still used the remembered pose | HIP-Spine moved and turned | CHST-Spine moved and turned (the report swapped the labels: `outer_controls` = root, CHST-Spine, HIP-Spine). In the FK spine state these edits move the rig 0.00 mm, so keeping the pose is right | own replay, `e3_misc.py memory` |
| memory worst 198 mm | "CHST-Spine moved, re-read" | it is HIP-Spine moved, pose re-read: 198.03 (T), 0.00 (LIK; kit memory on LIKO: 0.00 over 8 edits) | K1 (absolute spine write) |
| keep, "other joints 40 to 134 mm because spine controls are rewritten" | spine | 134.1 at frame 11 includes the dragged hand (drag length 107.3) and the solver's own upper-body motion (the puppet moves the rest of the body 117 mm in this drag). Rig against puppet after release: T 51.8, LIKO 4.6; hand miss T 48.6, LIKO 2.3 | `e5_keep.py` |
| rig drift re-read 1393 (Rigify 94.5) | spine | LIKO 220.9 / 16.1, PJO 157.2 / 16.1 (PJO re-read = remembered: the rig adds nothing). The 1393 is K1 fed back 400 times | kit `rigdrift` |
| twist: "90 % of upper arm and thigh roll is lost on write" | write | the write is right: the control gets the full 30.0 deg, every joint within 0.003 mm. The loss is on read: the puppet reads roll from `DEF-UpperArm_1` (gets 3.0 of 30 deg) and the elbow hinge drops the rest: puppet hand 137 mm from the rig (roll 30 + elbow 60), toe tip 245 mm (thigh roll 30 + knee 60). Drag miss from there: hand 0.94 (no roll 0.65), foot 4.70 (no roll 0.17). Read from the ORG bones: 0.002 mm read error, misses 0.12 / 0.15 | `e3_misc.py twist` |
| "FK-Shoulder.R 61.2 mm overridden by a constraint" (check) | constraint | not a constraint: the residual is the writer's wrong prediction of the chest (K1). Absent on LIK | own check runs |
| "HipsLower-Spine turns only pelvis and legs, so a puppet hips turn is not what any control does" | not expressible | expressible with relative writes: the spine change goes to FK-Spine through spine2's world change. Hips drag miss 1.33 on every map (Rigify 1.33). The check's single-control row stays flagged (37 mm on LIK) because it turns one puppet joint alone | own drags |

## 1. The spine

### Rig facts (own probe, each control alone, 0.2 rad, ratio of the deform bone's rotation to the control's, about the control's own axes)

| control (state) | pivot height | DEF-Hips | DEF-Spine | DEF-Chest | neck, head, shoulders |
|---|---|---|---|---|---|
| TORSO-Spine, root (both) | 1.025 m | 1 | 1 | 1 | 1 |
| HIP-Spine (both) | 1.215 | X, Z 1; Y 1 | X, Z 0.5; Y 1 | Y 1 | 0 |
| HipsLower-Spine (both) | 1.09 | X, Z 1; Y 0.5 | Y 0.5 | Y 0.5 | 0 |
| FK-Hips (FK only) | 1.025 | 0.5 | -0.26 | 0 | 0 |
| FK-Spine (FK; overridden at Spine_ik 1) | 1.215 | 0 | X, Z 0.5; Y 0 | X, Z 1; Y 0 | 1 |
| FK-Chest (FK; overridden at Spine_ik 1) | 1.42 | 0 | 0 | X, Z 0.5; Y 0 | 1 |
| CHST-Spine (IK; inert at Spine_ik 0) | 1.215 | 0 | X, Z 0.5; Y 0 | X, Z 1; Y 0 | 1 |
| IK-Spine, IK-Chest1 (IK) | | 0 | 0 | 0 | 0 (rotation does nothing) |
| IK-Chest (IK) | | 0 | 0 | 0 | Y 1 (twist only) |

The 0.5 is geometry, not a constraint fraction. FK-Spine pivots in the middle of the Stretch-To bone `DEF-Spine` (1.09 to 1.34 m), so the bone's far end swings half the angle. FK-Chest does the same on `DEF-Chest` (1.34 to 1.50 m). Twist about the spine axis never shows on `DEF-Spine` or `DEF-Chest`, because they are Stretch-To bones. The neck and shoulders carry it in full. The stored IK spine has one rotation control (CHST-Spine) and translate tweaks. It has no chest rotation of its own.

### Every honest map I tried (FK fit, tool path = press, 40 moves, write each move, release; rig joint against puppet joint, max)

| map | FK state reach 0.25 / 0.5 / 1.0 | twist 0.5 | IK state (arms IK) reach 0.5 / 1.0 | hand drag from rest, FK / stored | touch, my 22 starts, worst except body turn |
|---|---|---|---|---|---|
| T (tester) | 56.98 / 100.20 / 139.23 | 38.57 | 100.20 / 139.23 | 20.61 / 7.87 | 102.99 |
| T + fix G | 2.24 / 6.33 / 10.23 | 4.71 | 13.63 / 27.48 | 0.25 / **152.73** | 353.29 (IK spine starts) |
| G1 | 25.96 / 42.34 / 48.03 | 37.63 | | | |
| S1F | 36.16 / 58.99 / 67.02 | 52.29 | | | |
| NS | 72.36 / 118.15 / 134.44 | 104.62 | | | |
| S2F | 2.24 / 6.33 / 10.23 | 4.71 | 13.60 / 27.48 | 0.25 / 6.68 | 0.01 |
| S2I | (spine not written in FK) | | 13.61 / 27.47 | 16.68 / 0.03 | 0.00 |
| LIK, LIKO | 2.24 / 6.33 / 10.23 | 4.71 | **2.16 / 3.48** (twist 1.62) | 0.25 / 0.03 | 0.01 |
| PJ, PJO | **0.01 / 0.01 / 0.01** (PJO 0.00) | 0.01 | 58.99 / 58.41 | 0.07 / 0.09 | 0.00 |

Results:
- The tester's gain 2.0 created the failure. It is the right inverse of 0.5 in linear terms, but the kit then mispredicts FK-Chest's parent (K1) and writes both controls absolutely. With the prediction fixed, the same map gives 6.33 mm. Gain 1 on the same controls (42.3) is also a poor choice: FK-Chest does not turn spine2 1:1.
- The best map that obeys "one control per joint, gain only" is S2F (FK) or S2I (stored IK). It writes FK-Spine (or CHST-Spine) on spine2, which it turns 1:1, and leaves spine1 to the solver's even share. It relies on the share group, and in my drags the share held. The residual 6.3 mm at reach 0.5 is the stretch and pivot geometry of the two Stretch-To spine bones.
- One map for both spine states needs the limb `ik.target` slot (LIK). It writes CHST-Spine as the rigid frame of spine2 when `Spine_ik` is 1. This stretches what an "IK target" means, so it is a workaround to flag, not a format feature.
- Joints on the control pivots (PJ, PJO) make the FK state exact (0.00 to 0.01 mm). But `check` stops at "not a deform bone", although the guide says it is allowed (K5). In the IK state, FK-Spine and FK-Chest evaluate as copies of the IK stretch bones, and the result is 59 mm.
- LIKO is the best single map: 0.00 touch, and in drags 0.25 / 0.03 mm (FK / stored IK state).

What the format would need to describe this spine without tricks:
1. Joints placed at control pivots, or a "read bone" per joint that is not the deform bone (PJO shows this is exact in FK). The check must accept it.
2. Control sets that depend on a switch: in the FK state FK-Spine and FK-Chest, in the IK state CHST-Spine. A body part's IK route must be a frame control (position and rotation) for a joint.
3. Or shared controls with fractions: a small matrix from controls to joints (spine1 = 0.5 FK-Spine; spine2 = 1.0 FK-Spine + 0.5 FK-Chest), written by least squares. This would keep deform bones as joints.
4. A body control that also rotates (TORSO-Spine; see K2).
5. A twist source for Stretch-To bones (CloudRig's spine twist lives only in the B-bone shape and in the bones above).
6. Gains must go through the relative write, and the writer must predict the angle it really writes.

## 2. The rest of the map

- Arms, legs, shoulders, neck and head hold. Every limb FK start, IK target move or turn, pole move and toe turn gives a zero-length drag of 0.00 to 0.01 mm (kit touch on LIKO: all groups 0.00, combined 0.23). After the tester's corrections the hinge axes are within 0.18 deg, except toe_L. Toe_L is really 2.31 deg off and was left uncorrected because of K4. Switches read back. The kit check on LIK lists 3 problems: the two single-control rows (hips and spine2, 37.4 mm), which turn one puppet joint alone and so cannot match a shared control, and the FK fit of 6.3 mm.
- Toes: `FK-Toes` turns the toe 11.46 deg about both X and Z (side bend). The toe is mapped as a hinge, so the side bend is dropped when the pose is read. The relative write keeps the control, so touch stays 0.00. Not a failure, but the puppet does not see it.
- toe_L check: **kit defect (K4).** `check_map.py` picks the control axis nearest to the map axis among all free axes (line 95), including the roll axis, which turns a Stretch-To bone by 0.000003 deg and so has a meaningless direction. On toe_L it returns 0.0 deg; the real bend axis is 2.31 deg away. The same thing happens on any rig whose deform bones are Stretch-To. The fix is to ignore axes that turn the joint less than a threshold (the code already uses 1 deg for "does not turn").
- Follow sliders and parent switches (fk_hinge arms, neck, head, leg; ik_parents 1, 2, 3; ik_pole_follow all 1), each from a small user pose: no new failure. LIK touch 0.00, hand miss up to 1.01, hips miss up to 1.02, feet up to 0.01. On T the same rows carry K1 (hand misses of 2.4 to 24 mm).
- Twist: see the table above. The arm roll reaches `DEF-UpperArm_1` at 0.10 and the forearm and hand at about 0.11 about the arm axis (the counter-rotation). The thigh roll reaches `DEF-Thigh_1` at 0.10 and the foot at 0.88 (26.4 of 30 deg, as yaw). The writer gives the control the full roll; the reader takes 10 % of it. Joints read from the ORG layer fix this on this rig (LIKO, PJO).

## 3. Headline rows, reproduced and explained

| row | tester | mine, T | mine, LIKO (frozen kit) | cause |
|---|---|---|---|---|
| zero-length drag, FK turn group worst | 102.99 | 102.99 | 0.00 | K1 plus the forced absolute write for gain 2 |
| zero-length drag, unwritten HIP-Spine turned | 71.59 | 71.59 | 0.00 | same |
| zero-length drag, kit worst over all starts | 112.25 | | 0.23 | same |
| pinned feet, hand drag | 0.05 | 0.00 | 0.157 max | |
| pinned feet, hips drag | 87.99 | 87.99 | 87.99 | IK targets beyond reach (section 4), rig-specific, not the map |
| hand drag miss from plain rest | 20.6 | 20.61 | 0.25 (PJO 0.07) | K1 |
| memory, worst | 198.04 | 198.03 (HIP-Spine moved) | 0.00 | K1 |
| keep, FK keys, all joints 11 / 5 / 16 | 134.1 / 83.9 / 40.4 | same | 106.0 / 29.6 / 63.7 | mostly the drag itself and the solver's upper body (see above) |
| FK fit by drag, reach 0.25 / 0.5 / 1.0 | 57 / 100 / 139 | same | 2.2 / 6.3 / 10.2 (PJO 0.00) | K1 |
| rig drift, remembered hand / foot | 50.0 / 91.3 | same | 105.7 / 16.1 | solver drift on a different skeleton; the foot equals Rigify (16.1) |
| rig drift, re-read hand / foot | 1393 / 355 | same | 220.9 / 16.1 (PJO 157.2 / 16.1) | K1 repeated 400 times; on PJO re-read equals remembered |

Puppet-only drift and the magnet were not rerun. They are solver-only. The tester's numbers are within 0.1 mm of Rigify's on 8 of 12 cells. The hand cells differ, as expected for a different arm.

## 4. The shared failure: a hips drag moves a "pinned" foot whose IK target is out of reach

Own measurement (`e3_misc.py reach`, `e4_gap.py`), legs IK, no puppet unless stated:

| start | IK target to real foot | foot moved, rig alone, TORSO-Spine lowered 0.05 H (89.4 mm) | foot moved, puppet hips drag 0.05 H | IK target moved by the writer |
|---|---|---|---|---|
| IK-Foot.L down 0.04 H, stretch off (stored) | 70.5 | 70.5 | 70.5 | 0.004 |
| IK-Foot.L down 0.08 H, stretch off | 142.0 | 89.4 | 88.0 | 0.004 |
| same, `ik_stretch_left_leg` 1 | 0.0005 / 0.002 | 0.0005 / 0.00003 | 0.004 / 0.004 | 0.004 |
| HIP-Spine X 20, both feet IK, targets untouched | 16.5 both feet | 16.5 | 16.55 | |

The cause is the rig. The chain's real IK goal is `IK-M-Foot`, which a Limit Distance keeps within leg length of `ROOT-Thigh`. When the user's target is beyond reach, the foot sits on that sphere, short of the target. Lowering the hips moves the sphere toward the target, and the foot follows until the target is reachable. The writer does what it should (it leaves the target where it is, 0.004 mm). The rig alone moves the foot by the same amount. The last row shows how easily it happens: the rest legs are almost straight, so a 20 degree pelvis tilt alone puts both feet 16.5 mm short of their targets.

The tool cannot hold such a foot without changing the user's target. It could detect the gap at press (IK control against the effective goal) and either pin the effective goal (moving the target, which changes a key) or show that the foot is not held. With IK stretch on, the problem goes away (0.004 mm).

## 5. Starts the tester did not try

| start | T (tester map) | LIK / LIKO |
|---|---|---|
| stored state (all IK, Spine_ik 1), hand drag from rest | 7.87 (FK-Spine written but overridden) | 0.03 |
| CHST-Spine Y 30 (stored IK spine), touch / hand drag | 94.21 / 55.53 | 0.00 / 12.28 (twist not readable) |
| combined IK-spine user pose, touch / hand drag | 1.91 / 17.22 | 0.00 / 5.05 (the hand target in this pose is beyond reach) |
| IK stretch on (all four 1): touch, hand drag, hips drag feet | 0.00, 0.03, 0.01 | 0.00, 0.03, 0.01 |
| stretch on with targets pulled 0.06 H out and down 0.04 H | 0.00, 0.06, 0.01 | same |
| follow sliders, parent switches | no new failure (K1 rows only) | no new failure, all at or under 1.02 |
| body control turned (TORSO-Spine Z 30 / Z 90 / X 15), zero-length hand drag | 143.66 / 540.85 / 46.67 | 65.43 / 182.31 / 32.96 (**K2**) |
| Euler: FK-UpperArm.R keys (10,20,30) to (30,40,50) and (40,100,0) to (60,120,10), zero drag at 11, keyed | 0.0 at every frame | 0.0 |
| Euler: FK-Hand.R X keyed 170 to 230 deg, zero drag at 11, keyed | value 200 rewritten as -160; mesh moves 124 / 352 / 270 / 0 / 234 / 401 / 134 at frames 3 / 5 / 8 / 11 / 14 / 16 / 19 | same (**K3**) |
| controls the map does not write: CHST-Spine in FK state | inert (0.00) | inert |
| controls the map does not write: HIP-Spine X 20 | 71.59 touch | 0.00 |

## 6. Fairness against the Rigify reference, and what this rig teaches

The comparison in the tester's table was not like for like. The Rigify reference used gain 1 everywhere, never had a written control under a full override, and never turned its body control. CloudRig, with gain 2 and an IK-overridden spine, went down kit paths the reference never ran (K1). Those paths broke. Rigify's spine did not. With LIKO on the frozen kit, CloudRig is at or better than the Rigify row on the rig-level tests:

| row | Rigify v3 | CloudRig (tester map) | CloudRig LIKO |
|---|---|---|---|
| kit touch, worst mesh | 89.19 | 112.25 | 0.23 |
| pinned hand: feet max, miss median | 8.83, 0.13 | 0.05, 18.31 | 0.157, 0.25 |
| pinned hips: miss median | 1.33 | 1.33 | 1.33 |
| memory worst | 213.44 | 198.04 | 0.00 |
| FK fit reach 0.5 | 0.00 | 100.20 | 6.33 (PJO 0.00) |
| rig drift re-read hand / foot | 94.5 / 60.0 | 1393 / 355 | 220.9 / 16.1 |

What the format could not say on this rig:
- that a body part's controls change with a switch (FK-Spine and FK-Chest, or CHST-Spine);
- that a control turns several joints by fractions, which come from the pivot sitting in the middle of a Stretch-To bone;
- that the true joint frame, roll included, is on the ORG layer and not on the deform bone;
- that the body control rotates;
- that an IK goal is clamped by a Limit Distance (the effective target is `IK-M-Foot`, not `IK-Foot`).

What a rig description would have to carry so nobody writes this map by hand, all measurable by nudging as `e1_spine_facts.py` does:
- per body part and per switch value, the controls, their pivots, and the fraction each control turns each joint (the table in section 1);
- the read bone for each joint (here the ORG bone) next to its skin bones;
- which controls are inert or overridden in which state;
- the effective IK goal and its reach limit, with the stretch property;
- rotation-carrying body controls;
- the rotation mode and the range of each control's channels (Euler continuity).

## New defects

| # | where | defect | number | fix |
|---|---|---|---|---|
| K1 | kit, `puppet.py` `Rig.write` | a control with gain other than 1 is stored in `M_t` with its unscaled orientation (`Mc[:3,:3] = Ra`), so its children are written against a parent turned by 1/gain of its real angle; and gain other than 1 forces the absolute write | T: FK fit 100.2, touch 103, hand from rest 20.6, re-read drift 1393. One-line fix (`rb @ B` for gained controls): 6.33 and 0.25 in FK, but 152 to 353 mm when the gained control is overridden (IK spine) | predict a gained control from what is really written, and from the evaluated matrix when a constraint overrides it; keep the relative write for gains; or forbid gains on controls under override |
| K2 | kit, `Rig.write` (translate item) | the body control's rotation is replaced by its parent frame (`Ra = rb`), so a turned TORSO-Spine snaps back to 0 on any touch; the kit's starts only translate the body control, so no test sees it. The same code runs for Rigify's torso (code reading, not run on Rigify) | 65 mm at 30 deg, 182 at 90 deg (LIKO); 144 / 541 on T | write the body control relative to its press matrix (rotation kept, change applied) |
| K3 | kit, `_set_basis` | Euler written without a compatible reference: 200 deg becomes -160, the key makes the curve sweep the long way | mesh up to 401 mm between keys | `to_euler(mode, previous)` |
| K4 | kit, `check_map.py` line 95 | hinge axis compared against a control axis that does not turn the joint (Stretch-To roll axis) | toe_L reports 0.0 instead of 2.31 deg | skip axes turning the joint under 1 deg |
| K5 | kit, `check_map.py` | a joint on a non-deform bone is a "problem" and stops every posing check, though the guide says it is allowed | PJ/PJO cannot be checked | make it a note |
| K6 | kit, `rig_tests.py` starts | every start sets the spine to FK through the map's switch (a limb with no IK target resolves to FK even for `set_mode("ik")`); the stored state of the file is never tested | stored-state hand drag 7.87 on T | add "as stored" starts |
| K7 | report | memory rows mislabelled (CHST-Spine and HIP-Spine swapped); "roll lost on write" is a read loss; "other joints 40 to 134 mm" includes the dragged arm and the solver's own motion | see "What changes" | |
| K8 | check message | "a constraint overrides it" on FK-Shoulder.R is the writer's own misprediction (K1) | 61.2 | report "prediction off" separately |

Rig-specific, not kit: spine pivots in the middle of Stretch-To bones (0.5 fractions); spine twist invisible on DEF-Spine and DEF-Chest; the stored IK spine has one rotation control; roll counter-rotation (0.10) on the first segment bones; Limit Distance reach clamp with stretch off and near-straight rest legs.

Remaining small misses with LIKO, with their causes: spine twist (FK-Spine or FK-Chest Y 30: 12.7 mm hand miss; read error 97 mm, because the twist is not readable); the tester's spine and clavicle box limits (0.45 and 0.4 rad, which clamp 30 deg user poses: kit pinned rows FK-Shoulder.R X 11.8); IK targets beyond reach (hand rows up to 15 mm, hips rows up to 88 mm).

## What an animator would notice

| what | tester map | LIKO |
|---|---|---|
| drag a hand once from rest | 20.6 mm off the cursor | 0.25 (stored IK state 0.03) |
| touch anything after posing the spine or hips | up to 103 mm | 0.00 |
| touch anything after turning the whole body (TORSO-Spine 30 / 90 deg) | 144 / 541 mm | body turns back: 65 / 182 mm |
| hips drag with a foot target beyond reach (or a tilted pelvis with straight IK legs) | foot slides 88 mm (16.5 mm from a 20 deg tilt) | same; the rig alone does the same |
| a keyed rotation past 180 deg, touched and keyed | curve sweeps, up to 401 mm between keys | same |
| drag from an FK-twisted spine | 60 mm | 12.7 mm |
| drag a hand after rolling the upper arm and bending the elbow | 28 mm | 0.94 (LIK), 0.12 (LIKO) |

## Not checked

- Puppet-only drift and magnet, round trip, foot hold over time, writer test, heavy meshes, timings (solver-only or unchanged by the spine map; not rerun).
- K2 on the Rigify rig (code reading only), and K1 on any other rig.
- A proper fix for K1 (the one-line diagnostic breaks the overridden state).
- Whether LIKO's even-share assumption holds for long drags beyond 0.5 H, or with share weights other than the tester's.
- Spine twist read from the B-bone curve or the ORG `Spine` / `Chest` bones (only control-bone joints tried).
- NLA, interpolation other than Bezier, windowed runs, other CloudRig subjects, other parent-switch values beyond those listed.

## Files (all in `v3_engines\cloudrig\review\`)

- `REVIEW.md` (this file).
- `scripts\`:
  - `run.sh` (runner);
  - `e1_spine_facts.py` (control fractions, both spine states);
  - `make_maps.py` (map variants);
  - `e2_eval.py` (fit, touch and drags per map; `FITMODE=ik` for the IK state);
  - `e3_misc.py` (twist, reach, memory, stretch on, follow and parents, body turn, Euler);
  - `e4_gap.py` (IK gap after a pelvis tilt);
  - `e5_keep.py` (keep split into the dragged arm and the rest of the body).
- `maps\`: `v_T`, `v_G1`, `v_NS`, `v_S1F`, `v_S2F`, `v_S2F_H0`, `v_S2I`, `v_LIK`, `v_LIKO`, `v_PJ`, `v_PJ2`, `v_PJO` (`.json`).
- `frozen\`: byte copy under test. `code_fix\`: the same with the one-line K1 diagnostic in `puppet.py` (sha256 9c9ee5dc...).
- `out\`:
  - `e1_spine_facts.json`;
  - `e2_<map>[_fit|_fitik|_fitfk].json`;
  - `e3_<map>*.json`, `e4_gap.json`, `e5_keep_<map>.json`;
  - `check_<map>\check_map.json`;
  - `kit_T\`, `kit_LIKO\`, `kit_PJO\` (kit rig-level results on my copy).
- `logs\`: one log per run.
