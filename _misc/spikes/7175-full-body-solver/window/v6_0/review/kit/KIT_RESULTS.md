# Kit v6.1 measured (independent, headless, deterministic)

Kit: `v6_0_window\code` (read only). Everything below is measured in this folder with copies of the v6 review harness (`scripts\`). Raw json: `out\`. Logs: `out\logs\`.
Machine runs: headless `bforartists.exe -b --factory-startup -t 1` on copies of the rig .blend in `tmp\` (deleted after each run), never more than 4 at once, no add-ons, no GPU.

## Answers in short
- v6.1 is bit-identical to v6+patch on the T01-T17 battery (budgeted and unbudgeted): same json for all 84 drags per rig, and the raw frame arrays (2268 arrays per rig) and the capture arrays (173) are equal. My re-runs of v5.3 and of the patch reproduce the earlier review's json (same drags, same numbers) and the builder's `bud_final` numbers, so the harness is deterministic.
- The T01-T17 battery never drags the chest joint with the hips pinned: CHEST_HOLD_W = 0.001 ... 300 gives exactly the same battery numbers as 0 on Rigify and CloudRig. So the battery cannot show "extra pops" from this setting. I measured it on chest-pull paths instead (below).
- CHEST_HOLD_W: the env switch works (it is read once at import, only with `PUPPET_TUNING=1`; it shows in the json `env`). The goal "head moves with the chest" and "no counter bend" cannot both be met: the head follows the chest only as far as the chest keeps its orientation, and that is the counter bend. Recommendation: **0.01**. Head travel falls from 2.9-3.8x to 1.4-1.6x the chest travel, the largest sample falls from 13.8-18.4 mm to 6.8-7.9 mm (smoother, no new pop), the cost is a chest-joint counter bend (the S curve, now partial) of 20.8 deg on Rigify and Mixamo (lower joints bend 27 deg in total), 18.2 deg on plain (lower 23.8), 15.9 deg on CloudRig (lower 20.6), i.e. about 77% of the lower bend. Milder: 0.003 (head 1.9-2.4x, counter bend half). Do not use 0.1-1: Rigify and Mixamo get a bump (largest sample 7.5-14 mm, vs 5.9 at 0.03).
- Straight sideways chest-skin pull, hips pinned (a): twist 50 deg at 150 mm, lean 3.6-4.0 deg on the control rigs (plain 7.7), largest sample 31.5 mm, but the point stays 61-62 mm behind the mouse on the control rigs (plain 3.3 mm).
- Hips dragged 100 mm forward, chest pinned (b): hips move 87.7 mm, pin slip 0.18 mm, largest sample 4.6 mm, on all four rigs.
- The flip (d) is not a hair-thin case. It exists around straight back (and is absent at exactly 0 deg on Rigify). With hips pinned a jump over 100 mm occurs at every angle I tried from -30 to +30 deg, in 15-19 of 24 drags per angle (5 of 24 at exactly 0), and up to +-60 deg on some (Rigify/CloudRig, press 60 mm off the axis, pull 100-150 mm); no flips at +-90. Largest jump 944 mm (Mixamo, hips pinned, 0 deg), 1494 mm (plain, nothing pinned). It happens when the mouse passes within about 7-67 mm (median 31 mm) of the spine axis seen from above (horizontal), also before the axis is reached (51% of flips happen before the mouse is behind it).
- It is a real discontinuity of the solution, not a step-size problem: re-feeding the same mouse step as 10 sub-steps of 0.5 mm still has a single 0.5 mm sub-step moving the body a median 292 mm (max 974 mm). So re-solving in smaller steps does not help.
- Guard prototype in `scripts\flip.py` (wrapper around `DragSession.move`): on a sample whose largest joint move exceeds max(60 mm, 12 x mouse step), either "hold" (restore the previous solver state, show the previous pose) or "rate" (blend previous shown pose toward the new one so the largest joint moves 40 mm per sample). Both remove every jump over 100 mm (270 of 270 flip drags; largest shown jump 60 mm). "hold" freezes the body about 57% of the samples of a flip drag and the point ends a median 75 mm from the mouse (unguarded 16 mm); "rate" turns the pop into a fast spin over about 18 samples and ends 46 mm from the mouse (median), no worse than 83 mm at p90. The guard also fires on 88 of 258 drags that had no flip (unguarded largest sample 60-95 mm there, i.e. partial flips); on the other non-flip drags it changes nothing (end miss identical). Recommended: "rate".

## 1. Battery, mode `bud` (T01-T17, 84 drags per rig, simulated clock, deterministic)
Commands: `bash scripts/battery.sh bud_v61 v61 bud plain rigify mixamo cloudrig` (and `bud_patch patch`, `bud_v53 v53`). Table by `python scripts/tab.py`. Raw: `out\bud_v61`, `out\bud_patch`, `out\bud_v53`. Pops are the harness rule (in reach = dragged point within 10 mm of the mouse).

| rig | kit | in-reach pops (all) | worst in-reach mm | worst overall mm | pin slip max mm | miss median / max mm | unfollowed | GN iterations |
|---|---|---|---|---|---|---|---|---|
| plain | v5.3 | 94 (105) | 288 | 288 | 2.63 | 2.5 / 93 | 0 | 31975 |
| plain | v6+patch | 96 (105) | 288 | 288 | 2.63 | 2.5 / 93 | 0 | 32362 |
| plain | v6.1 | 96 (105) | 288 | 288 | 2.63 | 2.5 / 93 | 0 | 32362 |
| rigify | v5.3 | 57 (83) | 61 | 61 | 3.28 | 5.0 / 191 | 6 | 35066 |
| rigify | v6+patch | 70 (94) | 70 | 70 | 3.07 | 4.1 / 191 | 0 | 34534 |
| rigify | v6.1 | 70 (94) | 70 | 70 | 3.07 | 4.1 / 191 | 0 | 34534 |
| rigify | (earlier v5.3) | 57 (83) | 61 | 61 | 3.28 | 5.0 / 191 | 6 | 35066 |
| rigify | (earlier patch pS) | 70 (94) | 70 | 70 | 3.07 | 4.1 / 191 | 0 | 34534 |
| rigify | (builder v6.1) | 70 (94) | 70 | 70 | 3.07 | 4.1 / 191 | 0 | 34534 |
| mixamo | v5.3 | 59 (79) | 70 | 70 | 1.91 | 3.1 / 191 | 0 | 32113 |
| mixamo | v6+patch | 62 (83) | 78 | 78 | 1.91 | 3.1 / 191 | 0 | 31174 |
| mixamo | v6.1 | 62 (83) | 78 | 78 | 1.91 | 3.1 / 191 | 0 | 31174 |
| cloudrig | v5.3 | 53 (82) | 62 | 62 | 4.71 | 4.9 / 206 | 17 | 36636 |
| cloudrig | v6+patch | 53 (84) | 74 | 74 | 4.83 | 4.2 / 206 | 15 | 36057 |
| cloudrig | v6.1 | 53 (84) | 74 | 74 | 4.83 | 4.2 / 206 | 15 | 36057 |

Reference (earlier results, same numbers to the last digit for every column and rig, identical task json): earlier review `bud_v53` = my v5.3, earlier `bud_pS` (the final patch label) = my v6+patch = builder's `v6_1\results\bud_final`. `out\table_bud.md` has these rows too.
Worst pop overall equals worst in-reach pop on all four rigs.

Determinism check (`tab.py`, last lines of `out\table_bud.md`): per rig, v6.1 tasks json == patch tasks json (wall-clock `seconds` field excluded): True on all four; my v5.3 == earlier v5.3: True; my patch == earlier pS: True; raw/caps npz v6.1 vs patch equal.

### Mode `full` (unbudgeted), Rigify only
Commands: `bash scripts/battery.sh full_v61 v61 full rigify`, `full_patch patch full rigify`. Raw: `out\full_v61`, `out\full_patch`.
| kit | in-reach pops (all) | worst in-reach mm | slip mm | miss med / max mm | unfollowed | GN iterations |
|---|---|---|---|---|---|---|
| v6.1 | 59 (80) | 76.4 | 3.02 | 4.06 / 191 | 0 | 32022 |
| v6+patch | 59 (80) | 76.4 | 3.02 | 4.06 / 191 | 0 | 32022 |
| earlier review `full_pS` | 59 (80) | 76.4 | 3.02 | 4.06 / 191 | 0 | 32022 |
| earlier review `full_v53` | 55 (80) | 90.1 | 3.21 | 5.04 / 191 | 6 | 32548 |
Bit-identical v6.1 vs patch, and equal to the earlier full_pS json.

## 2. Feel cases on v6.1
Script `scripts\feel.py` (prelude copied from `trunk_rv.py`: press on the rest pose, mouse in 5 mm samples through `DragSession.move`, then release; numbers on the solver pose). Run: `bash scripts/feelall.sh <label> FA,FB,FC` (4 rigs, 2 at a time). Raw: `out\feel\base_<rig>.json`; text `out\feel_base.txt` (`python scripts/sumfeel.py base`).
Twist and lean are of the chest bone against the press pose: twist = turn about the vertical, lean = tilt of the bone's up axis. "short" = distance of the grab point from the mouse at the end (= miss). Head travel = HeadTop displacement.

```
a) chest skin 120 mm in front, pulled sideways, hips pinned (feet pinned in brackets): twist deg / lean deg / grab point short of mouse mm / head travel mm / largest sample mm
| 50 | plain | -22.4 / 1.3 / 0.4 / 10.6 / 32.9 | [feet] -22.3 / 1.1 / 0.2 / 11.0 / 33.2 |
| 50 | rigify | -22.5 / 0.8 / 8.4 / 8.2 / 32.6 | [feet] -21.4 / 0.6 / 0.4 / 10.9 / 31.0 |
| 50 | mixamo | -22.5 / 0.8 / 8.4 / 8.8 / 32.6 | [feet] -21.4 / 0.6 / 0.4 / 10.6 / 31.0 |
| 50 | cloudrig | -22.5 / 0.7 / 8.5 / 7.5 / 32.6 | [feet] -21.2 / 0.6 / 0.4 / 10.9 / 30.7 |
| 100 | plain | -39.2 / 3.7 / 1.5 / 32.2 / 32.9 | [feet] -39.4 / 2.8 / 0.7 / 37.4 / 33.2 |
| 100 | rigify | -39.4 / 2.1 / 30.5 / 28.4 / 32.6 | [feet] -38.1 / 1.0 / 1.4 / 36.9 / 31.0 |
| 100 | mixamo | -39.4 / 2.1 / 30.5 / 30.6 / 32.6 | [feet] -38.1 / 1.0 / 1.4 / 36.5 / 31.0 |
| 100 | cloudrig | -39.3 / 1.8 / 31.1 / 25.9 / 32.6 | [feet] -37.8 / 1.0 / 1.4 / 36.8 / 30.7 |
| 150 | plain | -50.3 / 7.7 / 3.3 / 47.9 / 32.9 | [feet] -50.7 / 4.9 / 1.4 / 65.6 / 33.2 |
| 150 | rigify | -50.3 / 4.0 / 61.3 / 54.2 / 31.5 | [feet] -49.7 / 1.2 / 3.4 / 71.5 / 30.0 |
| 150 | mixamo | -50.3 / 4.0 / 61.3 / 58.7 / 31.5 | [feet] -49.7 / 1.2 / 3.4 / 70.8 / 30.0 |
| 150 | cloudrig | -50.0 / 3.6 / 62.2 / 49.8 / 31.6 | [feet] -49.5 / 1.3 / 3.3 / 71.3 / 29.7 |
b) hips 100 forward, chest pinned: hips travel / pin slip / largest sample (joint) / miss
| plain | 87.7 | 0.18 | 4.6 (mixamorig:RightLeg) | 18.4 |
| rigify | 87.7 | 0.18 | 4.6 (shin_L) | 18.4 |
| mixamo | 87.7 | 0.18 | 4.6 (shin_R) | 18.4 |
| cloudrig | 87.7 | 0.18 | 4.6 (shin_R) | 18.4 |
c) chest joint 100 forward, hips pinned: bend share per spine joint (fwd) / chest travel / head travel / head per 100 mm chest / largest sample / miss / chest lean / head lean
| plain | {'Hips': -0.0, 'Spine': -17.5, 'Spine1': -6.2, 'Spine2': 0.0, 'Neck': 0.0, 'Head': 0.0} | 90.2 | 311.0 | 344.8 | 17.2 | 22.3 | 23.8 | 23.8 |
| rigify | {'Hips': -0.0, 'Spine': -13.5, 'Spine1': -13.5, 'Spine2': 0.0, 'Neck': 0.0, 'Head': 0.0} | 89.1 | 309.0 | 346.8 | 16.7 | 23.9 | 27.1 | 27.1 |
| mixamo | {'Hips': -0.0, 'Spine': -13.5, 'Spine1': -13.5, 'Spine2': 0.0, 'Neck': 0.0, 'Head': 0.0} | 89.1 | 339.9 | 381.5 | 18.4 | 23.9 | 27.1 | 27.1 |
| cloudrig | {'Hips': -0.0, 'Spine': -20.6, 'Spine1': 0.0, 'Spine2': 0.0, 'Neck': 0.0, 'Head': 0.0} | 89.7 | 258.3 | 288.0 | 13.8 | 22.0 | 20.6 | 20.6 |

