# Test instructions for the per-engine testers (puppet mode test, version 5)

You know Blender rigs. You have not seen this test. Read this page first, then `MAP_GUIDE.md`, then `<setup notes>` (shared rules: headless Bforartists, fresh user resources inside your folder, never `--enable-autoexec`, write only in your folder, `C:` is nearly full, never touch or kill a Bforartists or Blender process you did not start; the maintainer has their own windows open). Bforartists 5.3.0 is the Blender 5.4.0 Alpha core.

## What the test is

"Puppet mode" is a planned animation tool. You drag a joint (a hand, a hip, a foot) in the 3D view. A plain skeleton of the main joints (the puppet, in memory) is solved, the feet stay pinned, and the result is written back into the rig's own controls and keyed like ordinary animation. The code in `code/` is a throwaway spike that does this headless. It knows nothing about any rig. Everything it knows comes from a JSON file you write: the rig map.

The question for your engine: can its light biped be described in the map format, and when it is, what does the tool do to poses that an animator made with the rig's own controls?

Version 3 was run on five rigs and reviewed. (Version 5 changes the code; the paragraph below describes version 4.1 and is kept as it was.) The solver held. The write-back into the rig's controls did not (findings 5.1 to 5.11): it zeroed the location of FK controls, reset the body control's rotation, keyed Euler and quaternion values that jump between keys, mis-predicted controls with a gain other than 1, and wrote flipped limbs with the old absolute write. Version 4 changed the write-back only, and version 4.1 (after an independent review of v4) corrects two fixes that did not hold. The solver (`code/solver/`) is byte for byte the v3 solver. The Rigify light biped has been run as the reference, v3 and v4 side by side; its numbers are in `PUPPET_REPORT_V4_1.md`. Nothing is claimed for any other rig: that is what you are asked to find out.

### What is new in version 5 (read this first)

Version 5 has two stages. Stage 1 (`code_stage1/`, frozen, solver byte for byte the v3 solver) changes the write-back only; stage 2 (`code/`, the final kit) adds a second solver next to the old one (the old one stays the default). `PUPPET_REPORT_V5.md` has the numbers.

Stage 1, write-back (answers to the five reviews of 4.1):

1. A control a constraint fully replaces is never written or keyed, and is listed in the result (`fit()["overridden"]`, `release()` result `session`). The constraint effect of a partly replaced control is taken once at press. This removes the runaway of a gain above 1 on `FK-Spine`/`FK-Chest` (CloudRig map T, stored IK spine state).
2. Quaternions keep their length whenever it is above 1e-6 (the 4.1 floor of 0.2 broke keys 314 to 406 degrees apart). The body control and poles never get a rotation write.
3. A press below 0.005 mm of travel writes and keys nothing; a control changed by less than 0.005 mm or 0.002 degrees is put back and not keyed.
4. A control with no curve while the action has curves gets bracket keys (press value at the neighbouring key frames) before its new key.
5. Tests: `pick_control` instead of a crash (four rigs), quaternion keys past 180 degrees built from their four numbers, new tests `quatkeys` (`--body` keys the body control), `smalldrag`, `newcurve`; `check` tests every switch state, warns about overridden controls and no longer calls a shared control "wrong".
6. Map field `translate.rotates` for a root bone that is both the rotating joint and the translate control.

Stage 2, solver: `make_solver("puppet", spring=1)`. Limbs first, trunk only for what the limb cannot reach, free parts held softly in place by their mass, the dragged limb free. Four switches per joint (PIN location, PIN rotation, LOCK stop, LOCK rotation), a pin at a point along a bone, authored pins and locks in the map (`pins.authored`, `locks`), session API `set_pin`, `set_lock`, `toggle_authored`. Run the tests with `PUPPET_PRESET=puppet`. New harness files: `scripts/s2_run.py` (scenarios S1 to S8, N1 to N10, lock cases E1 to E5 through the rig), `scripts/draw5.py` (pictures).

