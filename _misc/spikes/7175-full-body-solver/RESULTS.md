# Spike 7175: full body posing with pins, feasibility numbers

Throwaway research spike. Every number below is produced by the scripts in this folder (`run_all.ps1`, which also writes this file). Headless, no drawing, no GPU. Exit codes of the run that made this report: `{"a1_make_rig.py": 0, "a2_rig_cost.py": 0, "b0_skeleton.py": 0, "b_run.py": 0, "c_writeback.py": 0}`.

## Headline numbers

| what | value |
|---|---|
| rig update, no mesh (706 bones, 533 constraints, 198 drivers) | median 2.62 ms (medians over the tested controls: 2.58 to 2.69); p95 3.20 to 3.67 ms (range of the per-control p95s; the largest is 3.67) |
| rig update with 100k / 500k vertex stand-in mesh | 3.74 / 6.15 ms median |
| solver M2 (damped least squares, Levenberg-Marquardt, numpy) | median 2.6 ms (small moves) to 6.3 ms (D2/D5); p95 up to 7.2 ms; with python loops instead of numpy about 6.0x slower |
| full step, one rig update, no mesh (D1 / D3 / D5) | median 5.8 / 5.9 / 7.9 ms = 171 / 171 / 126 steps/s |
| full step, one rig update, 100k mesh (D1 / D3 / D5) | median 6.7 / 6.8 / 8.5 ms = 149 / 147 / 118 steps/s; p95 10.9 / 8.3 / 11.5 ms |
| fixed headless cost per step with one update (rig + 100k mesh evaluation + writing 21 controls) | 3.6 ms (without mesh 2.8 ms) |
| pinned feet after write-back (DEF- bones), D1 / D3 / D5 | mean 0.007 / 0.047 / 0.013 mm, max 0.013 / 0.073 / 0.028 mm |
| dragged hand D1 after write-back vs target | mean 0.19 mm, max 0.37 mm |
| pinned hands D5 after write-back | mean 0.0039 mm, max 0.0129 mm |
| worst ORG joint vs the solver result (all 20 joints, all steps, D1 D3 D4 D5 D6) | max 0.0008 mm |
| predicted vs evaluated parent frames (spine, spine3, neck, head), all fk1 runs | max 0.00004 degrees |


Short verdict: in these headless tests the approach works. Pins plus a drag solve in a few ms, the result lands on the Rigify controls within hundredths of a millimetre (feet) to a few tenths (dragged hand) with one rig update per step, and nothing is added to the rig. It is not shown to be feasible in a real viewport session (see "What was not measured"). Targets far beyond whole-body reach (D2) still degrade the solver (see the damping table).

## Machine and build

| item | value |
|---|---|
| CPU (from the OS) | AMD Ryzen 9 7950X 16-Core Processor |
| logical CPUs (as reported by python `os.cpu_count()`) | 16 |
| OS | Windows-11-10.0.26320-SP0 |
| build used | C:\3D_Stuff\bfa_build_windows_Release_x64_vc17_Release\bin\bforartists.exe |
| version | 5.4.0 Alpha (hash eee8ff2b189a) |
| python / numpy in the build | 3.13.13 / 2.3.4 |
| Rigify | classic add-on 'rigify' in scripts/addons_core, enabled via addon_utils.enable('rigify', default_set=True) |
| Lite build needed? | No, the Release build started fine. |


## Phase A. The rig itself (the ceiling)

Meta-rig `armature_human_metarig_add`, then `bpy.ops.pose.rigify_generate()` (took 3.7 s). Saved as `rig.blend`. `default_set=False` in `addon_utils.enable` fails (the add-on reads its own preferences entry on register); `default_set=True` works in a `--factory-startup` session (nothing is saved).

| count | value |
|---|---|
| bones total | 706 |
| deform bones (DEF-) | 160 |
| control bones (not deform, not ORG/MCH/DEF) | 220 |
| ORG bones | 159 |
| MCH bones | 167 |
| bone constraints | 533 |
| drivers (object + armature data) | 198 |
| bone collections | 23 |


### Cost of one pose update (`view_layer.update()`, 300 repetitions, no mesh)

| what changes | median ms | mean ms | p95 ms | max ms |
|---|---|---|---|---|
| no_change | 0.00 | 0.00 | 0.00 | 0.02 |
| torso_move | 2.62 | 2.66 | 3.33 | 4.09 |
| hand_ik_R_move_IK_mode | 2.58 | 2.61 | 3.20 | 4.47 |
| upper_arm_fk_R_rot_FK_mode | 2.60 | 2.64 | 3.25 | 4.61 |
| 17_controls_FK_mode | 2.69 | 2.77 | 3.67 | 7.14 |


The cost is the same whatever control changes, even a single FK bone: the whole rig is re-evaluated, so this is a fixed price per update. The p95s differ per control; the headline gives their range.

### With a skinned stand-in mesh (Armature modifier, 3 influences per vertex, 160 vertex groups)

Per step: change the controls, then `evaluated_depsgraph_get()` and touch `obj.evaluated_get(dg).data`. The last column also copies all evaluated vertex positions into numpy with `foreach_get`.

| vertices | torso move: median ms | p95 ms | 17 FK controls: median ms | p95 ms | 17 controls + foreach_get co: median ms | check: max vertex shift (m) after a test rotation |
|---|---|---|---|---|---|---|
| 20032 | 2.78 | 3.39 | 2.88 | 3.61 | 3.39 | 0.528 |
| 99976 | 3.57 | 4.63 | 3.74 | 5.16 | 5.95 | 0.528 |
| 499960 | 5.93 | 6.93 | 6.15 | 7.29 | 18.72 | 0.528 |


