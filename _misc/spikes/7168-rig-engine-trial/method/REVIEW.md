# Review of the rig engine measuring harness (task #7168)

Reviewed: `HARNESS_REPORT.md`, `method/superseded_harness_v1/harness.py` (sha256 `133a6b28...8ff84`, matches `FREEZE.txt`),
`method/superseded_harness_v1/rebuild_rigify.py`, `method/superseded_harness_v1/configs/*`, `results/*`, `own_recipe/v1_first_build/*`. Everything below was rerun with the
reviewer's own scripts in `method/scripts/` (results in `method/out/`). The frozen files were not edited.
Build: Bforartists 5.4.0 Alpha, hash daac4b00d943, background mode, scripts not auto-executed.
Held-out files opened only to show harness faults: `arp__leg_single`, `cloudrig__leg_single`,
`rigcreator__biped_light`, `mixamo__biped_light`. No engine comparison is made here.

## Verdict

**Not fit for the five-engine runs as frozen. Fit after the fixes listed in section 3**, all of which are in
`method/harness_v2.py` (sha256 `66dd189c2e8fdd181565ad74d14bd2468806311134bf383f2a966b68eb09f87f`),
plus the tester instructions in section 4 (single thread, 5 interleaved runs, same motion per subject, an
operator-based rebuild protocol). Three results of the first report must be withdrawn or qualified:

1. "Counting constraint and driver edges, every rig is at most 2 levels deep, Rigify included" is an artefact of the
   definition: the view deletes parent edges, so every chain stops at its first parent link. With parent hops free and
   every constraint/driver hop counted, the Rigify leg is **9** hops deep and the Rigify biped **13**; the own leg 3,
   the own arm 2. Blender's own dependency graph agrees in direction (20 and 30 serial constraint/IK/driver steps for
   Rigify against 5 and 3).
2. "The own leg's IK costs more than Rigify's whole leg" and "a 222-bone Rigify biped costs about as much as a
   200-bone chain" depend on which controls the config keys: Blender re-evaluates only bones downstream of animated
   channels. With every bone keyed, the own leg costs 0.207 ms against 0.264 ms for the Rigify leg, and the biped
   costs 3.3x the 200-bone chain, not 0.8x (section 2.2). The cause the report gives for the own leg's IK cost (IK with
   rotation on) is confirmed.
3. The own leg is not yet a fair "option 1": with the foot control turned, the knee leaves the pole plane by
   105-161 mm (Rigify: 0.0), the toes sink 24-51 mm under the floor in a heel roll, and FK keys leak into the IK pose
   (F3). Its depth and cost numbers describe a leg that lacks behaviour the Rigify leg has.

The rebuild finding (action unassigned, settings reset) is **real**: Rigify's Generate button does the same, and after
a save the animation is gone from the file. The 35 mm figure applies only to settings that were set but not keyed;
with the switches keyed, re-assigning the action restores the pose exactly.

## 1. Findings by importance

### F1 (blocking) Dependency depth: the "levels" view deletes parent edges

Code: `measure_depth` builds `ek_np` with only constraint/driver edges, then `analyze_chains` takes the longest path
in that graph. A bone reached through its parent has no outgoing edge in that graph, so the chain ends there. The
chain asked about in the test instructions, "DEF copies ORG, ORG copies MCH, MCH is IK-solved toward a control that is
child-of-switched to another control", is cut at every place where a parent link sits between two constraint links.
This is why every rig, the 222-bone Rigify biped included, came out at 2 edges. The longest-path code itself is
correct (my own implementation reproduces 2 / 2 / 2 / 2 on this view and 24 / 41 / 8 / 4 on the all-edges
property-leaf view).

Reviewer's own code (`scripts/depth_probe.py`), three definitions, per deform bone, max (median):

| definition | Rigify leg | Rigify biped | own leg | own arm |
|---|---|---|---|---|
| A. harness "non-parent edges only" (parents deleted), edges | 2 (1) | 2 (1) | 2 (0.5) | 2 (1) |
| **B. constraint/driver hops, parent hops free** (IK chain bones depend on the IK target; a custom-property read is one hop to a leaf) | **9 (9)** | **13 (12)** | **3 (2)** | **2 (1)** |
| B0. same without the IK-chain rule | 8 (8) | 12 (11) | 3 (1.5) | 2 (1) |
| C. evaluation order in bones, every edge 1 (property reads are leaves), edges | 24 (21.5) | 41 (31) | 8 (5) | 4 (3) |
| D1. Blender's own depsgraph: serial constraint-stack + IK-solver + driver operations before a deform bone is done | 20 (17.5) | 30 (23) | 5 (4) | 3 (2) |
| D2. Blender's depsgraph: serial bone evaluation operations (adds parent-transform and B-Bone segment steps) | 40 (35) | 63 (47) | 12 (11) | 8 (7) |

