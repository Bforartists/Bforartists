
# 4. Stage 2 in detail: the solver `puppet`

## 4.1 What was built

- `solver\solve_puppet.py` (final code; `solve_gen.py` stays the v3 file and the default). It is `solve_gen.py` plus: per solve call `pin_rot` (world orientation held, no position pin needed), `frozen` (LOCK rotation, and the joints a LOCK stop cuts off), `frozen_root` (LOCK stop reaching the body position); pins at a point along a bone (point = joint + t (child - joint), Jacobian (1 - t) J_joint + t J_child); soft world position springs (`pos_spring`); `PuppetStaged` and `derive_stages`. With no extra argument it gives the numbers of `solve_gen.py`: `press_e+` against the default `press_e`, max joint difference 4.4e-15 m on three scenarios (`logs\equiv_press_e_plus_rigify.log`).
- `puppet.py`: `Rig.make_solver("puppet", spring=1.0)`, `Rig.make_solver("press_e+")`, `Rig.joint_masses` (vertex area by skin weight, half to the joint and half to its children; the sum is 1), `DragSession` API (`pin_specs`, `locks`, `set_pin`, `clear_pin`, `set_lock`, `clear_lock`, `toggle_authored`), map fields `pins.authored`, `locks`, `solver.stages`, `size.scale_m`; `PUPPET_PRESET=puppet` for the tests. Example map: `code\maps\rigify__biped_light__authored_example.json`.
- Preset `puppet`: every mouse move is solved in stages. Stage 1: limbs and head free, trunk frozen (clavicles and neck, spine, hips, body position). Only if the drag or a pin is still missed by more than 0.0011 H (drag) or 0.00054 H (pins), the next stage frees the clavicles and neck, then the spine, then the hips and the body position. Free parts are held in place in the room by a world position spring of weight `spring` x mass fraction (spring 1 = one thirtieth of the drag weight 30, summed over the body); the dragged limb carries no spring. Default `spring = 1`.
- Four switches per joint, usable together and on several joints: PIN location (the point stays where it is at press; any joint, or `along` a bone), PIN rotation (the joint keeps its world orientation; works alone), LOCK stop (the solve does not reach past the joint seen from the dragged joint; if the drag is below the lock, everything outside it and the body position are frozen), LOCK rotation (this joint does not bend). A pin on a joint listed in the map's `pins.orient` holds the position only; the orientation comes from a `rot` or `both` pin, or from a part pin (as before).
- Pins and locks in the map and in the session: authored entries, off by default, switched with `toggle_authored(id, on)` at press or in the middle of a drag. Test (`scripts\s2_run.py api`, files `results\s2_{rigify,plain}\t1\s2_*_api.json`): all authored entries off = no entries (0.0 mm); entries switched on in the map = the same pins and locks given explicitly ({{n:api_map}} mm); toggled at press ({{n:api_press}} mm); toggled in the middle of a drag: works ({{n:api_mid}} mm from the run without, the neck lock freezes `head`).

## 4.2 How it was measured

`scripts\s2_run.py` (inside Bforartists, headless): the scenarios S1 to S8, N1 to N10 and the lock cases E1 to E5 (plus E2b, E4b) of the pins review with its targets (ported from its `rv_scen.py` and `rv_locks.py`, written against short joint names so one definition runs on both rigs). Each drag: start from the rest pose (S8: from the pose the last drag left), 40 smooth mouse moves; every move is solved (`DragSession.move`), written to the controls and evaluated (`write_step`); release = the kit's fit. All numbers are measured on the rig (`joint_world`), not on the puppet. Plain biped: `A.blend` of the plain-chain test, map built from the bones alone (`scripts\plain5.py`, every deform bone a ball joint, no limits, root written with `translate.rotates`). Rigify: the Rigify light biped with its v3 map (limits, hold, spine share), FK mode. "Old solver" = `press_e+` (same numbers as the default `press_e`). The pictures are drawn from the evaluated rig mesh (`caps_*.npz`) by `scripts\draw5.py`.

The old solver's plain-biped numbers match the pins review's "limits off" numbers (S1: head {{n:plain_s1_head_old}} mm, as in the review), so the harness reproduces the earlier measurements.

## 4.3 Scenario results

Rigify light biped (old / puppet). Result file `results\s2_rigify\main\s2_rigify_{S,N}.json`, summary `results\SUMMARY_STAGE2_main.json`:

{{T:s2_rigify}}

Plain biped (old / puppet). `results\s2_plain\main\s2_plain_{S,N}.json`:

{{T:s2_plain}}

"Target miss" = distance of the dragged point from the target on the rig, worst over the targets of the scenario (S5, S2 and S1 T2 contain targets no solver can reach with the pins fixed). "Limit used" = the largest share of a joint limit (hinge range or box) in the end pose; "joints at a limit" = joints at 98 % or more of a limit, summed over the targets. The plain biped has no limits. Time per step = one mouse move: solve, write to the controls, one dependency update.

{{T:s2_timing_rigify}}

{{T:s2_timing_plain}}

## 4.4 Lock cases

