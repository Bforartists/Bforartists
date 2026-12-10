# Puppet Pose (window edition v5.8): try it by hand

A full-body pose tool for Pose Mode. You drag a joint **or the skin** of the character; arms, shoulders, spine and legs follow like a puppet. Pins (P / O) hold parts in the world, locks (L / J / U) keep a joint rigid. A pin can be held over a range of frames. Nothing has been tried in a real window yet: the drawing, the sidebar layout and the mouse feel are tested with stand-ins only. Tell me what looks wrong.

## How to start

Open a PowerShell window (one separate window per command; your own Bforartists is not touched).

```
<work>/window/v5_8\launch_user_window.ps1 -Rig plain
<work>/window/v5_8\launch_user_window.ps1 -Rig rigify
<work>/window/v5_8\launch_user_window.ps1 -Launch <work>/variety\tube\review\launch_T12_review.json
```

`-Rig plain` = plain biped, `-Rig rigify` = Rigify light biped, `-Launch <file>` = any prepared character (arp, mixamo, cloudrig, rigcreator, quadruped, tube are in the `variety` folder). `-DryRun` only prints what would start. You get a fresh copy of the character in `v5_8_window\session`, in Pose Mode, tool **Puppet Pose** selected, sidebar tab **Puppet** open. Auto key is **off**.

## Keys (tool active, mouse over the 3D view)

| what | how |
|---|---|
| Pull a joint | left drag on its dot |
| **Pull the skin** (default) | left drag on the skin: pulls the touched point, the IK system follows (arm, spine, head follow like a puppet) |
| **Rotate the section** | hold **Ctrl** (before or during the drag), or R: the grabbed section turns about its joint like a trackball |
| **Twist** | hold **Alt** (before or during the drag): the section turns about its own bone only |
| Shift | nothing (kept free for a later smooth / relax mode) |
| P / O | PIN location / rotation (red) on the joint or skin section under the mouse, no drag needed |
| L / J / U | LOCK stop / rotation / joint (blue) |
| X / C | clear this joint / clear everything |
| Esc or right mouse | cancel the drag (exact) |
| Ctrl+Z / Ctrl+Shift+Z | undo / redo (pose, pins, ranges, holds together) |

Hold Ctrl or Alt first and then press: the drag starts in that mode. Pressing or letting go of the key in the middle of a drag switches without a jump (0.0 to 0.13 mm on the plain biped, up to 0.45 mm on Rigify when going from pull to rotate / twist). The sidebar shows the scheme: *Drag: pull   Ctrl: rotate   Alt: twist*.

Inside the tool two Blender shortcuts are taken over: Ctrl+left click and Alt+left click. Nothing else is bound; P, O, L, J, U, X, C only work while the Puppet Pose tool is active.

## How to twist the torso

1. Pin the **feet** (P over each foot), not the hips.
2. Press on the front of the chest (the skin) and pull sideways: the chest turns about the spine, arms and head ride with it (the plain biped turns 52 deg for a 150 mm pull, the hands stay fixed to the chest).
3. For a pure turn about the spine hold **Alt**.
4. Release = one undo step. Esc = nothing changed.

Known fault until kit v6.1: a straight sideways pull of the chest skin with only the **hips** pinned makes the Rigify chest lean (twist 8 deg of 44) instead of twisting. Use Alt for a pure twist, or pin the feet.

## Holding a foot (or hand, tentacle tip) over time: 5 steps

1. Turn **Auto key** on and go to the frame where the foot lands.
2. Press **P** over the foot. The pin starts here and has no end yet.
3. Go to the frame where the foot lifts and press **P** again. The pin ends the frame before. The sidebar box **Held over time** shows a row with the range and "Not held yet".
4. Choose what holds it. The sidebar tells you in plain words:
   - **The limb is in IK**: nothing to choose. The rig's own IK control gets two keys per range, silently ("Held by the rig's IK").
   - **The limb has no IK** ("This foot is held over frames 6-16, but the leg has no IK"): two buttons.
     - **Add a holder**: keeps it in place with a few keys. Adds one constraint and one target (an Empty named PuppetHold_..., collection Puppet Holders) to the rig. Recommended for legs and arms. Greyed, with the reason, on generated rigs (Rigify, ARP) and linked or overridden armatures.
     - **Bake**: keeps the rig untouched. Writes a key on every frame (type Generated). Recommended for long chains (tentacles, tails, spines: 4 bones or more): on a long chain Blender's IK chooses its own bend between keys, a bake keeps the shape you posed.
   - **The limb has rig IK but is in FK**: "This leg is in FK: switch it to IK to hold without extra keys", plus the same two buttons.
