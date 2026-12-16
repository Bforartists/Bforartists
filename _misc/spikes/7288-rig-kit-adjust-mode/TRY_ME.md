# Try it: the Rigging Kit prototype with the adjust mode (#7288, follows #7178 round 4)

Work folder: `<work>\7288_adjust_mode\`

The kit builds a part where you drop it when the target is one clean skin. This round adds what you asked for on 11 December: an **adjust mode** after the drop (handles on the joints while you orbit, pan and zoom, a block in the middle of the 3D View header with Build and Cancel), guesses for targets that are not one skin (a tree of objects, a group of meshes, a shape), rigid parenting of pieces to bones and skinning that is opt-in and never touches existing weights, and **Adjust Rig** to move the joints of a built rig again (also from Armature Edit Mode). It was run in real windows with simulated mouse events on OpenGL and Vulkan (screenshots in `screens\`, results in `results\live\`). It has not been tried by a real hand yet. The add-on `bfa_rigging\` is loaded from the work folder by the launcher; nothing is installed and nothing is copied into the repository.

## Start (one window; copy a line, paste, press Enter)

The kit is switched on at the start: the shelf at the bottom of the viewport shows three tiles, Arm, Leg and Spine. Close the window yourself when you are done. Each line starts one Bforartists window of its own (private settings folder); it never touches another Bforartists or Blender window.

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject stand
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject stand
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject sculpt
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject sculpt
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject flow
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject flow
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject robot
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject robot
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject alien
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject alien
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject bones
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject bones
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend opengl -Subject rigged
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7288_adjust_mode\launch_user_window.ps1 -Backend vulkan -Subject rigged
```

Subjects: `stand` (a torso stand with a socket for the right arm), `light` (the light biped, bare mesh), `apose` (the A-posed female body), `sculpt` (the two sculpted arms of round 4), `two` (the light biped and the A-posed female side by side), `flow` (the bare light biped, for the whole-character flow), and new: `robot` (the robot arm: 28 rigid pieces under a tree of empties), `alien` (the alien arm: two meshes), `bones` (the skeleton arm: one open mesh), `rigged` (a body that already has a Rigify rig and weights). `-DryRun` on the same command only prints what would start. The log `logs\launch_user_<subject>.log` prints `KIT READY ...`.

## Steps

1. `light`, a clean arm. Select the body, drag the Arm tile onto the left forearm and release. It builds at once and the middle of the 3D View header says "Arm.L built" with an **Adjust** button for about six seconds (it goes away by itself, or at your next action; ignoring it changes nothing). Click Adjust before it goes.
2. In the adjust mode you see a handle on the shoulder, elbow, wrist and hand tip with their names, the ghost bones and a pink arrow where the elbow bends. Orbit (right mouse drag in the Bforartists keymap), pan (middle mouse), zoom, the numpad keys: all work while the handles are on. Drag a handle: it snaps to the middle of the arm under the mouse; hold Ctrl to move it freely in the view plane, Shift to move it along the limb. A handle you moved turns blue (and a star after its name). **Ctrl+Z** puts back your last handle move (Ctrl+Shift+Z redoes it); while the mode is on it never undoes the build underneath, and with nothing left to take back the status bar says so. **Apply** (or Enter) moves the bones in place (same names, same ids, keyed poses still play); **Cancel** (or Esc) changes nothing. After Apply, Ctrl+Z goes back one step.
3. `robot`: nothing is selected, so any mesh is a target. Drag the Arm tile onto the arm. All 28 pieces light up white and the status bar says "guessed from the object tree". Release: nothing is built yet. The handles sit on the Shoulder_Joint, Elbow_Joint and Wrist nodes. The header says "from the object tree", has **Build**, Cancel, "Parent to bones" ticked and "Snap". Click a piece: it leaves the parenting set (click again to put it back). Build: bones appear and the pieces hang from them. Drop a second Arm on the same robot: the pieces that already hang from the first rig are left out and the header says "N pieces already rigged: left out". Go to Pose Mode, switch the arm to FK (the `ik` property of the IK hand control to 0) and turn the forearm and the hand control: the pieces follow rigidly. Ctrl+Z brings the old parents back.
4. `alien`: two meshes. The guess is "from the group". Skinning is offered in the Options popover, off, with a plain warning; tick it to try (the weights are messy: see FINDINGS).
5. `bones`: the skeleton arm. The guess is "from the shape: please check"; move the handles if they are not on the joints. Skinning is off (the mesh has open edges).
6. `rigged`: drop an Arm on the forearm of a body that already has a Rigify rig. The adjust mode opens; Options says the mesh already has weights; Build makes bones only and leaves the mesh's groups and modifiers exactly as they were.
7. `flow`: build the whole character as in round 4 (Spine, Arms on the shoulder rings, Legs on the hip rings). Then Object menu > **Adjust Rig** (also in the Pose and Armature menus, in the Rig tab of the sidebar and of the tool shelf): the handles of all five parts appear; the shoulder handle is shared by the spine and the arm, drag it and both move. Apply rebuilds only the parts that changed.
8. Still in `flow`: press Tab to enter Armature Edit Mode on the rig. The header shows "Kit rig" with **Adjust Rig**; plain bone editing still works and nothing is forced. Click it: the same handles and Apply work inside Edit Mode. If you moved bones by hand in Edit Mode first, Adjust Rig reads them back: the handles sit on your edited bones (marked moved) and Apply does not put them back.
9. Narrow the window or split the 3D View: from about 1150 px of header width the checkboxes are in the header, below that they are in an "Options" popover; below about 820 px the header's menus collapse while the mode is on, and Build / Apply and Cancel are always visible (down to a 538 px header, at UI scales 0.8 to 1.25). The block sits right after the menus, not in the middle of the header.
10. Compare `-Backend opengl` with `-Backend vulkan`: the handles, the white target and the header looked the same in screenshots; say if you see a difference by eye.

## What was proven live and what was not

Proven in real windows on both backends (simulated mouse and keys, screenshots, log lines): see `FINDINGS.md`, section "Live table". Not proven: a drag made by a real hand, other graphics hardware, Mac and Linux, the 3D View header with a different UI scale, an Alt+click on a handle (the system or the keymap takes it before the handle: Ctrl is the free-move key), dressed bodies.