Largest difference of the end pose (any joint, any drag of the case, mm, measured on the rig) of each kind against "no pin or lock" and against PIN rotation, `results\s2_{rigify,plain}\joints\s2_*_E.json`, summary `results\SUMMARY_E.json`. Rigify:

{{T:e_rigify}}

Plain biped:

{{T:e_plain}}

Pin along a bone (E4b drag, left foot pinned fully), Rigify and plain:

{{T:along_rigify}}

{{T:along_plain}}

Reading: in the old solver LOCK rotation, LOCK stop and both change a part with no task by 0 mm (E2, E4), as the pins review found: the old solver carries a free part rigidly, so a lock has nothing to cut. In `puppet` the same locks change the pose (E2: up to {{n:e2}} mm), because free parts lag. A pin on the ball of the foot at t=1 equals the toe-joint pin. The pin at t=0.5 (middle of the foot bone) differs: it is a different point.

## 4.5 Known side effects, measured

{{T:floating}}

- **Floating arms (N10, nothing pinned, hips pulled down 300 mm).** Old: everything moves 300 mm together (the right hand tip too). `puppet`: the hips move {{n:n10hips}} mm and the right hand tip only {{n:n10hand}} mm on Rigify ({{n:n10handp}} mm on the plain biped): the free arm keeps its place in the room, so relative to the body it rises. The target is missed by {{n:n10miss}} mm (Rigify) because the body is held back by the springs.
- **Lean, not a leg swing (S6, N5).** With nothing pinned, old: the doll pivots on its hips (S6 T2 Rigify: feet {{n:s6old_feet}} mm, head {{n:s6old_head}} mm). `puppet`: the chest leans ({{n:s6pup_chest}} mm), the feet move {{n:s6pup_feet}} mm and the head {{n:s6pup_head}} mm. A kick (N5) moves nothing but the kicking leg ({{n:n5old}} mm of free parts before, 0 after on Rigify).
- **Time.** See the timing tables above. The solver alone is {{n:solve_p}} ms median, {{n:solve_pw}} ms worst against {{n:solve_o}} and {{n:solve_ow}} ms for the old one (Rigify). Up to four solves per move (one per stage) explain it.
- **Spring strength** (one number, default 1; 0.3, 1 and 3 run on S1, S3, S5, S6, N10; `results\s2_*\sp03` and `sp3`):

{{T:spring}}

  Stronger springs mean a calmer body and a larger miss when nothing is pinned (S6 and N10). The value 1 sits in the middle; it was fixed by the pins review before these runs, not tuned here.

## 4.6 The stage 1 safety tests again, with `puppet` on Rigify

`PUPPET_PRESET=puppet` on the final code, compared with the default solver on the final code (`results\KIT_COMPARE_final_puppet.json`; files `results\puppet_rig_*` and `results\final_rig_*`):

{{T:kit_final_puppet}}

(`fit`, `hold`, `roundtrip` show as missing: they were not run with `puppet`.)

- A press with no movement writes nothing: `touch` (343 starts x 22 grabs) 0 numbers differ and the worst mesh change is {{n:touch_p}} mm. Keyed animation stays untouched: `touchkeys` (36 rows) and `repeat` (5 rows, 50 touches each): 0 numbers differ, 0.0 mm. 
- `dragkeys`, `smalldrag`, `newcurve`, `keep` differ because `puppet` writes other controls for the same drag (different solution, not damage): `newcurve` frames at or beyond the neighbouring keys changed {{n:nc_p}} mm; `smalldrag`: a touch and a 0.001 mm press change 0 controls ({{n:sd_p0}}).
- `quatkeys` with `puppet`: the same single failing row as with the default solver, the exactly 360 degree key (length 0).
- `pinned` (686 rows): median target miss for hand drags {{n:pin_h_med}} mm against {{n:pin_h_med_old}} mm with the default solver, for hips drags {{n:pin_hi_med}} against {{n:pin_hi_med_old}} mm; rows where `puppet` misses by more than 5 mm more than the default: hand {{n:pin_h_w}}, hips {{n:pin_hi_w}} (hips: IK targets moved up, combined poses: up to 87.5 mm); where it is better by more than 5 mm: hand {{n:pin_h_b}}. Worst pinned-foot move: {{n:pin_pw_old}} mm default, {{n:pin_pw}} mm with `puppet` (the clamped read of a knee turned 200 degrees, a documented limit, in both).

# 5. Picture files

