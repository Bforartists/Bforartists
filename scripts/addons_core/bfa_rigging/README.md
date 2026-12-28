# Rigging Kit (prototype, experimental)

Two tools in Armature Edit Mode, each with its own tool settings, guide, tool shelf panel (tab "Rig"), sidebar properties and menu entries, all in Armature Edit Mode only:

* **Build Rig from Assets**: an armature asset (an arm, a leg, a spine, or one you made) is dragged from the asset shelf onto a model. Its joints show as handles, you correct what needs correcting,
  and **Build** makes the bones and binds the mesh. You stay in Edit Mode, with the Tweak tool. No code and no nodes.
* **Make Armature Asset**: guided steps that turn bones of your own into an asset for the shelf.

Research code for the Bforartists animation and rigging work (issues #7178, #7288, #7324, #7382, #7394, #7405);
not a finished feature, meant to be replaced by native code.

The interface says *armature asset*. Stored property names, the asset tag `bfa_rig_part`, Python identifiers and file names still say *part*: they are data in saved files.

## Build Rig from Assets

1. Enable "Rigging Kit (prototype)" in Preferences > Add-ons. It is off by default.
2. **Add > Armature > Rig from Assets** (in Armature Edit Mode it works on that armature), the button beside the mode dropdown, or the tool in the tool shelf. The asset shelf is there in Armature Edit
   Mode whatever tool is active: dragging from it switches to this tool.
3. Drag an asset onto the model. It **waits**: capsules show the bones it will get, handles show the joints. Drop as many as you like. With the armature's **X-Axis Mirror** on (the stock button in the
   tool settings) a limb gets its other side; added without it, **Mirror to Other Side** (beside that button) does it afterwards. The two follow each other; so do the left and right socket of a spine.
4. A spine's sockets are hot zones while a limb is dragged, also before the spine is built: release on one and the limb starts there and follows the mesh from there. The guide says what it is attached to.
5. Drag handles (**Snap** in the tool settings is on by default and Ctrl turns it the other way while held; Shift: fine, G: move the selected ones, drag over empty space: box select). A **double-click** on another asset switches to it. F flips the root end, X removes the asset. The flips are buttons in the tool settings, the tool shelf and the header menu; the sidebar holds properties.
6. **Build** (or Enter) makes all waiting assets in one undo step, stays in Edit Mode and picks the Tweak tool; Ctrl+Z goes back to the waiting assets. The mesh is bound by default (not where it already follows another
   armature or is shared or linked data); the options are in the **Options** popover at the right of the tool settings.
7. A built asset keeps its handles: drag one and **Apply**. **Remove** takes an asset out; removing the last one puts meshes, parents, vertex groups and modifiers back as they were before the first.

A built asset is changed the same way: Edit Mode, move its handles or Flip Bend, Build. It starts from its rest pose then (its old pose is cleared, and that is said; keys stay), other assets keep theirs.

Mirroring works across the armature's local X = 0, like X-Axis Mirror. Where the model stands off that plane, the other side is fitted to the model's own limb over there, read the way a drop
reads it; where none is read it is the plain mirror image. The guide says which happened. A fitted pair keeps its difference from the mirror image while handles move. The same asset twice is numbered: Leg.L, Leg.L.001.

**Nothing waiting is lost quietly.** Waiting assets are part of the file: the file counts as changed, they are saved with it and are there after opening it. Esc only cancels a running drag. **Cancel All**
is a button and asks when more than one asset waits.

## Make Armature Asset

Select the bones (Start is greyed until some are), then **Start**: what is it, one click per bend, where it attaches and what plugs into it, name and picture. **Capture Picture**: drag a square anywhere in the window, it is taken when you let go (Esc or right click: cancel). **Asset
details** is the full editor behind it: several sockets and their kinds, names, sides, **Test Drop**.
**Test Drop** tries the asset on an armature made for the test, in Build Rig from Assets; **Back to Make Asset** takes the test out again without a trace (as do another tool, another
armature and a save). Bones of an asset are tinted by their state (saved, unsaved changes, being edited; switch under Overlays), the sidebar lists the armature's assets, and selecting the bones of
one offers **Edit Asset**. **Save to Library** writes `<folder>\<name>.blend` into the folder set in the add-on preferences and
never overwrites without asking.

## The guide

One row at the bottom middle of each 3D View that is wide enough, a little higher than the header: the wizard's mark in its corner, what is being made and what comes next, and buttons with the
theme's button look (hover, pressed, tooltip). With buttons it has one width per view,
whatever it says, so the buttons keep their place; words that do not fit are left out or cut and open in full on hover. A second, smaller line shows a question or a warning only. Narrow views drop the button captions. Only the buttons
take clicks: drops, drags and clicks on the rest reach the view. With the mouse on the words the keys and the handle legend open just above it, at its left edge; over a handle one line stands in the same place. With gizmos off it has no buttons; all operators are also in
the tool settings, the tool shelf and the Armature menu. Display options (labels, dots, lines, highlight) are at the end of the Overlays popover.

## What is in this folder

| File | Role |
|---|---|
| `__init__.py` | registration only; nothing runs at import |
| `entry.py` | the ways in (Add menu, header button, menu), display options |
| `tool.py` | the two tools, their keymaps, status bar hints and the life of the session |
| `states.py` | which bones of an armature are an asset and in which state: tints, list, Edit Asset |
| `testdrop.py` | Test Drop from Make Armature Asset and the way back |
| `editor.py` | handles: drag, select, snap, keys |
| `overlay.py`, `hint.py` | what is drawn in the view and the guide's buttons; the words of the guide |
| `prefs_aa.py` | whether our lines are anti-aliased (Preferences) |
| `adjust.py`, `adjust_ui.py` | the session and Build / Apply; operators, tool settings, sidebar, tool shelf, menus |
| `keep.py` | waiting assets stored in the file |
| `restore.py` | a failed or removed build leaves the scene as it was |
| `mirror.py` | X-Axis Mirror for assets, removing an asset |
| `heard.py` | reports of operators run from the guide's buttons still reach the status bar |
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
