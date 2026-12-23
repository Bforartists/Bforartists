# 🧩 Flat rigs study: what the rig kit needs for 2D-style characters

## 📌 In one paragraph

Today the kit does not work on flat characters: on image and mesh cutouts it either finds no limb or guesses a wrong one, and it does not see Grease Pencil at all. With trial code, dragging the Arm onto a cutout or a drawing now places the joints, highlights the visible drawing, builds the rig and attaches the pieces, checked in real windows on OpenGL and Vulkan. The main missing thing is a "flat" reading of the scene (the visible picture instead of thickness), not new rig features. A sensible cut is three slices: piece cutouts (image and mesh) first, Grease Pencil second, rubber hose and one-piece drawings last. All numbers come from simple characters made by script, which are the friendliest case possible.

## 🎨 For the artist

### 🖼️ Image cutouts
- **Today:** dropping the Arm on an arm piece finds "no limb" and offers a default arm beside the character (15 to 66 cm off). The highlight is the whole white rectangle of the picture, not the drawing. Build makes bones only. Dropping the Leg guesses a wrong shape and then parents **every piece of the character** to the leg.
- **With the trial code:** the drawing under the cursor is read (transparent areas count as empty), the three arm pieces light up in green along their outline, joints sit where the pieces overlap, Build parents each piece to its own bone and the pieces follow. Depth order stays.
- **Stays hard:** an arm drawn as one picture (elbow about 3 cm off, needs a check by hand); pieces that do not overlap; a hand drawn over the thigh (a drop on the thigh then reads the arm).

### ✂️ Mesh cutouts
- **Today:** same as images, except the highlight follows the shape.
- **With the trial code:** same result as images. A one-piece arm bends with weights and keeps a fair elbow.
- **Stays hard:** same as images.

### ✏️ Grease Pencil
- **Today:** the drop does not see the drawing ("the ray hits no mesh"), so a default arm appears and nothing is attached.
- **With the trial code:** closed strokes are read as shapes, the arm is highlighted, and it is attached: one layer per piece hangs the layer from the bone; a whole arm on one layer gets an armature modifier with weights.
- **Stays hard:** open line art with no closed shapes is not read (not tried). Adjusting a rig again after Build has no flat behaviour yet.

### 🌀 Rubber hose (bendy bones)
- **Works:** a hand-made bendy arm can be made an armature asset and dropped on another arm. The bendy segment count, handle types, custom handles, ease and Stretch To controls survive.
- **Was broken, fixed in the trial:** on a longer limb the curve amount did not grow with the limb, so the hose lost its shape.
- **Stays hard:** Part Edit's first guess found only two of the four joints (the forearm hangs from a control, not from the upper arm), so two had to be added by hand.

## 🔬 Technical

### Test characters
`tools/make_flat_characters.py` makes 13 files with ground-truth joints (`blend/*.json`): front view, tapered round-ended pieces, about 1.8 m tall, images 600 px/m drawn in Python and packed. Cases: plain, bent, one-piece arm, picture with a large empty margin, arm across the thigh, 3 cm gap at the elbow; Grease Pencil also with the whole arm on one layer.
**How far from real work:** flat colours and one outline, joints exactly at the centres of round overlaps (what the finder assumes), no texture, soft alpha, square ends, off-centre pivots, side view or rotated working plane.

### B. The add-on before the study
| Case (Arm drop) | What fires | Worst joint error | Build |
|---|---|---|---|
| Image / mesh, three pieces (plain and bent) | no limb found, default shape | 296 to 664 mm | 14 bones, nothing attached |
| Image one-piece | no limb found, default shape | 657 to 674 mm | bones |
| Mesh one-piece | shape guess | 98 to 765 mm | bones |
| Image with margin, upper-arm and forearm drop | picks a transparent rectangle, shape guess over all 14 pieces | 977 mm | bones |
| Grease Pencil (4 files) | the ray hits no mesh, default shape | (default) | nothing attached |
| Leg drop, image / mesh | shape guess, targets all 14 pieces, parenting on by default | 588 to 1758 mm | every piece parented to the leg |

The add-on's target highlight draws a wire on mesh targets; on picture pieces that is a rectangle outline and fill.

### C. Flat finder (trial, `bfa_rigging/flat.py`)
390 drops (13 files, both arms and legs, 3 arm and 2 leg drop points, each also 2 cm aside). All produced a state; worst joint error per case:

| Case | Arm (mm / % of limb) | Leg (mm) |
|---|---|---|
| Plain image, mesh, Grease Pencil | up to 1.8 / 0.2 % | 6.1 |
| Bent | up to 4.1 / 0.5 % | 6.1 |
| Margin | 1.7 / 0.2 % | 6.1 |
| One-piece (image, mesh, GP) | 29.5 to 33.0 / 4 to 5 % (elbow) | 6.1 |
| Across the body | 5.3 / 0.8 % | **741** (thigh drop lands on the hand, reads the arm; shin drop 6.1) |
| 3 cm gap | 61 / 8 % (elbow; half is the gap itself) | 6.1 |

