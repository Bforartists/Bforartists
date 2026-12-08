# Puppet mode test v3: Rig Creator light biped (human template)

8 December 2026. File `rigcreator__biped_light.blend`, opened read-only, never saved. Rig `RC RIG BIPED Light`: 962 bones, 188 deform bones, mesh `RC BIPED Light` (666 vertices), character height 1788 mm. Headless only (`-b --factory-startup -t 1`), fresh user resources in this folder, no autoexec. The kit in `code/` is unchanged (`sha256sum -c FREEZE.txt`: 20 of 20 OK, checked again after all runs).

## Short answer

- The rig can be mapped for FK only. The IK side cannot be expressed: the IK/FK switch is an object-level add-on property group, not a bone property.
- Two joints do not fit well: the pelvis control turns about a point 130 mm away from the joint (35.9 mm error on the check), and the spine joint `spine1` has no control at all.
- The rig-level tests came out clean for damage: a zero-length drag changes the rig by at most 0.008 mm, pinned feet hold within 0.07 mm inside and outside the limits (hips drag: 1.2 mm). The cost shows in the fit: up to 32.7 mm of joint error and 49 mm of mesh error between puppet and rig after a drag, all caused by the control-less spine joint.
- With the add-on registered the file opens in IK. The FK controls then do nothing, and every fit and drag test fails by 100 to 1000 mm. That state cannot be driven with this map.
- Speed: not slow. The whole kit took 893 s with 2 processes (Rigify reference: 10 to 15 minutes with 3). One map update costs about 7 ms on this rig.

## Files

