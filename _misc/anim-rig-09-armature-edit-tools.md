# Armature Edit Mode Tools: Small Rigging Helpers

Draft 1, 10 December 2026. Status: ideas, not decided, not placed in a tier. Some tools act in Pose Mode. Task: #7170, under the Tier 0 parent #7166.

Companion documents:

- `anim-rig-01-vision-and-consolidation.md`: principles, the four levels, "speed is handling".
- `anim-rig-02-rigging-addon.md`: requirements (1.2), Edit Mode helpers (3.8), interface (7).
- `anim-rig-06-campaign-2027.md`: Tier 5 and the bookmarked ideas.
- `anim-rig-08-rig-description.md`: the `bfa_rig_*` description and bone collections as parts.

## At a glance

> 🔧 **Ten minutes of rigging, done in one click.**
> A family of small tools inside the native Armature and Pose menus and the Tool Shelf.

| | Group | Tools | Cost range |
|---|---|---|---|
| 🦴 | **Chains and shapes** | Draw Bone Chain, Bounding Bone, Quick Bendy Bone, Curve to Bones, Shapes Assignment | Low to medium |
| 🧲 | **Attaching things** | Bone for Selected Objects, Quick Prop Attachment, Objects to Bones | Low to medium |
| 🏃 | **Motion helpers** | Foot Placement on Path, Quick Jiggle, Quick Bone Cloth, physics from Geometry Nodes as an open question | Medium to high |
| 🧹 | **Clean-up** | Remove Rig, Reset Stretch | Low |
| 🎬 | **Playback** | Proxy Rig Maker (related, lives in `anim-rig-02-rigging-addon.md`) | Low priority |

**The rule:** each tool does one setup, leaves ordinary bones, constraints and keys, and nothing else
in the file. The result renders the same in vanilla Blender.

## 1. 🎯 Goal and rules

### 1.1 Why a family of small tools

Riggers repeat the same setups by hand, again and again. Turn a tail into a bendy chain. Parent ten
objects to one bone. Put a prop in a hand and take it out again. Each takes about ten minutes in
native Blender, and each is easy to get slightly wrong.

The Bounding Bone helper of `anim-rig-02-rigging-addon.md` turned out to be one niche tool of this
family. The maintainer's examples, on 10 December 2026: a quick Bendy Bone setup, curves to bones,
physics on bones from geometry, quick jiggle, quick bone cloth, one bone that moves all selected
objects, quick prop attachment, and foot placement on a path. Added the same day: small clean-up
operators that help while adjusting a rig, such as Remove Rig and Reset Stretch. They can be simple,
and they may ship as part of the rigging addon as well as here.

These tools are **setup**, in the sense of `anim-rig-01` section 3.3. They build native data and step away.

### 1.2 Rules for every tool

| Rule | What it means |
|---|---|
| **Native data only** | Bones, constraints, bone collections, keys. No helper objects, no modifier of ours, no script the file needs. Proxy Rig Maker is the one exception and is planned in `anim-rig-02-rigging-addon.md` |
| **Light rig rule** | Mostly bones and constraints, few or no drivers, no more than four levels of dependency deep (`anim-rig-02` section 1.2) |
| **Works on any armature** | Also Rigify and CloudRig rigs. When the rig description exists, the tool reads it and places the result in the right part and detail level. When it does not, the tool still works on the selected bones |
| **One operator, one icon** | An entry in the Armature menu (Edit Mode) or the Pose menu (Pose Mode), and in the Tool Shelf where it fits. No icon on sub-menu folders, icons on the operators inside |
| **Redo panel** | Options live in the redo panel, not in a dialog before the click. The first result is already sensible |
| **One undo step** | One click, one step back |
| **Translatable** | Labels and tooltips in `locale/po` in the same pull request |
| **Detail levels** | New controls go into the Low, Mid or High child collection of the part, so the rig shows or hides them with the other levels |

### 1.3 C++ ready

These tools are built in. The home of each is a C++ operator in `source/blender/editors/armature/`
or the pose editor. A Python prototype in `bfa_rigging` is temporary and is replaced by the C++ operator.

