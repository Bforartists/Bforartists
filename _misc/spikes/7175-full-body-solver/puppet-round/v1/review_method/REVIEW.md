# Review of the puppet mode round trip test (#7175), rigify__biped_light

8 December 2026. Independent review of the puppet mode test (`PUPPET_REPORT.md`, `MAP_GUIDE.md`, `code/`, `results/`, `screens/`).
All numbers below were measured by me on `rigify__biped_light.blend` with a byte-identical copy of the frozen code
(`code_copy/`, all 15 sha256 in `FREEZE.txt` and the map hash checked) plus my own scripts. Same build as the tester
(Bforartists 5.3.0, Blender 5.4.0 Alpha, Vulkan, RTX 4090). Character height 1788 mm. `mixamo__biped_light.blend` was
opened once, read only (text dump), to judge the map format; nothing was run on it.

## Verdict

**Not fit for the engine runs as frozen. Fit after the fixes in "Required fixes" (items R1 to R7).** The core idea holds
on this rig: fitting FK controls to a solved skeleton is exact, plain keys round-trip exactly, IK keys hold feet. But
four of the report's conclusions are wrong or rest on a broken measurement, and the frozen code would hand the other
engines' testers the same faults:

| Claim in the report | Review result |
|---|---|
| FK fit 0.00 mm, up to 6.9 deg "hard to see" | **Holds** (real comparison, not a re-read). The 6.9 deg is pure twist about the bone, from Rigify's spine and thigh deform chains (Stretch To + bendy bones), not a gain or a shared control. Mesh effect up to 10.3 mm (spine), measured with a better mesh model |
| IK fit 4.3 to 28.5 mm, cause "segments shrink" | **Cause found: Rigify's IK stretch** (bones `ik_stretch` 0.1 with `use_stretch` on). The `IK_Stretch` property does not control it. With stretch off in memory: **0.00 to 0.04 mm** in 12 of 15 cases, 2.0 to 2.8 mm (pole, straight leg) in the 3 step cases |
| Zero-length drag on another joint moves 169 to 504 mm, cause "weak pull toward rest" | **Reproduced. Two causes, not one.** (a) The rest-pose prior is not weak for joints no task touches: it pulls them about 23 % per iteration and the solver runs up to its 15-iteration cap, so they collapse. (b) **Foot orientation pins hold the REST orientation**, not the orientation at press: a lifted or turned foot snaps flat, 92 to 331 mm, with any prior. Prior toward the press pose **plus** orientation held at press: **0.0 mm** in the solver on every grab in all 10 pose cases |
| Repeat drag drift 4.5 mm (hips) / 17 mm (hand), bounded | Under the tested solver it is **not drift but unfinished convergence** (30 more solves bring the hips to 0.0 mm, the hand to 4.9 mm), bounded by the same pull that causes the collapse. With the press-pose prior (needed to stop the collapse) separate drags **do accumulate**: 41 mm (hand) and 264 mm (hips, the pelvis tilts) after 50 cycles, still growing. Not bounded |
| FK feet slide 23.9 mm, generated keys fix it (1440 keys) | **Reproduced exactly.** IK keys hold on all my pose pairs (0.08 to 0.18 mm), also after retiming and linear interpolation. Generated keys break under every later edit (8 to 86 mm). IK is the right answer on this rig |
| Mesh shift 43.7 mm is the comparison model | **Holds.** Skinning the mesh with its own weights on the puppet joints gives 0.4 mm on the same crouch. But the report's "snap on release ≤ 2.9 mm" is an artefact of drags that end at zero speed: **during** a drag the written rig lags the settled rig by up to **38.8 mm** (FK) |
| Event to end of redraw 15.4 ms | **The redraw is not in that number.** In all 60 moves of every variant (a) run the draw stamp came from a redraw *before* the operator handled the move. Corrected clock: handler start to the post-move draw callback 13.5 ms median (light), 31 ms (170k vertices), 54 ms (680k) |
| One undo step per drag, exact | Undo is exact (pose and keys, also over existing keys), **but each drag leaves two undo steps**: the click falls through to selection. The report's "second undo 16.1 ms" was never checked |
| No bone names in the code | True for names; but the biped vocabulary is hard-wired in `puppet.py` and in the solver (topology, hinge set, limits, orientation pins, chains, size) |
| Hard 50 deg ankle limit changes nothing | The crouch at size 1.0 reaches **42.9 deg** dorsiflexion. A limit at 40 deg leaves the hips 7.6 mm short, at 35 deg 13 mm. Every other pose stays under 14 deg |

