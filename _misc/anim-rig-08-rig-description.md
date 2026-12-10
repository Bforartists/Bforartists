# The Rig Description: Format, Version and Owner

Draft 5, 2026-12-06. Five of the six open questions were answered by the maintainer on 6 December 2026 (section 7). Merging this note is the sign-off. Until then everything not listed in section 7 is a **proposal**, and every "recommend" below means "we propose". Built on headless tests in the Bforartists build (5.3, Blender 5.4 alpha), section 8.

Task: #7167 "Rig Description - Decide format, version and owner". Companion documents: `anim-rig-01-vision-and-consolidation.md` (sections 4.2, 4.2.1), `anim-rig-02-rigging-addon.md` (3.6), `anim-rig-03-animation-addon.md`, `anim-rig-06-campaign-2027.md`.

## At a glance

> 📋 **One small, versioned description inside the armature data. Plain custom properties. Bones can be renamed freely. Owned by the maintainers.**

| Question | Proposed answer |
|---|---|
| 🗃️ Where is it stored? | Custom properties in one datablock, the armature data: on the armature, on bone collections (parts) and on its bones. No JSON blob, no text datablock |
| 🏷️ Names | Every name starts with `bfa_rig_` |
| 📐 Spaces | Blender units. An optional pivot is an offset from the control's head, in its rest bone space |
| 🔗 References | **By stored id**, a random integer per bone and part. Bones can be renamed freely. Names are never stored as references |
| 🔢 Version | Integer `bfa_rig_version`, from 1. Older: read. Newer: refuse. Any write upgrades the whole description, after asking |
| 🧾 Who wrote an entry | Per entry: `kit`, `measured`, `guess` or `hand` |
| 🎯 Scope | One general mechanism for any rig: guess, then measure, then hand corrections. To be built and tested against plain skeletons and base Rigify, Auto-Rig Pro and CloudRig rigs. Heavy or hand-built rigs: best effort |
| 🔒 Linked rigs | Read only. The description is not written there |
| 👤 Owner | The Bforartists maintainers, one manual page, one shared module |

## 1. 🧭 Why decide this now

The rigging addon and the animation addon must not depend on each other's code. They share the
description of the rig. Posing on the mesh, pins, clip compatibility and Rebuild all read it. It
ends up in user files, so it has to be right before features are built on it.

### 1.1 🧪 What the spike showed

The spike #7175 (FINDINGS.md, draft PR #7239) wrote solved poses to the controls of seven rigs.
What the description has to hold, beyond bone names:

| The spike found | The description holds |
|---|---|
| Spine joint counts differ (2, 3, 4). The control that places a joint can be a tweak (Rain: `STR-Spine5` places the neck, `FK-Neck` does not). Controls take rotation, location or both | Parts with a list of joints. Per joint: the control, and what it takes |
| A control may pivot away from the deform joint. The cartoon rig `ribs` turns its deform bone about an axis about 66 mm from its head. (The 167 mm gap from `hips` to the deform hips needs no field: rest data gives it) | An optional pivot |
| The whole body control is not always the hips (MrBHead: `hips` has locked location, the spine is a sibling under `bodyRoot`) | A named body control |
| IK/FK: polarity differs (FK is 0 on three rigs, 1 on another), the switch is a custom property or a bone transform, several rigs default to IK. One control bends two bones (MrBHead). Follow settings decide a parent's frame (Rigify neck and head) | Switch fields, couplings, follow fields |
| Guessed descriptions scored 22 of 22 on a plain skeleton. Final guess scores were 5 to 21, after rules were added while looking at the same rigs. Without those rules: UE4 22, sky 17, MrBHead 3, cartoon 4, Rain 0, game character rig 3. "0 to 5 on production rigs" is the reviewer's estimate, not a score. A rig update costs 0.1 ms on a plain skeleton, 2 to 3 ms on Rigify and sky, 12 to 17 ms on Rain and the game character rig | Who wrote each entry, and enough to predict without re-evaluating the rig |

## 2. ✅ The decisions

### 2.1 🗃️ Storage

