# The Rig Description: Format, Version and Owner

Draft 3, 2026-12-05. Built on headless tests in the Bforartists build (5.3, Blender 5.4 alpha), section 8. Status: **proposal for the maintainer to sign off. Nothing here is decided.** Every "recommend" below means "we propose".

Task: #7167 "Rig Description - Decide format, version and owner". Companion documents:

- `anim-rig-01-vision-and-consolidation.md`: sections 4.2 and 4.2.1 define the contract and self-contained rigs.
- `anim-rig-02-rigging-addon.md`: section 3.6, the rigging addon writes the description.
- `anim-rig-03-animation-addon.md`: pins and full body posing read it.
- `anim-rig-06-campaign-2027.md`: Tier 0 designs it, Tier 1 guesses it, Tier 2 writes it.

## At a glance

> 📋 **One small, versioned description inside the armature data. Plain custom properties. Owned by the maintainers.**

| Question | Proposed answer |
|---|---|
| 🗃️ Where is it stored? | Custom properties in one datablock, the armature data: on the armature, on bone collections (parts) and on its bones (controls). No JSON blob, no text datablock |
| 🏷️ Names | Every name starts with `bfa_rig_` |
| 📐 Spaces | Blender units. An optional pivot is an offset from the control's head, in its rest bone space |
| 🔗 References | By name. Tools check names on read |
| 🔢 Version | Integer `bfa_rig_version`, from 1. Older: read. Newer: refuse. Any write upgrades the whole description, after asking |
| 🧾 Who wrote an entry | Per entry: `kit`, `guess`, `measured` or `hand` |
| 🔒 Linked rigs | Read only. The description is not written there |
| 👤 Owner | The Bforartists maintainers, one manual page, one shared reader module |

## 1. 🧭 Why decide this now

The rigging addon and the animation addon must not depend on each other's code. They share the
description of the rig. Posing on the mesh, pins, clip compatibility and Rebuild all read it. It
ends up in user files, so it has to be right before features are built on it.

### 1.1 🧪 What the spike showed

The spike #7175 (FINDINGS.md, draft PR #7239) wrote solved poses to the controls of seven rigs. What the description has to hold, beyond bone names:

| The spike found | The description holds |
|---|---|
| Spine joint counts differ (2, 3, 4). The control that places a joint can be a tweak (Rain: `STR-Spine5` places the neck, `FK-Neck` does not). Controls take rotation, location or both | Parts with a list of joints. Per joint: the control, and what it takes |
| A control may pivot away from the deform joint. The cartoon rig `ribs` turns its deform bone about an axis about 66 mm from its head. (The 167 mm gap from `hips` to the deform hips needs no field: rest data gives it) | An optional pivot |
| The whole body control is not always the hips (MrBHead: `hips` has locked location, the spine is a sibling under `bodyRoot`) | A named body control |
| IK/FK: polarity differs (FK is 0 on three rigs, 1 on another), the switch is a custom property or a bone transform, several rigs default to IK. One control bends two bones (MrBHead). Follow settings decide a parent's frame (Rigify neck and head) | Switch fields, couplings, follow fields |
| Guessed descriptions scored 22 of 22 on a plain skeleton. Final guess scores were 5 to 21, after rules were added while looking at the same rigs. Without those rules: UE4 22, sky 17, MrBHead 3, cartoon 4, Rain 0, game character rig 3. "0 to 5 on production rigs" is the reviewer's estimate, not a score. A rig update costs 0.1 ms on a plain skeleton, 2 to 3 ms on Rigify and sky, 12 to 17 ms on Rain and the game character rig | Who wrote each entry, and enough to predict without re-evaluating the rig |

Not yet tried: **measuring** a rig by nudging each control and recording which deform joints move
and about which pivot. The format holds measured results (`measured`) whether or not that tool is built.

## 2. ✅ The decisions

### 2.1 🗃️ Storage

**Recommend:** custom properties, all in the armature data, so one datablock carries the description.

| Level | Where | Why there |
|---|---|---|
| Rig | The armature data (`arm`) | One place for the version |
| Part | A bone collection (`arm.collections_all`) | Visible grouping. Holds only the part fields |
| Control | A `Bone` (`arm.bones`) | Pose bones belong to the object, so their fields are lost when only the data is appended or a second object uses the data, and the animator's pose sidebar would list them. Tested: `Bone` fields survive all of that, and the Whole Character keying set does not key them |

Editable by hand (Bone tab in Object and Edit Mode; in Pose Mode only through the Rig panel), kept
by vanilla Blender, copied with the datablock.