Time: median 1.3 ms per drop state, first hover up to about 200 ms (includes building the flat scene, 15 to 165 ms).

### C. Picture alpha and highlight
| Image side | Read alpha | Scene with one piece | Highlight (720 triangles) |
|---|---|---|---|
| 512 | 0.8 ms | 30 ms | 1.0 ms |
| 1024 | 3.9 ms | 25 ms | 0.9 ms |
| 2048 | 25 ms | 39 ms | 1.0 ms |

A plain ray picks a different object than the visible piece on 11.0 % of visible points (14.7 % with margins). Alpha is cached by image name and size, so painting on the image does not refresh it.
The highlight is an area fill of the visible cells, no wire. A first version with an empty line list raised an error in the draw handler and silently hid highlight and handles; only the window tests showed it.

### C. Attaching
FK and IK pose, measured headless:

| Method | Follows own bone | Out of plane | Draw order |
|---|---|---|---|
| Image / mesh pieces, bone parent by chain order | within 0.003 mm | 0 | pieces keep their depth |
| GP layer parent + parent bone | 0.0 mm (computed; also seen in the window) | 0 | layer order unchanged |
| GP weights, one bone per stroke | 0.0 mm | 0 | unchanged |
| One-piece, weights along the chain | visible edges worst 1.27 to 2.06 times stretched (image FK / mesh IK) | 0 | n/a |

Nearest-bone parenting (the add-on's option) is not safe for overlapping pieces; chain order is used instead. A one-piece image quad is cut into a grid (40 cuts); outside the visible part it stretches up to 11 times, which is invisible.
**Which for GP:** layer parent when the artist has a layer per piece (no weights, nothing to repaint); weights when pieces share a layer or one stroke crosses a joint.
**Plain Blender reopen** (5.4 alpha daily, no add-on): all 8 posed files match within 0.0 mm; modifiers and layer parents survive. That build warns the file is from a newer subversion.

### D. Rubber hose
Hand-made source: two bendy bones, 16 segments, tangent handles, curve 3 cm, Stretch To. Difference of the curve from the source, % of chord:

| Refit onto | Before the change | After |
|---|---|---|
| Own joints | 0.01 (posed 0.0) | unchanged |
| Twice as large | 2.65 rest, 2.04 posed; elbow 33.4° became 14.0° | 0.01 / 0.0; elbow 33.4° |
| Other arm, one-piece mesh and GP (other proportions and bend) | not measured | 3.15; elbow 43.6° rest, 35.0° posed (source 33.4° / 3.2°) |

The last row differs mostly because the target's own bend differs. On that target the drawing moves up to 40.5 mm from what straight bones would give, so it really follows the curve; nothing leaves the plane. The change (in `refit.py`) scales curve offsets and widths by the segment length on first build; rebuilding an existing rig is not done.

### 🖥️ Window checks
Drag of the Arm tile, adjust, Build, FK pose. OpenGL and Vulkan, before the study (image, mesh, GP) and trial (image, mesh, GP, GP one layer, one-piece image). One run (Vulkan, image, before) failed because the test dragged the neighbouring tile; it passed on rerun. Screenshots in `screens/` (read for a sample of runs, including highlight, adjust and posed). Only the Arm was dragged in windows; Leg numbers are headless.

### 🎛️ The view
Built in the trial: the working plane is the world plane facing the viewer; handles move in that plane (a 115 mm handle drag changed depth by 0.001 mm); no depth guessing from the ray.
Should also differ, not built: snapping handles to piece overlaps instead of mesh surfaces, re-adjust of a built flat rig (it still snaps to quads, transparent areas included), no orbit-dependent guesses, hide 3D options (skin, symmetry across depth) for flat targets.

### 💾 Proposed stored fields (not implemented, stored format unchanged)
Optional fields next to the part contract, ignored by older versions:

| Field | Meaning |
|---|---|
| `flat.plane` | normal of the working plane the part was made in |
| `flat.lock_plane` | bones only rotate about the normal and move inside the plane |
| `flat.depth` | per joint segment: order front to back, relative to the body |
| `flat.bend` | which side the elbow or knee bends, as seen in the plane (towards or away from the body); the 3D pole direction has no meaning in 2D |
| `flat.attach` | bone parent, layer parent or weights |

### ⚙️ What would need C++
Nothing in the trial needed it. It would help for: picking and highlighting by alpha and by Grease Pencil fill (today done with a Python raster), access to a layer's parent inverse and evaluated layer transform (read-only or missing in Python), a deform grid for one-piece images, and real 2D locks on bones.

### ❓ Not checked
Characters drawn by an artist; square or irregular pieces; off-centre pivots; soft or textured alpha; side view or tilted planes; animated or multi-frame Grease Pencil (only the first frame is weighted); line art without closed shapes; instances and linked data; other parts than Arm and Leg for the finder; undo after a flat build; IK in windows; performance with large scenes; an existing rig on the character.