Not changed in v5 (do not report as new): reads clamped by the puppet's joint limits and copied joint limits, an IK target beyond reach, an in-between IK/FK switch value, flipped limbs, the body turned within 8 degrees of 180.

### What was new in version 4.1

An independent review of v4 found two fixes that did not hold, and this version corrects them. The solver is still byte for byte the v3 solver.

1. **A touch writes nothing.** A press with no mouse movement (or a move to where the joint already is) now gives the press pose itself, and a control whose joint did not change, and that follows no control that changed, is not written at all. After a release, `key_controls` keys only the controls that session wrote (it keys nothing after a touch). So no channel value and no key changes, at a key or between keys, in any rotation mode (Euler, quaternion, axis-angle), with any interpolation. Check this on your rig with the `touchkeys` test (below), not only at one frame.
2. **Axis-angle controls** are written continuous with the current value (the angle nearest to it, a key at 240 degrees stays 240) and keyed continuous with the curve. Quaternions keep the length the channel has (a curve between keys can have length below 1) and the sign that fits.
3. A gained control of a limb whose mode is flipped is written with the absolute scaling of the whole local rotation. That is correct there, not a fallback: the press matrix of a flipped control is the "virtual" one (it already stands for the rotation the joint needs, without gain), so there is no press basis to scale a change against. It is the same arithmetic as the gained absolute fit that was measured (prediction 0.016 degrees in the v4 report). It was not measured on a real gained limb in a flipped mode.

New tests in `rig_tests.py` (`rig_tests.py touchkeys`, `dragkeys`, `repeat`): keys at frames 1, 9, 17, 25, 33 turning one control 0, 120, 240, 360, 480 degrees (Euler, quaternion about an oblique axis, axis-angle) with Bezier, linear and constant interpolation; a touch at keys and between keys (frames 9, 13, 21, 25), then ALL frames 1 to 37 compared with the animation before, the raw channel values, and every F-curve key (new curves, keys added or removed, change of an existing key). `dragkeys` makes a real hand drag at the same frames and compares the largest turn of any written control between neighbouring frames before and after (a spin shows as tens of degrees). `repeat` touches 50 times through the operator's remembered pose and compares after 1, 10 and 50. The touch start list has a new group `hyperext` (a knee or elbow control turned 8 and 15 degrees in each direction, so slightly hyperextended).

The tool, the touch rule and the anchor offset (F1b, below) have limits you must know before you read a Rigify number against your rig:

- **F1b (the body control keeps the rig-minus-puppet difference of its anchor joint) is Rigify-specific.** It acts only when the map's `translate.anchor` is not the puppet's root joint. On all four other engine maps (Mixamo `Ctrl_Hips`, Auto-Rig Pro `c_root_master.x`, CloudRig `TORSO-Spine`, Rig Creator `Root_hip`) the anchor is the root (`hips`), the puppet copies the root position from the rig at every read, and the offset is always 0. Then F1b changes nothing, neither as a fix nor as a regression. Do not expect Rigify's F1b numbers (unwritten body control touch 89 to 0.001 mm; FK spine location 19.99 to 0; hips keyed 200 degrees 221 to 0.001; scale along the bone 20 to 0.1). The review also notes F1b assumes the offset is constant in the world during a drag.
- Not fixed in 4.1 and not to be reported as new: reads clamped by the puppet's joint limits (they stop hips and chest drags 74 to 93 mm short, and decide the hips-at-200-degrees hand drags), flipped limbs when the FK and IK poses differ (75.6 to 422.8 mm on Rigify), drift, targets beyond reach.

### What was new in version 4



Map fields (both optional, `MAP_GUIDE.md` has the details):