```
Notes: the sign of twist is the direction (negative = turned toward the pull side in this rig frame). With feet pinned instead of hips the twist is the same, the point reaches the mouse (0.2-3.4 mm short) and the head moves 11 / 37 / 71 mm. On plain the point also reaches the mouse with hips pinned (3.3 mm).
(c) bend per spine joint is the forward bend share of Spine / Spine1 / Spine2 (minus its parent), negative = lower spine bends forward. In v6.1 default the chest joint bends 0 (no counter bend), the lower two bend alike (13.5 + 13.5 on Rigify and Mixamo, 17.5 + 6.2 plain, 20.6 + 0 CloudRig).

### (c) CHEST_HOLD_W sweep
How it is read: `solver\solve_puppet.py:72` `CHEST_HOLD_W = _tune("PUPPET_CHEST_HOLD_W", 0.0, float)`; `_tune` returns the environment value only if `PUPPET_TUNING=1` and the module reads it once at import. Used at `:476` (`w_h = CHEST_HOLD_W if (chest_free and CHEST_HOLD_W >= 0) else self.hold_w`). The sweep results differ per w (json `env` field shows the value), so the switch takes effect. Runs: `PUPPET_TUNING=1 PUPPET_CHEST_HOLD_W=<w> bash scripts/feelall.sh hw<w> FC` (and `fd<w>` with FD cases). Raw: `out\feel\hw*`, `out\feel\fd*`.

Chest joint pulled 100 mm forward, hips pinned. Head travel per chest travel (x), bend of the three spine joints (deg, Spine / Spine1 / Spine2; the last is the chest joint), largest single sample (mm), chest tilt (deg).
| w | Rigify head x / bend / largest / tilt | Mixamo | CloudRig | plain |
|---|---|---|---|---|
| 0 (default) | 3.47 / -13.5 -13.5 0.0 / 16.7 / 27.1 | 3.81 / -13.5 -13.5 0.0 / 18.4 / 27.1 | 2.88 / -20.6 0 0 / 13.8 / 20.6 | 3.45 / -17.5 -6.2 0.0 / 17.2 / 23.8 |
| 0.001 | 2.86 / -13.5 -13.5 +6.7 / 13.7 / 20.3 | 3.12 / ... +6.7 / 15.0 / 20.3 | 2.41 / -20.6 0 +5.1 / 11.5 / 15.5 | 2.84 / -17.6 -6.2 +5.9 / 14.1 / 17.8 |
| 0.003 | 2.24 / -13.5 -13.5 +13.5 / 10.7 / 13.5 | 2.42 / ... +13.5 / 11.6 / 13.5 | 1.94 / -20.6 0 +10.3 / 9.3 / 10.3 | 2.23 / -17.6 -6.1 +11.8 / 11.0 / 11.8 |
| 0.01 | 1.57 / -13.5 -13.5 +20.8 / 7.5 / 6.2 | 1.65 / ... +20.8 / 7.9 / 6.2 | 1.43 / -20.6 0 +15.9 / 6.8 / 4.8 | 1.56 / -17.6 -6.0 +18.2 / 7.7 / 5.5 |
| 0.03 | 1.22 / -13.5 -13.5 +24.5 / 5.9 / 2.5 | 1.26 / ... +24.5 / 6.0 / 2.5 | 1.17 / -20.6 0 +18.7 / 5.6 / 1.9 | 1.22 / -17.6 -6.0 +21.5 / 5.9 / 2.1 |
| 0.3 | 1.11 / -13.4 -13.4 +25.5 / 11.0 / 1.2 | 1.13 / ... / 12.2 / 1.2 | 1.02 / -20.6 0 +20.4 / 4.9 / 0.2 | 1.02 / -17.6 -6.0 +23.4 / 4.9 / 0.2 |
| 300 (V6 hold) | 1.00 / -12.3 -12.3 +24.6 / 4.8 / 0.0 | 1.00 / same / 4.8 / 0.0 | 1.00 / -20.6 0 +20.6 / 4.8 / 0.0 | 1.00 / -17.6 -6.0 +23.6 / 4.8 / 0.0 |
(0.1 and 1, `out\feel\hw0.1_*`, `hw1_*`: Rigify head 1.17 / 1.07x with largest 12.7 / 7.6 mm; Mixamo 1.20 / 1.08x, 14.0 / 8.3 mm.) The chest travel is 89-90 mm at w up to 0.03 and 81 mm at 300 (Rigify, Mixamo). Grab-point miss unchanged (22-24 mm; 26.5 at 300).
Same w, other chest pulls (Rigify; head x / largest sample): side 100 hips pinned: w 0 3.47 / 21.0, 0.003 2.24 / 11.5, 0.01 1.57 / 7.5, 0.03 1.22 / 5.9, 0.3 1.12 / 15.4, 300 1.00 / 4.8. Back 100 hips pinned: 3.47 / 16.7, 2.24 / 10.8, 1.57 / 7.6, 1.22 / 5.9, 1.21 / 11.6, 1.00 / 4.8. With the feet pinned (chest forward 100, forward-down 150) w changes nothing: head 1.00x, bend +/-7.3 -3.2 +10.6 on Rigify (an S curve at every w, same as v6), largest 4.9 / 12.8 mm.
Trade-off in one line: counter bend of the chest joint = 0 / 25% / 50% / 77% / 91% / 94% / 100% of the lower bend (w 0 / 0.001 / 0.003 / 0.01 / 0.03 / 0.3 / 300; Rigify, lower bend 27 deg, at 300 24.6 vs 24.6), head x chest travel = 3.5 / 2.9 / 2.2 / 1.6 / 1.2 / 1.1 / 1.0.
T01-T17 battery (`out\budhw_<w>`, Rigify and CloudRig, w 0.001 / 0.003 / 0.01 / 0.03 / 300): all numbers identical to w 0 (70 (94) in-reach pops Rigify, 53 (84) CloudRig; same json). No pops from the setting there, but the battery has no chest-with-hips-pinned drag, so this is no proof for chest pulls: for those the largest-sample numbers above are the measure (down to 0.03, a bump at 0.1-1 on Rigify and Mixamo).

## 3. (d) the flip when pulling the chest skin point straight back
Script `scripts\flip.py`, runner `scripts\flipall.sh`, summary `scripts\flipfinal.py` (full output `out\flip_summary.txt`), raw `out\flip\nog_*`, `wide_*` (45-90 deg, Rigify and CloudRig only), `gd_*` (guards), `sub_*`.
Set-up: press a skin point 60 or 120 mm in front of the spine joint (chest bone), pull in the horizontal plane toward the back, rotated by the angle about the vertical axis, 50 / 100 / 150 mm in 5 mm samples, hips pinned or nothing pinned. 4 rigs x 2 x 3 x 11 angles x 2 = 528 drags, plus 144 drags at 45 / 60 / 90 deg. "Jump" = largest joint move in one 5 mm sample; flip = jump > 100 mm.

```
cases: 672 errors: 0