**Recommend:** custom properties, all in the armature data, so one datablock carries the description.

| Level | Where | Why there |
|---|---|---|
| Rig | The armature data (`arm`) | One place for the version |
| Part | A bone collection (`arm.collections_all`) | Visible grouping. Holds only the part fields |
| Bone | A `Bone` (`arm.bones`) | Pose bones belong to the object, so their fields are lost when only the data is appended or a second object uses the data, and the pose sidebar would list them. Tested: `Bone` fields survive all of that, and the Whole Character keying set does not key them |

Editable by hand (Bone tab in Object and Edit Mode; in Pose Mode only through the Rig panel) and
kept by vanilla Blender. Rejected: one JSON string (one typo breaks everything); a text datablock
(a "script in the file", lost on append); fields on pose bones (see the table).

### 2.2 🏷️ Naming

**Recommend:** every property starts with `bfa_rig_`, with the trailing underscore. No `bfa_rig`
exists in the repository today. The rigging add-on's private build data (recipe, markers, sockets)
uses `bfa_rigging_` and is never part of the description. Rigify uses `rigify_*`: no clash. A
collection is a part because it carries `bfa_rig_kind`, not because of its name.

### 2.3 📐 Types, units and spaces

**Recommend:** Blender units, object scale not applied. Stored types are `str`, `int`, `float`
and `float[3]`. The UI can turn an int into a float, and the pose tools are native C++, so **readers
accept int or float** wherever a number is expected, ids included (tested: a float id still resolves).

An optional **pivot** is an offset from the control's head, in the control's rest bone space. It is
needed only when the deform joint does not turn about the control's head. Absolute armature space
is rejected: it goes stale when a bone is moved in Edit Mode.

### 2.4 🔗 References: stored ids

Accepted by the maintainer (Q3, section 7), on the condition that ids cost nothing noticeable in
performance. His reason: **a user must not be able to break the rig without knowing.** A rename
changes no id, so nothing silently stops working. The rules below are **recommended, not yet
tested** beyond section 8.

- **Ids.** Every bone the description refers to, and every part collection, carries `bfa_rig_id`:
  a random integer from 1 to 2147483647, never a counter, so two described armatures joined with
  Ctrl+J do not collide. Every reference field stores an id, never a name (`bfa_rig_deform`,
  `bfa_rig_part`, switch bone, follow bone, pin, body, mirror partner, `copies`). The Rig panel and
  the reader resolve ids to current names.
- **Cost, measured** (Python, median of 200 runs, worst case: id fields on every bone). At 2200 bones
  (1501 references): build the lookup 0.45 ms, resolve every reference 0.94 ms, validate 1.18 ms,
  against 1.64 ms for the same description by name. These run once per rig and again after an edit
  that rebuilds the bones (leaving Edit Mode, undo, Join, Separate, append). A rename needs no
  re-resolve, and nothing about ids runs per drag step. Storage, compressed .blend: 330 KB against 274 KB by name
  and 173 KB with no description. Other costs: fields on deform bones, and numbers instead of names in the Bone tab.
- **Collisions.** Duplicate and Symmetrize copy every field, so two bones can share an id. Before
  any tool uses the description, the shared module settles each collision in this order:
  1. a name that is the other name plus a `.001` style suffix is the copy (Duplicate);
  2. of two mirror names, the copy is the one whose side differs from the side of the part that uses
     the id (Symmetrize);
  3. otherwise the bone whose name equals `bfa_rig_id_name` keeps the id;
  4. otherwise the tool asks.

  The copy gets a fresh id and its copied fields are flagged. No tool resolves ids while a
  collision is unsettled: tested, an unsettled Symmetrize makes a lookup silently pick the wrong bones.
- **`bfa_rig_id_name`** is the bone's name when its id was last confirmed. It is a tie-breaker, never
  a reference, and is refreshed only when the description is written anyway, never on a plain read.