D1/D2 come from `Depsgraph.debug_relations_graphviz()`: the real operation graph Blender built for the file,
restricted to the rig object and its armature data, longest chain ending at each deform bone's `BONE_DONE`.

Example, Rigify leg, definition B (9 hops): `DEF-thigh.L -constraint-> thigh_tweak.L.001 -parent-> MCH-thigh_tweak.L.001
-constraint-> thigh_tweak.L -parent-> MCH-thigh_tweak.L -constraint-> ORG-thigh.L -constraint-> thigh_ik.L -ik_chain->
thigh_ik_target.L -parent-> MCH-thigh_ik_target.parent.L -constraint-> MCH-thigh_ik_target.L -constraint-> MCH-foot_roll.L
-parent-> (4 heel/rock MCH) -constraint-> foot_heel_ik.L -parent-> foot_spin_ik.L -parent-> foot_ik.L -parent->
MCH-foot_ik.parent.L -constraint-> root`. The v1 view keeps only `DEF-foot.L -> ORG-toe.L -> toe_fk.L`.

Which definition fits "no more than four levels of dependency deep" (plan, section 1.2): **B**. It counts what a rig
builder adds (each constraint or driver that makes one bone follow another) and does not penalise plain hierarchy, which
every rig needs (a finger tip is many parents deep in any rig; on view C even the 10-bone own arm is 4). D1 is the
Blender-grounded check of the same idea: it also counts constraint stacks on bones that are reached through a parent, so
it is always at least as large as B (own leg: 5, because the three foot-roll pivots are nested and each has a
Transformation constraint). Recommended reading: pass/fail on B, report D1 beside it. By B the own recipe passes
(3 and 2), Rigify fails by a wide margin (9 and 13; 6 of 6 leg deform bones and 25 of 35 biped deform bones are over 4: the
limb bones at 12-13, spine/neck/head bones at 2-5). By D1 even the own
leg is 5, one over.

### F2 (blocking) Timing: what is measured depends on the config, the reference is in the noise

Probe: `scripts/timing_probe.py`, block timing (one timer around 1000 frame steps or 500 update steps, 1 warm block
dropped, 5 blocks per process), 5 processes per file, files interleaved, each round once with default threads and once
with `-t 1` (40 processes; `out/timing__*.json`, summary `out/timing_summary.json`). Rounds 2 and 3 overlapped with
other review probes (one extra process at a time); rounds 1, 4, 5 ran alone. That load is in the spreads below.

Answers to the test instructions' questions:

- **Does `frame_set` evaluate the rig when nothing visible depends on it?** Yes, as long as something on the rig is
  animated. Background mode has no viewport, every object in the view layer that is not hidden is evaluated. With no
  action on the rig a frame step costs 0.0037 ms, the same as an empty scene (nothing is tagged); with keys it costs
  0.13-1.6 ms and the deform bones move (251 mm between frames 1 and 21, Rigify leg).
- **Does hiding meshes change what is evaluated?** Yes, and correctly: with `hide_viewport` the depsgraph holds the rig
  only; with meshes visible it holds rig + mesh; leaving everything visible gives the same cost as the with-mesh row
  (Rigify leg 0.415 vs 0.410 ms). Widget objects are pulled into the depsgraph as custom shapes but are not animated
  and cost nothing per frame.
- **Are the first evaluations excluded?** Yes, v1's 30 warm-up steps cover it. The first frame step after keying costs
  1.3-1.6 ms on the Rigify leg, 6.4-8.9 ms on the biped, 0.4-0.6 ms on the own rigs (10x the steady value).
- **Is a drag step one update of the whole rig or of the tagged bone?** The whole rig. Writing a pose channel from Python
  tags the whole object; the drag step equals a full re-evaluation (`update_tag()` + update) whichever bone is moved:
  Rigify leg (`-t 1`) config control 0.208, a leaf bone nothing depends on 0.203, the root 0.204, full re-evaluation
  0.204 ms; biped 1.10 / 1.15 / 1.16 / 1.06 ms. The interactive transform tool also tags the whole object, so this is
  the right model for dragging.