Headless numbers exclude drawing (viewport, GPU upload, overlays, redraw). The rig and mesh work is multi-threaded, so a weaker machine will be slower. The stand-in mesh is 8-sided tubes around the 160 DEF bones, not a real character.

## Phase B. The solver on a reduced skeleton

Reduced skeleton: 27 nodes (20 with rotation; hands are locked to the forearm), 51 degrees of freedom for the least-squares method. Positions come from the generated rig's ORG- bones in rest pose. This table is the guessed rig description (`MAPPING` in `b0_skeleton.py`):

| node | rest position from | control named in the mapping |
|---|---|---|
| hips | ORG-spine | hips |
| spine1 | ORG-spine.001 | - |
| spine2 | ORG-spine.002 | - |
| spine3 | ORG-spine.003 | chest |
| neck | ORG-spine.004 | neck |
| head | ORG-spine.006 | head |
| head_end | ORG-spine.006 | - |
| clav_L | ORG-shoulder.L | shoulder.L |
| uarm_L | ORG-upper_arm.L | upper_arm_fk.L |
| farm_L | ORG-forearm.L | forearm_fk.L |
| hand_L | ORG-hand.L | hand_fk.L |
| hand_end_L | ORG-hand.L | - |
| thigh_L | ORG-thigh.L | thigh_fk.L |
| shin_L | ORG-shin.L | shin_fk.L |
| foot_L | ORG-foot.L | foot_fk.L |
| toe_L | ORG-toe.L | toe_fk.L |
| toe_end_L | ORG-toe.L | - |
| clav_R | ORG-shoulder.R | shoulder.R |
| uarm_R | ORG-upper_arm.R | upper_arm_fk.R |
| farm_R | ORG-forearm.R | forearm_fk.R |
| hand_R | ORG-hand.R | hand_fk.R |
| hand_end_R | ORG-hand.R | - |
| thigh_R | ORG-thigh.R | thigh_fk.R |
| shin_R | ORG-shin.R | shin_fk.R |
| foot_R | ORG-foot.R | foot_fk.R |
| toe_R | ORG-toe.R | toe_fk.R |
| toe_end_R | ORG-toe.R | - |


In phase C the four spine nodes (hips, spine1, spine2, spine3) are written to `spine_fk`, `spine_fk.001`, `spine_fk.002`, `spine_fk.003` plus `torso` location. The hips/chest entries in the table are the first route of this spike, kept only as a comparison row.

Methods:

- **M1_PBD**: position based, Gauss-Seidel distance constraints (bone lengths, rigid pelvis and chest, spine and limb chord limits), pins are particles with zero inverse mass, the dragged joint is set to the target each iteration, a half-space rule keeps knees and elbows on their preferred side, rotations are extracted from positions afterwards. All M1 metrics below are taken on the forward kinematics of the extracted rotations (what would be written to a rig), not on the particles; particle numbers are shown where they differ. `loop` = python loops; `vec` = Jacobi version with numpy batches (needs about 3 times the iterations).
- **M2_DLS** (chosen setting): damped least squares on joint rotations, analytic Jacobian, pin weight 300, drag weight 3, weak pull to neutral pose 3e-3, joint limits by clamping the rotation vector in each joint's rest frame (elbow/knee hinge 0 to 150 degrees of bend), drag error clamped to 0.10 m per iteration, **Levenberg-Marquardt damping**: lambda starts at 0.01; a step that raises the cost is rejected and lambda multiplied by 4 (max 10); an accepted step divides it by 3 (min 0.01). At most 15 iterations (rejected steps count), convergence at a step below 1e-4. Warm start from the previous pose. `loop` = python loops per joint; `vec` = numpy batches (same arithmetic).
- Both: both feet are pinned as ankle plus toe position (so the foot direction is held). A third method was not built.

Joint limits are generic guesses, not anatomy. 300 steps per drag. Times are python/numpy in Blender's bundled Python, one thread.

### D1 hand arc, in reach

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 7.47 | 7.56 | 8.00 | 8.59 | 29.2 | 97% | 0.099 (particles 0.000) | 0.000 (particles 0.80) | 1.06 / 1.60 (300 steps) | - | 1.2 | 0 | 0 | 0 | 2.02 | 1.42 | 0 |
| M1_PBD_vec | 13.03 | 13.54 | 14.01 | 14.61 | 85.8 | 95% | 0.010 (particles 0.000) | 0.000 (particles 0.64) | 0.43 / 0.65 (300 steps) | - | 1.3 | 0 | 0 | 0 | 0.69 | 0.69 | 0 |
| M2_DLS_loop | 19.12 | 15.90 | 38.16 | 39.73 | 7.3 | 14% | 0.013 | 0.000 | 0.19 / 0.37 (300 steps) | - | 1.1 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.26 | 0.19 | 0 |
| M2_DLS_vec | 3.29 | 2.66 | 6.63 | 7.30 | 7.3 | 14% | 0.013 | 0.000 | 0.19 / 0.37 (300 steps) | - | 1.1 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.26 | 0.19 | 0 |


