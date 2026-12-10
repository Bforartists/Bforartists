# Puppet Pose (v5.5 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid.

## Start

PowerShell, one separate window per command (your own Bforartists is not touched, nothing is closed, no time limit). The folder can be anywhere, also with spaces in its name:

```
<work>/window/v5_5\launch_user_window.ps1 -Rig plain
<work>/window/v5_5\launch_user_window.ps1 -Rig rigify        (new map: reads the ORG bones)
<work>/window/v5_5\launch_user_window.ps1 -Rig rigify_def    (the v5.4 map, deform bones, if the new one misbehaves)
```

Any other prepared file:

```
launch_user_window.ps1 -Blend <path>\rig.blend -Map <path>\map.json [-Armature "name"] [-Label "short text"]
launch_user_window.ps1 -Launch <path>\launch.json     (keys: blend, map, armature, label, notes, fk_start, default_pins)
```

`"default_pins": true` in a launch file starts with the map's own default pins (quadruped: the four paws). Add `-DryRun` to only print what would start.

You get a fresh copy of the character (in `session\`), in Pose Mode, the **Puppet Pose** tool selected, the sidebar tab **Puppet** open. Rigify file: a popup says automatic Python execution is disabled: click **Continue Safely**. Auto key is **off**.

## Keys (tool active, mouse over the 3D view, plain keys)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step. Esc / right mouse = cancel |
| **P** / **O** over a joint | PIN location (red dot) / PIN rotation (red ring). Each is one undo step |
| **L** / **J** / **U** over a joint | LOCK stop / LOCK rotation / LOCK joint (pressed again: off) |
| **X** over a joint / **C** | clear this joint / clear everything (each one undo step) |
| **Ctrl+Z** / **Ctrl+Shift+Z** | undo / redo: the pose **and the pins and locks** go back together |

Sidebar tab **Puppet**: a **Notes** box (all notes of a launch file, wrapped), the switches of the last joint you touched, the Solver rows, **Clear all** and **Reset pose to start**, the pin list (a pin that is away from its joint says "AWAY n mm"), and the checkbox **Hide rig bones** (while the tool is active).

## What is new in v5.5 (after the review of v5.4)

- **Rigify no longer freezes or snaps.** If a limb of the rig was posed past the tool's limits (an arm far back, a deep crouch), v5.4 could do nothing at all on the next drag, or snap other limbs by up to 123 mm. Fixed: a 10 mm drag moves 10 mm, and a limb you posed past the limits is left as you posed it.
- **Pinned hands and feet no longer jump on the first frame** when the spine or a leg is stretched (they jumped up to 150 mm).
- **A pin holds the place where you planted it.** If you move the body by hand while the feet are pinned (Move tool, G, N panel), the feet pins stay where they were planted. The pin dot is drawn where the pin holds, with a thin red line to the joint, and the pin list says "AWAY n mm". The next drag pulls the foot gently back (at most 6 mm of the pin's place per mouse move), not in one jump. Press **X** over the joint to drop that pin instead. A pin follows its joint only when you moved **that limb** yourself (turned the leg control, moved the foot IK control): then it is planted again where the joint is now. The overlay says which of the two happened.
- **No extra undo step any more** when you go back to the tool. Ctrl+Z after that no longer brings back old pins (v5.4: a 128 to 505 mm yank).
- **Frame change with animation:** pins are planted again where the character is on the new frame (v5.4 pulled a foot 158 mm to the other frame's place and keyed it).
- **File > Revert / Open:** pins keep following undo after a revert. Opening another file switches the tool off in that file, and nothing there is hidden or shown by name.
- **The hidden meta-rig comes back** after Ctrl+Z when the tool is not active, and is never saved hidden (the file is written with everything shown; the tool hides again a moment later).
- Shorter sidebar labels, the line of an undone drag disappears, all launch notes are readable (sidebar), the launcher works from a folder with spaces.

## Known to be rough

- An away pin is pulled back while you drag something else, so a planted foot may creep back during the first moves of a drag. Drag a little, or press X on the pin to drop it.
- Moving the Rigify **hips** control by hand stretches the spine in a way the puppet cannot read (the red "could not follow" line then shows a large number although the drag is right); use **torso**.
- Rigify: knee drags do not bend the knee well; around a pinned elbow the arm lags up to 250 ms. Plain: head pulled down with hips pinned can twitch for 0.15 s; knee drags stop 4 to 13 mm short. A far flick released at once can jump (release is capped at 250 ms).
- The new Rigify map (ORG bones) measured the same as the old one in most cases and slightly worse in one (see the report); `-Rig rigify_def` gives the old one.
- Not tested in a real window: the drawing of the pin marker and its line, the sidebar Notes box, the launcher start.

## Leave the tool, get the normal rig back

Pick any other tool in the toolbar (Move, Rotate, Select Box ...): within a fifth of a second the rig's own bones and the meta-rig are shown again and the normal controls can be selected and posed. Leaving Pose Mode does the same. Saving the file also shows everything. Pick **Puppet Pose** again to continue (pins and locks are still there). To stop using the tool, close its window; it never touches other Bforartists windows.