- **Symmetrize, flip.** Changed: id, id_name and part (to a mirrored part, created if missing with a
  fresh id, side R, `mirror` on both parts, its pin and switch bone pointing at the mirrored
  bones); deform, copies and follow bone (to the mirrored bones; centre bones keep theirs); switch
  path and follow path when they name a side; pivot, whose **x is negated** (tested: 0.000 mm
  error, any other sign 40 to 117 mm). Unchanged: joint, index, takes, mode, role, copy channel, mode
  and factor. The copies' provenance becomes `hand`.
- **Join and Separate.** Join (Ctrl+J) keeps only the target's armature fields. Separate (P) copies
  the armature and part fields to both armatures.
- **Repair ids** handles unsettled collisions, drops parts with no controls, and flags references to
  bones that are no longer there. A dangling id is a validator error, never a crash.
- **In memory only.** A description that cannot be written (a measurement on a linked rig) refers to
  bones by name for the session.

Rejected: references by name with a repair step. It breaks on every rename, and renaming is expected.

### 2.5 🔢 Version

**Recommend:** integer `bfa_rig_version` on the armature data, from 1.

| Case | What happens |
|---|---|
| Missing | No description. Tools guess and measure in memory, and say so |
| Older | Read through an upgrade in memory. The file is untouched |
| Newer | Refuse: "This rig was described by a newer Bforartists (version N). Update to use it." No guessing, no writing |
| Any write (panel correction, accepted measurement, Rebuild) | First upgrades the **whole** description, after asking |

The version rises only for a change an older reader would misread. Adding an optional field needs
no bump, and readers ignore fields they do not know.

### 2.6 🧾 Provenance

**Recommend:** the armature, every part and every control carries `bfa_rig_prov`: `kit`,
`measured`, `guess` or `hand`. Trust order: `hand`, `kit`, `measured`, `guess`.

- `kit`: written by the rigging addon on build. `measured`: found by measuring the rig.
  `guess`: from names and hierarchy, with an optional `bfa_rig_conf` (0 to 1), shown in a warning colour.
- A tool never overwrites a higher entry with a lower one. A correction turns the entry into `hand`.
- Rebuild rewrites `kit` entries. If it would rename or remove a bone that a `hand` entry points at, it asks.
- `measured` disagreeing with `kit` is a validator warning. Neither is changed.

### 2.7 👤 Owner

**Recommend:** the maintainers own the format, one manual page (field tables, version history) and
**one shared module** (reader, upgrade, collision settling, validator) shipped with Bforartists,
used by both add-ons and the native C++ tools. A change needs a tracked issue, a version decision
and the manual page updated in the same pull request. Add-ons do not invent private fields under `bfa_rig_`.

### 2.8 🔒 Linked and overridden rigs

Tested (with name-based storage): linked data is readable, but Python writes to it appear to
succeed and are lost. A library override of the object only (the default) leaves the armature data
linked, so edits to bone and collection fields are lost on reload. With the armature data
overridden too, edits persist only for fields marked overridable. New keys never persist.

**Recommend:**

1. The kit marks every description field, and every rig switch, overridable when it writes them.
2. Before writing, a tool checks for linked or overridden data. There the description is **read
   only**, and the tool says: "Correct this in the rig's library file."
3. A measurement on such a rig lives only for the session (section 2.4).
4. So "the artist corrects once and it is saved on the rig" holds for rigs in the user's own
   file, not for linked characters.

### 2.9 📤 Export and import

Tested: FBX writes the **armature data's** custom properties whatever its settings, so the three
armature-level fields are in every default FBX. With Custom Properties on it writes 61 fields on
example 1. glTF writes none, because it exports pose bone properties, not bone ones. A default FBX
round trip gives a rig that claims version 1 with no parts and no controls. **Recommend:** accept
the leak, and never trust the description of an imported rig ("partly valid", section 5).

### 2.10 🎯 Scope: existing rigs

Decided by the maintainer (Q6). The tools work on **any** rig through one general mechanism,
because other generators exist. Compatibility is not baked down to per-add-on adapters.

- An existing rig gets its description from a **guess** (names and hierarchy), refined by
  **measuring** the rig: nudge each control, record which deform joints move and about which
  pivot, and find couplings and switches. Then hand corrections.