### D2 hand pulled far beyond reach (4x arm length) and back

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 7.70 | 7.67 | 8.16 | 10.21 | 29.7 | 98% | 7.096 (particles 0.000) | 0.000 (particles 2.76) | 0.69 / 1.47 (16 steps) | 13.2 | 8.3 | 0 | 24 | 1 | 104.93 | 65.35 | 10 |
| M1_PBD_vec | 13.55 | 13.68 | 14.26 | 15.05 | 88.7 | 99% | 10.300 (particles 0.000) | 0.000 (particles 2.52) | 0.89 / 1.74 (16 steps) | 18.0 | 8.8 | 0 | 202 | 1 | 89.18 | 32.67 | 7 |
| M2_DLS_loop | 30.37 | 37.45 | 38.81 | 40.62 | 11.9 | 55% | 2.047 | 0.000 | 0.00 / 0.01 (16 steps) | 40.5 | 9.3 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.93 | 0.68 | 0 |
| M2_DLS_vec | 5.24 | 6.28 | 6.97 | 7.56 | 11.9 | 55% | 2.047 | 0.000 | 0.00 / 0.01 (16 steps) | 40.5 | 9.3 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.93 | 0.68 | 0 |


### D3 hips down and sideways

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 6.74 | 7.29 | 8.07 | 8.43 | 24.4 | 47% | 0.728 (particles 0.000) | 0.000 (particles 0.52) | 0.28 / 0.77 (300 steps) | - | 2.2 | 0 | 0 | 0 | 1.37 | 1.37 | 0 |
| M1_PBD_vec | 12.02 | 13.41 | 14.03 | 14.59 | 77.6 | 93% | 2.048 (particles 0.000) | 0.000 (particles 0.26) | 0.15 / 0.36 (300 steps) | - | 2.4 | 0 | 0 | 0 | 1.42 | 1.42 | 0 |
| M2_DLS_loop | 15.21 | 17.86 | 23.74 | 38.35 | 5.8 | 0% | 0.102 | 0.000 | 5.83 / 11.53 (300 steps) | - | 6.6 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 1.52 | 1.49 | 0 |
| M2_DLS_vec | 2.59 | 2.95 | 4.37 | 6.66 | 5.8 | 0% | 0.102 | 0.000 | 5.83 / 11.53 (300 steps) | - | 6.6 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 1.52 | 1.49 | 0 |


### D4 0.1 mm hand steps

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 4.67 | 3.52 | 7.78 | 8.03 | 12.5 | 31% | 0.017 (particles 0.000) | 0.000 (particles 0.07) | 0.08 / 0.10 (108 steps) | 0.1 | 2.3 | 0 | 0 | 0 | 0.10 | 0.10 | 0 |
| M1_PBD_vec | 3.72 | 3.79 | 4.38 | 4.74 | 11.4 | 0% | 0.004 (particles 0.000) | 0.000 (particles 0.07) | 0.17 / 0.19 (108 steps) | 0.2 | 1.4 | 0 | 0 | 0 | 0.05 | 0.05 | 0 |
| M2_DLS_loop | 15.79 | 15.82 | 16.47 | 20.90 | 6.0 | 0% | 0.001 | 0.000 | 0.01 / 0.01 (108 steps) | 0.0 | 1.3 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.00 | 0.00 | 0 |
| M2_DLS_vec | 2.70 | 2.62 | 3.19 | 3.76 | 6.0 | 0% | 0.001 | 0.000 | 0.01 / 0.01 (108 steps) | 0.0 | 1.3 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 0.00 | 0.00 | 0 |


### D5 four pins (both feet, both hands), hips dragged

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 7.13 | 7.42 | 7.97 | 8.81 | 27.2 | 74% | 1.640 (particles 0.000) | 0.000 (particles 1.36) | 0.29 / 1.08 (300 steps) | - | 5.8 | 0 | 0 | 0 | 2.40 | 2.21 | 0 |
| M1_PBD_vec | 12.09 | 13.43 | 14.00 | 14.47 | 78.1 | 95% | 1.361 (particles 0.000) | 0.000 (particles 0.60) | 0.13 / 0.36 (300 steps) | - | 2.0 | 0 | 0 | 0 | 1.97 | 1.95 | 0 |
| M2_DLS_loop | 28.52 | 24.76 | 39.06 | 40.34 | 11.0 | 30% | 0.044 | 0.000 | 3.75 / 8.95 (300 steps) | - | 11.9 | 1 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 4.54 | 0.82 | 0 |
| M2_DLS_vec | 5.02 | 4.48 | 7.23 | 7.78 | 11.0 | 30% | 0.044 | 0.000 | 3.75 / 8.95 (300 steps) | - | 11.9 | 1 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 4.54 | 0.82 | 0 |


### D6 hysteresis from a non-rest pose (arc to a pose, excursion away and back)

| method | mean ms | median ms | p95 ms | max ms | mean iters | steps ending on the iteration cap | pin err max mm | bone length err max % | target err in reach: mean / max mm | target err out of reach: max mm | smoothness: max joint move / input move | jump steps | steps with backwards bend | bend sign changes | max joint angle change deg/step | p99 of per-step max angle change deg | angle jumps >30 deg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 7.49 | 7.57 | 8.08 | 8.69 | 29.3 | 97% | 4.035 (particles 0.000) | 0.000 (particles 1.25) | 1.62 / 3.05 (163 steps) | 4.5 | 2.4 | 0 | 0 | 0 | 9.59 | 8.25 | 0 |
| M1_PBD_vec | 13.05 | 13.54 | 14.08 | 14.71 | 85.7 | 95% | 6.925 (particles 0.000) | 0.000 (particles 1.07) | 0.59 / 1.17 (163 steps) | 5.7 | 2.3 | 0 | 0 | 0 | 12.86 | 8.30 | 0 |
| M2_DLS_loop | 26.52 | 21.13 | 38.78 | 40.59 | 10.3 | 39% | 0.059 | 0.000 | 0.25 / 0.41 (163 steps) | 2.7 | 2.5 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 2.02 | 1.64 | 0 |
| M2_DLS_vec | 4.58 | 3.89 | 6.96 | 7.27 | 10.3 | 39% | 0.059 | 0.000 | 0.25 / 0.41 (163 steps) | 2.7 | 2.5 | 0 | n/a: true by construction (hinge clamp) | n/a: true by construction (hinge clamp) | 2.02 | 1.64 | 0 |


