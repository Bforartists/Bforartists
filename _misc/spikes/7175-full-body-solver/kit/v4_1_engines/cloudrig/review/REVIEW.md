# Review of the puppet kit 4.1 run on the CloudRig light biped

8 December 2026. Independent check of `ENGINE_PUPPET_V4_1.md` (this folder's parent). Every number below comes from my own scripts (`review/scripts/`) and my own start poses. The frozen kits (v3, v4, 4.1) were imported as the thing under test and never edited. The rig is a byte copy of `cloudrig__biped_light.blend` (sha256 0455dcb3…, the same bytes as the tester's copy), opened headless with `-b --factory-startup -t 1`, a fresh user-resources folder per run, no autoexec, never saved. Units: mm and degrees. H = character height = 1788 mm. "Miss" = distance of the dragged joint on the rig from where the drag asked it to go. "Pinned moved" = largest move of a pinned foot or toe joint on the rig. All positions are measured on the deform bones named in map T, for every map, so the maps are measured alike.

A drag in my scripts is what the kit's operator does: read the pose, press, N moves with one write and one update each, release (the kit's fit). Default: 20 moves, mode `keep`. Drags: hand 0.06 H forward (107 mm), chest (0.05 H forward, 0.02 H down), hips 0.05 H down, foot (0.06 H forward, 0.02 H up), and hand drags of 2 mm, 1 mm and 0.1 mm (5 moves).

One trap I hit and fixed in my own harness: setting the `Spine_ik` property from Python and updating the view layer does not re-run the switch drivers (`scripts/driver_check.py`, `logs/drvchk.log`: influence stays 1.000 after the property is set to 0 until the object is tagged). My start builder now tags the object. Only two of my starts (rest poses) had been affected, and at rest the FK and IK spine coincide; the rerun gave the same numbers to the printed digit.

## 1. Freeze and the tester's patched copy

- `sha256sum -c FREEZE.txt`: v3 20 of 20 OK, v4 23 of 23 OK, 4.1 23 of 23 OK. `puppet.py` sha256: v3 4c1f254e…, v4 6dac694d…, 4.1 e52bbbcf… (equal to the 4.1 FREEZE line). Each of my result files records the sha256 of the `puppet.py` it ran.
- The tester's `scripts/rig_tests_cr.py` differs from the frozen 4.1 `rig_tests.py` in exactly three lines, as stated: the code folder is fixed (PATCH 1), the quaternion/axis-angle test control is `FK-UpperArm.L` (PATCH 2), and that control is switched to quaternion for the quaternion case (PATCH 3). `puppet.py` and the solver are not touched.
- Maps: T is identical (as JSON) to the earlier tester's map; LIKO is identical to the earlier review's LIKO; LIKOR differs from LIKO only in the 23 joints that LIKO put on ORG bones (`bone` back to the deform bone, the ORG bone in `read`). Copies in `review/maps/`.

Verdict: holds.

## 2. The regression (map T, stored IK spine state)

### Reproduced

| case (map T, Spine_ik 1, limbs IK as stored) | v3 | v4 | 4.1 |
|---|---|---|---|
| hand drag 0.06 H from rest, miss | 7.87 | 85.92 | 85.93 |
| same, left hand | 7.87 | 103.20 | 103.21 |
| hand drag 2 mm / 1 mm / 0.1 mm, miss | 0.00 / 0.00 / 0.00 | 214.16 / 233.40 / 0.00 | 76.18 / 232.96 / 0.00 |
| same, largest mesh move (a clean drag moves it 2 / 1 / 0.1 mm) | 2.01 / 1.00 / 0.10 | | 182.86 / 372.34 / 0.10 |
| worst hand miss over my 5 posed IK-spine starts (all drag sizes) | 19.88 | 242.19 | 242.28 |
| FK arm in the IK spine state (`mixed_ikspine`), left hand drag | 66.73 | 1108.09 | 860.87 |

Files: `out/reg_<v3|v4|v4_1>_T.json`, table `out/cmp_reg.txt`. v4 and 4.1 are the same failure: v4.1 did not touch this path.

