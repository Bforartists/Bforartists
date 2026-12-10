# Puppet Pose (v5.3 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid.

## Start

PowerShell, one separate window per command (your own Bforartists is not touched, nothing is closed, no time limit):

```
<work>/window/v5_3\launch_user_window.ps1 -Rig plain
<work>/window/v5_3\launch_user_window.ps1 -Rig rigify
```

You get a fresh copy of the character (in `session\`), in Pose Mode, the **Puppet Pose** tool selected (toolbar), the sidebar tab **Puppet** open. Rigify file: a popup says automatic Python execution is disabled: click **Continue Safely**. Auto key is **off**.

## Keys (tool active, mouse over the 3D view, plain keys; unchanged from v5.2)

| key | what |
|---|---|
| **Left drag** on or near a joint | pull that joint. Release = one undo step |
| **Esc** / **right mouse** while dragging | cancel, everything goes back exactly (also while the pose is still "settling" or a pin is fading out) |
| **P** / **O** over a joint | PIN location (red dot) / PIN rotation (red ring) |
| **L** / **J** / **U** over a joint | LOCK stop / LOCK rotation / LOCK joint (both; pressed again: both off) |
| **X** over a joint / **C** | clear this joint / clear everything |
| **Ctrl+Z** | undo (pins and locks stay) |

The same keys work while you hold the button (on the joint under the cursor; the pulled joint itself gets its pin where you release). Sidebar tab **Puppet**: the switches of the last joint you touched, the list of pins, **Clear all**, **Reset pose to start**, and under **Solver**: one row **Free arm when hips move** with three buttons **Rigid / Hang / Room** (see below), **Step budget (ms)** (25 ms plain, 35 ms Rigify) and the new **Release cap (ms)**. These rows apply from the next drag and are greyed while you hold the button.

## What changed for your hand

- **No more stall.** A fast hand path is followed frame by frame. The yellow **settling** line shows only when the pose is really on its way: after a big flick, or while a pin you switched off fades out. Measured in a real window: a 600 mm flick has arrived after about a quarter of a second (v5.2: half a second to 0.7 s).
- **What you see at rest is what you get on release.** When the mouse stops for a moment the tool finishes the solve (a "polish" step), so letting go after a short rest no longer shifts the pose. Letting go while still moving can (see the rough list).
- **Free arm when hips move: Rigid / Hang / Room.** Drag the hips 300 mm sideways with the left hand pinned and look at the free right hand. **Rigid** (default): the arm turns with the chest as if glued to it, a sideways arm can swing up by about half a metre (+529 mm in the kit test on the plain rig). **Hang**: the shoulder goes along, the rest of the arm hangs where it was (+106 mm). **Room**: the arm stays in the room, only the head follows the chest (+27 mm). In my window test, where the mouse path is flattened into the screen plane and the hips travel about 245 mm, I measured +399 / +115 / +32 mm on the plain rig and +445 / +162 / +65 mm on Rigify. The head always follows the chest.
- **A pin switched off while you pull eases out** instead of jumping: the joint moves on over about 35 solving steps, in the window about one second (not half a second), with **settling** shown. Esc / right mouse / Ctrl+Z still bring everything back exactly during that time.
- **A rotation pin (O) switched on while you pull** holds the orientation the joint had at that moment (it moved 0.0-0.1 mm in my test).
- **The Old solver** now runs through the same path (no budget, never "settling"); the choice still works.
- **Release stopped early.** Letting go does the last solve, at most 250 ms. If that was not enough (a very far flick, released at once) a red line says "release stopped early (250 ms cap): the pose is the best so far".
- If the rig cannot follow the solver, a **red line** after the release names the joint and the gap in mm (as before).

## Six things to try

1. **Hold the hips, pull an arm.** **P** over the pelvis, drag a wrist up and outward. Then **P** on the head and pull again: the back arches.
2. **Four anchors.** **P** on both wrists and both ankles, drag the hips left, right, down.
3. **Place the elbow, then the hand.** **P** and **O** on both ankles, drag an elbow up, **P** on it, then move the wrist in quick circles around it: the hand keeps up.
4. **Hips sideways, three arms.** **P** on the left wrist, choose **Rigid**, drag the hips sideways, **Ctrl+Z**, choose **Hang**, again, then **Room**. Watch the right arm.
5. **Change your mind while pulling.** Pull a wrist, keep the button down, press **P** (or **U**, **L**, **J**, **O**) near another joint: it holds where it is now. Then pin the hips first and press **X** over them while pulling: the hips ease away and the overlay says settling.
6. **Flick and let go.** Throw a wrist 600 mm away in one move, wait a moment, release. Then do it again and release at once. Try **Esc** while it is still moving.

## Known to be rough (from my own window runs and the kit's report)

- **Plain rig, head top dragged down and forward with hips and both feet pinned:** the shown pose can be up to about 0.2 s behind the hand on the hardest stretch (measured 177-234 ms worst case, 20-60 ms typical), within about 10-25 mm of the mouse. Placing an elbow, then moving the hand around it, is fast (35 ms at most). Rigify: 95 ms at most in the head task; in the hand-around-the-elbow task the Rigify arm cannot reach those points (about 100 mm off) and lags up to 250 ms.
- A hand that moves 60-150 mm in one mouse event is followed in about 100-170 ms (more than 100 ms for the biggest jumps); a 600 mm flick shows 100-150 mm jumps per frame for 4-5 frames.
- An arm near full extension swings its elbow 40-70 mm for 2.5 mm of extra reach (geometry, not fixed).
- Rigify: knee drags do not bend the knee well (not fixed). Plain: knee drags stop 4-13 mm short and move the hips 118-185 mm (not fixed; a softer-hips variant helps plain but adds pops on Rigify, left off).
- Out of reach, releasing right after a flick can jump (the release does the remaining solve, capped at 250 ms). A pin released far out of reach relaxes over about a second, on Rigify in single steps of up to a few hundred mm in the worst case.
- **Settle twitch (plain).** With the head pulled down and the hips pinned, the head keeps nodding for about 0.15 s after the mouse stops (up to about 100 mm). Letting go while the mouse still moves can jump the same amount. Rest the mouse a moment before releasing.
- **Wrist flip (plain).** Moving the hand around a pinned elbow (try-item 3) can flip the wrist 30-45 mm in single frames.
- **After unpinning while pulling**, the body drifts on for a bit over a second after the mouse stops; releasing during that time lands the rest at once.
- A chest pulled forward stays upright over bent knees; it does not bend at the waist. Rigify pins can sit at a constant offset of 20-50 mm from the marker.
- With four or more pins the **Clear all** and **Reset pose to start** buttons can slide off the bottom of the panel: scroll the sidebar, or press **C**.
