# Rigging Kit (research)

Armature assets to build rigs from. Research code for the Bforartists rigging work (#7201), not a finished feature. It is **off by default**.

Turned on (Preferences > Add-ons > Rigging Kit), it registers its own folder as the asset library **Rig Kit Assets**: an arm, a leg and a spine, listed in the Asset Browser.
The library entry stays in Preferences when the add-on is turned off; its path is updated each time the add-on is turned on.

The add-on can read a mesh: `limb.py` finds limbs, the trunk and their joints, `guess.py` covers targets that are not one
skin. Nothing in the interface uses this yet. Dense or messy meshes are measured on a voxel remesh (`proxy.py`); a build
without the voxel Remesh modifier gives the mesh back unchanged and the finder measures that.

A script can build from a recipe: `build.build_part(variant="arm", landmarks={...})` adds the bones, controls,
constraints and bone collections of an arm, leg, spine or chain to a new or existing armature, and
`build.rebuild_part()` moves them to new joints. `refit.py` does the same from an asset's own armature. Binding a mesh
is not part of the add-on yet.

A script can also build at a target, which is what the tools will do: `drop.make_state(...)` reads the limb under a ray
(or takes a socket) and `drop.build_from_state(...)` builds it, onto a new or an existing armature. A build that fails
puts the scene back as it was (`restore.py`). Nothing is skinned yet: bones only, pieces can be parented to them.

The assets are kept out of the Object Mode asset shelf through `VIEW3D_AST_object.hidden_tags` in `scripts/startup/bl_ui/space_view3d.py`.

The interface says *armature asset*. Stored names such as the property `bfa_rigging_part` and the asset tag `bfa_rig_part` say *part*: they are data in saved files.

`parts.blend` holds only the asset armatures. When remaking it, write it with `bpy.data.libraries.write` from those objects alone: a normal save stores paths of the computer
it was made on.

## Tests

```sh
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_register.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_contract.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_reading.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_build.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_drop_state.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_restore.py
```
