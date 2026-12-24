# Try it: armature assets in Edit Mode, and the bend point wizard (#7382)

Each line starts one Bforartists window of its own (private settings folder) on a working copy of a test file, with the add-on and the changed interface script loaded from this folder. Nothing is installed, the repository and the build are not changed, and no other Bforartists or Blender window is touched. Close the window yourself when you are done.

## Start lines (copy one, paste, press Enter)

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject start
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject start
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzarm
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzarm
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzhindleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzhindleg
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wztail
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wztail
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzwing
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzwing
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzneck
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzneck
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject wzinsect
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject wzinsect
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject robot
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject robot
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend opengl -Subject bones
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7382_asset_entry\launch_user_window.ps1 -Backend vulkan -Subject bones
```

## 1. Build a limb in Edit Mode (`-Subject start`)

1. **Add > Armature > Armature Assets** (Shift+A in the viewport). A small armature appears in Edit Mode and the shelf at the bottom shows Arm, Leg and Spine.
2. Drag **Arm** onto the biped's forearm and release. It builds into that armature. You stay in Edit Mode, the new bones selected, the starter bone gone.
3. Press **Ctrl+Z** once: the whole arm is gone, you are still in Edit Mode. Ctrl+Shift+Z brings it back.
4. Look at the mode list (top left): **Asset Edit Mode** sits under Edit Mode. Choose it, then choose Object Mode: it ends, what you set is kept.
5. In Object and Pose Mode the shelf is the usual one, with no armature assets in it.
6. Try the display options: the small popover next to the Overlays dropdown (Edit Mode).
7. **Adjust, two places to compare.** Build a limb and click one of its bones, so that it is the active bone:
   - **Adjust** in the tool settings bar, the thin bar at the top right of the viewport beside **Options**;
   - **Adjust Armature Asset** in the sidebar (N), tab **Rig**, panel **Adjust**. The same is in the tool shelf, tab **Rig**, as **Asset** under **Adjust**, and in the **Armature** menu under **Armature Asset**.
   Esc leaves the adjust mode without a change. Please say which of the two places you would keep.

## 2. The wizard (`-Subject wzarm` and the other `wz` subjects)

1. Choose **Asset Edit Mode** in the mode list. The armature is no asset yet, so the wizard starts.
2. Pick a picture (Arm for wzarm; Leg for wzleg and wzhindleg; Tail for wztail; Chain for wzwing, wzneck, wzinsect).
3. The wizard has five steps. For each joint a proposal is lit: **Next** (or Enter), or click where it really bends. `wzhindleg` has five joints: add a bend with **+**.
4. **Try it:** drag a joint around. Release puts it back.
5. **Next**, look at where it attaches, **Next**, type a name, **Save Armature Asset** (or Enter).
6. **Test** in the tool settings bar: hover a limb of another model (Add > Mesh, or append one), click. An arm, leg or tail builds there. A chain asset (wing, neck, insect) has no matching part on a person and opens the adjust mode, often with a useless fit: press Cancel.
7. **Start the wizard again** on the same armature: **Armature** (or Object, Pose) menu, **Armature Asset > Armature Asset Wizard**, or **Wizard** in the tool shelf, tab **Rig** (after **Done**).
8. One limb per asset: if the armature has more than the limb you clicked, the wizard says how many bones will be saved with it.

## 3. The guesses that come with a turned root end (`-Subject bones`, `-Subject robot`)

Add an armature asset armature (step 1 above), drag **Arm** onto the skeleton arm, also from near the hand: the shoulder is now the upper end. The adjust header says when an answer was turned over, and **F** (Flip root end) while dragging turns it back.

## 4. Your own library and the Asset Browser (optional)

1. Save an asset (step 2) and leave with **Done**. In the sidebar (N), tab **Rig**, panel **Asset Edit Mode**, choose an empty folder of yours at **Asset library**, then **Save to Library**.
2. The folder is now an asset library of these windows ("Rig Kit User Assets"; private settings). To try an ordinary one, add any other folder in **Edit > Preferences > File Paths** and copy the saved .blend into it.
3. In Armature Edit Mode the shelf shows the asset. The small button left of **All** at the shelf picks the library.
4. In an Asset Browser editor the asset shows with its picture and tag. A drag into the viewport does **not** fit it: in Object Mode it lands as a plain armature, in Edit Mode it is refused.

## What to look for

- Is it clear at each wizard step what you are asked to do?
- Do the bones that light up make sense as "this turns here"?
- Is the shelf where you expected it, and missing where you expected that?
- Does the drop ever leave you in a mode you did not expect?
