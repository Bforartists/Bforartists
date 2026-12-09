# Finding a rig's controls by measuring it: first report

Spike 7171, run headless on 6 December 2026. Build: `bfa_build_windows_Release_x64_vc17_Release` (Blender 5.4 alpha, hash eee8ff2b189a, built 2026-12-04, has the IK solver). Work folder `D:\bfa_spikes_work\7171-measure\`. Files are named in brackets. Statements I did not verify by running something are marked **not checked**.

## 1. Answer in short

- Measuring works as a mechanism. On 9 rigs it found, for almost every joint, a control that really rotates that joint about its own head at 1:1. The true control was among the controls that pass the measured test for **189 of 198** joints (A "in qualifying list", list not capped: 64/66 on development rigs, 125/132 on held-out rigs; `results/TABLES.md` shows 123 for held-out because it caps the saved list at 12, the uncapped numbers are `results/score_devFcap_*`, `score_heldFcap_*`). The list is not always short: median length 8, longest 109.
- Measuring does not tell **which of several valid controls the animator uses**. The best-ranked control equals the truth for 61/66 (development) and 92/132 (held-out, frozen). The ranking features (specific moved set, degrees of freedom, custom shape, depth) trade against each other from rig to rig. This is where it breaks.
- Whole chain with no hand input (guess.py picks the bones, measuring picks the controls), B: 57/66 development, 80/132 held-out. guess.py alone, rerun by me: 44/66 and 59/132. Caution: this guess.py already contains rules that the earlier spike added while looking at sky, Rain, cartoon and MrBHead, so its numbers on those rigs are higher than the rule-free numbers in the old reports.
- Things that names cannot give and measuring gave: IK/FK switch properties with polarity and default state (sky, Rigify, both Body Mechanics rigs, partly Rain), quantitative couplings (MrBHead: `upperSpine` follows `lowerSpine` at ratio 2.00, `head` at 0.5), locks and dead channels, mirror pairs.
- Nothing was left changed on any rig. The hash of pose channels, custom properties, constraints, animation state and object flags is equal before and after on all 9 rigs and in both library tests (section 7).
- Cost: 0.2 s (Mixamo) to 606 s (Rain) per rig, 496 to 45 575 depsgraph evaluations. Fine as a one-time analysis, not as an interactive step on a heavy rig.

## 2. What I built

`code/measure.py` (frozen copy `code/measure_frozen.py`). No rig names, bone names or per-rig branches. Names appear only as dictionary keys and in the output. Rig names live in `code/rigload.py` (where files are opened) and in the scoring files.

Steps it does:

1. **Deform bones.** `use_deform` and weight above 0.0001 in a mesh bound to this armature. Added: a `use_deform` bone with weighted deform bones below it (pass-through) and bones the caller asks to track (extras, section 9).
2. **Candidate controls.** A pose bone with at least one unlocked rotation or location channel, not a connected bone's location, not a channel that a driver writes. Counts per rig in section 6. **No truth control was excluded by this rule on any rig** (checked for all 9: every truth control and body control is in the candidate list).
3. **Nudges.** Every unlocked channel of every candidate: rotation 0.05 rad (2.9 degrees) about each local axis, location 1 % of the character height along each local axis. Rotation modes are respected (Euler, quaternion, axis-angle are all written back in their own mode). Evaluate, read the world matrix of every deform bone, restore exactly. One-sided with an adaptive fallback: if the plus nudge moves nothing, the minus nudge is tried (section 5).
4. **Meshes hidden while measuring** (`hide_viewport`, restored). Same results, much faster on heavy meshes (section 6).
5. **Analysis.** Per deform bone: the controls whose rotation turns this bone about 1:1 (ratio 0.8 to 1.25), about its own head (distance from the rotation axis at most 8 % of the height), around the control's own channel axis (cosine at least 0.9), ranked. Also: body control, IK-like controls, locks, mirror pairs, couplings.
6. **Switches.** Every custom property or bone-transform channel that a driver reads and that reaches a constraint influence within 3 hops. Each property is flipped to its alternative value (from its UI range, else 0/1). First all flips at once (state 1), then each flip alone for the controls whose live status changed (states 2 and up). The default state is the file as it is (state 0).
7. **Proof of no change.** `state_hash()`: sha256 over every pose channel (all rotation modes, scale, locks), pose-bone, object and armature custom properties, constraints (influence, mute), animation and driver data, object transforms and hide flags, frame. Before and after, written to every result file.

Plus: `code/measure_v2.py` (second version), `code/label.py` (optional stretch C), scoring, step study, library test, hash test. List and one-command runs: `README.md`.

## 3. Method of scoring

Ground truth: the working skeleton JSONs of the earlier spike (`D:\bfa_spikes_work\7175-settings\tmp\skel_<rig>_after.json`: `org` = bone per joint, `ctrl` = FK control per joint, `None` = no control for that joint), plus the body control from overrides.py and `RIGS_RESULTS.md` (source per rig in `code/truth.py`). I did not compare overrides.py and the JSONs line by line; where I looked (sky hips, Body Mechanics) they agreed. Where the truth is itself a choice (see section 4) I say so. I did not invent any truth.

- **A**: the true bone per joint is given, measuring picks the control. Strict = best-ranked control equals the truth control. "in qualifying list" = the truth control is among the (up to 12) controls that pass the measured test, in any switch state. For joints with truth "no control", strict means the measurer returns none; the list column counts it right when no control that carries its children was found. "or coupled" adds a truth control found as a non-1:1 coupled rotator.
- **B**: `guess.py` (earlier spike, no overrides) picks the bones, measuring picks the controls. A joint is right when the bone is the truth bone (same bone, or same head and about the same tail) and the control is right.
- **guess-only**: `guess.py`'s own bone and control, same truth.
- **Scoring conventions** (`code/score.py`): for the Rigify human the truth uses ORG-x bones. They are not deform bones, and they behave like followers. I score them as DEF-x, the weighted deform bone of the same name. Three rigs (cartoon, MrBHead, wooden doll) have a joint without its own bone (`spine3` = the same bone as `spine2`). Such a joint is counted right when the measurer says "none": that is one free point on each of these three rigs.

## 4. Scores

Frozen v1, measured with `code/measure_frozen.py`, sha256 `5a8c264d...bf99`, frozen 2026-12-06 22:31:16 (machine clock) before any held-out rig was measured (`results/FREEZE.txt`). Numbers are joints right of 22. Full tables with all columns: `results/TABLES.md`; per-rig JSON: `results/score_*.json`.

### 4.1 Development rigs (sky, Rigify human, Mixamo xbot): used to build the measurer

| rig | A strict | A truth in qualifying list | B (guess.py bones) | guess-only | body control | switches found | mirror pairs (v1, truth pairs found) | C |
|---|---|---|---|---|---|---|---|---|
| sky | 21 | 22 | 21 | 21 | wrong (`torso_assistant`, truth `torso`; `torso` is 2nd, same moved set) | 4 of 4 IK props, all classed IK/FK | 0 of 8 | 7 |
| Rigify human | 18 | 20 | 18 | 5 | right (`torso`) | 4 of 4 `IK_FK`, all classed IK/FK | 0 of 8 | 11 |
| Mixamo | 22 | 22 | 18 | 18 | right (`Hips`) | none exist | 8 of 8 | 22 |
| sum | 61/66 | 64/66 | 57/66 | 44/66 | 2 of 3 | | | |

### 4.2 Held-out rigs, frozen v1 (the honest numbers)

| rig | A strict | A truth in qualifying list (cap 12) | B | guess-only | body control | switches (IK/FK props found / classed by response) | mirror (v1, truth pairs found) | C |
|---|---|---|---|---|---|---|---|---|
| cartoon | **5** | 20 (22 uncapped) | 4 | 14 | right (`torso`) | 4 / 0 | 1 of 8 | 1 |
| Body Mechanics Jack | 20 | 21 | 20 | 5 | right (`torso`) | 4 / 4 | 1 of 8 | 10 |
| Body Mechanics Jill | 18 | 21 | 18 | 5 | right (`torso`) | 4 / 4 | 1 of 8 | 10 |
| MrBHead | 18 | 20 | 16 | 18 | right (`bodyRoot`) | 4 transform-channel switches: detected only | 5 of 8 | 17 |
| wooden doll | 17 | 22 | 8 | 4 | wrong (`waist`, truth `waist.001`; truth is 2nd) | 2 transform-channel switches: detected only | 7 of 8 | 16 |
| Rain | 14 | 19 | 14 | 13 | wrong (`MSTR-Hips`, truth `MSTR-Pelvis`, not in the top 3) | 5 of 5 `ik_*` found / 1 | 0 of 8 | 2 |
| sum | **92/132** | 123/132 (125 uncapped) | 80/132 | 59/132 | 3 of 6 | | | |

Jack and Jill are the same generated rig with two meshes. They are not two independent rigs. Counting them once changes nothing in the picture. Switch "found" for Rain, cartoon and Body Mechanics uses my reading of the property names (`ik_*`, `ikfk_switch`, `IK_FK`) as the reference: the truth files do not list switches.

Truth rank of the true control in the measured list (joints that have a truth control, 129 on held-out): first 89, within the first 3: 111, in the capped list of 12: 120. Median list length 8, longest 109 (cartoon feet: every `MCH-` and `DEF-` bone with open channels qualifies).

### 4.3 Why the held-out strict scores are low: every miss, with its cause

Strict misses, frozen v1. "Rank" is the place of the true control in the measured list, none = not in the list.

| rig | misses | cause (what the data show) |
|---|---|---|
| cartoon | 17: hips, spine, ribs, neck, head; clav, forearm, hand, shin, toe L and R; foot L and R | Helper bones with open rotation channels and no custom shape (`MCH-hips.flex`, `MCH-neck`, `DEF-hand.L` ...) turn the joint at 1:1 about its head and move fewer bones than the real control, so they rank first. The true control is rank 2 or 3 (feet: 109 controls qualify and the capped list of 12 misses the truth; uncapped 22 of 22 are in the list). A custom-shape preference fixes this (section 8). |
| Body Mechanics Jack | 2: spine1 (truth `hips`, rank 4), spine2 (truth `chest`, not in the list: 4 controls qualify) | The measured best is `torso`. Same two joints and same kind of miss as the Rigify human spine. I did not isolate why `chest` does not qualify for `spine2` (its pivot is offset from that bone's head; not checked in detail). |
| Body Mechanics Jill | 4: spine1, spine2, spine3, head | As Jack, plus spine3 and head: the measured best is again `torso`, the true control is rank 5 or 6 (spine2: not in the list). Cause not isolated. |
| MrBHead | 4: spine1 (rank 3), spine2 (none), neck (rank 3), head (none) | `bodyRoot`/`root` rotate the joint about its own head with 3 free axes. The real spine controls have locked axes and a coupling, so the "more degrees of freedom first" rule prefers the root. The coupling is in the data: `upperSpine` from `lowerSpine` ratio **2.00**, `head` from `head` ratio **0.5**. The measurer lists both in the "coupled" list (counted in "A or coupled": 20/22) but does not rank a coupled control above a 1:1 one. |
| wooden doll | 5: hips, foot L/R, toe L/R | `waist` against `waist.001` (parent and child, the truth takes the parent, rank 2). Foot: `heelroll` helper at ratio 1.17 outranks `foot` (rank 1 inside the list). Toe: `Bone.013`/`Bone.014` helper bones at the same pivot. |
| Rain | 8: hips, spine1-3, hand L/R, thigh L/R | Deform bones used directly as controls (`DEF-Pelvis`, `DEF-Spine1`, `DEF-Hand.L`) have open channels and rank first. The FK spine controls are 3 for 4 joints and, uncapped, do not pass the 1:1 test for spine1, spine2, spine3 (checked: Rain recall is 19 of 22 even with the list uncapped). Thigh: `Root_Leg.L`, a helper with the same pivot, ranks before `FK-Thigh.L`. |

Development misses (frozen v1): sky 1 (hips: the truth wants the control that turns pelvis and spine, `torso`, rank 8; the measured `hips` turns pelvis and legs only, which is correct but not what the truth means). Rigify human 4: `hips` (truth `hips`, measured `torso`), spine1 and spine2 (truth: no control; measured: a real FK spine control that is hidden by default and a world root), spine3 (truth `chest`, measured `spine_fk.003` which turns the joint about exactly its head while `chest` pivots 86 mm away).

## 5. Evidence for the nudge size and the sign

`code/step_study.py`, results `results/stepstudy_<rig>.json`. Every channel of every candidate, five step sizes, both signs. Rotation steps 0.002, 0.01, 0.05, 0.2, 0.5 rad. Location steps 0.1 %, 0.5 %, 1 %, 5 %, 20 % of the height. 6690 / 4020 / 11760 evaluations (sky / Mixamo / Rigify).

- **The evaluation is deterministic**: two evaluations of the same state differ by exactly 0, so the thresholds are fixed floors (2e-5 rad, 1e-6 of the height), not measured noise.
- **Rotation 0.05 rad is stable.** Against the 0.05 reference, the moved set differs for 0 channels at 0.05 by definition, and for 2 (sky) and 2 (Rigify) channels at 0.2, and for 8 and 6 at 0.5. At 0.002 and 0.01 the responses are small enough that some channels fall under the fixed floor: 3 to 6 channels change their moved set. The scale-free response deviates (95th percentile of the largest per-unit difference from the 0.05 response): sky 0.43 at 0.2 and 0.81 at 0.5, Rigify 0.10 and 0.24, Mixamo 0.07 and 0.20. So 0.05 is in the middle of the range where the answer does not change. Larger steps leave the linear range on IK-driven channels.
- **Location 1 % of the height**: against the 0.5 % and 5 % steps the moved sets differ for 0 channels on sky and Mixamo and for 8 and 1 channels on Rigify (13 at 0.1 %, 37 at 20 %). The scale-free response of Rigify location channels is not linear: 95th percentile 0.66 at 0.1 %, 2.49 at 20 %. Rigify has non-linear location channels (IK, stretch). The 1 % nudge is a local derivative, not a range.
- **One-sided or two-sided.** A channel where the plus nudge moves nothing and the minus nudge moves something exists, but is rare: sky 1 and 1 of 354 rotation channels (plus-only, minus-only), 0 of 315 location channels. Rigify 0 of 558 rotation channels, 6 of 618 location channels at 1 % (10 at 5 %). Mixamo 0. The adaptive rule (try minus when plus is silent) therefore costs almost nothing and catches these. Plus and minus responses differ by more than 5 % of the response for 26 of 558 rotation channels (Rigify at 0.05 rad) and for 336 of 618 location channels at 1 %: the location responses of Rigify are strongly asymmetric, one more reason why the analysis uses rotation for the joint test and location only for the body, IK and pole tests.
- About half of all candidate channels are **dead** (no deform bone moves at either sign): sky 174 of 354 rotation channels, Mixamo 45 of 201, Rigify 151 of 558.

## 6. Cost

Per rig on its own (`results/TABLES.md`, `logs/heldout_wall.txt`). The machine was in use (the user's own bforartists and Blender windows were open), so times are rough.

| rig | pose bones | tracked deform | candidates | evaluations | seconds | ms per evaluation |
|---|---|---|---|---|---|---|
| sky | 151 | 54 | 129 | 4 786 | 13.2 | 2.6 |
| Rigify human | 706 | 182 | 216 | 4 752 | 15.6 | 3.0 |
| Mixamo | 67 | 52 | 67 | 496 | 0.2 | 0.17 |
| cartoon | 384 | 121 | 380 | 6 921 | 10.7 | 1.35 |
| Body Mechanics Jack / Jill | 346 | 63 | 132 | 3 231 / 3 228 | 6.5 / 6.4 | 1.8 |
| MrBHead | 133 | 65 | 121 | 567 | 0.4 | 0.48 |
| wooden doll | 92 | 54 | 92 | 549 | 0.2 | 0.26 |
| Rain | 2 216 | 372 | 2 204 | 45 575 | 606 (wall 612) | 12.7 |

- Number of evaluations is about (candidate channels) x (number of switch states). Rigs without switches need one pass (MrBHead, doll, Mixamo). Rain's 2204 candidates out of 2216 pose bones means the candidate rule prunes almost nothing there: the cost is the rig, not the rule. A pruning rule (skip channels that never moved in a first coarse pass, skip MCH bones) is **not checked**.
- Hiding the meshes during the nudges: cartoon 10.7 s hidden against 46.1 s not hidden (4.3 times), identical results; Rigify no difference (the stand-in mesh is tiny). Results identical for every bone (`results/nohide_*`).
- The earlier spike's per-update costs (2 to 3 ms Rigify and sky, 12 to 17 ms Rain) match what I measure (3.0, 2.6, 12.7).

## 7. IK/FK switches, locks, couplings, mirrors, library, unchanged

**Switches** (`results/switches_*.json`, `code/switch_report.py`). Sources read by drivers that reach a constraint influence (found without names), then flipped:

| rig | sources found | flip changes an influence | classed IK/FK-like (flip makes IK controls live or dead) | default state read from the data |
|---|---|---|---|---|
| sky | 14 | 14 | 4 (`IK` on `IK_hand.L/R`, `IK_foot.L/R`) | arms FK, legs IK (value 1 = IK on) |
| Rigify human | 20 | 16 | 4 (`IK_FK` on the limb parents) | all four limbs IK (value 0 = IK, 1 = FK) |
| Body Mechanics Jack, Jill | 18 | 14 | 4 each (`IK_FK`) | all four limbs IK, same polarity as Rigify |
| cartoon | 14 | 14 | **0**: the four `ikfk_switch` props are found but no IK control was recognised | not determined (the props are 1.0 = IK on by reading the name, not by measurement) |
| Rain | 12 | 10 | **1** of 5 `ik_*` props (`ik_spine`) | other four: not determined |
| MrBHead, wooden doll | 4 and 2 | 0 (they are bone-transform reads) | not measured | **not checked** |

The polarity differs between rigs (sky 1 = IK, Rigify 0 = IK), and the measurement gets it right without a name. The switch classification depends on the IK detector (below), which is the weak link. Switches that are not IK/FK (`FK_limb_follow`, `IK_Stretch`, `neck_follow`, `isolate`, `pivot_slide`, face stickiness) are found as well and classed as "changes which controls are live" or "no change". There is no measured way to tell the meaning of a non-IK/FK switch.

**IK controls.** Translating a control moves a chain end at 1:1 while the chain root head stays, and the chain bends in opposite senses. Found: sky (`IK_foot`, `IK_hand`, poles), Rigify and Body Mechanics (`hand_ik`, `foot_ik`, `foot_spin_ik`, poles on Body Mechanics but not on the Rigify human), and false positives (Rigify `forearm_tweak`, `shin_tweak`, `chest`). **Not found: cartoon (0 IK controls); Rain: the spine IK ends and all poles are found, the hand and foot IK controls are not.** In cartoon the foot IK control does move the foot 1:1 and the leg chain (four segment bones) rotates while its root head stays; for the sideways move I inspected, all chain bones rotate in the same sense, so the "opposite senses" test rejects it. I did not inspect the other axes; why no axis passes is **not checked**.

**Locks.** Reported per control: lock flags, unlocked channels that never move anything (dead), channels that only respond to the minus sign. Rigify-style tweak controls show up as controls with one live axis out of three (`hand_tweak`: axis 1 only). The "more live rotation axes first" ranking rule comes from this.

**Mirror pairs.** v1 finds pairs from mirrored responses (same moved set, mirrored head position). v1 paired only controls that respond in the default state, so FK controls that are dead in the default IK state were never paired: Rigify and sky 0 of 8. v2 (section 8) counts the two global states: truth pairs found 8/8 Mixamo, 6/8 Rigify, 7/8 on cartoon and both Body Mechanics, 6/8 MrBHead, 5/8 Rain, 2/8 sky, 8/8 doll. The channel map between mirrored controls (which axis flips sign) is wrong: the reflected response matches no channel (error close to 1 on sky). Do not use it.

**Library.** `code/lib_test.py`: the rig file is linked (`libraries.load(link=True)`), an override hierarchy is created in memory (`override_hierarchy_create`), the measurer runs on the override. Sky (the library file itself) and the Rigify human (my own file as library): same 4786 / 4752 evaluations, the best control of **all** 54 / 182 bones identical to the direct run, same body ranking, same switch list, hash unchanged. A linked rig that is not overridden cannot be posed: **not checked** (nothing to measure there).

**Unchanged.** On all 9 rigs and both library tests the hash is equal before and after (`unchanged: true` in every `meta`). Negative control (`code/hash_test.py` on sky): the hash differs after a 1e-6 change to one location channel, a 1e-6 change to one Euler channel, a custom property change, a constraint influence change, a mesh `hide_viewport` flip and an added object property, and is equal again after each restore. **Hash blind spots, not checked:** bone selection state (this build's `Bone` has no `select` attribute, so it is not in the hash), undo stack, evaluated copies. Actions are included (names, F-curve key points, drivers); no tested rig had a posed action that the nudges could have overridden: **not checked** for animated channels (a keyed channel may be overwritten at the next frame evaluation and would then read as "dead").

## 8. Second version v2 (clearly separate from the frozen scores)

`code/measure_v2.py`, sha256 `3a1e4f65...3c00` (an earlier sha `b8d65e35...` in `results/SHA256.txt` is the same code before the `list_cap` parameter was added). Same collection step, three analysis changes (`results/V1_to_V2.diff` shows the first sha's diff):

| change | prompted by |
|---|---|
| ranking puts "has a custom shape" first (controls with a widget before helper bones) | **cartoon** (held-out): 5 -> 21 of 22 |
| mirror pairing counts the global switch states 0 and 1, not state 0 only | sky and Rigify (dev): v1 mirror 0 of 8 |
| mirror partner = nearest mirrored head among equal response sets (v1 took the highest overlap) | sky (dev): v1 paired a toe control with a foot control of the other side |

v2 scores (`results/TABLES.md`): development 61/66 (unchanged), held-out A strict **97/132** (cartoon 21, Jack 20, Jill 18, MrBHead 18, **doll 6**, Rain 14), B 92/132. Because cartoon prompted the first change, **cartoon is no longer held-out for v2**. The doll falls from 17 to 6 for the same change: the doll's clavicle controls have custom shapes and the arm and leg bones have none, so the clavicle ranks before the bones that it carries. The change is not a clean win. It is a swap of which rigs fail.

Check that v2 contains v1: v2 run with the v1 ordering and an uncapped list gives A strict 61/66 and 92/132 again, identical per rig to the frozen results (`results/score_devFcap_*`, `heldFcap_*`). To see how much the result depends on the ranking, `code/variants.py` re-ranks the saved held-out data under six orderings (`results/VARIANTS_heldout.txt`). Held-out A strict (cartoon, Jack, Jill, MrBHead, doll, Rain; sum of six): frozen order 92, shape first 97, shape first with degrees of freedom later 90, no degrees-of-freedom rule and shape late 85, shape / IK / specificity first 66. Per rig the swing is up to 20 joints (cartoon 1 to 21, doll 6 to 21). **No single ordering is best on every rig.** The measured list (recall 123 to 125 of 132) is stable. The pick from it is not.

## 9. Anatomical labelling without names (optional stretch C, `code/label.py`)

Marked optional. Uses only deform tree and rest geometry (feet = lowest tails, hands = outermost tails, hips and chest from limb tops, z up, L = +x). Written and tuned on the three development rigs (sha256 in `results/LABEL_SHA.txt`), then run once on the held-out rigs.

Development: sky 7, Rigify human 11, Mixamo **22**. Held-out: cartoon 1, Jack 10, Jill 10, MrBHead 17, doll 16, Rain 2 (of 22). It works on a clean plain skeleton and on the two small hand-built rigs (MrBHead, doll). It fails on rigs with helper segments in the limb chains (Rigify type: wrong merge of near-collinear segments), with scarves, hair and tails (picked as neck and spine), and with disconnected deform trees. It is not good enough to use. **Not checked:** whether weights or mesh geometry would fix the segment problem.

## 10. What measuring can find and what it cannot

Finds (with numbers above):
- Which controls turn a bone at 1:1 about its own head, and the ratio and pivot offset when it does not (MrBHead couplings 2.00 and 0.5; Cartoon `hips`-type pivot offsets appear as pivot distance).
- The body control in 6 of 9 rigs by strict name; in the top 3 on 8 of 9 (Rain is the exception).
- IK/FK switch properties, their polarity and the default state, where the IK detector recognises IK controls (sky, Rigify, Body Mechanics).
- Mirror pairs (with v2), locks, dead channels, quantitative moved sets.
- That a control is a pure helper: moves only its own bone and not its children (tweaks).

Cannot find, or finds wrongly:
- **Which of several equivalent controls the animator uses.** Helper bones (MCH, DEF used as bones, `*_point`, `*_master`, `heelroll`) rotate the joint exactly like the real control. Only convention, widgets, visibility or the user separate them. (Bone visibility is not usable: in sky the true FK controls are saved hidden.)
- **Truth conventions that are not about motion.** Sky `hips` -> `torso`, Rigify `hips`, Rigify spine1/2 "no control" when a hidden FK spine exists.
- **IK end controls on chains with segment bones** (cartoon; Rain hands and feet), poles on the Rigify human.
- **Transform-channel switches** (MrBHead, doll, two on Rain): detected, not measured.
- **Per-limb switch states.** Flipping everything at once makes some limbs IK in both global states (sky arms and legs), which is why the body control needs the union over states.
- Anything that needs the mesh (shape quality) or time (animation).

## 11. Surprises

1. A deform bone that the truth uses is not a deform bone (sky `DEF_foot.L` has `use_deform` off and no weights). The rule "weighted deform bones" misses it. The fix was to track truth and guess bones as extras and to add pass-through deform ancestors.
2. The IK/FK switch of Rigify is 0 = IK: the default state of the Rigify human and both Body Mechanics rigs is IK, which means every FK control is dead in the file as it comes. A measurement in the default state alone finds the wrong controls for the limbs: the FK controls are dead and the IK controls win (seen during development; the scores before the second state were not kept).
3. Setting a custom property from Python does not update the rig until `update_tag()` is called. Without it, flipping a switch changed nothing.
4. In this build, Blender 5 actions have no `fcurves` attribute (layered actions); the hash code had to read `layers/strips/channelbags`.
5. Three of the nine files do not open as a whole in this build (`Corrupt .blend file`, the known toolbar-block problem). Rain opens from its `.blend1` backup; MrBHead and the wooden doll are read as data blocks without the interface, like the earlier spike. Mixamo `xbot.fbx` needs `wm.fbx_import` (the Python importer does not read version 6100). The results of these files are therefore for the file as loaded here: **not checked** whether the interface-free load changes any property that matters (I believe not, it carries objects and their dependencies).
6. The two Body Mechanics rigs behave identically to the Rigify human on the spine: the same two joints fail in the same way.
7. The "free" shape preference that fixes cartoon breaks the doll, which is the opposite of what a more general rule should do.

## 12. What is not checked

- That any of this carries to rigs I did not run (Auto-Rig Pro, CloudRig): **not checked**.
- Whether the strict score on a new rig would be nearer 70 % (held-out v1) or lower: with six rigs, two of them the same rig, the spread between orderings is larger than the spread I can measure.
- Time and memory on very heavy rigs (more than 2200 bones): **not checked**. The response data are dense float32 arrays of (evaluations x tracked bones x 6): about 407 MB in memory for Rain (the Blender process showed about 965 MB at the end, taken from the task list, not a measured peak), 2.6 MB compressed on disk (`results/heldF_rain_resp.npz`).
- Animated channels, Python-scripted drivers (scripts are off by default in the headless run, so a `rig_ui.py`-based rig that sets properties by script is not measured through its script), physics, shape-key drivers.
- Rotation about non-origin pivots set by the user (the 3D cursor etc.): not relevant to pose channels.
- Does the measurement result make the full-body solver better? Not tested; the spike measures description quality only.
- Whether a better ranking exists that does not need rig knowledge: the data (`results/*_resp.npz`) are saved so a new ranking can be tried offline in seconds (`code/reanalyse.py`).

## 13. Held-out contamination, stated plainly

- I read the truth tables of all nine rigs (bone names and controls) before I wrote the measurer, because the brief asked for them as context. I did not run `measure.py` on any held-out rig before the freeze.
- Before the freeze I opened every rig file once to see whether it opens (bone count, mesh names) and ran `guess.py` on all rigs (needed for the guess-only comparison). The guess results include bone choices for the held-out rigs.
- During development I read the earlier spike's notes. They name MrBHead's coupling and the cartoon's pivot offsets. The measurer has no rule for either.
- v2 is tuned with knowledge of the held-out cartoon result. v1 is not.
- The ranking constants (0.8 to 1.25 ratio band, 8 % pivot gate, 1 % pivot band, 0.9 axis cosine, 0.25 rigid tolerance, 12-entry list) were set while looking at sky, the Rigify human and Mixamo.