### pins = hips : drags with a jump > 100 mm / drags, by angle (all 4 rigs; 45-90 only rigify+cloudrig); columns = press point off axis x pull length
| angle | off60 L50 | off60 L100 | off60 L150 | off120 L50 | off120 L100 | off120 L150 | all |
|---|---|---|---|---|---|---|---|
| -90 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| -60 | 0/2 | 1/2 | 1/2 | 0/2 | 0/2 | 0/2 | 2/12 |
| -45 | 0/2 | 1/2 | 2/2 | 0/2 | 0/2 | 1/2 | 4/12 |
| -30 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 3/4 | 18/24 |
| -20 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 3/4 | 18/24 |
| -10 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 19/24 |
| -5 | 3/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 18/24 |
| -2 | 0/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 15/24 |
| +0 | 0/4 | 1/4 | 2/4 | 0/4 | 0/4 | 2/4 | 5/24 |
| +2 | 0/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 15/24 |
| +5 | 3/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 18/24 |
| +10 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 4/4 | 19/24 |
| +20 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 3/4 | 18/24 |
| +30 | 4/4 | 4/4 | 4/4 | 0/4 | 3/4 | 3/4 | 18/24 |
| +45 | 0/2 | 1/2 | 2/2 | 0/2 | 0/2 | 1/2 | 4/12 |
| +60 | 0/2 | 1/2 | 1/2 | 0/2 | 0/2 | 0/2 | 2/12 |
| +90 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |

