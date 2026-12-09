# Preparation report: second test of the rig measurer

Preparation only. The measurer was run on three files, all Rigify: `rigify__biped_light`, `rigify__leg_single`, `rigify__quad_dog`. Nothing else was measured.
Build: `5.4.0 Alpha daac4b00d943` (built 2026-12-08). The earlier experiment used `eee8ff2b189a` (built 2026-12-04).
Everything is in the record folder.

## 1. What was done, and the numbers

### 1.1 Frozen code (`code/frozen/`)
- Five files copied from the first test's record (`code/`): `measure_frozen.py`, `score.py`, `truth.py`, `rigload.py`, `run_measure.py`. Real Python, none is a Git LFS pointer (no `git-lfs` header in any). `measure_frozen.py` is byte-identical; in the published copies of the other four only folder-path constants were replaced (see `EDITS.md`), so their hashes differ from the list below, which is that of the files used in the runs.
- sha256 (also in `code/frozen/SHA256.txt`, re-checked at the end, unchanged):
  - `measure_frozen.py` 5a8c264da551393b431eed8286f2af9c52c7fefd178eb97395f9035b61b0bf99 (equals the hash in the earlier freeze record)
  - `rigload.py` 2e61a559c96b5083e6b16f48e250a2e4ad828c29e27d1637270e18789fd2c41d
  - `run_measure.py` fb9571a0881de62d3724c0ff961db879d15dc1a070cf1a5bcfda9fbb25a6ae9f
  - `score.py` 4f3c9a2316c5f37d7a2740a271048447498ec958f0e838e986e6a26a639a36e6
  - `truth.py` efd3033572e12eb4195aa9777c1e8dba91b442825c89ae548cabe7259fe6c15e

### 1.2 What the wrapper does differently (`code/run_master.py`)
The measurer itself (`measure_frozen.collect` and `analyse`) is called unchanged with the earlier default options. The wrapper replaces `frozen/run_measure.py` and `rigload.py`, which could not be used as they are (rig paths of the old library, a fixed output folder of the first test, and a rig list with no master-file entries). It differs in four ways:
1. It does not reopen a file. The split file is opened by the command line.
2. It chooses the armature that the bound mesh points to (armature modifier, else armature parent). The frozen loader chooses the armature with the most deform bones; in each split file the metarig is also present with a similar count (29 against 35 deform on the biped, 5 against 6 on the leg), so a metarig could win on another file.
3. It writes to `results/` of this folder.
4. It passes no "extra tracked bones". The earlier Rigify run passed a file of 22 `ORG-` bones to be tracked as well; here the truth names deform (`DEF-`) bones directly.
New scoring code that sits next to the frozen scorer: `code/score_master.py` (calls the frozen `score_rig` unchanged for the 22-joint case and adds: valid and partial lists, any-route, IK end and pole, IK/FK switches, a generic joint list). Other new code: `run_one.sh`, `run_set.sh`, `summarize_run.py`, `verify_truth.py`, `finalize_truth.py`, `dump_rig.py`, `dump_text.py`, `inspect_file.py`, `cost_estimate.py`, the two `make_truth_*.py`.

### 1.3 The Rigify biped, end to end (`results/mF_rigify__biped_light.json`, `summary_mF_rigify__biped_light.txt`)
- The measurer ran without error. Rig left unchanged (hash equal before and after). Three runs gave bit-identical response arrays (maximum difference 0.0) on all three files.
- 222 pose bones, 35 deform bones (all weighted), 76 candidate controls, 2690 evaluations, 3.1 s in the measurer (1.0 ms per evaluation), 18 switch candidates of which 14 flipped.
- Score against the verified truth table (`truth/rigify__biped_light.json`): **21 of 22 joints right (strict)**. The one miss is `spine1`, which has no control of its own in the table, and the measurer names the world `root`. Truth control is in the measurer's qualifying list for 21 of 22.
- Score against a table in the earlier convention (`truth/rigify__biped_light__oldstyle.json`: hips = `hips`, spine1 and spine2 = none, spine3 = `chest`): **18 of 22 strict, 20 of 22 with the truth control in the qualifying list**.
- Body control: `torso`, right (as before). IK ends: 4 of 4 limbs found (`hand_ik.L/R`, `foot_ik.L/R`; the measurer reports the foot end as the toe bone). **Poles: 0 of 4.** IK/FK switch property `IK_FK`: 4 of 4 found, all default 0 (IK). Of 19 other switch properties in the table (follow, parent, pole on/off, stretch) it finds 10, of which 6 change a constraint influence. False IK ends: `foot_spin_ik.L/R`, `forearm_tweak.L/R`, `shin_tweak.L/R`. Limb mirror pairs 0 of 8 (18 pairs in all).

