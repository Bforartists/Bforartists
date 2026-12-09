# Test instructions for the per-engine runs (puppet mode test, version 2)

You test one engine's light biped (Auto-Rig Pro, CloudRig, Rig Creator or the Mixamo control rig) with the frozen code in `code/`. You write one rig map, run the steps below, fill the table, and report. Read `MAP_GUIDE.md` first. The shared running rules are in the paragraph "Your files" below. Nothing in `code/` may change; its sha256 are in `code/FREEZE.txt`. Check them before you start:

```
cd <work>/v2/code && sha256sum -c FREEZE.txt   # the lines of the code files must say OK
```

Your files: a work folder `<work>/<engine>/` (create it; write only there). Open only your engine's split file `<rigs>/<engine>__biped_light.blend` (no other split file). Run Bforartists only as the commands below do (background, `--factory-startup`, no `--enable-autoexec`, fresh user resources inside your folder). In the window part stop only the PID the launcher recorded. The machine is shared: timings are indicative; repeat a timing run if it looks off, and say so.

## Steps

Set once (bash). `CODE` is read only, `W` is yours:

```
CODE=<work>/v2/code
W=<work>/<engine>
RIG=<rigs>/<engine>__biped_light.blend
MAP=$W/<engine>__biped_light.json
mkdir -p $W/results $W/screens $W/tmp
export WORK=$W PYTHONDONTWRITEBYTECODE=1
T() { TAG=$1 $CODE/run_bfa.sh $RIG $CODE/run_headless.py $2 $MAP $W/results $W/tmp "${@:3}"; }   # usage: T <tag> <test> [options]
```

1. **Inspect** the rig: `TAG=i $CODE/run_bfa.sh $RIG $CODE/inspect_rig.py $W/results/rig_inspect.txt`. Read the text file (bones, constraints, custom properties, `IK chains`, `controls without a parent`, meshes). Also read the setup notes of the test file for your engine (`<setup notes>`).
2. **Write the map** `$MAP` (format in `MAP_GUIDE.md`, worked example `code/maps/rigify__biped_light.json`). Keep a list of every workaround and every field you could not fill.
3. **Check the map by posing**: `T c1 check`. Read `results/check_map.json`: `problems` must be empty; fix the map until it is. Do not tune the map to make the later numbers look better: fix only what `check` and the posing checklist in `MAP_GUIDE.md` call wrong. Keep the first `check_map.json` as `check_map_first.json` and say what you changed.
4. **Measurements, headless** (each is one process; run them one after another, they are quick except `drift` and `touch`):
   - `T f1 fit --stretch both` : fit shift, skinned mesh, lag, IK twice (as found and stretch off). Result `t1_t2_fit_shift_mesh.json`.
   - `T r1 roundtrip --stretch both` : keys on frame 1 and 10, save and reload. `t3_roundtrip.json`.
   - `T h1 hold --stretch both` : feet held between two keys, IK and FK, and after retiming. `t4_foot_hold.json`.
   - `T w1 writer` : only if your map has an IK limb and a `translate` control; it unparents the first IK target in memory and makes it follow the body control through Child Of and through an Armature constraint (checks the writer). `r3_writer.json`.
   - `T t1 touch --mode fk --forms legacy,press,press_e` and `T t2 touch --mode ik --stretch both --forms legacy,press,press_e` : zero-length drag on every joint after five poses. `touch_fk.json`, `touch_ik.json`.
   - `T q1 quality --tag q --forms legacy,press,press_e` : normal drags, number of free joints that moved, iterations, time.
   - `T d1 drift --tag drift_crouch --start "crouch:0.4" --ncycles 200 --forms legacy,press,press_e` and again with `--tag drift_rest --start rest`, and with `--magnet --tag drift_magnet`. 200 cycles of drag out and back on the roles of your map.
   - `T d2 drift --tag rig_fk --loop rig --mode fk --memory --start "crouch:0.4" --ncycles 200 --forms press_e` (the pose passes through the rig; `--memory` uses the remembered pose when the rig state is unchanged; leave it out to re-read the pose from the rig at every press).
   - `T e1 heavy` : cost of one rig update with a baked 170k and 680k vertex mesh (headless). `heavy_update_cost.json`.
