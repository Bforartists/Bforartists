# Review of the Auto-Rig Pro (`arp`) engine trial, task #7168

Reviewed: `engines/arp/ENGINE_TRIAL.md`, `configs/`, `results/`, `scripts/` (not edited). Everything below was rerun
with the reviewer's own scripts in `review/scripts/` (results in `review/out/`). Build: Bforartists 5.4.0 Alpha
(daac4b00d943), background, `-t 1`, scripts not auto-run. Add-on: Auto-Rig Pro 3.72.37, unzipped into a private
resources folder of the review (`review/userres_arp`, removed after the runs) and enabled per process; runs "without
the add-on" use an empty resources folder. No add-on code is copied into this record; Python errors raised inside
the add-on are given by exception type only.

## Verdict

**Holds:**
- Size, depth and driver counts. Own depth code gives the same hops as the tester on all four files: max 7, median
  6 / 5 / 5 / 2 (leg / hand / biped / dog). The histograms are identical.
- The chain table for the leg: every hop and constraint is named correctly.
- Add-on off versus on gives the same pose: 0.0 difference over 7 frame changes, IK and FK, on the leg, biped and dog.
- "Rebuild keeps animation: yes", for the operation the button exists for. Match to Rig after an edit of the
  reference bones keeps the action assigned (1 user), the F-curves resolve, the switch values stay (keyed or only set)
  and the action is in a saved copy. Reproduced on all four files with the button's own invoke path.
- The licence quotes are correct.

**Changes:**
1. **Match to Rig is not a regenerate.** It moves the existing bones onto the reference bones. It adds twist bones
   when the stored count goes up, but it does not recreate a deleted bone: it stops with a Python error. It does not
   restore a deleted constraint either. That is why it keeps animation: it never removes the animation data.
   Rigify's Generate clears it. The real structural rebuild is the add-on's **Limb Options** dialog (spine count,
   fingers, toes, twist bones), followed by Match to Rig. **On this build Limb Options cannot run at all**:
   `TypeError: ARP_OT_show_limb_params.__init__() takes 1 positional argument but 2 were given` (the 2024 add-on's
   `__init__` signature; Blender 5.x passes arguments). The same signature is on the Smart auto-placement "add marker"
   operator; that one was not run. With a session-only stand-in for `__init__`, Limb Options runs and the animation
   stays assigned, but:
   - removed fingers or toes leave their mesh behind: 84 mm (pinky off) and 104 mm (toes off) at the keyed frame;
   - a spine 3 -> 4 change alters the motion: 65 mm on `spine_02.x`, 17 mm on the mesh. Remapping the chest curves
     to the new top control makes it worse (49 mm).
   See R2.
2. **Renames break Match to Rig.** A renamed control or deform bone makes it stop with a Python error (rig left
   unchanged, animation kept). A renamed reference bone makes it skip that limb without a message: a 10 % edit is
   ignored (0.0 mm moved, result `FINISHED`). A wrapper that renames back, presses and renames again restores
   everything exactly (0.0 mm).
3. **"The mesh is not refitted (up to 39 mm)" is a test artefact, not a defect.** The test moved the bones and not
   the mesh. At rest the mesh does not move (0.001 mm). When the mesh and the reference bones are scaled together
   (a 10 % taller character), the kept weights follow: the FK-posed mesh matches the scaled expectation within
   0.004 mm. In IK the difference is 15 mm, which is exactly 10 % of the keyed 0.15 m local offset; that holds for any
   rig. Refitting, if wanted, is one Bind (33 to 391 ms). Bind rewrites the weights (leg: 374 entries before, 457 after,
   542 changed), so hand painting is lost.
