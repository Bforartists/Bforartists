# Engine trial: Auto-Rig Pro 3.72.37 (`arp`), task #7168

Build: Bforartists 5.4.0 Alpha (hash daac4b00d943), background mode, scripts not auto-executed, `-t 1`.
Harness: `scripts/harness_v2.py`, sha256 `66dd189c2e8fdd181565ad74d14bd2468806311134bf383f2a966b68eb09f87f` (checked, not edited).
Files: `arp__leg_single`, `arp__biped_light`, `arp__hand_realistic` (arm with hand and fingers), `arp__quad_dog`. All four exist.
Plain Blender used for check F: 5.4.0 Alpha daily, hash 4fbd8b2332fd.
**No harness timings are reported.** The harness runs ran while other programs were running on the machine; section C numbers stay in
`results/*.json` but are not used. Commands for the sequential timing pass: `TIMING_COMMANDS.txt`.

## Summary

1. **Depth fails the four-level goal on every file.** Hops (constraint/driver hops, parents free): max 7 on all four files,
   median 6 (leg), 5 (hand), 5 (biped), 2 (dog; many face and other deform bones sit at 0 to 2). Deform bones over 4 hops:
   19 of 21 (leg), 21 of 25 (hand), 54 of 72 (biped), 38 of 128 (dog). Blender's own dependency graph: 17 serial
   constraint/IK/driver operations on the leg (19 on the dog, 16 hand, 17 biped).
2. **Drivers are many, all simple, all run with scripts off.** 53 (leg), 43 (hand), 194 (biped), 271 (dog). All have the type
   "scripted" but every expression is plain arithmetic (`var`, `1-var`, ...). 0 need Python, 0 invalid, 0 unresolved variables.
   More than half only change the size of control shapes (display of the inactive IK/FK mode): 30 of 53 on the leg, 96 of 194
   on the biped, 120 of 271 on the dog. The rest blend IK/FK (constraint influence), scale for stretch, finger curl, pole angle.
3. **Rebuild keeps animation: yes.** The engine's own operator `arp.match_to_rig` ("Match to Rig") regenerates the rig in the
   same object from the reference bones that stay inside the rig armature. Action stays assigned (1 user), switch values stay
   (set or keyed), F-curves all resolve, deform matrices unchanged (at most 0.004 mm, 0.0 deg; the mesh at most 0.06 mm on the dog), animation is in
   the saved copy. Lengthening one reference bone by 10 % moves the joints by the same amount as the edit (42.5 mm on a
   0.425 m thigh), names and weights are kept, the mesh is not refitted (it follows the old shape: posed mesh differs up to
   39 mm). The right side followed the left edit (ARP mirrors `.l` to `.r`). Needs the add-on and a 3D viewport context
   (the screen stored in the file is enough in background mode) plus a stand-in for `Bone.select`.
4. **Add-on off versus on: identical evaluation.** Same file, same pose (IK and FK variant), deform matrices and evaluated mesh
   differ by 0.0 (leg and biped). The rig does not depend on the add-on to move. What exists only with the add-on:
   145 operators (Match to Rig, bind, snap and bake IK/FK, parent switcher, pole snap, pickers, layers sets, reset pose, ...),
   the panels, 195 registered properties on scene/object/bone data, 1 frame-change handler and 3 load handlers.
5. **Light? No.** One leg is 85 bones (21 reference, 64 rig), 59 constraints, 53 drivers, 2 IK constraints. Of the 64 rig bones,
   29 are control bones (15 of them are also deform bones), 6 deform only, 29 mechanism.
6. **Weak points of this engine for us:** depth 7; many display-only drivers; the reference bones double as the rig description
   and stay in the file (25 % of the bones of the leg, 19 % of the biped); 21 drivers on the dog have the constant expression
   `0` and do not respond (see 4.2); licence of the add-on is GPL, but it is sold (see 8).

## 1. Configs and motion

