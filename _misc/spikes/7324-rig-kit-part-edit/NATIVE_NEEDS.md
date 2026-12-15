# What needs native (C++) support: authoring rig parts (#7324, Part Edit mode)

Only the new entries of this round. They continue the numbered list of the earlier rounds (entries 1 to 13 are in the earlier NATIVE_NEEDS; the shelf choice, the adjust-mode header block, undo while a session is open and the data on the rig are still needed and are not repeated). "Size" is an estimate, not measured. Entries marked "seen live" were observed in a real window with simulated mouse and key events on OpenGL and Vulkan.

## 14. The part contract as data the program knows (new)

- Artist sees: a part made in Part Edit appears in the shelf, drops like the shipped three, and opens again in Part Edit.
- What the prototype does: one JSON string in a custom property of the part object, a version number next to it, readers in Python (`contract.py`).
- Why native: a JSON string is not versioned by the file format, cannot be edited with undo, cannot be listed in the asset browser (name, kind, number of joints, plug and socket kinds are not searchable asset metadata), and is read by three Python modules that decode it again at every mouse move of a drag (the definition is cached per file and asset; the finder data is copied into dictionaries).
- Native fix: a small DNA struct on the armature (joints with a bone name, an end and a label; plug; sockets; side mode; finder hints; builder kind) with versioning in `blenloader`, exposed in RNA with a collection per list, and the asset metadata filled from it (kind and socket kinds as asset tags, joint count as a property) so the shelf can filter "arms that plug into a chest".
- Size (estimate): medium. Keep it small: the contract has about 12 fields.

## 15. Copying an armature into another armature with a refit (new)

