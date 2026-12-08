# Review of the puppet mode v3 run on the Auto-Rig Pro light biped (`arp__biped_light`)

8 December 2026. Independent check of `v3_engines/arp/` (`ENGINE_PUPPET.md`, the map, `results/`). Rig: a copy of `split/rigs/arp__biped_light.blend` in `review/blend/`, never saved. The add-on was not loaded. Headless only: `-b --factory-startup -t 1`, own user resources and temp under `review/tmp/`, no autoexec. Build: Bforartists 5.3.0 on the Blender 5.4.0 Alpha core (daac4b00d943). The frozen kit was byte-copied to `review/kit/` (`sha256sum -c FREEZE.txt`: 20 of 20 OK; the tester's `code/` also checks OK). The kit is used only as the thing under test. Every measurement in my own scripts reads deform bone heads, tails and orientations and the evaluated mesh straight from Blender (`review/scripts/rv.py`).

Terms. **Touch**: a zero-length drag. **Pinned foot moved**: largest move of the deform ankle (`foot.*` head) or toe tip (`toes_01.*` tail) during a drag. **Gap**: distance between the ankle an IK foot target asks for and the ankle the rig shows. **Clamp**: how far the puppet's joint limits change the pose it reads (`limit_clamp_deg`).

## Verdict

The tester's numbers are exact: I re-ran the whole kit on my copy and all 22 result files match theirs (timings aside). The touch result also holds on 46 starts of my own. These include `auto_stretch` 1, blended switches, `c_thigh_b`, `c_root_bend.x`, foot roll, `c_traj`, `c_pos`, twist controls, pins, stretch sliders, scale and pole parent. 44 of the 46 stay below 0.004 mm. The kit's starts only turn written FK controls and only move the body control, so they miss three new kit defects. (1) A written FK control that the animator moved is moved back on any touch: 53.6 mm for a 54 mm move. ARP lets you move `c_root.x`, both spine controls, the neck, the head and the shoulders. These are my 2 failing starts, and 6 controls in FK and IK in a second script. (2) A turned body control (`c_root_master.x`) loses its own rotation on any touch. The rotation is pushed into `c_root.x` and `c_spine_01.x`, and in IK the arm poles jump 321 mm. The pose at that frame stays (0.002 mm). (3) Keys made with the rig's own controls then change between keys, made worse by Euler values written without continuity: 60 deg per frame and 890 mm of mesh near a 180 deg turn. The tester's Euler check keyed puppet poses only, so it could not see this. Of the tester's five failures, only one is a real tool failure, and it is the kit's rule, not this rig. The 420 mm "remembered pose" failure is an artefact of the memory test: the property is set without a depsgraph update, so the 420 mm is the edit itself showing up late. Measured against the evaluated edit, the tool moves 0.002 mm. The 88 mm pinned-foot failure is real, but the rig alone does the same 89.4 mm; the kit's pin rule cannot hold an IK foot whose target is out of reach. The knee miss and the FK hold slip are test design and appear on Rigify too. The hand drift is puppet only, as on Rigify. The upper arm map choice is wrong, and the thigh has the same fault, which the tester did not mention. ARP has non-deform result bones (`arm.l`, `thigh.l`) that carry the full twist. With them the 22 deg twist error falls to 0.035 deg and 42 of the 76 "beyond the puppet's limits" starts disappear. The kit's `check` refuses non-deform joint bones, which steered the tester away from them. The tester credits ARP's clean touch to one control per joint and a mapped body control. That is partly true (the spine clamp loss no longer leaks) and partly the start set.

## What holds (reproduced)

| claim | tester | mine | how |
|---|---|---|---|
| all kit result files | as reported | identical in all 22 files (numbers other than timings, tolerance 1e-6) | full `run_kit.sh` re-run on my copy (`kitrun/`), compared field by field with timing fields left out; headline rows also by `scripts/cmp_runs.py` |
| touch worst mesh / rig over 148 starts | 0.0045 / 0.0045 mm | 0.0045 / 0.0045 mm | kit re-run |
| touch on my own 46 starts (my poses, my measurement) | | 0.000 to 0.004 mm on 44 of 46; 53.6 mm on 2 (a written FK control translated, see "What changes") | `starts.py` → `out/starts_v2.json`, `out/starts_extra_extra:.json` |
| pinned feet during a hand drag | max 0.053 mm | 0.00 to 0.26 mm on my starts (one extreme upside-down IK start: 9.3 mm) | `starts.py` |
| hips drag misses from rest | 1.33 mm | 1.33 mm | `starts.py` |
| IK fit as found, joint max | 0.56 mm | 0.5618 mm | kit re-run |
| FK fit joint max | 0.003 mm | 0.0027 mm | kit re-run |
| keep over the rig's own keys (FK / IK / puppet) | 22/7, 18/10, 22/7; pinned limbs 0.24/0.08/0.12 | identical | kit re-run |
| stretch off against an existing IK animation | 0.0 mm, 0 of 30 frames | identical; cause confirmed: `auto_stretch` 0 and the working IK is the no-stretch twin | kit re-run, `inv.py` |
| drift, 200 cycles, 12 values | e.g. rest hand 135.3, hips 29.8 | identical | kit re-run |
| magnet is a cache: bit for bit 12 of 12, solver alone 1.12 / 25.6 / 27.8 / 30.7 mm, off-path 47.6 / 93.6 mm, tour cap 24 2.33 mm | as reported | identical | kit re-run |
| rig drift remembered / re-read | 73.9 / 24.8; 91.5 / 52.1 mm | identical | kit re-run |
| foot hold IK 0.057 mm, FK 19.0 mm | | identical | kit re-run |
| `auto_stretch` set to 1 (tester: not checked) | | touch 0.000 mm; pinned feet 0.00 mm on the hips drag even with the feet targets 0.08 H below the rest reach; hand drag miss 0.03 to 0.05 mm | `starts.py`, `c88.py` |
| `c_root_bend.x` used (tester: not checked) | | it sits in the hidden collection `mch_01`, so an animator does not see it. Turned 15 deg: touch 0.000 mm, drags normal | `inv.py`, `starts.py` |
| foot roll (`c_foot_roll_cursor`, `c_foot_01`) used | not checked | touch 0.000 mm, drags normal (clamp 20 deg at the toe for the bank, no effect) | `starts.py` |
| `c_traj` and `c_pos` moved and turned, `head_free` 0, `fingers_grasp`, finger controls, `c_hand_fk` scaled 1.3, `pole_parent` 0 | partly (memory test) | touch 0.000 to 0.001 mm; drags normal; the solver is invariant to a turn about up (c_traj yaw 0 to 180 deg: hips miss 1.33 mm throughout) | `starts.py`, `yaw2.py` |

## What changes (my number against the tester's)

| item | tester | mine | evidence |
|---|---|---|---|
| remembered pose still used after property edits; worst rig move | 20 of 20 edits; 420.1 mm (`stretch_length`), 268, 70 (`fingers_grasp`), 13.9 (`arm_twist`) | **test artefact.** The memory test sets the property by plain assignment and `view_layer.update()`. That does not re-evaluate the drivers: the edit changes the mesh by 0.0 mm until something else updates the armature. The tool's own write then shows the edit. Against the edit evaluated alone, the touch moves the rig **0.002 mm or less** in all 48 cases (12 edits, FK and IK, with and without the update). With the update a UI edit makes, `stretch_length` and `head_free` **do** drop the remembered pose (the key sees the moved joints). Finger and twist edits keep it, and the touch is still 0.002 mm | `mem.py` → `out/mem_props.json`; `inv.py` (untagged edits: 0.0 mm for all 51 properties) |
| touch with a moved written FK control (`c_root.x`, `c_spine_01.x`, `c_spine_02.x`, `c_neck.x`, `c_head.x`, `c_shoulder.l`, each 54 mm forward) | not tried (the kit only turns FK controls) | **53.6 mm** mesh on every one, FK and IK; the control's location is set back to 0. A hand drag after `c_root.x` was moved: hand misses 53.6 mm | `locyaw.py` → `out/locyaw.json`, `starts.py` extra |
| touch with the body control turned (yaw 35 deg about its Y) | not tried (body starts only move it) | mesh 0.002 mm, but `c_root_master.x` loses its 35 deg, `c_root.x` and `c_spine_01.x` each get 35 deg. In IK both arm poles move 321 mm | `yaw2.py` → `out/yaw2.json` (`bodyrot`), `bodyrot.py` |
| Euler flips in keys | "no curve over 150 deg" (puppet poses keyed) | with keys made by the rig's own controls, a touch keyed at frame 11 changes the motion between keys: turning around (body yaw 150 to 230 deg) largest step per frame **6.0 deg / 94 mm → 59.2 deg / 890 mm**; same with the IK feet turned too: 24 → 144 deg. A small turn (10 to 60 deg): 3.7 → 4.8 deg, 59 → 74 mm. Keys only, no drag: no change | `yaw2.py` (`euler`), `knee_euler.py` |
| hips drag, pinned foot 88 mm after the IK foot target moved down | 87.99 mm; cause "not proven" | cause proven: the leg is straight at rest (841 mm long, hip to ankle 840 mm), so the gap equals the target move. The pinned foot moves by the gap, up to the hips move: 8.0 / 16.9 / 34.8 / 70.5 / 88.0 mm for targets 9 / 18 / 36 / 72 / 143 mm down. **The rig alone, body control lowered 89 mm, no puppet: 7.99 / 16.93 / 34.80 / 70.55 / 89.39 mm.** With `auto_stretch` 1: 0.00 mm. With the target first snapped onto the foot: 0.01 mm | `c88.py A` → `out/c88_A.json` |
| hips drag after the IK foot target turned about Y | miss 88.85 mm ("moves a pinned foot") | the pinned foot moves 0.45 mm; it is the hips that do not move. Cause: the puppet foot's box limit (y ±0.5 rad), with the read knee 26 deg off its hinge because of the thigh joint bone. Foot box 1.5 rad: 1.33 mm. Removing the ankle rule alone changes nothing | `c88.py` part B → `out/c88.json` |
| hips drag after a foot pitched 30 deg (FK `c_foot_fk` X, IK target X) | 43.3 mm miss | cause: the drag needs 46 deg at the ankle; the box (0.8 rad = 45.8 deg) and the ankle rule (±50 deg) each stop it. Both relaxed: 1.33 mm | same |
| knee drag miss | 18.6 to 34.6 mm, "the puppet (limit on the knee drag)" | the knee target is inside the thigh's reach sphere (249 to 351 mm from the hip; thigh 425 mm), so it is unreachable with the hip in place (74 to 176 mm). The solver moves the pelvis 130 to 190 mm, and the pelvis position hold (`root_w` 3) stops it 18.6 to 34.6 mm short. Pelvis free: 0.4 to 0.5 mm. Rigify 30.0 mm at 0.5 is the same | `knee_euler.py` → `out/knee_euler.json` |
| FK foot hold after retiming | 103.2 mm, listed as an ARP failure | the Rigify reference file has **103.24 mm** for the same row (its report did not list it). The test bakes a key per frame, then moves only the end key; the baked keys keep the old timing | `v3/results/t4_foot_hold.json` against this run |
| upper arm joint bone (`c_arm_twist_offset`) | "cost 1.5 to 22.4 deg twist" | the bone carries **0.0 deg** of a 30 deg FK twist, an IK hand turn or an IK pole move; all of it is in `arm_stretch` (head mid-arm). `thigh_twist` (the thigh joint bone) is the same: 0.0 of a 30 deg FK twist, 0.0 of an IK foot turn (`thigh_stretch` 26 to 30 deg), 0.0 of a pole move (12.3 deg). Effect: the elbow or knee is read off its hinge by 7 to 30 deg (clamp) | `geom.py` → `out/geom.json` |
| with the result bones `arm.l/r`, `thigh.l/r` as joint bones (everything else the tester's map) | | FK fit angle max **22.37 → 0.035 deg**, IK **22.37 → 0.14 deg**; starts beyond the puppet's limits **76 → 34**; starts where the old write loses over 1 mm 90 → 37; touch and pinned feet unchanged (0.0045 mm; 87.99 mm). `check` lists each as a problem and stops ("not a deform bone") | `kitvar/` (`check`, `fit`, `touch`, `pinned`), `out/map_var_result_bones.json`, `out/starts_var.json` |
| ARP touch cleaner than Rigify "because every spine joint has its own control with gain 1 and the body control is mapped" | | partly the rig: a spine turned past the puppet's limit (clamp 4.2 deg) leaks nothing here, where Rigify's torso control leaked 8.83 mm. Partly the start set: see "Fairness" | below |

## Causes of each failure the tester lists

1. **Hips drag moves a pinned foot up to 88 mm** (IK foot target moved down 0.08 H). The ARP legs are straight at rest and IK stretch is off as found. Any IK foot target below the rest reach leaves a gap; the foot stays at full reach and pitches toward the target (16 deg at 143 mm). The relative write moves an IK target by the change of its joint. A pinned foot does not change, so the target stays where it was. When the hips go down, the leg can reach further and the foot drops toward the target. It drops by the gap or by the hips move, whichever is smaller. The rig does the same with no puppet (89.4 mm). This is the kit's rule for pins, not a rig fault. The pin holds the puppet's foot, not the rig's: the writer would have to move the IK target onto the reachable foot, or refuse the pin, while the gap is open. Snapping the target to the foot before the drag held it to 0.01 mm, but that changes the user's pose at press (the foot pitch: up to 90 mm of mesh at a 143 mm gap). The Mixamo control rig's 91.28 mm comes from the same start (`ik_target_move|Ctrl_Foot_IK_*|-up`, clamp 0.0) on the same kind of leg. Rigify does not show it because its IK stretch is on as found. The smaller rows (forward or back 8.5 / 13.8 mm, sideways 11.1 mm) are the same mechanism: each target move takes the straight leg out of reach in some direction. A hand drag shows the same rule on an IK hand pushed out 0.08 H: the rig's hand misses 14.5 mm while the puppet's misses 0.03 mm.
2. **Remembered pose after property edits (up to 420 mm).** A test artefact (see the table). The real gap in the state key is narrower: it compares joint positions only, so twist-only and finger edits do not drop the remembered pose. In my tests that did no harm (touch 0.002 mm).
3. **Knee drag misses 19 to 35 mm.** The scenario puts the knee target where the thigh cannot reach without moving the pelvis 130 to 190 mm. The pelvis position hold resists. This is test design plus a solver rule, and it would appear on any biped.
4. **FK foot hold slips 19 mm, 103 mm after retiming.** FK keys interpolate joint angles, not foot positions (19.0 here, 18.99 on Rigify). Baked per-frame keys do not follow a retime (103.19 here, 103.24 on Rigify). Kit and test design.
5. **Hand drift without the magnet (135 / 440 mm).** Puppet only; it depends on the map's ball hand, as on Rigify (97.7 / 366.8). Not a rig result.

## New defects (not in the tester's report)

| # | defect | number | where | kind |
|---|---|---|---|---|
| D1 | the writer sets the location of every rotation-written control to 0 (`write()`, kind `rot`: no translation is written, and `_set_basis` sets `location`). The relative write keeps the rotation only | animator moved `c_root.x` / spine / neck / head / shoulder 54 mm: any touch moves the mesh 53.6 mm back; a hand drag misses 53.6 mm | `out/locyaw.json`, `out/starts_extra_extra:.json` | kit (any rig whose rotation-written controls have free location) |
| D2 | the body control (kind `translate`) is always written with its base rotation (`Ra = rb`), also in the relative write, so its own turn is pushed into its children | yaw 35 deg: 3 controls change by 35 deg, IK arm poles 321 mm; mesh 0.002 mm | `out/yaw2.json`, `out/bodyrot.json` | kit |
| D3 | Euler controls are written without a compatible Euler. With D2, keys made with the rig's own controls change between keys | turning around: 6 → 59 deg per frame, 94 → 890 mm; IK version 24 → 144 deg | `out/yaw2.json` | kit |
| D4 | the memory test sets properties with no depsgraph update | false 420 / 268 / 70 / 14 mm; true value 0.002 mm | `out/mem_props.json` | kit test |
| D5 | the state key holds joint positions only | twist-only and finger edits keep the remembered pose (no damage found) | `out/mem_props.json` | kit |
| D6 | a blended IK/FK switch is rounded to one side (`limb_mode_found`), and only that side is written | switch 0.5: hand drag misses 76 to 80 mm; legs at 0.3: pinned feet 26.7 mm (= 0.3 × the hips move) | `out/starts_v2.json` | kit |
| D7 | puppet segment lengths are fixed at rest; the rig's length controls are not seen | `stretch_length` 1.3 (FK): hips drag feet 26.6 mm, hand miss 16.8 mm; `c_stretch_leg` (knee position control) moved 54 mm forward: feet 32.5 mm; `c_root.x` scaled 1.2: feet 17.6 mm; elbow and leg pins on an FK pose: hand miss 20.4 mm | `out/starts_v2.json`, extra | kit and format (format item 7) |
| D8 | the rig-level start probe skips deform-flagged controls (`c_thigh_b`, `c_arm_twist_offset`, every finger control), moves controls only up, and stops at 12 entries. Starts never translate a written control or turn the body control | on ARP the 12 "unwritten" starts are `c_pos`, `c_traj` (rigid, harmless), `c_stretch_*` moved along the limb (1.1 mm) and the pole-angle controls. D1, D2, D7 and the knee control were not reached | `rig_tests.py` `outer_controls`, `build_starts` | kit test |
| D9 | `check` stops on a joint bone that is not a deform bone, although the code works with it | result bones remove 22 deg of twist error and 42 clamped starts | `kitvar/results/check_map.json` | kit |
| D10 | foot limits are copied guesses (box ±0.8 / ±0.5 rad, rule ±50 deg) | a 30 deg pre-pitched or pre-rolled foot stops a 89 mm hips drag at 43 or 89 mm | `out/c88.json` | kit / map data |
| D11 | the thigh joint bone `thigh_twist` carries no twist (same fault as the upper arm) | IK foot turned 30 deg: knee read 26 to 30 deg off its hinge; pole moved 0.1 m: 12.3 deg | `out/geom.json` | map choice on this rig |

I measured D1 to D3 on ARP only. Whether Rigify's FK controls have free location was not checked.

## The map, joint by joint (own posing)

- **Controls.** Every FK control the map names turns its joint 1:1 (the kit's single-control check 0.002 mm agrees). The body control `c_root_master.x` is right: it moves the torso and leaves the IK targets, while `c_traj` and `c_pos` move everything. IK targets, poles, toe IK controls and the switch (`ik_fk_switch` on the IK hand and foot controls, 0 = IK, 1 = FK) are right. Hinge axes: knees corrected to 0.13 / 0.10 deg, elbows 0.0. Joint kinds are right: hands and feet are ball joints, knees, elbows and toes are hinges.
- **Upper arm from the first twist-split bone: wrong choice for this rig.** It carries no twist at all (above). `arm.l/r` and `thigh.l/r` (blended FK/IK result bones in `mch_base`, heads at the shoulder and hip) carry the full rotation. Using them fixes the twist error and most clamps, and changes nothing else measured. The tester could not have known that `check` would refuse them. The guide's rule "each puppet joint stands for one deform bone" is what fails here.
- **Zero-length hips to spine1 segment** (`root.x` and `spine_01.x` heads 0.0000 mm apart). The two rotations are redundant for the upper body only; the hips also carry the legs, so the solve is not singular. The hold and stiffness priors choose the split. No row I ran has hips or spine1 as a cause: the touch worst grab is the hips at 0.001 to 0.004 mm, and the chest and hips drags behave as on rest. I did not build a map that isolates it (not checked).
- **`c_thigh_b` left out: acceptable.** It is a second FK control of the thigh (25 deg turns the thigh 25 deg in FK; in IK it moves the chain root, 3 deg). The relative write keeps it: touch 0.000 mm, FK drags normal, IK hips drag 5.1 mm on the pinned foot after a 25 deg X turn. The map cannot name it, and the kit's probe skips it (deform flag).
- **`c_root_bend.x` left out: right.** It is hidden from the animator (`mch_01`) and changes nothing on a touch or a drag.
- **Selectable controls the map does not write.** 94 controls have a shape, sit in a visible collection and are not hidden; the map writes 32. Of the 62 others, 52 change the mesh by over 1 mm. What happens when the animator uses one before a drag:

| controls | used before a drag |
|---|---|
| `c_pos`, `c_traj` | nothing changes (touch 0.000, drags normal, the remembered pose is dropped) |
| `c_thigh_b.l/r` | as above (5.1 mm in IK) |
| `c_stretch_leg.l/r`, `c_stretch_arm.l/r` (knee and elbow position) | touch 0.000; leg moved forward 54 mm: FK hips drag moves the pinned foot 32.5 mm; elbow moved: drags normal |
| `c_thigh_ik.l/r`, `c_arm_ik.l/r` (pole angle) | touch 0.000, drags normal; the knee is read 47 deg off its hinge with the tester's map, 9.5 deg with result bones |
| `c_arm_twist_offset.l/r` | touch 0.000, drags normal; elbow read 30 deg off its hinge (0 with result bones) |
| `c_foot_roll_cursor.l/r`, `c_foot_01.l/r` (roll, bank) | touch 0.000, drags normal |
| 40 finger controls | touch 0.000, drags normal |
| `c_stretch_*_pin` (4) | no effect unless a pin switch is on |

- **Pose-changing properties the map does not cover.** 51 properties sit on controls (reference bones left out). 22 change the rest pose once evaluated. `ik_fk_switch`, `auto_stretch`, `pole_parent`, `head_free`, the pins and `fix_roll` change it only from a posed start. `stretch_length` (FK hand and foot, IK hand and foot): touch 0.002 mm; after a 1.3 setting the next hips drag moves FK feet 26.6 mm and an IK hips drag misses 50 mm (D7). `auto_stretch`: harmless and helpful (above). `ik_fk_switch` in between: D6. `arm_twist`, `thigh_twist`: touch 0.000; read clamp 28.6 deg (0 with result bones); 2.1 mm on a hips drag. `fingers_grasp`, `bend_all`: nothing. `head_free`: nothing. `pole_parent` 0: nothing. `elbow_pin`, `leg_pin` on an FK pose: hand drag misses 20.4 mm (the elbow is pinned), feet 4.7 mm. `fix_roll`: no effect at rest (not tested posed).

## Starts the tester did not try (Q4), own measurement

| start | touch mesh mm | hand drag: feet / miss mm | hips drag: feet / miss mm |
|---|---|---|---|
| `auto_stretch` 1, feet targets 0.08 H down, hand pulled out | 0.000 | 0.00 / 0.03 | 0.00 / 1.47 |
| switch 0.5 on all limbs, rest | 0.000 | 0.00 / **80.45** | 0.01 / 1.33 |
| switch 0.5, FK and IK posed differently | 0.001 | 0.05 / **75.94** | **10.28** / 0.54 |
| legs switch 0.3, IK pose | 0.002 | 0.14 / 13.33 | **26.65** / 0.61 |
| `c_thigh_b.l` X 25, FK / IK | 0.000 / 0.000 | 0.00 / 0.03 | 0.00 / 1.28; **5.13** / 1.40 |
| `c_root_bend.x` X 15 | 0.000 | 0.00 / 0.03 | 0.00 / 1.33 |
| foot roll cursor moved / turned; bank 20 | 0.000 | 0.00 / 0.03 | 0.02 / 0.99 to 1.33 |
| `c_traj` moved 0.1 H and turned 30, FK / IK | 0.000 | 0.00 / 0.13 | 0.00 / 1.33 |
| `c_arm_twist_offset.l` Y 30; `arm_twist` + `thigh_twist` 0.5 | 0.000 | 0.00 / 0.03 | 0.00 / 1.33; 2.09 / 1.33 |
| pole angle controls Y 30 | 0.000 | 0.00 / 0.03 | 0.02 / 1.33 |
| `pole_parent` 0 + IK pose | 0.001 | 0.00 / 13.33 | 0.09 / 13.10 |
| written FK control moved 54 mm (`c_root.x`, `c_head.x`) | **53.64** | 0.00 / **53.61** (root) | 0.00 / 1.33 |
| body control yaw 35 deg, FK / IK | 0.002 (controls rewritten, D2) | 0.00 / 0.15; 0.00 / 4.89 | 0.00 / 1.33; 2.08 / 1.46 |
| Euler keys near 180 deg (turning around) | see D3 | | |
| knee bent backwards 15 deg with `c_leg_fk.r` (the rig allows it) | 0.000 | 0.02 / 0.03 | **31.64** / 1.40 (clamp 9.5 deg) |

The 13.1 to 13.3 mm misses in my IK pose come from the same unreachable-target rule as cause 1: my right hand target was outside the straight arm, and the left knee read 15 deg off its hinge. With `auto_stretch` 1 the hand drag misses 0.05 mm.

## Fairness against the Rigify reference

- **Same code, seeds, thresholds and drag sizes.** Same groups of starts: ARP 148 against Rigify 171. FK turns are 55 against 66, because ARP locks two axes on the elbow and knee controls. ARP has no pole-turn group, because its poles' rotation is locked. The 2 deg clamp split and the 0.06 H hand / 0.05 H hips drags are the same.
- **The unwritten-control group is not the same test on the two rigs.** On Rigify the probe found torso tweak controls that move the hips anchor, which gave 22 to 89 mm. On ARP it found `c_pos` and `c_traj` (rigid, harmless), `c_stretch_*` moved along the limb (1.1 mm) and the pole-angle controls. ARP's own risky inputs were not probed: a translated spine control (53.6 mm), the knee position control moved forward (32.5 mm) and `c_thigh_b` (deform-flagged, skipped). Part of the "clean touch" is the start set.
- **Real rig differences in ARP's favour.** One control per joint with gain 1 means a spine turn past the puppet's limit (4.2 deg clamp) leaks nothing, where Rigify's shared torso leaked 8.83 mm. IK stretch is off as found, so the IK fit is 0.56 mm against 28.29.
- **Real rig differences against ARP, plus the kit rule.** Stretch off and straight legs mean IK targets below reach (88 mm) and an IK hand outside reach (14.5 mm) expose the pin rule (cause 1). Rigify hides it with stretch on.
- **Test artefacts counted against ARP.** The 420 mm memory number (D4) and the 103 mm retime row (identical on Rigify).
- **Map choice.** The twist-split joint bones add clamps, so 76 starts land "beyond the limits". With result bones, 34 do.

## What the map could not say, and what a rig description must carry

The map format could not say:
1. Joint position from one bone and rotation from another. On a twist-split segment, the head bone has no twist.
2. A second control for one joint (`c_thigh_b`).
3. That a control's location is an animator channel (spine, neck, head, shoulder, `c_root.x`).
4. That the body control's rotation is the animator's.
5. Length inputs: `stretch_length`, `auto_stretch`, knee and elbow position controls, pins, control scale.
6. A blended switch value.
7. Per-rig joint limits (ankle, foot roll).

A rig description that removes the hand-written map would carry:
- for each joint, the bone that gives its position and the bone that gives its full rotation, and the anatomical parent (the deform chain here is flat);
- for each animator control, the channels the animator uses (rotation, location, scale), its rotation mode, and whether the tool may write each channel;
- body, world and trajectory controls kept apart (`c_root_master.x` against `c_traj` and `c_pos`), and which visible collections hold animator controls (`c_root_bend.x` is hidden);
- for each limb: the switch and its blend range; the working IK chain (the no-stretch twin) and its reach state; the stretch and length inputs; pole parent spaces; pin switches;
- the properties that change the pose, and whether each one changes joint lengths, twist only, or parts outside the puppet (fingers);
- joint limits measured from the rig, not copied guesses.

## Kit defects against this rig's own

| would appear on any rig (kit) | this rig's own |
|---|---|
| D1 location wiped; D2 body rotation pushed into children; D3 Euler keys; D4 memory test; D5 position-only key; D6 blended switch; D7 fixed lengths; D8 probe; D9 check refuses non-deform; D10 guessed limits; pin rule with unreachable IK targets (cause 1, Mixamo 91 mm); knee scenario (cause 3); FK hold and retime (cause 4) | twist-split deform bones with no twist at the joint end (upper arm and thigh); straight legs with stretch off as found (exposes the pin rule); many controls with free location (exposes D1); a second thigh control; length controls at the knee and elbow |

## What an animator would notice

- A touch leaves the pose alone, except when a spine, neck, head, shoulder or `c_root.x` control was moved: that move is undone (54 mm).
- After turning the body control, the tool moves that turn into the spine controls. The pose does not change at that frame. Between keys the character spins (60 deg per frame) when the turn is near 180 deg, and moves slightly otherwise.
- With an IK foot target below the leg's reach, dragging the hips down makes that foot drop by the gap (8 mm for a 9 mm overshoot, 88 mm for 143 mm). The rig does the same without the tool.
- With a switch between IK and FK, a dragged hand stops far short (76 to 80 mm) and the feet slide (27 mm at 0.3).
- After stretch sliders or a moved knee control, FK feet slide 27 to 33 mm on a hips drag.
- A knee drag stops 19 to 35 mm short.
- The puppet reads the upper arm and thigh without their twist; with the result bones it would not.

## Not checked

- Rigify with my new starts (moved FK controls, a turned body control, Euler keys near 180), so D1 to D3 are measured on ARP only.
- The Mixamo rig itself (only its result file was read).
- A map that isolates the zero-length hips to spine1 segment.
- `fix_roll` on a posed foot.
- A fix for D1 to D3 and the pin rule. Only the target snap was tried, as a diagnosis.
- Window runs, undo, NLA, the add-on's own snap tools, other ARP bodies.

## Files (all under `v3_engines/arp/review/`)

- `REVIEW.md` (this file).
- `scripts/`: `rv.py` (helpers and my measurements), `run.sh`, `inv.py` (controls and properties), `mem.py` (memory artefact), `c88.py` (pinned foot and turned foot causes), `geom.py` (twist carried by each bone), `starts.py` (my starts, tester map and variants), `knee_euler.py`, `bodyrot.py`, `yaw2.py`, `locyaw.py`, `axes.py`, `toes.py`, `cmp_runs.py`.
- `out/`: `inventory.json`, `mem_props.json`, `c88.json`, `c88_A.json`, `geom.json`, `starts_v2.json` (`starts.json` is a first run with a wrong knee sign in my FK pose, superseded), `starts_extra_extra:.json`, `starts_var.json`, `starts_norule_turned_Z_175.json`, `knee_euler.json`, `bodyrot.json`, `yaw2.json`, `locyaw.json`. Maps: `map_tester.json` (byte copy), `map_var_result_bones.json`, `map_var_norule.json`, `map_var_footbox.json`, `map_var_norule_box.json`, `map_var_wide.json`.
- `kitrun/`: full kit re-run with the tester's map (results, logs). `kitvar/`: `check`, `fit`, `touch`, `pinned` with the result-bone map.
- `kit/`: byte copy of the frozen kit. `blend/`: copy of the rig. `logs/`: one log per script.

Notes on my own test faults, found and fixed: my first FK pose bent the right knee backwards (wrong sign), so `starts.json` was superseded by `starts_v2.json`. My first "yaw" used `c_root_master.x` Z, which is a roll about forward on this bone (its Y is up); the rows named "turned Z 175" are an upside-down body, where a hips drag down points away from the feet and cannot be reached. They are not used as findings. My first run of `c88.py` part A left `auto_stretch` on between cases; it was rerun as `c88_A.json`.
