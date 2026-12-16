# Spike 7178, round 4: the rigging kit after the first working hands-on

Round 3 worked by hand for the first time. Round 4 answers what that hands-on showed (lag on a dense sculpt, a booleaned arm not found, an unclear target, a second arm that did not attach) and adds a Spine and a Leg, so a character can be built by dropping parts. Proven in real windows with simulated mouse events on OpenGL and Vulkan; independently reviewed with its own live runs. The review found the first build of the parts flow not ready (posing tore the mesh, legs landed between the legs on an A-posed body); those defects are fixed in the delivered code and re-measured.

## 🧭 In one paragraph

While dragging, the mesh the part will adapt to is drawn in white and named in the status bar; selected meshes, if any, are the only targets. Dense or messy meshes (over 20,000 vertices, open edges, several shells) are measured through a light voxel stand-in built once per mesh: a search on the 198k-vertex sculpt dropped from 1.6 s to 28 ms and a release builds in a third of a second (was 20 s); the booleaned arm is found from 12 of 12 points. A part dropped on a mesh that already has a kit rig joins that rig. Three parts are in the shelf: Arm, Leg, Spine. The Spine goes on the torso and leaves sockets at shoulders, hips and neck; arms and legs drop onto them; one rig, five parts. Every vertex of a kit-bound mesh is fully weighted (a hold bone takes what no part claims), so a posed character no longer tears: edges stretched over 4x went from 19 to 342 per body down to 0 on the two bipeds, 1 on the male body and 13 on the A-posed female (inner thighs).

| the Spine drag, with socket rings | five parts, posed |
|---|---|
| ![spine](pictures/r4_spine_drag_opengl.png) | ![posed](pictures/r4_five_parts_posed_vulkan.png) |

![white target](pictures/r4_white_target_opengl.png)

## ⚠️ Open

The A-posed female's inner thighs still stretch when a foot is lifted far; arms dropped before a spine on A-posed bodies drag the touching thigh until a leg or spine claims it; a leg dropped on the thigh with no spine in the rig is unreliable on A-posed bodies (on a hip ring it works); a mesh turned inside its data is not always refused; eyes, hair and clothes as separate objects do not follow; there is no head or hand part yet. These are the cases an adjustable placement step (handles for the joints after the drop) is meant to cover next.

## 🔧 Where to read

| file | what |
|---|---|
| `FINDINGS.md` | three levels; the review paragraph is in the overview, the fixes after the review in section 3.14 |
| `review/REVIEW.md` | the independent review: verdict per hands-on point and per subject, 15 defects, the patch |
| `NATIVE_NEEDS.md`, `TRY_ME.md` | native needs updated; every start command written out |
| `bfa_rigging/` | the add-on prototype: `proxy.py` (stand-in mesh), `limb.py` (finder, trunk), `drop.py`, `build.py` (weights), `shelf.py`, `ops.py`, `recipes/` (arm, chains, spine, leg) |
| `tests/`, `results/`, `results/live/`, `results/review_rerun/` | headless and live tests and results |