- Artist sees: the part's bones, constraints, drivers, custom shapes and collections arrive in the target rig, fitted to the placed joints, in about 25 to 46 ms for the hand-made arm (17 bones, with the pole angle fit) and 13 ms for the cut Rigify leg (48 bones, 50 constraints, 21 drivers; it has no pole to fit).
- What the prototype does: Python creates the edit bones one by one, copies the properties of bones, pose bones and constraints by walking the RNA property list, rebuilds each driver by hand, renames every bone path in driver variables and constraint targets, and fits the IK pole angle by solving the IK 165 times (each solve a view layer update).
- Why native: Python has no API that copies a constraint or a driver from one armature to another, so the copy walks properties and silently drops what it does not know (a property added upstream is not copied until the list is updated). The pole fit is the slowest step and is a search through the whole depsgraph.
- Native fix: (a) the armature join operator (`ED_armature_join_objects_exec`) already merges armatures with renaming; give it the refit (frames per segment with the weights of the contract's section 5) as a mode, so a part can be joined into a rig at placed joints. (b) `BKE_constraint_copy_for_pose` and `BKE_animdata_copy`-style helpers with a bone name map. (c) The pole angle from a closed form: the angle between the IK chain's bend direction at rest and the direction to the pole target, in the plane of the chain (no solve).
- Size (estimate): medium to large; (c) alone is small and removes most of the time.

## 16. Flipping the side of a name (new, small)

- Artist sees: a left arm made once is dropped on the right side and its bones, constraint targets and driver paths come out with `.R`.
- What the prototype does: a regular expression for `.L`, `_R`, `-l` at the end of a name or before `.001`.
- Why native: `BLI_string_flip_side_name` already does this (and more: `Left`, `left`, `LEFT`, `l.`), and every native tool of the armature menu uses it. Two rules about sides in two places will differ.
- Native fix: use it. No new code; the contract's `sides` field maps to its flags.
- Size (estimate): trivial.

## 17. Picking a bone end in the viewport (new)

- Artist sees: a small dot on every bone end that is not a joint yet; a click makes it a joint; a dragged handle snaps to the nearest end.
- What the prototype does: every draw and every pick walks all bones in Python, converts head and tail to screen space and compares distances. For a 222-bone Rigify rig this is fast enough to click (see the costs in FINDINGS), but it is a linear scan per mouse event, and bone ends that coincide (an FK, an IK and a deform bone end at one point: 17 bones gave 6 dots) are merged by comparing positions.
- Why native: the armature editor already knows how to pick a bone end (`ED_armature_pick_ebone`, `ED_armature_pick_bone` with the select-tip flags) and the gizmo API cannot ask for it. A gizmo "bone end pick" in the armature space would also give the pre-highlight the drag-and-drop design wants.
- Native fix: expose bone-end picking to Python and to a gizmo type, with a preference for deform bones where ends coincide.
- Size (estimate): small.

## 18. A tile picture for a rig part with no GPU in a headless run (new)

- Artist sees: Mark as Part gives the part a tile in the shelf at once.
- What the prototype does: the tile is drawn pixel by pixel in plain Python (discs and lines, 128 x 128 px, about 40 ms) and loaded as the asset's custom preview; the shipped tiles are drawn the same way.
- Why native: there is no preview render for an armature object (the default preview of an armature asset is empty), and Python cannot draw offscreen in a headless run. A part shelf in a library built by a script (a studio's parts) needs tiles without a window.
- Native fix: an armature preview in `ED_preview` (bones as lines and discs from a fixed view, joints and plug in the kit's colours), which works without a window because it needs no GPU context if it is software drawn like the other asset previews of objects.
- Size (estimate): small to medium.

## 19. Writing and reading an asset with its dependencies and a library folder (new)

- Artist sees: Save to Library writes `<name>.blend` with the part and its custom shapes; the part is in the shelf of every file.
- What the prototype does: `bpy.data.libraries.write` (it takes the custom shape objects along, seen: the file holds the armature object and every shape) and registers the folder as an asset library in the session at start-up from the add-on preference. Loading a part at build time is `bpy.data.libraries.load`; the temporary object is removed again and its shapes stay because the new bones use them.
- Why native: the shapes that stay behind are objects with no scene; the part's file is read again at every build (a few ms for the small parts; a part with 1000 bones would cost more). The asset import has no "into this armature" mode.
- Native fix: an asset type "rig part" with an import that takes a target armature, so the loading, the copy and the clean-up of the temporary data happen in one place.
- Size (estimate): medium.

## 20. Header and sidebar for a mode that is not a Blender mode (new)

- Artist sees: the Part Edit block in the middle of the 3D View header (the same place as the adjust mode), shrinking at narrow widths (538 px: Done, Cancel and a popover; 1247 px: name, Mark as Part, Test, Done, Cancel, popover), and a sidebar tab with the part's settings.
- What the prototype does: replaces the static method that draws the transform settings, and collapses the header's own menus on a narrow header with a timer. Both are measures; a merge that renames the method or changes the header silently removes the block (the add-on prints a line).
- Native fix: the same as entry 8 of the earlier list: a header region that a mode can fill, with a priority for what gives up room first. Part Edit would use it unchanged.
- Size (estimate): small once entry 8 exists.

## 21. The chain's bend plane for a straight rest pose (new, design)

- Artist sees: an arm made straight (the common T pose) dropped on a bent arm gets its pole on the side the elbow bends to.
- What the prototype does: the plane comes from the part's own IK pole target (its offset from the chain), else from the roll axis of the first bone; both are stored as a hint. That worked on four bodies (the pole was on the bend side everywhere) but it is a rule chosen for limbs.
- Why native: every tool that places a limb needs the same plane (the IK pole, the snap operators, the finder's bend hint, the adjust mode's bend arrow). Each reads it in its own way now.
- Native fix: one function "bend plane of a joint chain" in `BKE_armature` with the hint, used by all of them. The contract's section 5 is its specification.
- Size (estimate): small.

## 22. Rest relations of constraints, for any tool that moves bones (new, from the review)

- Artist sees: a rig cut from Rigify and placed on another leg sits exactly at rest (0.0003 mm); before it sat 12 mm off, because a Copy Rotation in pose space between two bones that had been parallel at rest got them 5.4 degrees apart.
- What the prototype does: reads the constraints of the part's armature (Copy Transforms and Copy Rotation in world or pose space, Damped Track, Stretch To, IK) and the rest matrices of owner and target, and puts the owner back parallel, on, or aimed at the target after the refit.
- Why native: every tool that edits bones in a rig with such constraints (Edit Mode transforms, Armature Align, the join operator, mirror) breaks the same rest relations; the knowledge of which constraint relies on which relation lives in the constraint's evaluation code, not in an API.
- Native fix: a constraint-aware "keep rest relations" option for armature edit operators, or a function that returns, per owner bone, the relation a constraint assumes at rest (so a tool can restore it). The prototype's list (PART_CONTRACT.md rule 11) is its specification.
- Size (estimate): medium.

## 23. Resolving references inside a part (new, from the review)

- Artist sees: a cut part's outside references are listed and never bound to a same-named bone of the target rig.
- What the prototype does: copies constraints and drivers with its own name map; a target not in the map is cleared and the constraint muted.
- Why native: the copy and rename of constraints and drivers between armatures is entry 15's missing API; the outside-reference rule (inside only, empty and disabled otherwise) belongs in it.
- Size (estimate): part of entry 15.

## Not native, a Python pitfall seen again

- An update callback of a window manager property runs when the panel's own code sets the property to show the session; the session mutes the callbacks while it writes them (`syncing`). A callback that records an undo step on every write would have recorded one per redraw.
- `Context.temp_override(id=...)` is needed for `ed.lib_id_load_custom_preview` outside a window; headless it works the same.

