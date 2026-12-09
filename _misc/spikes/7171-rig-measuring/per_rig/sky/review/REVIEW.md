# Review of the sky rig report (`per_rig/sky/RIG_REPORT.md`)

Independent reviewer, rig `sky` only. Build `bforartists.exe` 5.4 alpha (eee8ff2b189a), always `-b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` per run under `review/tmp`, one instance at a time. Everything I wrote is in this folder. Nothing outside it was changed. Every live run ended with the rig state hash unchanged.

Files:
- `code/` : `p1_repro.py` (reproduction), `signals.py` (per rig: file version, both hide flags, actions, selection sets, drivers; run on all nine rigs), `rev_offline.py` (offline re-ranking of the shared saved responses), `measure_x.py` (copy of the investigator's, plus my options `twin`, `ik_excuse`, `keyed`, `present`, `mirror_twin`, `anc_tie_deform`; all marked `REVIEW`), `minstate.py` (claim 4 post-step plus scorer), `live_states.py` + `analyse_live.py` (new measurement passes on sky in eight switch states), `pole_probe.py` (knee pole response).
- `results/` : one text file per question, named below. `rv_sky.json` + `rv_sky_resp.npz` = my live passes on sky (states 0, 1, 2, 3, 4, 5, 20, 21), readable by the frozen `analyse()`.
- `bf.sh` : runner.

## Verdicts

| # | claim | verdict |
|---|---|---|
| 1 | reproduction bit-identical, A 21/22, body wrong, mirror 0/8 and 2/8 | **holds** |
| 2 | truth right; hips "both valid"; two roots; "no generic rule" | truth **holds**; "two roots" **holds but understates**; "no generic rule" **wrong as stated** (a signal exists, but the data the frozen run collected hides it) |
| 3 | hide flag on controls, "could not explain" | **explained**: it is the Edit Mode hide flag |
| 4 | reported switch state wrong on 10 of 22; minimal-flip fix | problem **holds**; fix **holds** on sky (live), but the scorer cannot test it and the fix leaves some joints on "all flips" |
| 5 | multi-value and hinge switches | **holds**; meaning now measured |
| 6 | `body_anc` 7/9, A unchanged, doll unexplained | numbers **hold**; doll **explained**: it is a different case |
| 7 | knee poles miss by threshold; 0.01 gives Rain 18 to 32 | threshold miss **holds**; **all 14 extra Rain poles are false** |
| 8 | mirror tail 2 to 4 of 8; Rain extra pairs unchecked; sky stays at 4 | numbers **hold**; Rain extra pairs **mostly right** (46 of 49); sky is **not asymmetric**: two other measurer causes |
| 9 | keyed / selection set as a signal | as a first-rank signal it **fails** (loses points on sky and cartoon) |
| 10 | "4 hand corrections", no solver run | **not shown**; 3 of the 4 can be removed by measured rules |

## 1. Reproduction: holds

`results/p1_repro.txt`. I compared the investigator's rerun with the shared result: the `analysis` blocks are equal, the response arrays are bit-identical, only timing fields in `meta` differ. Scored with the shared `score.py` against the shared JSON (not the investigator's copy): A 21/22, in-qualifying 22, B 21, G 21, miss `hips` (truth `torso`, measured `hips`, truth rank 8 in v1 and 5 in v2), body `torso_assistant` (wrong), mirror truth pairs 0/8 (v1) and 2/8 (v2).
My own live passes in states 0 and 1 (`results/analyse_live.txt` top) give the same responses as the frozen run: 669 responses each, max difference 0, same moved flags.

The truth comes from `D:/bfa_spikes_work/7175-settings/tmp/skel_sky_after.json` plus a fixed body table in `truth.py`. It is not built from the measurement. Checked.

## 2. Truth and the hips miss

**Truth: holds.** I did not redo the mesh test, but the bone data agree. With legs in FK (state 20, below) rotating `torso` turns 51 deform bones with the hips bone, including both thighs and `spine1`. Rotating `hips` turns 13: thighs yes, `spine1` no (`results/analyse_live.txt`, last lines).

