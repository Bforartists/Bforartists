# Try it: the Rigging Kit prototype (#7178, round 4)

Work folder: `<work>\7178_drop_part_v4\`

Round 3 worked in your hands for the first time ("starting to see it work"). Round 4 answers what you saw: the lag on the dense sculpt, the booleaned arm that was not found, the highlight of the previous mesh, the second arm that did not attach; and it adds a Spine and a Leg so a character can be built by dropping parts. It was run in real windows with simulated mouse events on OpenGL and Vulkan (screenshots in `screens\`, results in `results\live\`). It has not been tried by a real hand yet. The add-on `bfa_rigging\` is loaded from the work folder by the launcher; nothing is installed and nothing is copied into the repository.

## Start (one window; copy a line, paste, press Enter)

The kit is switched on at the start: the shelf at the bottom of the viewport shows three tiles, Arm, Leg and Spine. Close the window yourself when you are done. Each line starts one Bforartists window of its own (private settings folder); it never touches another Bforartists or Blender window.

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject stand
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject stand
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject sculpt
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject sculpt
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend opengl -Subject flow
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7178_drop_part_v4\launch_user_window.ps1 -Backend vulkan -Subject flow
```

Subjects: `stand` (a torso stand with a socket for the right arm), `light` (the light biped, bare mesh), `apose` (the A-posed female body), `sculpt` (the two sculpted arms side by side: the 198k-vertex one and the 3k one whose hand and fingers are boolean-ed on; the limb radius limit is set to 30 cm for them), `two` (the light biped and the A-posed female side by side, nothing selected), `flow` (the bare light biped, for the whole-character flow). `-DryRun` on the same command only prints what would start. The log `logs\launch_user_<subject>.log` prints `KIT READY ... shelf=VIEW3D_AST_bfa_rig_parts backend=...`.

The kit switch is the first button of the sidebar tab Rig (N, then Rig). Off: the normal object shelf is back. If the first drag from a tile does nothing, click once in the viewport and try again (a window started with a fresh settings folder shows the start splash, which takes the first click; the launcher writes the settings folder first, so its window has none: the first drag of a window started the same way worked with no click before it, live).

## Things to try

1. `flow`: the whole character. Drag the Spine tile onto the torso: the trunk lights green, ghost bones run hips to neck, and small light-blue rings show where the five sockets will be (shoulders, hips, neck). Release. Then drag the Arm tile onto the right shoulder ring (it turns bright) and onto the left one; then the Leg tile onto each hip ring. One armature, five parts. Select the armature, go to Pose Mode, move each IK control: the mesh follows.
2. `two`: the target. Start dragging an Arm over the biped, then over the female, then back: the mesh under the cursor is drawn in white (its edges and a faint skin) and its name is in the status bar. Select one of the two meshes first and drag again: only the selected mesh can be a target; over the other one the status bar says "target: selected meshes only".
3. `sculpt`: the dense mesh. Drag the Arm over the 198k-vertex arm: the first time the status bar says "measuring ..." for a moment (the proxy is built once), then the drag is smooth along the whole arm; release builds in about a third of a second (round 3: 20 s). Then the other arm (3k vertices, booleaned hand and fingers): a limb is found from every point along it, the hand end included.
4. `light`: a second arm. Drop an Arm on the left upper arm, release, then another on the right upper arm: it is built into the same armature (it is parented to the rig's root bone: the status bar and the report line say so).
5. `apose`: the same flow on an A-posed body. The shoulder rings sit at the shoulders, the hip rings at the thigh tops; legs are found from the hip rings (with a spine in the rig, a leg starts below the crotch the spine found).
6. `stand`: the round 3 gestures still work: Arm on the blue socket ring; wheel changes the variant (arm, two elbows, three elbows); F flips the root; Esc or right button cancels; releasing over the shelf, the sidebar or a header cancels; a click on the tile then a click in the viewport also builds.
7. Compare `-Backend opengl` with `-Backend vulkan`: the preview looked the same in screenshots; say if you see a difference by eye.

## What was proven live and what was not

Proven in real windows on both backends (simulated mouse, screenshots, log lines): see `FINDINGS.md`, section 3.9. Not proven: a drag made by a real hand, other graphics hardware, Mac and Linux, a dressed body (clothes get no weights), a mesh that is not facing -Y with Z up (the finders assume the object's own frame: Z up, X to the character's left, facing -Y).

## Known rough spots (after the independent review of round 4)

- Posing: every vertex of a built character now sums to weight 1, so posing does not tear the mesh at the feet, the head or the fingertips any more. Measured on a flow built by dropping (edges stretched over 2x outside the bent joint / over 4x anywhere / largest stretch, after seven poses): light biped 0 / 0 / 1.5x, heavy 0 / 0 / 1.7x, male 4 / 1 / 4.3x, A-posed female 48 / 13 / 4.9x (before: 20 / 19 / 40x, 59 / 50 / 98x, 72 / 62 / 42x, 389 / 342 / 81x). The female's inner thigh still stretches when a foot is lifted 25 cm; arms dropped before a leg or a spine on a body whose hands touch its thighs (A-pose) pull the touching thigh along until a leg or spine claims it.
- The spine's hip sockets sit 36 to 57 mm from a Rigify rig's hips, the neck 17 to 35 mm, the shoulders 2 to 35 mm (headless, four bodies).
- Legs: dropped on a hip ring with a spine in the rig, a leg is found on all four bodies (light 26 of 39 drops, heavy 40 of 40, female 30 of 40, male 38 of 40; 0 wrong; knees 19 to 34 mm off). With no spine and the cursor on the thigh the A-posed female gives 2 of 40 and both are wrong (the touching thighs are taken for one leg and only some of those drops are refused), the male 21 of 40 (1 wrong), heavy 25 of 40, light 26 of 39: a leg the finder is not sure of is refused (orange) instead of built. Drop the spine first.
- A part dropped before the spine hangs from the root bone until the spine is built; then its roots move to the matching spine socket, and the IK hands ride with the shoulders (turning the chest moves the hands 176 to 276 mm).
- The head has no part: it follows the nearest bone (the chest). Eyes, hair and clothes are separate objects and stay behind (a documented limit for now).
- A body scaled 1.3 or 0.5 is handled (spine, arms and legs found at the right size). A mesh turned in its data (not facing -Y, Z up) or with a Mirror modifier is refused with a reason in the status bar.
- The second part of a rig that has no spine is parented to the rig's root bone, which can be far from it; the status bar and the report line say which bone and how far.
- The proxy of the 198k sculpt costs 190 ms once; the very first hover shows "measuring ...".
