# What a script cannot do well for flat cutouts (numbering continues from #7382, entry 31)

Entries 1 to 31 of the earlier rounds still apply. Entry 30 (an Asset Browser drag does not run the smart drop) is unchanged by this round.

## 32. Reading what a picture shows: visible pixels of an image plane

- Artist sees: the first move of a drag over a picture character waits while the pictures are read: 81 ms at 512 px, 276 ms at 1024 px, 782 ms at 2048 px (14 pictures, headless, median of 3). The next moves take 1.7 ms.
- What the prototype does: copies every pixel of every picture into Python, thresholds the alpha, labels the islands and samples the result on a grid in the character's plane. It reads again at the start of each drag, because a script cannot tell whether a picture was repainted.
- Why native: the pixels are already in memory in C++; a script gets them only as one full float copy. Ray casts and picking ignore transparency, so "what is under the cursor" has to be computed again from the pixels.
- Native fix: an image query that returns the coverage (alpha above a threshold) as a small mask, kept until the image changes; or a ray cast option that skips transparent hits of a material.
- Size (estimate): medium.

## 33. An area highlight over the visible part of a piece

- Artist sees: coloured areas on the pieces that will be taken, one colour per segment, the rest dimmed.
- What the prototype does: builds triangles from the pixel mask in Python (two per run of cells in a row) and draws them over the viewport.
- Why native: an overlay could draw the plane itself with its own alpha in a flat colour, at picture resolution and with no mesh to build.
- Native fix: a draw call or overlay that tints given objects in a given colour, respecting the material's transparency. Same family as entry 29.
- Size (estimate): small to medium.

## 34. A click inside a tool that has handles on screen

- Artist sees: a small piece (a hand) can lie under a joint handle. A press on the handle that does not move now counts as a click on the piece under it; a press that moves drags the joint.
- What the prototype does: the handle's own operator waits for the mouse to travel a few pixels before it moves anything; without that travel it passes the click on to the piece. (An earlier version of this entry said a script cannot do this. It can.)
- What is left for native code: the handle still covers the piece, so nothing highlights under it, and the tool and the handles decide "click or drag" separately.
- Native fix: one tool that owns both the handles and the area under them.
- Size (estimate): small.

## 35. Showing only the chain in use, per limb

- Artist sees: a posed limb shows either the IK controls or the FK chain, not both, and the IK switch swaps them (half-way shows both).
- What the prototype does: a driver on the hide flag of each control bone, reading the limb's IK property. A side effect: hiding one of these controls with H comes undone at the next update (hiding by collection still works).
- Why native: a bone is visible when any of its bone collections is visible, and the controls of all limbs share the FK and IK collections, so those cannot hide one limb's chain. An FK and an IK collection inside each limb's own collection, one driver each, also works and keeps H usable, at the cost of a deeper collection layout; a script still has to set up the drivers.
- Native fix: a per-bone "shown when" condition tied to a switch, or a bone collection visibility that can override the others.
- Size (estimate): medium.