5. **Window** (one process at a time, nothing else of yours running, `-t 1` is set by the launcher):
   `powershell -File $CODE/launch_window.ps1 -Tag main -Part main -Blend $RIG -Map $MAP -Work $W -Results $W/results -Screens $W/screens`
   then the same with `-Tag heavy -Part heavy`. Results `part2_window_main.json`, `part2_window_heavy.json`. A first run can fail because a splash or a notice swallows the input; the script presses ESC at the start. If `press_started_operator` is false, say so and do not repeat more than twice.
6. **Write down** what you saw in the window screenshots (`screens/`): does the puppet drag move the right parts, is the mesh deformed, does anything flip.

## What to report (the table to fill)

One row per line, with the number and where it comes from (file and key). Put the table in `ENGINE_REPORT.md` in your folder, with the Rigify row from `PUPPET_REPORT_V2.md` next to it.

| # | Item | Where | Rigify value (see PUPPET_REPORT_V2.md) | Your value |
|---|------|-------|---------------------|-----------|
| 1 | map: joints mapped / controls written / controls without parent or with constraints / workarounds | map, `check_map.json` | | |
| 2 | check: problems, rest vs deform (mm), FK single control worst (mm) | `check_map.json` | | |
| 3 | IK chains that can change length, how stretch is turned off, props found | `ik_stretch` in `check_map.json`, `t1_t2` | | |
| 4 | FK fit: joint max mm (max over 15 cases), angle max deg (twist / swing), worst joint | `t1_t2.fk.rows` | | |
| 5 | skinned mesh puppet vs rig: max / p95 mm (FK) | `mesh_skinned_puppet_vs_rig` | | |
| 6 | lag during a drag: mesh mm max (FK); snap on release | `lag_during_drag`, `snap_release_mesh_mm` | | |
| 7 | IK fit as found: joint max mm, chain length ratio min | `t1_t2.ik.found` | | |
| 8 | IK fit stretch off: joint max mm, worst joint | `t1_t2.ik.off` | | |
| 9 | ankle dorsiflexion max (deg); rows above 35 deg | `ankle_dorsiflexion_deg` | | |
| 10 | round trip: frame 1 vs rest, frame 10 vs fitted, after reload (mm) FK / IK found / IK off | `t3_roundtrip.json` | | |
| 11 | read-back vs solved (mm) FK / IK found / IK off | same | | |
| 12 | touch (zero-length drag on every joint): worst move mm, legacy vs default, FK and IK | `touch_*.json` | | |
| 13 | foot hold slip mm: IK, FK, FK + generated keys, after retiming | `t4_foot_hold.json` | | |
| 14 | drift after 200 cycles, mm (hand / hips / foot / chest), legacy / press / default, posed start and rest start | `drift_*.json` | | |
| 15 | drift with the return magnet | `drift_magnet` | | |
| 16 | drift through the rig, remembered pose vs re-read | `drift_rig_fk` | | |
| 17 | quality: drag miss, pins held, free joints moved (deg), iterations, ms | `quality_q.json` | | |
| 18 | writer check with Child Of / Armature: v2 writer vs v1 writer (mm) | `r3_writer.json` | | |
| 19 | window clock (handler start to first draw callback after it): median / p95 ms, (a) FK, (a) IK, (b) | `part2_window_main.json` | | |
| 20 | heavy meshes: vertices, (a) and (b) median / p95 ms, undo ms | `part2_window_heavy.json` | | |
| 21 | undo steps per drag, selection unchanged | `undo_steps` | | |
| 22 | write modes: what changed besides the controls | `write_modes` | | |
| 23 | GPU, backend | `info` of the window result | | |

Also report, in words, after the table:

- **What failed**, with the error text and which fact of the rig caused it (not the map).
- **What you changed in the map after the first `check`** and why.
- **Not checked**: everything you did not run or could not judge.
- **What the animator would notice** on this rig (a short list, with numbers).
- The engine facts the code had to read from the bones: Local Location off on which controls, parent-less controls and their constraints, rotation modes other than quaternion, IK stretch.

Rules for the numbers: say how each was measured and on which file; units and what they are relative to (character height from the map is in `info.height_m`); say when a number looks too good or too bad and what you found. Plain English, short sentences.