- `read` on a joint: the bone the joint is read from (position and orientation), when the deform bone does not carry the joint's full rotation (twist split, helper deform bones). It need not be a deform bone. `check_map.py` accepts it (v3 refused a non-deform joint bone with no way round). Findings 5.10 name the candidates: Auto-Rig Pro (`c_arm_twist_offset`, `thigh_twist` carry 0 of a 30 degree twist), CloudRig (read from the ORG bones: read error 0.002 mm in the review), Rig Creator (`spine1`), Rigify (twist at `uarm_L`; reading the ORG bones removes it, see the v4 report). These are suggestions from the reviews, not run on v4.
- `live_lengths` (map level, true or false, default false): read segment lengths from the rig at every press. Off by default because on Rigify it fixes starts where a control changes a bone's length and makes starts worse where an unwritten tweak control moves a joint. Try it on rigs with length or scale controls (Auto-Rig Pro `stretch_length`, Rig Creator segment scale) and report both. `PUPPET_LIVE_LENGTHS=1` or `0` in the environment overrides it for an A/B run.

Writer behaviour you will see (nothing to set): a control written by rotation keeps its location; the body control (`translate`) and pole controls keep their rotation; the body control's anchor keeps the difference between the rig and the puppet that it had at press; Euler values are written compatible with the current value and with the curve at the key frame, quaternions get the sign that fits; a gain other than 1 is written relative and predicted from what is really written; a flipped limb goes through the same code (its press matrices are the ones that put the control on the press pose, so its numbers equal the old absolute write).

New starts in `rig_tests.py touch` (groups in `touch_rig_touch.json`, built from the map only; `--starts wide` runs only these and `rest`): `fk_loc` (each written FK control with a free location moved 30, 40 or 50 mm), `body_turn` (the `translate` control turned 30 and 90 degrees about each free axis, in FK, and about the axis nearest to up in IK), `keyed_past180` (each written control keyed 0, 100, 200, 100, 0 degrees at frames 1, 6, 11, 16, 21, both turning directions: Euler about its first free axis, or quaternion about it and about an oblique axis; the touch is at frame 11, the pose is keyed with the tool's key step, and frames 1 to 21 are compared with the same frames before: `sweep` in each row), `scale` (a free scale axis times 1.08) and `scale_length` (the bone's own axis times 1.08). Each row also has `worst_pole_move_mm` and `worst_pole_turn_deg`. Option `--only "text;text"` runs the starts whose name contains one of the texts. A `touch` is a press and a release with no mouse movement: the pose and the mesh must not change.

To run the same starts with the frozen v3 puppet, for a side by side: set `PUPPET_CODE=<work>/puppet-round/v3_kit/code` and run the v4 `rig_tests.py` (it takes `puppet.py` from `PUPPET_CODE`). `<work>/kit/v4_1/run_t.sh <v3|v4|v4_1> <tag> <test> [options]` does that for the Rigify file; copy it and change `RIG` and `MAP`.

Known not fixed (do not report these as new, but do report their size on your rig): drift over repeated drags, targets beyond reach, the IK target gap with a pinned foot, blended IK/FK switches, a read clamped by the puppet's limits (5.8, 5.9), the straight-knee lock, scale that moves joints in a way a length cannot describe, a flipped limb when the FK pose and the IK pose differ.

## What you deliver

