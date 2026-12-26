# What a script cannot do well for flat cutouts, after the first hands-on (numbering continues from the flat rigs round, entry 35)

Entries 1 to 34 of the earlier rounds still apply.

## 35, updated. Showing only the chain in use, per limb

- Artist sees: a posed limb shows the IK controls or the FK chain, and the IK switch swaps them. H now hides a single control and it stays hidden.
- What the prototype does now: each limb's own bone collection has an FK and an IK child collection with one driver each. The hide flags of the bones are left to the artist.
- What it costs: the controls are no longer direct members of the shared FK / IK collections; anything that looked a control up there has to look in the limb's children. Drivers sit on the armature data, so objects sharing that data share them.
- Why native: a bone is visible when any of its collections is visible; there is no "shown when" condition per bone or an overriding collection.
- Size (estimate): medium.

## 36. A button beside the mode dropdown

- Artist sees: in Armature Edit Mode one small button joined to the mode dropdown enters and leaves Asset Edit Mode.
- What the prototype does: a two-part hook in the 3D View header script (an empty list and a loop) for the button, which reads "Asset Edit" while lit. The dropdown cannot gain modes from a script, and stock `object.mode_set` does nothing and tells nobody when "Object Mode" is picked in Object Mode (and is greyed out while the guided steps hide the rig). So the header script also names the operator behind the dropdown and the pie in one class attribute, which the add-on swaps for its own while the mode is on. The mode keys are mirrored from the artist's keymap for the same time.
- Native fix: a registerable mode, or a header slot beside the mode dropdown that add-ons can append to.
- Size (estimate): small for the slot, large for real custom modes (which also removes the swapped operator and the mirrored keys).

## 37. Several drops in one adjust session

- Artist sees: the adjust mode stays open, the asset shelf stays usable, every drop adds a limb, one Build.
- What the prototype does: its own session object holds the limbs, their colours and the undo steps inside the session; Ctrl+Z inside the session is the add-on's own.
- Why native: there is no tool state that takes part in undo without a file change.
- Size (estimate): medium.

## 38. A joint that is asked, not guessed

- Artist sees: a bend drawn inside one piece is marked and asked; one click answers it.
- What the prototype does: its own list of asked joints beside the armature it has not built yet, with its own marks in the overlay and its own click handling.
- Why native: a bone or joint has no "not confirmed yet" state that the viewport can show and a tool can walk through.
- Size (estimate): medium.