Rejected: one JSON string in one property (one typo breaks everything, no single value can be
fixed); a text datablock (closer to a "script in the file", lost on append, not attached to what it
describes); control fields on pose bones (see the table).

### 2.2 🏷️ Naming

**Recommend:** every property starts with `bfa_rig_`, with the trailing underscore. No `bfa_rig`
exists in the repository today. The nearest is the add-on folder `bfa_rigging`. The rigging
add-on's private build data (recipe, markers, sockets) uses the prefix `bfa_rigging_`, and the
description never holds it. Rigify uses `rigify_*`: no clash. A collection is a part because it
carries `bfa_rig_kind`, not because of its name.

### 2.3 📐 Types, units and spaces

**Recommend:** Blender units, object scale not applied. Stored types are `str`, `int`, `float`
and `float[3]`. The UI creates floats, and the pose tools are native C++, so **readers accept int or
float** wherever a number is expected. Writers write the type in section 3.

An optional **pivot** is an offset from the control's head, in the control's rest bone space. It is
needed only when the deform joint does not turn about the control's head. Absolute armature space
is rejected: it goes stale when a bone is moved in Edit Mode.

### 2.4 🔗 References

**Recommend:** by name. Tested: renaming a bone leaves string references (switch bone, pin, deform,
part name) as they were, while a renamed bone or collection keeps its own fields. So:

- Tools check names on read and say which are missing.
- The Rig panel offers "Repair names": closest unclaimed bone, with a question.
- Rejected: stored ids per bone. They survive renames but double the properties. See section 7.

### 2.5 🔢 Version

**Recommend:** integer `bfa_rig_version` on the armature data, from 1.

| Case | What happens |
|---|---|
| Missing | No description. Tools guess in memory and say so |
| Older | Read through an upgrade in memory. The file is untouched |
| Newer | Refuse: "This rig was described by a newer Bforartists (version N). Update to use it." No guessing, no writing |
| Any write (panel correction, accepted guess, Rebuild) | First upgrades the **whole** description, after asking |

The version rises only for a change an older reader would misread. Adding an optional field needs
no bump, and readers ignore fields they do not know.

### 2.6 🧾 Provenance

**Recommend:** the armature, every part and every control carries `bfa_rig_prov`: `kit`, `guess`,
`measured` or `hand`. Trust order: `hand`, `kit`, `measured`, `guess`.

- A tool never overwrites a higher entry with a lower one.
- Rebuild rewrites `kit` entries. If it would rename or remove a bone that a `hand` entry points at, it asks.
- Where `measured` disagrees with `kit`, the validator warns. Neither is changed.
- `guess` entries show with a warning colour and the optional `bfa_rig_conf` (0 to 1). A correction
  turns the entry into `hand`.

### 2.7 👤 Owner

**Recommend:** the maintainers own the format, one manual page (field tables, version history) and
**one shared reader and upgrade module** shipped with Bforartists. Both add-ons and the native C++
tools use that module, so no two readers can disagree. A change needs a tracked issue, a version
decision and the manual page updated in the same pull request. Add-ons do not invent private
fields under `bfa_rig_`.

### 2.8 🔒 Linked and overridden rigs

Tested: linked data is readable, but Python writes to it appear to succeed and are lost. A library
override of the object only (the default) leaves the armature data linked, so edits to bone and
collection fields are lost on reload. With the armature data overridden too, edits persist only for
fields marked overridable. New keys on an override never persist.

**Recommend these rules:**

1. The kit marks every description field, and every rig switch, overridable when it writes them.
2. Before writing, a tool checks for linked or overridden data. There the description is **read
   only**, and the tool says: "Correct this in the rig's library file."
3. A guess on such a rig lives only for the session, in memory.
4. So "the artist corrects once and it is saved on the rig" holds for rigs in the user's own
   file, not for linked characters.

### 2.9 📤 Export and import

Tested: FBX has `use_custom_props` off by default, but it writes the **armature data's** custom
properties regardless, so the three armature-level fields are in every default FBX. With Custom
Properties on, FBX writes all 43 fields (armature and bone level). glTF writes none, because it
exports pose bone properties, not bone ones. A default FBX round trip gives a rig that claims
version 1 and `kit` with 0 parts and 0 controls.

**Recommend:** accept that small leak. A tool must not trust the description of an imported rig:
see "partly valid" in section 5.

## 3. 📦 The content model

"Read by": **Solver** (posing and pins), **Picker** (picking and highlight), **Clips**
(compatibility), **Rebuild**, **Panel** (Rig panel and validator). "Written by": **Kit** (rigging
addon), **Adapter** (guessing from names, hierarchy, weights or a Rigify adapter), **Artist** (hand edit or correction),
**Measure** (a measuring tool, if built), **Remove** (the Remove description operator).