- **Measuring is planned for version 1 and is untested.** "Any rig" rests on it. Ratios are not
  stored or measured (Q1): a control that is not 1:1 is a validator warning.
- Version 1 is built and tested against plain skeletons and base generated rigs (Rigify,
  Auto-Rig Pro, CloudRig), light to mid weight, using test files from the maintainer. Heavy or
  hand-built production rigs are best effort, with no promise. Our own kit rigs only have to work
  with how the kit builds them.
- Regenerating a Rigify rig deletes the description, so it is measured or guessed again after each generate.

## 3. 📦 The content model

"Read by": **Solver** (posing and pins), **Picker** (picking and highlight), **Clips**
(compatibility), **Rebuild**, **Panel** (Rig panel and validator). "Written by": **Kit** (rigging
addon), **Measure** (the guessing and measuring tools), **Artist** (hand edit or correction),
**Remove** (the Remove description operator). Fields called "id" are an `int`.

### 3.1 🦴 Armature level (`arm`)

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_version` | int | yes | Kit, Measure, any write | all | Format version |
| `bfa_rig_prov` | str | yes | Kit, Measure, Artist | Panel, Rebuild | Who wrote the armature entry |
| `bfa_rig_body` | id | yes | Kit, Measure, Artist | Solver | The control that translates the whole body. Not the placement root that carries IK feet, and not always the hips |
| `bfa_rig_source` | str | no | Kit, Measure | Panel, Rebuild | `kit`, or the family it was measured on (`rigify`, `autorigpro`, `cloudrig`, `other`) |

### 3.2 🧩 Part level (bone collection)

A part is a collection with `bfa_rig_kind`. It holds only the fields below. Its bones are the
controls that name it. Rigify's three collections per arm (IK, FK, Tweak) stay as they are.

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_id` | id | yes | Kit, Measure, Artist | all | The part's id |
| `bfa_rig_id_name` | str | yes | Kit, Measure, Artist | Panel | Name when the id was last confirmed. Tie-breaker only |
| `bfa_rig_kind` | str | yes | Kit, Measure, Artist | all | `arm`, `leg`, `spine`, `tail`, `piston`... |
| `bfa_rig_side` | str | no | Kit, Measure | Solver, Panel | `L`, `R`, `C` |
| `bfa_rig_mirror` | id | no | Kit, Measure, Artist | Solver, Clips | The mirror part |
| `bfa_rig_pin` | id | no | Kit, Measure, Artist | Solver, Picker | Natural pin: the control planted by default |
| `bfa_rig_switch_bone` | id | no | Kit, Measure | Solver, Panel | Bone that holds the IK/FK switch. Several parts may name the same bone |
| `bfa_rig_switch_path` | str | if switch | Kit, Measure | Solver, Panel | Path relative to the switch bone: `["ik_fk"]` or `location[2]`. Resolved with `path_resolve` (tested on both) |
| `bfa_rig_switch_fk` | float | if switch | Kit, Measure | Solver | Value that means FK. Polarity differs between rigs |
| `bfa_rig_switch_reset` | float | no | Kit, Measure | Solver, Panel | The reset value: the state to assume when nothing says otherwise (several rigs reset to IK) |
| `bfa_rig_made` | int | no | any tool that creates the collection | Remove | `1` when a tool created the collection, so it can be removed cleanly |
| `bfa_rig_prov` | str | yes | Kit, Measure, Artist | Panel, Rebuild | Who wrote the part entry |

A switch whose path is a custom property needs the rig tagged for update after a write. A path on a transform does not.

### 3.3 🎛️ Bone level (`Bone` in `arm.bones`)