`pictures\` holds 50 sheets, 1600 px wide, each under 400 KB ({{n:pic_max}} KB the largest): `rigify_S1..S8.png`, `rigify_N1..N10.png`, `rigify_E1.png`, `E2`, `E2b`, `E3`, `E4`, `E4b`, `E5` and the same with `plain_` in front. Drawn from the evaluated rig mesh after the write-back. Viewed and corrected: the layout (front above, side below, captions under each column, one legend) was checked on `plain_S1`, `plain_E1`, `rigify_E4b` and `rigify_S5`; the first drawing had no problems that needed a fix beyond the layout of the caption block. The side view is narrow, which leaves white space; the pictures stay readable. Not every one of the 50 sheets was inspected by eye.

# 6. What is still open

- (c) A 0.1 mm drag still changes and keys {{n:sd01_v5}} controls (median, max {{n:sd01_v5_max}}). A tolerance relative to the lever arm of each control would be needed; not built.
- An exact 360 degree quaternion key pair (curve length 0) still fails ({{n:rc360}} mm on Rig Creator, 772 mm on Rigify).
- Partly overridden controls (switch between 0 and 1) are still written, with the gain applied to the change since press: CloudRig `mid05`: hidden turn 6.9 deg.
- Bezier auto handles of the neighbouring keys still change frames beyond the neighbouring keys (up to {{n:dk_v5}} mm in `dragkeys`; 0 with linear keys).
- Stage 2: the free arms float (N10); S5 (hands and feet pinned) and N4, N7, N8 hit the reach limits of every solver (miss 10 to 96 mm); a floor for location pins on the feet is not built; the cost is 2 to 4 times the time per step; per-joint spring overrides are not built; the modal operator (`drag_op.py`) was not changed to pass pins and locks.
- Documented, not fixed (item g): clamped reads and copied joint limits, an IK target beyond reach, an in-between IK/FK switch, flips, a body turned within 8 degrees of 180.

# 7. What got worse

Stage 1:
- Pinned feet move up to {{n:pin_inc}} mm more than in 4.1 in the pinned test (the restore of sub-tolerance changes). No row more than 0.05 mm worse in miss or pinned move.
- CloudRig map LIKOR at the in-between switch value 0.5: {{n:L_worse_41}} rows worse by more than 0.5 mm, the largest {{n:L_worse_41_max}} mm (hand drag). Against v3 map T: {{n:T_worse_v3}} rows worse by more than 0.5 mm, largest {{n:T_worse_v3_max}} mm.
- More keys when a control with no curve is dragged in an animated action: 414 against 158 keys (bracket keys).
- Time of `release` and of the write was not measured separately in stage 1 (not checked).

Stage 2 (`puppet` against the old solver):
- Time per step: {{n:tpm}} against {{n:tom}} ms median, {{n:tpw}} against {{n:tow}} ms worst (Rigify); plain biped {{n:tpm_pl}} against {{n:tom_pl}} ms, worst {{n:tpw_pl}} against {{n:tow_pl}} ms.
- Target miss larger where the old solver was exact: N10 {{n:n10miss}} mm (old 0.0), N1 Rigify {{n:n1miss}} mm (old 0.2), N2 0.6 (old 0.04), S6 plain 3.2 mm (old 1.0), N1 plain 1.9 (old 0.1).
- Free arms float when the body drops (N10).
- Rigify N6: the largest free-part move is 142 mm against 131 mm (head 99 against 131 mm).
- In the stage 1 `pinned` test, hips drags from IK-target-moved and combined starts: `puppet` misses by up to 87.5 mm more (4 rows); hand drags from keyed quaternion starts up to 27 mm more (11 rows).
- The tuned-after-looking caveat of the spring value 1 (chosen by the pins review after seeing 0.3, 1, 3).

# 8. Not tested

IK mode through the rig with `puppet` (all stage 2 runs are FK mode on Rigify); any rig other than the plain biped and the Rigify light biped in stage 2; the modal operator, a real mouse, undo, auto key, NLA in a window; stage 1 on Rigify beyond the kit tests (CloudRig and Rig Creator were run with the harnesses named above; ARP and Mixamo only with `touchkeys`, and Mixamo with `smalldrag`); the flipped limbs, clamped reads, IK reach and 180 degree cases (item g); live lengths; floor and gravity; whether an animator prefers the `puppet` look (not asked); the drift and magnet tests with `puppet`; the pictures were not all inspected by eye.

# 9. Files

- `code_stage1\`, `code\` (+ `FREEZE.txt`), `TEST_INSTRUCTIONS.md`, `MAP_GUIDE.md`, this report.
- `scripts\`: `s2_run.py`, `scen5.py`, `plain5.py`, `draw5.py`, `notes5.json`, `rv_cloud.py` (copy of the CloudRig review harness), `f_root.py`, summary scripts `summ1.py`, `summ_cloud.py`, `summ_s2.py`, `summ_e.py`, `summ_extra.py`, `cmp_kits.py`, `make_tables.py`, `assemble_report.py`, `mark_v5.py`, `v5marks.py`. Run scripts: `run_t.sh`, `run_h.sh`, `run_cloud.sh`, `run_s2.sh`, `batch*.txt`.
- `results\`: stage 1 `{v3,v4_1,v5}_rig_*`, `cloudrig\`, `rc*`, `*_touchkeys`, `*_smalldrag`, `f_root\`, `*_check`; stage 2 `s2_rigify\`, `s2_plain\` (`main`, `joints`, `sp03`, `sp3`, `t1`), `puppet_rig_*`, `final_rig_*`, `finalrc_*`; summaries `SUMMARY_*.json`, `KIT_COMPARE_*.json`; `_superseded_prefinal\` = earlier stage 2 runs before the last code change (the pin-orientation fix and the final marking), kept, not used.
- `logs\`: one log per run.
