# Puppet mode test, version 2 (#7175)

8 December 2026. Rig: `rigify__biped_light.blend` (Rigify, Basic Human template, 35 deform bones, 666 mesh vertices, character height 1788 mm). Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha base), Windows, Vulkan, NVIDIA GeForce RTX 4090. Only this split file was opened. Headless runs: `-b --factory-startup -t 1`, fresh user resources inside the work folder. Window runs: `--factory-startup --enable-event-simulate -p 100 100 1280 800 -t 1`, own process, PID recorded in `tmp/win_*.pid`, in-process watchdog at 500 s, outside watchdog at 570 s by exact PID, no autoexec; both window runs ended on their own after 37 s and 25 s. Other people used the machine. All timings are indicative. The solver-study runs ran up to 17 processes at once (no timing from them is used except where marked "under load").

## Summary

**What was built.** A version 2 of the test code, frozen (`code/FREEZE.txt`, sha256). The review's seven fixes R1 to R7 are in. The puppet skeleton now comes from the rig map: joints and parents, joint kind (ball, hinge, fixed, tip), limits, hinge axes, the ankle rule, the character's forward and up, its size, which parts can be pinned, the solver rules and the test drags are data. The code contains no bone names and no joint names. The earlier solver's numerical core is reused; with the preset `legacy` it reproduces v1 to 0.00000 mm on the five test drags (`results/equivalence_v2_legacy_vs_v1.txt`).

**R1 and R2 (press-pose reference).** A zero-length drag on every joint, from five posed starts, feet pinned: **0.00 mm** for every formulation with the press reference, in FK and in IK (stretch as found and off), against **189 to 503 mm** for the v1 behaviour (rest prior, foot orientation held at rest). After a save and reload, from the rig read back: same, 0.0 mm against 182 to 532 mm. In the window, press plus the first move changed the rig by 0.004 mm.

**R3 (constrained, parentless controls).** The writer handles them. Synthetic check in memory: the IK target control of a limb unparented and made to follow the body control through Child Of or through an Armature constraint: the joint error is the same as on the unchanged rig (4.3 / 28.3 / 0.04 mm for reach / crouch / twist), the v1 writer gives 3 168 to 3 245 mm with Child Of and 16 to 208 mm with an Armature constraint. The pole enable property is optional in the map.

**R4 (IK stretch).** Rigify: four IK chains can change length (`use_stretch` on, `ik_stretch` 0.1 on all eight chain bones). Every IK measurement was run twice. IK fit joint error, max over 15 drags: **28.3 mm as found, 2.12 mm with stretch off in memory** (12 of 15 cases at or below 0.06 mm). The map has a field `ik_stretch` that says how it is turned off.

**R5 (mesh).** The mesh skinned with its own weights on the puppet joints against the mesh the rig makes: FK max 14.8 mm (p95 5.6 mm, only the spine and neck region; crouch 0.5 mm), IK as found max 33.2 mm, IK stretch off max 14.8 mm. The rigid comparison of v1 gave 43.7 mm. Per-move lag of the rig after one update against the settled rig, during a drag: up to **25.5 mm** (FK reach 1.0), 9 to 18 mm on the other FK drags.

**R6 (clock and heavy meshes).** Clock: handler start to the first draw callback after the handler ended. Light mesh, variant (a) FK: **16.8 ms median, 21.0 ms p95** (13.7 / 17.5 with nothing written, variant (b)). Baked plain mesh, only the Armature modifier: 169 986 vertices (a) **55.3 / 58.1 ms**, (b) 15.6 / 18.6 ms; 679 938 vertices (a) **132.2 / 142.7 ms**, (b) 15.6 / 18.8 ms. These are single-threaded (`-t 1`); the review measured 2.2 and 6.6 ms for one update of the same baked meshes with default threads, here one update is 12.2 and 45.2 ms.

**R7 (one undo step per drag, no silent flips).** The extra undo step is reproduced and explained: with the Tweak tool active and the operator on an add-on keymap, the Tweak tool selects the mesh on the press; 3 drags need 5 undo presses and the mesh ends selected and active. With the Select Box tool the same keymap gives 3 presses. With the operator as the keymap of its own workspace tool (v2), 3 drags need **3 undo presses** and the selection is unchanged. The write mode is a setting (`keep`, `fk`, `ik`). With `keep` nothing on the rig is flipped: the only changes besides the 19 to 23 controls are the new action, its 187 to 227 key points. With `fk` or `ik` the tool flips 8 properties (4 switches, 4 pole enables) and keys the ones it flipped; the rig's drivers then change 22 constraint states by themselves; the result file lists all of it.

**Repeat-drag drift (the open problem).**