**"Two roots at the pelvis": true, but the deform tree is in 8 pieces, not 2.** Deform roots: `hips`, `torso_assistant`, `head`, `shoulder.L`, `shoulder.R`, `DEF_foot.L`, `DEF_foot.R`, `DEF_hand.R`. The head, shoulders, feet and the right hand hang straight under `master` and follow by constraints. `DEF_hand.L` is under the forearm, `DEF_hand.R` is not: the hierarchy is not symmetric, though the geometry is. A solver that builds its skeleton from deform parents gets much less than "hips to legs".

**"Cannot be separated by a generic rule": wrong as stated.** Two findings:

1. The frozen run never measured `torso` in a state where the legs follow it. In state 0 the legs are IK (feet stay planted), so `torso` does not carry the thighs. State 1 flips all 14 switches, including `hips.hinge` to 0, which detaches `hips` from `torso`: in state 1 `torso` does not turn the hips bone at all (`results/follow_poles.txt`, "hips hinge"). The per-switch states only re-measure controls whose liveness changes, and `torso` is not one of them. So the signal "the control that carries both thighs and the spine" was not in the data.
   I measured state 20 (both `IK_foot` to FK, every other switch at default). There `torso`, `torso_assistant` and `master` all qualify and carry for the hips bone.

2. A rule that finds it, even on the frozen data: **twin deform bones**. `hips` and `torso_assistant` have the same head and the same tail, and neither is in the other's subtree. Treat them as one joint: a control only "carries" the hips bone if it also turns the twin's subtree (the spine). Option `twin` in `code/measure_x.py`.
   - Twin alone: hips goes to `torso_assistant` (still a miss: a duplicate handle of `torso`).
   - Twin + the investigator's `anc_tie` + `body_anc`: sky 22, but Rain loses `uarm_L` (`FK-Upperarm.L` to its parent `FK-Upperarm_Parent.L`). Net 0 over nine rigs.
   - Twin + `anc_tie` only when the chosen control is itself a deform bone (`anc_tie_deform`) + `body_anc`: **sky 22, no change on the other 8 rigs, in both orders** (V0 153 to 154, V1 158 to 159; `results/hips_rules_9rigs.txt`).
   - Caveat: I built this rule while looking at sky. Twins exist on rigify (55, DEF/ORG pairs), cartoon (20, mouth) and Rain (106, face), and the rule changes nothing there, but only sky exercises it at a body joint. One-rig evidence, no harm seen on eight.
   - A second, more principled variant (also excuse children that an IK chain drives in that state, `ik_excuse`) costs bm_jill one joint. Not recommended.

**What the description should say** when a rig has both: the hips joint control is the smallest control that turns the hips bone 1:1 about its head and carries the whole anatomical subtree (legs and spine): `torso` here. List the narrower control as a separate "pelvis offset" for that joint: it turns the same bone about the same pivot but leaves the twin's subtree (the spine) still: `hips` here. Both are correct; the solver's hip joint wants the first.

## 3. The hide flag: explained

`results/signals_sky.json`, `results/hide_flags_sky.txt`, source: `source/blender/makesrna/intern/rna_armature.cc` lines 1766-1768, `rna_pose.cc` 1321-1324, `blenloader/intern/versioning_500.cc` 2818-2833, `DNA_armature_types.h` 124-139.

- In this build `Bone.hide` is the DNA flag `BONE_HIDDEN_A`, described as "Bone is not visible when it is in Edit Mode". The pose-mode hide moved to `PoseBone.hide` (`PCHAN_DRAW_HIDDEN`). Versioning for files older than 5.0 (500.54) copies the old pose flag `BONE_HIDDEN_P` into `PoseBone.hide`. It does not touch `BONE_HIDDEN_A`.
- The measurer writes `hide=bool(b.hide)` with `b = p.bone`: it reads the **Edit Mode** flag.
- sky was saved by Blender 2.81. `Bone.hide` (Edit Mode) is True on 58 bones: the 57 shaped animator candidates plus `breathe`. `PoseBone.hide` is True on 0 bones. The author hid the controls in Edit Mode, to see only the deform skeleton while editing it. In Pose Mode nothing is hidden. Not a selection set, not a collection, not a conversion artifact: a real flag in the file, read through an RNA name whose meaning changed in 5.0.
- So the first report's "true FK controls are saved hidden" is wrong for sky: they are hidden only in Edit Mode.
- On the other rigs, `Bone.hide` is never set, but the real pose-mode flag is: rigify 8 bones (IK targets and pole lines), **Rain 4 bones, and they are truth controls** (`FK-Thigh.L/R`, `FK-Upperarm.L/R`).