### pins = none : drags with a jump > 100 mm / drags, by angle (all 4 rigs; 45-90 only rigify+cloudrig); columns = press point off axis x pull length
| angle | off60 L50 | off60 L100 | off60 L150 | off120 L50 | off120 L100 | off120 L150 | all |
|---|---|---|---|---|---|---|---|
| -90 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| -60 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| -45 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| -30 | 1/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 | 3/24 |
| -20 | 1/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 | 3/24 |
| -10 | 1/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 13/24 |
| -5 | 0/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 12/24 |
| -2 | 0/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 12/24 |
| +0 | 0/4 | 0/4 | 3/4 | 0/4 | 0/4 | 0/4 | 3/24 |
| +2 | 0/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 12/24 |
| +5 | 0/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 12/24 |
| +10 | 1/4 | 4/4 | 4/4 | 0/4 | 0/4 | 4/4 | 13/24 |
| +20 | 1/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 | 3/24 |
| +30 | 1/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 | 3/24 |
| +45 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| +60 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |
| +90 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/12 |

### largest jump per rig and pins (mm), and the case
plain     hips largest 709 mm at angle +2, off 60, L 100; drags >100: 32/66; widest angle with a jump>100: 30
plain     none largest 1494 mm at angle +0, off 60, L 150; drags >100: 33/66; widest angle with a jump>100: 30
rigify    hips largest 644 mm at angle +2, off 120, L 100; drags >100: 50/102; widest angle with a jump>100: 45
rigify    none largest 362 mm at angle +2, off 120, L 150; drags >100: 18/102; widest angle with a jump>100: 10
mixamo    hips largest 944 mm at angle +0, off 120, L 150; drags >100: 51/66; widest angle with a jump>100: 30
mixamo    none largest 824 mm at angle +0, off 60, L 150; drags >100: 19/66; widest angle with a jump>100: 10
cloudrig  hips largest 744 mm at angle +0, off 120, L 150; drags >100: 60/102; widest angle with a jump>100: 60
cloudrig  none largest 688 mm at angle +0, off 60, L 150; drags >100: 19/102; widest angle with a jump>100: 10

