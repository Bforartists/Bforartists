# Quick Bendy Bone prototype (#7292): try it by hand

A small add-on that turns a chain of plain bones into bendy bones with head and tail controls. It is a prototype to judge the recipe and the feel before the C++ version.
Nothing is installed: the launcher starts a separate Bforartists window with its own settings and loads the add-on from this folder.

## Start (PowerShell, in this folder)

```
.\launch_user_window.ps1 -File tentacle      a 1.5 m tentacle, 6 plain bones, mesh bound by automatic weights
.\launch_user_window.ps1 -File tail          a fluffy tail, 5 bones
.\launch_user_window.ps1 -File snake         a coiled snake, 14 bones (seen from above)
.\launch_user_window.ps1 -File arms          a mirrored pair of arms (X-mirror is on: the left arm is selected, the right one follows)
.\launch_user_window.ps1 -File s12           an S-shaped chain of 12 bones with a tube
.\launch_user_window.ps1 -File <your.blend>  a file of your own with an armature and its mesh
.\launch_user_window.ps1 -File tentacle -DryRun    only prints what it would start
```

The window opens in Armature Edit Mode with the chain selected and the sidebar on the Item tab. It works on a copy of the file (in `session\`), never on the original. Close the window yourself when you are done.
Keys in the Bforartists keymap: Ctrl+W moves and Ctrl+E turns at once (plain W and E only pick the Move and Rotate tools, then you drag the gizmo); I inserts a key; G is Circle Select, not move.

## Before you start

- Use the menus, the redo panel and the keyboard between a conversion and Ctrl+Z. Ctrl+Z and Ctrl+Shift+Z after the tool work when the tool is called from the interface (in the window runs they did every time, see `FINDINGS.md`).
  An early crash came from a test script that called the tool without an undo step; do not call it from the Python console and then undo.
- The redo panel (bottom left of the 3D view, click its title to open it) is there only right after the tool ran. As soon as you do anything else it is gone. To change an option later, press Ctrl+Z back to the plain chain and run the tool again.
- Meshes in the files are small test meshes; the bones were made from their centre lines.

## Things to test

1. Armature menu > Quick Bendy Bone (end of the menu, with an icon). With the whole chain selected the chain becomes ONE bendy bone with a green ring control at each end. You end in Pose Mode.
2. Open the redo panel and change Units: One, Per Bone, Number (then Unit Count). Which one feels right for a tentacle? For an arm? Each change redoes the tool, results never stack.
   Also try Segments (Auto, or a number), Handle Type, Ease In / Ease Out and Follow Chain Curve (on by default: on a curved chain with few units the bendy bone should sit on the old chain; switch it off to see the old look).
   Switch Stretch off or Keep Volume on here too, and Keep Weights off to see the mesh stop following. Do these now, before you pull anything.
3. Ctrl+Z, then Ctrl+Shift+Z: the plain chain comes back and the converted rig returns. Is that what you expect?
4. Pose Mode: click a green control ring, move it (Ctrl+W, or the Move tool's gizmo) and turn it (Ctrl+E). The tentacle should bend smoothly and stretch like a rubber hose. Pull a middle control (use Units: Number 3 or Per Bone to have some). Does the bend look right? Does the mesh follow?
5. Sidebar (Item tab), a bendy bone active: Segments, Ease In and Ease Out of the active bendy bone. Select several bendy bones, make one active, set its values, press Copy to Selected: all selected bendy bones get the same values (one undo step).
6. Grow: in Edit Mode or Pose Mode with a plain bone (or a control) active, Armature menu or Pose menu > Grow Bendy Bone: a new unit grows from the tail and shares the control. Press it again to chain more units.
7. Remove: Armature menu or Pose menu > Remove Quick Bendy Bone, or the Remove button in the sidebar. Rule: a unit goes back to a plain bone when its bendy bone is selected, or when both of its controls are selected. One control alone does nothing (it says so).
   Right after the conversion everything new is selected, so Remove takes the whole result back. The mesh stays bound.
8. Keys: start the file again with the launcher first (after steps 6 and 7 the chain is no longer the original one). Before converting, in Pose Mode on the plain chain, turn a few bones and press I on frame 1, change frame, turn them again and press I (a few frames). Go back to Edit Mode, select the chain, run the tool with Units: Per Bone: the animation plays on the controls. The shape differs a little (a few centimetres on these files): the joints are smooth now, and each control also carries the turn of the bone after it. On a curved chain the moved keys become one key per frame.
   Press Ctrl+Z, then run it with Units: One: the tool warns in its report line that the keys of the merged bones are lost. Keys follow only with one unit per old bone.
9. `arms` file: convert the left arm only in Edit Mode; the right arm converts too, mirrored, names ending `.L` and `.R`. In Pose Mode, with X-Mirror on (Pose Options), press Ctrl+Z back to the plain arms first, then select one arm and run Quick Bendy Bone from the Pose menu (a second Convert on converted bones is refused).
10. `snake` or `s12` with Units: One and then Units: Number 4: where does a single bendy bone stop being enough?
11. Does the Armature menu entry sit where you would look for it? (It is at the end of the menu in the prototype.) Anything that feels wrong: where would you expect a control, how long should it be, what should it be called?

## What to look for

- Does the bend look right with the Tangent handle type? Absolute and Automatic measured worse.
- Is the first result already sensible without touching the redo panel?
- Is Pose Mode the right place to land after the tool?
- Is "one unit per bone" the right thing to start from when the chain is keyed?
- Follow Chain Curve: it makes the drawn bendy bone sit closer to the old chain, but some poses get a little worse and some better. Is it a look you want on by default?

## Known limits

- Keys follow only with Units: Per Bone (one unit per old bone). With fewer, longer units the keys of the merged bones are lost; the report says which bones. Scale keys, modifiers on sampled curves and keys on other properties of a replaced bone are not moved either (a warning says so).
- Bones that hang on the old chain follow the control at their joint; on a keyed chain such a bone also turns with the next bone's keys (32 degrees in one test).
- Moved keys are exact on whole frames. Between frames, and on curved chains (one linear key per frame, Euler bones become quaternion), the motion differs slightly. Remove after a keyed conversion loses the moved keys (a warning says so; Ctrl+Z brings them back).
- Follow Chain Curve only fits units where a single curve can follow the old chain; a one-unit tentacle or S chain is not fitted.
- A coil (the snake) cannot be followed by one or two bendy bones; use one unit per bone there.
- Constraints and drivers that point at the old bones are not moved (a warning says so). Only the active action is looked at.
- The tool needs the chain's bones to be connected (or end to end); bones with a gap are separate chains.
- The menu entries sit at the end of the Armature and Pose menus; a real version would put them next to Fill and Subdivide.
- Tested on Blender 5.4 only. Not tested: Rigify rigs, two armatures sharing a mesh, a mesh in Edit Mode while converting.
