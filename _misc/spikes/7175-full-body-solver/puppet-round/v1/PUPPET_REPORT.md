# Puppet mode round trip test with a real viewport drag (#7175)

8 December 2026. Rig: `rigify__biped_light.blend` (Rigify, Basic Human template, 35 deform bones, 666 mesh vertices, character height 1788 mm). Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha base), Windows, Vulkan, NVIDIA GeForce RTX 4090. No other split file was opened.

## Summary

The idea under test: a solver poses a plain skeleton of 27 main joints in memory. After each drag the rig's own controls are fitted to that pose and ordinary keys are written. Everything that depends on the rig comes from one hand-written JSON file (the rig map). The test code contains no bone names.

**What holds**

- **FK fit is exact at the joints.** With limbs written to FK controls, the largest joint distance between the solved skeleton and the deform bones is 0.00 mm in all 15 poses (5 poses x 3 sizes). The rig needs 5 dependency updates from rest to settle (4 when the rig was already updated on every mouse move), at about 1.4 ms each (headless).
- **The round trip through keys is exact.** Key on frame 10, go to frame 1, back to 10: the rig differs from before by 0.0000 mm. After save and reload: 0.0000 mm. Reading the rig back into a skeleton gives the solved skeleton to 0.001 to 0.002 mm (FK).
- **IK feet hold.** Two keys with feet pinned at the same place, hips 287 mm apart: the feet slide at most 0.16 mm (0.00 deg) in between when the legs are keyed in IK.
- **The window prototype works with simulated events.** All 60 of 60 simulated mouse moves reached the modal operator and were drawn, in every run. One drag is one undo step. Undo restores the pose to 0.0 mm and removes all 235 keys; redo brings back the same pose and keys (undo 19 ms, redo 18 ms on this small file).
- **Cost of one mouse move.** With the rig written every move (variant a): solver 7.1 ms, writing controls 0.8 ms, one dependency update 1.9 ms, whole operator handler 10.0 ms median (15.5 ms p95). From the simulated event to the end of the redraw: 15.4 ms median, 21.1 ms p95, of which about 5.5 ms is waiting for the event loop to pick the event up. With nothing written and the skeleton drawn as lines (variant b): 12.8 ms median (19.1 p95).

**What does not hold, or needs a rule**

- **IK fit is not exact.** Elbows and knees end 4 to 29 mm (0.24 to 1.6 % of height) from the puppet. Joint distance median is 0. The segments of the IK chain get shorter than at rest, down to 0.951 of the rest length at the deepest crouch. Reading an IK pose back into the skeleton therefore gives the same 4 to 29 mm.
- **FK feet slide between keys: 23.9 mm and 1.16 deg** with the same two keys that hold in IK. The proposed fix works: solving the legs to the held feet on each of the 18 in-between frames and keying the leg controls as generated keys brings the slide to 0.09 mm. It costs 1440 added keys (the file had 470): 18 frames x 8 leg controls x 10 channels.
- **Grabbing a different joint collapses the pose.** After a pose is read back from the rig, a zero-length drag on the joint that was dragged moves the skeleton by 1 to 7 mm in FK (up to 28 mm in IK). A zero-length drag on another joint (hand, or hips after a reach) moves it by 169 to 504 mm. The cause is a weak pull of every joint toward the rest pose that sits in the reused solver. With that pull switched off the move is 0.1 to 4 mm in FK (4 to 43 mm in IK). But with it off, 50 small drags back and forth drift by up to 48 mm; with it on they drift by up to 17 mm.
- **The skeleton in memory goes out of step after undo.** Starting the next drag from the remembered skeleton after an undo made the rig jump by 1423 mm on the first move. Reading the skeleton from the rig at the start of every drag removed it (0.003 mm).
- **Mesh shift is dominated by the model, not by the fit.** The mesh as the rig deforms it differs from a rigid-per-joint copy of the puppet by up to 43.7 mm in FK. A rigid-per-bone copy made from the rig's own deform bones differs by the same 43.7 mm. So that error is what a rigid model cannot show (smooth weights and bendy bones), not the fit.

**Not measured here:** the other engines' rigs (held out), heavy meshes, real mouse input, undo on a large scene. See "What I did not check".

## How it was done

