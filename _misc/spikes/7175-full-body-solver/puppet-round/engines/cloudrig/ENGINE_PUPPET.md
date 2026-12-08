# Puppet mode test v3: CloudRig 2.2.34 light biped

8 December 2026. Rig `cloudrig__biped_light.blend` (armature `CLOUD RIG BIPED Light`, mesh `CLD BIPED Light`, 666 vertices, height 1788 mm, 242 bones, 29 deform). Opened read-only, never saved. Build 5.4.0 Alpha daac4b00d943, headless `-b --factory-startup -t 1`, no autoexec, add-on not loaded. Kit copied to `code/` (all 20 hashes OK against `FREEZE.txt`, also in the shared folder), nothing in it changed. All 17 kit steps exit 0, no Traceback in any log.

Files: map `cloudrig__biped_light.json`; `results/` (check_map_first.json, check_map.json, map_corrections.txt, every kit result file); `results_before/` (touch and pinned on the first map); `logs/`; `probe/` (my own probe scripts, the map generator, three diagnostic map variants).

## Short answer

The limbs map well. The spine does not. Every FK control of arms, legs, neck, head and shoulders, every IK target, pole and toe: zero-length drag changes nothing (0.01 mm). All the damage comes from the spine and hips controls (FK-Spine, FK-Chest, HipsLower-Spine, HIP-Spine, TORSO-Spine, CHST-Spine) and from a puppet spine that cannot be written back to them: a hand drag from the plain rest pose already misses its target by 20.6 mm.

## Table

Rigify values are from `PUPPET_REPORT_V3.md` (v3 code, v3 map). Units mm unless stated. "Mesh" is the evaluated mesh.