Smoothness: largest single-joint position change in a step divided by the input step (input steps below 1 mm count as 1 mm, 0.1 mm for D4). A jump is a ratio over 10 with more than 5 mm of motion. "In reach" for D1/D2/D4/D6 = target within the arm length of the rest shoulder; D3/D5 = within leg reach of both pinned ankles. "Steps ending on the iteration cap" = the solver stopped at its cap (15 for M2, 30 for M1) instead of meeting its convergence test; M1's loop rarely meets its test because the head and posture pulls always move something. For M2 the backwards-bend and bend-sign detectors cannot fire (the hinge is clamped to 0 to 150 degrees of bend), so they are not a measured pass; the per-step angle statistics are the real smoothness evidence. M1's angle numbers come from its extracted rotations.

### Hysteresis (same target twice)

D2: first and last step have the same target and start/end at rest. D6: the pose reached at step 98 (a non-rest pose) is compared with the pose after an excursion away and back, at the same target (step 299).

| drag | method | largest joint position difference (mm) | dragged hand difference (mm) | largest joint angle difference (deg) |
|---|---|---|---|---|
| D2 | M1_PBD_loop | 1537.3 | 1.083 | 149.1 |
| D2 | M1_PBD_vec | 1565.9 | 1.354 | 150.3 |
| D2 | M2_DLS_loop | 3.6 | 0.002 | 1.0 |
| D2 | M2_DLS_vec | 3.6 | 0.002 | 1.0 |
| D2 | M2_vec_fixed_lam1e-3 | 0.6 | 0.000 | 0.2 |
| D2 | M2_vec_fixed_lam0.1 | 15.7 | 0.009 | 4.5 |
| D2 | M2_vec_LM_lam1e-3 | 0.6 | 0.000 | 0.2 |
| D6 | M1_PBD_loop | 474.2 | 0.492 | 154.5 |
| D6 | M1_PBD_vec | 306.9 | 0.316 | 152.1 |
| D6 | M2_DLS_loop | 43.8 | 0.157 | 11.6 |
| D6 | M2_DLS_vec | 43.8 | 0.157 | 11.6 |
| D6 | M2_vec_fixed_lam1e-3 | 0.9 | 0.100 | 0.2 |
| D6 | M2_vec_fixed_lam0.1 | 114.2 | 0.177 | 31.2 |
| D6 | M2_vec_LM_lam1e-3 | 41.5 | 0.173 | 11.3 |


### D4 sensitivity (0.1 mm input steps, hand output change per input change; 1.0 is ideal)

| method | hand out/in median | min | max | dead steps (<0.1) | jump steps (>10) | any joint out/in max | total hand move for 30 mm input (mm) |
|---|---|---|---|---|---|---|---|
| M1_PBD_loop | 0.990 | 0.463 | 1.611 | 0 | 0 | 2.299 | 29.85 |
| M1_PBD_vec | 0.997 | 0.442 | 1.059 | 0 | 0 | 1.413 | 29.73 |
| M2_DLS_loop | 0.999 | 0.997 | 0.999 | 0 | 0 | 1.278 | 29.87 |
| M2_DLS_vec | 0.999 | 0.997 | 0.999 | 0 | 0 | 1.278 | 29.87 |


### M2 damping: the over-reach remedy and its trade-off (all drags, numpy variants, same code)

The first version of M2 used a fixed lambda of 1e-3 and failed in D2 (a 2-cycle: pins give way, joints jump). Fixed lambda 0.1 holds the pins but settles slowly and shows more history (D6). The chosen Levenberg-Marquardt setting rejects steps that raise the cost. The 0.10 m target clamp is on in all rows.

