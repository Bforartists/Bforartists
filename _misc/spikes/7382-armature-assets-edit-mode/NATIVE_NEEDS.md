# Native needs found in this round (numbering continues from the earlier rounds, which end at 23)

## 24. A mode an add-on can add to the mode list

- Artist sees: "Asset Edit Mode" in the mode list, like any other mode.
- What the prototype does: the list and the button text are drawn by a small menu class with hooks in the interface script; underneath the object is in Object Mode, so the header menus and the asset shelf are Object Mode's, and Tab does not leave it.
- Why native: a mode decides menus, keymaps, shelf, gizmos, undo and what Tab does; a script can only imitate the label.
- Native fix: registrable sub-modes of armature Edit Mode (poll, header, keymap, shelf filter, enter and exit), or Asset Edit Mode as a real armature mode.
- Size (estimate): large.

## 25. Building into an armature that is in Edit Mode

- Artist sees: the drop works in Edit Mode and one undo takes it out.
- What the prototype does: leaves Edit Mode, builds bones, constraints and weights with operators, and enters it again, all inside one operator.
- Why native: constraints and pose data of new bones do not exist in edit data; every add-on that builds in Edit Mode repeats this dance, and it costs time on large rigs.
- Native fix: an armature merge function (bones, pose channels, constraints, drivers) that works on edit data, shared with Join and the refit (entry 15).
- Size (estimate): medium.

## 26. A shelf that filters by what an asset is

- Artist sees: armature assets only on the Armature Edit Mode shelf.
- What the prototype does: tags the asset and needs a hook (`hidden_tags`) in the Object Mode shelf of the interface script to hide it there.
- Why native: an armature asset is an armature object with a tag; nothing else keeps it from being dragged into the scene as an object, from the asset browser or a shelf.
- Native fix: a declared asset sub-type or a "use" list in the asset metadata that shelves and the asset browser honour.
- Size (estimate): medium.

## 27. Drawing a rig's bones with per-bone emphasis

- Artist sees: the wizard dims the rig and lights up the bones that turn at one place.
- What the prototype does: hides the armature object and draws every bone as a line itself (rest pose only, no custom shapes, no B-bones, no depth).
- Why native: there is no way to tint or dim single bones of a visible armature without writing into the file (colour sets).
- Native fix: a transient per-bone overlay state (highlight, dim, colour) that the armature overlay reads, not saved.
- Size (estimate): medium.

## 28. Where a button is, and what step a tool is on

- Artist sees: a wizard with Back, Next and Skip in the tool settings bar and pictures in the viewport.
- What the prototype does: a keymap on the 3D View with its own hit test for the pictures and the joints; the pictures are drawn by hand and must dodge the shelf and the sidebar, which lie over the viewport.
- Why native: there are no in-viewport buttons for scripts, and no API for the free area of an overlapped region.
- Native fix: a region API for the unobstructed rectangle; later, viewport widgets (image buttons) for add-ons.
- Size (estimate): small for the rectangle, large for widgets.

## 29. An outline of an object as a highlight

- Artist sees: a soft fill and one outline round the target of a drop.
- What the prototype does: finds silhouette edges in Python each time the view changes; above 400,000 triangles only the fill is drawn.
- Why native: the selection outline already does this on the GPU but only for the selection.
- Native fix: a draw call or overlay flag that outlines given objects in a given colour.
- Size (estimate): small.

## 30. A drag from the Asset Browser should do the same smart drop as the shelf

- Artist sees: the Asset Browser shows an armature asset (picture, tag `bfa_rig_part`, library; no catalog, so it sits under All and Unassigned). Dragged into the 3D View in Object Mode it lands as a plain armature object where the mouse is, not fitted, bound or attached; with the library's default import method the armature data and the control shapes are linked, not editable. Dragged in Armature Edit Mode nothing happens and the drag shows "Only supported in object mode". Both are the same with the add-on on and off, on OpenGL and Vulkan.
- What the prototype does: nothing for the Asset Browser. The smart drop exists only on the Armature Edit Mode shelf, because a shelf type can name its own drag operator.
- Why native: the drop targets of the 3D View are a fixed list in C++ (`view3d_dropboxes()` in `view3d_dropboxes.cc`). An object asset is taken by `OBJECT_OT_transform_to_mouse` (a current-file asset by `OBJECT_OT_add_named`), both of which require Object Mode, so in Edit Mode the drop is refused. Scripts cannot add a drop target: there is no dropbox API, and a file handler receives dropped files only, not asset drags. The Asset Browser has no per-type drag operator like the shelf's.
- Native fix: either a registrable drop target (region, poll on the dragged asset's type and tags, operator to run), usable by any add-on, or, with the tool built in, one dropbox for armature assets in Edit Mode (and in Object Mode, instead of the plain object) that runs the same operator as the shelf. The shelf and the browser should not behave differently.
- Size (estimate): small for a built-in dropbox, medium for a dropbox API for scripts.

## 31. Speed of a drop: weights, mesh reading and the build itself

- Artist sees: a limb appears after about 0.1 s on a light body, 0.5 to 0.7 s on a 12,500 vertex body, 36 s on a 198,000 vertex sculpt (headless, median of 5; table in FINDINGS 3.7).
- What the prototype does: calls Blender's bone heat, then limits and cleans the weights in Python vertex by vertex; reads the mesh into Python arrays to find the limb; switches between Object and Edit Mode to create bones and constraints; fits the pole angle by repeated evaluation.
- Why native, by measured cost: (1) the weight work around bone heat, up to about 270 ms of 719 ms on a dense body and 1.2 s on the sculpt; (2) reading the mesh and finding the limb, up to 98 ms on a dense body and 0.43 s on the sculpt, spent again at the first hover of a drag; (3) pole fit, mode switches and constraints, 32 to 44 ms of 83 to 90 ms on a light body.
- Native fix: a weights function that binds chosen bones inside a region (fall-off and normalise included) and can bind through a low-resolution copy; a limb query on the evaluated mesh; the armature merge of entry 25 with a direct pole angle computation.
- Not solved by porting alone: bone heat is already C++ and is 394 ms of the dense arm and 39 s of the sculpt. For dense meshes the fix is the proxy bind, which the add-on has but does not use when the guess is a shape guess.
- Size (estimate): medium for (1) and (3), medium for (2).