**Reuse.** The solver is the one from the 7175 spike, unmodified: `skel.py`, `skel2.py`, `solvers.py`, `solver2.py`, `solver_as.py` (the active set version), `drags.py`, `drags_gen.py` in `code/solver/`. Settings from the settings study: weights 3000 (pins) and 30 (drag) at normalised size, active set for joint limits, orientation pin on the feet (3000), a pinned hand or foot part holds position and for the feet also orientation. One deviation: the ankle limit is a hard 50 degrees of dorsiflexion (`anat_ankle`), not the soft penalty from 35 to 40 degrees that the study recommends. The soft penalty is described in the findings but has no code in the branch.

**New code, and why.** The old write-back (`c_writeback.py`, the generic `writer.py`) is a script per rig with bone names inside, and it writes FK controls only. The test needs the rig map to carry everything engine specific and it needs IK targets, poles, the IK/FK switch, keys and a read direction (rig to skeleton). So `code/puppet.py` builds the skeleton from the map (the same construction as the old `build_skeleton`), writes controls in dependency order (the old "stable" write mode), and reads the rig back. No new solver was written.

**Rig map.** Written by hand from the rig's bones, constraints, drivers and custom properties (dump with `code/inspect_rig.py`). The Rigify UI text block was not needed: the switch properties are plain custom properties on the limb parent bones. Field by field in `MAP_GUIDE.md`. Things the map cannot say are listed there.

**Definitions.**

- *Fit shift*: for each of the 27 puppet joints, the distance (mm, world) and the angle (deg) between the solved skeleton and the deform bone it stands for, after the controls are fitted. Max and median over joints. Percent of height uses 1788 mm. Angles are over the 21 joints that have a rotation (not the `_end` tips).
- *Fit*: write the controls, run a dependency update, repeat until no deform joint moves more than 0.01 mm between two updates (cap 10). "Updates" counts all updates run, including the last one that confirms nothing moved. "Cold" starts from the rest pose. "Warm" starts from a rig that was updated once on each of the 40 drag steps.
- *Mesh shift, puppet vs rig*: all 666 vertices, each assigned to the joint with the largest summed weight. Where the vertex would be if it moved rigidly with that puppet joint, against where the rig puts it. Max and 95th percentile (mm).
- *Mesh floor*: the same with the rig's own dominant deform bone instead of the puppet joint. It is the error of "rigid per dominant weight" even with a perfect skeleton.
- *Snap on release*: mesh (and joint) distance between the rig after one update per drag move and the fully settled rig. This is what moves when the mouse is released with the rig written every move.
- *Slip*: distance (mm) and angle (deg) of the pinned foot and toe from the place where they were pinned, on each frame from 1 to 20.
- *Poses*: drags of 40 solver steps from the rest pose, feet pinned unless noted. At size 1.0: reach = right hand moves forward 0.25 H and inward 0.15 H; crouch = hips down 0.22 H and back 0.08 H; step = left foot forward 0.25 H and up 0.03 H (right foot pinned); twist = left shoulder back 0.14 H (feet pinned); knee = left knee up 0.18 H and forward 0.12 H (right foot pinned). H = height. Sizes 0.25, 0.5 and 1.0 scale the displacement.
- *Timing in the window*: a timer sends one simulated mouse move (`event_simulate`), waits until the operator handled it and a draw callback ran, then records the time at the next timer tick. "Event to end of redraw" is therefore the send time to the first timer tick after the draw callback. It is not a GPU timestamp. The event loop sleeps up to 5 ms when idle, which shows as "event to operator" (median 5.5 ms in (a)); a real mouse event would wake the loop itself. The last column removes that wait.

**Part 2 setup.** Own process: `--factory-startup --enable-event-simulate -p 100 100 1280 800`, fresh user resources folder, PID recorded, watchdog at 500 s inside the process and at 570 s outside (by exact PID), no autoexec. Before the drag, a first-run splash and a "scripts disabled" notice swallowed the input; the script closes them with ESC. The 3D view is 1063 x 693 px, solid shading, bones overlay off (controls hidden), the mesh shown, auto-key on, object mode. The modal operator is in `code/drag_op.py`: press picks the joint nearest the cursor on screen (within 80 px), the two feet are pinned by default (flags per pin part from the map), a dragged pinned part is released for the drag, the drag plane faces the view and goes through the picked joint, release fits fully and keys every written control and the switch properties (plain keys). The operator is bound to left mouse press in an add-on keymap; the simulated press started it in every run once the notices were closed.