### 3.1 🦴 Armature level (`arm`)

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_version` | int | yes | Kit, Adapter, any write | all | Format version |
| `bfa_rig_prov` | str | yes | Kit, Adapter, Artist | Panel, Rebuild | Who wrote the armature entry |
| `bfa_rig_body` | str | yes | Kit, Adapter, Artist | Solver | The control that translates the whole body. Not the placement root that carries IK feet, and not always the hips |
| `bfa_rig_source` | str | no | Kit, Adapter | Panel, Rebuild | `kit`, `rigify`, `cloudrig`, `other`. Selects an adapter |

### 3.2 🧩 Part level (bone collection)

A part is a collection with `bfa_rig_kind`. It holds only the fields below. Its bones are the
controls that name it. Rigify's three collections per arm (IK, FK, Tweak) stay as they are.

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_kind` | str | yes | Kit, Adapter, Artist | all | `arm`, `leg`, `spine`, `tail`, `piston`... |
| `bfa_rig_side` | str | no | Kit, Adapter | Solver, Panel | `L`, `R`, `C` |
| `bfa_rig_mirror` | str | no | Kit, Adapter, Artist | Solver, Clips | Name of the mirror part's collection |
| `bfa_rig_pin` | str | no | Kit, Adapter, Artist | Solver, Picker | Natural pin: the control planted by default |
| `bfa_rig_switch_bone` | str | no | Kit, Adapter | Solver, Panel | Pose bone that holds the IK/FK switch |
| `bfa_rig_switch_path` | str | if switch | Kit, Adapter | Solver, Panel | Path relative to the switch bone: `["ik_fk"]` or `location[2]`. Resolved with `path_resolve` (tested on both) |
| `bfa_rig_switch_fk` | float | if switch | Kit, Adapter | Solver | Value that means FK. Polarity differs between rigs |
| `bfa_rig_switch_reset` | float | no | Kit, Adapter | Solver, Panel | The reset value, the state to assume when nothing says otherwise (several rigs reset to IK) |
| `bfa_rig_area` | str | no | Kit, Artist | Picker | Optional vertex group of the part's mesh. Weights of the deform bone are usually enough, see section 7 |
| `bfa_rig_made` | int | no | any tool that creates the collection | Remove | `1` when a tool created the collection, so it can be removed cleanly |
| `bfa_rig_prov` | str | yes | Kit, Adapter, Artist | Panel, Rebuild | Who wrote the part entry |

A switch whose path is a custom property needs the rig tagged for update after a write. A path on a transform does not.

### 3.3 🎛️ Control level (`Bone` in `arm.bones`)

| Property | Type | Req. | Written by | Read by | Meaning |
|---|---|---|---|---|---|
| `bfa_rig_part` | str | yes | Kit, Adapter, Artist | all | Name of the part collection this control belongs to |
| `bfa_rig_joint` | str | yes | Kit, Adapter, Artist | Solver, Picker, Clips | The joint it places. Vocabulary in section 3.4 |
| `bfa_rig_deform` | str | yes | Kit, Adapter, Artist | Solver, Picker, Clips | The deform bone at that joint |
| `bfa_rig_index` | int | yes | Kit, Adapter | Solver | Order within the part, root to tip. Ties are allowed (an FK and an IK control for one joint) |
| `bfa_rig_takes` | str | yes | Kit, Adapter, Artist | Solver | `rot`, `loc`, `both` or `none` (a bone that only follows) |
| `bfa_rig_mode` | str | no | Kit, Adapter | Solver | `fk`, `ik` or `any` (default `any`) |
| `bfa_rig_role` | str | no | Kit, Adapter | Solver | `joint` (default), `tweak`, `pole`. A `tweak` is written last, with what the joint still lacks after an update (Rain: `STR-Spine5`) |
| `bfa_rig_pivot` | float[3] | no | Kit, Adapter, Measure | Solver | Optional. Offset from the head, section 2.3. Default `(0, 0, 0)` |
| `bfa_rig_copies` | str | no | Kit, Adapter | Solver | Coupling: this bone follows that bone |
| `bfa_rig_copy_channel` | str | if copies | Kit, Adapter | Solver | `rot` or `all`, in local space |
| `bfa_rig_copy_mode` | str | if copies | Kit, Adapter | Solver | `add` (on top of its own motion) or `replace` |
| `bfa_rig_copy_factor` | float | no | Kit, Adapter | Solver | 1.0 is 100% (default 1.0) |
| `bfa_rig_follow_bone` | str | no | Kit, Adapter | Solver | Bone that holds the follow property. In Rigify it is not the bone it affects |
| `bfa_rig_follow_path` | str | if follow | Kit, Adapter | Solver | Path on that bone, as for the switch: `["neck_follow"]` (neck and head follow) |
| `bfa_rig_prov` | str | yes | Kit, Adapter, Artist, Measure | Panel, Rebuild | `kit`, `guess`, `measured` or `hand` |
| `bfa_rig_conf` | float | no | Adapter, Measure | Panel | Confidence 0 to 1 |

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