**Cartoon's "presented" rule** (`custom_shape` OR (visible collection AND NOT `hide`)) on sky: all 22 truth controls have a custom shape, so they count as presented whatever `hide` says. The 43 helpers without shape sit in hidden collections, so they do not. The `hide` term never decides anything on sky, which is why the rule lost no points (V0 + `present` first: sky 21, same as without). If `hide` were the main signal: **"hide first" gives sky 3/22**. Almost every joint goes to a helper (`hips_master`, `head_master`, `shoulder_master.*`, `IK_*_assistant`, ...). "Visible collection, then hide" gives 21, because collection visibility already separates sky's helpers (`results/hide_first_sky.txt`). With the correct `PoseBone.hide` the presented rule scores the same on rain, rigify, sky and cartoon (`results/present_rule_posehide.txt`): on Rain the four pose-hidden truth controls have shapes, so the shape half protects them again. The rule reads the wrong flag on every rig and gets away with it because of the shape half.

## 4. The switch state: problem holds, fix holds on sky, scorer cannot test it

`results/minstate_V0_9rigs.txt`, `minstate_V1_8rigs.txt`, `results/analyse_live.txt`.

- Counts reproduce: joints moved to a cheaper state sky 9, rigify 10, cartoon 4 (V0; 14 in V1), Jack 8, Jill 8, Rain 7, mixamo/mrb/doll 0.
- **Through the scorer the fix changes nothing, by construction**: `score.py` only compares control names, never states. A before = after on all nine rigs, controls identical. So "run it through the scorer" cannot test it. I tested it live instead.
- The fix leaves joints on "all flips": sky `hips`, rigify `spine2` and `spine3`, Jack `spine3`. Reason: the frozen run re-measures only the controls whose liveness changes in the single-switch states. Those joints exist only in states 0 and 1 in the saved data.
- Per joint the fix picks states 0, 4 and 5 on sky. One description needs one state: the union, `IK_foot.L` = 0 and `IK_foot.R` = 0. That union was never measured by the frozen run. I measured it (state 20) plus each single switch on its own, full passes:
  - State 20: **all 22 truth controls qualify and carry**; best = truth on 21/22 (hips as before).
  - State 1 as reported: 9 truth controls fail. The arm FK controls (`FK_upperarm/forearm/hand`, L and R) are dead, the shoulders do not carry, the hands go to `IK_hand_assistant`. Confirmed.
  - "Leaves the others alone": state 4 (`IK_foot.L` = 0) makes live only `FK_thigh/shin/foot/instep.L` and kills only the left IK leg and `knee_pole.L`. State 5 the same on the right. State 20 is the sum of the two. The arms are not touched. States 2 and 3 (arm IK) kill only that arm's FK.
- Recommendation: per joint take the fewest flips, take the union over joints, then **measure once in the union state** and check that every chosen control still qualifies. Switches with no IK meaning (hinges, spaces, item 5) should stay at their default in that state.

## 5. Multi-value and follow switches: holds, and here is what they mean

`results/follow_poles.txt` (live, rotate candidate ancestors by 0.1 rad and see whether the bone follows).

- `elbow_pole.*` "Master / Torso / Chest" (1 to 3, default 3): value 1 follows `master` only; 2 also follows `torso`; 3 also follows `chest` and `spine1`. Influences: 1 = (0, 0), 2 = (1, 0), 3 = (0, 1). The measurer only tried value 1.
- `knee_pole.*` "Master / Torso / Foot": 1 master, 2 torso, 3 follows `IK_foot` translation.
- `hinge`: **the same property name has opposite polarity on this rig.** `hips.hinge` = 1 (default): `hips` follows `torso`; 0: it does not. `head.hinge` = 1 (default): the head keeps its world rotation when torso, chest or neck turn; 0: it follows. `shoulder.*` and `FK_upperarm.*` `hinge` = 0 (default) follow, 1 isolate. A name-based reading would get half of them backwards.
- No switch moves the rest pose (frozen `switch_effect`: 0 displacement).

