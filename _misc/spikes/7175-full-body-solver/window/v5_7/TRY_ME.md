# Puppet Pose (v5.7 window edition): try it by hand

A full-body pose tool for Pose Mode. You drag a joint **or the skin** of the character; arms, shoulders, spine and legs follow like a puppet. Extra "hands" (pins) hold other parts while you pull, locks keep a joint rigid. New in v5.7: the skin sections light up and can be grabbed (twist the torso), and pins can be held over a range of frames so a planted foot stays planted while the animation plays.

## How to start

Open a PowerShell window (one separate window for each command; your own Bforartists is not touched and nothing is closed).

```
<work>/window/v5_7\launch_user_window.ps1 -Rig plain
<work>/window/v5_7\launch_user_window.ps1 -Rig rigify
<work>/window/v5_7\launch_user_window.ps1 -Launch <work>/variety\tube\review\launch_T12_review.json
```

`-Rig plain` is the plain biped, `-Rig rigify` the Rigify light biped, `-Launch <file>` any prepared character (arp, rigcreator, mixamo, cloudrig, quadruped, tube in the `variety` folder). `-DryRun` only prints what would start. You get a fresh copy of the character in `v5_7_window\session`, in Pose Mode, with the **Puppet Pose** tool selected and the sidebar tab **Puppet** open. Auto key is **off**.

## Keys (tool active, mouse over the 3D view, plain keys)

| key | what |
|---|---|
| **Left drag on a joint dot** | pull that joint (as before) |
| **Left drag on the skin** | pull that section of the body by the point you touched: the bone turns (swing and twist) |
| **Ctrl** held during a skin drag | **twist only**: the section turns about its own bone, nothing else |
| **R** held during a skin drag, or sidebar "Rotate section" | the section turns about its joint like a trackball |
| **P / O** over a joint or a section | PIN location / PIN rotation (red) |
| **L / J / U** over a joint or a section | LOCK stop / LOCK rotation / LOCK joint (blue) |
| **X** / **C** | clear this joint / clear everything |
| **Esc / right mouse** | cancel the drag (exact) |
| **Ctrl+Z / Ctrl+Shift+Z** | undo / redo (pose, pins, locks and pin ranges together) |

The status line shows the mode of the skin drag you are making (swing + twist, twist only, trackball).

## Sections: what lights up

- Move the mouse over the body: the **section** under the mouse is tinted yellow, strongest in the middle of the bone and fading toward the borders (it follows the skin weights). It belongs to one joint (a twist half of an arm belongs to its arm joint).
- While you drag it, the section is orange.
- A section whose joint carries a pin is tinted **faint red**, one with a lock **faint blue**, also when the mouse is elsewhere, so you can see what is held.
- Sidebar, box **Mesh sections**: *Highlight sections*, *Drag by surface* (off = only the joint dots can be dragged, as in v5.6), *Rotate section*, *Tint strength*.
- A press **right on a dot** is still a joint drag. A press on the skin anywhere else is a surface drag. A press far from the character does nothing.

## How to twist the torso

1. Pin the hips (P over the hips) or the feet.
2. Press on the **front of the chest** (the skin, not a dot) and pull **sideways**. The chest turns about the spine, the arms and the head ride with it.
3. For a clean turn about the spine only, hold **Ctrl** while you drag along the circle the touched point would travel (sideways when you hold the front).
4. Release = one undo step. Esc = nothing changed.

Same for the head, a forearm (hold Ctrl and pull around the arm) or an upper arm (pull the skin down: the shoulder turns).

## Pins over time: 6 steps

1. Turn **Auto key** on and go to the frame where the foot touches the ground.
2. Press **P** over the foot. The pin now **starts at this frame and has no end** ("held from 12").
3. Go to the frame where the foot lifts and press **P** over the foot again (pin off). The pin **ends the frame before** ("held 12-23").
4. A pin keeps **one place** for its whole range: the planted foot. (Without Auto key a pin is timeless, as before.)
5. In the sidebar box **Pin ranges** choose **How to hold animated pins**: *Auto* (the rig's own IK if the limb is in IK; else an added holder; else baked keys), *Rig IK only*, *Add holders*, *Bake*. Press **Hold animated pins** (or **Bake pins to rig** for baking only).
6. Play the animation: the foot stays. The result is ordinary keys / constraints on the rig: you can leave the tool or remove it, and it renders in plain Blender.

Take back exactly what the hold added with **Remove baked keys and holders**: it deletes the baked keys (type Generated, shown differently in the Dope Sheet), puts back the keys they replaced, and removes holders (constraint *Puppet Hold*, Empty *PuppetHold_...* in the collection *Puppet Holders*). One Ctrl+Z undoes a bake or a hold in one step.

**Where to see the pin keys:** each joint with ranges gets a custom property `puppet_pin_<joint>` on the armature object (0/1, constant) with keys at the range start and end: look at the object channels in the Dope Sheet or Timeline. Move or delete those keys by hand and the ranges follow at your next press. The sidebar lists every range with **Start** / **End** (= set to the current frame) and **X** (remove). In the 3D view a held pin shows its range ("held 12-23").

"Bake when leaving the tool" (off by default) bakes by itself when you pick another tool.

## Colours

Yellow dot: joint under the mouse. Red dot / ring: PIN location / rotation. Blue square: LOCK. Thick blue / red bone segment: bone held by a lock / rotation pin. Yellow / orange / red / blue mesh tint: hover / dragging / pinned / locked section. Green text: what you just did. Red text: problems (the rig could not follow; "overlay error" = the drawing broke, send me the console text; "section highlight error" the same for the mesh tint).

## Known rough edges

- **Torso twist sits in one joint.** The kit moves the spine only when the dragged joint cannot be reached, so a chest twist is taken by the chest joint alone (plain rig: the lower spine joints stay at 0 degrees; Rigify: the next joint down shares half). A hard twist (80 degrees) can show a crease at the section border. Kit v6's grab point should spread it.
- **Rigify hips slip.** Pulling the Rigify chest with the hips pinned moves the hips joint about 20 mm.
- A skin press **near the child joint** of a bone (the far end) is a plain joint drag of that child, not a turn.
- Start a twist with **Ctrl already held**: the mode can change during the drag without a jump, but a twist started without Ctrl pulls the joint at the end of the bone, which a pure twist does not move.
- **Holders** (added IK constraints) hold the foot but the rest of the pose between the range ends follows the animation, so knee and hips are NOT what the puppet's own solve would give (150-200 mm different on the test scene, see the report). The foot snaps back to the animation when the range ends: set *Release ramp* to fade it out over some frames. Holders are not added to a generated Rigify rig unless you tick *Allow on generated rigs*: use the rig's IK or bake there. A holder reaches only as far as its chain (a stretched arm misses by a few mm).
- **Rig IK** is used only when the limb is in IK for the whole range. It never switches IK/FK. A limb in FK gets the sidebar line "switch it to IK to hold without baking".
- **Bake step 2 / 4** leaves the frames in between to the curve between baked keys: 1 to 2 mm slide.
- The rules of v5.6 (pins planted again after changes outside the tool, Rigify IK feet need P and O, plain-rig twitches ...) are unchanged.
- Not tested in a real window: the GPU drawing of the section tint and markers, the sidebar layout, mouse and timer rates, the launcher start.

## Leave the tool, get the normal rig back

Pick any other tool: within a fifth of a second the rig's own bones are shown again. Pins, locks and pin ranges stay in the file with the armature.
