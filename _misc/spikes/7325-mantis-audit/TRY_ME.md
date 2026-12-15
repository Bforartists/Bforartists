# Try it: Mantis graph and the bridge (#7325)

Work folder: `<work>\7325_mantis_audit\`

Each line starts one window of its own with a private settings folder, `--offline-mode`, and Mantis loaded from this folder only (nothing is installed, no other window is touched). Close the window yourself. The bridge window loads the bridge with the review's fixes (`bridge\bfa_rigging\`), so Apply no longer puts arm weight on the feet. The launcher was self-checked for both modes on OpenGL (bridge again after the fixes) (the window took a screenshot and quit). Mantis runs with the two small patches in `patches\` (`mantis_patched\`); the clone is untouched in `mantis_src\`.

## Start (copy a line, paste, press Enter)

A window with Mantis loaded and the arm graph open in a node editor (left), the 3D View (right), the graph executed once:
```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode graph -Backend opengl -Core bfa
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode graph -Backend vulkan -Core bfa
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode graph -Backend opengl -Core blender
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode graph -Backend vulkan -Core blender
```

A window with the kit plus the bridge on the light biped (Bforartists only; the kit's tool panels need its Rig category):
```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode bridge -Backend opengl
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7325_mantis_audit\launch_user_window.ps1 -Mode bridge -Backend vulkan
```

Add `-DryRun` to a line to print what would start without starting it.

The launcher script (`launch_user_window.ps1`) sets private `BLENDER_USER_RESOURCES`, `TEMP` and `TMP` inside the work folder, starts exactly one process and does not stop anything.

## Steps

**Graph window**
1. Click a node and press N to see its values. The four "Joint ..." nodes at the left are the inputs; change a value (for example the elbow's Z), then press E with the mouse over the node editor (the add-on's key for "execute", read from its keymap, the key itself was not tried): the rig in the 3D View is built again. Without E the rig does not change (a changed value did not re-run the graph by itself in the tests).
2. Look at the zoom levels: the left part (inputs and maths) reads well, the Bone nodes at the right are very tall.
3. Alt+S in the node editor is the add-on's export (read from its keymap, not tried) of the graph to a `.rig` file (it asks where; choose a folder inside the work folder).

**Bridge window**
1. The light biped is selected and the kit is on. In the Rig tab of the sidebar, "Builder" says "Graph (Mantis)".
2. Drag the Arm tile onto the left forearm and release. The arm is built by the graph: ten bones, the `ik` slider on `ik_hand.L` (Bone tab, Custom Properties), three drivers.
3. Click Adjust on the offer in the header (it stays about six seconds), drag the elbow handle, press Apply: the graph runs again with the new elbow, bone names and your keys stay. Try dropping a second Arm with Builder = Recipe on the same rig: it is refused with a message (a graph rebuilds the whole armature).
4. Pose mode: move `ik_hand.L`, turn `fk_forearm.L` with `ik` at 0.
5. Switch "Builder" back to "Recipe" and drop an arm on a mesh with no rig yet to compare with the kit's own arm (not on the graph arm's armature: refused).
6. The node tree `Arm_IKFK` is in the file; open a node editor (type "Rigging Nodes") to see it.

## What was proven live and what was not

Proven in real windows with simulated mouse events on OpenGL and Vulkan: see `BRIDGE.md` section 3 and `AUDIT.md` section 3. The elbow drag was done with simulated mouse events (press, 10 moves, release), not a real hand. Not proven: editing a value in the node editor by hand, Linux and macOS.