## Part 1 results (headless, one dependency update ~1.3 to 1.6 ms)

### T1 and T2: fit shift (joints) and T2 mesh shift

Height 1788 mm. Joint columns: max / median over the 27 puppet joints (mm); % = max as share of height; angle = max over the 21 joints that have a rotation (deg).

| pose | size | limbs | joint max mm | joint median mm | joint max % | angle max deg | worst joint | cold updates | warm updates | ms/update | mesh puppet-vs-rig max / p95 mm | mesh floor max mm | seg. length ratio min..max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reach | 0.25 | FK | 0.00 | 0.00 | 0.000 | 1.5 | toe_end_L 0.0 | 5 | 4 | 7.01 | 3.7 / 1.3 | 4.8 | 1.000..1.000 |
| reach | 0.25 | IK | 5.51 | 0.00 | 0.308 | 2.2 | farm_R 5.5 | 4 | 3 | 1.33 | 6.9 / 4.9 | 4.8 | 0.998..1.000 |
| reach | 0.50 | FK | 0.00 | 0.00 | 0.000 | 3.4 | toe_end_L 0.0 | 5 | 4 | 2.35 | 7.6 / 2.2 | 10.6 | 1.000..1.000 |
| reach | 0.50 | IK | 10.86 | 0.00 | 0.607 | 3.4 | farm_R 10.9 | 4 | 3 | 1.56 | 12.8 / 9.2 | 10.6 | 0.995..1.000 |
| reach | 1.00 | FK | 0.00 | 0.00 | 0.000 | 6.9 | hand_end_L 0.0 | 5 | 4 | 1.77 | 14.9 / 4.1 | 21.2 | 1.000..1.000 |
| reach | 1.00 | IK | 14.87 | 0.00 | 0.832 | 6.9 | farm_R 14.9 | 4 | 3 | 1.37 | 15.7 / 12.5 | 21.2 | 0.988..1.000 |
| crouch | 0.25 | FK | 0.00 | 0.00 | 0.000 | 0.0 | toe_end_L 0.0 | 5 | 4 | 1.59 | 22.6 / 3.6 | 22.6 | 1.000..1.000 |
| crouch | 0.25 | IK | 26.84 | 0.00 | 1.501 | 6.2 | shin_L 26.8 | 4 | 3 | 3.68 | 34.5 / 22.3 | 20.0 | 0.973..1.000 |
| crouch | 0.50 | FK | 0.00 | 0.00 | 0.000 | 0.0 | farm_R 0.0 | 5 | 3 | 1.67 | 32.3 / 5.1 | 32.3 | 1.000..1.000 |
| crouch | 0.50 | IK | 28.53 | 0.00 | 1.596 | 6.2 | shin_L 28.5 | 4 | 2 | 1.40 | 42.4 / 24.1 | 30.5 | 0.958..1.000 |
| crouch | 1.00 | FK | 0.00 | 0.00 | 0.000 | 0.0 | toe_end_L 0.0 | 5 | 3 | 1.40 | 43.7 / 7.6 | 43.7 | 1.000..1.000 |
| crouch | 1.00 | IK | 24.52 | 0.00 | 1.371 | 5.8 | shin_L 24.5 | 4 | 2 | 1.43 | 50.5 / 19.8 | 43.7 | 0.951..1.000 |
| step | 0.25 | FK | 0.00 | 0.00 | 0.000 | 0.1 | shin_L 0.0 | 5 | 4 | 2.44 | 2.5 / 0.6 | 4.3 | 1.000..1.000 |
| step | 0.25 | IK | 17.78 | 0.00 | 0.994 | 2.4 | shin_L 17.8 | 4 | 3 | 1.26 | 18.0 / 9.8 | 6.5 | 1.000..1.001 |
| step | 0.50 | FK | 0.00 | 0.00 | 0.000 | 0.5 | toe_end_L 0.0 | 5 | 4 | 1.38 | 2.7 / 0.8 | 8.4 | 1.000..1.000 |
| step | 0.50 | IK | 17.21 | 0.00 | 0.963 | 2.4 | shin_L 17.2 | 4 | 3 | 1.86 | 17.5 / 9.8 | 10.8 | 0.999..1.001 |
| step | 1.00 | FK | 0.00 | 0.00 | 0.000 | 1.4 | toe_end_R 0.0 | 5 | 4 | 1.41 | 5.5 / 1.8 | 15.9 | 1.000..1.000 |
| step | 1.00 | IK | 18.69 | 0.00 | 1.045 | 3.5 | shin_L 18.7 | 4 | 2 | 1.47 | 19.0 / 14.6 | 18.6 | 0.997..1.001 |
| twist | 0.25 | FK | 0.00 | 0.00 | 0.000 | 0.6 | toe_end_L 0.0 | 5 | 4 | 1.37 | 1.5 / 0.5 | 1.9 | 1.000..1.000 |
| twist | 0.25 | IK | 6.91 | 0.00 | 0.387 | 1.9 | shin_R 6.9 | 4 | 2 | 4.04 | 8.6 / 4.9 | 1.9 | 0.999..1.000 |
| twist | 0.50 | FK | 0.00 | 0.00 | 0.000 | 1.2 | farm_R 0.0 | 5 | 4 | 2.66 | 3.0 / 1.0 | 3.8 | 1.000..1.000 |
| twist | 0.50 | IK | 12.70 | 0.00 | 0.711 | 3.1 | shin_R 12.7 | 4 | 2 | 1.78 | 15.2 / 9.0 | 3.8 | 0.998..1.000 |
| twist | 1.00 | FK | 0.00 | 0.00 | 0.000 | 2.3 | toe_end_L 0.0 | 5 | 4 | 1.85 | 7.4 / 2.1 | 7.4 | 1.000..1.000 |
| twist | 1.00 | IK | 20.91 | 0.00 | 1.169 | 4.6 | shin_R 20.9 | 4 | 3 | 1.55 | 24.4 / 15.3 | 7.4 | 0.995..1.000 |
| knee | 0.25 | FK | 0.00 | 0.00 | 0.000 | 0.4 | toe_end_R 0.0 | 5 | 4 | 3.53 | 4.7 / 2.3 | 10.8 | 1.000..1.000 |
| knee | 0.25 | IK | 4.32 | 0.00 | 0.242 | 1.3 | shin_R 4.3 | 4 | 3 | 1.36 | 5.4 / 3.6 | 11.0 | 1.000..1.000 |
| knee | 0.50 | FK | 0.00 | 0.00 | 0.000 | 1.1 | shin_L 0.0 | 5 | 4 | 3.42 | 7.7 / 3.5 | 22.2 | 1.000..1.000 |
| knee | 0.50 | IK | 13.85 | 0.00 | 0.774 | 3.4 | shin_R 13.8 | 4 | 3 | 1.16 | 16.5 / 8.5 | 22.8 | 0.998..1.000 |
| knee | 1.00 | FK | 0.00 | 0.00 | 0.000 | 2.9 | toe_end_R 0.0 | 5 | 4 | 1.44 | 13.1 / 4.4 | 40.5 | 1.000..1.000 |
| knee | 1.00 | IK | 22.66 | 0.00 | 1.268 | 4.9 | shin_R 22.7 | 4 | 3 | 1.18 | 26.3 / 12.8 | 41.5 | 0.994..1.000 |