| what | where |
|---|---|
| map (final) | `rigcreator__biped_light.json` (first draft: `before\map_first.json`) |
| check before / after | `results\check_map_first.json`, `results\check_map.json` (= `check_map_final.json`) |
| corrections | `map_corrections.txt` |
| kit results, add-on off | `results\`, logs in `logs\`, kit log `logs\kit_off.txt` |
| touch and pinned with the first map | `before\results\` |
| kit results, add-on on | `addon_on\results\`, `addon_on\kit_on.txt` |
| map generator (my own script, not kit code) | `mapgen\make_map.py` |
| launcher for the add-on run (kit copy with one changed file, `run_bfa.sh`) | `code_on\` |

## The map

- 27 joints (22 draggable plus 5 tips), 21 FK controls written, 1 body control (`Root_hip`, anchor `hips`).
- Joint bones: pelvis `def_spine.001`, spine `def_spine.002` to `.004`, neck `.005`, head `.006`, clavicle `def_shoulder_*.002`, upper arm `def_arm_UP_*.001`, forearm `def_arm_DOWN_*.001`, hand `def_hand_*`, thigh `def_leg_UP_*.001`, shin `def_leg_DOWN_*.001`, foot `def_feet_*.001`, toe `def_feet_*.002`. All 188 deform bones are in `mesh_follow` (fingers and face bones follow hand and head; unlisted skin weight share 0.0).
- Controls: `rot_spine_DOWN.002` (pelvis), `rot_spine_UP.001` (spine2), `rot_spine_UP.002` (spine3), `neck`, `head`, `shoulder_*`, `fk_arm_*.001/.002/.003`, `fk_leg_*.001/.002/.003/.004`. They are the FK primaries of the earlier measuring review.
- Controls with constraints: 3 (the three spine controls have Copy Rotation, all have parents). No parent-less written control. All written controls are quaternion, Local Location on. No Child Of.
- Workarounds: none. Fields I could not fill: `switch` and `ik` of all four limbs, `ik_stretch`, the control of `spine1`.

## What could not be mapped

| item (list in MAP_GUIDE) | joints or controls | what I did |
|---|---|---|
| IK/FK switch must be a bone property | all four limbs. The switch lives in the object property group `RGC_Armature_GrupsProps` | left `switch` and `ik` out. Limbs are FK. No IK test can run. I did not set the property from outside the kit |
| Controls turning about a point far from the joint (item 5, one control per joint, same axis) | `hips`: `rot_spine_DOWN.002` turns the pelvis about a point 0.072 of height away from its head. Check: joint head ends 35.9 mm from the puppet for 0.2 rad | kept as is (not a wrong axis or kind), reported |
| Joint with no control (item 5) | `spine1` (`def_spine.002`): no control turns it without the pelvis | no `fk` entry. Its rotation is dropped on write. This is the largest source of error below |
| Hinge axis for a nearly straight limb | elbows (T-pose arms, almost straight) | corrected by hand, see log |

## Map corrections (full log in `map_corrections.txt`)

| # | change | number that caused it |
|---|---|---|
| 1 | `farm_L` hinge axis `chain_normal` to `[-0.00165, -0.02536, 0.99968]` | check: map axis 11.0 deg from the axis `fk_arm_L.002` turns the joint about; FK fit reach 16.5 mm at `farm_L` |
| 2 | `farm_R` hinge axis `chain_normal` to `[0.00165, -0.02537, 0.99968]` | same, 11.0 deg |

Applied with `code/map_fix.py`. Nothing else changed. The hips problem and the reach fit remain and are reported, not tuned. The first draft had no tuning either: controls and bones came from the earlier measuring review.

Check output (first, then final):

| item | first | final |
|---|---|---|
| problems | 4 | 2 |
| rest vs deform | 0.005 mm | 0.005 mm |
| hinge axis angles | elbows 11.0 and 11.0, knees 0.36 and 0.36, toes 0.0 and 0.0 | elbows 0.0, knees 0.36, toes 0.0 |
| fixed joints with a control | none | none |
| remaining problems | | hips control 35.9 mm; FK fit reach 16.5 mm at `neck` |

After correction 1 and 2 the reach fit error did not go away. It moved from `farm_L` to `neck`, still 16.5 mm. So the elbow axis was one fault and the control-less spine was a second fault under it.

Touch and pinned before and after the correction (first map against final map): touch worst mesh 0.0051 / 0.0051 mm, worst rig 0.0077 / 0.0077 mm, old write loses over 1 mm on 36 / 34 starts; pinned first joint moved (hand, hips) 0.073 / 1.23 mm against 0.072 / 1.23 mm. The correction changed nothing in these tests (it changes which starts are counted as within or beyond the limits: 49 and 29 against 51 and 27).

## Table, add-on NOT loaded (the file as stored, FK state)

Rigify values from `PUPPET_REPORT_V3.md` (v3 code, v3 map). Measured on the file above, mm unless stated, relative to the rig's own deform bones and the evaluated mesh.

| # | Item | Rigify v3 | Rig Creator, add-on off |
|---|---|---|---|
| 1 | map: joints, controls, constraints, workarounds, unfilled | 0 problems after 4 corrections (map size not stated in the report) | 27 joints, 21 FK controls + `Root_hip`, 3 with constraints, 0 parent-less, 0 workarounds; unfilled: switch, ik, ik_stretch, control of `spine1` |
| 2 | check: problems, rest vs deform, FK single worst, hinge angles, fixed with control | 0 problems after 4 corrections | 2 problems (hips control 35.9 mm, reach fit 16.5 mm); rest vs deform 0.005 mm; FK single worst 35.9 mm (hips), all others under 0.01 mm; hinge angles 0.0 / 0.36 / 0.0 (elbow, knee, toe); fixed with control: none |
| 3 | IK chains that can change length, stretch off, props | stretch property found | 21 IK constraints scanned (legs, fingers, arms, tongue): 0 can change length; no stretch property named in the map; no `ik_stretch` field |
| 4 | touch (rig level): worst mesh, rig, control move, control turn; starts where old write loses over 1 mm | 89.19 mesh, 89.19 control move; 95 of 171 | 78 starts: mesh 0.0051, rig 0.0077, control move 0.00003, turn 0.0 deg; 34 of 78 (worst old-write loss 277.9) |
| 5 | touch by group | FK turns 8.83, body 0.00, IK 0.00, unwritten 89.19, combined 0.00, keyed 0.00 | FK turns 0.0051, body moves 0.0047, IK not run, unwritten controls 0.0028, combined 0.0050, keyed 0.0040, rest 0.0008 |
| 6 | pinned parts, real drag, within and beyond limits (hand, hips) | hand 0.01 / 8.83; hips 0.45 / 30.02 | hand 0.004 (51 starts) / 0.072 (27); hips 0.006 / 1.23 |
| 7 | target miss, median / max | hand 0.13 / 11.0 (beyond); hips 1.33 / 88.8 | hand 3.00 / 17.7; hips 1.33 / 86.8 |
| 8 | memory: edits still using the remembered pose; worst rig move | 1 follow-slider edit; 213 mm (hips) | 1 of 9 edits (unwritten control #2 moved 0.2 m); worst rig move 0.010 mm |
| 9 | keep over own keys: written, changed, pinned limbs frame 11 / 5 / 16 | 23 / 11; 0.2 / 3.4 / 3.9 | 22 / 7; 0.26 / 2.34 / 2.70 (keys made by the puppet: 22 / 7; 0.26 / 1.93 / 2.58) |
| 10 | stretch off against an IK animation | 96.8 to 150.3 mm | not run: no IK limb in the map |
| 11 | drift 200 cycles, no magnet, hand / hips / foot / chest | rest 97.7 / 29.8 / 128.6 / 32.8; crouch 83.5 / 0.4 / 16.1 / 8.1; reach 366.8 / 0.7 / 18.8 / 8.1 | rest 92.0 / 29.9 / 128.6 / 32.9; crouch 64.0 / 0.4 / 16.1 / 8.1; reach+crouch 307.4 / 0.7 / 18.8 / 8.1 |
| 12 | magnet: bit for bit, solver alone, back miss, off-path 30 mm, tour cap 24 | 4 of 4; 0.8 / 25.6 / 27.8 / 30.7; 30 mm: 102.8 | 12 of 12 bit for bit; solver alone (rest) 0.6 / 25.7 / 27.9 / 30.8; back miss alone (rest) 0.03 / 4.01 / 0.96 / 8.64; off-path 3 / 10 / 15 mm: drift 0.0 (miss 3.0 / 8.8 / 8.7), 20 mm: 50.1, 30 mm: 97.6 (miss 0.09); tour cap 24 (rest): hand 1.33, chest 6.53, first return off at 27; unlimited 0.00 |
| 13 | drift through the rig, remembered and re-read | hand 83.5, foot 16.1; re-read 94.5 / 60.0 | hand 51.9, foot 16.1 (1 re-read); re-read at every press (400): hand 52.7, foot 16.1 |
| 14 | FK fit: joint max, angle max (twist / swing), worst joint; skinned mesh puppet vs rig max / p95 | 0.00; hands 18.12 mesh max | joint max 32.7; angle max 16.7 deg (twist 6.0 / swing 15.7), worst joint `spine1`; mesh max 49.5 / p95 35.6 |
| 15 | IK fit as found, stretch off, chain length ratio min | 28.29 / 0.52 | not applicable (no IK limb; the IK steps ran the FK map and gave the same numbers); chain length ratio min 0.99999 |
| 16 | lag during drag (mesh max); snap on release | 29.46 | 9.6; snap 0.99 |
| 17 | round trip through keys (FK / IK found / IK off), read-back vs solved | IK read-back 28.29 | FK: frame 1 vs rest 0.005; read-back vs solved reach 16.46, twist 15.38, crouch 0.01, step 0.01, knee 0.04; IK rows identical to FK |
| 18 | foot hold slip: FK, FK plus keys, after retiming | 18.99 / 19.05 | FK 18.99, retimed 19.05, with keys 0.02 (generated keys: `retime_B_to_30` in file 103.2 mm); IK rows same as FK |
| 19 | v2 touch: worst skeleton move, legacy vs default | legacy 508.29, default 0.00 | legacy 451.9 (rig read-back) / 467.3 (puppet only), default 0.00 |
| 20 | quality: drag miss, pins, iterations, ms | 5.54 / 0.004 (knee excluded) | 5.54 (knee excluded; knee alone 30.0) / 0.004; iterations max 15; median 6.6 ms |
| 21 | writer with Child Of / Armature | 28.29 / 28.29 / 3275.79 | not run: no IK limb in the map |
| 22 | heavy meshes, update cost ms median (666 / 170k / 680k) | 1.1 / 12.3 / 45.4 | 7.3 / 20.4 / 57.6 (other tests ran at the same time; the 962-bone rig and the extra Subsurf modifier on the light mesh explain the 666-vertex figure; not repeated) |
| 23 | Euler flips | not checked | not applicable: every written control is quaternion (the Euler ones, `rot_ik_leg_*` and `Root_move`, are not in the map) |

## Table, add-on registered (IK state), separate run

Same map, same kit, same code. The only difference is the launcher: `--addons bl_ext.user_default.rig_creator`, add-on read from the private extension folder of the earlier review (read only, not copied, nothing written there, `BLENDER_USER_EXTENSIONS` pointing at it, fresh user resources here). All 250 drivers resolve, the property group reads IK (`arm_ik_fk` 1.0, `leg_ik_fk` 1.0). Rest vs deform 0.44 mm (earlier review: 0.444 mm).

I could not write an IK map: no `switch` on a bone, and without a switch the tool treats every limb as FK. So the FK controls are written into rig parts that now follow IK targets.

| # | Item | Add-on on |
|---|---|---|
| 2 | check problems | 22 (every limb control: joint ends 8.9 to 289 mm from the puppet); FK fit reach 367.7, crouch 38.2, step 225.0 mm |
| 4 | touch worst mesh / rig / control move | 0.0082 / 0.0082 / 0.00003 (nothing is damaged because the writes have no effect on the limbs); old write loses over 1 mm on 19 of 78 starts (worst 44.1) |
| 6 | pinned (hand, hips) | hand 0.01 / 0.08; hips 0.30 / 0.31 |
| 7 | target miss median / max | hand 107.05 / 107.1 (the hand does not follow the puppet); hips 1.33 / 89.2 |
| 8 | memory | 0 of 9 edits; worst 0.010 mm |
| 9 | keep: written / changed; limbs 11 / 5 / 16 | 22 / 8; 0.37 / 0.22 / 0.51 |
| 11 | drift, rest: hand / hips / foot / chest | 92.0 / 29.9 / 128.6 / 32.9 (same as add-on off: puppet only) |
| 12 | magnet, off-path 30 mm, tour | same as add-on off (it is a cache) |
| 13 | rigdrift | hand 105.9, foot 17.5 (remembered); hand 142.0, foot 103.0 (re-read) |
| 14 | FK fit joint max, angle max; mesh max / p95 | 1029.8 mm, 75.5 deg (foot); mesh 1052.3 / 975.6 |
| 16 | lag; snap | 0.016; 0.016 |
| 17 | read-back vs solved | reach 367.7, crouch 38.2, step 225.0, twist 126.3, knee 629.9 |
| 18 | foot hold slip | 0.14 (the feet do not move: the leg controls do nothing) |
| 19 | v2 touch legacy / default | 489.5 / 0.00 |
| 20 | quality drag miss / pins | 5.54 / 0.004 (puppet only) |
| 22 | heavy 680k vertices | 55.7 ms |

Reading: with the add-on on, the touch and hold rows look good only because the written controls do nothing. The fit, pinned (hand miss 107 mm), round-trip and rig-drift rows show the real state: the map drives dead controls. Rows 1, 3, 10, 15, 21, 23 are as in the add-on-off table.

## What failed (with the cause)

- Pelvis fit, 35.9 mm in `check`: the rig's own pelvis control turns about a point 0.072 of height from the joint head (earlier review). The map has one control per joint, same pivot, so it cannot be expressed. Rig fact, not a map fault.
- Reach and twist fit, 10 to 33 mm of joint error and up to 16.7 deg at `spine1`: `spine1` has no control, so the puppet's rotation of that joint cannot be written. The spine3 and neck controls then end where the rig puts them, 10 to 33 mm from the puppet. `limit_clamp` is not the cause: clamping is below 0.001 deg in these starts.
- Hand drag from a start with the clavicle turned (`shoulder_R` Z, 6.6 deg clamp) misses by 17.7 mm; from the keyed FK start 14.0 mm. Hips drag from the keyed FK start and one combined start misses by 86.8 and 72.5 mm (toe joint clamped by 11 and 24 deg).
- Median hand miss is 3.0 mm (Rigify 0.13). Same cause as the fit: the dragged hand sits on a chain with an unwritable spine joint.
- Add-on on: all FK limb controls dead (table above).
- No traceback in any log of either run (`grep Traceback` empty). The `Invalid driver` warnings in the add-on-off logs are the 250 drivers that the file cannot resolve without the add-on.

## What an animator would notice

- Without the add-on the file works in FK. A drag of the hand, hips, feet or head gives a pose that the rig's own controls reproduce for the limbs (pinned feet within 0.07 mm, 1.2 mm for hips drags beyond the limits).
- Rest pose and every pose they made with the rig's own FK controls survive a click without a drag (0.008 mm).
- The back and shoulders do not match the puppet: after a reach or a twist the chest, neck and arm end up 10 to 33 mm off, mesh up to 49 mm (mostly the head and shoulders). The mid-spine joint has no control.
- Dragging the hips tilts the pelvis about a different point than the control does: 36 mm at 0.2 rad.
- A user with the add-on installed gets IK arms and legs. Puppet writes into the FK controls and nothing moves, with no error. The tool would need to know about the add-on's property group.
- Hand drag from a pose with a turned shoulder, or from a keyed pose, can end 14 to 18 mm from the cursor.
- The tool never offers IK on this rig. No IK animation exists to damage, so the stretch test is empty.

## Engine facts the code had to read from the bones

- Local Location on for every control. No parent-less written control. No Child Of.
- Rotation mode: all written controls quaternion. `Root_move` and `rot_ik_leg_*` are Euler but not written.
- Constraints on written controls: Copy Rotation on the three spine controls.
- Locked channels: elbow control `fk_arm_*.002` and knee control `fk_leg_*.002` turn about X only (Y and Z locked).
- Shared or double controls: the three spine controls share the chain (twist share into `spine1`); `hips` has gain 1.5 (not used); the foot and hand controls pass 0.16 to 0.47 of twist into the neighbouring segment (earlier review).
- Body: `Root_hip` is the centre-of-gravity control; `Root_move.002`, `Root_move.001`, `root_rotation`, `Root_move` and `shoulders` were found by the memory test as outer controls the map does not write. A turn of the armature object (30 deg) and all other edits were detected and gave under 0.02 mm after a touch. One edit (`root_rotation` moved 0.2 m) kept the remembered pose, with 0.006 mm of rig movement.
- IK stretch: 21 IK constraints, 2 with `use_stretch` on (the leg IK), none able to change length in the scan.
- The file stores two states: constraints in FK, property values in IK. Without the add-on drivers read nothing, so FK holds; with the add-on the property values take over (earlier review).

## How long the map took, and what information I needed

About 40 minutes of work from the first inspect to the final check (one draft, one correction round). Everything was in the earlier measuring review's truth table: which control turns which joint, the clavicle choice (`.002`, `.001` is a stretch connector), the spine controls, the body control. Without it I would have needed to measure each control. The kit's own check found the only axis error.

What a rig description should have supplied:

- the joint list with deform bone per joint, with the clavicle and twist halves named;
- the FK primary control per joint, and which joints have none (`spine1`);
- the pivot of each control (the pelvis control turns about a point away from its joint);
- where the IK/FK switch is stored (an object property group here) and what the stored constraint state is against the property state;
- which control is the body control, and the outer root chain;
- that the arms are straight in T-pose, so a `chain_normal` elbow axis falls back to a guess; an explicit axis or a rest bend is needed.

## Not checked

- Any IK state with a working map (needs the switch as a bone property, or a map field for an object property).
- IK stretch (no IK limb), writer test with Child Of (not run by the kit without an IK limb), Euler flips (no written Euler control).
- The add-on's own update callbacks and snap operators (the add-on was only enabled and read).
- Fingers and face (mapped to hand and head only; unlisted skin weight 0.0).
- The other six human bodies of the Rig Creator row.
- Timing was measured with two processes of my own running and other people's work on the machine; the 7.3 ms light-mesh figure was not repeated.
- Per-step single-process times: check 4 s, touch (rig level) 138 s, pinned 80 s. Whole kit 893 s (add-on off) and 870 s (add-on on), 2 processes at once.
