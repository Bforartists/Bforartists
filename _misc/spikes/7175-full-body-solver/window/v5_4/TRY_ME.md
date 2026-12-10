# Puppet Pose (v5.4 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid.

## Start

PowerShell, one separate window per command (your own Bforartists is not touched, nothing is closed, no time limit):

```
<work>/window/v5_4\launch_user_window.ps1 -Rig plain
<work>/window/v5_4\launch_user_window.ps1 -Rig rigify
```

Any other prepared file (a map json, or `-Map auto` for a plain bone chain); label and notes show in the overlay title:

```
launch_user_window.ps1 -Blend <path>\rig.blend -Map <path>\map.json [-Armature "name"] [-Label "short text"]
launch_user_window.ps1 -Launch <path>\launch.json     (keys: blend, map, armature, label, notes, fk_start)
```

You get a fresh copy of the character (in `session\`), in Pose Mode, the **Puppet Pose** tool selected, the sidebar tab **Puppet** open. Rigify file: a popup says automatic Python execution is disabled: click **Continue Safely**. Auto key is **off**.

## Keys (tool active, mouse over the 3D view, plain keys)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step. Esc / right mouse = cancel |
| **P** / **O** over a joint | PIN location (red dot) / PIN rotation (red ring). Each is **one undo step** |
| **L** / **J** / **U** over a joint | LOCK stop / LOCK rotation / LOCK joint (pressed again: off) |
| **X** over a joint / **C** | clear this joint / clear everything (each one undo step) |
| **Ctrl+Z** / **Ctrl+Shift+Z** | undo / redo: the pose **and the pins and locks** go back together |

Sidebar tab **Puppet**: the switches of the last joint you touched, **Clear all** and **Reset pose to start** (now above the pin list, so they no longer slide off the panel), the pin list, the **Solver** rows (Rigid / Hang / Room, step budget, release cap), and the new checkbox **Hide rig bones while the tool is active**.

## What changed in v5.4 (after your first session)

- **Feet after Ctrl+Z.** The pins used to stay where they were when a drag was undone, so the next drag pulled the foot to the stale pin (measured 135 to 250 mm). Pins now travel with undo and redo (stored on the armature object). After Ctrl+Z the state is exactly what it was before the undone drag, pose and pins (0.0 mm in the tests, both rigs).
- **Back to normal posing.** While the Puppet Pose tool is active, the rig's own bones (and the unused meta-rig) are hidden. Pick any other tool in the toolbar (Move, Rotate, Select Box ...) and they come back within a fraction of a second: the normal Rigify controls and bones can be selected and moved as always. The puppet dots are not drawn while another tool is active. Pick **Puppet Pose** again: the bones hide, the pose you made by hand is read from the rig (no stale pose), pins and locks are still there; a pinned joint that was moved meanwhile takes its pin along (the overlay says so). Uncheck **Hide rig bones while the tool is active** to see both at once. Leaving Pose Mode also gives the bones back.
- **Rigify pin offset.** A pin could sit 5 to 170 mm from where the rig shows the joint, because the tool read the rig through clamped joint angles (after an undo or a hand edit). Fixed: pins are taken from the rig as it is shown, and the rig is read unclamped. Marker, pin and rig joint agree to 0.0 mm on six joints, and the feet no longer jump on the first drag.
- Unchanged from v5.3: Free arm when hips move (Rigid / Hang / Room), Release cap, the "settling" line, the keys.

## Known to be rough

Rigify: knee drags do not bend the knee well; around a pinned elbow the arm cannot reach every point and lags up to 250 ms. Plain: head pulled down with hips pinned can twitch for 0.15 s after you stop; knee drags stop 4 to 13 mm short. A far flick released at once can jump (the release is capped at 250 ms). Moving the Rigify **hips** control by hand (not **torso**) stretches the spine in a way the puppet cannot read: the next drag starts up to 150 mm off; use **torso**.