**Unproven:** anything on another engine; the round trip with real mouse input; production meshes in the window
(my heavy meshes are subdivided, see 7); the press-pose prior on a real drag in the window beyond zero-length touches.

## Findings by importance

### 1. Touching the character makes it snap: two causes, one fix tested (claim 3)

Protocol (`x_touch.py`, `x_touch2.py`, results `x3_touch_repeat.json`, `x3b_touch_repeat_press.json`): solve the
tester's five drags at size 0.5, fit, read the pose back from the rig, pin both feet where they are (the window
default), then a zero-length drag on **every** joint (20 grabs per pose, feet skipped). Max skeleton move, worst grab:

| solver | reach FK | crouch FK | step FK | twist FK | knee FK | iterations | solve ms |
|---|---|---|---|---|---|---|---|
| as tested (prior to rest, feet held at rest orientation) | 246 | 470 | 100 | 169 | 209 | 15 (cap) | 11 |
| prior off (mu 0) | 4.5 | 0.1 | **202** | 2.7 | **332** | 2 to 5 | 2 to 4 |
| prior to the press pose, feet at rest orientation | 4.5 | 0.1 | **100** | 2.7 | **196** | 2 to 15 | 2 to 14 |
| prior to the press pose, feet held at their press orientation | **0.0** | **0.0** | **0.0** | **0.0** | **0.0** | 5 | 4.8 |
| prior to rest, feet at press orientation | 243 | 386 | 0.0 | 163 | 31 | 15 | 14 |

With press prior + press orientation the rig, after writing the touch, moves 0.4 to 2.7 mm in FK (the read-back error
of the pose) and 8 to 35 mm in IK (the IK read-back error of finding 2). IK rows otherwise give the same picture. The tester's T3 reproduces exactly with the frozen code
(`results/rerun_frozen/t3_roundtrip.json`: 169 to 504 mm), but T3 used the drag's own pins (one foot for step and
knee), which hides cause (b).

- **Cause (a), the rest prior.** `M2DLS._prior` adds `mu * (-rv)` for every ball joint; with `mu = 0.003` and the
  damping floor `lam_min = 0.01` a joint that no pin or drag constrains moves `0.003 / 0.013 = 23 %` of the way to
  rest per accepted iteration. The solver usually runs to its cap of 15 iterations with the prior on (median 9, p95 15
  in the window; 2 to 3 with it off), so such joints end within a few percent of rest after one solve. It is "weak"
  only against the tasks; for free joints it decides everything.
- **Cause (b), orientation pins.** `solver_as` builds the orientation error as `log(W.T)`, which is the rotation back
  to identity (the rest orientation), for every pinned joint whose name starts with `foot`. `MAP_GUIDE.md` says so
  ("the solver keeps these at their rest orientation"). After a step or a knee lift the next press pins both feet
  (window default) and the lifted foot is pulled flat. This is the same "snaps when I touch it" failure, and turning
  the prior off makes it worse (no preference at all, 332 mm).
- **Fix tested** (`rv.py`, class `RefSolver`): the prior pulls toward the pose at press (`log(L_ref L^T)` per ball
  joint, same `mu`), and the orientation pin holds each pinned foot at its press orientation. From the rest pose it is
  identical to the tested solver (0.000 mm on reach, crouch, knee). Normal drag quality from a posed start (reach held,
  then crouch, knee or twist at 0.5): drag miss 0.0 to 1.1 mm (same as tested), pins 0.001 mm (tested: 1.9 mm, the
  rest-orientation pins fight the read-back feet), the earlier reach arm keeps its place (0 mm after crouch and knee,
  31 mm after twist, which moves that shoulder; tested: 350 to 385 mm), dragging out and back in one drag returns within
  0.3 to 0.4 mm (tested: 482 to 513 mm), 7 to 8 iterations, 7 to 8 ms.

### 2. IK fit error is Rigify's IK stretch (claim 2)

`x_ik.py` (`x2_ik.json`): the same 15 IK cases, four rig variants in memory.

| variant | joint max over 15 cases | per pose (max) | chain length ratio |
|---|---|---|---|
| as tested | 4.32 to 28.53 mm | reach 14.9, crouch 28.5, step 18.7, twist 20.9, knee 22.7 | 0.951 to 1.001 |
| `IK_Stretch` property = 0 | identical | identical | identical |
| bone `ik_stretch` = 0 on the 8 IK chain bones | 0.00 to 0.04 mm, step 2.0 to 2.8 mm | reach 0.01, crouch 0.04, step 2.8, twist 0.00, knee 0.01 | 1.000 |
| constraint `use_stretch` off | same as the line above | | 1.000 |