Configs: `configs/arp__<subject>.json` (written by `scripts/gen_configs.py`). Signs and axes were chosen from the measured
world direction of each local axis (`scripts/axis_probe.py`, `scripts/axes_rest.py`) so the world motion is the shared one:
foot up 0.15 m, pitch 25 deg about world X, pole 0.1 m outward, toe 30 deg; FK thigh 30, shin 40, foot 20, toe 30 deg about world X;
torso up 0.05 m, chest 15, neck 20, head 20 deg. Checked with `scripts/motion_check.py` (`results/motion_*.json`): e.g. leg IK, the
foot deform bone rises 150 mm and turns 25.0 deg about world X; leg FK, thigh/shin/foot turn 29.9/39.8/20.0 deg about world X;
left and right sides are mirror images (biped, dog).

- IK variant sets `ik_fk_switch` = 0 on the IK end controls, FK variant 1.0. Controls: leg `c_foot_ik.l` (location Z, rotation X),
  `c_leg_pole.l`, `c_toes_ik.l`; FK `c_thigh_fk.l`, `c_leg_fk.l`, `c_foot_fk.l`, `c_toes_fk.l`. Biped adds `c_root_master.x`
  (body), `c_spine_02.x` (chest), `c_neck.x`, `c_head.x`, `c_hand_ik.*`, `c_arms_pole.*`, FK arms `c_arm_fk.*`, `c_forearm_fk.*`, `c_hand_fk.*`.
  Dog: four legs (hind and `_dupli_001` front), `c_spine_03.x` as chest.
- Where a file does not allow the shared amount: **arm IK** is moved 0.10 m inward and 0.10 m down (not outward 0.15 m) because the
  ARP arm is straight at rest and an outward pull would be out of reach (hand moves 100 mm and 97 mm: reached). The
  **hand file** is a small model (shoulder to wrist about 0.08 m), so its moves are 0.01 m, not 0.1 m. Its fingers are curled by
  -35 deg on all 15 finger controls in both variants. No hips or shoulder controls were keyed (not in the shared list).
- Checks after each run: `controls_without_effect` empty and `controls_locked_in_ui` empty on all 8 variants; evaluated mesh
  moves between frame 1 and 21 on every file (leg 238 mm IK / 963 mm FK, hand 176 / 351, biped 294 / 975, dog see `results/arp__quad_dog.json`);
  IK targets reached (end bones move exactly the commanded distance).
- Two bones carry a pose value saved in the file on the biped (`forearm_ik.l`, `c_arm_fk.r`); the harness keeps those as base pose.
  The other three files have none.

## 2. Tables (harness v2; sections A, B, D, E, F; section C only as checks)

### 2.1 Size and content

| | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| bones | 85 | 102 | 338 | 500 |
| ... reference bones (hidden collection `Reference`, inside the rig) | 21 | 23 | 65 | 113 |
| ... control only | 14 | 17 | 62 | 93 |
| ... control and deform (same bone) | 15 | 15 | 32 | 56 |
| ... deform only | 6 | 10 | 40 | 72 |
| ... mechanism (IK, FK, twist, stretch, internal helpers) | 29 | 37 | 139 | 166 |
| deform bones (total) | 21 | 25 | 72 | 128 |
| bendy bones (segments > 1) | 7 | 0 | 18 | 40 |
| constraints | 59 | 66 | 256 | 310 |
| ... on deform-only / mechanism / control+both | 14 / 40 / 5 | 24 / 34 / 8 | 85 / 145 / 26 | 91 / 188 / 31 |
| IK constraints | 2 | 2 | 8 | 15 |
| drivers | 53 | 43 | 194 | 271 |
| ... on control bones / mechanism / deform bones | 36 / 13 / 4 | 24 / 16 / 3 | 120 / 56 / 18 | 144+2 / 85 / 40 |
| ... that only scale control shapes (display) | 30 | not counted | 96 | 120 |
| custom properties on pose bones | 14 on 10 bones | 17 | 55 | 70 |
| widget (custom shape) objects used / unused `cs_*` objects in the file | 13 / 120 | 12 / 120 | 29 / 107 | 49 / 86 |
| bone collections | 17 | 16 | 16 | 17 |
| text blocks in file | 0 | 0 | 0 | 0 |
| file size (split file) | 195 kB | 449 kB | 344 kB | 379 kB |

Constraint types (leg): Copy Rotation 14, Copy Scale 12, Copy Location 9, Stretch To 5, Transformation 4, Limit Rotation 4,
Child Of 3, IK 2, Track To 2, Damped Track 1, Locked Track 1, Copy Transforms 1, Limit Location 1. Same family on the other files.

