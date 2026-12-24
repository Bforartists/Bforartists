# Try it: armature assets on flat cutout characters

Each line starts one Bforartists window of its own (private settings folder) on a working copy of a test file, with the add-on and the changed interface script loaded from this folder. Nothing is installed, and no other window is touched. Close the window yourself when you are done.

## Start lines (copy one, paste, press Enter)

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject front
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject front
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject mesh
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject mesh
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject clothes
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject clothes
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject side
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject side
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject quadruped
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject quadruped
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject onemesh
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject onemesh
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject onepiece
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject onepiece
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject picture
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject picture
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject parents
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject parents
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject wash
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject wash
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject tilted
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject tilted
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend opengl -Subject body3d
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394_flat_cutouts\launch_user_window.ps1 -Backend vulkan -Subject body3d
```

In every window: press **Shift+A > Armature > Armature Assets** first. The shelf with Arm, Leg and Spine appears at the bottom. Turn the view to the front if you moved it.

## 1. A limb from pieces (`-Subject front`, `mesh`, `clothes`)

1. Drag **Arm** onto the character's forearm. Coloured areas show which pieces are taken. Release.
2. The adjust mode opens: one colour per segment, the rest of the character dimmed, a handle on each joint.
3. **Click a piece** to take it out or put it back. **Shift+click** moves it to the next segment. **Drag a handle** to move a joint. **F** swaps which end is the root. **Ctrl+Z** takes back the last step.
4. Press **Build** (top right of the viewport, or the sidebar, or Enter).
5. Press **Ctrl+Z** once: the whole arm is gone and the pieces are as before. Ctrl+Shift+Z brings it back.
6. Drag **Leg** onto a thigh and build. It goes into the same armature. Drop **Spine** on the torso for the rest: the head and what sits on it are taken too (click a piece to take it out or put it in).
7. Pose Mode: move the hand or foot control. Only the chain in use is shown: with IK on, the hand target and the pole; switch the limb's IK property to 0 and the FK chain is shown instead. Bend the chest control: the head goes with it.

Please say: does the adjust mode after every drop feel right, or should a clean case build at once?

## 2. A side view and a quadruped (`-Subject side`, `quadruped`)

Drop on the near limbs, then on the far ones where they show. The near and far limbs must not be joined to each other.

On the quadruped, drop **Spine** on the body first, then the four legs: one armature, legs named Front and Hind. In Pose Mode take the body control down: the legs bend and the feet stay. The head of this test drawing does not touch the body and is not taken; click it in the Spine's adjust mode to add it.

## 3. One mesh, one drawing per limb, one picture (`onemesh`, `onepiece`, `picture`)

- `onemesh`: all pieces are loose parts of one mesh. It works like separate pieces.
- `onepiece`: the left arm is one drawing. The drop asks **Only one piece here: click where it bends** (or where the hand starts). Click there, then Build.
- `picture`: the whole character is one picture. The drop refuses and says to cut the limb into pieces.

## 4. Pieces that already have a parent (`-Subject parents`)

Drop an Arm and press Build. It asks once, in the header: **Replace 3 parents? Kept pieces will not follow**, with **Replace** (the pieces follow the new bones), **Keep** (the bones are built, those pieces stay where they are and do not follow) and **Cancel**. Ctrl+Z or **Remove Last Armature Asset** gives the old parents back.

Also worth one try: save the file while the adjust mode is open and load it again. It opens without the adjust mode, as it was before the drop.

## 5. Soft edges and a tilted, scaled character (`wash`, `tilted`)

Same steps as 1.

## 6. A 3D body (`-Subject body3d`)

Nothing should have changed here compared with the previous round.
