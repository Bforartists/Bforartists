# Rig report: sky (animation_fundamental_rigs_release_01/sky.blend)

Investigator for rig `sky` only. Build: `bforartists.exe` 5.4 alpha (hash eee8ff2b189a), headless, `-b --factory-startup`, fresh `BLENDER_USER_RESOURCES` per run, all on D:. Folder: `D:\bfa_spikes_work\7171-measure\per_rig\sky\`. Nothing in the shared `code/`, `results/`, `scripts/` was changed. Anything I did not run is marked "not checked".

Files in this folder:
- `code/` : copies of the first agent's code (paths edited to this folder) plus my own: `dump_rig.py`, `dump2.py` (rig data), `live_check.py`, `live_check2.py` (live deformation tests), `probe.py`, `measure_x.py` (v2 plus my experimental switches), `offline.py`, `compare.py`, `misses.py`, `state_min.py`, `mirror_pole.py`.
- `results/` : `devF_sky.json` + `_resp.npz` (my rerun), `rig_dump.json`, `rig_dump2.json`, `live_check.json`, `all9/` (copies of the nine rigs' saved responses, read only inputs), outputs `rule_run0.txt`, `rule_run1.txt`, `rule_run2.txt`, `misses_V0.txt`, `state_min.txt`, `mirror_pole.txt`, `compare_*.txt`, logs in `logs/`.

## 1. Reproduction

I reran the frozen measurer (`measure_frozen`, same `--extra` file) on sky: `logs/devF_sky.out.txt` ("DONE sky deform 54 cands 129 evals 4786 ... unchanged True").

- The analysis block of my `results/devF_sky.json` is **identical** (Python `==`) to the first agent's `results/devF_sky.json`, and all response arrays in `devF_sky_resp.npz` are bit-identical. So every number below reproduces exactly. Only the wall time differs (14.6 s here, 13.2 s reported; the machine was shared).
- Scores from my copy of `score.py` (`results/score_devF_sky.json`, `score_devV2_sky.json`):

| item | reported (`TABLES.md`) | mine | same? |
|---|---|---|---|
| A strict (frozen v1) | 21/22 | 21/22 | yes |
| truth control in the passing list (uncapped) | 22/22 | 22/22 | yes |
| A or coupled | 21/22 | 21/22 | yes |
| B strict (guess.py bones) | 21/22 | 21/22 | yes |
| guess.py only | 21/22 | 21/22 | yes |
| body control | torso_assistant, truth torso, WRONG | same | yes |
| mirror pairs v1 | 0/8 | 0/8 | yes |
| mirror pairs v2 | 2/8 | 2/8 | yes |
| evaluations | 4786 | 4786 | yes |
| hash unchanged | True | True (`hash_parts_changed` empty) | yes |

The only A miss: joint `hips`, truth `torso`, measured `hips`; truth is rank 8 of 9 in the passing list (`score_devF_sky.json`).

## 2. Truth audit (live rig)

What I read from the rig itself (`results/rig_dump.json`, `rig_dump2.json`) and what I tested live (`results/live_check.json`, `logs/live.out.txt`, `logs/live2.out.txt`; vertex positions of the 31 meshes bound to the armature, evaluated after each change; every change undone, nothing saved):

- 151 pose bones. Bone collections: `Layer 1, 2, 3, 18, 19` are visible, `Layer 8, 17, 24, 32` and the named ones (`Main`, `IK.L`, ...) are hidden. **All 22 truth controls sit in a visible collection and have a custom shape.** The helpers (`hips_master`, `head_master`, `shoulder_master.*`, `*_point`, `IK_*_assistant`, `leg_master`) sit in `Layer 32` or `Layer 8` (hidden) and have no shape.
- The **bone `hide` flag is True on exactly the animator controls** (57 of 129 candidates incl. all 22 truth controls) and False on the helpers. In every other rig of the nine it is never True. So in this file the controls are saved with the flag set (an animator would need to unhide), and the first report's "true FK controls are saved hidden" is right for the flag, but collection visibility points the other way. I treat the flag as an oddity of this file, not as a signal.
- The author's own **selection sets** (custom property `selection_sets` on the rig object): `Main bones` (incl. `hips`, `torso`, `spine1`, `spine2`, `chest`, `shoulder.*`, `head`, `FK_upperarm/forearm/hand.*`, `toes.*`), `Move` (`torso`, `IK_foot.*`, `IK_hand.*`), `FK Legs` (`FK_thigh/shin/foot.*`, `toes.*`), `IK Legs`, `IK arms`, `Scarf`. `neck` is in no set (but it has a shape, a visible collection, and a key in the action). `torso_assistant` is in no set.
- An action `Relax` (frames 1 to 2) is assigned. It keys loc/rot/scale of 62 bones: all 22 truth controls and the other animator controls, none of the helpers. The saved pose is that action at the current frame. Nudges still work (live tests move the meshes), so the action does not block the measurement. Not checked: whether a frame change during measurement would reset a nudge (the measurer never changes frame).
- Rotation modes are all Euler XYZ. The elbow controls `FK_forearm.*` lock X and Y (hinge, Z only); the measurer's candidate rule saw one live channel there (`FK_forearm.L`: live 1, dead []).

Per joint (A = strict hit by the measurer; `live` = tested on the meshes):

| joint | truth control | measured | verdict | evidence |
|---|---|---|---|---|
| hips | torso | hips | **both valid; truth right for the solver** | live: rot `torso` moves 27 of 31 meshes (whole body, feet planted by IK); rot `hips` moves 7 (thighs, knees, shins, 41 pelvis verts of the torso cage). Both are in the author's `Main bones`; only `torso` is in `Move`. The deform tree has `hips` and `torso_assistant` as two roots with the same head and tail; the spine hangs under `torso_assistant`, not under `hips`. The solver's hip joint carries the spine, `hips` does not. `hips` is a pelvis tilt control |
| spine1 | spine1 | spine1 | hit, both valid | live: moves 21 meshes; collection visible, shape, in `Main bones`. Parents (`torso`, `master`) also pass but move more |
| spine2 | spine2 | spine2 | hit | live 21 meshes |
| spine3 | chest | chest | hit | live 21 meshes |
| neck | neck | neck | hit | live: 4 meshes (neck, head, eyes, 5 torso verts) |
| head | head | head | hit; `head_master` identical | live: `head` and `head_master` move the same 2 meshes with the same displacement; `head_master` is hidden (Layer 32), no shape. Truth right |
| clav L/R | shoulder.* | shoulder.* | hit | live (L): 9 meshes |
| uarm L/R | FK_upperarm.* | same | hit | live: 8 meshes in the default state; dead when `IK_hand.L` IK=1 |
| farm L/R | FK_forearm.* | same | hit | live (L): 6 meshes (Z only; X is locked in the UI, scripts bypass the lock) |
| hand L/R | FK_hand.* | same | hit | live (L): 5 meshes |
| thigh L/R | FK_thigh.* | same | hit **only after flipping the leg to FK** | live: default (leg IK on) 0 meshes move; with `IK_foot.L` IK=0: 5 meshes. Flipping only the other leg: 0 meshes |
| shin L/R | FK_shin.* | same | hit, same condition | live (L, IK=0): 3 meshes |
| foot L/R | FK_foot.* | same | hit, same condition | live (L, IK=0): 2 meshes |
| toe L/R | toes.* | toes.* | hit | live (L): 1 mesh. One control for both IK and FK |

Not live-tested (only measured): `FK_*.R` arm joints, `shoulder.R`, `spine1` etc. were checked on the L side or by the same-named response data. `FK_hand` and the R side rely on measured responses (the same data the truth is scored on).

Truth verdict summary: **0 of 22 truth entries wrong. 1 joint (hips) where the measured answer is also valid** (it is a different, narrower control). 21 hits right.

Body control: truth `torso`, measured `torso_assistant`. Live (`live_check2`): translating `torso` and `torso_assistant` moves every mesh vertex identically (max difference 2.4e-7 m); `master` differs by 0.1 m on the feet (it also drags the IK feet). `torso_assistant` is a deform bone, child of `torso`, visible, with a shape, but in no selection set; `torso` is in `Move`. Verdict: **both give the same motion; the truth (`torso`, the parent, the author's Move control) is the better answer.** A solver would not notice, a user would.

## 3. The separating signal and a rule

Real misses on sky: `hips` (A) and the body control. Everything else is a hit.

What separates them (all name-free):
1. **Body control.** `torso` and `torso_assistant` have the same response; the child's moved set is the parent's minus the parent itself (`n_all_moved` 111 vs 112). The ranking prefers "fewest bones dragged", which picks the child, a duplicate handle. Signal: parent/child pair with an identical response up to the bones between them. Rule `body_anc`: among body candidates, if an ancestor control's `n_all_moved` exceeds the best one's by at most the chain length between them, take the ancestor (repeat upward). The world root `master` is not taken (147 vs 111).
2. **Hips.** The measurer calls a control "carrying" when the deform children in the tree turn with it. `hips` has only the legs as tree children and they turn with it in state 1 (legs FK). Its anatomical successor (`spine1`, whose head sits at the `hips` tail) does not turn. Signal: deform bones whose head is at this bone's tail but that the rig parents elsewhere must turn too (`geo_carry`). Then `torso` carries and `hips` does not; `torso` vs `torso_assistant` still ties, settled by the ancestor rule restricted to controls that both have a custom shape (`anc_tie`; without the shape restriction `head_master` wins over `head`).
3. Visibility and shape: on sky the filter "custom shape and in a visible collection" removes every helper from every joint's passing list and keeps the truth control for 22/22 joints (`all` passing list 4 to 10 controls, after the filter 2 to 8; this is also the reason the v2 "shape first" order works here). It does not decide between a control and its own ancestors.
4. Keyed in an existing action: also excludes all helpers on sky, adds nothing after the shape and visibility filter, and is not testable on the other eight (not checked whether they carry an action).

Offline test on the saved responses of all nine rigs (`offline.py` re-ranks with `measure_x.py` = v2 plus my switches; the harness reproduces the first agent's numbers: V0 153 = 61 + 92, V1 158 = 61 + 97, 189 in the passing list; `results/rule_run1.txt`, `rule_run2.txt`). A strict, sum of 22 joints per rig; `!` = body control wrong. V0 = frozen order, V1 = "shape first" order of `variants.py`.

| configuration | sky | rigify | mixamo | cartoon | bm_jack | bm_jill | mrb | doll | rain | total | body right |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 frozen order | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 14 | **153** | 6/9 |
| V0 + `body_anc` | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 14 | **153** | **7/9** |
| V0 + `anc_tie`(shape) + `body_anc` | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 13 | 152 | 7/9 |
| V0 + `geo_carry` + `anc_tie`(shape) + `body_anc` | **22** | 16 | 22 | 11 | 20 | 18 | 18 | 17 | 10 | 154 | 7/9 |
| V1 shape first | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 6 | 14 | **158** | 6/9 |
| V1 + `body_anc` | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 6 | 14 | **158** | **7/9** |
| V1 + `geo_carry` + `anc_tie`(shape) + `body_anc` | **22** | 16 | 22 | 17 | 20 | 18 | 18 | 6 | 10 | 149 | 7/9 |
| V1 + `anc_tie`(shape) + `body_anc` | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 6 | 13 | 157 | 7/9 |
| (tried) V0 `succ` key before carry | 19 | 16 | 20 | 11 | 20 | 18 | 18 | 17 | 11 | 150 | 6/9 |
| (tried) V0 `succ` + `anc_tie` + `body_anc` | 19 | 16 | 20 | 11 | 20 | 18 | 18 | 17 | 10 | 149 | 7/9 |
| (tried) V1 `succ` + `anc_tie` + `body_anc` | 19 | 16 | 20 | 16 | 20 | 18 | 18 | 6 | 10 | 143 | 7/9 |
| (tried) V0, `vis` (visible collection) first | 21 | 18 | 22 | 9 | 8 | 6 | 18 | 17 | 14 | 133 | 6/9 |
| (tried) V0, `vis` after `pivot` | 21 | 18 | 22 | 13 | 14 | 16 | 18 | 17 | 14 | 153 | 6/9 |

Reading:
- **`body_anc` is a clean gain**: body control right on 7 of 9 rigs instead of 6, no change in any A score on any rig, in either order. It fixes sky only; the other two wrong bodies (doll `waist` vs `waist.001`, Rain `MSTR-Hips` vs `MSTR-Pelvis`) are not changed. The doll looks like the same relation (truth is the parent `waist.001`, the measurer picked the child `waist`) but the rule does not fire there; I did not investigate why (not checked).
- **The hips fix (`geo_carry` + `anc_tie`) is not safe.** Sky 21 to 22, but rigify loses 2 (both clavicles go to `root`, because the clavicle then no longer "carries" its upper arm, whose DEF is not its tree child), Rain loses 4, doll is unchanged. Cartoon gains 6 in V0 (it removes DEF-bone helpers by carry) but loses 4 in V1. Net +1 in V0, **-9 in V1**. I do not recommend it.
- Other tries that fail: a "successor must turn" key (`succ`), visibility as first or early key (hurts Body Mechanics, whose FK controls sit in hidden collections, and cartoon's FK limbs), the `anc_tie` without shape restriction (picks `head_master`, hurts cartoon).
- So the sky miss at `hips` is the kind of miss the data cannot separate generically: the narrow pelvis control and the whole torso control are both correct rotators about the hips head, and which one "is the hips" depends on whether the solver wants the spine to follow. A rule would have to know the intended skeleton (that spine1 is a child of hips), which the deform tree of this rig does not say.

Joint-by-joint gains and losses of `geo_carry` + `anc_tie` + `body_anc` against the same order without it (`results/compare_V0_geo.txt`, `compare_V1_geo.txt`):
- V0 (153 to 154): gain sky `hips` (`hips` to `torso`); cartoon forearm, hand, shin L and R (6 joints: DEF helpers replaced by the real control). Losses: Rigify both clavicles (`shoulder.*` to `root`); Rain neck (`FK-Neck` to `ROOT_Child`), both clavicles (`MSTR-Clavicle.*` to `FK-RibCage`), upper arm L (`FK-Upperarm.L` to `FK-Upperarm_Parent.L`). Body: sky `torso_assistant` to `torso`.
- V1 (158 to 149): same sky gain; losses Rigify both clavicles, cartoon spine1, neck, both clavicles, Rain the same four. No gains besides sky.
- `body_anc` alone: no joint list was produced (the comparison run was not completed). Its totals are in `results/rule_run0.txt` (V0 body_anc: per-rig scores equal to V0, body 7/9; V1 body_anc: equal to V1, body 7/9), so A is unchanged on all nine rigs.
- Sources of the table rows: `results/rule_run0.txt` (body_anc, anc_tie without shape restriction: V0 anc_tie 147 with cartoon 1 and sky 20, V1 anc_tie 150), `rule_run1.txt` (anc_tie with shape restriction, geo variants), `rule_run2.txt` (the `succ` tries). The two `vis` rows were printed to the console and are not in a file (rerun: `python code/offline.py x "<order>"` with `vis` in the order).

## 4. The rest of the rig

### 4.1 Body control
Measured `torso_assistant` (frac 1.0, n_all 111), `torso` second (112), `master` third (147) (`score_devF_sky.json` `body_ranking`). Right answer `torso` (see section 2). Live: `torso` and `torso_assistant` produce the same mesh motion. Fixed by `body_anc` (section 3). Both are right for the solver, wrong only for the name.

### 4.2 IK controls
`results/devF_sky.json` `ik_candidates` + live tests:
- Found as IK ends: `IK_foot.L/R` (state 0, legs IK by default), `IK_hand.L/R` (state 1, after the arm flip). Right.
- False duplicates: `IK_foot_assistant.*`, `IK_hand_assistant.*` (hidden helpers, Layer 32, child of the real IK control). They respond like the real control. Both are reported as IK ends. A user cannot tell which to use; the `shape and visible` filter separates them (the helper has none).
- Poles: `elbow_pole.L/R` found (state 1; also their `elbow_pole.parent.*` helpers). **Knee poles (`knee_pole.L/R`) missed**: their nudge turns the leg chain by 0.017 rad, the detector needs > 0.02. With the threshold at 0.01 (`pole_ang`, my offline test) the knee poles and `knee_pole.foot.*` are found; poles go 4 to 8 on sky; unchanged on Rigify, Mixamo, cartoon, Jack, Jill, MrBHead, doll; Rain 18 to 32 (no truth for poles, so false positives on Rain are not checked). (`results/mirror_pole.txt`.)
- Live: `IK_foot.L` moves the foot 1:1 in the default state and does nothing after `IK_foot.L` IK=0; `IK_hand.L` the reverse (`logs/live.out.txt`). Elbow pole live test (locX 0.05) moved no mesh by more than the 1e-4 threshold: not conclusive (the pole turns the elbow by 0.02 rad only).

### 4.3 IK/FK switches
Measured (`results/switches_devF_sky.json`): 14 sources found, all 14 change an influence; 4 classed IK/FK-like:

| switch | default | alt | meaning (measured) | live check |
|---|---|---|---|---|
| `IK_hand.L/R` prop `IK` | 0 | 1 | 1 = arm IK on. Default: arms FK | FK_upperarm.L moves 8 meshes at 0, nothing at 1; `IK_hand.L` loc the reverse. Right |
| `IK_foot.L/R` prop `IK` | 1 | 0 | 1 = leg IK on. Default: legs IK | FK_thigh.L nothing at 1, 5 meshes at 0. Flipping the other leg's switch does nothing. Right |

So state, polarity (1 = IK on, both limbs), default (arms FK, legs IK) and "flipping makes the reported controls live" are all right. Per limb, flips are independent (live-tested).
The other 10 sources: `hinge` on `shoulder.L/R`, `head`, `hips`, `FK_upperarm.L/R` (follow-parent switches), and `Master / Torso / Chest` and `Master / Torso / Foot` on the poles (values 1, 2, 3; default 3; the measurer only tries 1, so value 2 is never tried and the meaning (space of the pole) is not found). Classified "changes which controls are live" or "no change". Live: `hips.hinge`=0 makes `torso` stop turning the hips and legs (21 meshes move instead of 27), `hips` unchanged. So `hinge` switches change what carries what, which the measured description does not say in words.

**Problem found: the reported state.** "Best state" is the one with the smallest moved set. For 10 of 22 joints it is state 1 = *all 14 switches flipped at once* (arms to IK, hinges flipped), where a smaller change would do: spine1, spine2, spine3 (state 0 qualifies, the arms follow the spine in FK), hips, and thigh/shin/foot L and R (single switch `IK_foot.L` or `.R` suffices: states 4 and 5 qualify). 9 of the 10 have a cheaper state for the same control (`results/state_min.txt`). Applying "state 1" as written would put the arms in IK and make the arm FK controls dead. Same on other rigs: joints whose best is state 1 but a cheaper state exists for the same control: sky 9, rigify 10, cartoon 4, bm_jack 8, bm_jill 8, rain 7 (mixamo, mrb, doll 0). A post-step "of the states where the chosen control qualifies, take the one with the fewest flipped switches" fixes the state without touching the control choice (not run through the scorer, only counted; the choice of control is unchanged by construction).

### 4.4 Couplings and ratios
All truth controls have ratio 1.00 about their own head (`fk` entries). No gearing in sky's FK chain. Couplings reported (`coupled` lists): `chest` and `scarf4` from the hidden control `spine` at ratio 1.8 (`spine` has the property `influence` 0.6 and a constraint: a helper blend, not an animator control; it is why `spine` shows ratio 1.20 for spine2). `hips`, `shoulder.*` give partial ratios on the `*_cap` deform bones (0.45, 0.85, 1.13, 0.82): these are twist helpers, not user-facing. So: nothing right is missing, nothing user-facing is wrong; the couplings are about helpers.

### 4.5 Locks
`FK_forearm.L/R` lock X and Y: the measurer reports one live channel (Z), matching the lock flags. `FK_thigh`, `FK_shin`, `FK_foot` show all rotation channels dead in state 0 (leg IK on): right. Not checked: location locks per control beyond a spot check (FK_thigh loc locked, matches).

### 4.6 Mirror pairs
v1 0/8, v2 2/8 truth pairs (`score_devV2_sky.json`): only `FK_thigh.*` and `FK_shin.*` pair. Missing: clavicle, upper arm, forearm, hand, foot, toe. Two wrong pairs: `toes.R` with `FK_instep.L` and `toes.L` with `FK_instep.R` (cross pairs; `FK_instep` shares its head with `toes`).
Cause (found): the mirror step maps each deform bone to the deform bone with the nearest mirrored *head*. Several deform bones share a head (e.g. `hand_middle.L` and `DEF_hand.L`, `toes.L` and `DEF_instep.L`), so `hand_middle.L` maps to `DEF_hand.R` and so on. The arm controls' moved sets then do not mirror onto each other (Jaccard < 0.8) and are never paired. Fix tested offline (`mirror_tail`: add the mirrored tail distance when choosing the partner, head distance still gates): sky **2/8 to 4/8**; no change in truth pairs on Rigify 6/8, Mixamo 8/8, cartoon 7/8, Jack 7/8, Jill 7/8, MrBHead 6/8, doll 8/8 (measured-pair count 1, as before), Rain 5/8 (`results/mirror_pole.txt`). Total pairs listed grow on Rigify 71 to 72, Rain 259 to 302 (correctness of the extra pairs: not checked). Still 4 of 8 missing on sky after the fix: reason not isolated.
The channel map between mirrored controls is wrong, as the first report says (error near 1 on `IK_foot`).

## 5. Would the solver work from this?

For FK posing of sky, taking the measured description as is: **it would pose most of the body correctly, but not all of it, and not without corrections.** What a user would have to correct by hand:

1. **hips**: measured `hips` (pelvis only; the spine would not follow). Should be `torso`. 1 correction.
2. **body control**: `torso_assistant` instead of `torso` (same motion). 1 correction if the name matters, 0 for the solver.
3. **State to apply**: the description says state 1 (flip all 14 switches) for 10 joints. Right: leave arms at default (FK), set `IK_foot.L` and `.R` to 0 (legs FK). 1 decision, 9 joints affected, 2 switch values to set by hand.
4. **Mirror**: 6 of 8 limb control pairs missing in v2 (4 of 8 missing with my fix). The L/R pairing would come from the user or from names.
5. **Joint to bone labelling** is not part of the measurement: guess.py (names) gets 21 of 22 (B = 21/22); the name-free labelling `label.py` gets 7 of 22 on sky (`TABLES.md`). Without names a user would have to label about 15 joints by hand. Not re-run by me beyond reproducing the table numbers.
6. Hierarchy: the deform tree of sky has two roots at the pelvis (`hips` and `torso_assistant`, same head) and the spine below `torso_assistant`. A solver that builds its skeleton from the deform parents would get hips -> legs only. Not tested with the solver.

Count: 4 corrections to the control description (hips, body name, leg switch state, mirror pairs) plus the joint labelling if names are not used. The hip joint is the only real error; the others are about what to switch and how to name.

## 6. Weak spots in my own work

- The ranking rule tests are offline on responses of nine rigs, two of which (Jack, Jill) are one rig; the truth tables are the first agent's. I tuned `body_anc` and `geo_carry` while looking at sky, so sky is not an independent test for them. The all-rig scores are the check, and for the hips rule they are negative.
- The `anc_tie` shape restriction was added after seeing `head_master` win, with the same rig in view.
- Live tests used vertex displacement above 1e-4 m of the evaluated meshes, one control at a time, on the L side mostly; R side, FK_hand, spine rows rely on measured responses. The "locked axis" test was meaningless (scripts bypass lock flags) and is only noted, not used.
- The elbow-pole live test moved nothing above threshold: not conclusive.
- The three-file comparison set was cut to two (`compare_V0_geo.txt`, `compare_V1_geo.txt`) because Rain's 45 k responses made each pass take about 10 minutes on the shared machine; one `succ` run (V0 `succ` after `carry`) was stopped and is not reported.
- I did not run the solver, and did not run a new Blender measurement with any of my rule changes (they are offline re-analyses only, as the brief asks).
- The `hide` flag oddity (set on the controls) I could not explain; I did not check whether the build or the file conversion set it.
- The Relax action: not checked whether measuring at another frame changes any result.