The `cs_*` objects are control-shape meshes that the add-on library appended; most are not used by this rig. They are not
counted as rig content (the unused ones: 120, 120, 107, 86 per file).

**What each file contains** (counts from names and collections, `scripts/content_probe.py`, `results/content_*.json`):

| feature | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| fingers | no | yes, 5 digits x 3 joints, finger curl and "grasp" properties (20 control bones) | yes, both hands (40 control bones) | no |
| toes | 5 toe chains of 3 (14 control bones), toe IK and FK groups | - | toe IK/FK group on both feet | toe group on 4 feet |
| face | no | no | no (head only) | yes (about 220 bones by name: eyes, lids, lips, brows, jaw, ears) |
| twist bones | 2 (thigh, shin) | 5 | 15 | 9 |
| bendy segments | 7 bones | 0 | 18 | 40 |
| stretch | `auto_stretch`, `stretch_length`, mid-joint pin (`leg_pin`), 4 stretch bones | same for the arm (`elbow_pin`) | both limbs, 16 stretch bones | 4 legs, 16 stretch bones |
| foot roll | cursor control + heel and two bank pivots (11 bones) | - | both feet (22 bones) | 4 feet (44 bones) |
| IK/FK switch | `ik_fk_switch` on the IK end control | same, on the hand | 4 (two hands, two feet) | 4 (four feet) |
| parent switch | `pole_parent` | `pole_parent` | pole_parent x4, `head_free` | same |
| tweak layer | none (no tweak controls) | none | none | none |
| no-stretch twin IK chain | 2 bones | 3 | 10 | 8 |
| spine | - | - | root + 2 spine, neck, head (`rig_spine_count` 3) | root + 3 spine, neck, head, tail |

### 2.2 Dependency depth (B)

| | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| constraint/driver hops, parents free: max (median) | **7 (6)** | **7 (5)** | **7 (5)** | **7 (2)** |
| ... without the IK-chain rule: max | 7 | 6 | 7 | 7 |
| deform bones over 4 hops | 19 of 21 | 21 of 25 | 54 of 72 | 38 of 128 |
| histogram of hops (hops: deform bones) | 0:2, 6:16, 7:3 | 0:1, 4:3, 5:12, 6:8, 7:1 | 0:7, 1:4, 2:1, 4:6, 5:24, 6:22, 7:8 | 0:36, 1:4, 2:35, 3:4, 4:11, 5:2, 6:16, 7:20 |
| depsgraph serial constraint/IK/driver operations: max (median) | **17 (16)** | 16 (13) | 17 (13) | 19 (3) |
| evaluation order, bones, edges, max | 18 | 17 | 21 | 20 |
| bones with a constraint stack | 25 | 37 | 127 | 141 |

