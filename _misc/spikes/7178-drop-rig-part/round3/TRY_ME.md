# Try it: the Rigging Kit prototype (#7178, round 3)

Work folder: `<work>\7178_drop_part_v3\`

Rounds 1 and 2 failed in the first hands-on because a built-in shelf hid ours. Round 3 was run in real windows with simulated mouse events on OpenGL and Vulkan (screenshots in `screens\`, results in `results\live\`). It has not been tried by hand yet. The add-on `bfa_rigging\` is loaded from the work folder by the launcher; nothing is installed and nothing is copied into the repository.

## Start

```
cd <work>\7178_drop_part_v3
powershell -NoProfile -ExecutionPolicy Bypass -File .\launch_user_window.ps1 -Backend opengl -Subject stand
```

Other starts (same script): `-Backend vulkan`; `-Subject light` (light biped, bare mesh), `-Subject apose` (A-posed female body), `-Subject sculpt` (the two sculpted arm meshes; the limb radius limit is set to 20 cm). `-DryRun` prints what would start. `-SelfCheck` starts a window that takes a screenshot and quits by itself (that is how the launcher was verified).

The log `logs\launch_user_<subject>.log` prints `KIT READY ... shelf=VIEW3D_AST_bfa_rig_parts backend=...`. The window opens with the kit switched on: the shelf at the bottom of the viewport shows one tile, "Part Arm". The switch is the first button in the sidebar tab Rig (press N and click "Rig": the documented way). It is also a bone icon at the right end of the 3D View header, but that one is clipped when the 3D View is narrow (visible in the 1,500 px launcher window, not at 1,080 px), and it is in the shelf's display popover. Switch it off and the normal object shelf comes back.

If the first drag from the tile does nothing, click once in the viewport and try again. In a window that starts with a fresh settings folder the start splash takes the first click; the launcher writes the settings folder first, so its window has no splash (checked: a window with an existing settings folder started its first drag at once; one with a fresh folder did not).

After you drop, the new arm is drawn in front of the mesh and is selected, so you see its bones as orange outlines over the body.

## Things to try

1. `-Subject stand`: drag the tile from the shelf into the viewport. A blue ring marks the socket at the right shoulder. Move over it: the ring turns bright (double ring) and ghost bones show along the right arm. Release: an arm (`Arm.R`) is built into the stand's armature. Ctrl+Z removes it in one step (seen with `ed.undo` in the test).
2. Drag over the left upper arm of the biped (`-Subject light`), from the front and from a 3/4 view (orbit the view before you drag). The green area is the part of the mesh the arm will be built into; the yellow circle and cross is the root; the thin white diamonds are the ghost bones.
3. Mouse wheel while dragging: arm (two-bone IK), chain with two elbows, chain with three elbows. The ghost changes; the status bar names the variant. F flips which end is the root.
4. Esc or the right button cancels. Releasing over the shelf, the sidebar, the toolbar or a header cancels too. Nothing is built and nothing is left in the scene (checked in the tests).
5. After building an arm, drag the tile onto its wrist ring: a second part is built from the wrist outward with default proportions and parented to the hand bone (checked live and in the review's re-run). The ghost bones show beyond the wrist and nothing is painted green on the forearm.
5b. Drag onto the hand of the biped (aim at the hand, not the arm): the whole arm lights up, shoulder to fingertips, and builds as one arm (checked live on the light biped and the A-posed female; the A-posed male hand next to the thigh is refused, orange).
6. Click the tile instead of dragging: the part follows the mouse; the next click builds (checked live: the start event is `LEFTMOUSE` / `RELEASE` for a click).
7. `-Subject apose`: drag over the upper arm or the hand: the green patch covers the arm only, not the torso. Try the shoulder pixel and the chest too: they show orange (no limb found, or "too long for this part: a leg, the torso or a body") instead of a wrong green arm. Legs are refused on purpose: the part is an arm.
8. `-Subject sculpt`: drag over the sculpted arm (thick, 20 cm limit). The 3k arm works from most seeds (8 of 12 in the headless grid; seeds near the hand end are refused). The 198k-vertex arm needs about 1.6 s for a search and is mostly refused (orange, "patch grew over the whole mesh"; 3 of 12 seeds found); use the 3k arm.
9. A socket with nothing under the cursor builds with default proportions along the socket's direction (`bfa_rig_socket_dir`), or along the socket bone's local +Y when there is none (for a spine socket that is straight up). Checked headless and, for the wrist socket, live; the stand's spine socket has its direction set by the launcher for `-Subject stand`.
10. Compare `-Backend opengl` with `-Backend vulkan`: the preview looked the same in screenshots (see `results\compare_backends.json`); say if you see a difference by eye.

## What was proven live and what was not

Proven in a real window on both backends (simulated mouse, screenshots, log lines): the kit switch makes our shelf the active one and the built-in one returns when it is off; the tile is drawn; a drag from the tile invokes the operator and the arm is built on the stand's socket (joint errors 0 / 6.5 / 12.7 mm to the reference) and on bare meshes (light biped front and 3/4, A-posed female, sculpted 3k arm); the preview (patch, centre line, ghost bones, socket rings) is visible in the screenshot; wheel and F change the variant and the root; Esc, release over the shelf, release over the sidebar build nothing; a second part on the wrist socket; click-to-place; one undo.

Also proven live after the independent review: a drop on the hand builds the whole arm, the built arm is drawn in front and selected, a drop made in Pose Mode ends in Pose Mode, F holds for one drag only, and disabling and enabling the add-on again in one session leaves a working shelf (the add-on keeps its library entry, "Rig Kit Parts", in the session's preferences; remove it in Preferences, File Paths, if you do not want it kept).

Not proven: a drag by a real hand (all mouse input was simulated); a drop on a socket with no mesh under it in a window (headless only); Pose Mode drops in a window; the 198k sculpt; the cursor shape (crosshair) coming back after a drop (the status bar text is seen back to normal in the screenshots, the cursor itself is not in them); Mac and Linux.

## Known rough spots

- The root joint sits at the geometric junction of the limb and the body. It differs from a rig's own shoulder by up to about 5 cm along the limb (shoulder 52 mm off on the light biped, 41 mm heavy, 11 to 18 mm female, 49 mm male in the headless grid). Round 2's template-fitted finder was closer on T-posed bipeds (13 to 17 mm) but was wrong on A-posed bodies.
- The cursor on the shoulder or on the torso beside it often gives "no limb" or a refusal on dense bodies.
- Legs are refused (the thigh patch grows over the pelvis and the body; the part is an arm).
- A dressed body: the shirt, trousers, shoes and hair get no weights and stay behind when the new arm moves (the drop through the shirt itself works).
- Part recipes are read through a small expression whitelist (no `eval`).
- The header toggle is clipped in a narrow 3D View; use the sidebar button.
- A bare mesh is bound only around the new arm; the rest of the body keeps no weight from the new arm (0 of 6,158 far vertices moved).
- The elbow of a nearly straight arm is placed toward the character's back (+Y; all test files face -Y); a real bend in the mesh is kept.