Three kinds of bone. A **referenced bone** (the body control, a switch bone, a follow bone that is
not in a part, every deform bone) has only the two id rows. A **control** has all rows.

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_id` | id | yes | Kit, Measure, Artist | all | The bone's id |
| `bfa_rig_id_name` | str | yes | Kit, Measure, Artist | Panel | Name when the id was last confirmed. Tie-breaker only |
| `bfa_rig_part` | id | yes (control) | Kit, Measure, Artist | all | The part collection this control belongs to |
| `bfa_rig_joint` | str | yes (control) | Kit, Measure, Artist | Solver, Picker, Clips | The joint it places. Vocabulary in section 3.4 |
| `bfa_rig_deform` | id | yes (control) | Kit, Measure, Artist | Solver, Picker, Clips | The deform bone at that joint |
| `bfa_rig_index` | int | yes (control) | Kit, Measure | Solver | Order within the part, root to tip. Ties are allowed (an FK and an IK control for one joint) |
| `bfa_rig_takes` | str | yes (control) | Kit, Measure, Artist | Solver | `rot`, `loc`, `both` or `none` (a bone that only follows) |
| `bfa_rig_mode` | str | no | Kit, Measure | Solver | `fk`, `ik` or `any` (default `any`) |
| `bfa_rig_role` | str | no | Kit, Measure | Solver | `joint` (default), `tweak`, `pole`. A `tweak` is written last, with what the joint still lacks after an update (Rain: `STR-Spine5`) |
| `bfa_rig_pivot` | float[3] | no | Kit, Measure | Solver | Optional. The rest pivot, offset from the head, section 2.3. Default `(0, 0, 0)` |
| `bfa_rig_copies` | id | no | Kit, Measure | Solver | Coupling: this bone follows that bone |
| `bfa_rig_copy_channel` | str | if copies | Kit, Measure | Solver | `rot` or `all`, in local space |
| `bfa_rig_copy_mode` | str | if copies | Kit, Measure | Solver | `add` (on top of its own motion) or `replace` |
| `bfa_rig_copy_factor` | float | no | Kit, Measure | Solver | 1.0 is 100% (default 1.0) |
| `bfa_rig_follow_bone` | id | no | Kit, Measure | Solver | Bone that holds the follow property. In Rigify it is not the bone it affects |
| `bfa_rig_follow_path` | str | if follow | Kit, Measure | Solver | Path on that bone, as for the switch: `["neck_follow"]` (neck and head follow) |
| `bfa_rig_prov` | str | yes (control) | Kit, Measure, Artist | Panel, Rebuild | `kit`, `measured`, `guess` or `hand` |
| `bfa_rig_conf` | float | no | Measure | Panel | Confidence 0 to 1, for `guess` and `measured` |

One `copies` per bone is enough for version 1 (MrBHead: upper spine and upper neck copy the lower
ones at 100% and the head at 50%). **Locks are not copied.** Locked location, locked axes and limits
are read from the pose bones, where Blender enforces them, so there is one truth. A hinge axis is read from the locks.

### 3.4 🏷️ Joint vocabulary

Clip compatibility has nothing to match unless joint names agree. **Recommend** one vocabulary per
part kind. Machines and odd creatures may use free names.

| Part kind | Joints |
|---|---|
| `spine` | `hips`, `spine1` to `spineN` from the hips, `neck`, `head` (N differs per rig) |
| `arm` | `shoulder`, `elbow`, `wrist` |
| `leg` | `thigh`, `knee`, `ankle`, `toe` |
| `tail`, `tentacle` | `joint1` to `jointN` from the base |
| `piston` and other machines | free names, for example `base`, `tip` |

### 3.5 🚧 Outside version 1

- **Mesh area** (Q2): highlighting is by weight. **Rotation ratios** (Q1): a warning, not stored.
- **Pose-dependent pivots**: only the rest pivot is stored (section 7).
- **Bend direction, joint limits**: read from the pose bones and constraints. **The parent switch**: not described.

## 4. 🧪 Worked examples

Ids are random in the file. The ones below are only an example. References are shown as `id (name)`
for reading. Each bone's `bfa_rig_id_name` is its own name.

### 4.1 💪 Example 1: a biped arm with an IK/FK switch

Left arm of a light biped: FK on three bones, an IK hand and a pole, one switch on the IK hand. FK
is 0, the rig resets to IK. No right arm, so no mirror field.

**`arm`:** `bfa_rig_version = 1`, `bfa_rig_prov = "kit"`, `bfa_rig_body = 904218` (`torso`).

**Collection `Arm.L`:** `bfa_rig_id = 1830627`, `bfa_rig_id_name = "Arm.L"`, `bfa_rig_kind = "arm"`,
`bfa_rig_side = "L"`, `bfa_rig_pin = 733910` (`IK-hand.L`), `bfa_rig_switch_bone = 733910`,
`bfa_rig_switch_path = '["ik_fk"]'`, `bfa_rig_switch_fk = 0.0`, `bfa_rig_switch_reset = 1.0` (IK),
`bfa_rig_prov = "kit"`.

**Bones.** Every control has `bfa_rig_part = 1830627`, `bfa_rig_prov = "kit"` and no pivot.

| Bone | id | joint | deform | index | takes | mode | role |
|---|---|---|---|---|---|---|---|
| `torso` | 904218 | | | | | | referenced bone: id fields only |
| `FK-upper_arm.L` | 1472033 | `shoulder` | 318654 | 0 | `rot` | `fk` | `joint` |
| `FK-forearm.L` | 62881 | `elbow` | 1550296 | 1 | `rot` | `fk` | `joint` |
| `FK-hand.L` | 1205477 | `wrist` | 87143 | 2 | `rot` | `fk` | `joint` |
| `IK-hand.L` | 733910 | `wrist` | 87143 | 2 | `both` | `ik` | `joint` |
| `IK-pole.L` | 1991802 | `elbow` | 1550296 | 1 | `loc` | `ik` | `pole` |
| `DEF-upper_arm.L` | 318654 | | | | | | referenced bone |
| `DEF-forearm.L` | 1550296 | | | | | | referenced bone |
| `DEF-hand.L` | 87143 | | | | | | referenced bone |

The elbow hinge is not stored: its locked axes show it. In IK mode (`ik_fk` is 1.0) the solver writes
location and rotation to `IK-hand.L` and a location to `IK-pole.L`, then tags the rig for update,
because the switch is a custom property. In FK mode it writes rotations to the FK bones. Renaming
`IK-hand.L` changes nothing in the description.

### 4.2 🔧 Example 2: a piston

A cylinder and a rod, aimed at each other, no switch. Each end has one mount control that takes
location only. The deform bones aim at the other mount through ordinary constraints, so there is no
coupling: Blender already does the aiming. Each joint has its own deform bone.

**`arm`:** `bfa_rig_version = 1`, `bfa_rig_prov = "kit"`, `bfa_rig_body = 640921` (`PIS-mount-a`).

**Collection `Piston.01`:** `bfa_rig_id = 2045113`, `bfa_rig_id_name = "Piston.01"`,
`bfa_rig_kind = "piston"`, `bfa_rig_side = "C"`, `bfa_rig_pin = 640921`, `bfa_rig_prov = "kit"`. No
switch fields: a part without a switch does not carry them.

| Bone | id | part | joint | deform | index | takes | prov |
|---|---|---|---|---|---|---|---|
| `PIS-mount-a` | 640921 | 2045113 | `base` | 215769 | 0 | `loc` | `kit` |
| `PIS-mount-b` | 1388254 | 2045113 | `tip` | 1799340 | 1 | `loc` | `kit` |
| `DEF-cylinder` | 215769 | | | | | | referenced bone |
| `DEF-rod` | 1799340 | | | | | | referenced bone |

Pulling the tip writes a location to `PIS-mount-b`, and both deform bones turn to face each other.
Not a biped, and no pivot, switch or coupling needed.

## 5. 🧩 Rules for tools

1. **Partly valid.** A good armature entry with no parts or no controls is partly valid. The FBX
   round trip makes it real. A tool uses the valid parts, guesses the rest in memory, and **never
   writes without asking**. A description on an imported rig is not trusted until it checks out.
2. **Rebuild** looks for `kit` entries on the parts, not only the armature entry. It needs the
   add-on's private `bfa_rigging_` build data as well as the description. It cannot rebuild a rig without both.
3. **Remove description.** One operator deletes every `bfa_rig_` key and every collection marked `bfa_rig_made`.
4. **Duplicate, Symmetrize, Join, Separate** follow section 2.4. X-mirror extrude creates bones with no fields.
5. **The validator.** Errors: a reference to an id that does not exist; an unsettled id collision.
   Warnings: two controls with the same part, joint, mode and role; a control whose side differs from
   the side of its part or deform bone; a control that does not move its joint 1:1 ("likely a stacked
   constraint"); `measured` disagreeing with `kit`.
6. **Rigify** keeps follow settings on other bones (`neck_follow`, `head_follow` on the head control
   or torso master, `FK_limb_follow` on `upper_arm_parent`) and splits one arm over three collections.

## 6. 📜 The reader script

Reads the description from the active armature, resolves ids to current names and prints parts,
controls and switches. Only `bpy` and the names of section 3. It does not sort by index, and prints
neither the body control nor the switch values. A missing id prints `?`. The shared module
validates first (collisions, dangling ids); this demo reader assumes a valid description.

```python
import bpy
arm = bpy.context.object.data
if arm.get("bfa_rig_version") != 1:
    print("No readable rig description, version:", arm.get("bfa_rig_version"))