The number depends on how many writes the drag has. The same 107 mm hand drag from rest, split into 1, 2, 5, 10, 20, 40 moves, misses by 208.45, 21.69, 193.25, 165.45, 85.93, 134.52 mm in 4.1; v3 gives 7.87 mm for every split (`out/mv_v4_1_T.json`, `out/mv_v3_T.json`). Inside one drag the miss jumps from move to move (7.3, 72.5, 244.3, 63.8 mm …). So 85.93 mm is one sample of an unstable process. A real mouse drag has many more events than 20; its result is not predictable.

### Cause

Code location (frozen 4.1 `puppet.py`, `Rig.write`; the same lines exist in v4 at 494, 537, 540, 541):

- line 498: `Cm, tgt = self._constraint_effect(c)` is computed fresh at every write from the last update.
- `_constraint_effect` (line 379): `C = M_evaluated @ inv(P)`, with `P` built from the control's current basis. `FK-Spine` and `FK-Chest` carry a Copy Transforms constraint from the IK spine (`IK-STR-Spine`, `IK-STR-Chest`), influence driven by `Spine_ik`. At influence 1 the evaluated matrix does not depend on the basis at all. So `C` absorbs the inverse of whatever basis the writer put there on the previous move.
- line 546: `Rl = rb.T @ Ra`, with `rb` containing that `C`. The new basis is therefore "old basis times the change". The change since press is counted again on every write.
- line 549: `Lp @ _scale_rot(Lp.T @ Rl, gain)` multiplies this whole accumulated rotation by the gain. With gain 2 the hidden basis roughly doubles at every write (it runs to arbitrary angles: up to 178 degrees after one drag).
- line 550 (new in v4, "children are predicted from what is really written"): `Ra = rb @ Rl`. The prediction of `FK-Spine` and `FK-Chest`, which their children (`Chest`, so the shoulders, neck and arms) are written against, now follows that runaway basis. In v3 the prediction was the puppet's target orientation (`Mc[:3,:3] = Ra` with `Ra` the target), so the runaway stayed hidden in the overridden channels.

In short: the constraint-effect model `M = C · P` is right for parent-like constraints (Child Of, Armature), but wrong for a constraint that replaces the basis. With a gain above 1 the error feeds back and grows at every write, and since v4 the children are written against it.

Proof with patched copies of 4.1 (`review/code_A|B|C/`, diffs in `out/patch_diffs.txt`, sha256 in `out/patch_sha.txt`; the frozen kit is untouched):