| # | Item | Where | Rigify v3 | CloudRig |
|---|------|-------|-----------|----------|
| 1 | Map: joints, controls, parentless or constrained controls, workarounds, unfilled fields | map, check_map.json | 27 joints, 22 fk entries | 26 joints (21 with rotation, 5 tips), 21 fk entries, 30 controls written. Controls with no parent or with constraints: FK-Spine and FK-Chest (Copy Transforms to the IK spine), FK-Toes.L/R (no parent, Armature constraint). Workarounds: 3 (see "What could not be mapped"). Unfilled: pole enable (CloudRig has none), spine IK, spine3 (CloudRig has two spine deform bones) |
| 2 | Check: problems, rest vs deform, FK single control worst, hinge angles, fixed with control | check_map.json | first 4 problems, final 0; hinge angles elbows 0.0, toes 0.0, knees 5.7 before and fixed after | First check: 9 problems. Final: 6 problems (3 spine controls, FK fit reach, FK-Shoulder.R residual, IK fit reach stretch off). Rest vs deform 0.003 mm. FK single control worst: HipsLower-Spine 73.4 (arm joint), FK-Spine 73.4, FK-Chest 69.7; every other control 0.005 or less. Hinge angles, first check: elbows 0.0, knees 5.69 / 5.69, toe_L 0.0 (wrong, see below), toe_R 2.31. Final: elbows 0.0, knees 0.07 / 0.10, toe_L 0.0 (still the check quirk, true value 2.31), toe_R 0.18. Fixed joints with control: none (no fixed joints) |
| 3 | IK chains that can change length, how stretch is switched off, props | ik_stretch | all chains, 4 props | 4 IK chains (2 arms, 2 legs, 2 bones each), none can change length as stored: constraint `use_stretch` is on, chain `ik_stretch` is 0, Properties props `ik_stretch_left_arm/right_arm/left_leg/right_leg` are 0. The real limit is a Limit Distance on IK-M-Hand and IK-M-Foot (L/R) driven by those props. Off steps: IK `use_stretch` false, chain bones 0, the four props 0. Changed nothing (see row 10) |
| 4 | Rig-level touch: worst mesh, rig, control move, control turn; starts where the old write loses over 1 mm | touch_rig_touch.json | 89.19 / 89.19 / 89.19 mm; 95 starts | 144 starts, 21 grabs each. Worst mesh 112.25, rig 100.98, control move 0.007, control turn 44.8 deg. Old absolute write loses over 1 mm on 77 of 144 starts (worst 213.1 rig, 239.8 mesh). 17 of 144 starts move the mesh over 1 mm; all 17 involve a spine or hips control |
| 5 | Touch by group (mesh mm, n) | same, groups | FK turns 8.83, body moves 0.00, IK moves 0.00, IK turns 0.00, unwritten 89.19, combined 0.00, keyed 0.00 | rest 0.01 (2); FK turns 102.99 (55); body moves 0.00 (6); IK target moves 0.01 (24); IK target turns 0.01 (12); pole moves 0.01 (24); IK toe control turns 0.01 (6); unwritten controls 71.59 (8); combined 112.25 (5); keyed 65.15 (2). Every FK turn on arms, legs, neck, head, shoulders: 0.00. Worst FK turns: FK-Spine Z 102.99, HipsLower-Spine Y 58.58, FK-Spine Y 51.64, FK-Spine X 48.74, FK-Chest Z 47.68. Unwritten worst: HIP-Spine turned 71.59 |
| 6 | Pinned parts during a real drag (feet moved; hand and hips drags, 144 starts each) | pinned_rig_pinned.json | hand within 0.01, beyond 8.83; hips within 0.45, beyond 30.02 | Hand drag: pinned feet move at most 0.05 mm (within and beyond limits). Hips drag: pinned foot moves up to 87.99 mm (within limits), 73.32 (beyond). 14 of 144 starts move the pinned foot over 1 mm, mostly starts with an IK foot target moved down (88.0 = the hips drag length) |
| 7 | Target miss of the dragged joint (median, max) | same | hand 0.13 / 0.1, hips 1.33 / 88.8 | Hand: median 18.31, max 108.61; 79 of 144 starts miss by over 5 mm, rest start 20.60. Hips: median 1.33, max 66.30 (1 start over 5 mm: keyed_ik) |
| 8 | Memory: edits that still used the remembered pose; worst rig move | memory_rig_memory.json | follow slider only; worst 213.44 | 2 of 9 edits (HIP-Spine moved, HIP-Spine turned). Worst rig move 198.04 mm (CHST-Spine moved 0.2 m, pose re-read), mesh 203.69. The no-edit touch moves the rig 20.13 mm already. Object moved or turned, root moved or turned: pose dropped, rig moves 11.2 mm afterwards. Follow sliders and parent switches: not tried (`properties_tried` is empty) |
| 9 | Keep over keys made with the rig's controls: written, changed, pinned limbs at frames 11, 5, 16 | keep_rig_keep.json | FK 23 / 11, legs 0.2 / 3.4 / 3.9; IK 19 / 14, legs 0.3 / 0.6 / 0.5 | FK: 22 written, 14 changed, legs 0.99 / 0.38 / 0.44 (all joints 134.1 / 83.9 / 40.4). IK: 18 / 12, legs 0.57 / 0.20 / 0.28 (all joints 106.4 / 44.7 / 41.3). Puppet keys FK: 22 / 10, legs 0.25 / 0.09 / 0.13. Keys only, no drag: 0 changed, 0.00 |
| 10 | Stretch off against an existing IK animation | stretch_rig_stretch.json | 96.8 mm moderate, 150.3 large, 30 of 30 frames | 0.00 mm, 0 of 30 frames, both animations. Stretch is already off as stored, so the off steps change nothing |
| 11 | Drift 200 cycles, no magnet: hand / hips / foot / chest | drift_rig_drift.json | rest 97.7 / 29.8 / 128.6 / 32.8; crouch 83.5 / 0.4 / 16.1 / 8.1; reach+crouch 366.8 / 0.7 / 18.8 / 8.1 | rest 125.8 / 29.8 / 128.6 / 32.8; crouch:0.4 66.4 / 0.35 / 16.1 / 8.1; reach:0.4+crouch:0.3 452.5 / 0.77 / 19.1 / 8.1 |
| 12 | Magnet: bit for bit, solver alone, back target miss, off-path 30 mm, tour cap 24 | magnet_rig_magnet.json | 12 of 12; solver alone rest 0.8 / 25.6 / 27.8 / 30.7; off-path 30 mm: 102.8; cap 24: hand 2.58, chest 6.53 | 12 of 12 bit for bit, drift 0.00. Solver alone rest 1.1 / 25.6 / 27.8 / 30.7, crouch 0.5 / 0.4 / 0.1 / 8.1. Back target miss alone: rest 0.03 / 4.01 / 0.96 / 8.64. Off-path (hand, rest): 3 mm drift 0.0 miss 3.00; 10 mm 0.0 / 8.81; 15 mm 0.0 / 8.68; 20 mm 52.4 / 4.85; 30 mm 102.9 / 0.09 (crouch 52.5 and 103.0). Tour cap 24: hand 3.70 (rest), 2.57 (crouch); chest 6.53, 5.37; first return off the start at 27 or 28; unlimited trail 0.00 |
| 13 | Drift through the rig, remembered and re-read | rigdrift_rig_rigdrift.json | hand 83.5, foot 16.1, 1 re-read; re-read 94.5 / 60.0 | remembered: hand 50.0, foot 91.3 (1 re-read); re-read at every press: hand 1393.0, foot 355.1 (400 re-reads) |
| 14 | FK fit (joint max, angle max, worst joint) and skinned mesh puppet vs rig (max / p95) | t1_t2_fit_shift_mesh.json | joint 0.00; mesh 18.12 | Over 15 FK drags (5 scenarios, 3 sizes): joint max 139.23 (farm_L, reach 1.0), angle max 53.55 deg (uarm_L, twist 1.0; all twist, swing 39.94). Reach 0.25 / 0.5 / 1.0: 56.98 / 100.20 / 139.23. Twist: 20.00 / 38.57 / 111.89. Crouch, step, knee: 0.00 to 0.23. Mesh puppet vs rig max 154.34, p95 139.23 (worst); crouch, step, knee: max 1.25. Unlisted skin weight share 0.0 |
| 15 | IK fit as found (the tool's number), stretch off; chain length ratio min | same | 28.29 / 0.52 | As found: joint max 139.23, mesh max 144.17, reach 100.20 at size 0.5, ratio min 0.937 (twist 1.0). Stretch off: identical to as found. Without reach and twist: crouch, step, knee 0.02 to 1.73 |
| 16 | Lag during a drag (mesh max); snap on release | same | FK lag 29.46 | FK lag max 47.03 (reach 1.0), reach 0.5: 27.89; IK lag max 12.57. Snap on release max 1.38 FK, 0.64 IK |
| 17 | Round trip through keys (FK / IK found / IK off) | t3_roundtrip.json | 0.001 / 28.29 / 0.52 read-back vs solved | Frame 1 vs rest 0.003 in all. Read-back vs solved, reach 100.20 (FK, IK found, IK off), twist 38.57, crouch 0.01 to 0.05, step 0.00 to 0.01, knee 0.15 FK, 1.07 IK. After reload the same |
| 18 | Foot hold slip: IK, FK, FK plus keys, retimed | t4_foot_hold.json | 0.15 / 18.99 / 19.05 / 0.06 | IK found 0.01, IK off 0.01 (retimed 0.01); FK 19.04, FK retimed 19.11; FK plus generated keys 0.05, retimed generated keys 103.24 |
| 19 | v2 touch (worst skeleton move, legacy vs default, FK and IK) | touch_fk.json, touch_ik.json | default 0.00, legacy FK 508.29 | default (press_e and press) 0.00 for FK and IK found and off; legacy 533.92 FK read from rig, 382.59 puppet only; IK 533.92 |
| 20 | Quality: drag miss, pins held, free joints moved, iterations, ms | quality_q.json | 5.538 / 0.004 (knee excluded) | press_e, 13 rows: drag miss max 5.54 without the knee drags (same as Rigify), 30.01 with the knee drag (0.5 of height); pin error max 0.106; free joints moved 0.000002 deg; iterations max 15; ms median 6.2, p95 max 17.2 |
| 21 | Writer with Child Of / Armature | r3_writer.json | 28.29 / 28.29 / 3275.79 | Parented 100.20 (reach), 0.05 (crouch), 38.57 (twist); v2 writer on Child Of identical; v1 writer on Child Of 844.85 / 769.40 / 759.81; v2 writer on Armature identical; v1 writer on Armature 100.2 / 195.64 / 38.57 |
| 22 | Heavy meshes, update cost headless | heavy_update_cost.json | 1.1 / 12.3 / 45.4 ms | 666 / 169,986 / 679,938 vertices: 2.43 / 20.18 / 70.93 ms median. Other test runs were using the machine, so these are slower than Rigify's; not repeated |
| 23 | Euler flips in keys | keep run | | Not checked. All CloudRig controls are Euler XYZ, so flips are possible; I did not read the keyed curves |

## Touch and pinned before and after the map correction

Same code, first map (`results_before/`) against corrected map (`results/`). The correction changed the axis of 3 hinges (knees 5.7 deg, toe_R 2.3 deg).

| number | first map | corrected map |
|---|---|---|
| touch worst mesh / rig mm | 112.25 / 100.98 | 112.25 / 100.98 |
| touch starts where the old write loses over 1 mm | 86 | 77 |
| touch IK groups worst mesh | 0.01 | 0.01 |
| pinned hand: pinned moved max / miss median / miss max | 0.044 / 18.31 / 108.61 | 0.050 / 18.31 / 108.61 |
| pinned hips: pinned moved max / miss max | 87.99 / 88.24 | 87.99 / 66.30 |
| check: FK fit reach (joint max) | 100.2 | 100.2 |

The axis correction changed no touch or pinned damage. Nothing got worse. A side run that also corrects toe_L (see below) gave the same touch, pinned and check numbers.

## What failed

1. **Spine and hips cannot be written back.** Check problems (final): HipsLower-Spine 73.4 mm, FK-Spine 73.4, FK-Chest 69.7 (arm joints end that far from the puppet when the control is turned alone); FK fit reach 100.2 mm; FK-Shoulder.R 61.2 mm "overridden by a constraint" after the reach drag. Rig facts behind it, measured by turning each control 0.2 rad (`probe/p1.txt`):
   - FK-Spine turns DEF-Spine by half (5.7 deg) and DEF-Chest and everything above by the full 11.5 deg. FK-Chest turns DEF-Chest by half and the neck up by full. So spine1 and spine2 have no control of their own: they share two controls with a 0.5 factor, and the second joint also depends on the first control.
   - HipsLower-Spine turns the pelvis and both legs, not the spine. The spine hangs under TORSO-Spine, not under the hips, so a hips rotation in the puppet (which carries the spine) is not what any control does.
   - FK-Spine and FK-Chest have a Copy Transforms (IK) constraint that takes over when `Spine_ik` is 1, and the file is stored with `Spine_ik` = 1.
   - Diagnosis only, not tuning (check on `probe/var_gain1.json` and `var_nospine.json`): spine gains 1.0 give a reach fit of 42.3 mm; spine joints left unwritten give 118.1 mm; the map's gains 2.0 give 100.2 mm. No setting in the map format gets under 1 mm.
2. **Hand drags miss.** From the plain rest pose, a hand drag misses its target by 20.6 mm. Median over 144 starts 18.31 mm. The spine absorbs part of every arm reach, and that part is lost on write.
3. **Pinned feet move on hips drags when an IK foot target is out of reach.** The foot control stays where it is, but the Limit Distance on IK-M-Foot pulls the real foot toward the thigh as the hips move. The foot moves by the full drag length (88.0 mm of 89). The puppet reads the real foot, the rig then moves it.
4. **Remembered pose is used after moving HIP-Spine** (moved and turned). The state key does not cover it. Worst rig change after a body-control edit 198.0 mm.
5. **Re-read drift through the rig is large:** hand 1393 mm after 200 cycles (400 re-reads), foot 355 mm. Remembered: 50 and 91 mm.
6. **Knee drag misses by 30.0 mm** (puppet only; the Rigify report excludes the knee drags from its 5.538 mm, so I did not compare them). Probably not rig related, because the quality step measures the solver on the puppet.

## What could not be mapped, and why

| item | joints or controls | what I did |
|---|---|---|
| Shared control with a factor (format list 5) | spine1 (DEF-Spine) and spine2 (DEF-Chest) share FK-Spine and FK-Chest; DEF-Spine moves 0.5 per FK-Spine, DEF-Chest also depends on FK-Spine | one control per joint with gain 2.0 (the factor inverted). Not exact: spine2 should also subtract spine1's share, and a gain other than 1 forces the old absolute write. Reported as failure 1 |
| Body part with two controls that do not form a chain (format list 5, 1) | hips: HipsLower-Spine turns pelvis and legs only; TORSO-Spine carries everything | hips fk = HipsLower-Spine, `translate` = TORSO-Spine with anchor hips. TORSO-Spine rotation (the only control that turns the whole body) is not written. Listing TORSO-Spine for both fk and translate would be one control for two jobs, so I did not |
| IK spine (format list 2, 6) | `Spine_ik` = 1 is the stored state; its control is CHST-Spine (turns spine and everything above) | not expressible. The spine is mapped in FK. To make the FK controls active the map carries the `Spine_ik` switch (FK value 0) on a limb entry `spine` (spine1, spine2, neck) with no IK part. That entry is a switch holder, not a limb. The rig's stored state is spine IK, so in 'keep' write mode the FK spine controls are written while they are overridden |
| Third spine bone | CloudRig light biped has two spine deform bones (DEF-Spine, DEF-Chest) | map has hips, spine1, spine2, then neck. No spine3 |
| Pole enable | CloudRig poles have no on/off property | `enable` left out (optional). Follow sliders and parent switches are not written (format list 6) |
| Twist deform chain | each segment is two deform bones joined by Stretch To; the first one is mapped, the second follows it in `mesh_follow` | per the guide. The FK-UpperArm and FK-Thigh roll axis turns the limb by only 1.1 deg for 11.5 deg (counter-rotate), so roll is lost on write. No test measures it |

Nothing else was stopped: hands and feet are ball joints, knees and elbows hinges, the toes hinge, 4 IK limbs with pole and toe extra, translate, pins, roles and scenarios all fit the format.

## Map corrections (full log: `results/map_corrections.txt`)

| # | joint | change | number that caused it |
|---|---|---|---|
| 1 | shin_L | hinge axis `chain_normal` to [0.99508, 0.09905, 0.00189] | 5.69 deg between map axis and the axis FK-Knee.L turns it about |
| 2 | shin_R | hinge axis `chain_normal` to [0.99508, -0.09904, -0.00189] | 5.69 deg (FK-Knee.R) |
| 3 | toe_R | hinge axis `bone_x` to [0.99919, 0.0, 0.04012] | 2.31 deg (FK-Toes.R) |

Applied with `code/map_fix.py`. Final check: knees 0.07 and 0.10 deg, toe_R 0.18 deg. No corrections of joint kind were needed (hands and feet were ball joints from the first draft).

**Check quirk, toe_L not corrected.** `check_map` reports 0.0 deg for toe_L because it picked the control's Y axis, which turns the joint by 0.000003 deg, so its axis is arbitrary. The same file lists the X axis at 2.31 deg. I did not correct toe_L, because the check did not ask for it. A side run with toe_L corrected (`probe/r_toeL`) gave the same check problems (6), touch (112.25 mm) and pinned numbers. The kit would report an error of this kind as 0.0 on any rig where a hinge control has an unused axis.

## Other first-draft choices (not corrections)

Written before the first check, from reading the file and two probe scripts (`probe/p1.txt`, `probe/p2.txt`): spine gains 2.0, hips control HipsLower-Spine, `translate` TORSO-Spine anchored on hips, spine switch carried on a limb. I did not change these after the check, so the check results are for the first guess.

## How long the map took, and what a rig description should have said

About 40 minutes of work to a map the check accepted for everything except the spine. The check itself runs in 4 seconds, the full kit in about 11 minutes with 3 processes. Most of the time went into reading the two reviews and probing which control turns which deform bone.

Information I needed and had to find by probing:
- Which deform bone stands for which joint (first segment bone of a twist pair, `DEF-UpperArm_1`, `DEF-Knee_1`) and that the second bone follows it.
- Which control really turns which joint, and by what fraction (spine 0.5 factors). The per-control table in the earlier review gave this.
- Which switch property turns the spine to FK (`Properties` bone, `Spine_ik`), which is not a limb. The format has no place for it.
- That the stored state is spine IK, arms IK and legs IK (all four `ik_*` props and `Spine_ik` are 1), and which bones are hidden roots (ROOT-*, HIP-*, FK-HNG-*).
- Which control moves the whole body (TORSO-Spine) and that HipsLower-Spine turns only the lower body.
- That poles are `POLE-Arm.L` and `POLE-Leg.L` (the bone `P-POLE-*` is their parent), and that there is no pole on/off property.
- That the IK stretch is a Limit Distance driven by `ik_stretch_*` on the `Properties` bone, off as stored.

## What an animator would notice on this rig

| what | number |
|---|---|
| Drag a hand once from rest: the hand lands off the cursor | 20.6 mm (median over varied starts 18.3, worst 108.6) |
| Click a spine or hips control pose and then touch anything with the tool: the body shifts | up to 103 mm mesh from a spine control turned 30 deg |
| Same click on a limb, shoulder, neck, head, IK target, pole or toe: nothing changes | 0.01 mm |
| Drag the hips with an IK foot target set beyond the leg's reach: the foot slides with the hips | up to 88 mm |
| Edit the HIP-Spine control, then drag: the old pose is reused, the body jumps | up to 20 mm; CHST-Spine edits reread, but the rig still shifts up to 198 mm |
| IK stretch: the tool never changes it, and as stored it is off | 0.00 mm against an IK animation |
| Hand drift after 200 out-and-back drags through the rig, re-reading the rig every time | 1393 mm (50 mm if the tool keeps its own pose) |
| IK foot hold while the hips move (retimed too) | 0.01 mm |
| FK foot hold while the hips move | 19.0 mm |
| Keep write mode over FK keys: legs at the drag frame | under 1 mm; other joints 40 to 134 mm because spine controls are rewritten |

## Engine facts the code read from the bones

- Local Location is on for every control used. All used controls have rotation mode Euler XYZ, none quaternion.
- Controls with no parent: FK-Toes.L and FK-Toes.R (Armature constraint "Toe FK/IK" blending FK-Foot and IK-M-Toes). The pole bones P-POLE-Arm/Leg are parentless with Armature constraints, but the pole controls the map writes are their children.
- Constraints on written controls: FK-Spine and FK-Chest (Copy Transforms to IK-STR-Spine and IK-STR-Chest, switched by `Spine_ik`); FK-HNG-* helpers for neck, head, arms, legs use Armature and Copy constraints to the ROOT-* bones (hinge off: follow the body).
- Locked channels: FK-Forearm and FK-Knee have Y and Z rotation locked (hinge on X). Everything else is free.
- No gains or limits on controls; scale is not written.
- The armature object sits at (4.5, 24.0, 0) in the master file; `armature_space` up is still world up, no rotation.
- Deform bones are Stretch To children of STR- bones (hidden). Stretch helpers: Limit Distance on IK-M-Hand.L/R and IK-M-Foot.L/R (root: ROOT-UpperArm, ROOT-Thigh), SCALE-UpperArm, SCALE-Forearm, SCALE-Thigh, SCALE-Knee bones, STR- chain, and a Transformation (counter-rotate) constraint on the twist bones. The stretch `off` steps changed only the four IK constraints' `use_stretch` (the props were already 0). None of the helper bones was changed or moved by the off steps.
- IK chains are 2 bones long (IK-M-Forearm + IK-M-UpperArm, IK-M-Knee + IK-M-Thigh) with a pole each; the target is the IK-M bone under IK-Hand / IK-Foot.

## Not checked

- Euler flips in the keyed curves (row 23).
- IK stretch turned on (`ik_stretch_*` = 1): the kit only switches stretch off, and it is off as stored.
- The spine in its stored IK state (`Spine_ik` = 1) written through CHST-Spine; format cannot express it.
- Follow sliders (`ik_pole_follow_*`, `fk_hinge_*`) and parent switches (`ik_parents_*`): the memory test's `properties_tried` list is empty on this rig, so changes of these were not tried.
- Roll (twist) written to the upper arm and thigh controls: the counter-rotate removes 90 percent of it, no test measures it.
- Other CloudRig subjects, windowed runs, GPU time, NLA, non-Bezier interpolation.
- Timings (rows 16, 20, 22) were taken while other test runs used the machine; not repeated.