FK over the 15 cases: joint max mm 0.00..0.00; joint median mm max 0.002; joint max % 0.000..0.000; angle max 0.0..6.9; mesh puppet-vs-rig max 1.5..43.7 (p95 0.5..7.6); floor max 1.9..43.7; cold updates 5..5; warm updates 3..4; ms/update 1.37..7.01; snap mesh max 0.3..2.9; snap joint max 0.28..2.82; solver ms median 5.2..8.5

IK over the 15 cases: joint max mm 4.32..28.53; joint median mm max 0.001; joint max % 0.242..1.596; angle max 1.3..6.9; mesh puppet-vs-rig max 5.4..50.5 (p95 3.6..24.1); floor max 1.9..43.7; cold updates 4..4; warm updates 2..3; ms/update 1.16..4.04; snap mesh max 0.0..0.6; snap joint max 0.04..0.59; solver ms median 4.8..7.8

The first FK row shows 7.0 ms per update because it is the first update in the run (warm-up). The median over all 30 cases is 1.55 ms cold and 1.31 ms warm.

### T3: round trip (medium size drags, frame 1 = rest, frame 10 = pose, plain keys)

| pose | limbs | keys | frame 1 vs rest mm | frame 10 vs fitted rig mm | read-back vs solved: joints mm / angle deg | after reload: rig vs fitted rig mm | after reload: read-back vs solved mm | zero drag, same joint: solver moves mm / deg | after write: rig moves mm | grab another joint: solver moves mm | same, posture prior off mm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reach | FK | 470 | 0.0008 | 0.0000 | 0.0017 / 3.42 | 0.0000 | 0.0017 | 1.44 / 0.66 | 1.44 | 237 | 4.0 |
| reach | IK | 390 | 0.0012 | 0.0000 | 10.8567 / 3.42 | 0.0000 | 10.8567 | 5.69 / 2.91 | 5.69 | 256 | 29.1 |
| crouch | FK | 470 | 0.0008 | 0.0000 | 0.0009 / 0.03 | 0.0000 | 0.0009 | 1.00 / 0.06 | 0.99 | 259 | 0.1 |
| crouch | IK | 390 | 0.0012 | 0.0000 | 28.5305 / 6.22 | 0.0000 | 28.5305 | 28.45 / 5.29 | 16.13 | 282 | 43.2 |
| step | FK | 470 | 0.0008 | 0.0000 | 0.0014 / 0.46 | 0.0000 | 0.0014 | 2.17 / 0.48 | 2.17 | 196 | 1.7 |
| step | IK | 390 | 0.0012 | 0.0000 | 17.2100 / 2.37 | 0.0000 | 17.2100 | 14.69 / 2.38 | 5.12 | 240 | 7.8 |
| twist | FK | 470 | 0.0008 | 0.0000 | 0.0012 / 1.19 | 0.0000 | 0.0012 | 2.53 / 0.37 | 2.53 | 169 | 1.6 |
| twist | IK | 390 | 0.0012 | 0.0000 | 12.7042 / 3.15 | 0.0000 | 12.7042 | 7.22 / 2.38 | 7.22 | 180 | 3.7 |
| knee | FK | 470 | 0.0008 | 0.0000 | 0.0024 / 1.07 | 0.0000 | 0.0024 | 7.17 / 1.08 | 7.18 | 504 | 3.7 |
| knee | IK | 390 | 0.0012 | 0.0000 | 13.8462 / 3.36 | 0.0000 | 13.8462 | 10.26 / 3.72 | 10.26 | 498 | 13.5 |