### exactly straight back (angle 0), jump > 100 cases:
plain [('none', 60.0, 150.0, 1494.1)]
rigify []
mixamo [('hips', 60.0, 100.0, 877.5), ('hips', 60.0, 150.0, 914.4), ('hips', 120.0, 150.0, 944.2), ('none', 60.0, 150.0, 824.0)]
cloudrig [('hips', 60.0, 150.0, 605.1), ('hips', 120.0, 150.0, 744.2), ('none', 60.0, 150.0, 688.4)]

flip at pull fraction (0..1): median 0.74  p10 0.43 p90 1.00
mouse position at the flip, mm from the spine axis (horizontal): median 31, p10 7, p90 67; behind the axis (x<0): 49%

### guards (jump limit rule: sample jump > max(60 mm, 12 x mouse step 5 mm) -> hold / rate-limit to 40 mm)
hold flip cases 270 still >100: 0 | largest shown jump 60 | fired on 88 of 258 non-flip drags (unguarded largest sample there: min 60 max 95) | flip cases end miss median unguarded 16 guarded 75, p90 78 / 126 | samples held/limited 57%
  non-flip drags: end miss unguarded median 1.7 guarded 1.7
rate flip cases 270 still >100: 0 | largest shown jump 60 | fired on 88 of 258 non-flip drags (unguarded largest sample there: min 60 max 95) | flip cases end miss median unguarded 16 guarded 46, p90 78 / 83 | samples held/limited 54%
  non-flip drags: end miss unguarded median 1.7 guarded 1.7