else:
    bones = {b["bfa_rig_id"]: b.name for b in arm.bones if "bfa_rig_id" in b}
    for col in (c for c in arm.collections_all if "bfa_rig_kind" in c):
        print(col["bfa_rig_kind"], col.get("bfa_rig_side"), col.name, "switch:", bones.get(col.get("bfa_rig_switch_bone")), col.get("bfa_rig_switch_path"))
        for b in (b for b in arm.bones if b.get("bfa_rig_part") == col["bfa_rig_id"]):
            print("  ", b.name, b["bfa_rig_joint"], "->", bones.get(b["bfa_rig_deform"], "?"), b["bfa_rig_takes"], tuple(b.get("bfa_rig_pivot", (0, 0, 0))))
```

Output on example 1 (the 10 line version, run):

```
arm L Arm.L switch: IK-hand.L ["ik_fk"]
   FK-upper_arm.L shoulder -> DEF-upper_arm.L rot (0, 0, 0)
   FK-forearm.L elbow -> DEF-forearm.L rot (0, 0, 0)
   FK-hand.L wrist -> DEF-hand.L rot (0, 0, 0)
   IK-hand.L wrist -> DEF-hand.L both (0, 0, 0)
   IK-pole.L elbow -> DEF-forearm.L loc (0, 0, 0)
