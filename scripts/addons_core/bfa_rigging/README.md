# Rigging Kit (prototype, experimental)

Drag a rig part (Arm, Leg, Spine) from the asset shelf onto a limb, a socket or a group of objects. A confident guess builds the part at once; anything else opens the **adjust mode**, where
the artist corrects the joints with handles while the view stays free, then confirms. This is research code for the Bforartists animation and rigging work (issues #7178, #7288). It is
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
| `ops.py` | the snap and switch operators of #7179 |
| `recipes/*.json` | the part recipes (bones, constraints, description, sockets, finder limits) |
| `parts.blend`, `part_*_preview.png` | the three parts as assets and their tile pictures |

`parts.blend` and the pictures are made by `tools/make_parts.py` and `tools/make_recipes.py`. Those two scripts are development tools and live **outside** this folder (next to it in
the research work folder); run them headless to regenerate the assets after changing a recipe. They are not part of the add-on.

**In this research branch `parts.blend` is not included** (no Blender files are published with research records). Make it once with `_misc/spikes/7288-rig-kit-adjust-mode/tools/make_parts.py` (headless, output folder = this folder); without it the shelf has no tiles.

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

Data the kit writes on a rig it built: custom properties with the prefix `bfa_rigging_` on each part's bone collection (anchors, options, recipe, guess) and `bfa_rigging_kit` on the
armature data, next to the rig description of #7179 (`bfa_rig_*`).
