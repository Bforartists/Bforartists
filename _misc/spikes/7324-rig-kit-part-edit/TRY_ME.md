# Try it: Part Edit, making a rig part from an armature (#7324, follows #7288)

Work folder: `<work>\7324_part_edit\`

Until now the three parts (Arm, Leg, Spine) were made by code. This round you can make one yourself: select an ordinary armature, choose **Make Part**, put joints on its bone ends by clicking, mark the plug and the sockets, press **Mark as Part**, and the part is in the shelf and drops like the others. It was run in real windows with simulated mouse and key events on OpenGL and Vulkan (screenshots in `screens\`, results in `results\live\`). It has not been tried by a real hand yet. The add-on `bfa_rigging\` is loaded from the work folder by the launcher; nothing is installed and nothing is copied into the repository.

## Start (one window; copy a line, paste, press Enter)

Each line starts one Bforartists window of its own (private settings folder); it never touches another Bforartists or Blender window. Close the window yourself when you are done. The user parts library (`library\live\`: Hand arm, Tail six, Torso simple, Rigify leg) is registered in every window, so those four parts are in the shelf next to the shipped Arm, Leg and Spine. The kit switch is on at the start.

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject partarm
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject partarm
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject parttail
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject parttail
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject parttorso
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject parttorso
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject partleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject partleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject tube
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject tube
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject dog
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject dog
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject wing
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject wing
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject neck
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject neck
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject light
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject apose
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject two
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject flow
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject flow
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend opengl -Subject stand
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7324_part_edit\launch_user_window.ps1 -Backend vulkan -Subject stand
```

Subjects: `partarm` (the hand-built FK/IK arm as an ordinary armature: the part to make), `parttail` (a tail of six bones with an IK and a Damped Track), `parttorso` (hips to neck with two shoulder socket bones), `partleg` (the left leg cut from the Rigify test rig: 48 bones, 50 constraints, 21 drivers, 17 shapes), `tube` (the light biped and a tapered curved tube beside it, for the tail), `dog` (a quadruped mesh with a hind leg armature of three segments and a toe beside it: Make Part gives hip, stifle, hock, fetlock, toe tip; drop it on the dog's hind leg), `wing` (a two-segment wing with six feather bones and a fold control: the guess ends on the wing, not on a feather), `neck` (a neck and head with a look target: the guess says "chain", not a spine), `light` (the light biped, bare mesh), `apose` (the A-posed female), `two` (both), `flow` (the bare light biped), `stand` (a torso stand with a socket). The four `part...` subjects open the armature with its contract removed, so Make Part offers the first guess like for any armature. `-DryRun` on the same command only prints what would start.

## Steps

1. **Make a part** (`partarm`). Select the armature (it is selected). Object menu, then **Make Part** (also the Rig tab of the sidebar and of the tool shelf, and the Pose and Armature menus). The header now says "Part: Arm FKIK" with Mark as Part, Test, Done, Cancel and a small arrow (the settings). On the armature you see four joints with names (Shoulder with "(plug)", Elbow, Wrist, Hand tip) joined by a yellow line, and a small grey dot on every other bone end. That was the first guess: the longest deform chain, named by kind.
2. **Change it.** Rig tab of the sidebar: the list of joints; click a row to select a joint, type a new name in "Joint name" (or pick one from "Names for Arm"). Click a grey dot: it becomes a joint. Click a joint's handle to select it and press **X**: the joint is removed (the bone stays). Drag a handle onto another dot: the joint moves to that bone end. The up and down buttons reorder. **Set as Plug** marks where the part attaches. **Add Socket Here** puts a socket ring on the selected joint (choose the kind and side under the list); with the switch "A click on a bone end adds: Socket" a click on a dot makes a socket. Orbit, pan and zoom as always while you do it. **Ctrl+Z** steps back your last edit, **Esc** cancels, **Enter** is Done.
3. **Mark as Part.** If something is missing the viewport and the sidebar say so in plain words ("The part has no joints yet. Click the end of a bone to add one." / "No plug: mark the joint where the part attaches ..."). Otherwise the armature becomes an asset with a tile picture and the shelf shows it at once.
4. **Test.** In Part Edit press **Test**: the mode ends and the drop starts. Click a limb (the light biped's forearm, with `light`) and the part is built there. Or drag the tile from the shelf yourself. A clean arm builds at once and offers Adjust; Adjust and Apply work on it like on the shipped parts (the elbow handle, Apply: same bones, same names).
5. **Pose it.** Pose Mode on the built rig: the part's own FK and IK controls, its twist bone, its driver (the `ik` property of the IK hand), the pole, the custom shapes and the colours are all there. Moving the IK hand moves the arm and the skinned mesh.
6. **Other parts.** `parttail`: Make Part, Mark as Part; with `tube` drag the tail onto the tube (the six bones land along it; the shape guess says "please check", so Build is pressed in the adjust header). `parttorso`: make the torso a part (it has two socket rings), drop it on the biped's chest (`light`), then drop a Hand arm on each ring: both arms hang from the torso's sockets; turn the chest in Pose Mode and the arms follow. `partleg`: Make Part gives hip, knee, ankle, toe tip; drop it on the biped's thigh.
7. **Edit it again.** Right-click a tile in the shelf, **Edit Part**: a part of the library opens as a copy, a shipped part opens read-only with "Duplicate to edit". A part dropped into a rig: select the rig, Rig tab, **Edit Part** (its bones only; Mark as Part cuts them out into a new armature).
8. **Save it.** Rig tab of the sidebar, "Parts library": choose a folder (add-on preferences hold the same setting), then **Save to Library**: `<folder>\<name>.blend`. A second save asks before it overwrites. The folder is a shelf library of every file you open afterwards.

## Things the review found, to try

- **Posed armature.** Pose the armature (or key it), then Make Part: the armature is shown in its rest position while the mode is on (the dots and handles are on the bones you see) and your pose comes back when you leave.
- **Flip bend.** Drop a part, click Adjust, open Options in the header: **Flip bend** turns the chain to the other side (the pink arrow shows it). A hind leg placed with its knee nearly in line keeps its own bend side by default.
- **Cut rigs.** `partleg` is a leg cut from a Rigify rig. Mark as Part asks about the 5 constraints that point outside the leg (Keep and warn / Remove them); a rig you drop it in that has a bone called `root` does not get bound to it.
- **Sockets.** Select a joint, **Add Socket...** asks for the kind and the side; the list does not jump.
- **A made part on a mesh the finder does not fit** (`dog`: Test, then click the dog's hind leg): the part's own shape appears at the cursor at the leg's size, ready to adjust.
- **Scale.** A rig object with a non-uniform scale is refused with a message: apply its scale first.

## What to look at

- The tile of your part in the shelf (drawn like the three shipped tiles).
- Whether the dots, the labels and the rings are clear enough, and whether "click a dot" is the right gesture for joints.
- The pole: with `parttail`/`partarm` on a bent arm, is the elbow on the side it should bend to.
- A part cut from a big rig (`partleg`): which controls still work and which do not (the notes in `FINDINGS.md`, section 3).