- **Bend direction and joint limits.** Read from the pose bones and constraints for now.
- **The parent switch** (a control that changes its parent). Not described.
- **Rotation ratios.** See section 7.
- **More than one description per armature.** One is enough for version 1.

## 4. 🧪 Worked examples

### 4.1 💪 Example 1: a biped arm with an IK/FK switch

Left arm of a light biped, FK on three bones, an IK hand and a pole, one switch on the IK hand.
FK is 0, the rig resets to IK. Names are only an example. The right arm is left out, so there is no mirror field.

**`arm` (armature data)**

| Property | Value |
|---|---|
| `bfa_rig_version` | `1` |
| `bfa_rig_prov` | `"kit"` |
| `bfa_rig_body` | `"torso"` |

**Collection `Arm.L`**

| Property | Value |
|---|---|
| `bfa_rig_kind` | `"arm"` |
| `bfa_rig_side` | `"L"` |
| `bfa_rig_pin` | `"IK-hand.L"` |
| `bfa_rig_switch_bone` | `"IK-hand.L"` |
| `bfa_rig_switch_path` | `'["ik_fk"]'` |
| `bfa_rig_switch_fk` | `0.0` |
| `bfa_rig_switch_reset` | `1.0` (IK) |
| `bfa_rig_prov` | `"kit"` |

**Bones.** Every one has `bfa_rig_part = "Arm.L"`, `bfa_rig_prov = "kit"` and no pivot.

| Bone | joint | deform | index | takes | mode | role |
|---|---|---|---|---|---|---|
| `FK-upper_arm.L` | `shoulder` | `DEF-upper_arm.L` | 0 | `rot` | `fk` | `joint` |
| `FK-forearm.L` | `elbow` | `DEF-forearm.L` | 1 | `rot` | `fk` | `joint` |
| `FK-hand.L` | `wrist` | `DEF-hand.L` | 2 | `rot` | `fk` | `joint` |
| `IK-hand.L` | `wrist` | `DEF-hand.L` | 2 | `both` | `ik` | `joint` |
| `IK-pole.L` | `elbow` | `DEF-forearm.L` | 1 | `loc` | `ik` | `pole` |

The hinge of the elbow is not stored: its locked axes show it. In IK mode (`ik_fk` is 1.0) the solver
writes location and rotation to `IK-hand.L` and a location to `IK-pole.L`, then tags the rig for
update, because the switch is a custom property. In FK mode it writes rotations to the FK bones.

### 4.2 🔧 Example 2: a piston

A cylinder and a rod, aimed at each other, with no switch. Each end has one mount control that
takes location only. The deform bones aim at the other mount through ordinary constraints, so
there is no coupling: the aiming is not described, because Blender already does it. Each joint has its own deform bone.

**`arm`**: `bfa_rig_version = 1`, `bfa_rig_prov = "kit"`, `bfa_rig_body = "PIS-mount-a"`.

**Collection `Piston.01`**: `bfa_rig_kind = "piston"`, `bfa_rig_side = "C"`,
`bfa_rig_pin = "PIS-mount-a"`, `bfa_rig_prov = "kit"`. No switch fields: a part
without a switch does not carry them.

| Bone | part | joint | deform | index | takes | prov |
|---|---|---|---|---|---|---|
| `PIS-mount-a` | `Piston.01` | `base` | `DEF-cylinder` | 0 | `loc` | `kit` |
| `PIS-mount-b` | `Piston.01` | `tip` | `DEF-rod` | 1 | `loc` | `kit` |

Pulling the tip writes a location to `PIS-mount-b`, and both deform bones turn to face each other.
This is not a biped, and needs no pivot, switch or coupling.

## 5. 🧩 Rules for tools

1. **Partly valid.** A good armature entry with no parts or no controls is partly valid. The FBX
   round trip makes it real. A tool uses the valid parts, guesses the rest in memory, and **never
   writes without asking**. A description on an imported rig is not trusted until it checks out.
2. **Rebuild** looks for `kit` entries on the parts, not only the armature entry. It needs the
   add-on's private `bfa_rigging_` build data as well as the description. It cannot rebuild a rig without both.
