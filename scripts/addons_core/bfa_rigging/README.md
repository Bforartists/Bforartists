# Rigging Kit (prototype, experimental)

Drag a rig part (Arm, Leg, Spine, or a part you made yourself) from the asset shelf onto a limb, a socket or a group of objects. A confident guess builds the part at once; anything else opens the **adjust mode**, where
the artist corrects the joints with handles while the view stays free, then confirms. **Part Edit** (issue #7324) turns an ordinary armature into such a part in the viewport: no code and no nodes. This is research code for the Bforartists animation and rigging work (issues #7178, #7288, #7324). It is
not a finished feature and is meant to be replaced by native code (see the notes that come with it).

## What is in this folder

| File | Role |
|---|---|
| `__init__.py` | registration only; nothing runs at import |
| `shelf.py` | the part shelf, the kit switch (a header toggle), the wrap that makes the kit shelf the visible one |
| `drop.py` | the drop operator (preview, target highlight, release), the preview state, build from a state, remove last built part |
| `guess.py` | guesses that are not one clean mesh: the object tree, a group of meshes, the overall shape, the default shape |
| `limb.py`, `proxy.py`, `tube.py`, `placement.py` | the limb finder on a mesh (and its voxel proxy for dense or messy meshes), ray helpers; `tube.py` is the older ray walk, kept for planning joints |
| `build.py` | builds a part from a recipe, moves a built part in place, weights |
| `attach.py` | opt-in attaching: rigid parenting to bones, the skin rules, envelopes |
| `adjust.py` | the adjust mode: session, handles (a gizmo group), snapping, drawing, Build / Apply |
| `adjust_ui.py` | the header block, operators, sidebar and tool shelf panels, menu entries, keymap |
| `contract.py` | the part contract (#7324): what the drop, the guesses and the adjust mode read about a part; validation; the first guess from an armature |
| `refit.py` | builder (a) of the contract: a part's own armature copied into a rig and refitted to the placed joints; rebuild in place; a part cut from a rig |
| `partedit.py`, `partedit_ui.py` | Part Edit mode: session, handles (a gizmo group), drawing, Mark as Part, save to the library; header block, operators, panels, menus, keymap, preferences |
| `tile.py` | the tile picture of a part, drawn in plain Python (no GPU) |
| `ops.py` | the snap and switch operators of #7179 |
| `recipes/*.json` | the part recipes (bones, constraints, description, sockets, finder limits) |
| `parts.blend`, `part_*_preview.png` | the three parts as assets and their tile pictures |

`parts.blend` and the pictures are made by `tools/make_parts.py` and `tools/make_recipes.py` (the three shipped parts carry their contract, written by `contract.recipe_contract`). Those two scripts are development tools and live **outside** this folder (next to it in
the research work folder); run them headless to regenerate the assets after changing a recipe. They are not part of the add-on.

## Making a part (Part Edit)

1. Select an armature in Object Mode (or Pose or Armature Edit Mode) and choose **Make Part** (the Object, Pose or Armature menu, the Rig tab of the sidebar or of the tool shelf). The header shows "Part: <name>", Mark as Part, Test, Done, Cancel and a popover. A first guess puts joints on the longest deform chain, named by kind and position.
2. A small dot sits on every bone end that is not a joint. Click one to add a joint (named from a short list for the kind, or type any name in the sidebar), drag a joint's handle onto another bone end to rebind it, **X** removes the selected joint, the sidebar's up and down buttons reorder. **Set as Plug** marks where the part attaches; **Add Socket Here** (or the Socket switch, then a click on a bone end) adds a socket ring. Ctrl+Z steps back an edit, Esc cancels, Enter is Done.
3. **Mark as Part** checks the part (plain-word messages for what is missing), writes the contract on the armature, marks the armature as an asset with a tile picture, and the shelf shows it at once. **Test** leaves the mode and starts the drop: click a limb, a socket or a mesh. **Save to Library** (Rig tab) writes `<folder>\<name>.blend` into the folder set in the add-on preferences and never overwrites without asking.
4. **Edit Part** (menus, Rig tab, the shelf's context menu) opens a part again: a part of this file, a part from a library file (a copy comes in), a part dropped into a rig (its bones only; Mark as Part cuts them out into a new armature), or a shipped part (read-only: Duplicate to edit builds it once as an armature part you can change).

While Part Edit is on the armature is shown in its rest position (the pose setting comes back at the end), so the dots and handles are on the bones you see. **Add Socket...** asks for the kind and the side. **Mark as Part** lists what points outside the part (a part cut from a rig) and asks to keep it (disabled and empty in the built rig) or remove it. In the adjust mode's options **Flip bend** turns a chain part to the other side (the arrow shows it). A made part dropped on a mesh the finder does not fit gets its own shape at the cursor, scaled to the thickness there. A target rig with a non-uniform scale is refused.

The contract and the refit rule are written down in `PART_CONTRACT.md` of the research folder.

## Using it

1. Enable the add-on (or register it from a script) and switch the kit on (the bone icon in the 3D View header).
2. Drag a part from the shelf onto the mesh. Release builds it, or opens the adjust mode: handles on the joints, the block in the 3D View header (after the menus, in place of the transform settings).
3. Drag the handles (they snap to the middle of the whole target under them, first entry to last exit across its objects; Ctrl moves freely, Shift moves along the limb). Orbit, pan and zoom
   as usual. **Ctrl+Z** puts back the last handle move (Ctrl+Shift+Z redoes it); while the mode is on it never undoes the build underneath, and with no move left it says so in the
   status bar. **Build** (or Enter) confirms, **Cancel** (or Esc) leaves the scene as it was. A click on a piece of a many-piece target leaves it out of (or puts it back into) the parenting.
   Pieces that an earlier part of the kit already took (bone-parented to a kit rig) are left out by default and the header says "N pieces already rigged: left out".
4. **Adjust Part** / **Adjust Rig** (Object, Pose and Armature Edit Mode menus, the Rig tab of the sidebar and of the tool shelf) show the handles of a rig the kit built. Bones that were
   edited by hand in Edit Mode are read back: where a bone no longer sits on the stored anchor the handle shows the bone and is marked moved, so Apply never silently reverts the edit.
   Apply rebuilds in place only the parts whose handles moved. In Armature Edit Mode on a kit rig the header offers Adjust Rig after the usual orientation, pivot and snapping buttons.
5. A narrow 3D View header (a split view): below about 820 px (UI-scale-free) the header's menus are collapsed while the mode is on, below 560 px the editor type button goes too,
   and Build / Apply and Cancel stay visible (they come first); both are put back when the mode ends.

Opt-in skinning (the rule): "Skin mesh" on a mesh that already has weights or another armature adds the new bones' groups and one more Armature modifier (after the existing ones); the old
weights are not touched; the mesh keeps its parent, and only a mesh with no parent gets the new rig as parent. A mesh with shared or library data is not offered skinning.

Diagnostics: a few module-level lists (`INVOKES`, `CACHE_LOG`, `DRAW_LOG`, `LAST_BUILT`, `ADJ`) hold what the research tests read; they carry no logic.

The word list the object-tree guess uses as a hint (English only): shoulder, upper arm, bicep, elbow, forearm, wrist, hand, hip, thigh, knee, shin, ankle, foot.

Data the kit writes on a part it made: `bfa_rigging_part` (the contract, JSON) and `bfa_rigging_part_version` on the part's armature object. On a rig it built from such a part: `bfa_rigging_contract`, `bfa_rigging_fit` (the stored frames), `bfa_rigging_namemap`, `bfa_rigging_builder` on the part's bone collection.

Data the kit writes on a rig it built: custom properties with the prefix `bfa_rigging_` on each part's bone collection (anchors, options, recipe, guess) and `bfa_rigging_kit` on the
armature data, next to the rig description of #7179 (`bfa_rig_*`).

**In this research branch `parts.blend` is not included** (no Blender files are published with research records). Without it the shelf has no tiles for the three shipped parts; parts made from an armature work. Make it once with `_misc/spikes/7324-rig-kit-part-edit/tools/make_parts.py` (headless, add `-- <this folder>` as the output folder; the script expects a copy of this add-on folder next to its `tools` folder).

The add-on is off by default: switch it on in Preferences > Add-ons ("Rigging Kit (prototype)").