### 1.4 Differences against what the earlier experiment reported for its generated Rigify human

| Item | Earlier (FINDINGS, FIRST_REPORT, per-rig report) | Here | Explained? |
|---|---|---|---|
| Strict score, earlier table convention | 18 of 22 | 18 of 22 | Same four misses: hips (`torso` measured), spine1 (`root`), spine2 (`spine_fk.002`, only at switch state 1), spine3 (`spine_fk.003`, state 1). The earlier results reproduce on a new Rigify. |
| Truth control in qualifying list | 20 of 22 | 20 of 22 (old convention) | Same. |
| Score after the earlier reviewer's audit | 21 of 22 | 21 of 22 (verified table) | Same number. The verified table here agrees with the reviewer's finding on spine1 (none), the spine controls (`spine_fk.002` and `.003` valid, `chest` not 1:1), and hips (a pelvis control that carries the whole body). |
| Body control | `torso`, right | `torso`, right | Same. |
| IK/FK switches | 4 of 4 `IK_FK`, default 0 | 4 of 4, default 0 | Same. |
| Switch sources | 20, of which 16 change an influence | 18, of which 14 | Not checked which two are missing. The earlier rig had a face rig and fingers (706 bones), this one has neither; two face-related properties are the likely reason. Not verified. |
| Limb mirror pairs (v1) | 0 of 8 | 0 of 8 | Same. |
| Pole switch | defect 3: never flipped, listed in FINDINGS | poles 0 of 4 | Reproduced: `pole_vector` drives a constraint mute, not an influence, so the pole is never switched on; with `pole_vector` on, the pole controls pass a posing check in all four limbs. |
| Wrong state reported | defect 1 | `foot_fk.L`, `uarm_L` and others are reported at state 1 (everything flipped) | Reproduced. |
| Pose bones / deform / tracked | 706 / 160 / 182 | 222 / 35 / 35 | The rig is a different, smaller one (no face, no fingers). The earlier run tracked 22 extra `ORG-` bones; this one none. |
| Candidate controls | 216 | 76 | Follows from the smaller rig. |
| Evaluations | 4752 | 2690 | Follows from fewer candidates, similar number of states. |
| Time in the measurer | 15.6 s | 3.1 s | Fewer evaluations (0.57 times) and 3 times fewer bones, so 1.0 ms instead of 2.99 ms per evaluation. Also another machine load and another build. |
| Mesh | rigid stand-in mesh made for the test | real mesh, automatic weights | The earlier report said weights were artificial. Here the weights are automatic and not cleaned. Every one of the 35 deform bones has weights. Whether this changes any result is not tested. |
| Bone visibility | earlier report: all candidate controls visible, shaped, selectable | not compared; only `ORG`, `MCH`, `DEF` collections are hidden here too (from the collection list) | Not compared further. |

Not explained: why the switch sources are two fewer (see above), and whether anything in 15.6 s against 3.1 s beyond the model of section 5 is caused by the build or by load.

### 1.5 The truth table (`truth/rigify__biped_light.json`, `TRUTH_GUIDE.md`)
- Written by reading bone names, parents, constraints, locks, collections, custom properties and the Rigify UI text block (for the IK/FK and pole properties and the IK control names). Not by running the measurer. I did look at the shape of a few measurer output items (the switch record format and the first two IK candidates) before the table was final, but not at its `fk` answers.
- Then checked by posing with `code/verify_truth.py` (it does not use the measurer). Result: 27 primary claims, 13 `reject` entries, 42 pose tests, 0 disagreements after correction. The draft written from reading alone had 31 primary claims; **5 were overturned** (hips for `hips`; `upper_arm_ik` and `thigh_ik` as IK controls of upper arm and thigh, both sides) and `chest` as control for spine2 and spine3 was rejected. That is 16 % of the primary claims in a draft written by one careful reader, which supports "pose every claim" (the earlier experiment: tables wrong on 3 of 8 rigs).
- The old-convention variant was rebuilt from the earlier reports' text because the original file was not available.

