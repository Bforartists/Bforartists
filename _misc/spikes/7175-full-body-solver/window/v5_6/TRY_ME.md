# Puppet Pose (v5.6 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid.

## How to start

Open a PowerShell window (one separate window for each command; your own Bforartists is not touched and nothing is closed). The folder can be anywhere, also with spaces in its name.

```
<work>/window/v5_6\launch_user_window.ps1 -Rig plain
<work>/window/v5_6\launch_user_window.ps1 -Rig rigify
<work>/window/v5_6\launch_user_window.ps1 -Launch <work>/variety\arp\launch.json
```

- `-Rig plain` is the plain biped, `-Rig rigify` the Rigify light biped.
- `-Launch <file>` starts any prepared character from its launch file (also `rigcreator`, `mixamo`, `cloudrig`, `tube`, `quadruped` in the same `variety` folder, each with its own `launch.json`). A launch file can carry notes for the animator; they are shown in the sidebar (see below).
- `-DryRun` on any of them only prints what would start. It copies nothing and opens nothing.
- `-Rig rigify_def` is the older Rigify map, only if the normal one misbehaves.

You get a fresh copy of the character (in the `session` folder of v5_6_window; your original file is never opened), in Pose Mode, with the **Puppet Pose** tool selected and the sidebar tab **Puppet** open. A Rigify file shows a popup that automatic Python execution is disabled: click **Continue Safely**. Auto key is **off**. The launcher puts your PowerShell session back the way it was after it started the window, so you can start your own Bforartists from the same console afterwards.

## Keys (tool active, mouse over the 3D view, plain keys)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step. Esc / right mouse = cancel |
| **P** / **O** over a joint | PIN location (red dot) / PIN rotation (red ring). Each is one undo step |
| **L** / **J** / **U** over a joint | LOCK stop / LOCK rotation / LOCK joint (pressed again: off) |
| **X** over a joint / **C** | clear this joint / clear everything (each one undo step) |
| **Ctrl+Z** / **Ctrl+Shift+Z** | undo / redo: the pose **and the pins and locks** go back together |

Sidebar tab **Puppet**, from the top: the switches of the last joint you touched, the Solver rows, **Clear all** and **Reset pose to start**, the pin list, and last of all the **Notes** box of a launch file. A long note (more than 8 lines) starts folded: click its checkbox to read it.

## The rule for pins and locks (new in v5.6)

Pins and locks only hold while you use the Puppet Pose tool. Outside it you can pose with the normal rig controls as you like (move the body, turn the hips, roll a heel, change the frame, move the whole character), and when you come back to the tool the puppet, the pins and the locks sit where the rig is now.

So no pin ever holds "away" from its joint and nothing is pulled back: the first press after anything changed outside the tool plants every pin on its joint again (the green message line says so). Undo and redo of the tool's own drags still bring the pins back together with the pose.

## What the colours mean

- Yellow dot: the joint under the mouse. White dots: the other joints. Dark grey lines: the puppet skeleton. Orange line and cross: the drag you are making.
- **Red dot**: PIN location (this point is held in place). **Red ring**: PIN rotation (this orientation is held).
- **Blue filled square**: LOCK stop (influence does not pass this joint). **Blue square outline**: LOCK rotation (the joint stays rigid).
- **Thick blue bone segment**: the bone that starts at a locked joint (it runs from that joint to its child joint; a joint with several children shows one segment each). **Thick red bone segment**: the bone that starts at a joint with PIN rotation. A joint at the end of a chain (no child) shows only its marker. A location pin is only a dot.
- Green text: what you just did or what the tool did for you. Red text: the rig could not follow the solver on some joints (the joint names and millimetres are listed), or "release stopped early". A red **"overlay error"** at the bottom left means the drawing code broke: tell me and send the console text.

## Known rough edges

- **Rigify IK feet:** pin an IK foot with both **P** and **O**. With P only, a foot on a stretched leg slides (up to 69 mm for a leg stretched 150 mm) while the hips move.
- **Chest pull does not bend the waist yet.** Pulling the chest moves it, but the lower spine does not bend to help.
- **A knee drag swings a straight leg.** Dragging the knee of a fully straight leg turns the whole leg instead of bending the knee (Rigify: knee drags also do not bend well).
- **A rig pose past the map's limits can make the first move miss.** If you posed a limb further than the tool's limits (an arm far back, a deep crouch, a chest twisted by hand more than about 30 degrees), the dragged joint can fall a few centimetres short of the mouse; the pose you made is left as it is. Soft limits are planned.
- Moving the Rigify **hips** control by hand stretches the spine in a way the puppet cannot read; the red "could not follow" line then shows a number although the drag is right. Use **torso**.
- Plain: head pulled down with hips pinned can twitch for 0.15 s; knee drags stop 4 to 13 mm short. A far flick released at once can jump (release is capped at 250 ms).
- Pins are re-planted at the next press, at tool re-entry, after Ctrl+Z / Ctrl+Shift+Z and after a frame change. If you change the rig with the sidebar or the N panel while the tool stays active, the pin dots can stay in the old place until your next press.
- Save: the file is always written with the rig and the meta-rig shown; the tool hides them again a moment later. Whether the session then counts as unsaved could not be tested outside a window.
- Not tested in a real window: the drawing of the tints and markers, the sidebar layout, the launcher start (only headless and with stand-ins).

## Leave the tool, get the normal rig back

Pick any other tool in the toolbar (Move, Rotate, Select Box ...): within a fifth of a second the rig's own bones and the meta-rig are shown again and the normal controls can be selected and posed. Leaving Pose Mode does the same. Saving the file also shows everything. Pick **Puppet Pose** again to continue; the pins and locks are still there and are planted on the joints as the rig is then. To stop completely, close the window; the launcher never touches other Bforartists windows.