- **No add-on-only data.** Nothing is stored that only the add-on can read.
- **Operator properties map to RNA.** Each option is a plain int, float, enum or bool with a clear name.
- **Prototype first where it is faster.** A temporary Python operator in `bfa_rigging` is allowed, with
  the same name, properties and menu place the C++ operator will have, and it is removed once ported.
- **Pure geometry first.** The part that computes bone positions is kept separate from the part that
  writes bones, so it ports as one function.

## 2. 💡 The ideas

Cost: **low** is a day or two of work and no new data, **medium** needs a design pass and testing on
several rigs, **high** needs research or a solver. These are rough guesses, not measurements.

"What exists in Blender today" is written conservatively. Anything not confirmed is marked *to check*.

### 2.1 🦴 Chains and shapes

| Tool | What the artist does | What appears | What exists in Blender today | What the tool adds | Cost |
|---|---|---|---|---|---|
| **Bounding Bone** (chain master) | Selects the bones of a tail or chain, presses the button | One parent bone spanning the chain from first head to last tail. The chain is parented to it. It is the master control | Bones can be added and parented by hand. Armature Edit Mode has no single step for a spanning parent *(to check)* | One click, a bone sized to the chain, correct roll, placed in the matching collection. Niche, for tails and chains | Low |
| **Quick Bendy Bone** | Selects a chain, presses the button | One or a few bendy bones, with handles and a sensible segment count for the length | B-Bone segments and handle settings exist per bone. Armature > Fill Between Joints and Subdivide exist | Chain in, bendy bones out, with handle type, segments and ease set in one pass. Optional handle controls in the High level | Medium |
| **Draw Bone Chain** | Picks the tool in the Tool Shelf, draws a stroke in the viewport. While the stroke is live, the mouse wheel or an on-screen gizmo adds or removes bones along it. If a bone is active, the new chain is parented to it | A chain of bones along the stroke, growing or shrinking in bone count as the wheel turns, then placed on release. With a mesh under the stroke, the chain can sit at the centre of the mesh | Click-extrude (Ctrl+click) adds one bone at a time. Extrude and Subdivide exist. There is no draw tool for bones *(to check for community add-ons)* | Tails, tentacles, spines and odd limbs drawn in one gesture. Bone count changed while drawing, not afterwards. Parent chosen by what is active when drawing starts. Same stroke code as "draw it" in `anim-rig-02` section 3.4 and the centre of thickness in 3.5, so the gesture feels the same with and without the kit | Medium |
| **Curve to Bones** | Selects a curve, presses the button | A chain of bones along the curve, with a chosen bone count. Optionally a Spline IK setup | Spline IK and Follow Path constraints exist. A curve-to-armature conversion in the menus is *to check* | Bones placed evenly along the curve, with Spline IK set up when asked. Links to "draw a stroke on the model" in `anim-rig-02` section 3.4 | Medium |
| **Shapes Assignment** | See `anim-rig-02-rigging-addon.md`, section 3.8 | | | Already planned there. Not repeated here | |

Bounding Bone moves out of the rigging add-on plan into this document as one entry.

Draw Bone Chain is a Tool Shelf tool with a modal stroke, not a one-click operator, so it is the one
entry here that needs a gizmo. It is the Edit Mode mirror of the rigging kit's "draw it" gesture: the kit
turns a stroke into a part, this tool turns it into plain bones.

### 2.2 🧲 Attaching things

| Tool | What the artist does | What appears | What exists in Blender today | What the tool adds | Cost |
|---|---|---|---|---|---|
| **Bone for Selected Objects** | Selects several objects, presses the button | One bone, with all selected objects parented to it, keeping their positions. Moving the bone moves them all | Set Parent To (Ctrl+P) > Bone parents objects to an existing bone, with the armature in Pose Mode and the bone active. Making the bone is a separate step | One click for both: the bone, placed at the centre or active object, and the parenting. Good for quick animation of groups | Low |
| **Quick Prop Attachment** | Selects a prop and a hand or socket bone, presses the button | The prop follows the bone through a Child Of constraint with keyed influence. Optionally a second target for swapping hands | Child Of exists and sets its inverse when added. Switching parents mid-shot without a jump still needs Set Inverse and keys by hand | Constraint, inverse and influence key set in one step, plus a swap that does not jump | Medium |
| **Objects to Bones** | See `anim-rig-02-rigging-addon.md`, section 3.8 | | | Already planned there. Not repeated here | |