Generic treatment I recommend: for an integer property with a small range (at most 4 or 5 values), try every value, not one. For each value, record which ancestor rotations the driven bone follows (rotate each candidate ancestor, read the driven bone). Classify a switch as **follow/space** when flipping it changes what a bone inherits but changes no control's liveness and does not move the rest pose. Report it as "value v: follows {...}". Do not flip such switches when building the posing state (state 1 flips them and that hid the hips signal, section 2).

## 6. `body_anc`: numbers hold; the doll is a different case

`results/hips_rules_9rigs.txt`: V0 153 to 153, V1 158 to 158, body 6/9 to 7/9. Confirmed.

Doll (`heldF_doll.json`): `waist.001` is the root, `waist` its child. Translating `waist` leaves both legs behind (`lap`, `leg`, `foot`, `Toe` L and R are children of `waist.001`, not of `waist`). `waist` rigid fraction 0.852, `waist.001` 0.926. The body list admits everything above 90% of the best (0.833), so `waist` gets in, then wins on "fewest bones dragged" (57 against 66). `body_anc` requires the ancestor to drag at most "chain length" more bones (here 1). It drags 9 more, because it carries the legs. So the rule correctly does not fire: `waist` is not a duplicate handle but a smaller, upper-body-only control. The doll needs a different rule (for example: prefer the ancestor whose rigid set strictly contains the child's, or a tighter coverage threshold). Not tested.

## 7. Knee poles: threshold miss holds; the extra Rain poles are all false

`results/pole_probe.json`, `results/rain_poles_mirror.txt`.

- `knee_pole.L` turns the thigh by 0.0173 rad per 1% of height, linear (0.0043 at 0.25%, 0.0865 at 5%), same both signs, same on repeat. Confirmed. The pole sits 0.674 m from the knee; 0.0117 m / 0.674 m = 0.0174 rad. So the fixed 0.02 rad threshold really means "pole within about 0.59 m of the chain". It is a distance test, not a pole test.
- (My first live pole test in `live_states.py`, part C, read 0 at 1%. That was my own bug: I took the angle from unnormalised matrices of stretched bones. I discarded it; `pole_probe.py` uses the measurer's own nudge path.)
- Rain at 0.01: 14 new poles. **None is a real pole.** `IK-Foot.L/R`, `IK-Hand.L/R` (IK end controls), `IK-Hand_Parent.*`, `IK-P-Hand_Parent.*` (their parents), and six eye targets (`AIM-Eye.*`, `TGT-Eye.*`, `TGT-Eyes`, `P-TGT-Eyes`) that move cheek bones. Rain's real knee and elbow poles (`IK-Pole-Shin.*`, `IK-Pole-Forearm.*`) are already found at 0.02. Lowering the threshold is wrong. Better: scale by distance (angle times pole distance over step near 1).

## 8. Mirror: numbers hold; Rain extras mostly right; sky is symmetric

`results/rain_poles_mirror.txt`, `results/sky_mirror_why.txt`, `results/mirror_twin_9rigs.txt`.

- Rain, mirror tail: 49 new pairs, 46 have mirrored names (right), 3 are cross pairs of eyebrow helpers (`P-BB-Eyebrow_1` with `BB-Eyebrow_1` of the other side, and similar). 6 pairs are lost: 4 were wrong before, 2 right ones become cross pairs. Name-consistent pairs 229 to 273, wrong 30 to 29. A real gain. (Name check is mine, for review only; it does not cover the mrb/doll/mixamo naming.)
- **sky is not asymmetric.** After mirroring, every L/R deform bone lands exactly on its partner (head and tail distance 0.0000). Two measurer causes:
  1. The finger "cup" bones (`fingers1.cup.L` and `fingers1.L`, also `fingers2`, `hand_middle`) share head **and** tail. Even with the tail added, the nearest-partner map sends both to the non-cup bone, so the cup bones are never a mirror target, and every arm control's mirrored set misses three bones: Jaccard 0.67 to 0.77 < 0.8. Fix (option `mirror_twin`): map a bone to every bone at the minimal distance. Sky goes **4/8 to 7/8**; no truth pair changes on the other eight rigs, and no new pair with non-mirrored names anywhere.
  2. The last one, the clavicle: `shoulder.L` has its head 8 mm from the midline. The pairing skips any control whose head is within 2% of height (23 mm) of the midline. So `shoulder.L/R` are never considered. Fix idea: decide "central" by the whole bone (tail too), not the head. Not run.

## 9. Keyed in an action / in a selection set: fails as a first-rank signal

`results/signals_*.json`, `results/keyed_8rigs.txt`, `results/keyed_detail.txt`, `logs/rain_offline.txt`.

The investigator wrote that the other eight rigs could not be tested. Not so: **cartoon has 4 actions** (`Idle`, `Pose`, `Tail`, `Winkle`) and **Rain 20** (face poses for action constraints). No other rig has selection sets.

| order | sky | cartoon | Rain | others |
|---|---|---|---|---|
| V0 | 21 | 5 | 14 | unchanged |
| V0, keyed (actions) first | 21 | 9 | 14 | unchanged |
| V0, in a selection set first | **20** | 5 | 14 | unchanged |
| V1 | 21 | 21 | 14 | unchanged |
| V1, keyed first | 21 | **10** | 14 | unchanged |
| V0, keyed after `mixed` | 21 | 12 | not run | unchanged (sky..doll) |
| V1, keyed after `mixed` | 21 | **17** | not run | unchanged (sky..doll) |

- sky: the hips miss is between two keyed controls, so keying cannot fix it. The selection sets lose `neck` (in no set) to `chest`.
- cartoon: its actions were authored with the limbs in IK. The 12 FK limb controls are never keyed, so "keyed first" sends thigh, shin, foot, hand to `foot_ik`, `hand_ik` or `torso`.
- Rain: the keyed bones are face mechanism bones (`ACT-*`, `BB-*`); no truth control is keyed. No effect on the 22 joints.
- Verdict: where it exists, the keyed set is a subset that reflects how the author worked (IK or FK, face only), not "the animator controls". Use it at most as a late tie-breaker, and only together with a measured state check. Not as a first-rank signal.

## 10. "4 hand corrections", no solver run: not shown

Nobody ran the solver, so "would pose most of the body" is an expectation. Of the four corrections:
- switch state: derivable (section 4); state 20 verified live on sky.
- body control: `body_anc` fixes it.
- mirror: 7/8 with `mirror_twin` (section 8), the last one needs the midline fix (not run).
- hips: fixed by `twin` + `anc_tie_deform` + `body_anc`, one-rig evidence (section 2).
Plus the deform tree in 8 pieces (section 2), which the report counts only as "two roots".

## New findings, not in the report

1. `Bone.hide` in this build is the Edit Mode flag; the measurer and cartoon's rule read it as if it were pose visibility. Rain's real pose-hidden flags sit on four truth FK controls.
2. The frozen run's state 1 flips follow/space switches together with IK switches. On sky this detaches `hips` from `torso` and hides the hips signal.
3. `hinge` has opposite polarity on `hips` and `head` in the same rig.
4. sky's deform tree has 8 roots; `DEF_hand.L` and `DEF_hand.R` have different parents.
5. Mirror pairing skips controls whose head is near the midline: this is why sky's clavicles never pair.
6. 4 drivers on `scarf_neck` constraint influences are invalid in this build (`logs/sig_sky.out.txt`). Scarf only, no effect on the 22 joints.
7. The investigator's note that Rain takes about 10 minutes per offline pass does not reproduce: about 5 seconds here (`logs/rain_offline.txt`). It was their reason for cutting a comparison.

## Not checked

- I did not run the solver.
- I did not redo the investigator's mesh-vertex tests; I used deform-bone responses.
- The midline fix for mirror pairs, and a body rule for the doll: ideas only, not run.
- Whether a frame change would reset nudges under the `Relax` action (the measurer never changes frame; neither did I).
- `knee_pole.foot.*` found at 0.01 on sky: helper or control, not checked.
- The `twin` and `anc_tie_deform` rules were developed on sky by me; there is no held-out rig with twin bones at a body joint.