| patch | what it changes | ik_rest hand 0.06 H, miss for 1/2/5/10/20/40 moves | worst T miss over all 22 starts | hidden FK-Spine/FK-Chest turn after a drag |
|---|---|---|---|---|
| none (4.1) | | 208.45 / 21.69 / 193.25 / 165.45 / 85.93 / 134.52 | 860.87 | up to 177.5 deg |
| A | line 550 only for unconstrained controls (v3 prediction) | 7.87 for every split | 190.07 (in-between switch states) | up to 177.4 deg (as v3) |
| B | a control fully replaced by Copy Transforms is not written; its children follow its evaluated matrix | 6.68 for every split | 96.29 (in-between states) | 0 |
| C | `C` of a Copy Transforms constraint taken once at press, not after every update | 7.87 for every split | 66.73 | at most 12.9 deg (the puppet's own spine change) |

Patch C removes the instability everywhere I looked, also in the in-between switch states where v3 was already unstable (Spine_ik 0.5: v3 130.52 / 4.1 43.41 / C 5.45 mm). It changes nothing on LIKOR except the in-between states (3.22 → 4.85 mm, 5.45 → 6.51 mm). Files `out/reg_C_*.json`, `out/mv_C_T.json`.

Described fix (not applied to the kit): take `C` at press for any written control that has a replacing constraint (Copy Transforms, Copy Rotation, Copy Location in Replace mode) with influence above 0, and apply the gain to the change since press measured against that fixed frame. Better still: when the influence is 1, do not write the control at all and predict its children from its evaluated matrix (patch B), because the written value has no effect and only leaves hidden values and keys behind.

### Scope

- Gain: the growth needs a gain above 1. With the same controls on map T in the stored state (`out/reg_<v>_T_g05|g1|g15.json`), hand drag from rest: gain 0.5 → v3 7.9, 4.1 6.7 mm; gain 1 → 7.9 and 7.9 mm (equal); gain 1.5 → v3 7.9, 4.1 28.8 mm; gain 2 → 7.87 and 85.93 mm. With gain 1 the prediction is right, but the hidden basis still drifts (42 deg after one drag, v3 and 4.1 alike).
- Constraint: it needs a written control on which a replacing constraint acts with influence above 0 at the moment of writing. A Child Of or Armature parent does not trigger it (there `C` does not depend on the basis). On this rig that is `FK-Spine`, `FK-Chest` (and `FK-Hips`, which no map writes) whenever `Spine_ik` is above 0.
- So it is not only "this map". It occurs on any map, on any rig, that writes a control with a gain above 1 while a replacing constraint acts on it. Partial influence (a switch value between 0 and 1) is unstable even in v3 with gain 2 (T, Spine_ik 0.5: 142.98 mm in v3, 96.29 mm in 4.1).
- LIKO and LIKOR: no row worse than v3 by more than 0.5 mm in any spine state (176 rows each: 22 starts × hand/left hand/chest/hips/foot and the tiny hand drags; FK state, stored IK state, Spine_ik 0.3/0.5/0.7, both spine sets posed). Largest hand miss in the in-between states: 5.45 mm (Spine_ik 0.5, same in v3). LIKO resolves the spine to FK at Spine_ik ≤ 0.5 and writes `FK-Spine` (gain 1) under half influence: the hidden FK-Spine gets twice the puppet's spine change (13.8 deg for a 6.8 deg change, v3 and 4.1 alike), and switching to FK afterwards moves the chest region 85 mm (`out/hid_v4_1_LIKOR.json`). That is small but it is not "unaffected in every state".

## 3. Headline fixes, re-measured with drags

Tester's number vs mine. My starts differ from the tester's, so equal numbers are not expected; the question is whether the claim holds.

| claim | tester (v3 → 4.1) | mine (v3 → 4.1) | file |
|---|---|---|---|
| gain defect gone, FK spine state, T: hand drag from rest | 20.61 → 0.25 | 2.25 → 0.03 (arms IK); FK-Spine X 12 + FK-Chest Z 8: 9.35 → 1.79; every limb FK + many controls: 153.59 → 1.06; 2 mm drags 4.75 → 0.02, 1 mm 4.74 → 0.04 | `reg_*_T` |
| same, FK fit reach 0.5 | 100.2 → 6.34 | 100.20 → 13.63 with IK limbs (LIKOR 13.62 → 13.60, so the 13.6 is the spine-FK/IK-arm geometry, not the map) | `fit_*` |
| body control rotation kept: hand drag after 90 deg turn | 534 → 0.22 | 40 deg turn + 12 deg tilt, spine FK: T 94.71 → 0.05, LIKOR 0.05; 2 mm drag 76.45 → 0.00; -120 deg turn + 8 deg tilt: T 354.02 → 45.53, 2 mm 370.66 → 0.93 (the 45.5 mm: the right IK hand target is 702 mm beyond reach after the turn, `gap_LIKOR.json`) | `reg_*` |
| moved FK control locations kept | foot drag 39.97 → 0.59; pinned on hips drag 50 → 16.2 | several controls moved (`loc_fk`): hand 42.97 → 4.97 (T), 22.88 → 6.12 (LIKOR); 2 mm hand 44.37 → 0.07; foot drag 35.02 → 0.59; pinned on every drag 35.00 → 0.00. FK-Knee.R 40 mm up: hips drag pinned 40.50 → 16.20 (T) / 16.25 (LIKOR), chest drag 40.13 → 4.09; FK-Foot.L 30 mm forward: hips 29.59 → 0.43 (T) / 12.55 (LIKOR), chest 9.17 (LIKOR) | `reg_*`, `loc2_*` |
| keys past 180 deg no longer spin | Euler 143.8 → 20.5 deg, axis 177.7 → 20.5 | LIKOR, every written control keyed, drags at a key and between keys, 0.04 H, 1 mm, 0.1 mm: largest step between frames Euler 77.0 → 29.6 (curve itself 29.6), axis-angle 178.2 → 37.5 (curve 35.5), quaternion 108.6 → 108.7 (curve 108.6); FK-Hand.R at its 200 deg key stays 200 (v3: -160). Map T in the stored IK spine state: steps up to 166.8 deg, misses up to 1031.46 mm | `k180_*` |
| pinned feet on hand drags | 50.0 → 0.29 | worst over all my hand drags, all maps: v3 40.00 → 4.1 0.05 | `reg_*`, `loc2_*` |
| `read` removes the twist read error | 137.0 / 245.3 → 0.003 | 137.008 / 245.296 / 242.901 → 0.003 / 0.010 / 0.003 (arm roll 30 + elbow 60; thigh roll 30 + knee 60; arm roll -45 + elbow 90); drag miss 0.94 → 0.60, 2.53 → 0.16, 6.48 → 0.54 | `tw_*` |
| touch writes nothing | 0.00 | not re-measured as touches; a 0.1 mm hand drag moves the mesh at most 0.18 mm on every map and start in 4.1 | `reg_*` |
| unwritten controls, IK targets of pinned feet | | unwritten channels changed by 0 on every drag and map, v3 and 4.1; pinned IK foot targets moved at most 0.10 mm | `reg_*` |

Keyed animation over all frames (`anim_*`, `switch_*`, `k180_*`; keys at 1/11/21/31 or 1/6/11/16/21, drags at keys and between keys, then the kit's key step, every frame compared):

- LIKOR, 4.1: misses 0.00 to 0.10 mm at every frame and size; no spin. Frames outside the two neighbouring keys change by up to 19.2 mm with Bezier keys and by 0.00 mm with linear keys (`anim_v4_1_LIKOR_lin.json`, `switch_v4_1_LIKOR_lin.json`, `k180_v4_1_LIKOR_lin.json`). The Bezier change is Blender's auto handles: a new key reshapes its neighbours' handles. v3 on LIKOR: 91.4 mm outside the neighbouring keys and 373 mm at some frame.
- When a written control has no curve, the key step gives it a single key, which holds that pose at every frame. With only two controls carrying curves, one 0.04 H drag changed frames outside the neighbouring keys by 75 to 98 mm (`anim_v4_1_LIKOR_minl.json`, linear). This explains the tester's unexplained 56 mm in `dragkeys` (only one control has a curve there; the drag is 0.03 H = 54 mm). Inferred, not re-run on the tester's case.
- T, 4.1: misses up to 232.96 mm (anim), 1031.46 mm (k180) in the IK spine state. With patch C: 3.07 mm worst, 3.51 mm outside the neighbouring keys.

## 4. Poses the tester did not try

| start | T v3 → 4.1 (→ patch C) | LIKOR v3 → 4.1 |
|---|---|---|
| both spine sets posed, IK state (`both_ik`), left hand | 16.51 → 223.02 (→ 17.22) | 3.82 → 3.82 |
| both sets posed, FK state (`both_fk`), hand / 2 mm | 6.25 → 3.96 / 5.85 → 0.09 | 3.14 → 3.14 / 0.00 → 0.00 |
| switch in between, Spine_ik 0.3 / 0.5 / 0.7 (both sets posed), hand | 30.28 / 142.98 / 120.15 → 3.01 / 96.29 / 40.76 (→ 2.99 / 6.90 / 11.11) | 3.01 / 5.45 / 0.33, same in both |
| switch keyed over time (Spine_ik 1,1,0,0 at 1/11/21/31), drags at 9 frames, two sizes | miss up to 283.83 → 232.96 (→ 3.07) | 0.03 → 0.02 |
| IK and FK limbs mixed, IK spine (`mixed_ikspine`), FK left hand | 66.73 → 860.87 (→ 66.73) | 0.68 or less |
| mixed, FK spine | 26.69 → 1.50 | 0.77 or less |
| many controls changed together, IK (`many_ik`), left hand | 127.95 → 116.39 (v4: 36.58) | 18.92 → 18.92 (left IK hand target 188 mm beyond reach) |
| many controls, FK limbs and spine (`many_fk`), hand | 153.59 → 1.06 | 54.77 → 0.76 |
| after an IK-spine drag, spine switched to FK: chest turn | 45 to 156 deg → 55 to 177 deg (→ 6 to 8 deg) | 0 deg |

New failures (all with files in `review/out/`):

1. **Map T, stored IK spine state, 4.1 (and v4):** the regression of section 2. Worst miss 860.87 mm (`reg_v4_1_T`), 1031.46 mm with keys (`k180_v4_1_T`). 1 mm and 2 mm drags miss by up to 242 mm (0 mm on some starts).
2. **Map T, hidden FK spine values (v3 and 4.1):** one hand drag in the IK spine state writes `FK-Spine` and `FK-Chest`, which the constraint hides. Switching to FK afterwards turns the chest by 45 to 177 deg and moves chest, neck, head and shoulder points by 109 to 817 mm (`hid_v3_T`, `hid_v4_1_T`). The key step keys these values too (they are written controls). Patch C: 6 to 8 deg (the puppet's real spine change).
3. **Map T cannot write the IK spine at all.** Even with patch C the IK-state fit at reach 0.5 is 169.76 mm (v3 169.77, 4.1 318.59; `fit_*_T`), and an FK arm drag in the IK spine state misses 66.73 mm. Only a map with an IK route for the spine (LIKO, LIKOR) can work in the stored state.
4. **In-between switch values on map T:** unstable in v3 and 4.1 (up to 142.98 and 96.29 mm). Patch C: 11.11 mm worst.
5. **The kit's check cannot see failures 1 to 4.** `check` sets the spine with `set_mode`, and a limb without an IK target resolves to FK (Spine_ik 0). It never tests the stored state of map T. On T it reports 5 problems, none about the stored state (`out/check_v4_1_T/check_map.json`).
6. **IK targets left beyond reach by a body turn or tilt (v3 and 4.1, both maps):** after TORSO-Spine Z 40 + X 12 the left foot target is 81.3 mm beyond reach; a hips drag then moves the pinned foot 81.29 mm, a chest drag 28.72 mm, a foot drag misses 24.18 mm. In every such case the pinned move equals the start gap, and the rig alone (body lowered 0.05 H, no puppet) moves the foot the same 81.3 mm (`gap_LIKOR.json`). Same cause as the tester's 87.99 mm; it is the rig, not the write. It is common: 13 of my 22 starts have at least one IK target more than 1 mm beyond reach (IK hands and feet stay put while the body or spine is posed).
7. **Leg control location moved (4.1):** FK-Knee.R 40 mm up: hips drag moves the pinned foot 16.2 mm, chest drag 4.1 mm; FK-Foot.L 30 mm forward on LIKOR: hips 12.55 mm, chest 9.17 mm, foot drag miss 3.31 mm (`loc2_v4_1_*`). Cause not isolated; consistent with the puppet keeping rest segment lengths (`live_lengths` off).
8. **Foot bone roll:** in every hips drag the pinned `DEF-Foot` turns 2.3 to 4.4 deg about its own axis while its head and tail stay within 0.01 mm, v3 and 4.1 alike. Not analysed.

## 5. LIKOR: reachable, and its four check problems

Reachable by a user, with limits. The guide documents `read` and names "CloudRig DEF bones" as a case for it; CloudRig's ORG-like bones carry no prefix (`UpperArm.L`, `Thigh.L`, `Toes.L`), so a user has to know which bones the deform bones follow. The joint part of LIKOR is ordinary use of `read`. The spine part is not: putting `CHST-Spine` as the spine limb's IK target on spine2 and writing spine2 with `FK-Spine` comes from the earlier review's search, not from the guide. A user starting from the guide is more likely to write map T, and the check would not warn them (failure 5).

My run of the 4.1 check on LIKOR gives the same 4 problems (`out/check_v4_1_LIKOR/check_map.json`):

- toe_L hinge axis 2.3 deg off: **real.** Own probe without kit code (`scripts/toe_probe.py`, `out/toe_probe.json`): turning `FK-Toes.L` about its X axis turns both `Toes.L` and `DEF-Toes.L` about an axis 2.30 deg from the map's toe_L axis. toe_R, whose axis the map gives explicitly, is 0.00 to 0.01 deg off. toe_L still uses `bone_x`; it was never corrected because the check, reading the deform bone, picks the roll axis that turns `DEF-Toes.L` by 0.0 deg and reports 0.0 (the earlier review's defect K4, still in the 4.1 check: on map T it still reports "toe_L Y 0.0"). The ORG read does not "find" a new error; it stops the check from hiding one. Effect on a toe bend: about 1.6 mm at the toe tip for a 30 deg bend (estimate, not measured).
- hips and spine2 single-control rows, 37.4 mm: **real as a rig fact, harmless in drags.** HipsLower-Spine and FK-Spine each turn more than one spine joint (the earlier review measured the fractions). The check turns one puppet joint alone, which no single control can do. Drags are fine: hips drag miss 1.33 mm, chest drag 9.1 mm (the solver's own miss is 9.1 mm) on every map and version. The check's message "wrong control, gain or axis" is the wrong advice here.
- FK fit reach 6.3 mm: the Stretch-To spine geometry (not re-measured; the earlier review found 0.00 mm with joints on the control pivots).

## 6. The "not fixed" attributions, and every case where 4.1 is worse than v3

| "not fixed" item | attribution holds? | evidence |
|---|---|---|
| IK foot beyond reach (87.99 mm) | yes | pinned move = start gap in every case (81.29 / 81.3, 60.13 / 60.1, 5.16 / 5.2); the rig alone does the same; v3 = 4.1 |
| puppet joint limits (372.74 mm) | yes | FK-Knee.R 200 deg, hips drag: clamped read 372.74 mm (v3 and 4.1); unclamped read 0.00 mm, but then the hips do not move (miss 89.40 mm = the whole drag). FK-Shoulder.R ±200 deg hand drag: 194.56 / 116.50 mm clamped, 107.28 unclamped (nothing moves). `clamp_*` |
| spine fit 6.3 mm | not re-measured with FK limbs; with IK limbs 13.6 mm on T and LIKOR alike, v3 = 4.1 on LIKOR | `fit_*` |
| drift, FK foot hold | not checked | |
| stored-IK-spine gain case "cause not isolated" | now isolated (section 2) | |

4.1 worse than v3 by more than 0.5 mm, my runs (miss or pinned move; `out/cmp_reg.json` lists all):

- Map T, 33 of 176 drag rows: every IK-spine start (rest, CHST-Spine posed, HIP-Spine posed with the body lowered, IK-Chest moved, HipsLower-Spine posed, both sets posed, IK targets and pole moved, mixed limbs), hand and left hand, 0.06 H and 1 or 2 mm. v3 0.00 to 66.73 mm, 4.1 0.99 to 860.87 mm. Three small ones outside the IK state: `both_fk` left hand 1.58 → 2.14, `loc_fk` chest 8.53 → 9.18, `turn40_tilt12_ik` 1 mm hand 0.00 → 5.07.
- Map T, keyed tests: 30 rows (anim, switch, k180), misses 3.07 → 52.15 up to 28.36 → 1031.46 mm, and frames outside the neighbouring keys 0.00 → 43.19 / 3.34 → 19.54 / 0.00 → 240.57 mm.
- Map T with gain 1.5: hand from rest 7.9 → 28.8 mm.
- Map LIKOR: one row, Bezier only: frames outside the neighbouring keys 0.00 → 1.46 mm (anim, frame 11).
- Map LIKO: none.
- The tester's own list (section 7 of their report: six kit pinned rows on T, four on LIKOR blamed on ORG reads plus puppet limits, keep frame 16 40.4 → 44.5 mm, rig drift hand 50.0 → 62.4 mm) was not re-run. I reproduced one of them: FK-Shoulder.R -200 deg, hand drag on T 109.31 → 116.50 mm (both are a failed drag of 107 mm).

## 7. Verdict per claim

| claim | verdict |
|---|---|
| frozen hashes, patched copy differs only where stated | holds |
| gain defect fixed in the FK spine state (map T) | holds |
| body control rotation kept | holds with limits: hand drags right when IK targets stay in reach; after a turn many IK targets are out of reach (miss 45.6 mm, pinned foot 81.3 mm), the rig's limit, same in v3 |
| moved FK control locations kept | holds with limits: hand and arm cases 0.00–6.12 mm; a moved knee or foot control still lets a hips or chest drag move the pinned foot 4 to 16 mm |
| keys past 180 deg no longer spin (3 modes) | holds on LIKOR; does not hold on map T in the stored IK spine state (steps to 166.8 deg, misses to 1031 mm) |
| pinned feet on hand drags | holds (0.05 mm worst) |
| `read` removes the twist read error | holds (0.003–0.010 mm) |
| IK foot beyond reach not fixed, rig cause | holds |
| puppet joint limits cause the 372.74 mm | holds |
| spine fit 6.3 mm, drift, FK foot hold not fixed | not checked by me (fit seen as 13.6 mm with IK limbs, equal on T and LIKOR) |
| WORSE: stored IK spine on map T, 7.87 → 85.93 mm | holds, and understated: worst 860.87 mm, up to 1031 mm with keys, 1 mm drags up to 242 mm; the single number depends on the number of moves |
| "cause not isolated" | superseded: cause isolated (section 2) |
| maps LIKO and LIKOR not affected | holds for the regression; small in-between-switch effects (3–5.5 mm, hidden FK-Spine 2× change) exist in v3 and 4.1 alike |

## 8. Wrong or too strong statements, with corrected wording

1. Section 3a: "Cause: not isolated here. It is consistent with the earlier review's finding …" → "Cause: `Rig.write` takes the constraint effect `C` from the last update (line 498). For a control whose basis a Copy Transforms constraint replaces, `C` absorbs the basis written on the previous move, so the gain (line 549) is applied to an ever larger rotation, and since v4 the children are predicted from it (line 550). Taking `C` once at press removes it (7.87 mm for every move count)."
2. Section 3a, section 7.1 "real hand drag from rest 7.87 → 85.93 mm" → "7.87 mm → between 21.7 and 208.5 mm depending on how many moves the drag has (85.93 mm with 20 moves); worst over the stored-state starts 860.87 mm."
3. Section 3a, row "same on LIKOR (for scale) 0.76 / 2.16 / 3.48" under "arms and legs IK, spine FK" → "on LIKOR `set_mode('ik')` puts the spine in its IK state; with the spine in FK, LIKOR gives 4.30 / 13.60 mm at reach 0.25 / 0.5, the same as T (4.33 / 13.63)."
4. Section 5.1, "touch and 2 mm drag after any spine control turn 103 mm -> 0.00 and 6.74 mm" → "… with the spine in its FK state. In the stored IK spine state a 2 mm drag misses by up to 242 mm in 4.1 (v3: 0.00)."
5. Section 5.4 / summary "keys past 180 deg no longer spin in three rotation modes" → "… on maps whose written controls are not overridden (LIKO, LIKOR). On map T in the stored IK spine state the overridden spine controls spin (up to 166.8 deg between frames) and the hand misses by up to 1031 mm."
6. Section 3c: "What the 56 mm is: … I did not isolate it." → "Most likely the key step on controls without a curve: their single new key holds the dragged pose at every frame (75 to 98 mm in my test with two animated controls). With every written control keyed, Bezier neighbours' auto handles add up to 19 mm; with linear keys 0.00 mm."
7. Section 6.3: "Only map LIKO and LIKOR avoid it." → "Any map avoids it that does not write a gain above 1 on `FK-Spine`, `FK-Chest` (or `FK-Hips`) while `Spine_ik` is above 0. LIKO and LIKOR avoid it; gain 1 avoids the growth but still leaves drifting hidden values."
8. Section 7.1 "Maps LIKO and LIKOR have no row worse than 1 mm" → correct as written; add "In the in-between switch states (Spine_ik 0.3 to 0.5) both versions miss by 3.0 to 5.5 mm and write twice the spine change into the half-overridden FK-Spine."
9. Section 2, toe_L: "read from the ORG bone it finds the real 2.29 deg" → "the deform bone is 2.30 deg off as well about the control's X axis; the check reported 0.0 on the deform bone because it picks the roll axis that does not turn the bone (defect K4, still in the 4.1 check). toe_L was never corrected in the map; toe_R was."
10. Section 2 check table, T 4.1 "5 problems … The 'constraint overrides it' line is gone" → add "The check never tests map T with Spine_ik 1, so none of the 5 problems points at the stored-state failure."
11. Section 3b "Body control turned" headline "hand drag after a 90 degree turn 534 -> 0.22 mm" → "… where the IK hand target stays in reach; after larger turns the IK targets are out of reach and the hand misses (45.6 mm after -120 deg), in v3 and 4.1 alike."

## 9. Better or worse than v3 for an animator, per map

- **Map T: worse.** In the file's own stored state (IK spine) every hand drag is unpredictable: tiny drags can throw the hand 15 to 242 mm, normal drags up to 860 mm, and keyed work up to 1031 mm. In v3 the same drags missed by 0 to 20 mm. 4.1 is better only when the animator first switches the spine to FK, and then also after body turns and moved controls. The check gives no warning. An animator who keeps the rig as delivered loses.
- **Map LIKO: better.** Equal on every v3 strength (0 of 176 rows worse), clearly better on body turns (up to 229 → 46 mm), moved controls (35 → 0 mm on pinned feet), keys past 180 deg and keyed animation (91 → 0 mm outside the neighbouring keys with linear keys). LIKO still fails the kit's own check (ORG bones as `bone`).
- **Map LIKOR: better.** Same as LIKO in every drag, plus the read fix for twisted limbs (6.48 → 0.54 mm). Remaining issues are shared with v3: IK targets out of reach, puppet limits, a 2.3 deg toe axis, the shared spine controls, small in-between-switch misses.

## 10. Not tested

- The tester's kit-level runs (touch, pinned over 275 starts, keep, rig drift, memory, magnet, quality, heavy) were not re-run; I used my own starts only.
- Spine fit with FK limbs (6.3 mm), drift, FK foot hold, the tester's LIKOR rows blamed on ORG reads plus puppet limits.
- Patch C on maps other than T and LIKOR, on other rigs, and with keys switching `Spine_ik` mid-drag. Patch B in keyed work.
- Constant interpolation; quaternion or axis-angle controls native to the rig (none exist; I switched FK-UpperArm.R in memory).
- Window and operator runs, undo, auto key, NLA, live lengths, flipped limbs, drags longer than 0.06 H.
- The cause of the pinned foot move after a moved knee or foot control, and of the foot bone roll during hips drags.

## 11. Files (all under `review/`)

- `REVIEW.md` this file.
- `scripts/`: `run.sh` (runner), `rv.py` (harness: tests regress, moves, anim, switch, k180, twist, gap, clamp, hidden, fit), `cmp_reg.py` (tables), `make_patches.py` (patched copies A, B, C), `inspect_spine.py`, `driver_check.py`, `toe_probe.py`.
- `maps/`: T, LIKO, LIKOR (copies), T_g05, T_g1, T_g15 (gain variants for section 2).
- `code_A/`, `code_B/`, `code_C/`: diagnostic copies of 4.1 (only `puppet.py` changed, `out/patch_diffs.txt`).
- `out/`: `reg_<v3|v4|v4_1|A|B|C>_<map>.json`, `cmp_reg.txt`, `cmp_reg.json`, `mv_*_T.json`, `anim_*`, `switch_*`, `k180_*`, `tw_*`, `gap_LIKOR.json`, `clamp_*`, `hid_*`, `fit_*`, `loc2_*`, `check_v4_1_<map>/`, `toe_probe.json`, `inspect_spine.json`, `patch_sha.txt`, `patch_diffs.txt`.
- `logs/`: one log per run.