### T4: foot hold over time (feet pinned at the same place in pose A on frame 1 and pose B on frame 20; hips move 287 mm between)

| case | keys in file | slip max mm (position) | slip max deg (rotation) | at frame | slip at the key frames mm | keys added | solve ms per frame | updates per frame |
|---|---|---|---|---|---|---|---|---|
| FK, keys only on A and B | 470 | 23.93 | 1.16 | 10 | 0.001 / 0.001 | 0 | - | - |
| IK, keys only on A and B | 390 | 0.16 | 0.00 | 3 | 0.135 / 0.038 | 0 | - | - |
| FK + generated keys (legs solved to the held feet on frames 2..19, 3 correction rounds) | 1910 | 0.09 | 0.00 | 19 | 0.001 / 0.001 | 1440 (18 frames x 8 controls x 10 channels) | 62.4 | 8.9 |

FK slip per frame (mm, max over the four foot parts): [0.001, 0.771, 2.899, 6.043, 9.796, 13.732, 17.44, 20.556, 22.785, 23.925, 23.876, 22.645, 20.349, 17.2, 13.498, 9.6, 5.907, 2.829, 0.751, 0.001]
FK slip per frame after the fix: [0.001, 0.072, 0.044, 0.008, 0.01, 0.012, 0.012, 0.012, 0.011, 0.01, 0.009, 0.007, 0.006, 0.005, 0.004, 0.003, 0.005, 0.004, 0.091, 0.001]
IK slip per frame: [0.135, 0.129, 0.158, 0.11, 0.144, 0.094, 0.059, 0.044, 0.039, 0.037, 0.034, 0.037, 0.037, 0.038, 0.038, 0.038, 0.038, 0.038, 0.038, 0.038]