5. After the hold the row says what it is ("Held by a holder (1 constraint + 1 target added)", "Baked (N keys on frames A-B)") and three lines say what was added and how to change the pose inside the range. **Go back** removes exactly what the hold added; the range and the pin stay. **Change method** = Go back and offer again. **Refresh** (only when "Out of date") makes the hold again with the same method. **Go back on all** at the bottom. Keys you added or edited yourself are kept and named.

**Blend in / out (frames)**, default 4, 0 to 12: the hold fades in before the range and out after it, so the foot does not jump when the range starts or ends. Nothing outside range +- blend changes (0.00 mm measured). If the foot has slid far from its planted place by the end of the range, a short blend means a fast slide back to the animation: raise the blend (a foot 250 mm away needs about 12 frames to move no faster than the animation itself).

Editing later is safe: a drag with the tool inside a held range marks the hold **Out of date** (never re-made silently) and switches the holder off while you drag, so it does not fight you. Pose as usual, then Refresh. A hand edit made outside the tool (rotate a thigh in the viewport) at the frame you are on moves the range's planted place to where the joint now is; the sidebar says "the plant of L foot (1-24) was moved to follow your edit" and one Ctrl+Z puts it back. Scrubbing the timeline never moves a plant. Joining two ranges by deleting keys keeps the first range's place and says so.

The result is ordinary keys, constraints and Empties on the rig: you can leave the tool and render in plain Blender.

## What the colours mean

Yellow dot / tint: joint or section under the mouse (fades in 120 ms, out 180 ms; sidebar settings, 0 = instant). Orange: being dragged. Red dot / ring: PIN location / rotation; faint red section tint = pinned. Blue square, faint blue tint = LOCK. Thick blue / red bone segment: bone held by a lock / rotation pin. Orange diamond with "holder 6-16": the holder's target, with a thin dashed line to the held joint and the bones Blender's IK drives tinted lightly. Green text: what you just did. Red text: problems ("overlay error": the drawing broke, send me the console text).

Very heavy meshes (more than 60k vertices, setting **Vertex budget**) get no skin tint, only the bone of the section is highlighted, and the sidebar says so.

## Known rough edges

- The v5.7 default skin drag (FK-like rotation) is now Ctrl. A pull on the lower spine of a Rigify rig popped the hands in 2 of 12 test drags (46 and 182 mm in one frame): a kit v6 fault.
- Rigify chest pulled straight sideways with only the hips pinned leans (see above).
- A range that ends while the animation is still moving: the foot goes from the plant back to the animation over the blend frames. In the test scene (foot 250 mm from its animation place at the range end) 4 frames gave 65-89 mm per frame against the animation's own 20 mm, 12 frames gave 33-41 mm. Raise the blend.
- A holder on a tentacle misses the pinned tip by about 2 mm and bends the chain differently from your pose (middle up to 86 mm): use Bake there (the sidebar recommends it).
- ARP counts as a generated rig: no holder, bake instead.
- A hand edit made while another tool is active, followed by a frame change before you return, does not move the plant.
- "Bake when leaving the tool" is gone: it added keys without being asked.
- Not tried in a real window: GPU drawing of tint, holder markers and fade, timer feel, sidebar layout, Ctrl / Alt press handling of the modal operator.

## Leave the tool, get the normal rig back

Pick any other tool: within a fifth of a second the rig's own bones are shown again. Pins, ranges and holds stay in the file with the armature. **Go back on all** (sidebar) removes every hold.