### 2.3 🏃 Motion helpers

| Tool | What the artist does | What appears | What exists in Blender today | What the tool adds | Cost |
|---|---|---|---|---|---|
| **Foot Placement on Path** | Selects a path or the ground and a foot control, sets stride length and contact time | Keyed foot targets along the path, one per step, with contact and lift timing | Follow Path and Shrinkwrap constraints exist. No tool places steps along a path *(to check)* | Footsteps as ordinary keys on the foot control. Editable in the Graph Editor. Pairs with pins in the Tier 1 posing work | High |
| **Quick Jiggle** | Selects tail, ear or hair bones, presses the button | Follow-through motion on the chain, set up on a simple spring, baked to keys | Community add-ons such as Wiggle 2 exist, not bundled. Rigify has spline and tail rigs. A native spring on bones is *to check* | A short setup that ends in plain keys, so vanilla Blender renders the same. Stable on scrubbing | High |
| **Quick Bone Cloth** | Selects a strip of bones (cape, skirt, scarf), presses the button | A cloth simulation on a stand-in, driving the bones, baked to keys | Native cloth exists on meshes. Driving bones from cloth is done by hand | The stand-in, the pinning and the bake in one pass. Nothing of the simulation stays in the file | High |
| **Physics from Geometry Nodes** | Open question | | Whether Geometry Nodes can read and write bones well enough today is *not checked* | Possible base for jiggle and cloth. Only worth it if the result bakes to plain keys | |

Quick Jiggle and Quick Bone Cloth relate to the bookmark "Quick secondary motion" in
`anim-rig-06-campaign-2027.md`, and to the simulated chain parts in Tier 5. Tier 5 currently says native
cloth, baked. The result must be the same on every playback and not drift after scrubbing. Baking
is what guarantees it, under "speed is handling" in `anim-rig-01` section 3.3.

### 2.4 🧹 Clean-up

Small operators that help while a rig is being adjusted and rebuilt. Each undoes a setup in one step.

| Tool | What the artist does | What appears | What exists in Blender today | What the tool adds | Cost |
|---|---|---|---|---|---|
| **Remove Rig** | Selects the armature, or a mesh bound to it, presses the button | The armature is gone, and the meshes are clean: no Armature modifier pointing to it, no vertex groups of its bones, no parent to it. The mesh stays where it was | Deleting the armature leaves the Armature modifier and every vertex group behind. Vertex Groups > Delete All and removing the modifier are separate steps per mesh | One click for all of it, on every mesh the rig deforms. Redo panel: keep vertex groups used by other modifiers, keep the rig description (`anim-rig-08`, "Remove description" does the opposite half). Handy before fitting a rig again | Low |
| **Reset Stretch** | Selects the armature, presses the button | Every bone is back at its rest length and scale. Stretched limbs and squashed spines snap back | Pose > Clear Transform > Scale works on the selected bones only. A Stretch To constraint has its own Reset Original Length button, one constraint at a time | All bones at once, hidden collections included: clear scale, reset every Stretch To rest length, and the same for IK stretch *(to check which stretch settings need a reset)*. Redo panel: selected only, keep keyed scale | Low |

### 2.5 🎬 Playback

| Tool | Note |
|---|---|
| **Proxy Rig Maker** | Cuts the mesh into rigid "husk" pieces by dominant weight and parents each to its bone, so only the husks are seen while animating. Optionally a low-poly stand-in. For playback only, and it may become unnecessary once the planned playback cache lands. Often the rig itself, not the mesh deform, is the bottleneck, so **measure first**. It stays in `anim-rig-02-rigging-addon.md`, section 3.8 |

## 3. 🖐️ What the artist sees

The tools sit in the native menus, grouped by what they do. Names are suggestions.