### T5: repeat drag (50 drags out and 50 back, ends where it started; max joint distance from the start pose after the last cycle; trend at cycles 1 / 10 / 20 / 50)

| limbs | start of each drag | dragged joint | default solver: drift mm / deg (cycle 1, 10, 20, 50) | posture prior off: drift mm / deg (cycle 1, 10, 20, 50) |
|---|---|---|---|---|
| FK | puppet memory | hand | 3.2, 14.2, 17.0, 17.4 mm / 4.36 deg | 0.6, 5.7, 11.7, 31.4 mm / 2.04 deg |
| FK | puppet memory | hips | 4.5, 4.5, 4.5, 4.5 mm / 0.30 deg | 7.6, 48.2, 48.0, 48.1 mm / 3.24 deg |
| FK | re-read from the rig | hand | 3.5, 14.5, 16.8, 17.0 mm / 4.26 deg | 1.0, 3.5, 8.7, 26.1 mm / 1.80 deg |
| FK | re-read from the rig | hips | 4.5, 4.5, 4.5, 4.5 mm / 0.30 deg | 7.6, 48.2, 48.0, 48.1 mm / 3.24 deg |
| IK | puppet memory | hand | 3.2, 8.5, 10.3, 10.6 mm / 4.36 deg | 0.6, 5.7, 11.7, 31.4 mm / 2.04 deg |
| IK | puppet memory | hips | 4.5, 4.5, 4.5, 4.5 mm / 0.34 deg | 7.6, 48.2, 48.0, 48.1 mm / 3.24 deg |
| IK | re-read from the rig | hand | 2.1, 2.1, 2.1, 2.1 mm / 1.28 deg | 0.6, 4.2, 9.7, 27.9 mm / 1.75 deg |
| IK | re-read from the rig | hips | 4.5, 4.5, 4.5, 4.5 mm / 2.30 deg | 25.0, 42.5, 42.5, 42.5 mm / 3.11 deg |

## Part 2 results (window)

### Part 2 per mouse move (60 simulated moves each; median / p95 / max ms)

| run | solver | write controls | rig update | operator handler total | event to operator | event to redraw callback | event to end of redraw (total) | total without event delivery |
|---|---|---|---|---|---|---|---|---|
| (a) FK, controls written every move | 7.1 / 12.8 / 12.8 | 0.8 / 0.9 / 1.0 | 1.9 / 2.3 / 2.8 | 10.0 / 15.5 / 16.0 | 5.5 / 6.0 / 11.6 | 4.7 / 5.0 / 10.5 | 15.4 / 21.1 / 21.4 | 10.0 / 15.5 / 16.0 |
| (a) IK, controls written every move | 6.9 / 13.0 / 13.2 | 1.0 / 1.2 / 1.3 | 2.0 / 2.3 / 2.7 | 10.2 / 16.3 / 17.1 | 5.5 / 6.2 / 6.7 | 4.7 / 5.3 / 5.8 | 15.7 / 22.0 / 23.0 | 10.2 / 16.4 / 17.1 |
| (a) FK, hips dragged | 6.2 / 11.1 / 12.7 | 0.8 / 0.9 / 0.9 | 2.0 / 2.5 / 2.7 | 9.3 / 14.1 / 15.5 | 5.2 / 5.9 / 6.5 | 4.5 / 5.0 / 5.7 | 14.7 / 19.1 / 20.1 | 9.3 / 14.1 / 15.6 |
| (a) FK, posture prior off | 2.9 / 4.5 / 5.5 | 0.8 / 1.0 / 1.2 | 1.9 / 2.4 / 3.1 | 5.8 / 7.4 / 8.4 | 5.2 / 6.0 / 8.7 | 4.5 / 5.1 / 5.6 | 11.0 / 13.8 / 15.2 | 5.8 / 7.4 / 8.5 |
| (b) nothing written, skeleton lines | 7.0 / 13.3 / 13.5 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | 7.1 / 13.4 / 13.6 | 2.4 / 6.3 / 7.2 | 7.0 / 18.2 / 18.6 | 12.8 / 19.1 / 19.7 | 8.5 / 19.0 / 19.7 |