| variant | drag | median ms | p95 ms | mean iters | steps on iteration cap | mean rejected steps | pin err max mm | target err in reach mean mm | jump steps | max deg/step | hysteresis max joint mm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M2_vec_fixed_lam1e-3 | D1 | 6.2 | 6.8 | 14.5 | 95% | 0.0 | 0.01 | 0.20 | 0 | 0.5 | - |
| M2_vec_fixed_lam1e-3 | D2 | 6.3 | 6.8 | 14.9 | 98% | 0.0 | 57.52 | 0.00 | 60 | 12.5 | 0.6 |
| M2_vec_fixed_lam1e-3 | D3 | 1.7 | 3.4 | 4.6 | 0% | 0.0 | 0.06 | 2.97 | 0 | 0.9 | - |
| M2_vec_fixed_lam1e-3 | D4 | 1.7 | 2.2 | 3.6 | 0% | 0.0 | 0.00 | 0.01 | 0 | 0.0 | - |
| M2_vec_fixed_lam1e-3 | D5 | 6.5 | 7.1 | 14.6 | 94% | 0.0 | 0.03 | 1.80 | 0 | 1.0 | - |
| M2_vec_fixed_lam1e-3 | D6 | 6.3 | 6.9 | 14.9 | 99% | 0.0 | 10.14 | 0.27 | 0 | 1.7 | 0.9 |
| M2_vec_fixed_lam0.1 | D1 | 6.2 | 6.9 | 14.1 | 93% | 0.0 | 0.01 | 0.20 | 0 | 0.3 | - |
| M2_vec_fixed_lam0.1 | D2 | 6.3 | 6.9 | 14.7 | 98% | 0.0 | 3.56 | 0.01 | 0 | 0.6 | 15.7 |
| M2_vec_fixed_lam0.1 | D3 | 4.6 | 6.7 | 11.0 | 34% | 0.0 | 0.06 | 3.01 | 0 | 0.9 | - |
| M2_vec_fixed_lam0.1 | D4 | 0.9 | 1.3 | 2.0 | 0% | 0.0 | 0.00 | 0.01 | 0 | 0.0 | - |
| M2_vec_fixed_lam0.1 | D5 | 6.5 | 7.1 | 14.9 | 99% | 0.0 | 0.03 | 1.84 | 0 | 0.8 | - |
| M2_vec_fixed_lam0.1 | D6 | 6.3 | 6.9 | 14.7 | 98% | 0.0 | 0.51 | 0.25 | 0 | 0.9 | 114.2 |
| M2_vec_LM_lam1e-3 | D1 | 3.8 | 6.9 | 10.7 | 38% | 4.3 | 0.01 | 0.20 | 0 | 0.4 | - |
| M2_vec_LM_lam1e-3 | D2 | 6.3 | 7.1 | 13.4 | 62% | 6.2 | 1.73 | 0.00 | 0 | 1.5 | 0.6 |
| M2_vec_LM_lam1e-3 | D3 | 3.8 | 5.4 | 7.6 | 1% | 4.9 | 0.10 | 5.82 | 1 | 1.8 | - |
| M2_vec_LM_lam1e-3 | D4 | 3.5 | 4.1 | 8.0 | 0% | 7.0 | 0.00 | 0.01 | 0 | 0.0 | - |
| M2_vec_LM_lam1e-3 | D5 | 5.8 | 7.2 | 12.6 | 32% | 6.9 | 0.04 | 3.83 | 1 | 9.6 | - |
| M2_vec_LM_lam1e-3 | D6 | 6.3 | 7.0 | 12.8 | 52% | 6.3 | 0.12 | 0.26 | 0 | 1.6 | 41.5 |
| M2_DLS_vec | D1 | 2.7 | 6.6 | 7.3 | 14% | 3.8 | 0.01 | 0.19 | 0 | 0.3 | - |
| M2_DLS_vec | D2 | 6.3 | 7.0 | 11.9 | 55% | 4.8 | 2.05 | 0.00 | 0 | 0.9 | 3.6 |
| M2_DLS_vec | D3 | 3.0 | 4.4 | 5.8 | 0% | 3.7 | 0.10 | 5.83 | 0 | 1.5 | - |
| M2_DLS_vec | D4 | 2.6 | 3.2 | 6.0 | 0% | 4.9 | 0.00 | 0.01 | 0 | 0.0 | - |
| M2_DLS_vec | D5 | 4.5 | 7.2 | 11.0 | 30% | 5.4 | 0.04 | 3.75 | 1 | 4.5 | - |
| M2_DLS_vec | D6 | 3.9 | 7.0 | 10.3 | 39% | 5.2 | 0.06 | 0.25 | 0 | 2.0 | 43.8 |


### Python overhead

| measurement | value |
|---|---|
| M2 median ms, D1: loops / numpy batches | 15.9 / 2.7 |
| M2 median ms, D4 (few iterations): loops / numpy | 15.8 / 2.6 |
| M1 median ms, D1: loops / numpy (Jacobi) | 7.6 / 13.5 |
| forward kinematics 27 nodes: loops / level batches (ms) | 0.949 / 0.093 |
| M1 loop: constraint core / rotation extraction (median ms, D1) | 5.35 / 0.96 |
| loop vs numpy result difference, M2 (largest joint position difference, mm) | max 1.3e-10 (per drag: D1 1.9e-11, D2 1.3e-10, D3 0.0e+00, D4 1.6e-12, D5 5.6e-11, D6 7.6e-11) |
| loop vs numpy result difference, M1 (mm; different algorithm, Gauss-Seidel vs Jacobi) | 328 |


The M2 loop and numpy versions do the same arithmetic in a different order, so they differ by floating point noise; an accept/reject decision in the LM loop can amplify that, hence the per-drag numbers instead of one bound. Numpy batching sped up M2 about 6.0x. It did not help M1 (Jacobi needs about 3x the iterations; small-array numpy calls cost more than a short loop).

### Estimate of a native C++ solver (ESTIMATE from operation counts, not measured)

M2 per iteration: forward kinematics of 27 nodes (about 3k flops), Jacobian for up to 5 tasks over 20 joints (about 1.5k), J^T J for 51 columns and 15 rows (about 40k), a 51x51 solve (about 45k), update and clamping (about 3k), plus one more forward kinematics for the LM cost check (about 3k): roughly 95k flops. At up to 15 iterations about 1.4 Mflop. A scalar fixed-size C++ implementation at 2 to 5 Gflop/s effective takes about 0.3 to 0.7 ms; allow 2x for cache and branching: **estimate 0.3 to 1.5 ms per step** for M2. M1: about 60 constraints x 30 flops x 30 iterations, **estimate 0.05 to 0.2 ms**. Both are far below the measured numpy times. Real numbers need a prototype.

