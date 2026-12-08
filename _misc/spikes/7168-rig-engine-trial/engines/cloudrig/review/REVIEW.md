# Review of the CloudRig engine trial (task #7168)

Reviewed: `engines/cloudrig/ENGINE_TRIAL.md`, its configs, results and scripts. Everything below was rerun with the
reviewer's own scripts (`review/scripts/`, results in `review/out/`), on a private copy of CloudRig 2.2.34 in
`review/userres/` (copied from the tester's copy, `__pycache__` removed). Build: Bforartists 5.4.0 Alpha, hash
daac4b00d943, background mode, `-t 1`, scripts in the files not run. The harness (`harness_v2.py`, sha256 66dd189c...)
was only used, unchanged, for a cross-check of the light variants. No timing numbers here (shared machine); operator
times are rough.

## Verdict

**Holds:** size, driver and depth tables (my own depth code gives the same hops: leg 7/7, biped 10/8, hand 6/6,
dog 10/8, max/median); the deepest leg chain; "add-on on/off gives the same pose" (0.0 mm, 0.0 deg, leg and biped, IK
and FK); "0 drivers need Python"; "Rebuild keeps the assigned action, and the pose, when the switches are keyed"
(0.0 mm on leg and biped); "unkeyed switches reset" (leg 28.7 mm / 3.5 deg, biped 50.1 mm / 35.0 deg, IK variant);
the two `no_response` driver families respond (now also checked on biped, hand and dog, without the add-on);
licence GPL-3.0-or-later.

**Changes:**

1. **"Rebuild keeps animation: yes" is too broad.** It is yes only for animation held in the *active action* of the
   rig, with every switch keyed, and with no change that renames or re-orients a keyed control or a deform bone.
   Measured through `pose.cloudrig_generate` on the leg (and the main cases on the biped):
   - Unkeyed switches: the IK/FK switch itself resets to IK. A pose made in FK with the switch only set is off by
     **841 mm** (leg) and **801 mm** (biped) after the press, not 22-51 mm.
   - **NLA is lost completely.** Animation that lives in NLA strips (pushed down or stashed) is not carried; the
     strips' actions drop to 0 users and are **gone from the saved file** (leg and biped; pose 203 / 250 mm off).
   - User edits on the generated rig are lost: an added constraint, its driver, a custom property, a changed rotation
     mode, a changed B-Bone value (leg 106 mm, biped 100 mm off, mostly from the lost constraint).
   - Renamed metarig bone (`Knee.L` -> `Shin.L`): keys on the renamed FK control no longer resolve (3 F-curves,
     365 mm), the renamed deform bones lose their weights (16 vertices unweighted, mesh 180-534 mm off), and an object
     parented to a renamed deform bone jumps 418-784 mm.
   - Changed component option: `Stretch Segments` 2 -> 1 renames the deform bones (73 vertices unweighted, mesh
     210 mm off); `Foot Roll` off turns the toe control's rest axes by **177 deg**, so the old toe keys now bend the
     toe the other way (85 mm at the toe tip, mesh 96 mm), with every F-curve still "resolving".
   - Action slots: kept (the second slot `alt_take` stays assigned). Added metarig bone: no effect (0.0 mm).
     Proportion change (+10 % thigh): keys kept, joints move by the added length, weights untouched (as reported).
2. **A wrapper of ours can carry most of this** (`scripts/bfa_wrap.py`, about 330 lines, around the unchanged
   operator): unkeyed switches, NLA, user constraints/drivers/properties, rotation modes, B-Bone edits and a renamed
   metarig bone all came back to **0.0 mm / 0.0 deg** on leg and biped, actions kept in the saved file. It could not
   restore: option changes that rename or merge deform bones (needs re-weighting), option changes that re-orient a
   control (keys would need converting into the new control space), and the proportion change (needs re-binding).
3. **The lightest rig CloudRig can make by its own options still fails the four-hop goal:** leg **5** hops
   (35 bones, 30 constraints, 16 drivers), biped **8** hops (160 bones, 138 constraints, 58 drivers). The tester's
   "about 3" is for a light recipe of our own, not reachable through CloudRig's options. The floor comes from
   parts every CloudRig limb always builds (separate ORG/FK/IK layers joined by Copy Transforms, stretch controls,
   IK stretch limit with a driver, a counter-twist driver).
4. **Two causes in the report are wrong.** The small pole effect (2.3 mm for 0.1 m) is not caused by CloudRig's
   "Flatten IK Chain": the Rigify rig of the same subject has the same rest bend (knee 5.5 deg, elbow 6.3 deg); the
   landmarks give an almost straight limb. The display-bone offset (0.16-1.6 mm) is explained: see F7.
5. **The 15 warnings were read** (F5): one real defect in the leg file (a parent-switch slot pointing to a bone that
   does not exist), the arm "IK mismatched with FK" warnings trace back to the test file's hand-roll adjustment, and
   CloudRig's own warning "the rig's drivers ... require Python" is false for these rigs.
6. Config detail: `TORSO-Spine` local Z is world forward (-Y), so the biped torso move is 0.05 m **forward**, not
   "up" as the report says; the IK hand move (local X) is mostly **down** (world -Z); the arm pole move is mostly up.

**Unproven / not checked:** IK/FK snapping accuracy (needs the add-on's operators in a UI context); whether a metarig
roll fix removes the 3.9 deg foot offset of the no-bendy variants; viewport cost; timings; the other 14 CloudRig files;
a wrapper that converts keys after a control re-orientation; edits made in Edit Mode on the generated rig.

## 1. Corrected tables

### 1.1 Size, drivers, depth (my code: `scripts/inspect_meta.py` -> `out/inspect__*.json`)

| | leg_single | biped_light | hand_realistic | quad_dog |
|---|---|---|---|---|
| bones / deform / bendy deform | 53 / 6 / 6 | 242 / 29 / 29 | 142 / 24 / 24 | 278 / 35 / 35 |
| constraints | 48 | 208 | 96 | 229 |
| drivers (all simple expressions, 0 Python) | 53 | 264 | 159 | 300 |
| drivers reading another bone (transform or `.length`) | 38 | 184 | 147 | 220 |
| drivers reading only a property | 15 | 80 | 12 | 80 |
| hops, parents free (max / median) | **7 / 7** | **10 / 8** | **6 / 6** | **10 / 8** |
| deform bones over 4 hops | 6 of 6 | 26 of 29 | 24 of 24 | 28 of 35 |
| same, with B-Bone custom handles counted as hops | 7 / 7 | 10 / 8 | 6 / 6 | 10 / 8 |
| Generate warnings | 15 | 8 | 14 | 4 |

The tester's "36 of 53 read another bone's transform" counts Transform-Channel variables only; 2 more drivers read a
bone's `.length` (IK stretch limit), hence 38. B-Bone handles do not change any hop count.

### 1.2 Lightest rig through CloudRig's own options (`scripts/light_variants.py` -> `out/light__*.json`)

Steps applied cumulatively to the metarig, Generate pressed after each. Hops by my code; the harness (`--only A,B,D`)
gives the same hops on the saved light rigs (`out/harness_light_*.json`), and Blender's own serial
constraint/IK/driver steps (depsgraph, harness "D1").

| leg_single | bones | constraints | drivers (bone-reading) | hops max / median | depsgraph serial steps |
|---|---|---|---|---|---|
| as in the file | 53 | 48 | 53 (38) | 7 / 7 | 18 |
| + Stretch Segments 1 | 47 | 38 | 41 (26) | 7 / 6.5 | |
| + B-Bone density 0 (no bendy segments) | 43 | 41 | 18 (3) | 6 / 6 | |
| + parent switching off | 43 | 41 | 18 (3) | 6 / 6 | |
| + FK hinge off, no FK root | 42 | 38 | 16 (3) | 6 / 6 | |
| + Foot Roll off | **35** | **30** | **16 (3)** | **5 / 5** | **10** |
| + single-axis joint off | 35 | 30 | 16 (3) | 5 / 5 | |
| + no IK pole (generator warns: "IK without pole must use axis locks") | 31 | 27 | 13 (2) | 5 / 5 | 10 |

| biped_light | bones | constraints | drivers (bone-reading) | hops max / median | over 4 | depsgraph serial steps |
|---|---|---|---|---|---|---|
| as in the file | 242 | 208 | 264 (184) | 10 / 8 | 26 of 29 | 20 |
| + Stretch Segments 1 | 218 | 168 | 216 (136) | 9 / 8 | 18 of 21 | |
| + B-Bone density 0 | 191 | 181 | 92 (12) | 9 / 7 | 16 of 21 | |
| + parent switching off | 187 | 177 | 76 (12) | 8 / 6 | 16 of 21 | |
| + FK hinge off, no FK root | 179 | 159 | 64 (12) | 8 / 6 | 16 of 21 | |
| + Foot Roll off | 165 | 143 | 64 (12) | 8 / 5 | 16 of 21 | |
| + spine "Cartoon" -> "Simple" | **160** | **138** | **58 (12)** | **8 / 6** | 16 of 21 | **12** |
| + single-axis joint off | 160 | 138 | 58 (12) | 8 / 6 | 16 of 21 | |
| + no IK poles (warns) | 144 | 126 | 46 (8) | 8 / 6 | 16 of 21 | 12 |

Deepest chain of the lightest leg (5 hops): `DEF-Thigh.L` -Copy Scale-> `STR-Thigh.L` -counter-twist driver->
`Thigh.L` (ORG) -Copy Transforms IK-> `IK-M-Thigh.L` -IK-> `IK-M-Foot.L` -Limit Distance driver (reads `.length`)->
`SCALE-Knee.L`. Lightest biped (8): the arm chain hangs off `Shoulder.L` (Copy Transforms FK) -> `FK-Shoulder.L` ->
`Chest` (Copy Transforms FK) -> `MCH-Chest` (Copy Transforms) -> `CHST-Spine`: every ORG/FK/MCH layer between limb
and torso is one hop. None of these layers has an option to turn it off. The IK stretch (Limit Distance + driver) has no
option either.

What the lightest usable leg still has: FK chain, IK chain with pole, IK/FK switch, IK stretch, hidden stretch
(tweak) controls, ORG layer. What it lost: bendy segments and their 35 shaping drivers, squash/ease, the second tweak
per segment, parent switching, FK hinge, heel/toe/tilt roll pivots. Side effect: with B-Bone density 0 the deform
foot copies the rotation of `STR-Foot`, whose roll differs from the foot's, and sits **3.9 deg off its rest** (leg and
biped); with the file's weights the mesh moves **4.7 mm at rest** (`out/bb0_rest__*.json`). Changing segments renames
the deform bones, so every option row above needs new weights on an existing character.

### 1.3 Rebuild through `pose.cloudrig_generate` (`scripts/rebuild_probe.py`, `out/rb__*.json`)

Same IK motion as the tester's config (and the FK variant where noted), switches set to the same non-default values
as the tester (pole follow 1, hinge 1, stretch 0.5, parents 1), keyed or only set. Every run also had: two empties
parented to bones (`FK-Toes.L`, last `DEF-Knee`), an empty with a Child Of on `IK-Foot.L`, hand-edited weights
(`DEF-Foot.L` halved), an unassigned action with and one without fake user. Errors: deform bones, frames 1/11/21,
max; mesh at frame 21. "wrap" = our wrapper around the same operator.

| case (leg unless noted) | engine alone | with wrapper | what the engine loses |
|---|---|---|---|
| no change, switches keyed | **0.0 mm** | 0.0 | nothing; action and slot kept, in saved file |
| no change, switches only set, IK | 28.7 mm / 3.5 deg (biped 50.1 / 35.0) | **0.0** | 3 (biped 18) switch values |
| no change, switches only set, FK | **841 mm** (biped **801**) | **0.0** | IK/FK switch back to IK |
| proportion (+10 % thigh), keyed | 45.7 mm (geometry), mesh 39 mm | 45.7 | nothing animation-wise; weights not re-bound |
| proportion, switches only set | 58.5 mm | 45.7 (= keyed) | switch values |
| renamed metarig bone, IK keys | 0.0 bones, mesh **180 mm**, 16 verts unweighted, child +418 mm | **0.0** | weights, bone parent |
| renamed metarig bone, FK keys | **365 mm**, 3 F-curves unresolved, mesh 534 mm | **0.0** (3 F-curves, 2 groups, 1 child remapped) | keys, weights, bone parent |
| added metarig bone (new FK component) | 0.0 | 0.0 | nothing |
| option: Stretch Segments 2 -> 1 | mesh **210 mm**, 73 verts unweighted | 210 (not restored) | deform names change |
| option: Foot Roll off | toe **177 deg**, mesh 96 mm | 96 (not restored) | toe control re-oriented |
| option: parent switching off | 0.0 keyed / 28.7 set | 0.0 | switch values |
| NLA: base strip + additive strip, no active action | **203 mm** (biped 250), **0 actions in saved file** | **0.0**, both actions saved | all NLA tracks |
| second action slot assigned | 0.0, slot kept | 0.0 | nothing |
| user constraint + driver + property, rotation mode, B-Bone edit | **106 mm** (biped 100) | **0.0** | all five edits |
| weights edited by hand (no rename) | unchanged | unchanged | nothing |
| unassigned action without fake user | dropped at save | dropped | (Blender behaviour, every engine) |

Press time with `-t 1` on a busy machine: leg 98-114 ms, biped 218-253 ms.

What CloudRig itself keeps (code, `generation/cloud_generator.py`, `replace_old_with_new_rig`): the active action and
its slot, object name, parent, transform, collections, every user of the old object (`user_remap`: mesh modifiers,
bone-parented children, Child Of targets), object-level custom properties, custom-shape settings
(`preserve_shapes_properties`), bone collections flagged "preserve on regenerate". It builds a new armature from a copy
of the metarig, so everything on the old armature's pose bones and bones is rebuilt from defaults. A post-generation
script hook exists (`custom_script`, a text block run after generation), which is a place a fix could live, but it is a
script in the file.

### 1.4 Drivers labelled `no_response` by the harness (`scripts/nr_check.py`, `out/nr_check__*.json`, add-on not registered)

| family | per file | check | result |
|---|---|---|---|
| Counter-twist `to_min_y_rot = -var` on `STR-<limb>_1` | leg 1, biped 4, hand 1, dog 4 | FK mode, first FK control turned 0.4 rad about Y | -0.4 on all |
| same | | IK mode, pole moved 0.1 / 0.3 m | -0.12 / -0.34 (leg), -0.19 / -0.52 (arm) |
| Limit Distance `distance` = sum of `SCALE-` bone `.length` | leg 1, biped 4, hand 1, dog 4 | both `SCALE-` bones scaled 1.1 on Y | 0.841 -> 0.971 m (leg), 0.506 -> 0.581 m (arm) |

All respond. The harness can not move them because the first reads the ORG bone, which constraints overwrite, and
the second reads a read-only property. Verdict for all four files: every driver works without scripts.

## 2. Findings by importance

### F1 (decides option 3/4) Rebuild keeps only the active action

Evidence in 1.3. In short: CloudRig re-assigns the one action and slot that was active and remaps object users. It
does not carry NLA, pose-bone custom property values (the IK/FK, pole, hinge, stretch and parent switches all live
on the `Properties` pose bone), or any change the animator made on the generated rig. The NLA case is the most
dangerous: an animator who stashed or pushed down actions loses them silently at the next save. The FK case shows
the size of the unkeyed-switch problem: the reset sends an FK pose back to IK.

CloudRig has its own answer for the switches, the "Keyframe CloudRig Settings" operator in `cloudrig.py`, but it only
exists while that script runs or the add-on is installed, and an animator has to use it before every regenerate.

### F2 (option 4) Our wrapper restores most of it; three cases need more than a wrapper

`scripts/bfa_wrap.py`: `install()` gives each metarig bone a persistent id (a custom property) and stores a manifest of
what the generator made; `capture()` before the press records everything that differs (custom property values,
constraints and drivers not in the manifest, removed constraints, rotation modes, B-Bone values, NLA tracks with strip
settings and slots, bone-parented children, metarig renames); `restore()` after the press re-applies them and renames
F-curve paths, F-curve groups, vertex groups and child `parent_bone` through a name map built from the renamed metarig
bones. Results in 1.3: 0.0 mm in every case it covers, leg and biped, IK and FK. Its first version failed to re-create a
driver on a non-array property (caught by the test, fixed).

Limits: (a) the manifest must exist from the first generation, otherwise user edits cannot be told apart from generated
parts; (b) a renamed bone is mapped by name stem, which works because CloudRig names generated bones after the metarig
bone; (c) option changes that change the deform-bone structure (`DEF-Thigh_1/_2` -> `DEF-Thigh`) need weights merged or
re-computed; (d) option changes that re-orient a control need key conversion (evaluate old pose, solve new channels),
which is the puppet-mode "fit controls to a pose" problem; (e) a proportion change needs re-binding, as with any engine.

### F3 (option 3/4) CloudRig can not be configured down to four hops

Section 1.2. Options remove 38 of 53 leg drivers and 2 of 7 hops, but the limb architecture keeps 5 hops on a leg and 8
on a biped (Blender's serial steps 10 and 12, from 18 and 20). The hops left are not optional parts: ORG layer copying
FK and IK layers, stretch controls between deform and ORG bones, the IK stretch limit, the counter-twist. Getting to 4
would mean changing CloudRig's component code, i.e. maintaining a fork of GPL-3 Python.

The report's list of "hops a light recipe could drop" is right as a description of the chain, but "without hops 1-4
the chain would be 3 hops" assumes our own recipe. Inside CloudRig hop 1 (deform -> stretch control), the stretch ->
ORG link (now through the counter-twist driver) and hop 4 (IK/FK Copy Transforms) can not be dropped, and the IK stretch
limit becomes the new last hop once the foot roll is gone.

### F4 (moderate) Option changes on an existing character are not safe

Two of three option changes I tried break an animated, skinned character without any warning: renamed deform bones
(weights lost) and a toe control turned 177 deg (keys silently reinterpreted). The B-Bone density 0 setting also leaves
the foot 3.9 deg off rest with this metarig (mesh 4.7 mm at rest). For option 4 this means: pick the component options
once, before skinning; treat later option changes like a re-rig.

### F5 (moderate) The generation warnings

Leg (15): 12 "Unused Bone Collection" (the Cloud_Human metarig's collections for spine, arms, hair, fingers), 1 "Bad Bone
Colors" (cosmetic), 1 "Missing Parent": the leg's parent-switch slot "Torso" points to `TORSO-Spine`, which a leg-only
rig does not have, so that parent option is dropped; 1 "Python Auto-Run Disabled": "The rig's drivers and UI require
Python execution to be allowed". **The driver half of that message is false here**: 0 drivers use Python expressions,
and the pose is identical with scripts off and the add-on off (F6). Biped (8): 4 unused collections, bad colors, the Python
message, and 2 "IK mismatched with FK" on the arms. Cause, from code and the setup script: the arm check covers three
bones including the hand (`required_chain_length = 3`; the leg checks only thigh and knee), and the test file's
`untwist()` in `cloud_setup.py` changes the hand roll after "Flatten IK Chain", so the hand roll no longer points at the
pole. Effect: CloudRig's IK/FK snapping on the arms may be inexact (not measured). Hand (14): same kinds plus one missing
parent. Dog (4): unused collections, colors, Python.

### F6 (confirmed) Works without scripts and without the add-on

`scripts/onoff.py`: same file, same keyed pose (IK and FK configs), evaluated with the add-on unregistered, registered,
and unregistered again in one process: 0.0 mm, 0.0 deg (leg, biped). Scripts in the file never ran. What a file loses
on a machine without the add-on (code read, `generation/cloudrig.py` and the add-on): with scripts blocked, the sidebar
panels, Snap & Bake, Switch Parents & Preserve Transforms, IK/FK Snap & Bake, Keyframe CloudRig Settings, Reset Armature,
the bone-collection tools, the hotkeys panel and Generate. The switches stay usable as plain custom properties on the
hidden `Properties` bone. `cloudrig.py` (3418 lines, GPL-3.0-or-later header) imports only Blender's own modules, so
allowing it to run restores the panel and snapping without the add-on. Rigs are not bundled with Bforartists (no
`cloudrig` in `scripts/` or `release/` of the checkout).

### F7 (minor) Display bones off rest: explained

`scripts/dsp_probe.py`: `DSP-IK-Spine` and `DSP-IK-Chest` (biped 0.16-0.54 mm, dog 0.79-1.62 mm) have a Copy
Transforms of the bendy `DEF-Spine` / `DEF-Chest` with "Follow B-Bone" on, sampled at the tail end. The deform bones
themselves sit 0.0025 mm from rest. The DSP bones are only the custom-shape transform of the `IK-Spine` / `IK-Chest`
controls: the control widget is drawn up to 1.6 mm off; no deformation effect. Deform bones on all four files: at most
0.005 mm from rest; mesh at rest 0.037 mm (biped), 0.009 mm (dog) (`out/rest__*.json`).

### F8 (minor) Configs

`scripts/axes_probe.py`: every config control moves deform bones; none of the keyed channels is locked (only the
poles' rotation is locked, and only their location is keyed). World directions: `IK-Foot` is world aligned (Z up),
`POLE-Leg` X is world -X (sideways), FK X axes pitch the limbs. `TORSO-Spine` Z = world -Y: the torso moves 0.05 m
**forward**; `IK-Hand` X = world (0, -0.17, -0.99): the hand target moves 0.15 m **mostly down**; `POLE-Arm` X =
world up. The CloudRig configs copy Rigify's channel choices; the ARP and Mixamo configs key other axes (hand Y/Z
0.1 m), so "same motion across engines" holds for CloudRig vs Rigify at best, not across all five. The small pole
effect (2.3-2.6 mm) comes from the almost straight rest limbs, which the Rigify rig of the same subject shares
(`out/bend__*.json`: knee 5.5 deg, elbow 6.3 deg in both). It means the pole hardly loads the IK in the timing pass;
the foot target lift (230 mm of deform motion) does bend the knee.

### F9 Licence

Confirmed from the add-on: `blender_manifest.toml` `SPDX:GPL-3.0-or-later`, `LICENSE` = GPL v3 text, 106 of 111
Python files carry `GPL-3.0-or-later` (1 file `GPL-2.0-or-later`, 4 without a header). The tester's reading is right,
with one precision: Bforartists is already distributed as a whole under GPL-3.0-or-later. `release/license/license.md`
in the checkout says Blender "itself is released under GNU-GPL 3.0 or later", while most source files are
GPL-2.0-or-later; 286 Python files under `scripts/` (Bforartists' own `bfa_3Dsequencer` add-on included) are already
GPL-3.0-or-later. So taking CloudRig code into Bforartists adds no new licence condition; copyright notices must be kept.
Every generated rig file carries the GPL-3 `cloudrig.py` text block; a rig we ship as an asset can drop it, since the
rig evaluates without it (F6). Reading of the licence texts, not legal advice.

### F10 What the report relies on in the test file

Confirmed from `texts/cloud_setup.py`: "Flatten IK Chain" on every limb and the hand/foot roll `untwist()` loop.
Rotation modes: the keyed controls are `XYZ` Euler in the file and again after a regenerate (CloudRig's default);
`cloud_setup.py` sets `XYZ` only on bones it poses for renders, which is the same mode. Not
confirmed: "CloudRig flattens the IK chain, so a pole moves the limb very little" (see F8).

## 3. What this engine would cost us under each option

**Option 3, CloudRig as the engine.** We get a maintained generator (about 50 000 lines of Python, 27 component
modules, GPL-3, maintained with Blender Studio), rigs that evaluate identically without the add-on and without
scripts, and an action-keeping regenerate. We do not get: the four-hop goal (5 per leg, 8 per biped at best; 7 and 10 as
the test file builder built them), light rigs (35 bones and 16 drivers per leg at best; 53 and 53 as built), a regenerate that
keeps NLA, unkeyed switches or user edits, safe option changes on a skinned character, or snapping without a script in
the file. It is an extension the user installs; Bforartists does not ship it.

**Option 4, our placement and handling on top of CloudRig.** What we would own: fitting the metarig to the mesh
(the test file's landmark fit plus the roll fixes it needed), the rig description, snapping and parent switching
natively (the CloudRig versions are Python operators), and the rebuild wrapper. The spike wrapper shows the rebuild part
is small for the common cases (about 330 lines covered switches, NLA, user edits and metarig renames to 0.0 mm). It can
not fix the engine's depth: a CloudRig-based rig stays at 5 hops per leg unless we change CloudRig's components, which
turns option 4 into maintaining a fork. Option changes after skinning remain a re-rig.

**Against our own light recipes (option 1).** The own leg measured 3 hops in the harness review but lacks behaviour
(knee off the pole when the foot turns, toes through the floor; harness review F3). CloudRig's lightest leg keeps that
behaviour class (separate IK chain, ORG layer, IK/FK blend) at 5 hops, so the honest comparison is "own leg repaired"
vs "CloudRig lightest leg", and the repaired own leg has not been measured yet.

## 4. Files

All under `<work>/engines/cloudrig/review/`:

- `REVIEW.md` (this file), `run.sh` (runs one script on a split file with the private user resources)
- `scripts/`: `rv_common.py` (own depth, size, driver and helper code), `inspect_meta.py` (components, depth, size,
  warnings), `light_variants.py` (lightest leg and biped), `rebuild_probe.py` (rebuild cases), `bfa_wrap.py` (wrapper
  spike), `nr_check.py`, `rest_probe.py`, `dsp_probe.py`, `toe_probe.py`, `bb0_rest.py`, `onoff.py`,
  `switch_anim_probe.py` (keyed switch reaches the drivers on frame change: yes), `axes_probe.py`, `bend_probe.py`
- `out/`: `inspect__*.json`, `light__*.json`, `harness_light_*.json`, `rb__<leg|biped>__<case>__<wrap>__<keyed|static>[__v1].json`
  (v1 = FK variant), `nr_check__*.json`, `rest__*.json`, `dsp__*.json`, `toe_probe.json`, `bb0_rest__*.json`,
  `onoff__*.json`, `switch_anim__*.json`, `axes__*.json`, `bend__*.json`
- `userres/` (private copy of CloudRig 2.2.34), `tmp/` (logs; the saved light-rig .blend copies were deleted after the
  harness cross-check)
