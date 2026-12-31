# Rigging Kit

Armature assets (an arm, a leg, a spine and your own) and two tools of Armature Edit Mode: **Build Rig from Assets**, which
drags them onto a model and builds a rig with controls, and **Make Armature Asset**, which turns bones of your own into an
asset for the shelf.

## Turning it on

The add-on is part of Bforartists and **off by default**: enable **Rigging Kit** in Preferences > Add-ons (category
Bforartists). It then registers its own folder as the asset library **Rig Kit Assets** (arm, leg, spine, listed in the
Asset Browser). The library entry stays in Preferences when the add-on is turned off; its path is updated each time the
add-on is turned on.

## Where the tools are

* **Add > Armature > Rig from Assets** makes an armature with Build Rig from Assets picked.
* The tool shelf of Armature Edit Mode: the two tools, and the tab **Rig** with their operators.
* A button beside the mode dropdown, **Armature > Armature Asset** in the menu, and the tool settings.
* The sidebar tab **Rig** holds properties; **Overlays > Armature Assets** holds the display switches.
* In Pose Mode on a built rig: the tab **Rig** and the end of the **Pose** menu.

## Build Rig from Assets

**Add > Armature > Rig from Assets** makes an armature and picks the tool in Armature Edit Mode. The operators are in the tool shelf (tab **Rig**, panel
**Build Rig**), in the tool settings and under **Armature > Armature Asset**; the sidebar tab **Rig** holds properties. Assets wait until **Build**, are saved
with the file, and can be removed, flipped and built. Drag an asset from the shelf onto a mesh to add one. **Build**
binds the mesh with automatic weights (checkbox **Bind mesh** in the sidebar, on for a simple mesh). Limbs are
recognised by the English names of the parts when the model is a tree of named objects.

## The guide

While the tool is active, a slim bar at the bottom of the view says what is there, what comes next, and has the buttons
(Build, Cancel, Remove). Rest the mouse on its words to see the keys and what the handle shapes mean. It takes its own
clicks, so nothing under it is selected or dropped on. **Overlays > Armature Assets > Guide** hides it; every action
stays in the tool shelf, the tool settings and the menu.

## Make Armature Asset

A second tool, beside Build Rig from Assets in the tool shelf, for armature assets of your own. Select bones (or the whole
armature) and press **Start**: the guided steps ask what it is (arm, leg, spine, tail, chain), where it bends (a click per
joint; a proposed one is taken with Next), where it attaches and what it is called. Enter is Next (Save on the last step),
Backspace or Ctrl+Z is Back, Esc leaves to the asset details with the answers filled in; nothing is written before Save.
A bone moved or deleted meanwhile is what Ctrl+Z takes back first. Bones that are an asset already get a warning: Save would
replace its joints, **Edit Asset** keeps them.
In the details a click on a bone end adds a joint, and the sidebar tab **Rig** holds the name, kind, plug, finder and the
list of joints and sockets. **Save Asset** marks the armature as an asset (selected
bones: a copy of them), **Edit Asset** opens one again, a shipped one read-only. The operators are in the tool settings, the
tool shelf and under **Armature > Armature Asset**. With the tool on, the bones of an asset are tinted by their state
(saved, unsaved changes, being edited); **Overlays > Armature Assets > Asset states** hides the tints.

The asset's picture is drawn from its joints. **Capture Picture** (drag a square in the window: the model with the asset's
bones and joints on it) or **Load Picture** gives it one of your own, which stays through later saves, as does one set with
the program's preview tools; **Clear Picture** brings the drawn one back with the next save.

**Test Drop** in the details tries the asset on a model: drop and Build as in Build Rig from Assets, then **Back to Make
Asset** (or Esc) takes all of it out again, weights, modifiers and parenting included. Saving the file, another tool or
turning the add-on off ends a test the same way, and so does deleting the test armature.