(The dog's median is low because most of its 128 deform bones are face bones and tail/spine bones with few hops.)

### 2.3 Drivers (D, one verdict per driver)

| verdict | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| works without scripts | 52 | 42 | 190 | 246 |
| untestable by the harness | 1 | 1 | 4 | 4 |
| no response | 0 | 0 | 0 | 21 |
| needs Python / broken (invalid, unresolved input, missing property) | 0 | 0 | 0 | 0 |
| total | 53 | 43 | 194 | 271 |

- "Untestable": the pole-angle driver reads `rotation_euler[1]` through a data path with the index inside the path
  (`pose.bones["c_..."].rotation_euler[1]`); the harness cannot perturb it. Blender evaluates it (on/off test, section 5).
- Dog "no response" (21): 20 drivers on `rotIK`, `locIK` and `ik_rot` constraint influences of the four legs, and the jaw
  retract scale. The 20 leg drivers have the constant expression `0` and read variable `ik_fk_switch` that the expression
  does not use. Checked with a depsgraph update at switch 0, 0.5 and 1 (`scripts/drvlook3.py`): the IK influences stay at 1.0, while the
  FK influences (`rotFK`) follow the switch (0, 0.5, 1). So the IK/FK blend on the dog legs is "FK mixed over a fixed IK",
  which gives the same end points as the other files. Why the stored expression `0` does not write 0 was not found.
- Driver purposes (leg, 53): 30 control-shape display scale (`1-var` on `ik_fk_switch`: hides the controls of the inactive mode by
  scaling the shape), 14 constraint influence (IK/FK blend, auto-stretch, pole parent), 6 bone scale (`stretch_length`),
  1 pole angle, 1 rotation (twist), 1 location. Expressions: `1-var` 30, `var` 22, `1 - var` 1.
- Variable type: single property in all 53. Biped has one 3-variable expression (`-var - var_001 - (1-var_002)*2.5`, 10 drivers,
  finger curl); the dog has `var + autolips`, `inf * (1-switch)` and a `max(0.05, 1 - ...)` jaw expression. All are simple
  expressions that Blender evaluates natively.

### 2.4 Save/reload (E) and plain Blender (F)

All four files, both variants: after save and reload and in the plain Blender daily, deform matrices differ by 0.0 mm, 0.0 deg,
0.0 relative scale, the action is in the reloaded file. As earlier reviews said: this compares the file with itself in the
same Blender generation, it is a guard and not an engine column.

### 2.5 Meshes

Each file has one mesh bound with an Armature modifier, Preserve Volume **on** (dual quaternion), automatic weights.
Other modifiers: Subdivision Surface (viewport off) on three files, Multires (viewport on, 3300 evaluated vertices from 831) on
the hand. The harness "with_meshes_armature_modifier_only" row switches the others off. Vertices: 138, 831, 666, 590.

## 3. Depth chain (leg_single, deepest deform bone)

`leg_stretch.l` (the deform bone of the lower leg, 7 hops, `results/arp__leg_single.json` `B_depth.levels_parents_free`).
Constraints and drivers on each bone read with `scripts/chain_dump.py`.

| hop | bone (constraint hop to next) | constraint or driver on that hop | what it is for |
|---|---|---|---|
| 1 | `leg_stretch.l` -> `foot.l` | Stretch To (target `foot.l`); also Copy Location from `c_stretch_leg.l`, Copy Rotation from `leg.l` | the lower leg deform bone points at and stretches to the foot, so the shin stays attached when the leg stretches |
| 2 | `foot.l` -> `foot_ik.l` | Copy Rotation `rotIK` (influence driven by `ik_fk_switch`); `rotFK`, `locIK` and scale copies beside it | the deform foot takes rotation from the IK foot and, blended by the switch, from the FK foot |
| 3 | `foot_ik.l` -> `leg_ik.l` | Copy Location (also Track To `c_foot_01.l`, Locked Track `foot_01_pole.l`) | the IK foot helper is placed at the end of the solved IK leg and aimed with the foot control |
| (parent) | `leg_ik.l` child of `thigh_ik.l` | - | hierarchy |
| 4 | `thigh_ik.l` -> `thigh_ik_nostr.l` | Copy Rotation and Copy Scale | the stretching IK chain copies the rotation of the twin chain without stretch; scale of the twin is driven by `stretch_length` |
| 5 | `thigh_ik_nostr.l` -> `foot_ik_target.l` | IK solve (chain of 2; the stretch twin has an IK `autostretch`, influence driven by `auto_stretch`) | the actual IK solver, aiming at the foot target |
| (parents) | `foot_ik_target.l` under `c_foot_01.l`, `c_toes_end.l`, `c_foot_heel.l`, `c_foot_bank_02.l`, `c_foot_bank_01.l` | - | the target sits at the end of the foot-roll pivot chain |
| 6 | `c_foot_bank_01.l` -> `c_foot_roll_cursor.l` | Transformation constraint (4 pivots each read the same cursor control) plus Limit Rotation | foot roll and bank: the cursor control value rotates heel, toe and bank pivots |
| (parent) | `c_foot_roll_cursor.l` under `c_foot_roll.l` under `c_foot_ik.l` | - | hierarchy |
| 7 | `c_foot_ik.l` -> `c_traj` | Child Of | the IK foot control follows the trajectory control (world/master parent) |

The 53 drivers are beside this chain, not on it (the harness counts only a driver that reads another bone's transform as a hop;
a driver reading a property is a leaf read). They set the constraint influences on hops 2, 3 and 5.

**What a light recipe could drop, and what is lost:**
- Hop 4 (and the twin chain with it, `leg_ik_nostr`, `thigh_ik_nostr`): -1 hop, -2 bones, -2 to 4 constraints, -6 drivers (`stretch_length` scale). Loses auto-stretch and the stretch-length control.
- Hops 2 and 3 (two helper layers between IK result and deform bone): can be one copy-transforms hop per mode (-1 or -2 hops). Loses nothing when the chain is IK only; with an IK/FK blend one hop stays.
- Hop 6 (foot roll pivots): -1 hop, -3 to -4 bones. Loses foot roll, bank, heel and toe pivots (the toe-sink problem of the own recipe needs these).
- Hop 7 (Child Of): -1 hop. Loses the parent switch of the foot control to the master/trajectory control; the control would sit under one fixed parent.
- Hop 1 (Stretch To): -1 hop. Loses the lower-leg stretch and the shin staying joined when the leg stretches.
- Hop 5 (IK solver): stays. The shortest honest chain is deform bone, IK/FK result, IK solver, target (3 hops), which is what the own recipe has.
- The 30 control-shape display drivers could go (or be replaced by a hide of the bone collection) without changing any pose. Loses: the inactive mode's controls no longer shrink out of sight.

## 4. Rebuild (engine operator, `scripts/rebuild_arp.py`, `results/rebuild__arp__*.json`)

**What "rebuild" is for ARP:** the operator `arp.match_to_rig` ("Match to Rig"). The add-on's rig stays in one armature with the
reference bones (`*_ref`, collection `Reference`, hidden) and the generated bones. Editing the reference bones and pressing
Match to Rig regenerates the controls, mechanism and deform bones in place. There is no separate metarig object.
Headless: add-on enabled from a private resources folder; the operator ran inside the 3D viewport of the screen stored in the
file (`temp_override`); `Bone.select` stand-in while it runs (as in the setup notes); global undo switched back on after.
The operator returned `FINISHED` on all four files. 4.1 is the protocol, 4.2 the dog quirk, 4.3 the rest.

### 4.1 Protocol result (per file; IK variant and FK variant; switch keyed and only set)

| | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| operator, 3 presses on the unchanged rig (ms, **not idle machine, indicative only**) | 74, 80, 75 | 123, 119, 130 | 842, 860, 836 | 1136, 1118, 1096 |
| same rig object after | yes | yes | yes | yes |
| bone count, deform count, constraints, drivers after (unchanged rig) | 85, 21, 59, 53 = same | same | same | same |
| action still assigned right after (keyed switch) | **yes** | yes | yes | yes |
| action users after / fake user | 1 / no | 1 / no | 1 / no | 1 / no |
| switch values after (set only, IK 0 and FK 1) | kept | kept | kept (all 4) | kept |
| switch keyed (animation of the switch) | kept | - | kept | - |
| action in a saved copy and reloaded | **yes** | yes | yes | yes |
| F-curves that resolve after | 13 of 13 / 12 of 12 | all | 58 of 58 / 54 of 54 | all |
| deform matrices at frames 1, 11, 21 vs before (mm / deg) | 0.0 / 0.0 | 0.0001 / 0.0 | 0.0 / 0.0 | 0.004 / 0.0 |
| evaluated mesh vs before | 0.0 mm | 0.002 mm | 0.009 to 0.010 mm | 0.055 mm |
| vertex weights (by group) | unchanged | unchanged | unchanged | unchanged |
| deform bone names | same | same | same | same |
| edit: reference bone lengthened by 10 % (`thigh_ref.l`, hand: `arm_ref.l`) | 0.4252 -> 0.4677 m | arm 4.0 mm of joint move | 0.4252 -> 0.4677 m | joints 20.6 mm |
| ... max rest joint move after | 42.5 mm, 19 deform joints over 1 mm | 4.0 mm, 23 | 42.5 mm, 12 | 20.6 mm, 10 |
| ... same object, action kept, in saved copy | yes, yes, yes | yes, yes, yes | yes, yes, yes | yes, yes, yes |
| ... posed deform bones vs before edit | up to 46.7 mm / 2.5 deg | 4.0 mm / 0.7 deg | 45.1 mm / 2.0 deg | 23.8 mm / 2.3 deg |
| ... posed mesh vs before edit | up to 39.3 mm | 6.9 mm | 39.3 mm | 19.0 mm |

**Does Rebuild keep animation on this engine? Yes.** The generated rig is rebuilt in place, the action stays assigned and
in the file after save and reload. Unlike Rigify's Generate (which detaches the action and resets the switch properties),
ARP leaves the animation data and the custom property values alone.

Remarks:
- The edit moved the joints and everything below; the mesh does **not** follow: weights are kept by name, so the mesh bends
  around the old shape (posed mesh up to 39 mm off after a 42.5 mm move). Re-binding or re-weighting is the user's job.
- On the biped the left edit moved the right leg too (`foot.r` moved 42.5 mm, `leg_stretch.r` 45.1 mm). ARP builds the right
  side from the left side's reference bones. An edit made on a `.r` reference bone was not tested.
- The small non-zero numbers (mesh 0.002 to 0.055 mm, deform 0.004 mm on the dog in IK) are below any visible effect; cause not
  followed (IK solver iteration on a regenerated chain is a guess).

### 4.2 Not a rebuild issue but seen in the dog: the `0`-expression drivers (section 2.3).

### 4.3 What survives a rebuild that is not animation (`scripts/rebuild_extra.py`, `results/rebuild_extra__leg_single.json`)
Before pressing: an unkeyed pose value on a control, a custom property, a constraint, a driver, a bone-collection assignment,
and a new bone were added by hand. After: pose value kept (0.1 m), custom property kept (7.0), user constraint kept, user driver
kept, collection kept, user bone kept (bone count 86). One change did not survive: a control-shape scale set by hand on
`c_leg_pole.l` went back to 1.0 (that property may be driven by the switch drivers; not followed up).

## 5. Add-on on and off (`scripts/onoff.py`, `scripts/onoff_cmp.py`, `results/onoff_*`)

Same file, same pose (the IK variant and the FK variant of the config at full amount), evaluated deform bones and the evaluated
mesh, once with the add-on registered and once without (two private resource folders, no script auto-run):

| | leg_single | biped_light |
|---|---|---|
| deform matrices, max entry difference | 0.0 | 0.0 |
| evaluated mesh, max coordinate difference | 0.0 | 0.0 |
| driver variables that fail to resolve (on / off) | 0 / 0 of 53 | 0 / 0 of 216 |
| invalid drivers (on / off) | 0 / 0 | 0 / 0 |

So **the rig moves without the add-on**. "No text block in the file" is true (0 text blocks) and here it is also true that the
rig works without the add-on. What is lost without the add-on (read from the registered add-on, not run):
- **Operators** (145 `arp.*` and `pose.arp_*` names with the add-on on, 0 without): Match to Rig (rebuild), bind/unbind to rig,
  `pose.arp_leg_ik_to_fk_`, `pose.arp_leg_fk_to_ik_`, arm versions, bake versions of these, `pose.arp_snap_pole`,
  `pose.arp_snap_limb_lock`, `pose.arp_snap_pin`, `arp.childof_switcher` and `arp.childof_keyer` (parent switching with keep
  transform), `arp.switch_all_fingers`, `arp.reset_pose`, `arp.snap_head`, pickers, layers sets, export, retarget, remap.
  The snap and bake operators come from the add-on's "rig tools" part (also shipped as a separate small add-on). Not run here.
- **Panels** (Auto-Rig Pro tab, rig layers, properties of each control) and the picker.
- **Registered properties**: 195 on scene, object, pose bone and armature data, e.g. `rig_spine_count`, `arp_rig_type`,
  `rig_fingers_rot` (stored in the file as plain custom properties and still readable without the add-on, but without a panel).
- **Handlers**: 1 frame-change handler and 3 load handlers (cleanup of line effects); not needed for the pose.
- **Switch properties** (`ik_fk_switch`, `auto_stretch`, ...) and the **drivers** exist in the file and work without the add-on;
  the only way to change them then is the Bone properties tab (custom property fields), not a switch button.

## 6. Plain Blender (F) and file shipping

Harness section F: all four files, both variants, opened in plain Blender 5.4.0 daily (4fbd8b2332fd): deform matrices 0.0 mm,
0.0 deg. A rig made by ARP can be opened and posed by someone without the add-on: yes, **with the limits of section 5**
(no snapping, no parent switcher with keep transform, no rebuild, no panel; switches are custom property fields).

## 7. Option 4 notes: what we would own on top of ARP

- **Fitting source bones to a mesh.** ARP's description of a body is its reference bones (`_ref`) plus properties
  (`rig_spine_count`, finger count, toes). The test file builder placed them by landmarks (setup notes) and ARP built from there.
  ARP also has its own auto-placement (the "Smart" part, `auto_rig_smart.py`); not run, not judged. If we keep ARP, we own: the
  landmark detection that sets the reference bones, and which preset (human, dog, horse, bird, free, plus limb modules) to start from.
- **Rig description.** The reference bones plus the preset name and a few properties (`arp_rig_type`, `rig_spine_count`, `rig_fingers_rot`) are the
  description. They stay in the generated armature (leg 21 of 85 bones, biped 65 of 338), which is both an advantage (rebuild
  works in place, section 4) and a cost (hidden bones in every shipped file; they have no constraints).
- **Snapping, parent switching.** Exist only as add-on operators (section 5); we would have to supply our own native versions if
  the rig must work for users without the add-on. The switch itself is one custom property on the IK control (`ik_fk_switch`)
  and parent switching is `pole_parent`/`head_free`, plus Child Of constraints; a native snap operator needs to read these names.
- **Rebuild that keeps animation.** The engine does it already (section 4). What we would have to add: refitting weights/mesh
  after the reference edit (ARP leaves weights as they are), and mirror handling when the right side is edited.
- **Licence.** The add-on's own file says the source is released under the GPL, version 3, assets (icons, preset `.blend`
  files) are "Royalty Free" and CC0, and that a rig generated by the end user is the sole property of the end user. The extension
  manifest in the same folder says "GPL-2.0-or-later, Royalty Free, CC0": the two texts differ on the GPL version. The add-on is
  sold; the purchase terms are not in the folder (not checked). Whether the GPL code could be taken into our fork, and under
  which conditions, is a legal question: **not decided here**. Nothing from the add-on is copied into this record.