```
+---------------------------------------------+
| Armature (Edit Mode)                        |
|   Transform, Mirror, Snap ...               |
|   -----------------------------------       |
|   Chains                                    |
|     [icon] Bounding Bone                    |
|     [icon] Quick Bendy Bone                 |
|     [icon] Curve to Bones                   |
|   Attach                                    |
|     [icon] Bone for Selected Objects        |
|     [icon] Objects to Bones                 |
|     [icon] Shapes Assignment                |
+---------------------------------------------+
| Pose (Pose Mode)                            |
|   Attach                                    |
|     [icon] Quick Prop Attachment            |
|   Motion                                    |
|     [icon] Foot Placement on Path           |
|     [icon] Quick Jiggle                     |
|     [icon] Quick Bone Cloth                 |
|   Clean-up                                  |
|     [icon] Reset Stretch                    |
|     [icon] Remove Rig                       |
+---------------------------------------------+
| Tool Shelf (Edit Mode)   | Redo panel       |
|   [Draw Bone Chain]      |   Bones       6  |
|   [Bounding Bone]        |   [x] Parent to  |
|   [Quick Bendy Bone]     |       active     |
|   [Curve to Bones]       |   [x] Centre in  |
|                          |       mesh       |
+---------------------------------------------+

  Draw Bone Chain while drawing:   o---o---o---o---o---o~~~>   wheel up: more bones,
                                   ^ active bone = parent      wheel down: fewer
```

Checkboxes in the redo panel float left. Panel titles stay plain text.

## 4. ⚖️ Order and cost

| Tool | Value for animators | Cost | First batch | Where it starts |
|---|---|---|---|---|
| Bone for Selected Objects | High: fast animation of groups, props, mechanical parts | Low | Yes | C++ straight away |
| Quick Prop Attachment | High: props change hands often | Medium | Yes | Add-on prototype first, for the constraint and jump logic |
| Quick Bendy Bone | High: tails, tentacles, rubber-hose limbs | Medium | Yes | Add-on prototype first, for segment defaults |
| Bounding Bone | Medium: niche, tails and chains | Low | No | C++ straight away |
| Draw Bone Chain | High: the fastest way to make a tail or tentacle | Medium | No, right after it | C++ as a Tool Shelf tool with a gizmo, sharing the stroke code with the rigging kit |
| Curve to Bones | Medium | Medium | No | Add-on prototype first |
| Quick Jiggle | High, but needs a stable method | High | No | Add-on prototype, after the method is chosen |
| Quick Bone Cloth | Medium | High | No | Add-on prototype |
| Foot Placement on Path | Medium | High | No | Add-on prototype |
| Remove Rig | High while fitting and rebuilding rigs | Low | Yes | C++ straight away, or in the rigging addon next to Build and Rebuild |
| Reset Stretch | Medium: fixes a common mess in one click | Low | Yes | C++ straight away |
| Proxy Rig Maker | Low until measured | Low | No | See `anim-rig-02-rigging-addon.md` |

**Suggested first batch:** Bone for Selected Objects, Quick Prop Attachment and Quick Bendy Bone, plus the
two clean-up operators Remove Rig and Reset Stretch. They are the most used, need no solver, and end in
plain native data. The clean-up pair is also the cheapest to write.

Tools that only create bones and parenting go to C++ straight away. Tools that depend on a method
still being chosen start as a temporary prototype in `bfa_rigging` and move to C++ once the method is settled.

## 5. ❓ Open questions

- Which of these belong in Tier 5, which in an earlier tier, or in a tier of their own? Nothing is placed yet.
- Draw Bone Chain and Curve to Bones: one tool with two inputs, or two tools?
- Draw Bone Chain: does the wheel set the bone count, or the bone length? Both are useful; the gizmo could offer the other.
- Can Geometry Nodes read and write bones well enough to carry jiggle or cloth? Not checked.
- For Quick Jiggle: a native cloth stand-in, a simple spring we write, or the community approach? The result must be baked to keys in every case.
- How does a tool choose the detail level (Low, Mid, High) of the bones it creates? As an option, from the rig description, or always Mid?
- Does Bounding Bone create the master as a Low-level control, or follow the part's own level?
- With mesh2motion skeleton compatibility only, should Foot Placement on Path know the human layout, or work only through the rig description?
- Which tools need the rig description, and which must work without it?
- If the playback cache lands, is Proxy Rig Maker still worth building? Measure first.
- Do the clean-up operators live here, in the rigging addon next to Build and Rebuild, or in both places?
- Remove Rig on a mesh shared by two rigs: remove only this rig's groups, or ask?