- **But the frame step is not a full evaluation.** On a frame change Blender re-evaluates only the bones downstream
  of the animated channels. v1 keys only the config's controls, so the frame step depends on how many controls the
  tester listed. Rigify biped (`-t 1`, 5 runs): config controls keyed 0.77 ms, every bone keyed 1.62 ms (2.1x);
  Rigify leg 0.13 vs 0.28 ms; own leg 0.17 vs 0.23 ms. Animators key every control, so the all-bones row is the
  playback number to compare.
- **IK cost depends on the pose.** Own leg, whole-rig update, single thread, same pose for every step
  (`scripts/drag_probe.py`): IK off 0.022 ms; IK on, rest pose (leg almost straight) 0.083 ms; foot raised 0.15 m
  0.30 ms; foot beyond reach 0.18 ms. A timing taken at rest understates IK rigs; v2 times the full re-evaluation in
  the posed state and at the file pose. (In my 40-run probe the leaf/root drag rows of the own rigs ran with the IK
  foot left raised by the previous row, which is why they read 0.36-0.44 ms against 0.08-0.12 ms for the full
  re-evaluation at rest; at equal pose they are equal.)
- **The report's cause for the own leg's IK cost is right.** Own leg, frame step with the config controls keyed,
  `-t 1`, 3 processes x 5 blocks of 1000: as built (IK chain 3, rotation on) 0.155-0.158 ms; rotation off 0.036-0.037;
  IK influence 0 0.016; the usual design (IK chain 2 on the shin + Copy Rotation on the foot, one extra bone)
  0.043 ms. But the conclusion "the own leg costs more than Rigify's whole leg" holds only for the config-keyed row:
  with every bone keyed the own leg is 0.23 vs 0.28 ms, and the full re-evaluation (posed) is in section 2.2.

Noise, 5 processes per file (run spread = (max - min) / median of the 5 process medians):

| measure | default threads | `-t 1` |
|---|---|---|
| 20-bone chain, frame step, block timed | 31-45 % | 5.5-18 % |
| 200-bone chain, frame step, block timed | 31-36 % | 16-23 % |
| rig, every bone keyed, frame step | 17-51 % | 14-30 % |
| ratio rig (every bone keyed) / 200-bone chain, per process | 12-59 % | **6-25 %** |
| within one process, 5 blocks | 5-40 % | 5-15 % |
| v1: 20-bone chain, per-step median, before vs after in one run | 2-58 % | - |

Block timing removes the per-step timer granularity but not the machine: the main gain comes from `-t 1` (threading
adds scheduling noise and makes small rigs cost more in absolute terms: Rigify leg every bone keyed 0.35 ms default,
0.28 ms single thread). Ratios against a reference timed in the same process cancel part of the machine drift. The
20-bone chain is not worse in spread once block-timed, but at 0.03 ms it is near the fixed per-frame overhead
(0.0037 ms empty scene) and far from rig sizes; the 200-bone chain with every bone keyed (0.25-0.44 ms) sits in the
range of the rigs and is the better reference.

### F3 (important) Own recipe is not yet a fair "option 1": knee ignores the pole, toes go through the floor

Checked with `scripts/own_probe.py` on `own__leg_single.blend` and the same checks on the Rigify leg
(`scripts/rigify_leg_probe.py`). Distances in mm, world space.