4. **The dog's IK/FK switch is not broken.** The 20 drivers with expression `0` have a two-key driver curve
   (0 -> 1, 1 -> 0), so the output is a constant 1.0. The add-on's own update code sets this deliberately to keep the
   first constraint in the stack at full influence (a comment in the add-on's code says the driver curve turns 0 into 1); the FK
   copies stacked on top blend in. Measured: at switch 1, moving the IK foot control 0.15 m moves the leg's deform
   bones 0.0 mm (0.08 deg); at switch 0, a 30 deg FK thigh turn moves them 0.0 mm. These 20 drivers are dead weight
   (constants), not faults. The tester's "why the stored expression 0 does not write 0 was not found" is answered.
5. **The add-on's own options cannot make a light leg.** Limb Options has no setting for the no-stretch twin chain,
   the foot-roll pivots, the IK/FK blend or the Child Of parent switch. The lightest leg the options give (toes off,
   1 twist bone, secondary controllers None, soft IK off) has 57 bones, 59 constraints, 53 drivers and still **7 hops**
   (6 of 7 deform bones over 4). The lightest biped (no fingers): 210 bones, 208 constraints, 184 drivers, 7 hops;
   with spine count 1: 203 bones, 7 hops.
6. **The two headless stand-ins are not needed for Match to Rig.** Match to Rig ran and moved the joints 42.5 mm
   with no `Bone.select` stand-in and no viewport override (leg and biped). They are needed for Limb Options (the
   `__init__` stand-in) and, per the setup notes, for append and bind (not rechecked).
7. **The dog file is not in the state Match to Rig produces.** The first press on the file as saved moves 10 lip
   deform bones by up to 27 mm and 120 deg at rest. They carry no weight, so the mesh moves 0.06 mm. Presses after
   the first change nothing. The tester did not see it because three timed presses ran before the protocol
   snapshot. The other three files: 0.0 mm (rotation differences of 0.04 to 0.1 deg are float noise of the
   measurement).

**Unproven / not checked:** plain Blender (section F) not rerun; Bind and append without the stand-ins; the Smart
operators (inferred broken from the same signature, not run); the purchase terms; viewport draw cost; quality of
the automatic weights; restoring b-bone, IK-stretch and shape-scale settings by a wrapper (the loss is measured;
the restore is not).

## Corrected tables

### Size (A), reviewer's counts; the tester's numbers hold unless marked

| | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| bones | 85 | 102 | 338 | 500 |
| reference bones (collection `Reference`; no constraints; nothing in the rig depends on them) | 21 | 23 | 65 | 113 (117 contain `_ref` in the name; 4 are eye controls `c_eye_ref*`) |
| control / control+deform / deform only / mechanism (visible collection or custom shape) | 14 / 15 / 6 / 29 | same as tester | same | same |
| deform bones | 21 | 25 | 72 | 128 |
| **deform bones that carry no weight on the bound mesh** (new) | 4 | 1 | 17 | **72** (face mostly) |
| constraints / IK / drivers / b-bone bones | 59 / 2 / 53 / 7 | 66 / 2 / 43 / 0 | 256 / 8 / 194 / 18 | 310 / 15 / 271 / 40 |
| drivers with a constant result (expression `0` through a 0->1 / 1->0 curve) | 0 | 0 | 0 | 20 |

Content-list correction: the dog's "face, about 220 bones" is mostly decoration on this mesh. 72 of its 128 deform
bones carry no weight. In the hand and biped the finger "control+deform" bones include unweighted tips.

### Depth (B), reviewer's own code (`scripts/rv_common.py` `hops`)

Definition: parent hops free; each constraint, IK-chain or driver link to another bone counts 1. A driver variable
that reads a pose channel or custom property is a leaf, because Blender's depsgraph links it to the bone's local
values, not to its final matrix.

| | leg_single | hand_realistic | biped_light | quad_dog |
|---|---|---|---|---|
| hops max (median) | 7 (6) | 7 (5) | 7 (5) | 7 (2) |
| without the IK-chain rule | 7 | 6 | 7 | 7 |
| deform bones over 4 | 19 of 21 | 21 of 25 | 54 of 72 | 38 of 128 |
| custom-space constraint targets (extra edges) | 0 | 0 | 0 | 0 |
| **lightest the add-on's options give** | **7 (6), 57 bones, 59 cns, 53 drivers** | not run | **7 (6), 210 bones, 208 cns, 184 drivers** (no fingers); 203 bones with spine 1 | not run |

A first version of the reviewer's code treated a driver's channel read as a link to the bone's final matrix. That
gave the dog 8 hops. With the depsgraph rule it is 7, like the tester.

### Rebuild (Match to Rig, pressed with the button's invoke path)

| case | file | action assigned / F-curves resolve / switch kept / in saved copy | deform pose vs before | posed mesh vs before (frame 21) |
|---|---|---|---|---|
| unchanged, switch keyed / only set | leg, hand, biped | yes / all / yes / yes | <= 0.002 mm | <= 0.008 mm |
| unchanged, first press on the file as saved | dog | yes / 64 of 64 / yes / yes | **27 mm, 120 deg (10 lip bones, unweighted)** | 0.06 mm |
| thigh (hand: upper arm) reference +10 % | leg / hand / biped / dog | yes / all / yes / yes | 46.7 / 4.0 / 45.1 / 27.0 mm | 39.3 / 6.9 / 39.3 / 19.0 mm |
| same, mesh at rest | all | - | - | 0.000 to 0.002 mm (mesh unchanged at rest) |
| mesh and references scaled 1.1 together, FK / IK | leg | yes / 13 of 13 / yes / yes | vs scaled expectation 0.04 deg (FK); 15.0 mm (IK, = 10 % of the 0.15 m keyed offset) | vs scaled expectation **0.004 mm** (FK), 15.5 mm (IK) |
| Add Limb: tail | biped | yes / 58 of 58 / yes / yes | 0.002 mm | 0.005 mm |
| Limb Options, as shipped | leg, biped | operator cannot be created (TypeError) | - | - |
| Limb Options (with `__init__` stand-in): twist bones 1 -> 2 | leg | yes / all / yes / yes | joints move 71 mm (bone split); 2 new deform bones without weights | 0.001 mm |
| ... toes off | leg | yes / all / yes / yes | 0.0 mm on the remaining bones | **104 mm** (toe vertices left behind) |
| ... pinky off | biped | yes / all / yes / yes | 0.002 mm | **84 mm** |
| ... spine 3 -> 4 | biped | yes / 58 of 58 / yes / yes | **65 mm** (`spine_02.x`), 17 mm upper body; new `spine_03.x` without weights | **17 mm** |
| renamed control `c_foot_ik.l` | leg | yes (press failed, rig unchanged) | 0.0 | 0.0 |
| renamed deform `leg_stretch.l` | leg | yes (press failed, rig unchanged) | 0.0 | 0.0 |
| renamed reference `thigh_ref.l` + 10 % edit | leg | yes, `FINISHED` | **edit ignored: 0.0 mm moved** | - |
| one mechanism bone deleted (`leg_ik_nostr.l`) | leg | press fails; bone not recreated | - | - |
| Match to Rig time (3 presses, machine not idle) | | leg 65-68 ms, hand 109-113, biped 550-609, dog 796-817 | | |

What survives a press that is not animation (leg, `edits` case): a changed rotation mode, a lock, a changed
constraint influence, a changed driver expression, user bones and user constraints are kept. Reset by the press:
b-bone segments (4 -> 1), IK stretch (0.37 -> 0.993), custom shape scale (2 -> 1). A deleted add-on constraint stays
deleted.

### Wrapper around the engine's rebuild: what our code could restore (tested on the cases above)

| need | result |
|---|---|
| hold and re-assign the action | not needed: never unassigned. One exception, read from the add-on's invoke: if the armature object is scaled and its action has object-scale keys, the button unlinks the action (not run) |
| restore switch properties | not needed: kept, keyed or not |
| rotation modes | not needed: kept |
| b-bone segments, IK stretch, control-shape scale | needed: reset by the press. Store and write back after (not tested; plain properties) |
| renamed controls / deform bones | rename back, press, rename again: **0.0 mm, all 13 curves resolve** (works) |
| renamed reference bone | must be caught before the press: the add-on skips the limb silently |
| removed fingers / toes (Limb Options) | merge the removed bones' vertex groups into the nearest surviving deform ancestor: mesh **84 -> 0.005 mm** (pinky), **104 -> 0.001 mm** (toes). Works |
| deform flag switched off by Limb Options (`c_thigh_b.l`) | write it back: works (no weight on it in this file, so no visible change) |
| added deform bones (twist, spine) | have no vertex group: need weights (Bind, or our own split). Not restorable by renaming |
| spine count change | remapping chest curves `c_spine_02.x` -> `c_spine_03.x` gives 49 mm instead of 17 mm: **does not work**. A changed skeleton changes the motion; this needs retargeting, not mapping |

## Findings by importance, with evidence

**R1. Rebuild keeps animation: yes, because Match to Rig aligns the existing rig in place.** Evidence:
`out/rb__*__unchanged.json`, `__static.json`, `__proportion.json`, `__delete_bone.json`, `__edits.json`; and
`out/bare__*.json`. The yes holds for edits of reference-bone proportions and for added limbs. The comparison with
Rigify is not like for like: Rigify regenerates and clears the animation data; this engine never rebuilds the bones,
so it never touches it. It is the button a user presses after changing proportions ("Edit Reference Bones", then
"Match to Rig").

**R2. Structural changes go through Limb Options, which fails on Bforartists 5.4.** Evidence:
`out/rb__biped_light__spine4.json`, `__pinky0.json`, `out/rb__leg_single__twist2.json`, `__toes0.json`. Field
`steps[limb_options_unpatched].error` holds the TypeError. Every case first records the failure of the unmodified
add-on, then repeats with a session-only `__init__` stand-in (`rv_common.init_stand_in`). For a user of this build,
spine, neck, finger, toe and twist counts cannot be changed. Note: raising a twist count on the reference bone without
Limb Options still added two twist bones on the next Match to Rig (first twist run). So Match to Rig does read some
counts.

**R3. The lightest rig the engine can make still has 7 hops.** Evidence: `out/light__leg_single.json`,
`out/light__biped_light_nofingers*.json`. The deepest chain is unchanged: Stretch To -> Copy Rotation -> Copy Location
-> Copy Rotation from the no-stretch twin -> IK -> Transformation (foot roll) -> Child Of. Toe removal took away 28
bones but 0 constraints and 0 drivers: the toe chains were plain FK bones. For option 4 this means the depth must be
cut by editing the generated rig after Match to Rig (our own post-processing), or by forking the generator.

**R4. Licence: the texts differ but do not conflict for code.** Root `LICENSE.txt`: source code under "the GNU
General Public License, version 3"; assets under "Royalty Free license and CC0"; "a rig generated with Auto-Rig Pro by
the end-user ... is the sole property of the end-user who has full rights on it". `src/LICENSE.txt`, the
`__init__.py` header, `remap_presets/LICENSE.txt` and the manifest (`SPDX:GPL-2.0-or-later`) say GPL 2 or later,
which includes 3. The other `src/*.py` files carry no header. The asset split matters more than the GPL version:
- `armature_presets/*.blend` (human, dog, horse, bird, free): CC0;
- `limb_presets/modules.blend`, which Add Limb appends from (the leg, hand and foot rows are "free + limb" rigs):
  "Royalty Free ... Files cannot be freely redistributed and sold";
- `misc_presets` (humanoid export, Smart facial setup) and `icons`: the same Royalty Free terms.

So the GPL code could legally be taken into a GPL project. But the limb templates it needs could not be shipped, and
generated rigs are the user's to ship. Purchase terms: not in the folder, not checked. A legal reading is still
needed.

**R5. Add-on on/off: identical, and no frame handler changes the pose.** Evidence: `out/onoff__*__{ik,fk}__{on,off}.json`.
Leg, dog and biped, IK and FK, frames 1, 6, 11, 16, 21, 11, 1 evaluated with `frame_set`: deform and mesh difference
0.0. The mesh moves 238 / 963 mm (leg), 302 / 564 (dog), 294 / 975 (biped). With the add-on: 145 `bpy.ops.arp`
operators and the frame handler `rig_layers_anim_update`. Without it: 0 operators. The handler `on_frame_changed`
exists without the add-on, so it is not the add-on's. The tester's list of what is lost without the add-on holds.

**R6. The dog's `0` drivers** (item 4 under "Changes"). Evidence: `out/switch__quad_dog.json`, `out/depth__quad_dog.json`
`drivers`. The leg file uses the usual blend and works the same (`out/switch__leg_single.json`).

**R7. Depth table and chain verified independently** (`out/depth__*.json`, `worst_path`). The tester's list of hops
"a light recipe could drop" is right. The "minimum honest chain of 3 hops" holds only when a parent switch is
included: deform -> IK result -> IK solve -> target with Child Of. Without the parent switch it is 2. A foot roll
built from plain parenting adds 0; one roll slider (Transformation or driver) adds 1.

**R8. Configs: same motion as the test instructions, with documented exceptions** (`out/motion__*.json`). Leg IK: the foot rises
0.150 m world Z and turns 25.0 deg about world X. The pole moves 0.10 m world +X (outward, left leg). The toe turns
30 deg about world X. Leg FK: thigh and shin turn 30 / 40 deg about an axis 5.7 deg from world X (the leg's own bend
axis); foot and toe turn 20 / 30 deg about X. Biped torso: up 0.05 m. Arms (tester's documented change): hand IK
inward 0.10 m and down 0.10 m, and its 25 deg turn is about world Y (roll along the arm), not a pitch. Check that
the other engines' arm configs use the same axis before the timing pass. No keyed channel is locked.

**R8b. Other file facts the trial relies on** (`out/facts__*.json`). Preserve Volume is on for every bind. Subdivision
Surface is off in the viewport, except Multires (on) on the hand. On the biped `forearm_ik.l` carries a saved
(non-unit-scale) pose value. The second bone the tester names (`c_arm_fk.r`) is below 1e-6 in this check. Limb
Options switched `c_thigh_b.l` from deform to non-deform; it has no vertex group, so nothing changed.

## What this engine would cost us under each option

- **Option 1 (our own light recipes):** none of the engine. The ideas are worth keeping, not the code:
  - reference bones kept in the rig as the rebuild source;
  - a rebuild that moves bones in place, so the action, the switch values and the weights are never touched;
  - IK first in the stack at constant influence, FK on top.

  Its depth (7) and its driver load (53 on one leg, 30 of them display-only, 20 constant on the dog) are what a
  light recipe avoids.
- **Options 2 and 3:** not about this engine.
- **Option 4 (our placement and handling on top of ARP):**
  - A paid dependency every user must buy. We could not bundle `limb_presets/modules.blend` or the icons.
  - A 2024 release that already breaks on our 5.4 build in Limb Options (and, inferred, Smart markers). We would
    carry stand-ins or patches.
  - The rig cannot be made lighter than 7 hops or 57 bones per leg through its own options.

  On top we would have to own:
  - landmark fitting of the reference bones;
  - a wrapper for renames, restoring b-bone, IK-stretch and shape settings after each press, and merging weights
    of removed parts;
  - weights for added parts, and native snapping and parent-switch operators if the rig must work without the add-on;
  - a post-process that strips the stretch twin, the foot roll and the display drivers to reach 4 hops. That
    edits the generated rig after every press, so it must be re-applied after each rebuild.

  The rebuild that keeps animation comes free; it is the strongest point in this engine's favour. Shipping the
  result inside user files is allowed by the root licence text and works without the add-on.

## Files

All under `<work>/engines/arp/review/`:

- `REVIEW.md` (this file);
- `run.sh` (`URES=arp|plain run.sh <blend> <script> -- args`);
- `scripts/`:
  - `rv_common.py`: own depth code, keying, snapshots, stand-ins;
  - `depth_size.py`, `arp_info.py`, `switch_probe.py`, `rebuild_cases.py` (all rebuild cases and wrapper tests),
    `lightest.py`, `onoff.py`, `idempotent.py`, `file_facts.py`, `bare_press.py`, `classes.py`, `motion_check.py`;
- `out/`:
  - `depth__*`, `info__*`, `switch__*`;
  - `rb__<file>__<case>.json` (unchanged, static, edits, delete_bone, proportion, scale_all_{fk,ik}, spine4,
    pinky0, twist2, toes0, addtail, renctrl, rendef, renref, renrefedit);
  - `light__*`, `onoff__*`, `idem__*`, `facts__*`, `bare__*`, `classes__leg_single`, `motion__*`.

The add-on copy in `userres_arp/` was deleted after the runs. To rerun, unzip the add-on archive from the library
into `userres_arp/scripts/addons/` and rename the folder to `auto_rig_pro`.
