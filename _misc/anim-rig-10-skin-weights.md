# Skin Weights: Less Painting, Smarter out of the Box

Draft 1, 17 December 2026. Status: proposal, nothing built yet. Task: #7356, under the Tier 0 parent #7166.

Companion documents:

- `anim-rig-02-rigging-addon.md`: skinning in the rig builder (3.7), which this document works out.
- `anim-rig-07-addon-survey.md`: what existing weight tools offer (sections 8 and 18).
- `anim-rig-08-rig-description.md`: how a rig says which bone belongs to which part.
- The measured comparison of #7180, in `_misc/spikes/7180-addon-comparison/FINDINGS.md`.

## 🌍 At a glance

Every rigging tool ends in skin weights, and weights are the tedious part. Today's automatic weights
know the skin and the bones, but not the body between them. This document proposes our own method:
**fill the body with small cubes, let heat spread from each bone through them, and let the bones say
where the heat must stop.** What is still wrong afterwards is corrected by dragging a ring or drawing
a cut, not by repainting. The result is ordinary vertex groups.

![Heat through the body, not only along its skin](https://raw.githubusercontent.com/Bforartists/Bforartists/anim-rig-2027-pictures/p0_weights.png)

| | What the artist gets |
|---|---|
| 👕 | **Every point has weights.** Clothes, eyes, loose pieces and open meshes too |
| ✋ | **Parts that only touch stay apart.** Fingers, legs, an arm against the body |
| ⭕ | **One ring per joint.** Wider bends softer, narrower bends sharper |
| 🔒 | **Hand painting is safe.** A protected area is never overwritten |
| 📄 | **A plain file.** Vertex groups only, the same in Blender |

## 🎨 For artists

### Why weights are tedious today

Think of each bone as a heater. Today, each point of the skin looks for the nearest bone in a straight
line. If something is in the way, it finds none.

- 👁️ **Hidden things stay cold.** The arm blocks the view from the sleeve to the bone. Eyes sit behind the skin of the head.
- 💥 **One bad piece spoils the rest.** A single small loose piece can leave the whole character without weights.
- 🤷 **No idea of anatomy.** Nothing says that two touching fingers are two fingers.

### What changes

![From bones to weights, in five steps](https://raw.githubusercontent.com/Bforartists/Bforartists/anim-rig-2027-pictures/p0_weights_steps.png)

The heat no longer travels along the skin. It travels through the inside, as if the character were
solid. Sleeve, arm and button become one body, so all of them get warm. The cubes exist only during
the calculation. They are a cage that builds itself, and the artist never sees or edits it.

A solid body has one weakness: fingers that touch become one lump. That is where the bones help.

![The bones say where the heat must stop](https://raw.githubusercontent.com/Bforartists/Bforartists/anim-rig-2027-pictures/p0_weights_walls.png)

### Correcting by hand

![Correct it by dragging, not by repainting](https://raw.githubusercontent.com/Bforartists/Bforartists/anim-rig-2027-pictures/p0_weights_control.png)

| Tool | Gesture | What happens |
|---|---|---|
| ⭕ **Joint ring** | Drag the ring at a joint | The bend gets softer or sharper |
| ✂️ **Cut** | Draw a line over the mesh | The two sides never share weights there |
| 🔒 **Protect** | Mark an area | A new calculation leaves it alone |

These are settings of the calculation, not a second set of paint tools. Fine work stays in the native
Weight Paint mode, as `anim-rig-02` section 3.7 decided.

## ⭕ Bone envelopes: use them, do not change them

Bones already carry envelopes: a radius at the head, a radius at the tail and a distance. Few artists
use them, because weights made directly from envelopes are poor. In #7288 they tore the mesh more than
automatic weights did. The **data** is useful all the same. It is native, it is saved in every file, it can be
seen in the viewport and scaled with the tools that exist.

**Proposal: the joint ring is the envelope radius.** The solver reads it as the zone in which a joint
blends from one bone to the next.

| Option | What changes | How invasive | Verdict |
|---|---|---|---|
| **A. Read envelopes as a guide** | The new method takes the radius at each joint as the width of the bend | **Low.** No new file data. The envelope code is not touched | ✅ Proposed |
| **B. Replace what "With Envelope Weights" does** | The existing entry gives other results than in Blender | **Medium.** Upstream code changes and surprises people who know the entry | ❌ No |
| **C. Change how envelopes deform while animating** | The Armature modifier itself calculates differently | **High.** The same file would move differently in Blender | ❌ Never. It breaks the promise that files are compatible |

**So we stay additive.** The new method is a third choice beside automatic and envelope weights.

Why A is safe: the Armature modifier made by the parent operators deforms by vertex groups and ignores
envelopes. Changing a radius does not move such a mesh. The exception is a modifier with Bone Envelopes
switched on, so the tool checks for one and, if it finds it, does not write radii.

Points to respect:

- Every bone has default radii from the moment it is made, and they mean nothing. So the first run
  **measures** the body at each joint and writes a sensible radius. An option in the redo panel uses
  the radii as they are, for artists who have set them.
- On connected bones the tail radius of one and the head radius of the next are kept equal by the
  editor, so one ring per joint matches the data. On bones that are not connected there are two radii.
  The prototype has to decide which one counts.
- A radius is round and a chest is not. The ring sets how wide the joint blends. It does not describe the shape
  of the body, which comes from the cubes.
- The envelope distance is left alone in the first version.

## 🧾 Our own code, under the GPL

Decided by the maintainer on 17 December 2026: no new licences in the repository.

- The solver is written by us from this document and general mathematics, with the same GPL header as the code around it.
- **No code from other weight tools**, also where a licence would allow it. Whoever writes the solver does not read their source for this work.
- **No new library.** Only what is already in the source tree: the linear solver, the ray and nearest point search, and the threading. Blender's own code is GPL and may be reused.
- **No learned model and no training data.**
- Where an idea comes from is written down in the pull request.
- #7180 built and ran one free tool as a comparison. Its measurements are a yardstick here. Its code is not a source.
- The weights come from a heat balance. Measuring the shortest route through the cubes is not part of the design and must not be added as a shortcut.

## 🔧 Technical design

### 1. The method

1. **Collect.** All selected meshes in world space, deform bones only, everything brought to a unit size.
2. **Fill.** A grid of cubes over the body. Cubes that touch the surface count as solid, so thin and
   open meshes work too. Closed shells are filled inside and overlapping shells join into one body. Loose pieces
   within a small distance are bridged to their neighbour.
3. **Measure.** Rays from points along each bone give the thickness, stored as spheres.
4. **Walls.** The link between two cubes is cut where parts only touch.
5. **Heat.** Each bone in turn is held at 1 and all other bones at 0. The heat in the other cubes settles
   to the average of the cubes it is linked to. Near a joint the bones are not held, over the width of the ring. That
   free stretch is the blend.
6. **Read back.** Each vertex reads the cubes around it, then small influences are removed, the number
   of bones is limited and the sum is set to 1. A vertex no cube reached takes the value of the nearest one that has heat.

**Why this form.** Held at 1 and 0, the results for all bones add up to 1 in every cube that is linked
to a bone, and stay between 0 and 1. Cubes without a link to any bone are found before solving, so an isolated piece cannot make the whole solve fail.

**First check, in 2D only.** A small calculation made for the pictures above: a hand with four touching
fingers, with the walls placed by hand. The weight of the middle finger leaking into the ring finger was 13.7 % on average
without walls and 0.4 % with them. All sums were 1 within 0.000002. This shows that the idea is sound
in the simplest case. It says nothing yet about 3D, speed or finding walls.

### 2. Finding walls: the open problem

This is the riskiest part, because a wall in the wrong place makes a hard crease. Three signals, to be tried alone and together:

| Signal | Finds | Misses |
|---|---|---|
| **Two skins facing each other** between two bones, found by rays | Touching fingers, legs, an arm on the body | Parts fused into one skin |
| **Rig distance.** The bones are close in space but far apart along the rig | Arm against the body, left and right leg | Where exactly the wall starts |
| **Spheres.** The body narrows between two rows of spheres | Webbing between fingers | Flat parts such as palms and fins |

A wall always ends before the place where the parts grow together. The drawn cut is the fallback.

### 3. Repair of today's automatic weights

Independent of the new method, and useful by itself. From #7180, all in `meshlaplacian.cc`:

1. Bring mesh and bones to a unit size, because a fixed tolerance drops small triangles.
2. Solve each connected piece alone. Today the first bone that fails ends the loop.
3. Fill points without heat from the nearest weighted surface.

This changes results only where the old method fails or drops small triangles. That has to be proven on clean meshes before it ships. It
could also be offered to Blender.

### 4. Where it lives

| Part | Place | Upstream code touched |
|---|---|---|
| Solver | New files in `source/blender/editors/armature/` | None, one line in the build list |
| Choice of method | `ED_armature.hh`, `armature_skinning.cc` | A few marked lines |
| Parent menu entry | `object_relations.cc`, `space_view3d.py` | One entry each |
| Weight Paint entry | `paint_vertex_weight_ops.cc`, Weights menu, Tool Shelf | One entry each |
| Ring, cut, protect | New gizmo and tool files | Registration only |

No change to the saved structures of the file. Where a cut and a protected area are kept between two runs is open. A named vertex
group for protected areas would be native and paintable.

Other tools that gain from it: Armature from Mesh (#7301), the Rigging Kit (#7201), and Puppet Pose (#7200),
which uses the weights to know which part is under the mouse.

### 5. Known limits to expect

- **Detail smaller than a cube is lost.** Fingers, lips and eyelids need small cubes, and memory grows fast with them. Smaller cubes only where needed may be necessary.
- **Faces.** Lips and eyelids touch in the rest pose. Treat faces as out of scope for the first version.
- **Good weights do not cure the collapse** of a strongly twisted joint. That belongs to the deformation, not the weights.
- **Flat rigs** such as cutouts are one cube thick. To be tested, not assumed.

## 🗺️ Steps and measurements

| Step | What | Ends with |
|---|---|---|
| 1 | 📏 **Test bench**: characters of #7173, the test shapes of #7301, a dressed body, loose pieces, an open mesh, fixed poses | One table and posed pictures for today's method |
| 2 | 🩹 **Repair** of today's automatic weights | Clean meshes unchanged, failing ones weighted. Own pull request |
| 3 | 🔥 **Heat through cubes**, prototype | Same table |
| 4 | 🧠 **Spheres and walls** | Same table, hands and legs in close-up |
| 5 | ⭕ **Ring, cut, protect** | Tried by hand in a real window |
| 6 | 🏁 **Decision** | Go to native C++, or stop |

Numbers to beat, all from earlier rounds:

| Measured | Today's automatic weights | Target, or best seen so far |
|---|---|---|
| Points without weights, Mixamo character at its own size (#7180) | 18,705 of 18,705 | None |
| Average pose error, same character scaled up (#7180) | 0.66 % of its height | 0.14 % with gaps filled, 0.06 % with the tool compared |
| Limb follows its bone, test shapes (#7301) | 0.94 | At least the same |
| Worst stretched edge, middle value (#7301) | 2.1 times | At least the same |
| Time on 198,000 vertices (#7178) | about 21 s | 0.24 s when solved on a simplified copy, with differences up to 15.9 mm |

The #7301 numbers also warn us: weights from the distance to the bone alone, close to the plain sphere
idea, were worse than today's method (0.85 and 7.2 times). So the spheres guide the heat and do not replace it.

**Go** when every point has weights on every character, clean meshes are no worse, difficult ones are
clearly better, and the time on the heavy character is acceptable. **Stop** when walls cannot be found
reliably. The repair of step 2 and the joint ring stay useful in that case.

## ❓ Open questions for the maintainer

1. **Name in the menu.** "With Smart Weights", "With Volume Weights", or another?
2. **Joint ring writes the envelope radius.** Agreed as proposed in option A?
3. **The repair of step 2**: ship it in `master` as its own fix as soon as it is proven, and offer it to Blender?
4. **Clothes**: treated as one body with the skin, as here, or copied from the skin below as an option?
