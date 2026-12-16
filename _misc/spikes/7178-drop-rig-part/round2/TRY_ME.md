# Try it: drag a part to a glowing target and build it (#7178, round 2)

Work folder: `<work>\7178_drop_part_v2\`
Nothing was seen in a window by the maker: this is the first live test. Everything was checked headless only.

## Start

From a PowerShell window in the work folder:

```
cd <work>\7178_drop_part_v2
powershell -NoProfile -ExecutionPolicy Bypass -File .\launch_user_window.ps1 -Backend opengl -Subject light -WithRig
```

Other starts (same script):
- `-Backend vulkan` instead of `opengl`, to compare the two.
- `-Subject heavy` (clothed biped), `-Subject apose` (A-posed female body), `-Subject sculpt` (the two sculpted arm meshes; the limb radius limit is set to 20 cm for you).
- `-WithRig` works with `-Subject light` only: the torso stand (spine and left arm) with the full light biped mesh and a right-arm socket (blue ring at the right shoulder).
- `-DryRun` prints what would start and starts nothing.

The script copies the blend to `session\` (the originals are never opened), uses its own settings folder, starts one separate Bforartists window, and returns. It never stops or touches another Bforartists or Blender process; close the window yourself. The log `logs\launch_user_<subject>.log` should show `DROP READY subject=... backend=...` after a second or two. The shelf at the bottom of the viewport holds the part "Part Arm" (under "Current File", and also under the custom library "Rig Parts"); the launcher cannot open the sidebar tab for you (the log says "could not open the Rig tab"): press N in the viewport and click the "Rig" tab yourself.

## Things to try

1. With `-WithRig`: drag the Arm part from the shelf over the blue ring at the right shoulder. The ring should turn bright with a double ring, and rings, a centre line and ghost bones should show along the right arm. Release: an arm (`Arm.R`) is built and parented to `spine_3`.
2. Drag over the left forearm of the light biped from the front, a 3/4 view and the top. Watch the rings, the yellow root marker, the joint dots and the ghost bones follow the mouse. The root should sit at the shoulder end.
3. Mouse wheel while dragging: arm (two-bone IK), chain with two elbows, chain with three elbows. The ghost bones should change with it; the status bar shows the variant.
4. F while dragging: the root jumps to the other end of the limb. F again flips back.
5. Drop, then Ctrl+Z: one step should take the whole part away (the build operator's undo step was checked headless; the drop itself, which ends the modal operator, was not). Or use "Remove Last Built Part" in the Rig tab (it restores the weights it changed and the mesh's old parent; it is greyed out after Ctrl+Z).
6. After building an arm, drag the part onto its wrist ring (`digit_root`): a second part is built on the first, parented to the hand bone.
7. `-Subject sculpt`: drag over the sculpted arms from several views (front, top, 3/4). Check where the root lands, and try F: the review found the root at the end with the larger cross-section in only 135 of 334 found drops on the 198k mesh and 108 of 233 on the 3k mesh, so expect to press F. The 198k-vertex arm needs about 21 s to bind on release; the interface waits.
8. `-Subject apose`: put the cursor on the arm itself, then on the shoulder pixel, and compare. On the shoulder pixel the finder often grabs the torso or a leg; on the arm the elbow lands about half an upper arm off in frontal views and the preview can still be green (the review's verdict is "not yet" for A-posed bodies; this is for looking, not for judging the build). After a drop on a bare body only the region around the new arm is bound: move the IK hand and the rest of the body should stay still. A second drop on that already bound body, away from a socket, is refused.
9. Drag over the chest, a leg junction or empty space: the marks turn orange and the status bar says why; a release builds nothing. Esc and the right button cancel; releasing over the shelf, sidebar, toolbar or header also builds nothing.
10. Try `-Backend opengl` and `-Backend vulkan`: look for missing lines, different line widths, flicker.

## What to look at

- Whether the preview follows the mouse smoothly. Searches over 20 ms (the heavy biped, the 198k arm) are throttled to the newest mouse position; say if it lags.
- Whether the shelf drag keeps the mouse until release, and whether the cursor (crosshair) and the status text come back to normal after a build, a cancel and a release outside.
- Whether the built bones are inside the mesh and the elbow is where you expect it; whether the part asset's own armature ever shows in the scene or outliner (it should not).
- In Pose Mode on a built arm: the #7179 buttons (Snap FK to IK, Snap IK to FK, Switch) in the Rig tab.
- The weights of the body near the new arm (Weight Paint): on the stand the torso should keep its weights; on a bare body only the region around the arm is weighted (a sculpted limb mesh is bound whole).
- In Pose Mode a drop leaves you in Pose Mode (with the new rig active).

Known rough spots (see FINDINGS): the view along the arm fails; the shoulder pixel of an A-posed body picks the wrong limb and the IK bends sideways there; the heavy biped seen from about 30 degrees above can show a green 1.38 m tube from the hand to the pelvis; no hand part yet; the drawing and both graphics backends are unchecked.
