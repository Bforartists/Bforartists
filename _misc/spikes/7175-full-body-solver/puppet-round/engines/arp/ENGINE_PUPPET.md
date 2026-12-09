# Puppet mode test v3: Auto-Rig Pro light biped (arp__biped_light)

8 December 2026. Rig file `arp__biped_light.blend` (armature `ARP RIG BIPED Light`, mesh `ARP BIPED Light`, 666 vertices, height 1788 mm), opened read-only, never saved. Headless `-b --factory-startup -t 1`, fresh user resources in this folder, no autoexec. The add-on was not loaded. Kit copied to `code/` (hashes in `FREEZE.txt` checked: all OK, nothing edited). `run_kit.sh` ran 19 steps, all exit 0, no `Traceback` in any log.

Files: map `arp__biped_light.json` (final), `arp__biped_light__first.json` (first draft), `map_corrections.txt`, `results/` (final run), `results_before/` (touch and pinned on the first draft), `logs/`, `mine/` (my helper scripts: map generator, vertex-group dump, the Euler check).

## Table (Rigify values from PUPPET_REPORT_V3.md; ARP numbers from the files named)

| # | Item | Rigify v3 | ARP (this run) |
|---|---|---|---|
| 1 | Map: 26 joints (21 rotating, 5 tips); 21 FK controls + 1 body control (`c_root_master.x`, anchor hips) + 4 IK targets + 4 poles + 2 toe IK controls; 10 controls with no parent or with constraints (`c_arm_fk.l/r` Copy Location, 4 IK ends, 4 poles: Child Of); workarounds: no spine3 (chest role = spine2), upper arm taken from the first twist-split bone, pole `enable` left out (ARP has none), reference bones not mapped; unfilled: pole.enable | 27 joints, 22 FK controls | as stated; `check_map.json` |
| 2 | check: problems first 2, final 0; rest vs deform 0.0013 mm; FK single control worst 0.0022 mm; hinge angles first run elbows 0.0 / 0.03, toes 0.0, knees 5.69 and 5.69 deg; after correction knees 0.13 and 0.10; fixed joints with a control: none | first 4 problems, final 0; knees 5.7 | `check_map_first.json`, `check_map.json` |
| 3 | IK stretch: 4 chains can change length (`leg_ik.l/r` "autostretch", `forearm_ik.l/r`), all at influence 0 as found; the working IK is on the `*_nostr` twins (use_stretch off, cannot change length). Props found: `auto_stretch` = 0.0 and `stretch_length` = 1.0 on the 4 IK controls | map says IK stretch on | `ik_stretch`, `stretch_rig_stretch.json` |
| 4 | Rig-level touch (148 starts x 21 grabs): worst mesh 0.0045 mm, rig 0.0045 mm, control move 0.00017 mm, control turn 0.0 deg. Starts where the old absolute write loses over 1 mm: 90 of 148 (worst loss 636.5 mm) | worst mesh 89.19, rig 89.19, control move 89.19; 95 starts | `touch_rig_touch.json` |
| 5 | Touch by group, worst mesh mm: rest 0.0045, FK turns (55) 0.0039, body moves (6) 0.0002, IK moves (24) 0.0, IK turns (12) 0.0005, pole moves (24) 0.0, IK toe turns (6) 0.0, unwritten controls (12) 0.0013, combined (5) 0.0036, keyed (2) 0.0023 | FK turns 8.83, unwritten 89.19, others 0.00 | same, `groups` |
| 6 | Pinned parts, real drag. Hand: pinned foot moved max 0.043 mm within limits (n 72), 0.053 mm beyond (n 76). Hips: 87.99 mm within limits (n 72), 81.08 mm beyond (n 76); pinned orientation change up to 16.1 deg | hand 0.01 / 8.83, hips 0.45 / 30.02 | `pinned_rig_pinned.json` |
| 7 | Target miss of the dragged joint (median / max): hand 0.03 / 14.84 mm; hips 1.33 / 88.85 mm | 0.13 / 11.0, 1.33 / 88.8 | same |
| 8 | Memory: 28 edits. Not seen and not used: object moved, object turned, `c_pos` / `c_traj` moved and turned, other body controls moved (all 0.0 mm). Remembered pose still used after 20 custom-property edits (min to max); worst rig move 420.1 mm (`stretch_length` on an FK foot control), 267.7 to 268.0 mm (two more `stretch_length` edits), 70.1 mm (`fingers_grasp`), 13.9 mm mesh (`arm_twist`); the rest 0.0 mm | follow sliders used, 0.0 | `memory_rig_memory.json` |
| 9 | Keep over keys made with the rig's controls, FK: 22 written, 7 changed; pinned limbs 0.24 / 0.08 / 0.12 mm at frames 11 / 5 / 16 (all joints incl. the dragged arm: 107.3 / 37.8 / 53.0 mm). IK keys: 18 written, 10 changed, pinned limbs 0.24 / 0.08 / 0.12. Puppet keys: 22 / 7, 0.25 / 0.09 / 0.13. Keys only, no drag: 32 / 0, all 0.0 | FK 23 / 11, 0.2 / 3.4 / 3.9 | `keep_rig_keep.json` |
| 10 | Stretch off against an existing IK animation: 0.0 mm joints, 0.0 mm mesh, 0 of 30 frames changed, both animations | 96.8 and 150.3 mm, 30 of 30 | `stretch_rig_stretch.json` |
| 11 | Drift 200 cycles, no magnet, mm (hand / hips / foot / chest): rest 135.3 / 29.8 / 128.6 / 32.8; crouch:0.4 73.9 / 0.45 / 24.8 / 8.1; reach+crouch 440.1 / 0.9 / 32.5 / 8.1 | rest 97.7 / 29.8 / 128.6 / 32.8; crouch 83.5 / 0.4 / 16.1 / 8.1; reach 366.8 / 0.7 / 18.8 / 8.1 | `drift_rig_drift.json` |
| 12 | Magnet: bit for bit 12 of 12; solver alone on the same leg (hand / hips / foot / chest, rest) 1.12 / 25.6 / 27.8 / 30.7 mm; back-target miss magnet 0.00, alone 0.03 / 4.01 / 0.96 / 8.65 (rest). Off-path 3 / 10 / 15 / 20 / 30 mm: drift 0.0 / 0.0 / 0.0 / 47.6 / 93.6 mm (miss 3.00 / 8.81 / 8.68 / 4.84 / 0.07). Tour, cap 24: hand 2.33 mm (rest), 1.83 (crouch), chest 6.52 and 5.37, first return off the start at 27 or 28; unlimited trail 0.00 | rest solver 0.8 / 25.6 / 27.8 / 30.7; off-path 52.3 and 102.8 at 20 and 30 mm; cap 24 hand 2.58 | `magnet_rig_magnet.json` |
| 13 | Drift through the rig, crouch:0.4, 200 cycles: remembered pose hand 73.9 mm, foot 24.8 mm (1 re-read); re-read at every press hand 91.5, foot 52.1 mm (400 re-reads) | 83.5 / 16.1; 94.5 / 60.0 | `rigdrift_rig_rigdrift.json` |
| 14 | FK fit joint max 0.003 mm over 15 drags; angle max 22.4 deg (`uarm_L`, twist only, swing 0.0, `twist` drag size 1.0), 13.3 deg at 0.5, 7.1 at 0.25; skinned mesh puppet vs rig max 22.6 mm (crouch 1.0), p95 5.9 mm; reach 0.5: 2.5 / 0.86 mm | joint 0.00, mesh max 18.12 | `t1_t2_fit_shift_mesh.json` |
| 15 | IK fit as found (the tool's number): joint max 0.56 mm (reach 1.0), chain length ratio min 0.99999. Stretch off: identical 0.56 mm (stretch is already off as found) | 28.29 as found, 0.52 off; ratio not stated | same |
| 16 | Lag during a drag, mesh max: FK 18.3 mm (knee 1.0), IK 6.9 mm (knee 1.0); snap on release max 1.0 mm FK, 0.28 mm IK | 29.46 | same |
| 17 | Round trip: frame 1 vs rest 0.0 mm; FK read-back vs solved 0.0 mm joints (angle up to 2.96 deg, twist); IK found read-back 0.51 mm; IK off 0.51 mm; after reload the same | IK found 28.29; off 0.52 | `t3_roundtrip.json` |
| 18 | Foot hold slip: IK 0.057 mm, FK 19.0 mm, FK plus keys 0.20 mm, after retiming IK 0.060 mm, FK 19.07 mm, FK plus keys 103.2 mm | 0.15 / 18.99 / ... after retime 0.06 / 19.05 | `t4_foot_hold.json` |
| 19 | v2 touch worst skeleton move, default form (press_e): 0.0 mm FK and IK (found and off); legacy form 602.3 mm FK, 602.3 mm IK | 0.00; legacy 508.29 | `touch_fk.json`, `touch_ik.json` |
| 20 | Quality press_e: drag miss max 5.54 mm (knee excluded), 30.0 mm on the knee drag; pin error max 0.106 mm; free joints moved max 1.2e-6 deg; iterations max 15; ms median 5.5, p95 max 17.0 | 5.538 / 0.004 | `quality_q.json` |
| 21 | Writer check on arm_L (follower `c_hand_ik.l`, leader `c_root_master.x`): as built 0.513 mm reach, 0.055 crouch, 0.005 twist; v2 writer on Child Of 0.512 / 0.055 / 0.007; v1 writer on Child Of 913.8 / 842.1 / 841.8 mm; v2 writer on Armature 0.513 / 0.055 / 0.005; v1 on Armature 16.0 / 195.1 / 3.0 | 28.29 / 28.29 / 3275.79 | `r3_writer.json` |
| 22 | Update cost headless, ms median: 666 vertices 1.48, 170k 14.9, 680k 50.9 (timing, other processes ran) | 1.1 / 12.3 / 45.4 | `heavy_update_cost.json` |
| 23 | Euler flips: checked with my own script (not the kit), `mine/euler.py`: 8 puppet drags (crouch, reach, twist, step at sizes 1.0 and 0.5) keyed at frames 1 to 71, FK and IK. 66 and 54 Euler curves; largest step between two keys 91.5 deg (`c_leg_fk.r` Z, knee), IK 72.2 deg (`c_hand_ik.l` Y). No curve over 150 deg. Those steps are real pose changes. | not checked in Rigify | `results/euler_flips_extra.json` |

Before and after the map correction (touch and pinned, the first-draft map against the final map):

| | first map (knee axis `chain_normal`, 5.7 deg off) | final map (explicit knee axis) |
|---|---|---|
| touch worst mesh / rig / control move | 0.0045 / 0.0045 / 0.00017 mm | 0.0045 / 0.0045 / 0.00017 mm |
| touch starts where old write loses over 1 mm | 95 (worst 638.9 mm) | 90 (worst 636.5 mm) |
| pinned hand: pinned moved max / miss max / median | 0.054 / 14.84 / 0.029 mm | 0.053 / 14.84 / 0.029 mm |
| pinned hips: pinned moved max / miss max / median | 87.99 / 88.84 / 1.33 mm | 87.99 / 88.85 / 1.33 mm |

The correction changed nothing that matters in these two tests. Both runs use the same random seeds; the start lists differ by a few entries (148 starts both; the 95 against 90 count comes from the poses at the knee axis). The corrected axis did not make anything worse. I kept it.

## What failed (a result, not tuned)

1. **Hips drag moves a pinned foot by up to 88 mm even within the puppet's limits** (`pinned_rig_pinned.json`, rows with `role` hips). 26 of 148 hips starts have a pinned foot move over 1 mm or a miss over 5 mm. Worst starts: IK foot target moved down 0.5 (88.0 mm; the same start for the right foot), IK foot moved forward or back (8.5 / 13.8 mm), sideways (11.1 mm), IK foot target turned about Y (miss 88.8 mm), combined IK starts (7.1 mm, miss 83.5 mm). Same cause pattern on both legs. My reading, not proven: in the "foot down" start the target is already beyond the leg's reach (stretch is off as found, so the leg stays at full length). The relative write keeps the part of the target the puppet could not hold (about 88 mm). When the hips go down the leg bends, the stored offset becomes reachable, and the foot drops with it. The hand drag does not show it (0.05 mm).
2. **Remembered pose is still used after a custom-property edit.** 20 of 20 property edits (min to max) on written controls kept the remembered pose. Most are harmless (0.0 mm). `stretch_length` on an FK foot or hand control (a slider that scales the segments) moves the rig up to 420 mm on the next touch. `fingers_grasp` 70 mm. These properties are not in the map and not in the state key.
3. **Knee drag misses its target by 18.6 to 34.6 mm** in the FK and IK fit rows (`knee` 0.25 to 1.0; the Rigify reference run reports 30.0 mm at 0.5). The IK as-found and the FK rows agree, so the cause is the puppet (limit on the knee drag), not the rig.
4. **FK foot hold slips 19 mm** (same as Rigify 18.99): an FK leg cannot hold a foot while the hips move; IK holds it to 0.06 mm. After retiming the keys made by the tool, the foot slips 103 mm.
5. **Drift without the magnet is large for the hand** (135 mm at rest, 440 mm from reach plus crouch). The magnet hides this with a cache: the solver alone is the number to quote. Off-path returns at 20 and 30 mm drift 47.6 and 93.6 mm.

## What did not fail (and why it is not the same as Rigify)

- Touch is 0.0045 mm worst over 148 starts. On Rigify the body controls the map did not list gave 22 to 89 mm and the spine clamp gave 8.83 mm. Here the body control (`c_root_master.x`) is mapped, every spine joint has its own control with gain 1, and a spine start turned 30 deg on a control (the c_root.x X start has `limit_clamp_deg` 4.2 on spine1) still reads back as 0.0. The unwritten controls found by probing (`c_stretch_leg`, `c_thigh_ik` and so on) change nothing of the deform pose on touch.
- Stretch off changes nothing because ARP's working IK is already the no-stretch twin and `auto_stretch` is 0. If a user turned `auto_stretch` on, the as-found and the off numbers would differ. That case is not tested.

## What could not be mapped and why

Nothing stopped the map. Items on the "cannot express" list that touch this rig:

- **Double thigh control:** `c_thigh_b.l/r` (deform-flagged, unweighted) is a second FK control of the thigh next to `c_thigh_fk`. Only `c_thigh_fk` is listed. The map cannot name two controls for one joint. A user turn of `c_thigh_b` is not seen by the map; I did not test turning it (not checked).
- **Extra twist controls:** `c_arm_twist_offset` (and the twist bones) are not written. The upper-arm joint uses `c_arm_twist_offset.l` as its deform bone because it is the only deform bone whose head is at the shoulder end of the upper arm (the other half, `arm_stretch`, starts mid-arm). The kit reports the upper arm turning with a twist-only error of 1.5 to 22.4 deg in the FK fit rows (`angles`: twist, swing 0.0). That is the cost of that choice.
- **Hips and spine1 share a position:** `root.x` and `spine_01.x` both have their head at z 1.09 m. The map has a zero-length segment between the joints `hips` and `spine1`. The kit ran without error; I could not tell whether it matters for solving (not checked separately).
- **Controls that are not listed:** `c_traj`, `c_pos` (parent of everything including the IK targets), `c_root_bend.x`, foot roll (`c_foot_roll.l/r`), finger controls, jaw, `c_thigh_ik`, `c_arm_ik` (pole angle), `c_stretch_*`, and the custom properties `stretch_length`, `auto_stretch`, `fix_roll`, `pole_parent`, `head_free`, `fingers_grasp`, `arm_twist`.
- **No spine3:** ARP has two spine deform bones, so the chest role is `spine2` and the spine share group has two joints. This is real in the rig, not a missing field.
- **Pole enable:** ARP poles are always on. No `enable` field exists to fill (`check` notes it as optional).

## Every map correction (`map_corrections.txt`)

| # | Change | Number that caused it |
|---|---|---|
| 1 | `shin_L` hinge axis `chain_normal` to explicit `[0.99508, 0.09903, 0.00189]` (applied by `map_fix.py`) | check: 5.69 deg from the axis `c_leg_fk.l` turns the joint about |
| 2 | `shin_R` hinge axis `chain_normal` to explicit `[0.99508, -0.09904, -0.00189]` | check: 5.69 deg from `c_leg_fk.r` |

After: 0.13 and 0.10 deg, 0 problems. The same 5.7 deg as on Rigify. No hand was marked `fixed` (hands are ball from the start).

## How long the map took and what a description should have supplied

About 15 to 20 minutes from reading `rig_inspect.txt` to the first `check` (first draft written by a small generator script, `mine/mkmap.py`), about 1 minute for the correction, one more `check` run. Information I had to get by reading bones and the earlier reviews that a rig description should state:

1. The deform chain is flat: deform bones are parented to control bones or to `c_traj`, so the puppet parent could not be read from the bone tree. A description should give the anatomical parent of each joint.
2. Which deform bone is the joint when a segment is split (upper arm: `c_arm_twist_offset` or `arm_stretch`; thigh: `thigh_twist` or `thigh_stretch`; forearm; shin) and which carry weight. I took the vertex groups of the mesh to list them.
3. Which control really turns each joint (the reviewed REVIEW.md gave it; `check` then confirmed all 21 at 0.002 mm).
4. The body control: `c_root_master.x` (torso, leaves IK targets) against `c_traj` and `c_pos` (everything). The measurer had picked `c_traj`; I used the reviewed answer.
5. The IK/FK switch lives on the IK control (`ik_fk_switch`, 0 = IK, 1 = FK), not on a limb parent bone, and the poles have no enable switch.
6. Which IK is the real one: the working IK is on the `*_nostr` twin; the visible "autostretch" IK constraints sit at influence 0. The chain scan alone says "can change length: true" for 4 chains that have no effect as found.
7. The reference bones inside the rig (65 bones, `Reference` collection) are not controls and not deform bones; I did not map them.
8. Custom properties that change the pose (`stretch_length`, `arm_twist`, `fingers_grasp`): these showed up only in the memory test.

## What an animator would notice on this rig

- Touching a pose with the tool changes nothing (0.0045 mm), also after FK, IK, pole and combined poses made with the rig's controls. This is clearly better than the Rigify reference.
- Dragging the hips with feet pinned can move a foot by up to 88 mm when an IK foot target sits beyond the leg's reach or has been turned about its long axis. The same for 7 to 14 mm after a small foot move. A hand drag holds the feet to 0.05 mm.
- Dragging a knee misses the cursor by 19 to 35 mm.
- Changing the stretch sliders (`stretch_length`) between two drags makes the next drag start from a wrong pose (up to 420 mm). Other property edits do nothing visible.
- The upper arm shows a twist error of up to 22 deg after a big shoulder drag in the puppet's read-back, because the puppet joint sits on the twist helper bone.
- FK legs slip 19 mm on a foot hold; IK legs hold within 0.06 mm.
- The tool never switches the rig's IK stretch, and as found it is off. No IK animation changed when I switched it off (0 of 30 frames).

## Engine facts the code had to read from the bones

- Local Location is on for every bone listed. Rotation modes: the FK body controls (`c_root.x`, spine, neck, head, FK limbs) are Euler XYZ; `c_thigh_ik` and `c_arm_ik` are ZXY; deform bones and helpers are mostly quaternion. No Euler flips over 150 deg in the keys of my check.
- Controls with no parent or with constraints: `c_arm_fk.l/r` (parent `spine_02.x`, Copy Location from `c_shoulder`), the IK hands and feet (no parent, Child Of `c_traj`), the poles (no parent, two Child Of: `c_root_master.x` or `c_foot_ik`, and `c_traj`). The writer handled them without a map field: the writer check gives 0.005 to 0.51 mm.
- Shared controls: none. Controls with a gain other than 1: none. Locked channels: forearm, shin and similar hinge FK controls have X and Y locked (`check` reports a locked control axis for the elbow and knee).
- Scale on controls: not written; `c_foot_fk_scale_fix` copies scale from `c_traj`.
- IK stretch: see row 3; ARP keeps a stretch-off twin chain that does the real IK, plus the `auto_stretch` property.
- Reference bones are kept in the armature and were not used.

## Not checked

- Turning `c_thigh_b` (the second thigh control), the twist controls and `c_root_bend.x` by hand against the tool.
- `auto_stretch` set to 1 against the tool's IK numbers.
- The zero-length hips to spine1 segment as a cause of any number above.
- The cause of the 88 mm pinned foot move (my reading above is not tested).
- Windowed runs, NLA, interpolation other than Bezier, GPU time, other bodies of ARP (heavy biped, dog), the add-on's own snap tools.
- Euler flips in keys made by the rig's own controls (my check keyed puppet solved poses, not user keys).