- **No formulation bounds separate drags for every joint.** With the press-pose reference each drag solves a different problem than the last, and the null-space pose depends on the path (the review's 41 mm hand and 264 mm hips after 50 cycles are reproduced in order: 75 and 344 mm here after 50 cycles, 114 and 342 mm after 200 cycles, from the rest pose, with R1 and R2 only).
- (a) **Every move starts from the pose at press: no help.** Drift is as for the sequential solver (hand 108, hips 334 mm after 200 cycles from rest). It needs 14 to 15 iterations per move instead of 2 to 4, reaches the iteration cap on long drags, and lets the pins slip by up to 1.7 mm and the target miss by 58 mm (a 174 mm jump in the skeleton between two mouse moves in one crouch).
- (b) **Rules for redundant joints work for the pelvis, not for the rest.** The pelvis rule (keep the press orientation unless it is the dragged part) as asked takes the pelvis tilt of the hips drag away only when it is also held when dragged; the spine sharing rule makes the three spine joints equal (0.0 deg unevenness) and does not stop the drift of the spine as a whole.
- (c) **Stiffness weights reduce, they do not bound.** Pelvis tilt after a deep crouch 52 deg to 7 deg; drift after 200 cycles from rest 114 mm to 55 mm (hand).
- **What did bound most cases:** rules (e): the dragged ball joint keeps its world orientation, the pelvis keeps its orientation also when dragged and its position unless dragged, the spine shares the change of bend evenly. This is the **default (`press_e`)**. From a posed start (knees bent 0.4 of a crouch), 200 cycles out and back on four joints: hips **0.4 mm**, chest 8.1 mm (constant from cycle 1), hand 8.7 mm, foot 16.1 mm (grows about 0.08 mm per cycle). Pelvis tilt 0.0 deg. Free joints moved 0.00 deg. It costs 3 to 4 iterations (3.7 ms median under load). The weak spots: hand drags from the straight rest pose (272 mm after 200 cycles) and from an extended arm (750 mm, the arm goes beyond reach and the spine creeps 0.4 deg per cycle). The bone-direction prior (d) fixes the first (hand 17 mm after 200 cycles from rest) and not the posed starts.
- **Return magnet (an option; used in the headless drift and rig-loop tests marked so, not in any window run):** the poses a joint was dragged through are kept while the drags are consecutive drags of that joint and the rig is as the last drag left it; a target that comes back near a kept place (exact within 5.4 mm = 0.3 % of the height, blended up to 26.8 mm = 1.5 %) gets that pose. Drift after 200 cycles out and back: **0.0 mm** on all four joints and three starts, and through the rig 0.1 mm (the rig's own noise). On a random tour (200 drags, every second one back to the base place) the default with the magnet ends within 7.5 mm after 100 returns (hips 0.3, foot 0.5, chest 5.6, hand 7.5); without it 50.9 mm for the hand. The magnet makes the dragged joint stick to a kept place within 5.4 mm and makes the largest step between two mouse moves 6 to 9 mm instead of about 3 mm in the reach and crouch drags.
- **Rig loop:** re-reading the pose from the rig at every press adds error (hand 16.8 mm, hips 4.0 mm after 200 cycles instead of 8.7 and 0.4). Keeping the puppet pose between drags and checking that the rig still has the values the tool wrote (every written channel and the frame) removes it and is safe after undo: after an undo the check fails and the pose is read from the rig (first move 0.004 mm; v1 jumped 1 423 mm).

**What failed or is open.** Drift for the hand and foot is not bounded without the magnet. The default does not reach a drag target that is beyond the reach of a limb (knee drag 30 mm short; the pelvis is held on purpose). In the knee drag the solution jumps 52 mm between two mouse moves when the target becomes unreachable. A hard reach limit on the dragged limb end and a limb swivel hold were built and made things worse (reach: an 807 mm jump within one drag; swivel: 38 mm and slower) and were dropped. IK read-back: a pose read from an IK rig differs from the pose written, 21.5 mm even with stretch off at the posed start, and the first press moves the rig by that much. FK hold between keys is not solved by the writer; IK keys hold (0.15 mm); generated keys hold (0.04 mm) and break when a key is moved (103 mm).

**Not checked.** Other engines; real mouse input; production meshes in the window (only baked subdivided meshes); GPU time beyond draw callbacks; selection, multi-object scenes, mirrored dragging, pins on hands; the soft ankle penalty; interpolation other than Bezier; NLA. Details in "Not checked" below.

**Verdict.** The v2 code is fit to be run on the other engines' light bipeds with the stated limits: the map format describes the biped completely (see "What is still not data"), the writer follows constraints, stretch is measured both ways, the clock is correct, undo and selection are as they should be. The drift result is not a solution but a bounded default plus an explicit option.

## Definitions

- **Fit shift**: per puppet joint, distance (mm, world) and angle (deg) between the solved skeleton and the deform bone it stands for, after the controls are written and the rig has settled. Max over joints. Percent uses the height 1788 mm.
- **Fit**: write the controls, run a dependency update, repeat until no deform joint moves more than 0.01 mm between two updates (cap 10). "Cold" starts from the rest pose, "warm" from a rig updated once per drag move.
- **Skinned mesh error**: all 666 vertices skinned with their own weights (summed per puppet joint through `mesh_follow`) on the puppet joint transforms, against the mesh the rig deforms to. Max and 95th percentile (mm). No weight was on unlisted bones (0.0 share).
- **Lag**: during a variant (a) drag, every fourth move, the mesh after one write and one update against the same move fully settled (mm, max over vertices).
- **Snap on release**: the mesh after the last move against the settled rig.
- **Touch**: a zero-length drag (target = where the joint is) on every non-tip joint after a pose is written to the rig and read back; feet pinned at where they are, with the orientation they have. Result: largest joint move of the skeleton (mm).
- **Drift**: a drag out (0.06 of the height for hand and foot, 0.04 for the hips, forward and down for the chest) and a drag back, each leg its own drag (6 solver steps, press, reference = pose at press). One out and one back is one cycle. Drift after N cycles = largest joint distance from the start pose (mm). Hand = right hand, hips, foot = left foot (the other foot pinned), chest = the last spine joint. Start poses: `rest`, `crouch:0.4` (crouch drag at 0.4 size, knees bent), `reach:0.4+crouch:0.3` (arm forward and a crouch). "Local deg" = largest change of a joint's own rotation.
- **Tour**: 200 drags of one joint, the odd ones to a random place within 0.05 of the height of the base place, every second one back to the base place; drift measured after the 100th return.
- **Naturalness N_free**: the mean (and max) of the change of the local rotation (deg) of the joints no task constrains: not an ancestor of the dragged joint or of a pinned joint, and not itself such. Lower is more natural. Also reported: pelvis tilt (world rotation change of the root joint), spine unevenness (largest deviation of a spine joint's change from the mean of the three).
- **Posed start for quality**: reach at size 1.0 held, then crouch / knee / twist at 0.5.

## What v2 changes (code)

| item | where | what |
|---|---|---|
| R1 | `solver/solve_gen.py` | a pinned part listed in `pins.orient` is held at the orientation it had at press (`Reference`), not at the rest orientation |
| R2 | `solver/solve_gen.py` | the posture prior pulls toward the pose at press; `prior="rest"` keeps the old behaviour (preset `legacy`) |
| R3 | `puppet.py` `Rig.write` | for a control with a parent-like constraint the base frame is `C @ ...` with `C` taken from the last evaluated matrix; if the constraint target is a control written earlier in the pass, `C` carries that move; the pole enable is optional |
| R4 | `puppet.py` `ik_stretch_report`, `stretch_off`; map field `ik_stretch` | report of chains, `use_stretch`, `ik_stretch`, named properties; switching off in memory; `--stretch both` runs fit, round trip, hold, touch and the rig-loop drift twice |
| R5 | `puppet.py` `SkinProbe`; `puppet_tests.t_fit` | skinned puppet mesh against the rig; per-move lag |
| R6 | `drag_op.py`, `drag_run.py`, `puppet.bake_dense_mesh` | draw stamps in `PRE_VIEW` and `POST_PIXEL`, the first stamp after the handler ended; heavy meshes baked to plain mesh data with only the Armature modifier |
| R7 | `drag_op.py` | the operator is the keymap of a workspace tool (consumes the click); write mode setting; `Rig.digest()` before and after, list of changes besides the controls |
| remembered pose | `puppet.py` `Rig.state_key` | the puppet pose is kept between drags and used only if every written channel, the switches and the frame equal what the last drag left |
| rules (b), (e), stiffness (c), direction prior (d), magnet | `solver/solve_gen.py`, `puppet.HomeMemory` | presets in `solve_gen.PRESETS`, tables in the map (`solver`) |
| skeleton from the map | `puppet.py` `_build_skeleton`, `solver/skel_gen.py` | see "What is still not data" |

## Measurements (v1, the review and v2 side by side)

### Fit shift, FK, 15 drags (5 poses x sizes 0.25, 0.5, 1.0)

| measure | v1 report | review | v2 |
|---|---|---|---|
| joint distance max (mm) | 0.00 in all 15 | 0.00 (real comparison) | **0.00** in all 15 |
| angle max (deg) | 6.9 | 6.9, all twist about the bone, swing 0.00 | 17.2 (uarm_L, twist 17.17, swing 0.00; twist drag, size 1.0); spine1 9.5 (reach 1.0) |
| skinned mesh max / p95 (mm) | rigid model 43.7 / 7.6 | skinned 0.3 to 10.3 | **0.1 to 14.8** / 0.0 to 5.6 (reach 1.0 14.8, twist 1.0 14.3, crouch 1.0 0.5, step 0.2, knee 0.1) |
| snap on release, mesh (mm) | 0.3 to 2.9 (drags that end at rest) | not repeated | 0.0 to 0.7 |
| lag during a drag, mesh (mm) | not measured | up to 38.8 | **0.8 to 25.5** (reach 1.0 25.5, knee 1.0 18.3, twist 13.6, step 11.0, crouch 9.4) |
| dependency updates cold / warm | 5 / 3 to 4 | | 3 to 5 / 2 to 4 |
| controls left away from where written (mm) | not measured | | 0.00 |

The angle number is larger than in v1 because the solver is different and the twist drag ends in a different pose (the shoulder joint carries a twist of 17 deg about the arm bone). The twist about the bone is the review's finding (Rigify's spine and thigh deform chains); swing is 0.00 deg everywhere.

### Fit shift, IK limbs, 15 drags, IK stretch as found and with stretch off

Max over the three sizes, joint distance (mm), chain length ratio (shortest segment against rest) in brackets.

| drag | v1 report (as found) | review as found / bone `ik_stretch` 0 | v2 as found | v2 stretch off |
|---|---|---|---|---|
| reach | 14.87 | 14.9 / 0.01 | 7.03 | 0.01 |
| crouch | 28.53 (0.951) | 28.5 / 0.04 | 28.29 (0.951) | 0.06 |
| step | 18.69 | 18.7 / 2.8 | 27.97 | 1.84 |
| twist | 20.91 | 20.9 / 0.00 | 1.86 | 0.01 |
| knee | 22.66 | 22.7 / 0.01 | 17.42 | 2.12 |
| all 15 | 4.32 to 28.53 | | 0.04 to 28.29 | 0.00 to 2.12 |

The drags differ from v1 in the rows because the solver produces different poses (the pelvis is held, the legs are less flexed). Skinned mesh error max: as found 33.2 mm (crouch), stretch off 14.8 mm (the FK spine twist). With stretch off the IK cases keep up to 5.5 deg of angle error (twist about the bone). Updates cold up to 10 for the knee drag with stretch off (settled; 6, 10, 8 updates). Lag during a drag, IK: 0.0 to 6.9 mm as found, 0.0 to 18.0 mm with stretch off (reach and twist, the rig is then like FK).

IK stretch report (from `t1_t2_fit_shift_mesh.json`): chains `MCH-shin_ik.L/R`, `MCH-forearm_ik.L/R`, each two bones (`ik_stretch` 0.1), `use_stretch` true, `can_change_length` true for all four; the property `IK_Stretch` on the four limb parent bones reads 1.0 (it drives a Limit Distance, not the shortening).

### Ankle (hard 50 deg dorsiflexion limit)

Crouch 0.5: 35.3 deg; crouch 1.0: 41.5 deg; every other drag under 14 deg (review: 42.9 deg). Rows above 35 deg depend on the limit choice (the review: a 40 deg limit leaves the hips 7.6 mm short).

### Round trip through keys (frame 1 rest, frame 10 pose, plain keys, save, reload)

| measure | v1 report | v2 FK | v2 IK as found | v2 IK stretch off |
|---|---|---|---|---|
| frame 1 vs rest (mm) | 0.0008 / 0.0012 | 0.0008 | 0.0012 | 0.0059 |
| frame 10 vs the fitted rig (mm) | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| after reload vs the fitted rig (mm) | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| rig read back vs the solved pose, joints (mm) | 0.0009 to 0.0024 (FK), 10.9 to 28.5 (IK) | 0.001 | 0.037 to 28.29 | 0.003 to 2.03 |
| the puppet skeleton rebuilt from the read pose vs the solved one (mm) | | 0.2 to 4.9 | 4.3 to 35.5 | 0.56 to 22.4 |
| keys | 470 / 390 | 470 | 390 | 390 |
| touch after reload, worst zero-length drag, default / v1 behaviour (mm) | 1.0 to 28.5 (same joint), 169 to 504 (another joint) | 0.0 / 182 to 532 | 0.0 / 185 to 460 | 0.0 / 182 to 531 |

The last two rows are the quantity the report's "grab another joint" row tried to measure: the solver output against the read pose. The read pose differs from the solved pose by up to 4.9 mm in FK (the twist of Rigify's deform chains); the solver does not move it (0.0 mm).

### Touch: zero-length drag on every joint (R1, R2)

Worst skeleton move (mm) over a zero-length drag on every non-tip joint, five poses at size 0.5, FK limbs, pose read back from the rig. v1 behaviour = `legacy`. Review: v1 behaviour 100 to 246 mm (table of finding 1); press prior with the press orientation 0.0 mm.

| pose | legacy (v1 behaviour) | press reference (`press`) | default (`press_e`) |
|---|---|---|---|
| reach | 279.5 | 0.00 | 0.00 |
| crouch | 503.0 | 0.00 | 0.00 |
| step | 199.7 | 0.00 | 0.00 |
| twist | 189.3 | 0.00 | 0.00 |
| knee | 214.4 | 0.00 | 0.00 |
| iterations, median | 14 | 5 | 5 |

The same table for the other eight formulations, for the solver's own pose (no rig), and for IK as found and with stretch off is in `results/tables_v2.md` (all 0.00 for every formulation with the press reference; the v1 behaviour 189 to 503 mm in FK, 192 to 500 mm IK as found, 189 to 502 mm IK stretch off). The reach-limit variant `press_er` moves the skeleton 15 to 41 mm on a zero-length drag (a defect of that variant).

In the window: press on the right hand and the first mouse move changed the rig by 0.004 mm (FK) and 0.002 mm (IK), 25 moves later the pinned feet were within 0.001 mm (FK) and 0.048 mm (IK) of where they were. After an undo and a new press (zero-length drag): the pose read from the rig was 0.001 mm from the rig, the first move changed the rig by 0.004 mm.

### Foot hold over time (feet pinned at their rest place at frame 1 and 20, hips move 287 mm between)

| case | v1 report | review | v2 |
|---|---|---|---|
| FK keys only: slip max mm / deg | 23.93 / 1.16 | 23.93 | **18.99 / 1.05** |
| FK, after key B is moved 20 to 30 | | 24.0 | 19.05 |
| IK keys only (as found) | 0.16 / 0.00 | 0.16 | **0.15 / 0.00** |
| IK keys only, stretch off | | | 0.06 / 0.00 |
| IK, after key B is moved 20 to 30 | | 0.16 | 0.15 (found), 0.06 (off) |
| FK + generated keys | 0.09 (+1440 keys) | 0.09 (+1440) | 0.04 (+1440) |
| FK + generated keys, after key B is moved 20 to 30 | | 49.2 | **103.2** |

On this rig the right answer for a pin that must hold over time is the rig's IK, keyed. The generated keys are tied to the frames and to the hip curve they were solved for.

### Drift, touch and quality: the formulation study

The formulations (presets of `solver/solve_gen.py`): `legacy` v1 behaviour; `press` R1 and R2 only; `press_a` (a); `press_b` (b) pelvis keeps its orientation unless it is the dragged part, the spine shares the change of bend evenly; `press_c` (c) stiffness table from the map (pelvis 20, spine joints 8, neck and head 3, clavicles 3, others 1; the weight of the posture prior is 0.003 times that); `press_bc`, `press_abc`; `press_d` bone-direction prior (each bone keeps its world direction as at press, weight 0.1); `press_e` the extended rules: the dragged ball joint keeps its world orientation (weight 300), the pelvis keeps its orientation (300) also when dragged, the pelvis keeps its position unless dragged (weight 3), the spine shares the change of bend (300); `press_de` both. Tried and dropped, still selectable: `press_es` (e + limb swivel hold), `press_o` (world orientation prior), `press_eh` (e + soft world pins on the joints the drag does not carry), `press_er` (e + reach limit). Per-joint tables and the other starts are in `results/tables_v2.md` and `results/solver/*.json`.

**Quality of normal drags** (5 drags from rest at sizes 0.5 and 1.0, and 3 drags from the posed start; puppet only; times under load, indicative):

| formulation | drag miss max mm | pin error max mm | pinned orient. change max deg | free joints moved mean / max deg | pelvis tilt max deg | spine unevenness max deg | out and back in one drag max mm | iterations median (max) | ms median (p95) |
|---|---|---|---|---|---|---|---|---|---|
| legacy | 1.1 | 0.0013 | 0.000 | 0.72 / 9.2 | 45.2 | 1.1 | 590.94 | 8 (15) | 8.0 (15.2) |
| press | 1.3 | 0.0034 | 0.000 | 0.00 / 0.0 | 52.1 | 1.4 | 0.31 | 7 (15) | 7.6 (17.5) |
| press_a | 57.7 | 1.6976 | 0.003 | 0.00 / 0.0 | 56.9 | 1.4 | 0.00 | 15 (15) | 14.6 (20.0) |
| press_b | 1.3 | 0.0034 | 0.000 | 0.00 / 0.0 | 52.1 | 0.0 | 0.24 | 8 (15) | 8.7 (17.5) |
| press_c | 1.6 | 0.0039 | 0.000 | 0.00 / 0.0 | 7.0 | 0.7 | 0.16 | 7 (15) | 6.8 (15.1) |
| press_bc | 1.6 | 0.0039 | 0.000 | 0.00 / 0.0 | 7.0 | 0.0 | 0.17 | 7 (15) | 7.7 (17.0) |
| press_abc | 65.8 | 1.8315 | 0.002 | 0.00 / 0.0 | 32.5 | 0.0 | 0.00 | 15 (15) | 16.3 (18.7) |
| press_d | 16.8 | 0.0617 | 0.000 | 1.38 / 16.6 | 13.1 | 6.6 | 0.01 | 6 (15) | 8.6 (19.6) |
| **press_e (default)** | 30.0 (5.5 without the knee drags) | 0.1064 | 0.001 | 0.00 / 0.0 | 0.0 | 0.0 | 0.03 | 5 (15) | 6.5 (17.1) |
| press_de | 39.5 | 0.1650 | 0.001 | 2.13 / 24.7 | 0.0 | 0.0 | 0.01 | 6 (15) | 9.8 (23.8) |
| press_es | 30.0 | 0.1066 | 0.001 | 0.22 / 6.1 | 0.0 | 0.0 | 38.26 | 6 (15) | 16.8 (43.5) |
| press_o | 5.2 | 0.0144 | 0.000 | 1.75 / 24.0 | 27.2 | 14.9 | 0.03 | 5 (14) | 7.1 (18.0) |
| press_eh | 85.5 | 0.4052 | 0.003 | 4.74 / 45.1 | 0.1 | 0.0 | 0.02 | 8 (15) | 11.5 (22.3) |
| press_er | 75.2 | 0.2713 | 0.002 | 0.00 / 0.0 | 0.1 | 0.0 | 806.85 | 5 (15) | 6.4 (14.0) |

Reading it: pins are held (at most 0.11 mm for the default, 0.0013 to 0.0039 for the others) and the orientation of a pinned part does not change (0.001 deg). The default misses the target by up to 30 mm in the knee drag at 0.5 (the knee target is 4 cm farther from the hip than the thigh is long and the pelvis is held; 27.9 mm from the posed start; 18.6 mm at size 1.0) and by 5.5 mm in the step drag at 1.0; all other drags 0.1 to 1.6 mm. Legacy and press keep the pelvis free and tilt it up to 45 and 52 deg in the deep crouch; the default does not tilt it (0.03 deg). `press_a` and `press_abc` do not converge for far targets within 15 iterations: miss up to 66 mm, pins slip by up to 1.8 mm. The direction prior (d) moves the free joints (neck and head counter-rotate to keep their world direction: 24.7 deg for `press_de`); `press_e` moves none. The v1 behaviour moves the joints no task constrains by 0.72 deg on average (9.2 max) because of the rest pull.

**Drift after N cycles, out and back, puppet only, 200 cycles** (mm: hand / hips / foot / chest). The v1 report: hand 17 mm, hips 4.5 mm (50 cycles, 5 steps per leg, re-read from the rig, rest prior). Review: with the press prior and the press orientation hand 41 mm and hips 264 mm after 50 cycles (pelvis tilt 17.8 deg), with no prior 155 mm for the hand after 200 cycles.

Start pose `rest`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 3.2 / 4.2 / 7.9 / 0.5 | 16.9 / 4.5 / 10.5 / 0.6 | 17.0 / 5.3 / 10.6 / 0.8 | 17.0 | 13.2 | 12 |
| press | 2.5 / 32.7 / 119.9 / 53.1 | 75.2 / 343.8 / 430.3 / 60.1 | 114.4 / 341.7 / 439.2 / 62.4 | 439.2 | 4.5 | 4 |
| press_a | 2.4 / 34.2 / 109.8 / 49.6 | 72.7 / 329.6 / 428.8 / 59.9 | 108.3 / 334.4 / 431.3 / 62.1 | 431.3 | 7.8 | 8 |
| press_b | 1.3 / 32.7 / 163.1 / 87.7 | 51.2 / 343.8 / 271.3 / 100.6 | 127.0 / 341.7 / 270.5 / 106.1 | 341.7 | 5.2 | 4 |
| press_c | 0.9 / 25.9 / 199.5 / 32.1 | 30.9 / 348.6 / 289.7 / 83.0 | 54.5 / 421.5 / 287.7 / 86.0 | 421.5 | 8.3 | 8 |
| press_bc | 0.9 / 25.9 / 163.1 / 21.4 | 30.9 / 348.6 / 271.3 / 70.8 | 55.7 / 421.5 / 270.5 / 75.5 | 421.5 | 9.1 | 8 |
| press_abc | 0.9 / 164.9 / 68.3 / 21.0 | 30.7 / 646.4 / 276.2 / 97.5 | 55.1 / 624.9 / 274.2 / 107.4 | 624.9 | 14.5 | 12 |
| press_d | 1.0 / 61.8 / 37.5 / 42.6 | 5.7 / 66.3 / 281.8 / 52.6 | 17.3 / 75.9 / 290.5 / 68.5 | 290.5 | 6.3 | 5 |
| press_e | 3.3 / 25.7 / 27.9 / 30.8 | 122.4 / 26.8 / 103.7 / 31.6 | 271.8 / 29.9 / 128.6 / 32.9 | 271.8 | 5.5 | 4 |
| press_de | 2.0 / 62.7 / 36.3 / 44.0 | 10.6 / 66.4 / 95.6 / 52.5 | 19.3 / 70.5 / 195.2 / 54.6 | 195.2 | 5.7 | 4 |

Start pose `crouch:0.4`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 483.2 / 81.2 / 543.8 / 79.5 | 484.8 / 81.3 / 548.7 / 98.8 | 485.1 / 81.4 / 548.6 / 98.2 | 548.6 | 9.8 | 8 |
| press | 0.7 / 1.3 / 28.7 / 14.9 | 27.6 / 75.7 / 407.7 / 315.7 | 73.9 / 217.6 / 389.5 / 377.4 | 389.5 | 4.0 | 4 |
| press_a | 0.8 / 1.3 / 27.0 / 10.9 | 31.2 / 75.3 / 403.7 / 302.1 | 62.5 / 211.0 / 384.8 / 371.5 | 384.8 | 5.3 | 5 |
| press_b | 0.4 / 1.3 / 11.0 / 14.3 | 19.5 / 75.7 / 230.2 / 426.4 | 74.9 / 217.6 / 241.7 / 528.0 | 528.0 | 4.6 | 4 |
| press_c | 0.6 / 0.6 / 12.6 / 2.9 | 22.8 / 33.3 / 251.8 / 124.7 | 48.6 / 125.1 / 255.1 / 283.2 | 283.2 | 7.2 | 7 |
| press_bc | 0.8 / 0.6 / 11.0 / 2.7 | 27.6 / 33.3 / 230.2 / 125.4 | 55.1 / 125.1 / 241.7 / 365.3 | 365.3 | 7.2 | 6 |
| press_abc | 0.8 / 0.6 / 10.6 / 2.9 | 27.9 / 33.1 / 229.3 / 130.5 | 55.1 / 124.5 / 241.8 / 374.8 | 374.8 | 11.1 | 10 |
| press_d | 1.5 / 3.8 / 1.7 / 3.4 | 42.4 / 19.4 / 84.1 / 23.2 | 126.5 / 62.2 / 245.6 / 163.4 | 245.6 | 5.9 | 4 |
| press_e | 0.1 / 0.4 / 0.1 / 8.1 | 3.0 / 0.4 / 4.1 / 8.1 | 8.7 / 0.4 / 16.1 / 8.1 | 16.1 | 3.7 | 3 |
| press_de | 2.2 / 3.8 / 1.5 / 10.0 | 26.1 / 3.8 / 50.2 / 10.2 | 55.6 / 3.8 / 174.7 / 16.5 | 174.7 | 4.6 | 3 |

Start pose `reach:0.4+crouch:0.3`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles

| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |
|---|---|---|---|---|---|---|
| legacy | 409.8 / 188.3 / 454.7 / 301.9 | 542.2 / 188.3 / 459.0 / 304.2 | 542.2 / 188.4 / 458.6 / 303.9 | 542.2 | 10.9 | 10 |
| press | 4.1 / 2.3 / 38.6 / 17.4 | 164.6 / 120.6 / 430.4 / 306.7 | 333.4 / 293.1 / 411.0 / 429.6 | 429.6 | 4.1 | 4 |
| press_a | 3.9 / 2.3 / 35.9 / 12.6 | 156.0 / 120.3 / 427.9 / 291.8 | 329.1 / 288.5 / 406.7 / 698.5 | 698.5 | 6.8 | 6 |
| press_b | 4.9 / 2.3 / 15.3 / 17.5 | 170.2 / 120.6 / 246.6 / 400.7 | 323.9 / 293.1 / 248.7 / 519.0 | 519.0 | 3.9 | 3 |
| press_c | 3.8 / 0.9 / 17.5 / 3.3 | 137.2 / 50.2 / 269.9 / 129.3 | 242.8 / 179.5 / 264.8 / 257.0 | 264.8 | 7.5 | 8 |
| press_bc | 4.1 / 0.9 / 15.3 / 3.0 | 138.9 / 50.2 / 246.6 / 130.4 | 234.2 / 179.5 / 248.7 / 331.6 | 331.6 | 7.6 | 6 |
| press_abc | 4.1 / 0.9 / 14.7 / 3.1 | 138.7 / 49.9 / 246.2 / 133.0 | 234.9 / 178.4 / 248.8 / 347.6 | 347.6 | 12.2 | 10 |
| press_d | 2.1 / 4.8 / 2.2 / 3.9 | 58.1 / 27.1 / 105.2 / 25.1 | 152.3 / 78.2 / 239.0 / 141.9 | 239.0 | 5.8 | 4 |
| press_e | 10.9 / 0.5 / 0.1 / 8.1 | 434.7 / 0.5 / 4.9 / 8.1 | 750.3 / 0.7 / 18.8 / 8.1 | 750.3 | 3.8 | 3 |
| press_de | 4.5 / 4.8 / 1.4 / 10.0 | 98.1 / 4.9 / 43.2 / 10.4 | 183.8 / 5.3 / 184.0 / 30.4 | 184.0 | 4.6 | 3 |

**Reading the drift tables.** The v1 behaviour is bounded because the rest prior pulls everything home, and that is the pull that collapses a posed character on the first touch (81 to 544 mm at cycle 1 from a posed start). With the press reference alone (`press`) the drift grows without a visible limit in the posed starts (389 mm foot, 377 mm chest after 200 cycles) and the pelvis tilts (14.7 deg). The pelvis rule as asked (b) and the stiffness table (c), alone or together (`press_b`, `press_c`, `press_bc`), do not bound it either: 125 to 528 mm in the posed start (hips 125 mm with (c), 218 mm with (b)). The default `press_e` ends below 20 mm on 7 of 12 cases (all four joints from the posed start `crouch:0.4` except the foot at 16.1 mm; hips, foot and chest from the extended-arm start). Its weak cases are the hand from the straight rest pose (272 mm) and from the extended arm (750 mm), the foot from the rest pose (129 mm), and the hips and chest from the rest pose (30 and 33 mm, constant from cycle 1: a straight leg is a singular pose). The direction prior alone and with the rules (`press_d`, `press_de`) fixes the hand from rest (17 and 19 mm) and not the posed starts (126 and 56 mm hand, 246 and 175 mm foot).

**Why separate drags drift (inference, from these numbers).** With a prior toward the pose at press, a drag out takes the minimal change of the joints that reaches the target; the drag back takes the minimal change from the new pose. Where the Jacobian differs at the two poses (arm near extension, a leg near straight) the way back does not undo the way out, and the difference stays in the redundant joints. In the extended-arm start the target is beyond the arm's reach, the spine bends 3.5 deg to help, and comes back by only 0.7 deg: a ratchet of 0.4 deg per cycle. Any pull toward a fixed pose would cancel it, and a pull toward the rest pose does what v1 did.

**Tour: 200 drags, every second one back to the base place, drift after the 100th return** (mm; posed start `crouch:0.4`):

| formulation | return magnet | hand | hips | foot | chest | worst |
|---|---|---|---|---|---|---|
| legacy | off | 468.8 | 80.9 | 545.4 | 90.1 | 545.4 |
| press | off | 27.2 | 72.3 | 119.7 | 317.9 | 317.9 |
| press_d | off | 12.1 | 15.7 | 46.1 | 19.1 | 46.1 |
| press_e | off | 50.9 | 0.0 | 7.4 | 2.4 | 50.9 |
| press_de | off | 59.4 | 2.9 | 26.9 | 2.9 | 59.4 |
| legacy | on | 473.1 | 81.5 | 544.3 | 106.2 | 544.3 |
| press | on | 4.2 | 9.4 | 15.3 | 117.1 | 117.1 |
| press_d | on | 2.1 | 2.0 | 6.3 | 2.9 | 6.3 |
| press_e | on | 7.5 | 0.3 | 0.5 | 5.6 | 7.5 |
| press_de | on | 3.9 | 1.4 | 2.9 | 5.8 | 5.8 |

**Drift through the rig** (FK limbs, posed start, 200 cycles; deform joints of the rig against the start; the pose comes from the rig at every press, or is kept between drags and used when the rig state is unchanged, or the same with the return magnet):

| variant | formulation | role | c1 | c10 | c50 | c100 | c200 | local rot max deg (c200) |
|---|---|---|---|---|---|---|---|---|
| re-read at every press | legacy | hand | 483.2 | 484.6 | 485.8 | 488.6 | 500.6 | 59.3 |
| re-read at every press | legacy | hips | 81.2 | 81.2 | 81.2 | 81.2 | 81.2 | 6.0 |
| re-read at every press | legacy | foot | 543.8 | 548.7 | 548.7 | 548.6 | 548.7 | 64.7 |
| re-read at every press | legacy | chest | 79.5 | 99.0 | 99.2 | 679.7 | 782.5 | 45.2 |
| re-read at every press | press | hand | 1.7 | 6.3 | 27.2 | 46.6 | 73.6 | 2.5 |
| re-read at every press | press | hips | 1.3 | 16.7 | 75.7 | 133.8 | 217.1 | 16.2 |
| re-read at every press | press | foot | 28.8 | 215.2 | 408.8 | 406.6 | 395.3 | 24.4 |
| re-read at every press | press | chest | 14.9 | 135.0 | 315.7 | 348.4 | 377.4 | 48.4 |
| re-read at every press | press_e | hand | 0.1 | 1.1 | 5.2 | 9.5 | 16.8 | 2.2 |
| re-read at every press | press_e | hips | 0.4 | 0.7 | 1.9 | 3.0 | 4.0 | 0.3 |
| re-read at every press | press_e | foot | 0.2 | 0.8 | 4.1 | 8.1 | 16.1 | 2.9 |
| re-read at every press | press_e | chest | 8.1 | 8.1 | 8.2 | 8.2 | 8.1 | 1.1 |
| remembered pose, validated | press | hand | 0.7 | 6.4 | 27.6 | 47.1 | 73.9 | 2.5 |
| remembered pose, validated | press | hips | 1.3 | 16.7 | 75.7 | 134.0 | 217.6 | 16.2 |
| remembered pose, validated | press | foot | 28.7 | 215.3 | 407.7 | 403.5 | 389.6 | 23.7 |
| remembered pose, validated | press | chest | 14.9 | 135.1 | 315.7 | 348.3 | 377.4 | 48.5 |
| remembered pose, validated | press_e | hand | 0.1 | 0.7 | 3.0 | 5.2 | 8.7 | 0.6 |
| remembered pose, validated | press_e | hips | 0.4 | 0.4 | 0.4 | 0.4 | 0.4 | 0.1 |
| remembered pose, validated | press_e | foot | 0.2 | 0.8 | 4.1 | 8.1 | 16.1 | 2.0 |
| remembered pose, validated | press_e | chest | 8.1 | 8.1 | 8.1 | 8.1 | 8.1 | 1.0 |
| remembered pose + return magnet | press_e | hand | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | hips | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | foot | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |
| remembered pose + return magnet | press_e | chest | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.0 |

IK through the rig, 100 cycles, hand / hips / foot / chest: constant 33.55 mm as found and 21.54 mm with stretch off from cycle 1 to cycle 100 (no growth): it is the difference between the pose read back from the IK rig and the pose written (the first press moves the rig by that much), not a drift.

**Smoothness of long drags** (200 mouse moves out and 200 back, the drags reach, crouch and knee at size 0.5; step = largest joint move between two moves; no magnet):

| formulation | step median mm | step max mm | max / median | iterations median (max) | ms median (p95) |
|---|---|---|---|---|---|
| legacy | 1.95 to 3.92 | 5.57 | 1.3 to 1.5 | 6 to 7 (15) | 7.3 to 8.0 (16.7) |
| press | 1.62 to 3.89 | 5.46 | 1.4 to 1.7 | 2 to 4 (8) | 2.4 to 4.2 (8.5) |
| press_a (each move from the press pose) | 1.62 to 4.14 | **173.79** | 1.4 to **42** | 14 to 15 (15) | 13.9 to 14.6 (18.2) |
| press_e (default) | 1.50 to 2.66 | 52.17 (knee) | 1.4 to 1.5, knee 19.6 | 2 to 3 (15) | 3.0 to 4.0 (9.5) |
| press_de | 1.20 to 1.52 | 46.96 (knee) | 5.4 to 38.6 | 3 to 6 (15) | 4.5 to 8.1 (19.9) |
| press_e with the magnet | 1.52 to 2.98 | 52.17 | 2.8 to 17.5 | 3 to 4 (15) | 3.7 to 4.9 (18.4) |

(a) costs 3 to 7 times the iterations of the sequential solver and is not smoother: the 174 mm step is a different local solution for a far target in a crouch. The magnet raises the largest step between two moves from about 3 mm to 6 to 9 mm in the reach and crouch drags (the pull onto the kept pose). In the knee drag the default jumps 52 mm at the move where the target becomes unreachable.

**Decision.** Default `press_e` with the return magnet as an option (`drag_op.init(magnet=True)`, `--magnet` in the headless tests; it was not used in any window run). Reasons: zero change on touch, no pelvis tilt, no free joint moves, pins held, smallest iteration count and time of the formulations that hold the pelvis, bounded drift on most cases and exact return with the magnet. Against it: it does not follow a limb target beyond the limb's reach (the user drags the body for that), and the hand from a straight or extended arm drifts without the magnet.

### Writer: parentless controls that follow another bone (R3)

In memory only. The IK target of the first IK limb (`hand_ik.L`) unparented, a Child Of constraint or an Armature constraint to the body control (`torso`), joint error (mm) of the fit, three drags at 0.5 (reach, crouch, twist). The follower's residual (where the control ended against where the writer put it) is 0.00 mm in all v2 rows.

| rig | v2 writer reach / crouch / twist | v1 writer reach / crouch / twist | updates (v2) |
|---|---|---|---|
| as built (parented) | 4.30 / 28.29 / 0.04 | same | 4 / 3 / 4 |
| unparented + Child Of | 4.30 / 28.29 / 0.04 | 3 244.6 (not settled) / 3 167.9 / 3 168.9 | 4 / 3 / 4 |
| unparented + Armature | 4.30 / 28.29 / 0.04 | 16.4 / 207.9 / 17.5 | 4 / 3 / 4 |

(The numbers are IK as found, so they carry the IK stretch error of the unchanged rig.) The review found the frozen writer 66 to 562 mm off on the same kind of case.

### Window: corrected clock, undo, write modes

Light mesh (666 vertices), 40 moves along a smooth path, hand drag (80, 90) px; `-t 1`; GPU NVIDIA GeForce RTX 4090, backend Vulkan, GPU subdivision preference on (the file's Subdivision modifier is off in the viewport and sits after the Armature modifier; the baked meshes have none). Milliseconds, median / p95. Clock = handler start to the first `POST_PIXEL` draw callback after the handler ended. v1's "event to end of redraw" contained no draw (the draw stamp came from a redraw before the handler ran: in v2 39 of 40 moves in each (a) run again show such a stale draw before the handler, which is why the clock starts at the handler).

| run | solver | write | update | handler | handler end to draw callback | handler start to draw callback | v1 report "event to end of redraw" | review (corrected) |
|---|---|---|---|---|---|---|---|---|
| (a) FK, light | 10.8 / 14.1 | 0.7 / 0.8 | 1.7 / 2.1 | 13.4 / 17.2 | 3.4 / 3.7 | **16.8 / 21.0** | 15.4 / 21.1 | 13.5 / 17.9 |
| (a) IK, light | 10.9 / 13.9 | 0.9 / 0.9 | 1.6 / 2.0 | 13.5 / 16.7 | 3.4 / 3.6 | 16.9 / 20.2 | 15.7 / 22.0 | |
| (b) skeleton lines, light | 10.8 / 14.0 | 0 | 0 | 10.8 / 14.1 | 2.7 / 3.4 | 13.7 / 17.5 | 12.8 / 19.1 | 10.0 / 14.5 |
| (a) FK, hips dragged | 5.3 / 12.7 | 0.7 / 0.8 | 1.6 / 2.2 | 7.6 / 15.5 | 3.3 / 3.7 | 11.1 / 19.2 | 14.7 / 19.1 | |
| (a) FK, write mode `keep` | 10.9 / 14.0 | 0.7 / 0.8 | 1.7 / 2.2 | 13.4 / 16.6 | 3.5 / 4.0 | 16.9 / 20.0 | | |
| (a) FK, v1 solver (`legacy`) | 8.8 / 14.4 | 0.7 / 0.8 | 1.8 / 2.2 | 11.3 / 17.4 | 3.5 / 3.9 | 14.6 / 21.3 | | |
| (a) FK, 169 986 vertices (baked) | 13.3 / 16.1 | 0.8 / 0.8 | 12.1 / 12.4 | 26.4 / 29.0 | 28.9 / 29.4 | **55.3 / 58.1** | | 31.1 / 36.3 (subdivision before the Armature modifier) |
| (b) 169 986 vertices | 12.8 / 15.5 | 0 | 0 | 12.9 / 15.5 | 2.8 / 3.3 | 15.6 / 18.6 | | 9.9 / 14.5 |
| (a) FK, 679 938 vertices (baked) | 13.4 / 16.2 | 0.8 / 1.0 | 44.2 / 45.8 | 59.3 / 61.7 | 74.1 / 91.8 | **132.2 / 142.7** | | 53.6 / 69.1 |
| (b) 679 938 vertices | 12.9 / 15.5 | 0 | 0 | 12.9 / 15.6 | 2.8 / 3.4 | 15.6 / 18.8 | | 9.8 / 14.0 |

A redraw with nothing changed: 9.7 / 13.6 ms median / p95 (v1: 10.3 / 16.1). Release (fit and keys): 10.2 ms and 0.5 ms (4 updates, 69 channels) FK light, 7.2 ms (3 updates) IK, 5.2 ms (2 updates) hips. Undo / redo of a drag at 170k vertices 25.4 / 24.7 ms, at 680k 56.0 / 57.3 ms (review: undo 22 ms and 39 ms; light 15 ms). The solver is slower than in v1 in the window (10.8 ms against 8.8 ms for the v1 solver in the same run, 10 against 9 iterations): the default needs more iterations for the screen-plane drag than for the headless scripted drag (3 to 5). Headless one update of the baked meshes, one process, `-t 1`: 1.0 ms (666 vertices), 12.2 ms (169 986), 45.2 ms (679 938). The review's 2.2 and 6.6 ms were with default threads; the difference is the thread count, so the figures here describe single-threaded evaluation.

**Variant (a) against (b):** (a) puts the rig's own mesh on screen and costs per move the rig update and the redraw of the deformed mesh, 17 ms (light) to 132 ms (680k vertices); (b) draws the skeleton as lines at 14 to 16 ms at any mesh size and shows no mesh change until release. At 680k vertices (a) is 8 times slower than (b) on this machine with one thread. A skinned preview of the puppet (R5) matches the final FK mesh within 14.8 mm; it was not built into the operator.

**Undo steps per drag** (3 drags: hand right, hips, hand left; then 6 undo presses; the pose after each press compared with the pose after each drag; `undo_steps` in `part2_window_main.json`):

| operator bound as | active tool | undo presses to get back to the start | extra steps | selection after the drags |
|---|---|---|---|---|
| keymap of its own workspace tool (v2) | Puppet | 3 | 0 | none selected, no active object (unchanged) |
| add-on keymap `3D View` (v1) | Tweak (`builtin.select`) | 5 | 2 | the mesh selected and active (the press is first handled by the Tweak tool) |
| add-on keymap `3D View` | Select Box (`builtin.select_box`) | 3 | 0 | unchanged |

Undo is exact: after each undo the pose equals the pose after the previous drag (0.0 mm). Redo and undo cost 12.5 to 16 ms on the light file.

**Write modes** (one drag of the right hand, 25 moves, auto-key on; `write_modes` in the result file):

| rig state, tool mode | limb switches flipped by the tool | controls written | keyed channels | changes on the rig besides the controls |
|---|---|---|---|---|
| FK, `keep` | none | 23 | 69 | the new action (`RIG BIPED LightAction`), 227 f-curves / key points |
| IK, `keep` | none | 19 | 57 | the new action, 187 f-curves / key points |
| IK, `fk` | 8 (4 `IK_FK` 0 to 1, 4 `pole_vector` on to off) | 23 | 69 + 8 = 77 | the same, plus the 8 properties (keyed), plus 22 constraint states the rig's drivers change (8 IK constraints muted or unmuted, 14 Copy Transforms influences 1 to 0), 235 f-curves |
| FK, `ik` | 8 (4 `IK_FK` 1 to 0, 4 `pole_vector` off to on) | 19 | 57 + 8 = 65 | the same, 22 constraint states the other way, 195 f-curves |

In `keep` mode nothing else changed (no selection, no active object, no bone selection, no object properties, no constraint or IK stretch values); `changes_besides_controls` lists only the key data. In `fk` and `ik` mode the digest also shows what the rig does by itself when the switch changes: the drivers on the switch property mute or unmute the four IK constraints and change the influence of 14 Copy Transforms constraints on the ORG bones. The tool wrote only the 8 properties. v1 flipped every limb to its own mode and keyed the switches on every release (8 extra key points in each drag; the report says 77 channels, 235 key points).

**Remembered pose after undo** (v1: the first move changed the rig by 1 423 mm): one drag, undo, a zero-length drag at once: the remembered pose is rejected (the written channel values no longer equal what the last drag left), the pose is read from the rig (0.001 mm from it), the first move changes the rig by 0.004 mm.

### Heavy mesh, headless update cost (R6)

One write and one dependency update per move, 40 moves of the reach drag, FK, one process (`-t 1`). Median / p95 ms per update; baked plain mesh with only the Armature modifier (the file's own Subdivision modifier, after the Armature modifier and off in the viewport, removed):

| mesh | vertices | update ms | write ms |
|---|---|---|---|
| file mesh | 666 | 1.00 / 1.04 | 0.61 |
| subdivision level 4 baked | 169 986 | 12.19 / 13.18 | 0.66 |
| subdivision level 5 baked | 679 938 | 45.19 / 45.97 | 0.74 |

### The map (what is data now, checks)

`check` on the Rigify map: `problems` empty; rest pose puppet joints 0.0008 mm from the deform bones; each of the 20 FK controls alone (one joint turned 0.3 rad about each axis): at most 0.0023 mm at any joint; the switch values read back as FK and IK on all four limbs; FK fit (reach, crouch, step at 0.5) 0.0011 to 0.0013 mm; IK as found 4.3, 28.3, 4.6 mm and with stretch off 0.0045, 0.055, 0.0047 mm; no control more than 0.006 mm from where written; no written control without a parent or with a constraint on this rig. Notes printed: "IK stretch changes the chain length" for the three IK poses.

What the code reads from the map: joints, parents, tips, hinge joints (axis rule, bend range), limits (box on the rotation vector per ball joint, one anatomical axis rule), the forward and up of the character, the size (root, ground joints, ratio), the chains of the limbs (first three joints), the pinnable parts and which parts hold orientation, the solver rules (held joints, share groups, stiffness), the roles of the drift tests and the five test drags. A map for a quadruped could be written in this format (not run).

**What still is not data.** (1) Only ball and hinge joints; no sliding joints, no rotation about two axes, no segments that change length. (2) IK limbs have three joints and one pole; a four-bone leg with two poles is written in FK. (3) The pole target is placed from the pole's rest offset in the limb's bend frame. (4) The anatomical rule is one flexion axis rule per joint; ranges for hips, spine and neck are boxes. (5) The test drags are displacements of one joint in the character frame; the two-armed, two-legged shapes of the drift tests (hand, hips, foot, chest) and the names `reach`, `crouch`, `step`, `twist`, `knee` are fixed, the joints they use are data. (6) The up axis must be the armature's +Z or given in `frame.up`; heights and the ground are measured along it. (7) The default size ratio (0.925) is the biped's. (8) The reach rule, the swivel hold and the swivel chains assume limbs of three joints. (9) The map's `scenarios` and `roles` have to be written for each rig by hand. (10) Joint limits are the numbers of the 7175 study (guesses for the box limits, unchecked).

## What failed or needed fixing on the way

- **A whole batch of results was made with the wrong preset definitions** (the edit that rewrote the presets and set the default had not been applied; the old definitions and the old default `full` were in use). The drift, touch, tour, quality, smooth, rig and window results of that batch were thrown away (moved to `results/explore/first_final_wrong_presets/`) and everything reported here was rerun with the final definitions.
- **The first window run did not start the operator**: a Blender API difference (`Bone.select` does not exist in this build) in the change digest raised inside the operator. Fixed (selection state is read per head and tail).
- **Heavy-mesh window run crashed on restore** (an object reference dead after undo). Fixed (re-fetch by name).
- **Reach limit (`press_er`)** made the solution jump 807 mm inside one drag. The clamp point moves with the shoulder, and the solver chases it. Dropped.
- **Limb swivel hold (`press_es`)** with a Gauss-Newton step that ignored the dependence of the target on the state did not converge (the first version drifted to 960 mm); with the finite-difference Jacobian it converges and does nothing for the drift (hand 261 mm, foot 159 mm after 200 cycles from rest) and costs 16.8 ms. Dropped.
- **Soft world pins on everything the drag does not carry** (`press_eh`): target miss up to 85 mm, free joints moved 4.7 deg on average. Dropped.
- **Larger posture weights** (mu 0.03, 0.3; stiffness table x10, x100): drift stayed or grew (hand 10 to 197 mm, foot 58 to 246 mm). A weaker prior is not better either. Only the rules changed the result.
- **Clamping the drag error to 0.1 of the scale** (the v1 cost) makes a drag from the press pose stall (the cost is flat while the target is far). The v2 cost compares the true error; the clamp only limits the step. The `legacy` preset keeps the v1 cost.
- **Quick tour and drift tests from the straight rest pose overstate drift**: a straight leg is a singular pose (a 7 deg knee bend moves the knee 25 mm and the hips 3 mm). The posed starts are the better test; the rest start is reported too.

## Not checked

- Any other engine (the maps are for the per-engine testers; `MAP_GUIDE.md`, `TEST_INSTRUCTIONS.md`).
- Real mouse input (the events are simulated; the drag moves a few pixels per event); frame pacing with vsync; GPU time beyond draw callbacks (draw callback timestamps are CPU).
- Production meshes (the heavy meshes are this mesh subdivided and baked; weights are the subdivided weights).
- The window with the default threads (all window and heavy runs used `-t 1`).
- The remembered pose after edits the check cannot see (a change of a property the tool does not write that moves the pose, for example a follow slider on a parent bone that the map does not name; the state key covers every written channel, the switches and the frame).
- Selection, multi-object scenes, mirrored dragging, pins on hands, the heel and ball pivot options, fingers and face, tails.
- Interpolation other than the default Bezier; NLA; existing animation under the drag beyond the review's over-existing-keys check (not repeated).
- Whether the written keys play the same in an unmodified Blender.
- Joint limit accuracy (the ranges are from the 7175 study); the soft ankle penalty; ankle dorsiflexion 41.5 deg in the deepest crouch is above the 35 deg where the limit choice matters.
- Which joint carries the 5 deg IK twist in the crouch with stretch off.
- The return magnet in the window (all window runs have it off).
- The magnet with the rig changed between drags other than by the tool (the validity check is the same as for the remembered pose); more than one joint dragged in turn (the trail is cleared when the dragged joint changes).
- A drift formulation that bounds the hand drag without the magnet: not found.

## What the animator would notice

1. **Touching a joint does nothing to the pose.** Zero change on a zero-length drag, 0.004 mm at the rig in the window. Before (v1 behaviour) the pose collapsed by 19 to 53 cm on the first touch of another joint.
2. **The pelvis does not tilt and free joints do not turn** unless the drag needs it. A deep crouch no longer tilts the pelvis (v1 behaviour up to 45 deg, press reference alone 52 deg).
3. **A limb target that is beyond reach is not reached** (knee drag 30 mm short, other drags 0.1 to 5.5 mm): the body does not follow a limb. The solution can jump (52 mm in one mouse move) when the knee target crosses the limit of reach.
4. **Dragging back to where you started returns to the same pose** with the magnet; the dragged joint is held within 5.4 mm of a place it has been, and the pose is pulled onto the old pose between 5.4 and 26.8 mm (not used in the window runs). Without the magnet, repeated out-and-back drags of a hand slowly bend the spine and turn the arm (272 mm at the head after 200 cycles from a straight pose, 8.7 mm from a posed one); a foot drifts 16 mm after 200 cycles; the hips and the chest do not drift.
5. **IK limbs on Rigify are not where the puppet put them** while IK stretch is on: knee and elbow up to 28 mm (1.6 % of height) at the deepest crouch, the leg bones 4.9 % shorter. With stretch off 2 mm. A pose read from an IK rig differs from the pose written, 21.5 mm even with stretch off at the crouch start, and the first press moves the rig by that much.
6. **The mesh lags during an update-per-move drag**: the rig after one update is up to 25 mm from where it settles (FK reach); on release the mesh moves up to 0.7 mm (drags that end at rest) and up to the lag if released in motion.
7. **Cost of a move**: 17 ms (light mesh, 21 ms p95), 55 ms at 170k vertices and 132 ms at 680k vertices (single-threaded), against 14 to 16 ms at any size when only the skeleton lines are drawn.
8. **One drag is one undo step, the selection is untouched**; the tool does not flip IK/FK switches unless the write mode says so, and then it keys exactly the switches it flipped. A new action with the keys of the controls is added on the first release (227 key points for 23 controls and the switches in FK, 187 in IK).
9. **Hold over time**: pinned feet in FK slip 19 mm and 1.05 deg between two keys while the hips travel 287 mm; in IK 0.15 mm. Generated keys fix FK but break when a key is moved (103 mm).
10. **Release** takes 5 to 12 ms (fit 2 to 5 updates) and 0.5 ms to key.

## Files

- `code/`: frozen generic code (`puppet.py`, `puppet_tests.py`, `solver_study.py`, `check_map.py`, `drag_op.py`, `drag_run.py`, `run_headless.py`, `run_bfa.sh`, `launch_window.ps1`, `inspect_rig.py`, `make_tables.py`, `solver/skel_gen.py`, `solver/solve_gen.py`, `solver/ORIGIN.txt`), `code/maps/rigify__biped_light.json`, `code/FREEZE.txt`. Two files were edited between the first and the last run of the study (`run_headless.py`: the IK stretch wrappers for the touch and the rig-loop drift; `drag_run.py`: the undo mapping with two select tools and the restore of the baked mesh); every result in `results/` outside `results/explore/` was produced after the last edit of the file that made it; the hashes in `FREEZE.txt` are those of the final files.
- `MAP_GUIDE.md` (v2), `TEST_INSTRUCTIONS.md`.
- `results/`: `t1_t2_fit_shift_mesh.json`, `t3_roundtrip.json`, `t4_foot_hold.json`, `r3_writer.json`, `heavy_update_cost.json`, `part2_window_main.json`, `part2_window_heavy.json`, `check/check_map.json`, `solver/` (`quality_all.json`, `touch_fk.json`, `touch_ik.json`, `drift_*.json`, `tour_*.json`, `smooth_*.json`, `drift_rig_*.json`), `tables_v2.md` (all the study tables), `equivalence_v2_legacy_vs_v1.txt`, `explore/` (earlier states of the code and exploration runs, not final).
- `screens/`: `00_before.png`, `a_fk_after.png` (the Puppet tool active, after a drag), `a_ik_after.png`, `b_fk_after.png`, `a_fk_hips_after.png`, `a_keep_fk_after.png`, `heavy_169986.png`, `heavy_679938.png`, `99_end.png`.
- `tmp/`: logs and scratch (not part of the record).
