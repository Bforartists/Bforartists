# Rigging Kit (prototype, experimental)

An **armature asset** (an arm, a leg, a spine, or one you made yourself) is dragged from the asset shelf of Armature Edit Mode onto a limb, a socket or a group of objects. A confident guess builds it
at once into the armature being edited; anything else opens the **adjust mode**, where the artist corrects the joints with handles and then confirms. The **Armature Asset Wizard** (issue #7382) turns an
ordinary armature into such an asset by asking where it bends; **Asset Edit Mode** is the full editor behind it. No code and no nodes. This is research code for the Bforartists animation and
rigging work (issues #7178, #7288, #7324, #7382). It is not a finished feature and is meant to be replaced by native code (see the notes that come with it).

The interface calls these things *armature assets*. Stored property names, the asset tag `bfa_rig_part`, Python identifiers and file names still say *part*: they are data in saved files, so they were
not renamed.

## What is in this folder

| File | Role |
|---|---|
| `__init__.py` | registration only; nothing runs at import |
| `entry.py` | the way in: Add > Armature > Armature Assets (an armature with one starter bone, Edit Mode), the Asset Edit Mode button beside the mode dropdown, the Armature Asset menu, the tool settings bar, the display options in Overlays |
| `shelf.py` | the armature asset shelf (Armature Edit Mode only) and its sidebar panel |
| `bias.py` | which end of a guess is the root: the socket, the armature being edited, the body, then the usual way limbs lie; for an arm the body and the mesh come before the armature |
| `wizard.py` | the bend point wizard: five steps, drawn in the viewport, ending in the same part contract Save Armature Asset writes |
| `drop.py` | the drop operator (preview, target highlight, release), the preview state, build from a state, remove last built part |
| `guess.py` | guesses that are not one clean mesh: the object tree, a group of meshes, the overall shape, the default shape |
| `limb.py`, `proxy.py`, `tube.py`, `placement.py` | the limb finder on a mesh (and its voxel proxy for dense or messy meshes), ray helpers; `tube.py` is the older ray walk, kept for planning joints |
| `build.py` | builds a part from a recipe, moves a built part in place, weights |
| `attach.py` | opt-in attaching: rigid parenting to bones, the skin rules, envelopes |
| `adjust.py` | the adjust mode: session, handles (a gizmo group), snapping, drawing, Build / Apply |
| `adjust_ui.py` | the header block, operators, sidebar and tool shelf panels, menu entries, keymap |
| `flat.py` | BFA #7394: flat cutouts read as what the artist sees: pieces, their visible pixels, the character's plane |
| `flat_chain.py` | BFA #7394: which pieces make the limb, its joints, the artist's corrections, the reasons for refusing |
| `flat_attach.py` | BFA #7394: pieces bone parented or weighted to the built bones, and taking that back |
| `flat_ui.py` | BFA #7394: the flat drop state, clicks in the adjust mode, the area highlight |
| `contract.py` | the part contract (#7324): what the drop, the guesses and the adjust mode read about a part; validation; the first guess from an armature |
| `refit.py` | builder (a) of the contract: a part's own armature copied into a rig and refitted to the placed joints; rebuild in place; a part cut from a rig |
| `partedit.py`, `partedit_ui.py` | Asset Edit Mode: session, handles (a gizmo group), drawing, Save Armature Asset, save to the library; header block, operators, panels, menus, keymap, preferences |
| `tile.py` | the tile picture of a part, drawn in plain Python (no GPU) |
| `ops.py` | the snap and switch operators of #7179 |
| `recipes/*.json` | the part recipes (bones, constraints, description, sockets, finder limits) |
| `parts.blend`, `part_*_preview.png` | the three parts as assets and their tile pictures |

`parts.blend` and the pictures are made by `tools/make_parts.py` and `tools/make_recipes.py` (the three shipped parts carry their contract, written by `contract.recipe_contract`). Those two scripts are development tools and live **outside** this folder (next to it in
the research work folder); run them headless to regenerate the assets after changing a recipe. They are not part of the add-on.

## Using it

1. Enable the add-on in Preferences > Add-ons ("Rigging Kit (prototype)"). It is off by default.
2. **Add > Armature > Armature Assets**: a new armature with one starter bone at the 3D cursor, in Edit Mode, with the shelf visible. Any armature in Edit Mode shows the same shelf. The starter bone is
   removed by the first build if it is still exactly as it was made.
3. Drag an armature asset from the shelf onto the mesh. Release builds it into the armature being edited (still in Edit Mode, the new bones selected), or opens the adjust mode. One Ctrl+Z takes the
   whole asset out again.
4. Drag the handles (they snap to the middle of the target under them; Ctrl moves freely, Shift moves along the limb). **Ctrl+Z** puts back the last handle move. **Build** (or Enter) confirms,
   **Cancel** (or Esc) leaves the scene as it was; both are in the tool settings bar, and in the tool shelf's Rig tab when that bar is hidden.
5. **Adjust Armature Asset** / **Adjust Rig** (the Armature Asset sub-menu, the Rig tab of the sidebar and of the tool shelf) show the handles of a rig the kit built. While the active bone belongs to a built asset, the tool settings bar also offers **Adjust** for that asset.

The display options (labels, dots, lines, highlight, its opacity) are one popover next to the Overlays dropdown, shown in Armature Edit Mode and Asset Edit Mode.

## Making an armature asset

**Armature Asset Wizard** (the Armature Asset sub-menu, the Rig tab, or pressing the **Asset Edit Mode** button beside the mode dropdown on an armature that is not an asset yet). The tool settings bar holds Back, Next, Skip
and Leave; one line in the viewport says what to do.

1. **What is it?** Arm, Leg, Spine, Tail, Chain, or a proposal from the rig.
2. One step per joint: **click where it bends**. A proposal is already lit; Next (or Enter) takes it, a click anywhere else moves it. The bones that turn at that place light up together, the rest are
   coloured by the piece they belong to. The + and - buttons add or remove a bend.
3. **Try it:** drag any joint and the whole rig stretches. It is a drawn preview: the armature is never changed, and release puts it back.
4. **Where does it attach?** Already answered by the choice in step 1. Click another joint to move the attach point; Shift+click a joint, or the socket button, to let something plug in there.
5. **Name it** and **Save Armature Asset** (or press Enter). Asset Edit Mode is then open, with **Test** to try a drop.

**One limb per asset.** The whole armature is saved and stretched with the limb. When bones exist that are neither on the chain nor its controls or helpers (a torso, a second arm, an unused control),
the wizard says how many at step 1 and at the name step, and Asset Edit Mode says it in the viewport, the sidebar and at save.

To start the wizard again on an armature that has answers already, use **Armature Asset Wizard** (the Armature Asset sub-menu, or **Wizard** in the Rig tab of the tool shelf).

Leaving at any step (Leave, Esc, another mode) opens Asset Edit Mode, or goes to that mode, with the answers kept. **Asset Edit Mode** adds what the wizard does not ask: several sockets, their kinds,
names, the sides, the finder used by the drop. Its keys: Ctrl+Z steps back an edit, Esc cancels, Enter is Done, X removes the selected joint. **Save to Library** writes `<folder>\<name>.blend` into the
folder set in the add-on preferences and never overwrites without asking.

While the wizard or Asset Edit Mode is on the armature is shown in its rest position; while the wizard is on the armature object is hidden and its bones are drawn by the wizard. It comes back on every
way out and before a file is saved. A made asset dropped on a mesh the finder does not fit gets its own shape at the cursor. A target rig with a non-uniform scale is refused.

The contract and the refit rule are written down in `PART_CONTRACT.md` of the research folder.

## Only the chain in use is shown

An arm or a leg built by the recipe has a driver on the Hide of each FK and IK control. It reads the limb's IK/FK property: at 1 the FK chain is hidden, at 0 the IK controls are, in between both show. Bone
collections are not changed (a limb's controls are in the armature-wide FK or IK collection and in the limb's own, so hiding a collection cannot tell two limbs apart).

## Flat characters: what goes together

A character is what hangs from one torso: two torsos side by side are two characters and get an armature each. A Spine takes the torso and what sits on the head. A torso that lies across is a body on all
fours: the spine runs from the hind end to the head end, both socket pairs take legs, and the legs are named Leg.Front.L, Leg.Hind.R and so on.

## Edit data and built bones

Building needs Object and Pose data, so a drop in Edit Mode leaves Edit Mode, builds into that armature, and enters Edit Mode again with the new bones selected. Nothing is held in Edit Mode across the
build, so edit bones and built bones cannot drift apart. The whole step is one undo step.

## The interface script hooks

Two small hooks in `scripts/startup/bl_ui/space_view3d.py`: `VIEW3D_HT_header.mode_hooks` (a button joined to the right of the mode dropdown; the dropdown itself is stock) and
`VIEW3D_AST_object.hidden_tags` (armature assets stay out of the Object Mode shelf). Both are empty, and change nothing, until the add-on fills them. In a build without them the
add-on still registers and works, without the button: Asset Edit Mode is also in the mode pie menu. The display options sit in the Overlays popover and need no hook.

Opt-in skinning (the rule): "Skin mesh" on a mesh that already has weights or another armature adds the new bones' groups and one more Armature modifier (after the existing ones); the old
weights are not touched; the mesh keeps its parent, and only a mesh with no parent gets the new rig as parent. A mesh with shared or library data is not offered skinning.

Diagnostics: a few module-level lists (`INVOKES`, `CACHE_LOG`, `DRAW_LOG`, `LAST_BUILT`, `ADJ`) hold what the research tests read; they carry no logic.

The word list the object-tree guess uses as a hint (English only): shoulder, upper arm, bicep, elbow, forearm, wrist, hand, hip, thigh, knee, shin, ankle, foot.

Data the kit writes on a part it made: `bfa_rigging_part` (the contract, JSON) and `bfa_rigging_part_version` on the part's armature object. On a rig it built from such a part: `bfa_rigging_contract`, `bfa_rigging_fit` (the stored frames), `bfa_rigging_namemap`, `bfa_rigging_builder` on the part's bone collection.

Data the kit writes on a rig it built: custom properties with the prefix `bfa_rigging_` on each part's bone collection (anchors, options, recipe, guess) and `bfa_rigging_kit` on the
armature data, next to the rig description of #7179 (`bfa_rig_*`).

`parts.blend` holds only the three asset armatures, no workspaces and no local paths. After running `_misc/spikes/7324-rig-kit-part-edit/tools/make_parts.py`, write it again with `bpy.data.libraries.write` from just those three objects: a normal save stores the paths of the computer it was made on.

The add-on is off by default: switch it on in Preferences > Add-ons ("Rigging Kit (prototype)").
