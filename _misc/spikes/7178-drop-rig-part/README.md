# Spike 7178: drop a rig part from the asset shelf and fit it inside a mesh

Research record for issue #7178 (Tier 0 of the Animation and Rigging 2027 plan). Built and measured on Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless only, GPU never initialised. Independently reviewed; the review's patch is in the delivered code. Nothing has been seen in a window yet: the live drag, the preview drawing and the OpenGL / Vulkan comparison are for the hands-on.

## 🧭 In one paragraph

The rigging kit stands on one gesture: drag a part from the asset shelf onto the model and it lands inside the mesh. This round shows that the asset shelf can start a drag operator that follows the mouse and places on release (by design, from the source; not yet seen live), that "centre of thickness" placement by two ray casts puts the shoulder, elbow and wrist within about 1 cm of the true joints when the drop comes from the front, back or a low angle on a T-posed body, and that the method alone is not enough where the view looks along the arm, past 45 degrees, or on an A-posed body: there the markers are inside the mesh but not at the joints (elbow 22 to 29 cm off), so the plan's "follow the limb" step is needed, not optional. A list of what needs native support is in `NATIVE_NEEDS.md`.

## 🧑‍🎨 For the artist

- 🧲 Drag the arm from the shelf over the viewport: three circles (shoulder, elbow, wrist) and a thin ray line follow the cursor. Release to place; Esc or a release over the shelf, sidebar or header cancels.
- 🎯 The shoulder goes to the middle of the body's thickness under the cursor. Green means every marker found a front and a back surface; orange means doubtful (no back surface, or a ray far too thick for an arm, as when you look along the arm).
- 🦴 On release the markers become small sphere empties in the collection `Rig Markers`, joined by a line while the module is loaded. A drop on the character's right half mirrors the arm.
- 📦 Sockets: a rig that carries a socket point (proposed `bfa_rig_socket` and `bfa_rig_socket_offset`) lights up with a ring when the drop ray passes within 5 cm, and the shoulder snaps to it.
- ⚠️ Limits: the template is a T-pose arm; other poses and views past 45 degrees need the "follow the limb" step. The Build button (markers to rig) is not built in this round. Orthographic views placed nothing before the review's patch.

![Placement error per view, light biped](pictures/placement_error_light.png)

## 🔁 Round 2

After the first hands-on the gesture was redefined (drag to a glowing target, build on release, no markers). Round 2 is in [`round2/`](round2/README.md): a limb finder under the cursor, a live ghost of the bones, variants on the wheel, a build on release into the socket's armature. It works end to end on the torso stand with a socket; on A-posed bodies the finder is not usable yet. Its review and numbers are in `round2/FINDINGS.md` and `round2/review/REVIEW.md`.

## 🔁 Round 3

Rounds 1 and 2 never reached the artist: a built-in object shelf hid the rig-parts shelf, which headless tests could not show. Round 3 is in [`round3/`](round3/README.md): the add-on prototype `bfa_rigging`, a kit switch that puts the shelf on screen, a limb finder that measures the mesh, and live proof in real windows on OpenGL and Vulkan. Start there.

## 🔁 Round 4

After the first working hands-on: a white target highlight, a light stand-in for dense and messy meshes, parts joining an existing rig, and Spine and Leg parts so a character is built by dropping parts, with full weights so the posed mesh holds together. In [`round4/`](round4/README.md).

## 🔧 Where to read

| file | what |
|---|---|
| `FINDINGS.md` | the record in three levels: overview, artist level, technical (ray casts, placement tables by view, sculpt meshes, operator order, shelf facts from the source, socket proposal, re-run after the review) |
| `NATIVE_NEEDS.md` | what needs native (C++) support, with the reason Python cannot do it and a size estimate |
| `review/REVIEW.md` | the independent review: verdict, what holds, ten corrected claims, nine defects, the patch |
| `TRY_ME.md` | the hands-on text for the launcher (OpenGL and Vulkan, light and heavy biped, a sculpted arm) |
| `code/` | `bfa_rig_drop.py` (shelf, modal drop operator, markers, panel; review patch marked `REVIEW PATCH`), `placement.py` (pure functions), `make_part_assets.py` (the part asset file), `launch_user.py` |
| `tests/`, `results/` | the tests and their JSON results; `review/scripts/`, `review/results/` the reviewer's; `results/review_rerun/` the reviewer's scripts on the final code |
| `NOT_INCLUDED.md` | what was left out (Blender files, the asset file, logs, settings, large dumps) |

## ▶️ Reproducing

The scripts read the environment variables `RIG_WORK` (a folder holding this record as `7178_drop_part/`), `RIG_TESTFILES` (the split test characters: `meshes/mesh__biped_light.blend`, `mesh__biped_heavy.blend`, `rigs/rigify__biped_light.blend`) and `BFORARTISTS`. `run_all.sh` (Git Bash) makes the part asset file and runs every test; `launch_user_window.ps1 -Backend opengl|vulkan -Subject light|heavy|sculpt [-WithRig]` opens a window of its own for the hands-on. The sculpted arm test file is not part of the record.
