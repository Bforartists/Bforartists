# Rigging Kit (prototype, experimental)

The **Armature Asset** tool: an armature asset (an arm, a leg, a spine, or one you made) is dragged from the asset shelf onto a model in Armature Edit Mode. Its joints show as handles, you correct what
needs correcting, and **Build** makes the bones and binds the mesh. No code and no nodes. Research code for the Bforartists animation and rigging work (issues #7178, #7288, #7324, #7382, #7394, #7405);
not a finished feature, meant to be replaced by native code.

The interface says *armature asset*. Stored property names, the asset tag `bfa_rig_part`, Python identifiers and file names still say *part*: they are data in saved files.

## Using it

1. Enable "Rigging Kit (prototype)" in Preferences > Add-ons. It is off by default.
2. **Add > Armature > Armature Assets**, or the button beside the mode dropdown, or the tool in the tool shelf of Armature Edit Mode. The asset shelf opens, and the sidebar opens on its Rig tab.
3. Drag an asset onto the model. It **waits**: capsules show the bones it will get, handles show the joints. Drop as many as you like. With the armature's **X-Axis Mirror** on (the stock button in the tool settings), a limb gets its
   other side.
4. Drag handles (Shift: fine, Ctrl: snap, G: move the selected ones, drag over empty space: box select). A **double-click** on another asset switches to it. F flips the root end, X removes the asset.
5. **Build** (or Enter) makes all waiting assets in one undo step. The mesh is bound by default; not where it already follows another armature or is shared or linked data. Where no limb was found on
   the mesh, the guide says so and Build makes bones only unless **Bind** is ticked.
6. A built asset keeps its handles: drag one and **Apply**. **Remove** takes an asset out; removing the last one puts meshes, parents, vertex groups and modifiers back as they were before the first.

**Nothing waiting is lost quietly.** Waiting assets are part of the file: the file counts as changed, they are saved with it and are there after opening it. Esc only cancels a running drag. **Cancel All**
is a button and asks when more than one asset waits. Ctrl+Z of a Build brings the waiting assets back with their handles.

The guide at the top of the view is one row (what to do, and the buttons); put the mouse on it for the keys and the legend. It moves aside when it would cover the asset you work on; a very narrow view shows none, its buttons are in the tool settings and the tool shelf. Display options
(labels, dots, lines, highlight) are at the end of the Overlays popover. The armature's bones are drawn by Blender as usual, under a light veil; no Overlays setting is changed.

## Making an asset of your own

Select the bones, then **Make Asset from Selected Bones** (the guided steps): what is it, one click per bend, try it (a drawn preview, the armature is not touched), where it attaches and what plugs into
it, name and picture. **Asset details** is the full editor behind it: several sockets and their kinds, names, sides. **Save to Library** writes `<folder>\<name>.blend` into the folder set in the add-on
preferences and never overwrites without asking.

## What is in this folder

| File | Role |
|---|---|
| `__init__.py` | registration only; nothing runs at import |
| `entry.py` | the ways in (Add menu, header button, menu), display options |
| `tool.py` | the tool, its keymap, status bar hints and the life of its session |
| `editor.py` | handles: drag, select, snap, keys |
| `overlay.py`, `hint.py` | what is drawn in the view; the words of the guide |
| `adjust.py`, `adjust_ui.py` | the session and Build / Apply; operators, tool settings, sidebar, tool shelf, menus |
| `keep.py` | waiting assets stored in the file |
| `restore.py` | a failed or removed build leaves the scene as it was |
| `mirror.py` | X-Axis Mirror for assets, removing an asset |
| `picture.py`, `tile.py` | the asset's picture |
| `wizard.py`, `partedit.py`, `partedit_ui.py` | the guided steps and Asset details |
| `shelf.py` | the asset shelf (Armature Edit Mode only) |
| `drop.py`, `guess.py`, `bias.py` | the drag, guesses for groups and object trees, which end is the root |
| `limb.py`, `proxy.py`, `tube.py`, `placement.py` | the limb finder on a mesh and ray helpers |
| `build.py`, `attach.py`, `contract.py`, `refit.py` | building, binding, the asset's data format and refitting |
| `flat.py`, `flat_chain.py`, `flat_attach.py`, `flat_ui.py` | flat cutout characters |
| `ops.py` | snap and switch operators of #7179 |
| `recipes/*.json`, `parts.blend`, `part_*_preview.png`, `icons/` | the shipped assets and the tool icon |

## The interface script hooks

Small hooks in `scripts/startup/bl_ui/space_view3d.py`, all empty and without effect until the add-on fills them: `VIEW3D_HT_header.mode_hooks` (the button beside the mode dropdown),
`VIEW3D_AST_object.hidden_tags` (armature assets stay out of the Object Mode shelf).
In a build without them the add-on still works, without those two things.

## Data written into files

On an asset's armature object: `bfa_rigging_part` (the contract, JSON), `bfa_rigging_part_version`. On a built rig: `bfa_rigging_*` on each asset's bone collection, `bfa_rigging_kit` and `bfa_rig_*`
on the armature data, `bfa_rig_baseline` (what Remove goes back to). While assets wait: `bfa_rig_waiting` on the armature object. All of it is plain text; a file stays loadable without the add-on.

`parts.blend` holds only the asset armatures. When remaking it, write it with `bpy.data.libraries.write` from those objects alone: a normal save stores paths of the computer it was made on.

The word list the object-tree guess uses as a hint is English only: shoulder, upper arm, bicep, elbow, forearm, wrist, hand, hip, thigh, knee, shin, ankle, foot.
