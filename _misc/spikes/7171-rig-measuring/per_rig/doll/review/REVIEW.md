# Review of the wooden doll investigation (spike 7171)

Reviewed: `per_rig\doll\RIG_REPORT.md` and its scripts. Everything here was rerun with my own code in `review\code\`.
Offline: the shared response data (`results\*_resp.npz`) and the shared analysis code (`code\measure_v2.py`, copied to
`review\code\measure_rev.py` with only a feature-dump hook and a `body_gate` parameter added). Live: the build named in the brief,
`-b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` and TMP under `review\tmp` (`review\bf.sh`), one instance
at a time. Nothing was written outside `review\`, nothing on C:. (A `measure_frozen.cpython-311.pyc` in the shared `code\__pycache__`
got a new date at 23:15 during my work. I never import that module and all my runs disable bytecode writing. It comes from another
agent running at the same time.)

## Verdicts in one table

| # | claim | verdict |
|---|---|---|
| 1 | reproduction: frozen 17, v2 6, chain B 8, body `waist` | **holds** |
| 2 | truth audit: hips, feet, toes | **mostly holds**, but the foot verdict is too generous (see below) |
| 3 | rule R: 169/198, 108/132, structure "pivot and mixed before shape" | **numbers hold, the generalisation does not**. Leave-one-rig-out gives the doll 6 to 13, not 18 |
| 3b | body gate 0.95 | **numbers hold, does not generalise**. LOO body score 5 to 6 of 9, frozen has 6 |
| 4 | name-free labelling 96 -> 123, no rig worse | **numbers hold**. Two of the five fixes help only the doll. One fix alone makes Rigify worse. The chain comparison is not like for like |
| 5 | switches | **holds**. A generic flip-and-remeasure finds the same meaning without the picture |
| 6 | "rule R, 0 hand corrections" | **wrong**. No solver was run. My write-back test: the feet and toes miss on every target, also with the twist caveat applied |

## 1. Reproduction: holds

My own ranking code on the shared data reproduces exactly: frozen V0 doll 17/22 (misses hips, foot L/R, toe L/R), v2 6/22,
rule R 18/22. All nine rigs: V0 153, v2 158, R 169. Held-out six: 92, 97, 108. Body control at gate 0.90 is `waist`, truth `waist.001`.
Chain B with `guess.py` bones: V0 8, v2 5. Mirror pairs: v1 makes 28 pairs on the doll, 4 wrong, truth pairs 7 of 8. v2 makes 27, truth pairs 8 of 8.
Check of the harness: my in-memory ranking gives the same best control as the shared `analyse()` for every bone of every rig under V0, v2
and R (0 mismatches, `logs\score.out.txt`). So the investigator's `exp.py` stable-sort shortcut does not change anything.
Files: `code\rev_extract.py`, `code\rev_score.py`, `code\rev_mirror.py`, `logs\score.out.txt`, `logs\mirror.out.txt`.

## 2. Truth audit: mostly holds

Live probes, `code\rev_live.py` part B, `results\live.json` `B_foot`, rotations of 0.05 / 0.2 / 0.4 / 0.8 rad about each local axis:

- `foot.L` / `foot.R`: X and Z do nothing (0.00 deg). Y (own twist) works 1:1. Confirmed.
- `Toe.L` / `toe.R`: same, twist only. Confirmed.
- `Bone.013` / `Bone.014`: bends the toe about X and Z at exactly 1.000, nothing else moves. Confirmed. "Measurement right, truth wrong" holds for the toe.
- `heelroll.L`: X ratio 1.125 / 1.087 / 1.042 / 0.971, Z 1.207 / 1.205 / 1.196 / 1.167, Y 0.146. So it flexes, and the ratio is not constant (it falls with angle). It also twists the toe a little (Z 0.4 rad gives -6.7 deg toe twist).
- Hips: `waist.001` is right. Confirmed.

The truth error was not invented to excuse misses. The earlier solver spike already recorded it
(`7176-native\src\_misc\spikes\7175-full-body-solver\RIGS_ROUND2.md`, wooden doll: "the foot and toe bones are held by the rig's own IK at
full influence ... The feet only turn through the foot roll controls, which were not tried").

**What the investigator missed.** The foot is aimed at `IKfoot.L`. Its parents are `toeroll.L > heelroll.L > heelsidel.L > heelsider.L > footcontrol.L`,
and `footcontrol.L` has **no parent** (`results\foot.json`). So the foot target sits in world space. The foot does not follow the leg
or the body. `heelroll` turns the foot about the ankle only while the ankle is where it was at rest (`heelroll`'s head is 32 mm from the ankle).
The investigator's own log shows it: translating `waist.001` by 0.3 turns `foot.L` by **125 deg**, and rotating `waist.001` by 0.4 rad turns the
torso and legs 22.9 deg but the foot only 2.3 deg (`per_rig\doll\logs\live.out.txt`, lines 7-8). The report read this as "`waist.001` moves 100 %
of the mesh". So "both valid, neither complete" is too generous for the foot. Neither `foot.L` nor `heelroll.L` is an FK foot control once the
leg or body moves. On this rig the foot is always IK, whatever the "leg" switch says.

## 3. Rule R and its generalisation

### The numbers hold
720-order grid (six features ik, carry, pivot, mixed, shape, dof; same tail as the investigator): best 171, R 169, 3 orders strictly better,
median 160. Shape first: 120 orders, mean 156.1, doll always 6. Pivot and mixed before shape: 240 orders, mean 162.7, doll always 18,
others mean 159.3. All as reported. One small error: the best orders beat R by **2 points on Jill** (spine3, head), not one.

### The structure claim is carried by the doll alone
Same grid, sums without the doll (`logs\loo_detail.out.txt`):

| class of orders | all nine, mean | without the doll, mean | without doll and cartoon, mean |
|---|---|---|---|
| pivot and mixed before shape (240) | 162.7 | **144.7** | 128.8 |
| all other orders (480) | 159.3 | **148.3** | 129.7 |

Without the doll the "pivot and mixed before shape" class is **worse** than the rest. The structure "is what matters" only because the doll is in the sum.

### Leave-one-rig-out (the number that matters)
Choose the order on eight rigs by the A-strict sum, score the ninth. When several orders tie on the eight, I report min / mean / max on the
held-out rig over all tied orders (no tie-break of mine). `code\rev_loo.py`, `logs\loo.out.txt`, `results\loo.json`.

Grid G6 (the investigator's 720 orders):

| held out | tied best orders | held-out score min / mean / max | rule R is among the best on the 8 | frozen V0 | v2 | R as reported |
|---|---|---|---|---|---|---|
| sky | 3 | 21 / 21 / 21 | no | 21 | 21 | 21 |
| Rigify | 3 | 18 / 18 / 18 | no | 18 | 18 | 18 |
| Mixamo | 3 | 22 / 22 / 22 | no | 22 | 22 | 22 |
| cartoon | 12 | 16 / 17.0 / 20 | no | 5 | 21 | 20 |
| Jack | 3 | 20 / 20 / 20 | no | 20 | 20 | 20 |
| Jill | 8 | 18 / 18.75 / 20 | yes | 18 | 18 | 18 |
| MrBHead | 3 | 18 / 18 / 18 | no | 18 | 18 | 18 |
| **doll** | 12 | **6 / 8.33 / 13** | **no** | 17 | 6 | 18 |
| Rain | 6 | 12 / 13.0 / 14 | no | 14 | 14 | 14 |
| **sum** | | **151 / 156.1 / 166** | | 153 | 158 | 169 |

- With the doll held out, the eight other rigs prefer orders that put shape before mixed (one cartoon joint, `spine2`, decides it). Those give the
  doll 6 or 13. Rule R is never chosen.
- Leave-one-group-out (Jack and Jill together, they are one rig): sum 148 / 152.8 / 162.
- A wider grid (5040 orders, nmoved also free) gives the same picture: sum 148 / 154.2 / 166, doll 6 / 8.33 / 13.
- Honest out-of-sample estimate: about **151 to 166, mean 156**, against the reported 169. That is no better than v2 (158) and about the
  same as frozen (153). The doll gain (+1 over frozen, +12 over v2) does not survive.

### Body gate
Gate table 0.80 to 1.00 (`results\loo.json` `gate_table`): 7 of 9 right at 0.93 to 0.96 and at 1.00, 6 of 9 at 0.90. Leave-one-out on the gate:
sky wrong (always), MrBHead held out -> the eight pick 1.00 -> MrBHead wrong, Rain held out -> 0.93 to 0.96 -> Rain wrong, doll held out ->
13 gates tie (0.85 to 0.96 and 1.00), the doll is right on 5 of them. Expected held-out body score: **about 5.4 of 9**, against 6 of 9 for the
frozen 0.90 and the reported 7 of 9. The 0.95 gate is fitted.

The investigator did say the rule was designed on the doll and that the gain is not independent. That disclosure is correct. The leave-one-out
shows the gain is not just "not independent": it is absent.

## 4. Name-free labelling

`code\rev_label.py` (uses `label_rev.py`, the investigator's `label2.py` with knobs added), `logs\label.out.txt`, `results\label_subsets.json`.

- 96 -> 123 with all fixes, no rig worse, doll 16 -> 22: **reproduced**.
- Per fix, alone: toe +20 (Rigify, Jack, Jill, MrBHead, doll), spine +3 (MrBHead +1, doll +2), **hand +1 (doll only)**, short-bone rule **0 alone,
  +1 on the doll only in combination**, length prior +5 overall but **Rigify 11 -> 9** when used without the toe fix. So "no rig worse" holds for
  the shipped combination, not fix by fix, and the report's "the toe, hand and spine fixes helped other rigs" is wrong for the hand fix.
- The length prior also has a leg prior (1.0 : 0.95 : 0.4 : 0.25) that the report does not mention. It changes nothing on any rig.
- The arm prior is not what makes the doll work: equal proportions 1:1:1:1 or 0.4:1:1:0.5 keep the doll at 22 and raise the total to **127**
  (Rigify 17, Jack 18). A textbook-like 0.15:1:0.85:0.3 gives 121. The short-bone fraction 0.25 can be 0.4 or 0.6 with no change; 0.10 or 0.15 lose the doll's forearm.
- Chain comparison is not like for like. The report compares names-free + rule R (103) with **frozen** + `guess.py` (137). Same order on both
  sides: names-free + R **103**, `guess.py` bones + R **153** (doll 18 against 9). With V0: 102 against 137. With v2: 91 against 149.

Verdict: real progress on the toe; the doll-specific parts (hand protection, short-bone rule, the exact prior) are fitted to this rig but cheap and harmless
on the other eight. Names-free labelling is still far behind name-based bones overall (gap 50 joints under R, not 34).

## 5. Switches: holds, and a generic measurer can find the meaning

`code\rev_live.py` part C, `results\live.json` `C_switch`, `C_ik_*`. Generic recipe, no names, no picture:
1. Driver graph: the only driver sources are `Bone` LOC_X and `Bone.008` LOC_X (TRANSFORMS, local space).
2. Flip each source alone (set it to 1), re-measure the 1:1 response of the joint controls:
   - `Bone` = 1: IK influence of `arm.L`, `forearm.L` goes 0 -> 1. The FK response of `arm.L` and `forearm.L` drops from 1/1/1 to 0/0.26/1 (only twist left). Nothing else changes.
   - `Bone.008` = 1: IK influence of `lap`/`leg` on both sides 0 -> 1. FK responses of both thighs and both shins die the same way.
   - So: value 0 = FK works, value 1 = FK dead -> 0 is FK. `Bone` acts on the left arm only, `Bone.008` on both legs. The joint labels name the limb.
3. Translate the IK targets in each state: with `Bone` = 1, `handIK.L` moves the left hand and fingers; `handIK.R.001` never moves the right arm in any state.
   So the right arm IK is dead, as reported. `kneetarget.L` never moves anything (overridden by the chain-2 leg IK).
   The frozen measurer missed the arm IK because of its "opposite senses" test on a straight arm; a plain "translating it moves the chain end" test finds it.
4. Extra: in the default (FK) state, translating `footcontrol.L` turns `foot.L` 39 and `Toe.L` 48 (deg or mm). The foot pin is active in FK mode.
   The measurer's IK test skips one-bone chains (`len(chain) < 2: continue`), so it can never report this pin.

## 6. "0 hand corrections with rule R": wrong, and no solver was run

The report's count is inferred from the per-joint audit. I found no solver or write-back run in `per_rig\doll\code`.

My write-back test (`code\rev_live.py` part D): three random target poses on the truth skeleton (20 deg about a random axis per joint, hips
moved 6.7 cm, legs follow the hips, feet follow the shins). Each variant may only move the controls it names; Gauss-Newton on finite differences of
the evaluated rig, 3 sweeps. Pass = within 1 deg and 1 mm. `logs\writeback_summary.txt`, `results\live.json` `D_writeback`.

| controls used | joints off, seed 1 / 2 / 3 | worst other joint | worst foot or toe |
|---|---|---|---|
| truth | 4 / 4 / 4 | 0.00 deg / 0.01 mm | 62.8 deg / 72 mm |
| frozen V0 (body `waist`) | 8 / 8 / 8 | 0.00 deg / **74 mm** (legs left behind) | 60.7 deg / 113 mm |
| v2 | 21 / 21 / 21 | 51 deg / 249 mm | 80 deg / 392 mm |
| **rule R** | **4 / 4 / 4** | 0.00 deg / 0.01 mm | **62.4 deg / 72 mm** |
| rule R + own-axis twist on foot and toe (the report's caveat) | 2 / 2 / 4 | 0.00 / 0.01 | 59.6 deg / 71 mm |
| best LOO order for the doll (`carry,pivot,shape,mixed,...`, gate 0.90) | 19 / 19 / 19 | 39 deg / 178 mm | 60 deg / 113 mm |

Follow-up on the left foot (`code\rev_foot.py`, `results\foot.json`):
- Leg at rest, foot and toe given 10 to 30 deg: rule R alone misses by 3 to 24 deg (no twist). R + twist reaches 0.0. So the report's caveat is right **at rest**.
- Thigh and shin posed 20 deg, foot should keep its pose relative to the shin: R misses by 10 to 89 deg; adding the twist does not help (5 to 89 deg).
- Adding `footcontrol.L` translation as an unknown: reached (0.0, one toe 3.2 deg).

So rule R poses 18 of 22 joints exactly (as does the truth), but the feet and toes are wrong whenever the legs or the body move. The fix needs a
foot IK control (`footcontrol`) in the description, which the measurer cannot produce today (point 5.4). The ratio caveat (1.12/1.21) is minor
by comparison; the ratio does drift (1.125 at 0.05 rad, 0.971 at 0.8 rad), so a constant measured ratio would also be off for large flexes.

## New findings (not in the report)
1. The doll's feet are always IK-pinned to a world-space target (`footcontrol.*` has no parent). Body and leg moves break the feet. The
   investigator's own log shows a 125 deg foot turn for a body translation.
2. The leave-one-out result for rule R and the gate (section 3).
3. The structure "pivot and mixed before shape" is worse than average once the doll is removed.
4. Two labelling fixes help only the doll; equal arm proportions beat the doll-tuned prior on all nine rigs.
5. The like-for-like chain gap is 153 against 103 under rule R.
6. A generic flip-and-remeasure recovers the switch meaning, the side and the dead right-arm IK.

## What I did not check
- The per-joint 0.4 rad audit of the other truth controls (spine, arms, legs); my write-back test reaches them exactly, which covers most of it.
- Mirror-pair axis maps; the "(6)" and "(1)" measured-pair counts.
- Whole-file loading (both files fail here too, same "Corrupt .blend" errors in `logs\live.out.txt`), the `.blend1` comparison, the Geometry Nodes modifier, mesh-level errors (I measured bones, not vertices).
- Rigs outside the nine. Larger or smaller target angles than 20 deg in the write-back test. The IK state (switches at 1) in the write-back test.
- The investigator's `measure_v3.py` and `build_feats.py` in detail: I replaced them with my own extraction and got identical numbers.

## Files
`REVIEW.md` (this), `bf.sh`. `code\`: `measure_rev.py` (shared v2 + hook), `rev_extract.py`, `rev_score.py`, `rev_loo.py`, `rev_loo_detail.py`,
`rev_label.py`, `label_rev.py`, `rev_mirror.py`, `rev_picks.py`, `rev_live.py`, `rev_foot.py`. `results\`: `feat_<rig>.json`, `loo.json`,
`label_subsets.json`, `doll_picks.json`, `live.json`, `foot.json`. `logs\`: stdout of every run.
