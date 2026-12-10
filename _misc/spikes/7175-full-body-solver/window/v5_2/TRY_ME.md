# Puppet Pose (v5.2 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid.

## Start

PowerShell, one separate window per command (your own Bforartists is not touched, nothing is closed, no time limit):

```
<work>/window/v5_2\launch_user_window.ps1 -Rig plain
<work>/window/v5_2\launch_user_window.ps1 -Rig rigify
```

You get a fresh copy of the character (in `session\`), in Pose Mode, the **Puppet Pose** tool selected (toolbar), the sidebar tab **Puppet** open. Rigify file: a popup says automatic Python execution is disabled: click **Continue Safely**. Auto key is **off**.

## Keys (tool active, mouse over the 3D view, plain keys; unchanged from v5.1)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step |
| **Esc** / **right mouse** while dragging | cancel, everything goes back exactly (also while the pose is still "settling") |
| **P** / **O** over a joint | PIN location (red dot) / PIN rotation (red ring) |
| **L** / **J** / **U** over a joint | LOCK stop / LOCK rotation / LOCK joint (both; pressed again: both off) |
| **X** over a joint / **C** | clear this joint / clear everything |
| **Ctrl+Z** | undo (pins and locks stay) |

The same keys work while you hold the button (on the joint under the cursor; the pulled joint itself gets its pin where you release). Sidebar tab **Puppet**: the switches of the last joint you touched, the list of pins, **Clear all**, **Reset pose to start**, and two new rows under **Solver**: **Arms ride with the chest** and **Step budget (ms)** (25 ms plain, 35 ms Rigify; less = smaller, more frequent frames; applies from the next drag).

## What changed for your hand

- The same mouse point gives the same pose, also after a detour (in nearly all cases).
- Switching a pin or lock on while you pull does not shove the body: the joint holds where it is. A pin placed in mid-drag no longer becomes the new "rest": move the mouse back and the body comes back as far as the pin allows.
- A fast flick is followed over a few frames instead of freezing: the overlay says **settling** (yellow) while the pose is still on its way, then it stops by itself. A 600 mm flick takes about half a second to arrive. Releasing early finishes the move at once.
- Free arms and the head ride with the chest when you drag the hips or chest (untick the box to get the old behaviour: they stay in the room).
- If the rig cannot follow the solver (a constraint overrides a control), a **red line** after the release names the joint and the gap in mm.

## Six things to try

1. **Hold the hips, pull an arm.** **P** over the pelvis, drag a wrist up and outward. Then **P** on the head and pull again: the back arches.
2. **Four anchors.** **P** on both wrists and both ankles, drag the hips left, right, down.
3. **Ball of the foot.** **P** on a toe joint, drag the hips up: the heel lifts, the ball stays.
4. **Lock the neck.** **P** on both ankles and the head, drag the hips sideways. Then **U** over `neck`, same drag. Then **X** on the neck and **O** on the head.
5. **Shoulder, then elbow.** **P** on the upper arm, drag the wrist around. **X** on the shoulder, **P** on the elbow, place the hand.
6. **Change your mind while pulling.** Pull a wrist toward the head, keep the button down, press **P** (or **U**, **L**, **J**, **O**) near another joint: it holds where it is now, you keep pulling. Switching a pin OFF mid-drag lets that joint settle towards its natural place (about 10 mm).

## Known to be rough (from the kit's own report)

- Pops remain in about 2.5-3 % of erratic moves, mostly when the target is far out of reach or 4 pins are set.
- Rigify: dragging the knee kicks the leg straight (the knee does not bend).
- The hand stays 1-3 % short of far targets (more than 100 mm out of reach), and a hand just out of reach stops a few mm short.
- Dragging an elbow now moves the shoulder a little.
- Switching a Rigify hips pin while the mouse is still moves the body 10-25 mm once.
- No floor: feet can go through the ground. Pins and locks are not saved in the file and not part of Ctrl+Z. FK only.
- Mouse targets farther than 2.5 character heights are shortened; releasing in the middle of a very far flick can take up to about 2 s to finish.
- The **Old** solver choice works but is not budgeted (no settling, steps can be slower).
- A drag that starts more than about 90 px from every joint does nothing.

**Reset pose to start** (sidebar) puts the character back; Ctrl+Z steps back (also through a reset). Close the window and run the command again for a fresh copy; the original files are never opened.