Redraw only (no change): 10.3 / 16.1 / 34.4 ms
Release a_fk: fit 10.0 ms (4 updates, settled True), keying 0.6 ms, 77 channels
Release b_fk: fit 14.8 ms (5 updates, settled True), keying 0.6 ms, 77 channels
Release a_ik: fit 8.1 ms (3 updates, settled True), keying 0.5 ms, 65 channels
Release a_fk_hips: fit 5.4 ms (2 updates, settled True), keying 0.6 ms, 77 channels
Release a_fk_no_posture_prior: fit 10.4 ms (4 updates, settled True), keying 0.6 ms, 77 channels

The table above is `results/part2_window.json`; the raw per-move records are in the same file (`moves_raw`). Screenshots: `screens/00_before.png`, `screens/a_fk_move30.png` (during, variant a), `screens/b_fk_move30.png` (during, variant b, orange lines = puppet skeleton, mesh not updated), `screens/02_after_a_fk.png`, `screens/03_after_b_fk.png`, `screens/a_ik_move30.png`, `screens/a_fk_hips_move30.png`, `screens/04_after_a_fk_hips.png`.


### Undo, redo and the skeleton in memory (variant a, FK, one 60-move drag with auto-key)

| step | result |
|---|---|
| keys in the file after the drag | 235 (77 channels written on release: 23 controls x 3 channel groups of location/rotation/scale, plus 8 switch properties) |
| one `ed.undo()` | 19.2 ms. Joints back to the pre-drag pose: 0.0 mm, 0.04 deg (the same 0.03 to 0.04 deg noise as the rest pose reads). Keys left: 0 |
| one `ed.redo()` | 18.3 ms. Joints back to the post-drag pose: 0.0 mm, 0.04 deg. Keys: 235 |
| second undo | 16.1 ms |
| drag again, start from the skeleton kept in memory | first move changes the rig by 1423 mm at most (worst: hand_end_R). After the whole drag the rig differs from the first drag's result by up to 193 mm and 25 deg |
| drag again, skeleton read from the rig at press | first move changes the rig by 0.003 mm. After the whole drag the rig equals the first drag's result: 0.0 mm |

The undo was one step per drag because the operator finishes once with the undo flag. After undo the Python references to the rig are dead and must be fetched again by name (`Rig.rebind`).

## What failed or needed fixing on the way

- **First window attempt: the simulated press did nothing.** A first-run splash and the "scripts disabled" notice were open and took the events. After closing them with ESC the press started the operator every time.
- **IK arms went to the wrong place at first** (hand 0.3 m off). Cause: the IK target bones have "Local Location" switched off, so their location channels are in the parent's axes, not their own. The writer now reads that flag from the armature. This is a rig fact the map does not carry; the writer takes it from the bone.
- **Foot hold fix left 4.8 mm at first.** Two causes. A pose read back from the rig can contain parts the skeleton cannot hold (hinge off-axis, limits), and the solver then rejected every step and stopped about 0.7 mm short. Reading the pose now clamps it first. And the rig's thigh joints sit 3 to 5 mm away from where the skeleton's hip frame puts them, so the foot lands off. The fix loops: solve, write, measure the foot on the rig, move the pin target by the error, solve again (3 rounds). Result 0.09 mm.
- **Pole feedback for IK did not help.** I tried to correct the pole target from the knee error after each update. The knee error did not change (28.5 mm stayed 28.5 mm), and some cases no longer settled (changes of 0.03 to 0.05 mm per update). The cause is the shortened chain (below), not the pole. It is off by default (`refine_poles=False`). The run that showed this is not in `results/` (development run).
- **Why the IK chain is shorter (inference).** At the deepest crouch the rig's thigh is 0.4083 m against 0.4252 m at rest, and the shin 0.3987 against 0.4159. The IK bones have an IK stretch value of 0.1 in this rig. I did not test whether setting it to 0 removes the shortening.
- **Zero-length drag "does not move anything" is true only for the joint that was dragged.** See the T3 table.
- **Memory of the skeleton between drags is unsafe.** See undo table. Reading from the rig at press is needed, or an undo handler that drops the memory.
- **Ankle limit.** Hard 50 degrees instead of the recommended soft limit. The deep crouch drags at size 1.0 were solved without the solver reporting a miss on the pinned feet (pin error at most 0.003 mm over all 30 cases), but I did not check the ankle angles.

## What I did not check

