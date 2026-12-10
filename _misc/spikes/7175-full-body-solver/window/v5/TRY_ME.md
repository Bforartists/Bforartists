# Puppet Pose, research prototype: try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. You can add extra "hands" (pins) to hold other parts while you pull.

## Start

Open PowerShell and run one of these (each starts one separate window; your own Bforartists is not touched):

```
<work>/window/v5\launch_user_window.ps1 -Rig plain
<work>/window/v5\launch_user_window.ps1 -Rig rigify
```

You get a fresh copy of the character (`v5_window\session\`), the armature in Pose Mode, the **Puppet Pose** tool selected (toolbar, top icon of the group), the sidebar tab **Puppet** open, solid shading. The text "Puppet Pose research prototype" is in the bottom left of the 3D view. With the Rigify file a popup says automatic Python execution was disabled: click **Continue Safely** (the tool does not need Rigify's own script). Auto key is **off**: nothing is keyed unless you switch it on in the Puppet tab.

## Keys (tool active, mouse over the 3D view, single plain keys)

| key | what |
|---|---|
| **Left mouse drag** on or near a joint | pull that joint (in the plane facing the view). Release = one undo step |
| **Esc** or **right mouse** during a drag | cancel, everything goes back exactly |
| **P** over a joint | PIN location on/off: hold this point where it is in the world (red dot) |
| **O** over a joint | PIN rotation on/off: hold its orientation in the world (red ring) |
| **L** over a joint | LOCK stop on/off: the pull does not pass this joint (blue filled square) |
| **J** over a joint | LOCK rotation on/off: this joint stays rigid (blue square outline) |
| **X** over a joint | clear everything on this joint |
| **C** | clear every pin and lock |
| **Ctrl+Z** | undo (pins and locks are not part of undo; they stay until you remove them) |

A joint can carry several markers. Pressing a key moves nothing. The same actions are in the **Puppet** sidebar tab (checkboxes for the joint you last touched, a list of all pins and locks with Remove, Clear all, **Reset pose to start**, solver choice Puppet / Old, Auto key). The status bar shows the keys too.

## Six things to try

1. **Hold the hips, pull an arm.** Hover the pelvis (`hips`), press **P**. Drag a wrist up and outward. Arm and shoulders follow, head and the other arm trail behind.
2. **Also pin the head.** Press **P** over the head joint, pull the wrist again: the back arches instead of the whole body swinging.
3. **Four anchors.** Press **P** on both wrists and both ankles, then drag the hips left, right, down: the body weight shifts between the four anchors.
4. **Lock the neck.** Pin both ankles, press **L** and **J** over `neck`, drag the hips sideways and down. The head now turns together with the chest (rigid) instead of lagging behind. For "the head keeps its orientation in the room" use **O** on the head instead.
5. **Rotation without position.** Press **O** over a wrist only. Drag the elbow: the hand keeps pointing the same way while the elbow moves.
6. **Undo and clean up.** Do two drags, press **Ctrl+Z** twice, start a drag and press **Esc**, remove one pin with **X**, press **C**, press **Reset pose to start** in the sidebar.

## Known rough edges

- Click-drag far from any joint (more than about 90 px) does nothing, and the tool uses the left click, so it does not select bones.
- Dragging a pinned joint moves its pin: the pin is placed again where you release.
- Pins and locks are not saved in the file and not undone by Ctrl+Z. Reset pose re-places the pins on the reset pose.
- Each mouse move takes about 30 to 80 ms to solve (the overlay shows it); the view follows the newest mouse position, so fast moves skip intermediate steps. Drags of body parts that cannot reach the target (pins in the way) end short of it.
- Rigify starts in FK (the test file is stored in IK; the copy is switched to FK rest). With the Rigify rig the limbs are written as found, nothing is flipped.
- Pins on end points (finger tip, toe tip, top of head) only support PIN location. Locks and PIN rotation are for real joints.
- Reset does not remove keys made with auto key (use Ctrl+Z for that). The tool is a prototype: if the window misbehaves, close it and start again.

## Reset

- **Reset pose to start** (sidebar) puts the character back; **C** removes pins and locks; Ctrl+Z steps back through drags.
- Close the window and run the start command again for a fresh copy. The originals are never opened.
