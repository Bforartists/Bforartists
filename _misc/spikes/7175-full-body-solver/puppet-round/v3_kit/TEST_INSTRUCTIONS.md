# Test instructions for the per-engine runs (puppet mode test, version 3)

Read this page first, then `MAP_GUIDE.md`. Running rules: headless Bforartists only, fresh user resources inside your own work folder, never `--enable-autoexec`, write only in your work folder, never touch or kill a Bforartists or Blender process you did not start. Bforartists 5.3.0 is the Blender 5.4.0 Alpha core.

## What the test is

"Puppet mode" is a planned animation tool. You drag a joint (a hand, a hip, a foot) in the 3D view. A plain skeleton of the main joints (the puppet, in memory) is solved, the feet stay pinned, and the result is written back into the rig's own controls and keyed like ordinary animation. The code in `code/` is a throwaway spike that does this headless. It knows nothing about any rig. Everything it knows comes from a JSON file you write: the rig map.

The question for your engine: can its light biped be described in the map format, and when it is, what does the tool do to poses that an animator made with the rig's own controls?

Version 2 was reviewed. The solver held. The tool side did not: on poses made with the rig's own controls a zero-length drag moved the mesh by 17 to 174 mm. Version 3 has the two fixes from that review and tests built to find that kind of damage. The Rigify light biped has been run as the reference; its numbers are in `PUPPET_REPORT_V3.md`.

## What you deliver

In `<work>/<engine>/` (create it; write only there):

1. **The map** `<engine>__biped_light.json` for your rig's light biped.
2. **The check output**: `check_map.json` (first run, kept as `check_map_first.json`, and the final run).
3. **Every test of the kit**: the output of `code/run_kit.sh` (it runs the v2 steps and the rig-level tests, headless only). The files are in `results/`, the logs in `logs/`.
4. **A map log** (`map_corrections.txt`): every change you made to the map after the first draft, and why.
5. **A report** `ENGINE_REPORT.md`: the table below, filled, and the words after it.

## Before you start

```
cd <work>/v3_kit/code && sha256sum -c FREEZE.txt     # every line must say OK
```

Nothing in `code/` may change. (Python may write `__pycache__` folders next to the code even with `PYTHONDONTWRITEBYTECODE=1`; they are not in `FREEZE.txt` and do not count. Do not copy them.) If the code fails on your rig, copy the error and say which field of the map or which rig fact caused it.

Open only your own rig: `<rigs>/<engine>__biped_light.blend`. Read the setup notes of the test file for your engine (`<setup notes>`).

## Steps

```
CODE=<work>/v3_kit/code
W=<work>/<engine>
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
- **If your rig cannot be written in the map format, stop and report exactly what is missing.** Use the list "What the format cannot express" in `MAP_GUIDE.md`. Name the item, the joints or controls concerned, and what you tried. Do not invent a workaround that changes what the map means (for example, listing one control for two joints to hide a shared spine). A partial map plus a precise list of what is missing is a good result.
- The "Rigify value" column in the table is there to put your number in context. It is not a target. Do not explain a difference away before you have checked your own map and tests. Look at the rig-level tests before the v2-style numbers.

## What to report (the table)

One row per line, with the number and where it comes from (file and key). Put the table in `ENGINE_REPORT.md`, with the Rigify row from `PUPPET_REPORT_V3.md` next to it. Numbers in mm unless stated; say how each was measured and on which file; units and what they are relative to (character height from the map is in `info.height_m`).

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
| 23 | Euler flips: do the keyed curves of Euler controls jump 180 degrees between keys after a drag? | look at the keys of a rig-level `keep` run; say "not checked" if you did not | | |

Also report, in words, after the table:

- **What failed**, with the error text and the rig fact that caused it (not the map).
- **What you changed in the map after the first `check`** and why (the log).
- **What the format could not express** on your rig (empty if nothing).
- **Not checked.**
- **What the animator would notice** on this rig (a short list, with numbers).
- Engine facts the code had to read from the bones: Local Location off on which controls, parent-less controls and their constraints, rotation modes other than quaternion, shared or double controls (ARP spine), controls with gains or limits, locked channels, scale on controls, Child Of setups with their real targets (Mixamo control rig), IK stretch.

Rules for the numbers: say how each was measured and on which file; mark anything you did not check as "not checked"; if a number looks too good or too bad, look for the fault in your own test first and say what you found. Plain English, short sentences.

## Rig-specific cautions (facts from earlier reviewed work)

- **Rig Creator**: the IK/FK switch lives in an add-on property group, not in a bone custom property, and the file as stored is in FK state. The map's `switch` field names a bone property. Look in `rig_inspect.txt` for the property group. If the switch cannot be named as a bone property, a limb written in FK works (leave the `switch` and `ik` of that limb out); the IK side cannot be expressed. Say so. Do not set the property by a script outside the kit to make IK work.
- **Auto-Rig Pro**: the rig keeps its reference bones inside the armature. They are not controls and not deform bones. Do not map them, and do not take them for the rest pose of the deform chain. Several ARP controls are Euler: check the keyed curves for 180 degree flips (table row 23). The trajectory control (`c_traj`) moves the whole body and is not a body control the map writes unless you list it as `translate`; the `memory` test shows what happens when it changes.
- **Mixamo control rig**: its IK goes wrong on knees and elbows that are twisted or bent back. Expect `pinned` and `touch` rows in IK from such starts to be bad, and say whether the cause is the control rig (the rig itself puts the joint wrong with the tool not involved: compare the start pose before and after the drag with the rig's IK in a rest-like pose) or the tool. Child Of setups with real targets are in the Mixamo control rig; the check lists them.
- **CloudRig**: it has hidden stretch helper bones. The IK stretch measurement will find them in the IK chain scan; list them in your `ik_stretch` report and say which of them the `off` steps changed. They may move joints that you did not map.

## Anything else

- Timings are indicative (the machine is shared). Repeat a timing run if it looks off and say so.