**Save to Library** writes the asset to the folder chosen in the sidebar (or in the add-on's preferences) as `<name>.blend`
and lists the folder as an asset library. The file is written beside its place, read back and only then moved there. A file
that exists is replaced only after asking, and only when it holds this asset.

## Flat cutout characters

A drop on a cutout lights the pieces of the limb as filled areas, a colour for each segment, with a joint at each
overlap. Where the drawing shows no joint the guide asks for a click. A click takes a piece out or in, Shift+click moves
it to the next segment, and a piece belongs to one limb only. **Build** parents a whole piece to the bone of its
segment; a piece over several segments and a loose part of a mesh are weighted (a drawing with few vertices is cut into
more, on a copy of its mesh). Nothing moves at rest and **Remove** gives every piece back as it was.

In a scene that also shows a 3D mesh a flat piece counts as a drawing when its picture has something to see through or
when another drawn piece touches it. Any other one (a wall or a ground, textured or not, a cape, a sash) takes the 3D
path, so that no limb is read along it. So a plain limb that nothing touches is not read as a drawing beside a 3D mesh:
hide the mesh for the drop. And flat things that touch each other, such as the tiles of a floor, are read as one.

## Mirror, snapping and sockets

With the armature's **X-Axis Mirror** on, a drop gives both sides and a handle moved on one side moves its twin.
**Mirror to Other Side** (beside the X-Axis Mirror button, tool shelf, menu) adds the other side of the active asset. Where the model
stands beside the armature's middle, the other limb is read from the mesh.

**Snap** (tool settings, tool shelf, menu, sidebar) makes a dragged handle snap to sockets, joints and the middle of the
mesh, or to the program's own snap targets while its magnet is on; Ctrl inverts it during a drag. A limb whose root is
dropped or dragged onto a socket of a spine plugs into it at **Build**.

## Skin and pose

The weights of the deform bones sum to one on every bound vertex. Vertex groups that are not named after a bone of the
armature and groups the artist locked are not written. A mesh whose data is shared by several objects or linked from a
library is not bound, and the sidebar says why.

In Pose Mode the IK/FK switch and snap operators are in the tool shelf (tab **Rig**, panel **Pose Rig**) and at the end
of the **Pose** menu; the sidebar tab **Rig** has the switch slider and the parent a control follows. They show only for
an armature the kit built.

## Reading and building

The add-on can read a mesh: `limb.py` finds limbs, the trunk and their joints, `guess.py` covers targets that are not one
skin. Dense or messy meshes are measured on a voxel remesh (`proxy.py`); a build
without the voxel Remesh modifier gives the mesh back unchanged and the finder measures that.

A flat cutout character (every loose part of every mesh a flat sheet, also with a little Solidify thickness) is read
from what is seen, not from thickness: `flat.py` turns the pieces into masks on the character's plane, `flat_chain.py`
finds limbs, the spine and their joints in them. Grease Pencil and curves are not read: a drop on them says so.

A script can build from a recipe: `build.build_part(variant="arm", landmarks={...})` adds the bones, controls,
constraints and bone collections of an arm, leg, spine or chain to a new or existing armature, and
`build.rebuild_part()` moves them to new joints. `refit.py` does the same from an asset's own armature. With a `mesh`
the new deform bones are bound to it.

In the Build Rig from Assets tool properties, **Preserve weights on refit** leaves the vertex groups and their
weights untouched when applying changed handles to an already bound asset. Off by default, so automatic reweighting
remains available. The original mesh must still be bound and the bone mapping unchanged; otherwise Apply is refused.
Adding new assets still uses normal binding. Existing Action and NLA channels retain their bone names, but moving
rest joints can change the resulting motion; this is not motion retargeting.

A script can also build at a target, which is what the tools do: `drop.make_state(...)` reads the limb under a ray
(or takes a socket) and `drop.build_from_state(...)` builds it, onto a new or an existing armature. A build that fails
puts the scene back as it was (`restore.py`), weights included.

The assets are kept out of the Object Mode asset shelf through `VIEW3D_AST_object.hidden_tags` in `scripts/startup/bl_ui/space_view3d.py`.

The interface says *armature asset*. Stored names such as the property `bfa_rigging_part` and the asset tag `bfa_rig_part` say *part*: they are data in saved files.

`parts.blend` holds only the asset armatures. When remaking it, write it with `bpy.data.libraries.write` from those objects alone: a normal save stores paths of the computer
it was made on.

## Tests

Headless, one file at a time, with the built program. Each prints one summary line and exits with 1 on a failure. Run them
from an empty folder: `test_asset_save.py` checks that nothing is written beside the working folder. What a pointer does
(drags, hover, the buttons of the guide) and what needs the GPU is not covered by them: try it in a window. A build
without the IK solver leaves the IK constraints inert, so build with `WITH_IK_SOLVER` on to test rigs.

```sh
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_register.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_contract.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_reading.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_flat_reading.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_flat_building.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_build.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_binding.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_drop_state.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_restore.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_tool_session.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_handles.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_mirror_snap_sockets.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_flip.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_guide_text.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_asset_states.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_asset_save.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_guided_steps.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_picture.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_test_drop.py
```