- **Could a rig made by this engine be shipped inside a user's file and opened without the add-on?** Yes: no script, 0 text
  blocks, all drivers simple (190 of 194 verified on the biped, the other 4 not perturbable by the harness but evaluating),
  evaluated result identical with and without the add-on. The file is heavy (85 bones for one leg, 338 for a biped, 53 and
  194 drivers) and not editable without the add-on's operators beyond the property fields.

## 8. Not checked

- Timing of any kind (commands in `TIMING_COMMANDS.txt`). The rebuild operator times in 4.1 were taken on a machine that was not
  idle and are indicative only.
- The add-on's snap and bake operators, the pickers, export, Smart auto-placement, and the separate Rig Tools add-on (not installed).
- Editing a `.r` reference bone, rigs with a scaled or rotated armature object, rebuild after changing the preset or limb count.
- The dog's 20 `0`-expression IK drivers: the pose at switch 0.5 (influences were read, the pose was not compared with the other files).
- The other 14 `arp__*` files and the quality of the automatic weights.
- Viewport draw cost (no window); the `cs_*` shape objects' draw cost.
- Parent-switch (`pole_parent`, `head_free`) behaviour by pose; the drivers that the harness could not perturb (pole angle, jaw).
- The cause of the sub-0.1 mm differences after a rebuild.
- The full text of the purchase terms.

## 9. Files

`ENGINE_TRIAL.md`, `TIMING_COMMANDS.txt`, `configs/arp__{leg_single,hand_realistic,biped_light,quad_dog}.json`,
`results/arp__<subject>.json` (harness v2, sections A-F), `results/rebuild__arp__<subject>.json`, `results/rebuild_extra__leg_single.json`,
`results/onoff_*`, `results/content_*.json`, `results/motion_*.json`, `results/axis_*.json`, `results/inspect_*.json`,
`scripts/` (harness copy, gen_configs, axis/motion probes, rebuild_arp, rebuild_extra, onoff, onoff_cmp, content_probe, chain_dump,
drv_kinds, summarize, inspect_file), `run.sh`.
`userres_arp/` is a private resources folder with the add-on installed for these runs; `userres/` is the one without it.