- The Rigify IK chain bones have `ik_stretch = 0.1` and the IK constraint `use_stretch = True`. Blender's IK then
  shortens the chain even when the target is in reach (ratio 0.951 at the deep crouch, 0.988 at the reach). The
  `IK_Stretch` custom property only drives a Limit Distance (over-extension); it does not stop the shortening.
- Not the pole: the out-of-plane part of the knee error is 0.0 mm in reach, crouch, twist and knee. Not the target
  placement: the ankle and wrist land within 0.04 to 0.19 mm in every case. Not the foot roll (left at rest).
- The step cases are the leg at full extension (reach ratio 1.000): there the knee plane is undefined and the residual
  2.0 to 2.8 mm is out of plane (pole). With stretch on, the straight leg also stretches to 1.0008 and the out-of-plane
  error is 14 to 18.7 mm.
- With stretch off, the IK cases keep angle errors of 5.1 to 5.5 deg in the crouch with exact positions (a twist; which
  joint was not checked).
- A writer cannot correct a shortened chain by moving the target or the pole. So "write to IK controls" is usable on
  this rig **only if the IK chain cannot change length**. The map must record it and the tool must check it
  (`fix_puppet.RigFix.ik_stretch_report()` lists the four Rigify chains as `can_change_length`).

### 3. Foot hold over time: IK keys, not generated keys (claim 5)

`x_hold.py` (`x4_hold.json`). Feet pinned at their rest place in both poses, keys on frames 1 and 20, slip = largest
distance of the foot and toe joints from their held place over all frames.

| pair (hips move) | IK | FK | FK + generated keys | after: key B moved 20 to 30 (IK / FK / gen) | linear interpolation | third key on 30 lifting a foot, auto-clamped handles | same, plain Auto handles |
|---|---|---|---|---|---|---|---|
| tester's (287 mm) | 0.16 | 23.93 | 0.09 (+1440 keys) | 0.16 / 24.0 / **49.2** | 0.14 / 24.0 / 17.2 | 0.16 / 39.4 / 24.1 | 63.2 / 60.6 / 55.5 |
| large (438 mm) | 0.18 | 65.4 | 0.09 | 0.18 / 65.6 / **85.8** | 0.17 / 65.6 / 33.9 | 0.18 / 63.2 / 8.3 | 63.2 / 86.4 / 65.9 |
| hips turn (+14.7 to -14.7 deg) | 0.08 | 4.3 | 0.59 | 0.08 / 4.3 / 22.4 | 0.08 / 4.3 / 6.3 | 0.08 / 5.6 / 0.6 | 63.3 / 49.7 / 71.0 |

(mm. The turn reached 14.7 deg each way of the 25 deg asked; the pins held it back.)

- The tester's numbers reproduce exactly (23.93 / 0.16 / 0.09 mm, 1440 added keys).
- IK keys hold the foot on every pair and survive retiming, linear interpolation and a later third key with Blender's
  default handles. **On this rig "key the legs in IK while a foot is pinned" is the right answer; the generated keys
  are not needed** and are fragile: they are tied to the frames and to the hip curve they were solved for. Moving a
  key, changing interpolation or adding a key elsewhere changes the hips between the keys and the foot slides again
  (6 to 86 mm), with 1440 keys left to clean up.
- With plain Auto (unclamped) handles every method overshoots by about 63 mm between two equal keys once a third,
  different key exists. That is interpolation, not the tool, but a pin that must hold over time should key with
  clamped or linear handles on the pinned controls.
- Cost of IK here: the knee sits up to 29 mm off the puppet while stretch is on (finding 2). The slip itself is not
  affected.

### 4. The window clock did not include the redraw (claim 7)

In `results/part2_window.json`, for all 60 moves of each variant (a) run, `to_draw_start_ms` is smaller than
`deliver_ms`: the draw callback that ended the wait ran **before** the operator handled the move (a redraw caused by
the cursor event itself). `total_ms - (deliver_ms + handler_ms)` has a median of 0.03 to 0.04 ms. So "event to end of
redraw" (15.4 ms) is event to end of the handler; the "5.5 ms event loop wait" is the harness's own polling.

Corrected clock (`w_run.py`): draw callbacks are stamped in `POST_PIXEL` and `PRE_VIEW` handlers and only the first
stamp after the handler finished counts. 40 moves per run, median / p95 ms:

| run | solver | write | rig update | handler | handler end to draw callback | handler start to draw callback |
|---|---|---|---|---|---|---|
| (a) light, 666 vertices | 7.2 / 11.8 | 0.7 | 1.5 | 9.6 / 14.3 | 3.8 / 4.2 | **13.5 / 17.9** |
| (b) light | 7.2 / 11.6 | 0 | 0 | 7.2 / 11.7 | 2.7 / 3.2 | 10.0 / 14.5 |
| (a) 169 986 vertices | 7.2 | 0.8 | 9.7 | 18.0 / 22.3 | 13.1 / 14.0 | **31.1 / 36.3** |
| (b) 169 986 | 7.1 | 0 | 0 | 7.2 | 2.8 | 9.9 / 14.5 |
| (a) 679 938 vertices | 7.5 | 0.8 | 25.0 | 33.8 / 39.3 | 19.4 / 30.8 | **53.6 / 69.1** |
| (b) 679 938 | 6.9 | 0 | 0 | 7.0 | 2.8 | 9.8 / 14.0 |

Release (fit + keys): 8.8 ms light; 48 ms (a) / 58 ms (b) at 170k; 120 / 150 ms at 680k. One undo: 15 ms light,
22 ms at 170k, 39 ms at 680k.

- **Heavy mesh method.** A Subdivision Surface modifier (levels 4 and 5) was put *before* the Armature modifier in
  memory, so the armature deforms the dense mesh on the CPU every update. The file's own Subdivision modifier (after
  the Armature) is off in the viewport. That stack also re-subdivides every update, so it overstates a production
  mesh: headless (`x_heavy.py`, `x6_heavy.json`), one update costs 10.4 ms (170k) and 28.0 ms (680k) with the stack,
  but 2.2 ms and 6.6 ms when the subdivided mesh is baked into plain mesh data with only the Armature modifier. The
  draw part after the handler (13 to 19 ms, mostly rebuilding the deformed mesh's GPU buffers) does scale with the
  vertex count. Estimate for a production 680k-vertex character in variant (a): 7 + 1 + 7 + 19 ≈ 34 ms per move.
- `wm.redraw_timer` gave 0.3 ms (`DRAW`, CPU submission only) and 5 to 9 ms (`DRAW_WIN_SWAP`, vsync noise). Neither
  measures GPU completion; I did not use them.
- **Solver 7.2 ms vs headless 6 to 9 ms: consistent** (same code; T1 solver medians 4.8 to 8.5 ms). The posture prior
  costs about 4 ms because of finding 1 (a): with it the solver needs median 9 and often the cap of 15 iterations, without
  it 2 to 3. The press-pose prior needs 5 to 8.
- Variant (b) stays at about 10 ms at any mesh size, but shows lines, not the mesh.

### 5. What the animator sees during a drag (claim 6)

`x_fit.py` (`x1_fit.json`), sizes 0.5 and 1.0.

- **Better mesh comparison.** I skinned the rest mesh with its own vertex weights, each deform bone driven by its
  puppet joint (`rv.lbs_coords`). Puppet-skinned mesh vs the rig's mesh after release: **FK 0.3 to 10.3 mm** (worst:
  reach 1.0, spine region, the twist of finding 6), crouch 1.0 **0.4 mm** where the rigid model gave 43.7 mm. IK 12.8
  to 33.4 mm (the knee error of finding 2). So the report's explanation of the 43.7 mm is right, and a skinned puppet
  preview would match the final FK mesh within about 1 cm.
- **Puppet lines vs mesh (variant b).** The lines are the solved skeleton; the rig's deform joints after release are
  0.00 mm from them in FK and up to 28.5 mm in IK. The mesh itself jumps at release from rest to the pose (the mesh does
  not move during a (b) drag).
- **Lag during a drag (variant a).** Every fourth move I compared the rig after its one update with the fully settled
  rig for the same move. The mesh differs by up to **38.8 mm** (crouch 1.0 FK), 35.4 (knee 1.0), 27.3 (crouch 0.5),
  22.2 (reach 1.0); IK at most 7.6 mm. The torso correction is applied one move late, and the FK legs hang from it. The
  report's snap of at most 2.9 mm is measured after the last move of a smoothstep drag, which ends at zero speed. A
  release in mid-motion snaps by up to the lag.

### 6. The 6.9 deg and the 0.00 mm (claim 1)