### 1.6 Beyond bipeds
- `rigify__leg_single` (49 bones, 6 deform, 17 candidates, 365 evaluations, 0.16 s, rig unchanged): runs. The measurer finds the foot IK end (`foot_ik.L`), the IK/FK switch `thigh_parent.L[IK_FK]`, and a valid control for each of the four joints. Against a small posed table (`truth/rigify__leg_single.json`, 4 joints): strict 3 of 4, any route 4 of 4: the toe is reported as `toe_ik.L` (valid in the IK route, my table has `toe_fk.L` as the FK control). The measurer names `thigh_fk.L` as the body control, which is wrong for a part with no torso (truth: none). Poles 0 of 1. This is the second worked truth table, and it shows that the generic scoring path (new code, asserted equal to the frozen scorer on the biped) works on a non-human list.
- `rigify__quad_dog` (283 bones, 46 deform, 95 candidates, 2675 evaluations, 3.9 s, rig unchanged): runs. It reports body control `torso`, IK ends on all four feet (`foot_ik.L/R`, `front_foot_ik.L/R`, plus the false ones `*_tweak`), 19 switch properties (15 flipped), and 24 mirror pairs. No truth table was written for the dog, so there is no score. Looking at its FK answers by eye: spine joints often get `torso` (carries children, pivot 60 mm), one deform bone gets a control called `spine.003`, the twist half-segments get the same control as the segment above. This is not a result, only what it prints.

### 1.7 Cost (`results/cost_estimate.json`, RUN_PLAN.md section 3)
Timed three times each (identical counts and results): leg_single 0.16 s, biped_light 3.1 s, quad_dog 4.0 s. For all 79 files from the manifest bone counts: about 11 minutes if every engine behaves like Rigify (candidates 0.34 of the bones), about 33 minutes if all bones are candidates (the case for the heavy rigs of the earlier experiment), plus about 2 s of start-up per file. The model: time = candidates x evaluations per candidate x 0.0047 ms per pose bone x bones; it grows with the square of the bone count; the earlier table's 11 rigs give the 0.0047 (range 0.0035 to 0.0065) and the 18 to 37 evaluations per candidate. It fits the earlier 706-bone Rigify (22 s model, 15.6 s measured) and the first test's 2216-bone production rig (about 480 s, 606 s measured) within 30 % and underestimates the three timed files by up to 40 %.

## 2. What was not checked

- Any engine other than Rigify. In particular: whether the IK/FK switches of ARP, CloudRig, Rig Creator and Mixamo change the limb response headless with scripts off (RUN_PLAN.md makes this a check for the testers); whether the wrapper chooses the right armature on ARP files (those files have `_char`, `_rig`, `_cs`, `_mesh` collections).
- Any other file than the three. The cost for 76 files is an estimate.
- Truth tables for the dog and for any non-Rigify rig. The generic scorer was tested on the biped (agrees with the frozen scorer) and the leg only.
- Whether the weights (automatic here, rigid stand-in earlier) change any result; the two rigs also differ in size, so the two effects cannot be separated from this data.
- Whether the verification check, written by the same person as the table, is itself biased. A second person should re-pose with other steps (RUN_PLAN.md section 5).
- The pole controls of the dog were not posed (biped and leg were, with `pole_vector` on); the measurer's pole finder was not run with the pole switched on (that would be a change of the measurer).
- Mirror scoring was not extended to subjects other than the human 22.
- Interactive behaviour (undo, modified flag): not tested, as before.

## 3. Files

- `code/frozen/` frozen files and `SHA256.txt`; `code/run_master.py` wrapper; `code/run_one.sh`, `run_set.sh`; `code/score_master.py`, `summarize_run.py`, `verify_truth.py`, `finalize_truth.py`, `cost_estimate.py`, `make_truth_rigify_biped.py`, `make_truth_rigify_leg_single.py`, `dump_rig.py`, `dump_text.py`, `inspect_file.py`.
- `truth/rigify__biped_light.json` (verified), `truth/rigify__biped_light__oldstyle.json` (earlier convention), `truth/rigify__leg_single.json`.
- `results/`: for the three files, tag `mF` (`.json`, `_resp.npz`), repeat runs `t2`, `t3`, `summary_mF_*.txt`, `scores_mF.txt`, `scoreM_*.json`, `cost_estimate.json`. `logs/`: the run logs.
- `TRUTH_GUIDE.md`, `RUN_PLAN.md`, this file.