- Any other rig. The map for the other engines' `biped_light` files is for others to write; `MAP_GUIDE.md` says how.
- Heavy meshes. The mesh here has 666 vertices, so the redraw cost and the mesh update cost in the window are small and not representative of a production character.
- Undo on a large scene. The undo time of 19 ms is for this small file.
- A real mouse, real timing from the operating system, and frame pacing with vsync. The simulated events come from a timer.
- Variant (b) with a heavy mesh. Its advantage over (a) here is about 2.6 ms of 15.4 ms, because the rig update is cheap on this file.
- Posing in Pose mode, selection, multi-object scenes, mirrored dragging, pins on hands, the heel and ball pivot options.
- Interpolation other than the default Bezier. Keys in other layers, NLA, existing animation under the drag (the headless tests clear animation first; the window drag keys over an empty action).
- Cheaper keying (rotation channels only) for the foot hold fix. All 10 channels per control were keyed.
- Whether the written keys play the same in plain Blender. The keys are ordinary keys on the rig's own controls and need nothing from the tool, but I did not open the result in an unmodified Blender.
- Fingers, face, tail, anything that is not in the 27 joints. The rig has no fingers.
- Joint limit accuracy: the ranges are the ones from the settings study (from memory, unchecked there).
- Whether posture-prior settings between 0 and 0.003 give a better trade between collapse and drift. Only the two values were run.
- The soft ankle penalty.

## What the animator would notice

1. **FK limbs: nothing at release.** The joints already sit where the skeleton put them (0.00 mm). When the rig was updated on every move, releasing the mouse moved the mesh by at most 2.9 mm (median under 1 mm). The mesh does look different from a rigid copy of the puppet by up to 44 mm in a deep crouch, but only if the puppet were drawn as a skinned mesh, which this design does not do.
2. **IK limbs: the knee or elbow is not where the puppet put it.** Up to 29 mm (1.6 % of height) at the deepest crouch. The leg bones get 4 to 5 % shorter there. In variant (a) the animator only sees the rig's result, so this is a difference from the solver rather than a snap. A pose that is read back from an IK rig keeps that error.
3. **Rotations differ a little.** Up to 6.9 deg on the lower spine joints at the largest reach, up to 2.9 deg on a hip after a knee lift (FK). It is hard to see; the joint positions are exact.
4. **Pinned feet slide in FK between two keys** by up to 24 mm and 1.2 deg while the hips travel 287 mm. In IK they do not slide (0.16 mm). The extra generated keys fix FK but triple the number of keys in the file for 18 frames.
5. **Grabbing a second joint after a pose** can collapse the first pose toward the rest pose, by 17 to 50 cm, with the default solver. Without the rest-pose pull, the pose holds but repeated drags drift (up to 48 mm after 50 drags for the hips).
6. **Every drag keys every written control** (23 controls in FK, plus the switches), not only the limb that moved. 77 channels per release, 235 key points in this file.
7. **Undo is one step per drag and exact**, but only if the tool re-reads the rig at the start of each drag. Remembering the skeleton makes the character jump (1.4 m on the first move in this test).
8. **Smoothness.** Median 10 ms in the operator and 15 ms event to end of redraw (21 ms p95) in the harness, with the solver the largest part (7 ms; 3 ms without the rest-pose pull). Writing the rig costs 2.7 ms per move (0.8 write + 1.9 update). This does not include a heavy mesh.
9. **Release takes 5 to 15 ms** (fit, 2 to 5 updates) and 0.6 ms to key.

## Files

- `code/` frozen test code (`puppet.py`, `puppet_tests.py`, `drag_op.py`, `drag_run.py`, `run_headless.py`, `launch_window.ps1`, `run_bfa.sh`, `inspect_rig.py`, `solver/`), `code/maps/rigify__biped_light.json`, `code/FREEZE.txt` (sha256 of the frozen files), `code/scratch/` (exploration, not frozen), `code/make_tables.py` (report helper).
- `results/t1_t2_fit_shift_mesh.json`, `t3_roundtrip.json`, `t4_foot_hold.json`, `t5_repeat_drag.json`, `t5_repeat_drag_no_posture_prior.json`, `part2_window.json`, `results/logs/`.
- `screens/*.png`.
- `MAP_GUIDE.md`.