- The comparison is genuine: `shift()` compares the solved pose (never re-read) with the deform bones' heads and tails
  after the fit loop's dependency updates. Positions are exact by construction in FK because the puppet's segments are
  the deform bones' rest segments and the writer copies rotations; it validates the writer, it is not luck.
- Every FK angle error is **twist about the deform bone, swing 0.00 deg** (spine1 6.90, spine2 3.45, thigh 1.4 to 2.9
  at size 1.0). Rigify's `DEF-spine.001` copies `tweak_spine.001`, which hangs under `spine_fk` (the hips control), then
  Stretch To the next tweak. So its head matrix carries the hips' twist, not `spine_fk.001`'s; the bendy bone spreads
  the twist along its 8 segments (segment angles 7.2, 5.8, 4.4, 3.0, 1.7, 0.7, 1.2, 2.4, 3.6 deg at reach 1.0). Thighs
  are the same kind of twist split (two deform bones with Stretch To). Not a gain, not a shared control.
- Mesh effect: up to 10.3 mm (spine and neck region, reach 1.0), from the skinned comparison above.

### 7. Undo, re-read and what the press does (claim 8)

`w_run.py`, `w_undo3.py` (`w_window.json`, `w_undo3.json`), FK, auto-key on, variant (a).

| check | result |
|---|---|
| undo after a drag | pose 0.0 mm, all 235 keys removed, 15 ms |
| redo | pose 0.0 mm, 235 keys, identical values |
| drag over existing keys (frame 20), one undo | key values back exactly (max difference 0.0), pose 0.0 mm: keys and pose are one undo |
| **three drags, then undo 7 times** | undo 1: state after drag 2; undo 2: **no change**; undo 3: after drag 1; undo 4: no change; undo 5: start; undo 6: selection changes. **Each drag leaves two undo steps**; the extra one is the click falling through to object selection (the mesh became the selected, active object) |
| re-read at press, right after redo | read pose 1.0 mm from the rig; touch moves the rig 1.1 mm |
| at frame 10, between keys on 1 and 20 | read 8.3 mm off; touch: rig moves **590 mm** with the tested solver, **19.7 mm** with the press prior |
| after a hand edit of a control the map does not write (`chest`) or does write (`forearm_fk.R`) | read 1.0 / 1.6 mm; touch: 879 / 785 mm tested solver, **1.9 mm** press prior; the hand-edited values are kept |
| after an unrelated edit and its undo | rig unchanged (0.0 mm), read 1.0 mm, touch 1.4 mm |
| rig in IK, tool set to FK | the press flips every limb switch to FK; read 9.4 mm, rig moves 8.0 mm, and the release keys the switch to FK on that frame |

- Re-reading at press holds in every case; what goes wrong afterwards is the solver (finding 1). The read itself is 1 to
  8 mm off in FK (puppet joints rebuilt from deform rotations) and inherits the IK error in IK.