3. **Remove description.** One operator deletes every `bfa_rig_` key and every collection marked `bfa_rig_made`.
4. **Duplicate and Symmetrize** copy the bone fields unchanged (tested). Symmetrize does not flip
   `.L` to `.R` in the part and deform references. The validator flags two controls with the same
   part, joint, mode and role, and a control whose side differs from the side of its part or deform
   bone. Repair names offers to flip them. X-mirror extrude creates bones with no fields.
5. **Rigify.** Regeneration deletes every bone and bone collection, so a description on a Rigify
   rig is lost and the adapter guesses again. One arm is split over three collections. Follow
   settings sit on other bones (`neck_follow` and `head_follow` on the head control or torso master,
   `FK_limb_follow` on `upper_arm_parent`). Rigify marks its rig properties overridable.

## 6. 📜 The reader script

Reads the description from the active armature and prints parts, controls and switches. It uses
only `bpy` and the names of section 3. It does not sort by index, and prints neither the body
control nor the switch values.

```python
import bpy
ob = bpy.context.object                         # the active armature object
arm = ob.data
if arm.get("bfa_rig_version") != 1:
    print("No readable rig description, version:", arm.get("bfa_rig_version"))
else:
    for col in (c for c in arm.collections_all if "bfa_rig_kind" in c):
        print(col["bfa_rig_kind"], col.get("bfa_rig_side"), "switch:", col.get("bfa_rig_switch_bone"), col.get("bfa_rig_switch_path"))
        for b in (b for b in arm.bones if b.get("bfa_rig_part") == col.name):
            print("  ", b.name, b["bfa_rig_joint"], "->", b["bfa_rig_deform"], b["bfa_rig_takes"], tuple(b.get("bfa_rig_pivot", (0, 0, 0))))
```

Output on example 1 (run):

```
arm L switch: IK-hand.L ["ik_fk"]
   FK-upper_arm.L shoulder -> DEF-upper_arm.L rot (0, 0, 0)
   FK-forearm.L elbow -> DEF-forearm.L rot (0, 0, 0)
   FK-hand.L wrist -> DEF-hand.L rot (0, 0, 0)
   IK-hand.L wrist -> DEF-hand.L both (0, 0, 0)
   IK-pole.L elbow -> DEF-forearm.L loc (0, 0, 0)
```

Output on example 2 (run):

```
piston C switch: None None
   PIS-mount-a base -> DEF-cylinder loc (0, 0, 0)
   PIS-mount-b tip -> DEF-rod loc (0, 0, 0)
```

## 7. ❓ Open questions

1. **Rotation ratios.** On the cartoon rig, rotating `hips` 10 degrees about X turns the deform hips
   14 degrees (ratio 1.4). No field holds this. Add `bfa_rig_ratio` in version 2, or measure it?
2. **Mesh area.** Highlighting by weight alone may be enough, so `bfa_rig_area` may be left out of version 1.
3. **Names or ids.** Is renaming common enough to justify stored ids?
4. **Several armatures in one character** (a separate face rig). One description each, no link between them.
5. **Partial or pose-dependent measurements.** A single pivot assumes a joint does not slide.
6. **Existing rigs, the honest limit.** Heavy production rigs need per-family adapters (Rigify, CloudRig) or measuring, not a table an artist fills in. Measuring is untried.

## 8. 🔍 What was tested, and not checked

**Tested** (headless, Bforartists build; scripts in `review\`):

| Test | Result |
|---|---|
| Reader | Output on both examples is as shown in section 6 |
| Save and reopen | Both examples identical (biped 3 / 8 / 40 fields at armature / collection / bone level, piston 3 / 4 / 12) |
| Bone fields: append the object, append only the data, a second object on the same data, link | All survive or are readable |
| Library override | Section 2.8 |
| Whole Character keying set | Keys only the rig's own switch, none of the bone fields |
| Edit Mode | Enter and leave keep every field. Rename keeps the bone's fields, references to the old name stay. Deleting a bone leaves the others intact. Duplicate and Symmetrize: section 5 |
| UI, from code | Bone fields show in the Bone tab in Object and Edit Mode, not in Pose Mode, and in the sidebar only in Edit Mode |
| Export | Section 2.9 |

**Not checked:** vanilla Blender itself; the UI by eye; Rigify regeneration (section 5 comes from
reading code). Also untried: measuring a rig, and whether the fields cover all seven spike rigs.

**Not decided** (needs the maintainer): every decision in section 2, the `bfa_rig_` names of section 3,
who writes the manual page, and which issue label marks format changes.

Next step after sign-off: hand-write a description on a Rigify rig to see what the format cannot say.
