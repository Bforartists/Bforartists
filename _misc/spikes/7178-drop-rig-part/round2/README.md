# Spike 7178, round 2: drag a part to a glowing target, build it on release

Second round of issue #7178, after the first hands-on. Decided direction: drag and drop (a draw-a-chain tool is a separate track), pre-highlight the socket or the limb the part will go into, build on release, parts from a library with variants. Built and measured on Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless only, GPU never initialised; independently reviewed, the review's patch is in the delivered code. Nothing has been seen in a window yet.

## 🧭 In one paragraph

Round 1 dropped a fixed T-pose template and left markers. Round 2 finds the limb under the cursor by walking rays through the mesh (a centre line with radii, a root end, bends), pre-draws rings, joint dots and a ghost of the bones while dragging, lets the wheel cycle the variants (two-bone IK arm, chains with two or three elbows) and F flip the root, and on release builds the part into the socket's armature or a new one, binds the region of the mesh around it, writes the rig description and exposes a wrist socket for the next part. On the torso stand this works end to end: shoulder on the socket, elbow 12 mm and wrist 21 mm off, torso weights untouched, one Ctrl+Z removes it, the #7179 buttons work on the result. On A-posed bodies it is not usable yet: the elbow lands about half an upper arm off, a third of the drops pick the wrong limb while the preview shows green, and the IK then bends sideways. The search costs 5 to 17 ms per mouse move, throttled.

![Joint error per view and body](pictures/r2_joint_error_per_view.png)

## 🧑‍🎨 What to try

`TRY_ME.md`: the torso stand with a right-arm socket (`-WithRig`) and the sculpted arms are the cases to try; the A-posed body is there to see the limit. Wheel for variants, F to flip the root, Ctrl+Z after a drop, a second part on the first arm's wrist ring, OpenGL and Vulkan.

## 🔧 Where to read

| file | what |
|---|---|
| `FINDINGS.md` | three levels: overview with the review paragraph, artist level, technical (the finder, per-view and per-body tables, sculpt meshes, search cost, build on release, module checks, the re-run after the review, not checked, failed or weak) |
| `NATIVE_NEEDS.md` | round 1's list updated: confirmed, changed, added (region-limited automatic weights, a checkable undo step, a crash in `Object.ray_cast` on an evaluated mesh with an armature modifier, ghost bones in the overlay) |
| `review/REVIEW.md` | the independent review: verdict, what held, what changed (undo is checkable headless, search cost, the A-pose claim), eight defects, the patch |
| `code/` | `tube.py` (the limb finder), `build_part.py` (the #7179 builder as a function, `7178v2` marks), `bfa_rig_drop.py` (shelf, modal drop operator, preview data, build on release), `launch_user.py`, recipes with the chain variants |
| `tests/`, `results/` | the tests, their JSON results, and `results/review_rerun/` (the reviewer's scripts on the final code) |

Environment variables for the scripts as in round 1 (`RIG_WORK`, `RIG_TESTFILES`, `BFORARTISTS`, `BLENDER`). The part asset file and the built `.blend` files are remade by `run_all.sh`; the sculpted arm test file is not part of the record.