```
Reading: with hips pinned and a pull that passes the axis (press 60 mm off, pull 100-150 mm; or press 120 mm off, pull 150 mm) it flips at almost every angle up to +-30 deg and on some up to +-60; short pulls (50 mm) from 120 mm never reach the axis and never flip. With nothing pinned the width is narrow around straight back (+-10 deg: 12-13 of 24) and it flips less at 20-30 deg (3 of 24). Exactly 0 deg is a flip only on Mixamo and CloudRig (builder's cases 605-944 mm) and plain nothing pinned (1494 mm); on Rigify exactly straight back does not flip but 2 deg off does. So the builder's "744-944 mm at 150 mm hips pinned" is a narrow slice; the sweep shows it is wider than "a few degrees".

### Guard prototype
In `scripts\flip.py`, function `flip_case`, `guard` = `hold` or `rate` (or `sub`: re-feed in 0.5 mm sub-steps, no effect, see above). Rule: after each `sess.move(t)` compute the largest joint move of the new pose against the shown one; if > max(60 mm, 12 x mouse step) it is a flip. Not done in the kit; the window would do the same around `Drag.move` (snapshot `pose`, `_t_prev`, `_last_t`, `_complete`, `_tight`, `_done`, `_cum_goal`, `_cum_it`, `_goal`, `last_target` before the move; `hold` = restore them, `rate` = `puppet.blend_pose(S, shown, new, 40 mm / jump)` and set `sess.pose`).
Sweep without guard vs with (all 4 rigs, 132 drags per rig and guard; end miss = grab point to mouse at the end of the pull):

| rig | guard | flip cases (unguarded >100) | still >100 after guard | guard fired on non-flip cases (false) of | non-flip largest jump mm with guard | flip cases: end miss unguarded median / guarded median mm | flip cases: share of samples frozen/limited | flip cases: end miss worse by >50 mm |
|---|---|---|---|---|---|---|---|---|
| rigify | hold | 66 | 0 | 20 of 66 | 59 | 20 / 76 | 58% | 24 |
| rigify | rate | 66 | 0 | 20 of 66 | 59 | 20 / 44 | 56% | 0 |
| plain | hold | 65 | 0 | 28 of 67 | 60 | 1 / 61 | 59% | 46 |
| plain | rate | 65 | 0 | 28 of 67 | 60 | 1 / 53 | 59% | 34 |
| mixamo | hold | 70 | 0 | 20 of 62 | 59 | 20 / 76 | 56% | 24 |
| mixamo | rate | 70 | 0 | 20 of 62 | 59 | 20 / 44 | 54% | 0 |
| cloudrig | hold | 69 | 0 | 20 of 63 | 60 | 23 / 76 | 56% | 24 |
| cloudrig | rate | 69 | 0 | 20 of 63 | 60 | 23 / 32 | 49% | 0 |


Whole sweep: hold and rate both: jumps over 100 mm 270 -> 0, largest shown jump 60 mm. Flip drags end miss median 16 mm unguarded, 75 mm hold, 46 mm rate (p90 78 / 126 / 83). Non-flip drags where the guard did not fire: end miss unchanged (1.7 mm median). Guard fired on 88 of 258 non-flip drags, all with an unguarded largest sample of 60-95 mm. Hold has the worse behaviour: the old solution branch is lost (fold), so 57% of the samples stay frozen and the point ends far from the mouse. Rate keeps the body moving but fast. `release` jump (tight solve after the last move) was 0 in all cases, so no second pop at mouse-up.
Limits of the prototype: the 5 mm sample is a harness sample; in a window use the real mouse step. A body spinning 90-180 deg in about 18 samples is still a visible event; it is a rotation, not a pop. A real fix is in the solver (the twist branch choice when the grab point crosses the axis).

## What broke / not done
- Nothing crashed. Plain rig drags with nothing pinned give a root jump of up to 1494 mm in the flip sweep (counted in the tables).
- Cases per rig 45 / 60 / 90 deg only on Rigify and CloudRig. ARP and Rig Creator not run (not asked).
- Pops for CHEST_HOLD_W were not measured by the T01-T17 battery (it has no such drag): see above.
- The `scripts\` copies are re-pointed to this folder (`rr.sh` has a `v61` kit shortcut). The rig maps are read from the earlier review folder (read only).