- The 1.4 m jump after undo with the remembered skeleton was not rerun. Its size is the one-update transient: any large
  change written with a single update overshoots (first-move changes of 1152 to 1278 mm for a settled change of 785
  to 879 mm above; variant (b)'s release starts with a 1018 mm change before settling).

### 8. Repeat drags (claim 4)

T5 protocol, FK, re-read at each press, 5 solver steps per leg (`x3_touch_repeat.json` 200 cycles for the tested
solver and mu 0; `x3b_touch_repeat_press.json` 50 cycles for all variants). Max joint distance from the start:

| solver | hand, cycle 1 / 10 / 50 / 200 | hips, cycle 1 / 10 / 50 / 200 | after 30 more solves (hand / hips) |
|---|---|---|---|
| tested (rest prior) | 3.5 / 14.5 / 17.0 / 17.0 | 4.5 / 4.5 / 4.5 / 4.5 | 4.9 / 0.0 |
| mu 0 | 1.0 / 3.5 / 26.1 / 154.7 | 7.6 / 48.2 / 48.1 / 48.0 | unchanged |
| press prior + press orientation | 1.0 / 9.9 / 40.7 / - | 11.8 / 100.3 / 263.6 / - | unchanged |

- Not the fit (FK rig = puppet to 0.001 mm), not the read (re-read and memory give the same numbers in the report),
  not joint limits (the clamp at read changes rotations by 0.0008 to 0.019 rad). With the tested solver it is the
  solver stopping before it has converged (5 steps per leg, iteration cap): extra solves remove it. It is bounded
  only because the rest prior pulls everything home, the force that causes finding 1.
- With a press-pose reference, separate drags leave the redundant joints where the last drag put them. The other hand
  moves 0.8 mm per cycle through the spine; in the hips cycle the pelvis tilts a little more each time (17.8 deg after
  50 cycles, head 264 mm). That is not bounded in 50 cycles. Starting from a crouch, the tested solver "drifts" 530 mm
  in cycle 1: that is the collapse, not drift.
- For hundreds of drags this means: the reference must be the press pose (or touching collapses the pose), and the
  joints a drag passes through need an explicit rule. Holding the pelvis orientation during a hips drag would remove the
  tilt; not tested.

### 9. The map and the biped vocabulary (claim 9)

- `puppet.py`, `puppet_tests.py`, `drag_op.py`, `drag_run.py` contain no bone names. The **joint ids** are hard-wired,
  and deeper than the guide says: `puppet.ORDER` fixes the 27 joints and their parents (the map's `parent` field is
  never read); `_build_skeleton` builds hinges for `uarm/farm/hand` and `thigh/shin/foot`; `Rig.scale` uses `hips` and
  `foot_*`; `scenario()` uses `hand_R`, `uarm_L`, `shin_L`; in the solver `skel.LIMITS` and `HINGES` are keyed by name
  prefix, hands are locked to the forearm by name, `skel2` rules are per name, `character_frame` needs `toe_end` and
  `foot`, `solver2.CHAINS` names hands and feet, and orientation pins apply only to joints whose name starts with `foot`.
- To lift it: build the skeleton from the map's joints and parents; give each joint a kind (ball, hinge with axis,
  fixed) and limits in the map or the rig description instead of by name; take the forward axis and size from the map;
  make orientation pins a per-pin flag. The numerical core (`fk_vec`, `_jac`, `_apply`, the LM loop) already works on
  arrays of any length. A non-biped needs this; a biped with one spine bone or no toe needs it too.