In `<work>/puppet-round_<engine>\` (create it; write only there):

1. **The map** `<engine>__biped_light.json` for your rig's light biped.
2. **The check output**: `check_map.json` (first run, kept as `check_map_first.json`, and the final run).
3. **Every test of the kit**: the output of `code/run_kit.sh` (it runs the v2 steps and the rig-level tests, headless only; the rig-level touch now has the wide starts). The files are in `results/`, the logs in `logs/`.
4. **A map log** (`map_corrections.txt`): every change you made to the map after the first draft, and why.
5. **A report** `ENGINE_REPORT.md`: the table below, filled, and the words after it.

## Before you start

```
cd <work>/kit/v4_1/code && sha256sum -c FREEZE.txt     # every line must say OK
```

Nothing in `code/` may change. (Python may write `__pycache__` folders next to the code even with `PYTHONDONTWRITEBYTECODE=1`; they are not in `FREEZE.txt` and do not count. Do not copy them.) If the code fails on your rig, copy the error and say which field of the map or which rig fact caused it.

Open only your own rig: `<rigs>\<engine>__biped_light.blend`. Read the setup notes of the test file for your engine in `<setup notes>`.

## Steps

```
CODE=<work>/kit/v4_1/code
W=<work>/puppet-round_<engine>
RIG=<rigs>/<engine>__biped_light.blend
MAP=$W/<engine>__biped_light.json
mkdir -p $W/results $W/tmp $W/logs
export WORK=$W PYTHONDONTWRITEBYTECODE=1
```

1. **Inspect**: `TAG=i $CODE/run_bfa.sh $RIG $CODE/inspect_rig.py $W/results/rig_inspect.txt`. Read the text file.
2. **Write the map** (format in `MAP_GUIDE.md`, worked example `code/maps/rigify__biped_light.json`). Keep a list of every workaround and every field you could not fill.
3. **Check**: `TAG=c1 $CODE/run_bfa.sh $RIG $CODE/run_headless.py check $MAP $W/results $W/tmp`. `problems` in `check_map.json` must be empty. It reports the angle of every hinge axis against the axis the rig's own control turns the joint about, and any `fixed` joint whose control turns it. Keep the first output as `check_map_first.json`. Fix the map for what `check` calls wrong (`code/map_fix.py` applies and logs the usual ones). Log every correction.
4. **Run the kit**: `$CODE/run_kit.sh $RIG $MAP $W 3`. When it ends, read every log for `Traceback`.
5. Read the rig-level results first (next section), then fill the table.

Windowed runs are not part of the engine runs. Do not open a window.

## The rig-level tests (read these first)

These start from poses made with the rig's own controls (every FK control turned on each free axis, every IK target and pole moved and turned, the body control moved, a few combined asymmetric poses, one animation keyed with the rig's controls and sampled between its keys). They are driven by your map only (`code/rig_tests.py`).

| test | what it asks | result file |
|---|---|---|
| `touch` | zero-length drag on every draggable joint from every start: the largest mesh movement, rig movement and control change. The tool should change nothing. | `touch_rig_touch.json` |
| `pinned` | a real drag (hand role, hips role) from every start: how far the pinned parts move on the rig, how far the dragged joint misses its target. `limit_clamp_deg` says how far the puppet's joint limits change the pose it reads. | `pinned_rig_pinned.json` |
| `memory` | the tool remembers its last pose. Edits it cannot see (a body control the map does not list, the armature object moved or turned, custom properties such as follow sliders) between two drags: does it notice, and what does a touch then do to the rig? | `memory_rig_memory.json` |
| `keep` | write mode `keep` over keys made with the rig's own controls: how many controls change, how far other frames move. | `keep_rig_keep.json` |
| `stretch` | what switching IK stretch off does to an IK animation that already exists (runs only if your map has `ik_stretch`). | `stretch_rig_stretch.json` |
| `drift` | 200 out-and-back drags (hips, chest, hand, foot) from rest and from two posed starts, puppet only, without the return magnet. | `drift_rig_drift.json` |
| `magnet` | the same with the return magnet. | `magnet_rig_magnet.json` |
| `rigdrift` | 200 cycles through the rig, remembered pose and re-read pose. | `rigdrift_rig_rigdrift.json` |

How to read them:

- **IK "as found" is the tool's number.** The tool never switches IK stretch off. Any number measured with stretch off is a diagnosis, not the tool's result. Report both, and call the as-found one the tool's.
- **The return magnet is a cache.** It stores poses and replaces the result by the stored pose when the drag comes back near a stored place. A drift of 0.0 with the magnet is the cache, not the solver. Report the magnet row together with the solver-alone number, the target miss, and the off-path returns (back target 30 mm beside the stored place) and the trail eviction row (`tour`, cap 24 against unlimited). Do not report "0.0 with the magnet" as a result on its own.
- **A failing test is a result.** If a test shows damage on your rig (a pose that changes on touch, pinned feet that move, a remembered pose that is used after an edit), that is the finding. **Do not change anything in `code/` to make it pass, and do not tune the map to make a later number look better.**
- **The map may be corrected** when `check_map.py` or the touch test shows a wrong axis or joint kind (a hinge axis more than 2 degrees from the control's axis, a hand marked `fixed` whose control turns it, a control on the wrong joint). Every correction goes in `map_corrections.txt` with the number that made you do it (the angle, the mm). Run `touch` and `pinned` before and after, and report both. If a corrected axis makes something worse (it did once in v2 development: a rounded axis vector made the hips drag fail; v3 normalises it), report that and what you kept.
- **If your rig cannot be written in the map format, stop and report exactly what is missing.** Use the list "What the format cannot express" in `MAP_GUIDE.md` (the v4 copy is in this folder). Name the item, the joints or controls concerned, and what you tried. Do not invent a workaround that changes what the map means (for example, listing one control for two joints to hide a shared spine). A partial map plus a precise list of what is missing is a good result.
- The "Rigify value" column in the table is there to put your number in context. It is not a target. Do not explain a difference away before you have checked your own map and tests. Look at the rig-level tests before the v2-style numbers.

## What to report (the table)

One row per line, with the number and where it comes from (file and key). Put the table in `ENGINE_REPORT.md`, with the Rigify row from `PUPPET_REPORT_V3.md` (and the v4 Rigify value from `PUPPET_REPORT_V4_1.md`) next to it. Numbers in mm unless stated; say how each was measured and on which file; units and what they are relative to (character height from the map is in `info.height_m`).

| # | Item | Where | Rigify v3 | Your value |
|---|------|-------|-----------|-----------|
| 1 | map: joints mapped, controls written, controls with no parent or with constraints, workarounds, fields you could not fill | map, `check_map.json` | | |
| 2 | check: problems, rest vs deform, FK single control worst, hinge axis angles (each), fixed joints with a control | `check_map.json` | | |
| 3 | IK chains that can change length, how stretch is turned off, props found | `ik_stretch` | | |
| 4 | rig-level touch: worst mesh, rig, control move and turn; starts where the old absolute write loses over 1 mm | `touch_rig_touch.json` | | |
| 5 | rig-level touch by group (FK turns, body moves, IK moves, IK turns, unwritten controls, combined, keyed) | same, `groups` | | |
| 6 | pinned parts during a real drag: within and beyond the puppet limits (hand and hips) | `pinned_rig_pinned.json` | | |
| 7 | target miss of the dragged joint (median, max) | same | | |
| 8 | memory: edits that still used the remembered pose; worst rig move | `memory_rig_memory.json` | | |
| 9 | keep over keys made with the rig's controls: written, changed, pinned limbs at frames 11, 5, 16 | `keep_rig_keep.json` | | |
| 10 | stretch off against an existing IK animation: joints max, frames changed | `stretch_rig_stretch.json` | | |
| 11 | drift 200 cycles, no magnet: hand / hips / foot / chest, rest and two posed starts | `drift_rig_drift.json` | | |
| 12 | magnet: bit for bit, solver alone, back target miss, off-path 30 mm, tour cap 24 | `magnet_rig_magnet.json` | | |
| 13 | drift through the rig, remembered and re-read | `rigdrift_rig_rigdrift.json` | | |
| 14 | FK fit (joint max, angle max twist / swing, worst joint) and skinned mesh puppet vs rig (max / p95) | `t1_t2_fit_shift_mesh.json` | | |
| 15 | IK fit as found (the tool's number) and stretch off; chain length ratio min | same | | |
| 16 | lag during a drag (mesh mm max); snap on release | same | | |
| 17 | round trip through keys (FK / IK found / IK off), read-back vs solved | `t3_roundtrip.json` | | |
| 18 | foot hold slip: IK, FK, FK plus keys, after retiming | `t4_foot_hold.json` | | |
| 19 | v2 touch (worst skeleton move, legacy vs default, FK and IK) | `touch_fk.json`, `touch_ik.json` | | |
| 20 | quality: drag miss, pins held, free joints moved, iterations, ms | `quality_q.json` | | |
| 21 | writer check with Child Of / Armature (only if the map has an IK limb and a body control) | `r3_writer.json` | | |
| 22 | heavy meshes: update cost headless | `heavy_update_cost.json` | | |
| 23 | Euler and quaternion flips: do keyed curves jump between keys after a touch? | `keyed_past180` rows of `touch_rig_touch.json`: `sweep.mesh_mm_max_over_frames`, and `step_deg_after_max` against `step_deg_before` | | |
| 24 | wide touch by group: fk_loc, body_turn, scale, scale_length (worst mesh, worst control move, worst control turn, worst pole move) | `touch_rig_touch.json`, `groups` and rows | | |
| 25 | `live_lengths` on and off: pinned feet and touch on the scale_length and unwritten-control starts | two runs of `touch` and `pinned`, one with `PUPPET_LIVE_LENGTHS=1` | | |
| 26 | `read` bones: which joints needed one, FK angle error (twist, swing) before and after | `check_map.json`, `t1_t2_fit_shift_mesh.json` | | |
| 27 | flipped limbs (write mode `ik` from an FK start, `fk` from an IK start): zero-length drag, rig and mesh mm | a copy of `ref_scripts/t_flip.py` with your rig's names, or say "not checked" | | |

Also report, in words, after the table:

- **What failed**, with the error text and the rig fact that caused it (not the map).
- **What you changed in the map after the first `check`** and why (the log).
- **What the format could not express** on your rig (empty if nothing).
- **Not checked.**
- **What the animator would notice** on this rig (a short list, with numbers).
- Engine facts the code had to read from the bones: Local Location off on which controls, parent-less controls and their constraints, rotation modes other than quaternion, shared or double controls (ARP spine), controls with gains or limits, locked channels, scale on controls, Child Of setups with their real targets (Mixamo control rig), IK stretch.

Rules for the numbers: say how each was measured and on which file; mark anything you did not check as "not checked"; if a number looks too good or too bad, look for the fault in your own test first and say what you found. Plain English, short sentences. Do not mention how the work was produced. Do not put personal names, e-mail addresses or local user-folder paths in your files. Your closing summary must be a self-contained summary with the paths of your files.

## Rig-specific cautions (facts from earlier reviewed work)

- **Rig Creator**: the IK/FK switch lives in an add-on property group, not in a bone custom property, and the file as stored is in FK state. The map's `switch` field names a bone property. Look in `rig_inspect.txt` for the property group. If the switch cannot be named as a bone property, a limb written in FK works (leave the `switch` and `ik` of that limb out); the IK side cannot be expressed. Say so. Do not set the property by a script outside the kit to make IK work.
- **Auto-Rig Pro**: the rig keeps its reference bones inside the armature. They are not controls and not deform bones. Do not map them, and do not take them for the rest pose of the deform chain. Several ARP controls are Euler: check the keyed curves for 180 degree flips (table row 23). The trajectory control (`c_traj`) moves the whole body and is not a body control the map writes unless you list it as `translate`; the `memory` test shows what happens when it changes.
- **Mixamo control rig**: its IK goes wrong on knees and elbows that are twisted or bent back. Expect `pinned` and `touch` rows in IK from such starts to be bad, and say whether the cause is the control rig (the rig itself puts the joint wrong with the tool not involved: compare the start pose before and after the drag with the rig's IK in a rest-like pose) or the tool. Child Of setups with real targets are in the Mixamo control rig; the check lists them.
- **CloudRig**: it has hidden stretch helper bones. The IK stretch measurement will find them in the IK chain scan; list them in your `ik_stretch` report and say which of them the `off` steps changed. They may move joints that you did not map.

## Anything else

- Timings are indicative (other people use the machine). Repeat a timing run if it looks off and say so.
- Your closing summary must be self-contained and name the paths of the files you wrote.
