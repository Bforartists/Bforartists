# Puppet Pose (v5.1 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid. The same mouse position gives the same pose, and a pin or lock you add while you are pulling does not make the character jump.

## Start

PowerShell, one separate window per command (your own Bforartists is not touched, nothing is closed):

```
<work>/window/v5_1\launch_user_window.ps1 -Rig plain
<work>/window/v5_1\launch_user_window.ps1 -Rig rigify
```

You get a fresh copy of the character, in Pose Mode, the **Puppet Pose** tool selected (toolbar, top), the sidebar tab **Puppet** open. Rigify file: a popup says automatic Python execution is disabled: click **Continue Safely** (the tool does not need it). Auto key is **off**: nothing is keyed unless you switch it on in the Puppet tab.

## Keys (tool active, mouse over the 3D view, plain keys)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step |
| **Esc** / **right mouse** while dragging | cancel, everything goes back exactly |
| **P** over a joint | PIN location: hold this point in the room (red dot) |
| **O** over a joint | PIN rotation: hold its orientation (red ring) |
| **L** over a joint | LOCK stop: the pull does not pass this joint (blue filled square) |
| **J** over a joint | LOCK rotation: this joint does not bend (blue square outline) |
| **U** over a joint | LOCK joint = L and J together (filled square with outline). Pressed again: both off |
| **X** over a joint / **C** | clear this joint / clear everything |
| **Ctrl+Z** | undo (pins and locks stay) |

K would be the natural letter for "lock", but K is "insert keyframe menu" in Pose Mode of Bforartists, so **U** is used. The same switches are in the **Puppet** sidebar tab (checkboxes for the joint you last touched, list of all pins and locks, Clear all, **Reset pose to start**).

**While you hold the left button** the same keys work: P O L J U X C act on the joint under the cursor (a joint other than the one you pull wins). The joint holds exactly where it is at that moment. A pin on the joint you are pulling is placed where you release.

The overlay (bottom left) shows the last step time, the median and worst of the drag, and how many write rounds a step needed (1 on the plain rig, 2 to 4 on Rigify).

## Six things to try

1. **Hold the hips, pull an arm.** Hover the pelvis, press **P**, drag a wrist up and outward. The arm and shoulders follow, the rest trails. Then also **P** on the head and pull again: the back arches instead of the body swinging.
2. **Four anchors.** **P** on both wrists and both ankles, then drag the hips left, right, down: the weight shifts between the four anchors.
3. **Ball of the foot.** **P** on a toe joint (the ball of the foot), drag the hips up: the heel lifts, the ball stays on the spot.
4. **Lock the neck.** **P** on both ankles and the head, drag the hips sideways and look at the head. Then **U** over `neck`, same drag: the head turns together with the chest. Then clear it (**X** over the neck) and press **O** on the head instead: the head keeps its direction in the room and the neck bends.
5. **Shoulder, then elbow.** **P** on the upper arm (shoulder), drag the wrist around: the arm sweeps around the pinned shoulder. **X** on the shoulder, **P** on the elbow, drag the hand to place it.
6. **Change your mind while pulling.** Pull a wrist toward the head and keep the button down; press **P** (or **U**, **L**, **J**, **O**) while the cursor is within about 70 px of another joint, for example the head: it is pinned exactly where it is now, nothing jumps, and you keep pulling. The cursor decides which joint; if only the pulled joint is near, the switch is for that joint (a pin is placed where you release).

## Known to be rough

- A hand that is just out of reach stops up to about 5 mm short of the mouse.
- Rigify with the hips pinned and a hand pulled far beyond reach can shake.
- No floor: feet can go through the ground.
- Pins and locks are not saved in the file and not part of Ctrl+Z.
- FK mode only (Rigify starts in FK; the copy is switched to FK).
- A drag that starts more than about 90 px from every joint does nothing (the tool does not select bones).
- A pin on an end point (finger tip, toe tip, head top) only supports PIN location.
- With the neck locked (U) and the head pinned, dragging the chest hardly moves anything: nothing is left that can bend.
- Mouse targets farther than 2.5 character heights from the joint are shortened (protects against a long freeze when the view is almost edge-on to the drag plane).

## Reset

**Reset pose to start** (sidebar) puts the character back (a pin that is on follows it); **C** removes all pins and locks; Ctrl+Z steps back (also through a reset). Close the window and run the start command again for a fresh copy; the original files are never opened.