## Phase C. Writing back to the real rig

**Main route (`fk1`, one rig update per step).** The generated rig has a four-segment FK spine (`spine_fk.001`, `spine_fk`, `spine_fk.002`, `spine_fk.003`) that pivots at the torso pivot; with `hips` and `chest` left at rest it is a plain FK chain that matches the reduced skeleton. Per step the script writes `torso` location (so the torso pivot lands on the solver's spine2), the four `spine_fk` rotations, `neck`, `head`, `shoulder.L/R`, and the FK arm and leg chains (21 bones; plain quaternions, or Euler for the YXZ shoulder controls). Local values come from rest matrices (`B = Rb_rest^T Rp_rest Rp_pose^T R_target`), so there is no update between parent and child.

The parent frames that are not plain parent chains are **predicted, not read**: `ORG-spine` and `ORG-spine.003` follow `spine_fk` and `spine_fk.003` through helper bones that only copy scale; `MCH-ROT-neck` is the parent frame blended with the torso rotation at the influence of its Copy Rotation constraint (here 0.50, driven by `neck_follow` = 0.50); `MCH-ROT-head` the same at influence 1.00 (`head_follow` = 0.00). The torso is only translated, so its rotation is the rest rotation. The influences are read once from the rig. After each update the prediction is compared with the evaluated frames (table below).

**State change:** the write sets the four limbs to FK (`IK_FK` = 1.0 on `upper_arm_parent.L/R` and `thigh_parent.L/R`). That is a change an animator would see; switching a posed limb from IK to FK without snapping would pop, and this was only done at the rest pose. `reset_pose` in the script leaves `IK_FK` at FK; `c_writeback.py` restores the original values and the rest pose at its end, and the 'nothing added' check is made after that.

**Comparison routes:** `fk2` = the same targets, but with an update after the spine write and the parent frames read from the evaluated rig (the two-update form). `hipschest2` = the first route of this spike (hips and chest controls, two updates); it left the upper body about 30 mm off on average in D1, a write-back problem, not a Rigify limitation.

Errors are read from DEF- bone heads (feet, wrists, pelvis) and ORG- bone heads (all joints) after the final update. At rest the DEF- heads agree with the reduced skeleton within 0.0002 mm.

| solver | route | drag | mesh | step total median ms | p95 ms | steps/s (median) | solve ms | update 1 ms | final update ms | write ms (both stages) | feet err mean / max mm | dragged joint err vs target mean / max mm | pinned hands err mean / max mm (D5) | worst ORG joint vs solver mean / max mm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M2 | fk1 (main, 1 update) | D1 | no mesh | 5.83 | 9.81 | 171 | 2.93 | 0.00 | 2.49 | 0.32 | 0.007 / 0.013 | 0.19 / 0.37 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D2 | no mesh | 9.46 | 10.81 | 106 | 6.60 | 0.00 | 2.68 | 0.32 | 0.122 / 0.880 | 4.34 / 40.54 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D3 | no mesh | 5.85 | 7.57 | 171 | 3.17 | 0.00 | 2.50 | 0.32 | 0.047 / 0.073 | 5.83 / 11.53 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D4 | no mesh | 5.74 | 6.57 | 174 | 2.87 | 0.00 | 2.48 | 0.32 | 0.001 / 0.001 | 0.02 / 0.03 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D5 | no mesh | 7.95 | 10.56 | 126 | 4.86 | 0.00 | 2.50 | 0.32 | 0.013 / 0.028 | 3.75 / 8.95 | 0.0039 / 0.0129 | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D6 | no mesh | 7.17 | 10.57 | 139 | 4.04 | 0.00 | 2.57 | 0.33 | 0.016 / 0.049 | 0.58 / 2.69 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D1 | 100k mesh | 6.72 | 10.95 | 149 | 2.95 | 0.00 | 3.31 | 0.33 | 0.007 / 0.013 | 0.19 / 0.37 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D3 | 100k mesh | 6.82 | 8.32 | 147 | 3.20 | 0.00 | 3.30 | 0.33 | 0.047 / 0.073 | 5.83 / 11.53 | - | 0.000 / 0.001 |
| M2 | fk1 (main, 1 update) | D5 | 100k mesh | 8.48 | 11.53 | 118 | 4.77 | 0.00 | 3.35 | 0.33 | 0.013 / 0.028 | 3.75 / 8.95 | 0.0039 / 0.0129 | 0.000 / 0.001 |
| M2 | fk2 (comparison, 2 updates) | D1 | no mesh | 9.03 | 13.16 | 111 | 3.04 | 2.77 | 2.68 | 0.37 | 0.007 / 0.013 | 0.19 / 0.37 | - | 0.000 / 0.001 |
| M2 | fk2 (comparison, 2 updates) | D3 | no mesh | 8.91 | 11.38 | 112 | 3.26 | 2.78 | 2.65 | 0.37 | 0.047 / 0.073 | 5.83 / 11.53 | - | 0.000 / 0.000 |
| M2 | fk2 (comparison, 2 updates) | D5 | no mesh | 10.94 | 13.90 | 91 | 4.91 | 2.73 | 2.69 | 0.36 | 0.013 / 0.028 | 3.75 / 8.95 | 0.0039 / 0.0129 | 0.000 / 0.001 |
| M2 | fk2 (comparison, 2 updates) | D1 | 100k mesh | 10.90 | 15.41 | 92 | 3.12 | 3.60 | 3.50 | 0.38 | 0.007 / 0.013 | 0.19 / 0.37 | - | 0.000 / 0.001 |
| M2 | hips+chest (first route, comparison, 2 updates) | D1 | no mesh | 9.10 | 13.54 | 110 | 3.06 | 2.82 | 2.70 | 0.30 | 0.007 / 0.012 | 30.19 / 56.74 | - | 30.165 / 56.697 |
| M2 | hips+chest (first route, comparison, 2 updates) | D5 | no mesh | 10.97 | 13.73 | 91 | 4.90 | 2.75 | 2.71 | 0.29 | 0.013 / 0.028 | 3.75 / 8.95 | 33.6263 / 53.7184 | 33.626 / 53.718 |
| M1 | fk1 (main, 1 update) | D1 | no mesh | 10.61 | 11.60 | 94 | 7.65 | 0.00 | 2.56 | 0.32 | 0.020 / 0.099 | 1.06 / 1.60 | - | 0.000 / 0.001 |
| M1 | fk1 (main, 1 update) | D3 | no mesh | 10.22 | 11.24 | 98 | 7.35 | 0.00 | 2.54 | 0.32 | 0.273 / 0.728 | 0.28 / 0.77 | - | 0.000 / 0.001 |


Step total = solve + write + updates (+ mesh evaluation where present), measured with `perf_counter` around the step, without the read-back used for the error numbers. With a mesh present every update evaluates the mesh. In D2 the target is out of whole-body reach, so its dragged-joint and feet errors are the solver's, not the write-back's (the worst ORG joint error shows the write-back still reproduces the solver exactly). The solver is M2 unless labelled M1.

### Predicted vs evaluated parent frames (route fk1; angle between the predicted and the evaluated rotation, degrees)

| drag | ORG-spine mean / max | ORG-spine.003 mean / max | MCH-ROT-neck mean / max | MCH-ROT-head mean / max |
|---|---|---|---|---|
| D1 | 0.00001 / 0.00002 | 0.00001 / 0.00002 | 0.00000 / 0.00001 | 0.00000 / 0.00000 |
| D2 | 0.00001 / 0.00002 | 0.00001 / 0.00004 | 0.00000 / 0.00002 | 0.00000 / 0.00000 |
| D3 | 0.00000 / 0.00002 | 0.00001 / 0.00002 | 0.00000 / 0.00001 | 0.00000 / 0.00000 |
| D4 | 0.00001 / 0.00002 | 0.00001 / 0.00002 | 0.00000 / 0.00001 | 0.00000 / 0.00000 |
| D5 | 0.00001 / 0.00002 | 0.00001 / 0.00002 | 0.00000 / 0.00001 | 0.00000 / 0.00000 |
| D6 | 0.00001 / 0.00002 | 0.00001 / 0.00002 | 0.00001 / 0.00002 | 0.00000 / 0.00000 |


Tested only with `neck_follow` = 0.50 and `head_follow` = 0.00 (defaults); other follow settings change the influences, which are read from the rig once, but this was not tested.

### Nothing added

Before: 706 bones, 533 constraints, 198 drivers. After: 706 bones, 533 constraints, 198 drivers. Bone names, custom property key sets on every pose bone, object and armature custom properties, bone collections: identical (`True`). Only values changed during the run. `IK_FK` before {"upper_arm_parent.L": 0.0, "upper_arm_parent.R": 0.0, "thigh_parent.L": 0.0, "thigh_parent.R": 0.0}, after restore {"upper_arm_parent.L": 0.0, "upper_arm_parent.R": 0.0, "thigh_parent.L": 0.0, "thigh_parent.R": 0.0}. Nothing saved.

## Conclusions

### What worked

- Rigify is a classic add-on in this build; it enables and generates headless. The generated rig is driven by plain rotations and a torso location on its own FK controls. Nothing is added to it.

- Writing the four-joint spine to the rig's own `spine_fk` chain: all 20 ORG joints land within 0.0008 mm of the solver result in every drag except D2, the feet within 0.073 mm, the D1 dragged hand 0.19 mm mean / 0.37 mm max, the D5 pinned hands 0.0039 mm mean. The first route (hips + chest) had the upper body 30 mm off on average in D1, so the trunk is not the wall.

- One rig update per step is enough: the spine, neck and head parent frames are predictable from rest matrices and the two copy-rotation constraints to 0.00004 degrees (max over all runs). The two-update form gives the same errors and costs one more update.

- M2 is proportional for 0.1 mm input (hand out/in 0.999 median, no dead or jumping steps) and keeps bone lengths exact by construction.

### What failed or is weak

- **Over-reach (D2) with M2.** With a fixed lambda of 1e-3 the pins gave way up to 58 mm and 60 steps jumped (up to 13 degrees per step). Fixed lambda 0.1 holds the pins (3.6 mm) but D3 slows from 1.7 to 4.6 ms and D6 history is 114 mm. The chosen Levenberg-Marquardt setting: D2 pins 2.0 mm, 0 jump steps, up to 0.9 degrees per step; D3 3.0 ms; D6 history 44 mm (fixed 1e-3: 1 mm, fixed 0.1: 114 mm). Cost of the LM setting: the D3 hips-drag error rises from 3.0 to 5.8 mm mean and D5 has 1 jump step(s) (largest 4.5 degrees per step). The solver stops on the iteration cap in 14% / 55% of the steps of D1 / D2 (fixed 1e-3: 95% / 98%): it is a fixed-budget solver, not always a converged one.

- **History of the LM setting.** In D6 (non-rest) it ends 44 mm from where it was at the same target earlier, against 0.9 mm for fixed lambda 1e-3, but fixed 1e-3 lets the pins give way by 10 mm in that drag; LM is better on pins and worse on history there.

- **M1 (position based).** Measured on its extracted rotations (what would be written), M1 in D2 changes up to 105 degrees per step with 10 joint jumps over 30 degrees; D2 hysteresis 149 degrees / 1537 mm, D6 (non-rest) 474 mm. It has 24 steps with a backwards bend in D2 and a bone length error on its particles up to 2.8 %. Its extracted rotations differ from its particles by up to 24 mm over all drags. M1 is the weaker method and was not tuned.

- M2 trades target accuracy for posture in D3 (a few mm, set by the weak neutral-pose pull). Joint limits and weights are hand-tuned guesses on these six drags and may be overfitted.

- The first version of this report called the trunk the wall; that was a fault of the first write-back (hips + chest controls), now shown only as a comparison row.

### What binds, and a proposed speed target (PROPOSAL, derived from the numbers)

With one update per step the fixed headless cost (rig + 100k mesh evaluation + writing 21 controls) is **3.6 ms** (2.8 ms without the mesh). That, not the solver, is the floor: at 60 steps/s (16.7 ms) it leaves 13.1 ms for everything else, at 30 steps/s (33.3 ms) 29.7 ms. The numpy M2 takes 2.6 to 6.3 ms median (p95 up to 7.2 ms), so it already fits both budgets headless; measured full steps with the mesh are 6.7 to 8.5 ms median.

Proposal for a native solver: **at most 1 ms median and 2 ms p95 on this machine** (estimated 0.3 to 1.5 ms for M2 in C++, see above). That keeps the solver at or under a quarter of the fixed cost, so the budget at 60 steps/s goes to what is not measured here (drawing, undo, events). A native solver is not needed to reach 30 steps/s headless; it is needed to leave room at 60 steps/s, on slower machines and on heavier rigs.

### Could the best method take a collision later?

Yes, as one more constraint, with different effort per method. The best method here is M2 (damped least squares). A floor plane or a sphere/capsule against the body becomes one more task row that is only active while there is penetration: the row is the contact point's distance along the contact normal and its Jacobian uses the same formula already used for pins (axis cross (point minus joint) for the joints above the contact point), so the solver code stays the same and only the task list changes. The usual problems apply: the active set changes from step to step and can make the pose chatter at the activation boundary (a small margin and the damping help; the LM cost check has to include the contact rows), and capsule-capsule needs the closest points and their derivative each iteration. M1 takes a collision more naturally (project the particle out of the plane or capsule, one line in the constraint loop) but is the weaker method. Neither was built.

### What was not measured and could overturn "feasible"

- **Drawing and the real application loop:** viewport drawing, GPU upload and skinning, overlays, redraw, event handling, undo pushes, depsgraph notifiers. No real modal drag in a viewport was run. The numbers are a headless floor.
- **IK-mode limbs:** the limbs were switched to FK at the rest pose. Posed limbs in IK mode (snapping on switch, IK targets, poles) were not tried; the write changes the IK/FK state, which an animator sees.
- **Rigs with existing animation:** no keyed controls, NLA, drivers on the written controls, or other constraints on controls (all would fight the written values).
- **Other rigs and other follow settings:** one rig, generated once, one machine. `neck_follow`/`head_follow` only at their defaults. A rig with a different spine, or without FK spine controls, needs different write-back code.
- **Real characters:** the stand-in mesh is tubes with 3 influences; no corrective shapes, modifiers or heavy weights. Errors are read from bones, not skinned vertices.
- **Not built:** a third solver, hand/head orientation pins, root rotation pins, collisions. The plan notes in `_misc/` were not read.
- **Timing noise:** one clean run of 300 steps per drag; runs differed by roughly 5 to 10 percent during development.

### Main remaining risk

The bone mapping (`MAPPING` in `b0_skeleton.py`) and the write-back (`c_writeback.py`) are written by hand for this exact Rigify rig: which ORG bones give the skeleton, which controls take which rotations (the `spine_fk` chain, `torso` translation, the YXZ shoulder controls, the FK arm and leg chains), which helper bones only copy scale, and which constraints matter (the two Copy Rotation constraints on `MCH-ROT-neck` and `MCH-ROT-head` and their follow properties). That knowledge is exactly what a guessed rig description would have to supply for other rigs, and it is the part this spike cannot show to be guessable. The solver, the speed and the accuracy look comfortable by comparison.

## Files

`run_all.ps1` runs everything from a clean start (about 5 minutes) and writes this report and `run_status.json`. `a1_make_rig.py` (rig, counts), `a2_rig_cost.py` (update cost), `b0_skeleton.py` (reduced skeleton and mapping table), `b_run.py` (solvers and drags), `c_writeback.py` (write-back), `skel.py`, `solvers.py`, `drags.py`, `meshgen.py`, `common.py` (shared), `report_gen.py` (this report), `results.json` (raw numbers), `rig.blend`, `skeleton.json`. `review/` holds the reviewer's scripts and was left untouched.
