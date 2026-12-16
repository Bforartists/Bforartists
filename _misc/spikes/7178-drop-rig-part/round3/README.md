# Spike 7178, round 3: the drag-and-drop rig kit as an add-on prototype, proven in real windows

Third round of issue #7178. Rounds 1 and 2 passed headless tests and then failed completely in the first hands-on. Cause, proven from the source and live: the 3D View already has an object asset shelf, the shelf region shows only one shelf (the first whose poll succeeds), so the rig-parts shelf never appeared and the part was dragged out of the built-in shelf as a plain object. Round 3 fixes that, packages the work as the add-on `bfa_rigging/`, replaces the view-dependent limb finder, and is proven in real windows with simulated mouse events on OpenGL and Vulkan. Independently reviewed with its own live runs; the review's patch is applied.

## 🧭 In one paragraph

Switch the Rigging Kit on (sidebar tab Rig, or the header toggle) and the shelf shows the rig parts. Drag a part into the viewport: sockets of the right kind show as rings, the limb under the cursor lights up green with a ghost of the bones that will be built, and release builds the part there, bound to the region of the mesh around it, with the rig description written and a wrist socket for the next part. The limb is found by measuring the mesh from the face under the cursor (thickness by inward rays, growing over the surface until the jump into the body), so the same surface point gives the same joints from every view. Live on both backends: stand socket (joints 0 / 6.5 / 12.7 mm from the reference), bare light biped (52 / 35 / 23 mm), A-posed body (9 / 17 / 15 mm; round 2: 70 / 108 / 21), a sculpted arm, a drop on the hand (finds the whole arm), a second part on the wrist socket, wheel for variants, F to flip the root, Esc and releases outside, one undo. Not there yet: legs, clothes, meshes of 200k vertices, a shoulder 4 to 5 cm off the rig reference on T-posed bodies.

| dragging to a socket (Vulkan) | dragging to a bare arm (Vulkan) | built on an A-posed body (OpenGL) |
|---|---|---|
| ![socket](pictures/r3_drag_to_socket_vulkan.png) | ![bare arm](pictures/r3_drag_to_bare_arm_vulkan.png) | ![built](pictures/r3_built_on_apose_body_opengl.png) |

## 🔧 Where to read

| file | what |
|---|---|
| `FINDINGS.md` | three levels: overview with the review paragraph, artist level, technical (why the shelf never appeared, the real start event, the finder and its tables, build, the live test table per backend, costs, not checked) |
| `review/REVIEW.md` | the independent review with 24 live windows of its own: verdict, corrected claims, 13 defects, the patch |
| `NATIVE_NEEDS.md` | what needs native support; first entry: a way to choose between asset shelves when several apply |
| `TRY_ME.md` | the hands-on text |
| `bfa_rigging/` | the add-on prototype: `shelf.py` (kit switch, shelf), `drop.py` (modal drop, preview), `limb.py` (finder), `build.py`, `ops.py` (the #7179 buttons), `recipes/`, `tools/make_parts.py` |
| `tests/`, `results/`, `results/live/` | headless and live tests with their JSON results; `tests/live_lib.py` is the event-simulation helper |

The add-on is loaded from this folder by the launcher; it is not installed anywhere. The part asset file and test `.blend` files are remade by the scripts. Environment variables as in round 1 (`RIG_WORK`, `RIG_TESTFILES`, `BFORARTISTS`, `BLENDER`).