| claim in the report | reviewer's result |
|---|---|
| IK rest error 0.0006 mm | confirmed: all 6 deform bones, full matrices, 0.0005 mm (IK on), 0.0001 mm (IK off), 0.0 deg |
| twist 15.0 deg for a 30 deg turn (FK) | confirmed in FK (`DEF-shin.twist` 15.0 deg, rest 0). In IK, turning the foot control 30 deg about the vertical spreads the twist over the whole chain (thigh 2.4, shin 16.3, foot 11.8 deg about their own axes) and the **knee swings 26 mm** |
| foot roll: +30 deg lifts the ankle 85 -> 149 mm | confirmed (149.1), heel stays on the floor; but the toe is a child of the foot, so the **toe tip goes 23.5 mm under the floor at +30 deg and 50.8 mm at +80 deg**. Rigify's roll keeps the toe flat (toe tip 22.0 mm, its rest height, at +30 and +60 deg) |
| IK/FK switch by one constraint influence | works as a blend; keyed 1 -> 0 over 10 frames moves deform bones 90 mm, half way at frame 6 (as any rig without snapping). IK -> FK pop 111 mm / 21 deg without matching; writing the evaluated matrices into thigh, shin, foot (what Apply Visual Transform does) before switching leaves 0.2 mm / 0.1 deg, so IK -> FK snapping needs no script. FK -> IK needs an operator |
| FK pose kept while IK is on | **not independent**: the IK solve starts from the FK channels. With IK on, a 30 deg FK key on the foot (X) moves deform bones 40 mm / 5.5 deg; foot Z 30 deg: 1.8 mm / 18.9 deg; shin Y 30 deg: 8.6 mm / 10.2 deg (thigh: 0.001 mm). Old FK keys change the IK pose |
| knee follows the pole | **no, when the foot control is turned**. With "IK rotation" on (needed so the foot follows the control) the solver bends the whole chain to match the foot orientation. Knee distance from the hip-ankle-pole plane: foot up 0.15 m 0.8, sideways 0.10 m **105**, yaw 30 deg **139**, side roll 20 deg **161**. Rotation off: 1-8 (but the foot then ignores the control's orientation by 30-60 deg). Rigify leg, same moves: **0.0** in every case |
| built-in stretch (0 bones) | partly: beyond reach the tip reaches within 0.2 mm; but with stretch on the legacy solver also **shrinks the bones while the target is reachable** (scale 0.937 at foot up 0.15 m, 0.965 forward). Rigify's leg does the same with its default IK_Stretch 1.0 (0.963 / 0.972), so this is not a recipe-only defect |
| the recipe's IK costs more than Rigify's whole leg because of IK rotation | see F2 / section 2.2 |

What an animator loses with this recipe against the Rigify leg, concretely: the knee does not stay on the pole when
the foot is turned or rolled (100-160 mm off); toes sink into the floor during a heel-to-toe roll; old FK keys leak into
the IK pose; no foot rock (side tilt) or heel spin control, no toe IK control, no tweak (bend) controls, no bendy
segments (the twist is a two-step), no parent switching for foot and pole, no IK/FK or pole slider in one place,
no FK -> IK snapping, no hiding of the inactive chain, no stretch switch, no widgets. The report lists most of these
as "missing" with estimated costs, but the first three are defects of the parts it built, not missing extras, and they
change the comparison: an "option 1" leg that matches Rigify on those three needs a separate IK chain of two bones with
the foot following the control (the usual design), a counter-rotating toe pivot, and a separate FK chain or
copy-transforms result chain. That adds bones and one or two constraint hops and must be measured before option 1 is
compared.

### F4 (important) Rebuild: the report's finding is real; the 35 mm number needs its condition

Read: Rigify's Generate button (`ui.py`, `class Generate`, `bl_idname = "pose.rigify_generate"`) checks that bone
collections have UI rows, calls `generate.generate_rig(context, metarig)` inside try/except, reports, and switches to
Object Mode. Nothing else. `generate_rig` calls `Generator.generate()`, which runs `obj.animation_data_clear()` and
`obj.data.animation_data_clear()` on the existing rig (`generate.py`, "Get rid of anim data in case the rig already
existed"), then rebuilds bones, drivers and custom properties (defaults). So calling `generate_rig` from a script is the
same as the button, except the button's undo push and mode switch.

Test (`scripts/rebuild_probe.py`): the operator itself (`bpy.ops.pose.rigify_generate()`), action created the way a user
creates it (`keyframe_insert`, which gives an action with 1 user and no fake user), then a saved copy reloaded:

| | Rigify leg | Rigify biped |
|---|---|---|
| operator time, unchanged metarig, 3 presses (ms) | 36-51 | 150-171 |
| same rig object, action assigned after the press | yes, **no** | yes, **no** |
| action users after the press | 0 | 0 |
| actions in the saved and reloaded copy | **0** (the animation is gone) | **0** |
| mode properties keyed with the animation: deform error after re-assigning the action | 0.0 mm, 0.0 deg | 0.0 mm, 0.0 deg |
| mode properties set but not keyed: deform error after re-assigning | 35.4 mm, 8.9 deg | 26.9 mm, 8.3 deg |

So: "Rebuild keeps animation" is **no** for Rigify 0.6.10 (the action is detached; unless the user re-assigns it or it
has a fake user, it is lost at the next save). Re-assigning restores the pose exactly when the switch properties are
keyed. Unkeyed settings (pole on, IK/FK, parent) return to defaults. Operator times are rough (they ran while other
probes ran) and are 20-70 % above the report's `generate_rig` times (30 and 101 ms).

### F5 (important) No-script check: "responds" does not mean "works"; the labels hide broken drivers

How v1 tests: change one input variable at a time to preset values, update, read the evaluated driven value. This
proves only that Blender can evaluate the expression without Python and that one input reaches the output. Ways a
driver can pass while wrong: another of its variables does not resolve (it then contributes 0); its input is normally
written by an add-on handler or operator (the harness moves the input by hand, the add-on would have moved it).
Python-expression drivers cannot pass (with scripts off they are never run), so there are no false passes from that side.

`rigcreator__biped_light` (frozen harness, `--only A,D`, `out/v1__rigcreator__biped_light__AD.json`): A reports
**250 of 250 invalid** (correct). D reports `{'untestable': 229, 'unreadable_output': 21}` and no `responds` and no
`no_response`. The variables point to `RGC_Armature_GrupsProps[0]...`, a property group that exists only while the
Rig Creator add-on is registered; 21 drivers also drive constraints that no longer exist (`subeyes` has no
`Armature` constraint). The harness does report these as not working, but a tester who copies the report's row
"drivers not responding" from `summary["no_response"]` writes **0**. All expressions are simple
(`python_expression_needs_script` = 0), so "no Python" is true while the rig is still broken without its add-on.
v2 gives one verdict per driver (`works_without_scripts`, `needs_python`, `broken_unresolved_input`,
`broken_invalid`, `broken_driven_property_missing`, `no_response`, `untestable`); on this file:
`broken_unresolved_input` 229, `broken_driven_property_missing` 21, `works_without_scripts` 0.
CloudRig heads were not run (test instructions: Rig Creator only for this point).

### F6 (important) Genericity: no engine names in the code, but four things tilt the table

Checked by text search and on the held-out files (`scripts/generic_probe.py`, `out/generic__*.json`):

1. **Control choice is hand-written per config** (no custom-shape or name rule in the code; the "first control with a
   custom shape" problem does not arise). But the frame-step row keys only the config's controls, and Blender then
   re-evaluates only the bones that depend on them (F2). The development configs key 22 controls on the Rigify biped,
   6 on the Rigify leg, 5 on the own leg. A tester who keys fewer controls makes an engine look faster.
2. **Mesh rows compare different modifier stacks.** The own leg mesh has its Subdivision Surface modifier **on**
   (546 evaluated vertices: `build_own.py` copies the modifier but not its off state); every engine's mesh in the
   split files has it **off** (138). Auto-Rig Pro binds with Preserve Volume on (dual quaternion), the others off.
   v1 records neither; "with meshes" rows are not comparable as they stand.
3. **`reset_pose` zeroes every pose channel**, so a rig that stores set-up values in pose channels is changed before it
   is measured. Rig Creator biped: 10 bones with non-rest pose values (`rot_ik_leg_L`, face controls); effect on
   deform bones 0.004 mm here, so small, but it is engine-dependent. ARP leg, CloudRig leg, Mixamo biped: 0 bones.
4. **Locked channels are keyed silently.** Python writes ignore transform locks. Rigify leg: 40 of 49 bones have a
   lock; Rig Creator biped 87. A config can key a channel the animator cannot move. v2 lists them.

Not a bias: armature picked by name from the config (one armature per split file, checked in the manifest);
bone collection visibility does not change evaluation; rig parent objects are kept (ARP rig is parented to an
empty); no NLA tracks or saved actions in the checked files (v2 mutes NLA during timing anyway).

### F7 (moderate) Other things that would make the five-engine table misleading

1. Feature coverage differs per file: `rigcreator__biped_light` has 962 bones because the template includes a face;
   Rigify `biped_light` has no face (222). Bone and driver counts of whole bodies compare different contents. Use the
   `leg_single` files and per-limb counts for the engine question, and list what each body rig contains.
2. E (save/reload) and F (plain Blender) compare a file with itself in the same Blender generation; both gave exact
   zeros and cannot separate engines. Keep them as a guard, not as a table column.
3. The rebuild test exists for Rigify only; "rebuild" means different operations per engine (regenerate, re-match,
   re-create a control rig). Without a common protocol the column is not comparable (section 4).
4. Viewport drawing (custom shapes, number of visible bones, overlays) is not measured; background mode has no
   viewport. For an animator this is often the larger cost. Not checked here.
5. Rigify's UI text block is counted as "script in the file"; the other engines keep their UI in the installed add-on
   (Auto-Rig Pro, Rig Creator, Mixamo: no text block). "No text block" must not read as "works without the add-on".

## 2. Reviewer's numbers

### 2.1 Depth, v1 against v2 (`results_v2/*.json`, `B_levels_summary`)

| | Rigify leg | Rigify biped | own leg | own arm |
|---|---|---|---|---|
| v1 "levels" (non-parent edges only), max edges | 2 | 2 | 2 | 2 |
| **v2 constraint/driver hops, parents free, max (median)** | **9 (9)** | **13 (12)** | **3 (2)** | **2 (1)** |
| v2 deform bones over 4 hops | 6 of 6 | 25 of 35 | 0 of 6 | 0 of 5 |
| v2 Blender depsgraph, serial constraint/IK/driver ops, max (median) | 20 (17.5) | 30 (23) | 5 (4) | 3 (2) |
| evaluation order in bones, edges (v1 property-leaf view, unchanged) | 24 | 41 | 8 | 4 |

### 2.2 Cost, v2 (ms per step; `-t 1`; median of 3 processes, each the median of 5 blocks; machine otherwise idle)

Range of the 3 process medians in brackets. 200-bone reference in the same processes: frame step 0.420-0.461 ms,
full re-evaluation 0.177-0.195 ms, before/after drift 0.2-7.9 %.

| row | Rigify leg | own leg | Rigify biped | own arm |
|---|---|---|---|---|
| IK, frame step, config controls keyed (v1 row) | 0.117 (0.117-0.119) | 0.171 (0.156-0.177) | 0.708 (0.672-0.728) | 0.234 (0.222-0.243) |
| **IK, frame step, every bone keyed** | **0.264** (0.262-0.268) | **0.207** (0.191-0.208) | **1.486** (1.385-1.526) | **0.259** (0.245-0.270) |
| **IK, full re-evaluation, posed** | **0.191** (0.190-0.193) | **0.144** (0.141-0.151) | **1.181** (1.111-1.205) | **0.323** (0.307-0.338) |
| IK, full re-evaluation, file (rest) pose | 0.183 | 0.086 | 0.939 | 0.078 |
| IK, drag step | 0.188 | 0.202 | 0.981 | 0.189 |
| IK, every bone keyed, with mesh (Armature modifier only) | 0.291 | 0.218 | 1.560 | 0.272 |
| FK, frame step, every bone keyed | 0.257 | 0.056 | 1.637 | 0.037 |
| FK, full re-evaluation, posed | 0.182 | 0.025 | 1.228 | 0.019 |
| ratio to 200-bone chain, IK, every bone keyed (3 runs) | 0.58 (0.58-0.60) | 0.45 (0.45-0.47) | 3.25 (3.22-3.36) | 0.58 (0.57-0.59) |
| ratio to 200-bone chain, IK, full re-evaluation | 1.03 (0.98-1.03) | 0.77 (0.76-0.79) | 6.23 (6.22-6.24) | 1.73 (1.73-1.74) |

What changed against v1:
- v1 said the Rigify biped "costs about as much as a plain chain of 200 bones" (ratio 0.80). With every bone keyed it
  costs 3.3x the 200-bone chain; a whole-rig update costs 6.2x. v1 keyed 22 controls of 222 bones.
- v1 said the own leg (IK) costs more than the Rigify leg (0.19 vs 0.13 ms). That is still true for the config row
  (0.171 vs 0.117), false for playback with every bone keyed (0.207 vs 0.264) and for a posed whole-rig update
  (0.144 vs 0.191). The own arm's IK is the most expensive whole-rig update of the four light limbs (0.323 ms posed;
  0.078 at rest): IK with rotation on, pose dependent. The usual design (IK chain 2 + Copy Rotation) costs 0.043 ms
  against 0.155 ms for the built leg on the same keyed motion (F2).
- With `-t 1`, block timing and an idle machine the three processes agree within 1-12 % (v1: 2-58 % drift of the
  20-bone reference inside one run). With other programs active, expect 15-30 % (section F2 table).
- With-mesh rows now use the same modifier set on every rig; the own leg's mesh row drops from 0.227 (Subdivision on)
  to 0.218 ms.

### 2.3 Unchanged by v2

A (size): identical counts. D: Rigify 19 / 113 drivers `works_without_scripts`; own rigs have none. E (save/reload):
0.0 mm, 0.0 deg on all four files. F (plain Blender) not rerun.

## 3. Required fixes (all in `harness_v2.py`)

Must be done before the engine runs:

1. **B, levels view** (F1). Add `levels_parents_free` (parent edge 0, constraint/driver/IK-chain edge 1, property read
   = one hop to a leaf) and `depsgraph_serial_ops` (Blender's operation graph). Put both in a top-level
   `B_levels_summary` with the rule "four levels = `constraint_driver_hops_parents_free_max` <= 4". Rename the v1
   view to `non_parent_edges_only__DO_NOT_USE_for_levels`.
2. **C, block timing** (F2). One timer around 1000 frame steps (500 drag / re-evaluation steps), 1 warm block dropped,
   5 blocks reported with median, min, max and spread.
3. **C, config-independent rows** (F2, F6.1). `frame_step_all_bones_keyed` (every pose bone's location, rotation and
   scale keyed, the config motion on top) and `full_reevaluation_step` (`update_tag` + update). Keep the v1
   config-keyed row as secondary.
4. **C, reference** (F2). Replace the 20-bone chain by the 200-bone chain, every bone keyed, block timed, before and
   after; ratios against it; drift over 10 % flags the run. Add the empty-scene frame step (fixed overhead).
5. **C, meshes** (F6.2). Record each bound mesh's modifier stack, vertex count, shape keys, Preserve Volume. Add a
   row `with_meshes_armature_modifier_only` (other modifiers switched off during the row) and use it across engines.
6. **D, one verdict per driver** (F5), with `broken_unresolved_input` checked by resolving every variable path.
7. **Base pose = the pose saved in the file** (F6.3) for reset and for control amounts; report the bones that have one.
8. **Flag locked control channels** (F6.4): `controls_locked_in_ui` per variant.
9. **Mute NLA tracks during timing** and report NLA tracks, Action constraints and actions in the file.

Must be decided by the task owner (not code): the rebuild protocol per engine (section 4, item 7) and whether the own
recipe is repaired (F3) before it stands as option 1.

Not changed in v2: A (size), E/F (save and plain Blender), the driver response test itself, the text-block scan, the
rebuild script. `rebuild_rigify.py` should be replaced by an operator-based script along `scripts/rebuild_probe.py`
(press the engine's own button, key the switch properties, check the action after save and reload).

## 4. Instructions to add for the per-engine testers

1. Use `harness_v2.py` (check its sha256 against this file before every session). Do not edit it; add configs only.
2. **Run single-threaded**: pass `-t 1` to the Bforartists command line (before the file). Run one Bforartists
   process at a time; nothing else heavy (renders, compiles, games, video) during a session. Write down what else was
   open.
3. **Five runs per file, interleaved by round**: round k = every file of every engine once, in a fixed order that
   rotates by one engine each round. Section C only is enough for runs 2-5 (`--only C`). Report per row the median of
   the five process medians, and min-max. Repeat a run when the 200-bone reference drifts over 10 % between its
   before and after measurement (`reference_chain.drift_between_before_and_after_percent`).
4. Report absolute ms **and** the ratio to the 200-bone chain of the same process. Do not use `config_keyed` or the
   v1 20-bone ratio as the playback number; use `frame_step_all_bones_keyed` (playback) and `full_reevaluation_step`
   (posed whole-rig update, the cost while dragging). Use the `with_meshes_armature_modifier_only` row across engines;
   the as-is mesh row only with its modifier list beside it.
5. **Same motion per subject across engines.** Write the controls so that the same body motion is produced: leg, IK
   mode: foot control up 0.15 m, pitch 25 deg, pole 0.1 m sideways, toe 30 deg; FK mode: thigh 30, shin 40, foot 20,
   toe 30 deg. Biped: the same list per limb plus torso 0.05 m, chest 15, neck 20, head 20 deg. Check after each run:
   `controls_without_effect` empty, `controls_locked_in_ui` empty (or explain), `mesh_check` above 0, and that an
   IK target is within reach (an unreachable or straight limb changes IK cost by 2-4x).
6. **Depth**: report `B_levels_summary` (hops with parents free, depsgraph serial ops, evaluation-order edges) and
   the longest example path. Read the example path: if it runs through a property read or a cycle, say so.
7. **Rebuild (per engine)**: (a) key the controls with `keyframe_insert` and also key the mode switches (IK/FK, pole,
   parent); (b) press the engine's own rebuild operator, not an internal function; (c) record right after: same object?
   action assigned? action users / fake user? switch values?; (d) save a copy, reopen it, is the action in the file?;
   (e) re-assign, compare deform matrices at 3 frames; (f) repeat with the switches set but not keyed; (g) time 3
   presses of the operator; (h) lengthen one metarig/reference bone by 10 % and repeat (c)-(e), plus weights.
   Write down which operation "rebuild" is for that engine (regenerate, re-match, re-create control rig).
8. **No script**: report the v2 driver verdicts, not `summary`. List by hand what needs the add-on installed
   (snapping, switching operators, panels), whether or not a text block exists. Where the test instructions allow running the
   add-on: key one pose, evaluate it with the add-on enabled and with scripts off, and compare deform matrices; a
   difference means the rig depends on the add-on even if its drivers "respond".
9. Say what each file contains (face, fingers, twist bones per limb, tail) next to its bone count, and report the
   `leg_single` row for the engine question; whole-body rows only with that content list.
10. Do not compare against the own recipe until F3 is resolved, or label it "own recipe (knee does not follow the pole
    when the foot turns; toes sink in roll)".

## 5. What the five-engine table must contain that the harness does not measure

The task's list and where each comes from:

| column | source | status |
|---|---|---|
| bone count, deform bones | A | measured; add "what the file contains" (face, fingers, twist bones per limb) and a per-limb count from `leg_single` |
| driver count | A | measured; add the v2 verdict split (works / broken / needs Python) |
| depth of dependencies | B | v2: `constraint_driver_hops_parents_free_max` (pass if <= 4) and `depsgraph_serial_constraint_ik_driver_ops_max` |
| playback speed | C | v2: `frame_step_all_bones_keyed` and `full_reevaluation_step`, armature only and with meshes (Armature modifier only), median of 5 runs + spread, ratio to the 200-bone chain |
| rebuild time | engine script | **not generic**: needs the per-engine operator script and the same edit (10 % bone length) |
| works with no script | D | v2 verdicts, plus "features that need the add-on installed" (listed by hand per engine), plus the add-on on/off pose comparison where allowed |
| Rebuild keeps animation | engine script | **not generic**: action assigned after the button, action in the file after save and reload, error after re-assigning with switches keyed and not keyed |

Not in the harness and worth a column: drag cost (`drag_step`, the interactive cost while posing; differs from
playback, see 2.2); IK/FK snapping available without the add-on; knee-follows-pole and foot-roll checks (F3) as a
basic "does the limb behave" line, so a light rig that is light because it lacks behaviour is visible; viewport draw cost
(needs a window, not checked).

## 6. Files

All under `<work>/method/`:

- `REVIEW.md` (this file)
- `harness_v2.py`, sha256 `66dd189c2e8fdd181565ad74d14bd2468806311134bf383f2a966b68eb09f87f`; same command line as
  v1 (`<blender> -b -t 1 --factory-startup <file> --python-exit-code 1 --python harness_v2.py -- <config> <out>
  [--work <dir>] [--only A,B,C,D,E,F] [--plain-blender <exe>]`); configs unchanged (v1 configs work as they are)
- `results_v2/<id>.json` (run 1, sections A-E) and `<id>__run2.json`, `<id>__run3.json` (section C),
  `results_v2/summary_v2.json`
- `scripts/`: `depth_probe.py` (independent depth, 3 definitions + depsgraph), `timing_probe.py`, `timing_summary.py`,
  `drag_probe.py`, `own_probe.py`, `rigify_leg_probe.py`, `rebuild_probe.py`, `check_saved_action.py`,
  `generic_probe.py`, `rc_unreadable.py`, `v2_summary.py`, `probe_api.py`
- `out/`: `depth__*.json`, `timing__*.json` (40 runs) + `timing_summary.json/.txt`, `drag_probe.json`,
  `own_probe.json`, `own_probe_cost_r1..3.json`, `rigify_leg_probe.json`, `rebuild_probe__*.json`,
  `saved_check__*.json`, `generic__*.json` (4 held-out files + 3 development files),
  `v1__rigcreator__biped_light__AD.json`, `v2__rigcreator__biped_light__ABD.json`
- `harness_copy/` (byte-identical copies of the frozen `harness.py` and `rebuild_rigify.py`, used by the probes),
  `configs/` (copies of the four development configs + a minimal Rig Creator config for A/B/D), `run.sh`,
  `timing_runs.sh`, `v2_runs.sh`

Not checked: plain-Blender check F with v2; CloudRig head drivers; Auto-Rig Pro, CloudRig, Rig Creator and Mixamo
rebuild operations; viewport draw cost; weights quality; whether the add-on on/off pose comparison (instruction 8)
runs headless for each engine.
