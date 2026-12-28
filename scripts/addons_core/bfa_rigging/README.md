# Rigging Kit (research)

Armature assets to build rigs from. Research code for the Bforartists rigging work (#7201), not a finished feature. It is **off by default**.

Turned on (Preferences > Add-ons > Rigging Kit), it registers its own folder as the asset library **Rig Kit Assets**: an arm, a leg and a spine, listed in the Asset Browser.
The library entry stays in Preferences when the add-on is turned off; its path is updated each time the add-on is turned on.

The assets are kept out of the Object Mode asset shelf through `VIEW3D_AST_object.hidden_tags` in `scripts/startup/bl_ui/space_view3d.py`.

The interface says *armature asset*. Stored names such as the property `bfa_rigging_part` and the asset tag `bfa_rig_part` say *part*: they are data in saved files.

`parts.blend` holds only the asset armatures. When remaking it, write it with `bpy.data.libraries.write` from those objects alone: a normal save stores paths of the computer
it was made on.

## Tests

```sh
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_register.py
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/test_contract.py
```