```

Example 2 prints `piston C Piston.01 switch: None None`, then
`PIS-mount-a base -> DEF-cylinder loc (0, 0, 0)` and `PIS-mount-b tip -> DEF-rod loc (0, 0, 0)`. With a
referenced deform bone deleted, the affected lines print `?` (tested).

## 7. ❓ Answered questions, and the one still open

Answered by the maintainer on 6 December 2026. These are decisions. Everything else stays a proposal.

| Question | Answer | Changed in |
|---|---|---|
| Q1. Rotation ratios (cartoon rig `hips` turned the deform hips 1.4 times) | Most likely a fault on that rig: a weighted Copy Transforms stacked on the parent's transform, which multiplies. No ratio field. Movement is expected to be 1:1. A control that is not 1:1 is a validator warning | 3.5, 5 |
| Q2. Mesh area | Leave it out. Highlighting is by weight, the vertex group of the deform bone under the cursor. No `bfa_rig_area` | 3.5 |
| Q3. Names or ids | Stored ids, because a user must not be able to break the rig without knowing: bones can be renamed freely. Accepted provided they cost nothing noticeable in performance (measured, section 2.4) | 2.4, 3, 4, 6 |
| Q4. Several armatures in one character | One description per armature, no link between descriptions in version 1. Such links are traditionally built by hand, and our rigs should be mostly one armature for one animation line | 3.5 |
| Q6. Existing rigs | One general mechanism for any rig: guess, then measure, then hand corrections. No per-add-on adapters. Version 1 is built and tested against plain skeletons and base Rigify, Auto-Rig Pro and CloudRig rigs. Heavy or hand-built rigs are best effort | 2.6, 2.10 |

**Still open (Q5): pose-dependent pivots.** A stored pivot is one fixed point, taken at the rest
pose. On joints that slide as they bend (a stretchy or bendy spine, a shoulder that travels as the
arm lifts, IK stretch) the real pivot moves with the pose, so one stored value is only right near rest.

*Proposed answer for version 1:* store only the rest pivot, written by the kit or by measuring at
rest, and no pose-dependent data. A joint that slides is corrected by the writer at run time: it
moves the control by what the joint still lacks after the rig updates, as the spike's review did.
The description does not carry that correction.

**Follow-up from #7170 (10 December 2026):** the Low, Mid and High show-levels of a rig are child
collections of each part collection. The format has no field for them yet. One is added with the
feature that needs it, as #7167 decided for all later changes.

**Possible later saving:** `bfa_rig_id_name` is half of the id overhead and only the third
tie-breaker, so it could become optional.

## 8. 🔍 What was tested, and not checked

**Tested** (headless, Bforartists build; scripts in `review\`):

| Test | Result |
|---|---|
| Save and reopen, reader | Both id-based examples reopen identically, ids stay integers, and the reader's output matches section 6 |
| Bone fields: append the object, append only the data, a second object on the same data, link | All survive or are readable. Append of a described armature into a file with another one: no problem, ids are per armature |
| Library override | Name-based storage only, section 2.8 |
| Whole Character keying set | Keys only the rig's own switch, none of the bone fields |
| Rename (bones, also in Edit Mode, and a part collection) | All references still resolve and the reader prints the new names |
| Duplicate of a control | Two bones share the id. Until repaired, the reader lists both as controls of the joint |
| Symmetrize of the arm | All 8 bone ids collide, deform bones included. Before repair the reader resolves silently to the wrong bones (`.L` controls print `.R` deform bones). A pivot x must be negated |
| Delete a referenced bone, Separate (P) | The 11 line reader crashed on the dangling id (KeyError). The 10 line reader prints `?` |
| Join (Ctrl+J) of two described armatures | Only the target's armature fields survive. Both part collections carry id 1, and bone ids 2 to 5 collide, with both names matching `bfa_rig_id_name` in every pair, so a name tie-breaker alone can only ask. Random ids avoid it (by design, not tested) |
| Separate | Both armatures keep the armature fields and the part collection. References to bones left behind dangle |
| Float id in the UI | Still resolves in Python |
| Collision order (script) | A naming-first rule resolved Duplicate, all 8 Symmetrize collisions and "rename the original, then duplicate". It had to ask only for "duplicate, then rename the original" |
| Edit Mode, UI, export | Enter and leave keep every field. Bone fields show in the Bone tab in Object and Edit Mode, not in Pose Mode (from code). Export: section 2.9 |
| Cost of ids (Python, median of 200 runs, worst case: id fields on every bone) | 700 bones (616 references): lookup 0.13 ms, resolve 0.30 ms, validate 0.39 ms, by name 0.44 ms. 2200 bones (1501 references): 0.45, 0.94, 1.18 ms, by name 1.64 ms. Resolving by id was faster than by name, far below one rig update (2.5 ms Rigify, 12 to 17 ms heavy rigs). Storage at 2200 bones, .blend compressed: 173 KB none, 274 KB by name, 330 KB by id (uncompressed 3754 / 5052 / 6132 KB). Open time 31 / 36 / 37 ms |

**Not tested:** vanilla Blender; the UI by eye; Rigify regeneration (from reading code); Repair ids;
link and override with ids (not rerun, same kind of property as before); measuring a rig, on which
"any rig" rests; the Join and Separate rules and the `.001` and mirror-side collision rules as written in section 2.4.

**Not decided** (needs the maintainer): every decision in section 2 beyond what section 7 records,
the `bfa_rig_` names of section 3, who writes the manual page, and which issue label marks format
changes. Next step after sign-off: test files from each generator, then try guess and measure on them.