- **Mixamo control rig** (dump `results/mixamo_inspect.txt`, draft map `maps_draft/mixamo__biped_light.draft.json`,
  not run): the format describes it (25 deform bones map 1:1 to the 27 ids, FK controls 1:1, body control `Ctrl_Hips`,
  switches `ik_fk_switch` on the IK hand and foot controls, IK chains without stretch). Two gaps:
  1. The poles and IK hands/feet have **no parent and follow another bone through a Child Of constraint** (arm poles
     follow `Ctrl_Hips`, the control the writer moves; leg poles follow the foot IK control). `Rig.write()` takes the
     rest matrix as the base frame of a parentless control, so these are written as if the Child Of target had not
     moved. Tested on a synthetic case (Rigify's `hand_ik.R` unparented and given a Child Of to `torso`, in memory):
     frozen writer 66 to 562 mm off, fixed writer (`fix_puppet.RigFix`) 0.00 to 0.10 mm. On Rigify itself the fix
     changes nothing (identical numbers, 5 cases).
  2. There is no pole on/off property; the code requires one (`KeyError`). `RigFix` makes it optional.
- **Against the rig description** (`origin/master:_misc/anim-rig-08-rig-description.md`). Already there: deform bone per
  joint, FK controls (`takes rot`, `mode fk`), IK target (`mode ik`, `takes both`), pole (`role pole`), switch bone,
  path and FK value, body control, a natural pin per part, joint vocabulary per part. **In the map but missing in the
  description:** the puppet parent across parts (which spine joint an arm or leg hangs from), the tip points
  (`head_end`, `hand_end`, `toe_end`), the clavicle (the arm vocabulary is shoulder, elbow, wrist), the pole enable
  property, which joints a pin holds and whether it holds orientation, the twist and helper deform bones per joint
  (`mesh_follow`, needed for a skinned preview), the anchor joint of the body control (the description's pivot may
  cover it). **Missing in both:** whether an IK chain can change length, parent-space switches (`IK_parent`), the foot
  roll mechanism, joint kinds and limits for the solver.

### 10. The ankle limit (claim 10)

`x_fit.py`, dorsiflexion from the anatomical neutral, both feet pinned: crouch 0.5 reaches 35.3 deg, crouch 1.0
**42.9 deg**, every other pose under 14 deg. Re-solving with a hard limit (as a stand-in for the soft penalty, which has
no code): at 40 deg the crouch 1.0 hips end 7.6 mm short of the drag, at 35 deg 13.0 mm, at 20 deg 208 mm; reach, step,
twist and knee are unchanged. So the deviation changes the deepest crouch rows (the pose would differ by about 1 cm)
and nothing else. The crouch at 1.5 ends at 35.9 deg (why it bends less than at 1.0 was not checked).

## Required fixes before the engine runs

Freeze a version 2 with these, rerun Rigify as the baseline, then hand it out.

- **R1 Orientation pins hold the press orientation.** Pinned feet keep the orientation they had at press (`rv.RefSolver.orient_ref`). Without it every engine shows the step/knee snap.
- **R2 Posture prior toward the press pose** (`rv.RefSolver.ref`), reported next to the tested prior. Report touch (all joints) and repeat drift for both.
- **R3 Writer: constrained parentless controls** (`fix_puppet.RigFix.write`) and **optional pole enable**. Needed for Mixamo; check ARP and CloudRig for Child Of or Armature-constraint parents.
- **R4 IK stretch:** run `RigFix.ik_stretch_report()`; when a chain can change length, run the IK fit twice (as is, and with stretch off in memory) and report both.
- **R5 Mesh:** replace the rigid-per-joint comparison by the skinned puppet (`rv.lbs_setup`/`lbs_coords`); add the per-move lag of variant (a) (`x_fit.py`). Keep the floor only as a note.
- **R6 Window clock:** stamp draws after the handler (`w_run.py`); drop "event to end of redraw" as reported. Use a dense mesh with only the Armature modifier for heavy tests, not a subdivision before it.
- **R7 Undo:** count undo steps per drag (`w_undo3.py`). Before that, make the press consume the click (no selection step).

Files (all in this folder, sha256):

| file | what | sha256 |
|---|---|---|
| `rv.py` | review helpers; `RefSolver` (fixes R1, R2), skinned puppet mesh (R5) | `fb9e5daad7cafa56cf3992503312eb286dc3361dddbc202098d722992ed4ad7f` |
| `fix_puppet.py` | `RigFix` (R3, R4) | `c8b4718a8003d4f617c3f9d8fa9ed0211e6d332fcd5787e0a1d5b38f6569b311` |
| `w_run.py` | window run: corrected clock, heavy meshes, undo and re-read checks (R6) | `8e64ccce5f2080c4b306167e8c183372ea935d9eec9646e0ad77cd0c60560a10` |
| `w_undo3.py` | undo step map (R7) | `da35c040a2aab2c1bade09f4ac9df6711370aa6585b4b2be7e2f3f7a185c0a99` |
| `x_fit.py` | fit angles, twist split, bendy segments, skinned mesh, lag, ankle | `b9b017426e25712ac7f70c5f304907fccfbbe5c84635a288e2d77044691e0516` |
| `x_ik.py` | IK stretch variants | `a4f9e3c753f35f57cf89d0d463beb14c12e0406101642d8c2c2d06d76a23f395` |
| `x_touch2.py` | touch on every joint, repeat drift, drag quality, five solvers | `0f5501589b9e70c58a6faf2a333f0683eb45f137f8cba35a2db766ed1cab9be0` |
| `x_hold.py` | foot hold pairs and later edits | `9ad222ff1fa244529d0ac7248a56584e51f24b4521d39d8d0ad598d81756b8b0` |
| `x_fixcheck.py` | RigFix same-numbers check, synthetic Child Of | `f8db057fbed8c6e50881a59da7b624c35d2da251674a338c6abaf6add3b4e79f` |
| `x_heavy.py` | update cost, stacked vs dense heavy mesh | `0be2577ce5e6231e02a351ebbccad54ad7f8b5a137ae19aa07778fcb39e9c460` |
| `x_touch.py`, `x_diag.py`, `w_undo.py`, `w_undo2.py`, `r_inspect.py`, `r_inspect_all.py`, `rb.sh` | earlier versions and probes (see `results/`) | in `REVIEW_HASHES` below |

`x3_touch_repeat.json` was made with an earlier `RefSolver` (hinges left out of the prior cost); its `press` rows are
superseded by `x3b_touch_repeat_press.json`. Its `rest` and `mu0` rows (200 cycles) are valid.

The scripts read the map from `rv.MAP` (the Rigify map in `code_copy/maps/`); for another engine, change that one line.

## Instructions to add for per-engine testers

1. Before the fit: list every IK chain that can change length (`ik_stretch_report`). Run IK with stretch as found and
   with stretch off in memory; report both. A knee or elbow error with chain ratio below 1 is stretch, not the map.
2. List written controls that have no parent but constraints (Child Of, Armature). Use the fixed writer.
3. Report FK angle errors split into twist and swing. Twist-only errors with exact positions come from the rig's deform
   chain (Stretch To, bendy bones), not from the map.
4. Touch test: after each pose, pin both feet (the window default) and grab every joint with a zero-length drag; report
   the worst move with the tested solver and with `RefSolver` (press prior + press orientation).
5. Mesh: report the skinned-puppet comparison and the per-move lag, not the rigid model.
6. Window: corrected clock only; heavy mesh as baked mesh data with only the Armature modifier; record GPU, backend and
   whether GPU subdivision applies to the drawn mesh.
7. Count undo steps per drag; check the selection after a drag.
8. Record the rig's default IK/FK state and what the press does to it (the tool flips every limb to its own mode).
9. Note every place the map needed a workaround (as the Mixamo pole enable) and every rig fact read from the bones
   rather than the map (Local Location, Child Of, stretch).
10. Report the maximum ankle dorsiflexion reached; mark rows above 35 deg as affected by the limit choice.

## What this means for the design

1. **The pose at press is the reference.** Nothing the user did not grab may move: the solver's pull goes toward the
   pose at press, and a pin holds the part where it is and as it is turned at press, never at its rest pose.
2. **Pulling toward rest must be an explicit action** ("relax"), not a hidden force. Hidden, it collapses every pose
   the moment another joint is touched (170 to 470 mm here).
3. **Redundant joints need rules.** With the press pose as reference, separate drags leave the joints they passed
   through somewhere new (pelvis tilt, spine). A body drag should move the body, not tilt it, unless asked; joints may
   need stiffness. Undo is the safety net, so one drag must be exactly one undo step.
4. **Read the rig at every press,** never trust a remembered skeleton. The read is a few mm off; the tool must not turn
   that into motion.
5. **Hold pins over time with the rig's own IK, keyed with clamped or linear handles,** not with per-frame generated
   keys. IK keys stay put under retiming and later edits; generated keys do not.
6. **IK chains must not change length** while the tool fits them; the rig description should say whether they can.
7. **Write in the rig's mode, do not flip it silently.** The press switches every limb to the tool's mode and keys it.
8. **What the user sees during a drag must be what they get.** Writing the rig once per move lags the settled result by
   up to 4 cm, and the cost per move grows with the mesh (14 ms light, about 31 ms at 170k and 54 ms at 680k vertices
   here). A skinned preview of the puppet matches the final FK mesh within about 1 cm and costs little; write the rig
   at release, or settle it per move only on light characters.
9. **The puppet skeleton has to come from the rig description, not from a biped list,** before anything but a
   three-spine, toe-and-clavicle biped can be posed.

## Not checked

The press-pose solver in a real (moving) window drag; holding the pelvis orientation in a hips drag; GPU timing beyond
draw-callback stamps; real mouse input; production meshes in the window (estimated from headless update cost);
which joint carries the 5 deg IK twist in the crouch; the round trip after reload beyond the frozen rerun
(`results/rerun_frozen/t3_roundtrip.json`, identical to the report); the remembered-skeleton jump after undo; anything
on the other engines; the Mixamo map (not run).

## REVIEW_HASHES

```
5b1c64f6e0d4e6da9ecfc38e8cfede54b02b5f6b199c140fd9c4e56d36f35cbd *x_touch.py
6ba8d99090a797a63899dcd0c37dcfb8e69e630f7592c994f29959780b9afba8 *x_diag.py
9be24c042cb7aefe84ab25a3e0e51a157fdadbbf2b2bede4a0ac08c4aaf778b0 *w_undo.py
8faab5e7869f2c4bafecac80dc9a9d57e876a6ccb8525a86dfabe043a686232a *w_undo2.py
6657f1e911eb3ebd135a508b81585c7952c8236378d890fc5ea32d6ea4d2df19 *r_inspect.py
63067ac1d3ce57513355c9ceb6856af604e0241b471dc6ca607222842b184327 *r_inspect_all.py
510708a83925a4c8fbb08f95b7e7f94cfa7f8cd405e3db285eff29fadbba8677 *rb.sh
01f1714a8cad1af661a694061501572a8876c298aaaf9e334c927ab0ff858cb7 *maps_draft/mixamo__biped_light.draft.json
```

Window runs: own process each time, `--factory-startup --enable-event-simulate -p 100 100 1280 800`, fresh user
resources folder per run, PID recorded (`tmp/win_*.pid`), quit by the script, watchdog 540 s inside and 570 s outside
by PID, no autoexec. Seven runs, 11 to 32 s each, all exited on their own. No other process was touched.
