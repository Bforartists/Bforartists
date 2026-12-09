# Rigify human: per-rig report (spike 7171)

Folder: `D:\bfa_spikes_work\7171-measure\per_rig\rigify\`. All paths below are relative to it unless they start with `..\..\` (the shared spike folder, read only). Build and way of running: `bforartists.exe -b --factory-startup`, fresh `BLENDER_USER_RESOURCES` on D: per run (`bf.sh`). Nothing was written on C:.

## 1. Reproduction

I reran the frozen measurer (`code/measure_frozen.py`, sha256 `5a8c264d...bf99`, same as `..\..\results\FREEZE.txt`) on `..\..\rigs\rigify_human.blend` with the same extras file (`..\..\tmp\extra_rigify.json`). Raw output: `results/repF_rigify.json`, `results/repF_rigify_resp.npz`, log `logs/rep_rigify.out.txt`.

- **The response data are bit-identical to the first run.** Every array in `repF_rigify_resp.npz` differs from `..\..\results\devF_rigify_resp.npz` by exactly 0.0 (3568 x 182 x 3 rotation and position arrays, all switch states). The analysis block (fk, body ranking, mirror) is equal. Hash before = hash before of the first run; `unchanged: true`.
- Scores (`code/score.py`, output `results/score_repF_rigify.json`): A strict **18/22**, A truth control in qualifying list **20/22**, B 18/22 (B and guess-only reuse the first run's `guess_rigify.json`; I did not rerun guess.py), body control **torso, right**, mirror v1 **0/8**, v2 re-analysis (`results/score_devV2_rigify.json`) **6/8**. All equal to `..\..\results\TABLES.md`.
- Switches: 20 sources found, 16 change a constraint influence, 4 classed IK/FK-like (`IK_FK` on `upper_arm_parent.L/R`, `thigh_parent.L/R`), all four default to 0 = IK. Equal to FIRST_REPORT section 7. Cost 4752 evaluations, 15.3 s (first run 15.6 s).
- Differences found: none in numbers. One caveat on the inputs: the rig is the Rigify human generated **in this build** with a **rigid stand-in mesh** (`..\..\code\make_rigify.py`), not a real character. Weights are artificial, so "which bones are weighted" and every deform-bone count says nothing about a real mesh. Controls and constraints are real.
- Accident to disclose: I ran `..\..\code\switch_report.py`'s copy from my folder once, and the copy still wrote to the shared folder. It re-wrote `..\..\results\switches_devF_rigify.json` (8300 bytes, timestamp 23:06) from the unchanged `devF_rigify.json`. The script is deterministic, so the content should be the same, but I did not keep a copy of the old file to compare. **Not checked** byte for byte. I touched no other shared file.

## 2. Truth audit

Method: (a) the saved responses re-read per channel (`code/mylib.py`, `results/pivot_check.txt`); (b) a live headless session on the rig, in memory, never saved (`code/live_check.py`, `results/live_check.json`): rotate 0.3 rad about each local axis, read the evaluated pose of the ORG- and DEF- bones, in the file's default state and with all four limbs switched to FK; (c) a dump of every bone's collection, hide, select, shape, lock, constraint and parent data (`code/dump_rig.py`, `results/rig_dump.json`, `results/audit_table.txt`); (d) the earlier spike's own working code (`D:\bfa_spikes_work\7175-settings\code\harness.py` line 106).

### 2.1 What the spine really does (live numbers)

Rotation ratio = bone angle / applied angle, default state, bend axes (live, 0.3 rad; also equal to the 0.05 rad nudges in `repF`):

| control | ORG-spine | .001 | .002 | .003 | .004 (neck) | .006 (head) |
|---|---|---|---|---|---|---|
| hips | 1.00 | 1.00 | 0.25 | 0 | 0 | 0 |
| spine_fk | 1.00 | 1.00 | 0 | 0 | 0 | 0 |
| spine_fk.001 | 1.00 | 1.00 | 0.50 | 0 | 0 | 0 |
| spine_fk.002 | 0 | 0 | 0.50 | 1.00 | 0.50 | 0 (1.00 when limbs are FK, head_follow flipped) |
| spine_fk.003 | 0 | 0 | 0 | 1.00 | 0.50 | 0 |
| chest | 0 | 0 | 0.25 | 1.00 | 0.50 | 0 |
| torso, root | 1 | 1 | 1 | 1 | 1 | 1 |

- Every control that turns ORG-spine.001 at 1:1 also turns ORG-spine (the pelvis) at 1:1. No control turns ORG-spine.001 alone. There is **no independent control for spine1**. The truth ("none") is right.
- No control turns ORG-spine.002 at 1:1. Best is 0.5. The truth ("none") is right for the ORG bone. For the **DEF** bone `DEF-spine.002` the bend axes of `spine_fk.002` give 1.00 (the DEF bone stretches to the next tweak, so it moves more than the ORG bone). That is why the measurer (scored on DEF) finds `spine_fk.002`.
- The Rigify spine FK bones are shifted along the chain: `spine_fk`'s head sits at the head of ORG-spine.001 (z 1.157), `spine_fk.002`'s head at ORG-spine.002 (1.293), `spine_fk.003`'s at ORG-spine.003 (1.466) (`results/rig_dump.json`).
- `hips` and `chest` do **not** rotate their joint about its own head. Pivot of the bend axes (`results/pivot_check.txt`): `hips` on DEF-spine 220 / 215 mm (11 % of the height), twist only 46 mm; `chest` on DEF-spine.003 86 mm, twist 2.8 mm; `spine_fk.003` on DEF-spine.003 0.0 mm on all three axes; `torso` on DEF-spine 76 / 74 / 19 mm. They are in the "qualifying list" only through the twist axis (the measurer's own `mixed` flag).
- In the file as saved, **all 216 candidate controls are in visible bone collections, not hidden, selectable, and have a custom shape** (`results/audit_table.txt`, `meta.controls` in `repF_rigify.json`). `Torso (Tweak)`, where `spine_fk.*` live, is visible. FIRST_REPORT says "hidden by default". In this generated file it is not. Only `ORG`, `MCH`, `DEF` are hidden. I cannot say what a Rigify generated in the interface by hand would hide: **not checked**. So on this rig visibility, hide, select and shape separate nothing.
- The earlier spike's harness (`7175-settings\code\harness.py` line 106) overrides the skeleton file: it poses `hips = spine_fk`, `spine1 = spine_fk.001`, `spine2 = spine_fk.002`, `spine3 = spine_fk.003`. The truth table the first report scored against (`skel_rigify_after.json`: hips `hips`, spine1/2 none, spine3 `chest`) is a different file from the one that earlier spike really posed with. **The truth table is not the single truth of the earlier spike.**

### 2.2 Verdicts for every miss and a sample of hits

| joint | truth | measured (DEF, frozen v1) | verdict | evidence |
|---|---|---|---|---|
| hips | `hips` | `torso` | **both valid** (different meaning) | `hips` tilts the pelvis and falls off up the spine (1.0, 1.0, 0.25) and in the default IK state turns only 8 to 12 deform bones; it swings about a point 22 cm above the pelvis head. `torso` turns the pelvis about a point 7 cm from its head and carries the whole subtree (rigid fraction 1.0, 116 deform bones turned live). For an FK solver that assumes children follow, `torso` is the better one. For an animator who tilts the pelvis, `hips`. |
| spine1 | none | `root` | **truth right, measurement wrong** | no independent control exists (2.1). `root` is the world root: it turns every bone, and passes the 8 % pivot test only through its vertical twist axis (17 mm). Posing spine1 with `root` would move the whole character. |
| spine2 | none | `spine_fk.002` (only in switch state 1) | **both valid** | right for `DEF-spine.002` (bend ratio 1.00), wrong for `ORG-spine.002` (0.50). It also turns the next bones (0.5 on `.004`). Depends on which bone is "the joint". |
| spine3 | `chest` | `spine_fk.003` (only in switch state 1) | **both valid** | `spine_fk.003` rotates the joint about exactly its head on 3 axes (0.0 mm). `chest` is what an animator grabs in stock Rigify (collection `Torso`), but it pivots 86 mm away on the bend axes. Both visible and selectable in this file. For a solver the measured one is more exact. |
| neck | `neck` | `neck` | hit, confirmed | live: turns ORG/DEF-spine.004 only (1.0). It does not carry the head in the default state (`head_follow` 0), it does when the switch is flipped. |
| head | `head` | `head` | hit, confirmed | live: turns the head and 88 face deform bones. |
| clav_L | `shoulder.L` | `shoulder.L` | hit, confirmed | live: 1.0 on DEF-shoulder.L; with FK limbs it carries 25 deform bones. |
| uarm_L | `upper_arm_fk.L` | same | hit, confirmed, **dead in the default state** | live: turns the DEF upper arm by 0.0 rad while `IK_FK` = 0 (IK), 0.30 rad after flipping to 1. |
| thigh_R | `thigh_fk.R` | same | hit, confirmed, dead in default | same pattern (live check on the L side: 0.0 then 0.30 rad). |
| foot_R, toe_L | `foot_fk.R`, `toe_fk.L` | same | hit | in visible `Leg.x (FK)`, shaped, selectable, parent is an `MCH-` bone. |

Counting: strict A 18/22. After the audit: 3 of the 4 misses are "both valid", 1 (spine1) is a real measurement error. **Audited A = 21/22 for the frozen measurer, and 22/22 with the rule of section 3** (spine1 becomes "none", the other three stay as they are).

### 2.3 The ORG-counted-as-DEF scoring convention

`score.py` maps the truth bone `ORG-x` to `DEF-x`. I scored the same data on the ORG bones themselves (all 22 ORG bones are tracked as extras): **A strict 16/22 (DEF scoring 18/22)**. Changes: the two clavicles (ORG-shoulder.x: best is `root`) and spine joints (hips: `spine_fk.001`, spine1: `spine_fk`, spine2: `tweak_spine.002`, spine3: `root`). So the convention is worth +2 and hides that the same measurer gives different answers for two bones with the same head. Which one is "the joint" decides what the solver poses: ORG is what the earlier spike's solver reads, DEF is what the mesh follows. In the tracked tree an ORG bone is also the **parent** of its own DEF twin (`DEF-shoulder.L` -> `ORG-shoulder.L`), a trap for any "does the control turn the parent" rule (handled in 3.2).

## 3. The separating signal

### 3.1 What goes wrong, for every real miss, on this rig

- spine1: the best-ranked control is the world `root`. Info that separates it from the real answer ("no control"): **every control that passes also turns the joint's parent bone at 1:1**. A real FK control of a joint changes the joint's angle relative to its parent. `root`, `torso`, `spine_fk`, `hips` and `spine_fk.001` all turn DEF-spine (the parent) by 1.0.
- The only candidate that leaves the parent alone is `tweak_spine.001`: it moves 2 deform bones, does not carry its children, and has **one** free rotation axis (locks `[T,F,T]`). That is a helper by data (not by name).
- hips, spine2, spine3: no generic signal separates the animator's pick from the measured one; both are valid (2.2).
- Things I tried that fail (all nine rigs, `results/` output of `code/evalrules.py`, not saved as files for the failures except where named): "parent of the control is itself a control" (`orph`): 105 to 144 of 198 depending on position, worse than every baseline (Rigify FK controls hang under hidden `MCH-` bones). "Control is a deform bone goes last" (`dfm`): 134 (sky falls to 12). "Control has constraints goes last": 126. "Only 1 free axis goes last (hard)": 145 to 149.

### 3.2 The rule (no rig names, no bone names)

Applied to the list of controls that pass the measured 1:1-about-own-head test for a joint:

1. **Helper filter:** remove a control that does not carry its children and has fewer than 2 free rotation axes.
2. **Parent exclusion, first sort key:** a control that also rotates the joint's parent by more than 0.5 of the nudge sorts after all controls that do not. The parent is the nearest tracked ancestor whose head is not within 1 % of the height of the joint's own head (an ORG/DEF twin is not a parent).
3. **No own control:** if the best remaining control still turns the parent, report "no control of its own".

Everything else keeps the existing order. Code: `code/measure_r.py` (copy of `measure_v2.py`, analysis only; new parameters `PAR_T = 0.5`, `TWIN = 0.01`, `HELPER_AX = 2`, option `exclusive`, option `hard`), scoring harness `code/evalrules.py`. The rule is the order string `H(helper)X:par,<existing order>`.

### 3.3 Scores on all nine rigs (A strict, joints right of 22)

Source: `results/rule_all_rigs.json`, `results/rule_diff.txt`, `results/ablation_V0.txt`, `results/ablation_V1.txt`. The list of controls that pass is unchanged by any of this (only the pick changes). Rain, the Body Mechanics pair and everything else were re-scored from the saved arrays, nothing was measured again. First report's V0 = frozen order, V1 = "shape first" (v2).

| rig | V0 frozen | V0 + rule | V1 shape first (v2) | V1 + rule |
|---|---|---|---|---|
| sky | 21 | 21 | 21 | 21 |
| Rigify human | 18 | **19** (+spine1) | 18 | **19** (+spine1) |
| Mixamo | 22 | 22 | 22 | 22 |
| cartoon | 5 | 5 | 21 | 21 |
| Body Mechanics Jack | 20 | 20 | 20 | 20 |
| Body Mechanics Jill | 18 | **20** (+head, +spine3) | 18 | **20** (+head, +spine3) |
| MrBHead | 18 | **19** (+neck) | 18 | **19** (+neck) |
| wooden doll | 17 | 17 | 6 | **16** (+10: uarm, farm, hand, shin L/R, neck, spine1) |
| Rain | 14 | 14 | 14 | 14 |
| **sum of 198** | **153** | **157** | **158** | **172** |

- **Gains 4 on top of V0, 14 on top of V1. Losses: 0 joints on any rig, in either base** (`results/rule_diff.txt`).
- The big gain on V1 is the doll: its clavicle controls have custom shapes and rank before the arm bones they carry; they also turn the arm bone's parent, so the rule demotes them. This is the failure the first report called "a swap of which rigs fail" (cartoon vs doll). With the rule, shape-first no longer breaks the doll, and the two orders stop trading cartoon against doll. Cartoon stays 5 (V0) or 21 (V1) because its helper bones are what the shape key separates, not parents.
- Ablation on V1 (`results/ablation_V1.txt`): parent first alone 170 (doll +10, Jill +1, MrBHead +1); plus helper filter 171; plus "none" 172. On V0: 155, 156, 157. The parent key does almost everything; the helper filter and the "none" step each add one joint on a Body Mechanics or Rigify spine.
- Sensitivity (V1 base): parent threshold 0.5 and 0.8 give 172; 0.2 gives 143 (a 0.25 spine falloff counts as turning the parent, so the real controls fall out). Twin distance 0.3 % and 3 % give 172. Helper axes 3 give 172, 1 gives 170.
- **Weak points of this test:** (1) the rule was designed after reading all nine rigs' misses in the first report. There is no held-out rig for it. I could only show that it is stable in its constants and loses nothing. (2) Rain (14), cartoon under V0 (5), the doll's foot and toe, sky `hips` and the Rain spine and hands are not touched. (3) The doll gain depends on parent being found through the deform tree. On a rig whose bound deform tree is cut (no weighted ancestor) the parent is missing and the rule does nothing. (4) The rule decides "no control" for a joint where all controls turn the parent. On a rig whose true control turns its parent by design (a coupled spine with real 1:1 pass-through) it would wrongly say none; no such case appeared in the nine rigs, but with MrBHead's upper spine following the lower spine at ratio 2.0 I did not check the in-qualifying list for the changed joints. In the table above MrBHead still has spine1/spine2 missed and gained neck only.
- I also tested the rule through the strict "B" chain: **not checked** (B depends on `guess.py`).

## 4. The rest of the rig

### 4.1 Body control

Measured **`torso`, right** (`results/repF_rigify.json`, `analysis.body_ranking`): torso moves 100 % of the deform bones rigidly (union of switch states 0 and 1), 62 % in the default state alone; `root` also 100 % but drags 706 bones against torso's 670, which is the tie-break. Live check: with limbs in IK (default) a 5 cm torso translation moves the DEF hand by 6e-6 m (hand IK targets stay in the world); with limbs FK 0.05 m. So the body control only carries the whole body after the switches are flipped; the measurer's "union over states" handles it. `chest`, `spine_fk.002/.003` come next at 85 %.

### 4.2 IK controls

(`analysis.ik_candidates`.) Found as IK ends: `hand_ik.L/R`, `foot_ik.L/R`, `foot_spin_ik.L/R`. All four real limb IK end controls are found. Not found, correctly or not: `toe_ik`, `foot_heel_ik`, `thigh_ik`/`upper_arm_ik` (the IK parents, not ends). **False IK controls: 5** = `forearm_tweak.L/R`, `shin_tweak.L/R`, `chest`. The tweaks' end ratio is 0.50, the real IK ends 0.99 to 1.0. Across the nine rigs, a rule "ik_end needs ratio 0.8 or more" drops those tweaks on Rigify and Body Mechanics but would also drop two real Rain spine IK ends (`IK-CTR-Spine2`, `IK-Spine3`, ratios under 0.8): a trade, not a free gain; I did not apply it. `chest` stays a false IK. No pole controls exist in this rig (`pole_vector` is off, the `VIS_*_pole` bones are display bones), so "poles not found" is correct here, and the first report's "poles on the Rigify human not found" is not a miss on this file.

### 4.3 IK/FK switches

- State, polarity, default: `IK_FK` = 0 means IK on all four limbs, default 0 (`results/rig_dump.json` bone props; measurement `meta.switches` and `..\..\results\switches_devF_rigify.json`). Right.
- Does flipping make the reported controls live? **Yes, checked live** (`results/live_check.json`, `switch_liveness`): with `IK_FK` 0, `hand_ik.L` moves DEF-hand.L by 0.050 m for a 0.05 m move, `foot_ik.L` 0.050 m, `hand_fk.L` and `thigh_fk.L` turn their bones by 0.0 rad. With `IK_FK` 1: IK controls 0.0 m, FK controls 0.30 rad for 0.30 rad. Same for `upper_arm_ik.L` (0.012 rad, partial, a parent bone) then 0.0.
- Not found as switches: **9 properties of 3 kinds**, because the driver search only follows constraint `influence`, `mute`, `enabled`. Evidence (`code/driver_scan.py`, `results/driver_scan.json`): 114 drivers on the rig, 49 write `constraints[..].targets[n].weight` (parent-space switches `torso_parent` x1, `IK_parent` x4, `pole_parent` x4: the property values are in `rig_dump.json`, 1, 1, 6/3), 8 write `bone.hide` (pole_vector visibility), 20 write `rotation_euler` (twist). These three kinds are invisible to the measurer. For FK posing none of them matters. For IK posing `IK_parent` (what the hand follows) does.
- `pole_vector` is found but its flip alone changes no influence in the measurement (listed as a source, `changes_influence` false). Why: **not isolated**.
- Other switches found and classed (`neck_follow`, `head_follow`, `FK_limb_follow`, `IK_Stretch`, `eyes_follow`, `mouth_lock`): they do change what is live, `neck_follow`/`head_follow` visibly (neck carries the head only after `head_follow` is 1: live table in 2.1). No meaning is attached to them by measurement.

### 4.4 Couplings and ratios

The measured ratios match the rig's own copy influences. `hips` -> spine 1.0 / 0.5 (DEF-spine.001) / 0.25 (.002) on bend axes; `spine_fk.001` -> 0.5 on `.002`; `chest` -> 0.25 on `.002`, 0.5 on the neck; `spine_fk.002/.003` -> 0.5 on `.004`. Rig data: `MCH-spine`, `MCH-spine.001` copy 0.5 of `hips`, `MCH-spine.002/.003` copy 0.5 of `chest` (`rig_dump.json`). The measurer lists some of these in `coupled` (e.g. DEF-spine.002: hips 0.25, chest 0.5) but they play no part in the pick, and the coupling is one of the reasons the spine is hard (falloff, not 1:1). I did not check the other 179 deform bones for couplings.

### 4.5 Mirror pairs

v1 0/8 (`score_repF`), v2 6/8, no wrong pair by name among 71 (`..\..\results\devV2_rigify.json`). The two missing pairs have two causes I found (`results/mirror_fix.txt`, `code/measure_r.py` flag `MIRROR_FIX`):

1. The clavicle controls sit 1.8 cm from the midline; the code treats anything within 2 % of the height (3.9 cm) as "on the midline" and skips it. Fix: skip only within 0.5 % (a quarter of that).
2. `toe_fk` and `toe_ik` have identical heads and identical response sets (live in different switch states). The mirrored head also matches an ORG/DEF twin, so the mirror map picks the wrong twin. Fix: map to all bones at the mirrored head. This second fix did not pair the toes on this rig; the pairing tie between `toe_fk.R` and `toe_ik.L` remains.

Result of fix 1 + the twin mapping on all nine rigs (V1 base): truth pairs found **66/72 against 56/72**, no rig lower (sky 2 -> 6, Rigify 6 -> 7, cartoon 7 -> 8, Jack 7 -> 8, Jill 7 -> 8, MrBHead 6 -> 7, Rain 5 -> 6, Mixamo and doll unchanged). The channel map between mirrored controls is still wrong (first report; not rechecked here).

## 5. Would the solver work from this?

For **FK posing of the 22 joints, as the frozen measurer delivers it: no, not without corrections; with 1 mandatory correction and a few choices, yes.**

- Right without touching: neck, head, both clavicles, both arms (3 joints each), both legs (4 each): 18 joints, all with 1:1 and 0.0 mm pivot (`score_repF_rigify.json`). The measurer also gives the polarity and default of the four IK/FK switches, so the solver knows to set `IK_FK` = 1 (FK) first. Without that the 16 limb controls are dead (live check). Body control `torso` is right.
- **Must fix by hand: 1.** spine1 = `root` (would move the whole character). With the rule of section 3 this becomes "none" (no correction).
- **Choices a user would make (3):** hips (`torso` or `hips`), spine2 (`spine_fk.002`, only live with limbs FK, or none), spine3 (`spine_fk.003` or `chest`). Each is valid; none breaks the pose.
- Optional: mirror (v2) lacks 2 pairs of 8 (clavicle, toe); 5 false IK controls appear in the IK list; the parent-space switches (`IK_parent`, `torso_parent`) are not found.
- Count: **1 mandatory + 3 choices = at most 4 joints out of 22 (18 %)** hand-corrected; **0** with the rule if the user accepts the measured hips/spine2/spine3.
- A caveat for the solver: the pivot of `torso` for the pelvis is 74 mm away (3.7 % of the height) and `hips`' own pivot 220 mm; a solver that assumes "rotates about the joint head" needs the reported pivot or it will be off by that lever. I did not run the 7175 solver on this description: **not checked**.

## 6. Weak spots in my own work

- One rig, one stand-in mesh, generated here. No second Rigify version, no real character; visibility of tweak collections may differ in a hand-generated rig (not checked).
- The rule of section 3 was designed after seeing the nine rigs' failures; the constants are stable but nothing was held out. The 14-joint gain on V1 is almost all doll.
- "Both valid" is my judgement. No animator looked at the rig. The decision uses live pivots and carry, not user intent.
- I did not run the B chain, the label stretch, the step study, or the library test again.
- Live checks used 0.3 rad rotations about X and Y only (twist axis checked only through the saved data), one side for most limb tests.
- `switches_devF_rigify.json` in the shared folder was re-written by an accident (section 1).

## Files in this folder

`code/`: copies of the first agent's code (`measure_frozen.py`, `measure_v2.py`, `score.py` changed to write here, `run_measure.py` changed to write here, others unchanged and not to be run from here: several still write to the shared folder), plus mine: `mylib.py`, `measure_r.py`, `evalrules.py`, `showmiss.py`, `dump_rig.py`, `live_check.py`, `driver_scan.py`. `bf.sh` runs Blender headless. `results/`: `repF_rigify*` (reproduction), `score_repF_rigify.json`, `rig_dump.json`, `live_check.json`, `driver_scan.json`, `audit_table.txt`, `pivot_check.txt`, `rule_all_rigs.json`, `rule_diff.txt`, `rule_R_misses.txt`, `ablation_V0.txt`, `ablation_V1.txt`, `mirror_fix.txt`. `logs/`: Blender stdout and stderr.
