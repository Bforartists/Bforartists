# Research 7182: what layered actions, slots and key types allow today

Tested on 6 December 2026 in a Bforartists build of 4 December (5.4.0 Alpha, hash `eee8ff2b189a`).
The animation code of that build is the same as the source that was read. Everything ran in
background mode: no window, no drawing, no undo.

Each part was run once and then rerun and probed by an independent review. This file holds the
reviewed answers. `FIRST_REPORT.md` is the first report on actions, slots and key types and has
known mistakes, listed in `review\REVIEW.md`. The NLA part is in `nla_layers\`, its review in
`nla_layers\review\REVIEW.md`.

## The answers

| Point | Answer |
|---|---|
| "Add as Layer" with layers inside one action | **Not there.** Do not unlock it. |
| "Add as Layer" with NLA tracks and blend modes | **Works from Python**, with gaps listed below. |
| One action with one slot per character | **Works from Python.** The tool must set the slot itself. |
| Key types as tween anchors | **Works from Python.** A convention already exists. |

## 1. Layers inside an action

- A second layer and a second strip are refused by the Python API ("An Action may not have more
  than one layer", `rna_action.cc:251`, `:435`). There is one strip type, keyframe.
- Layer influence and mix mode exist in the file format and in the evaluation code, but are hidden
  from Python (`rna_action.cc:1986`). No user path reaches the mixing code.
- No existing operator makes a second layer. Much code reads only the first layer and first strip.
- Blender is building this now: "Phase 2: Layered Animation", on a branch behind an experimental
  flag ([blender#154504](https://projects.blender.org/blender/blender/issues/154504)). Their
  mixing math for rotation and scale is not final. Strip editing inside actions is "2027 or later".
- Blender's documentation says the NLA "is still supported and can be used for a limited form of
  layered animation workflow" until then.

**Decision this supports:** build layers on the NLA now, behind a small interface of our own (add
layer, mute, influence, merge down), so the storage can move to action layers when Blender ships
them. Do not unlock action layers in Bforartists: files would not play the same in Blender.

Two more things from Blender's plan to respect:

- The "animation filtering" code, which decides what the Dope Sheet and Graph Editor show, is
  being replaced. Bforartists changes in that code will conflict.
- Channel groups are planned to become automatic, with a fixed F-Curve order. Do not rely on
  hand-made groups.

## 2. Layers on the NLA

A layer is a track with one strip. The strip's blend mode decides how it mixes with what is below.

### The modes

L is the result of the tracks below, U the strip's value, i the influence, B the neutral value.

| Mode | Location, Euler | Scale | Quaternion |
|---|---|---|---|
| Replace | L(1-i) + U·i | same | per component, not a true rotation blend |
| Add | L + U·i | same, so 1.05 adds 1.05 | raw add, the result is not a rotation |
| Subtract | L - U·i | same | raw subtract |
| Multiply | i·L·U + (1-i)·L | same | per component |
| Combine | L + (U-B)·i, B = 0 | L·(U/B)^i, B = 1 | L rotated by U^i |

- **Combine is the mode to build layers on.** It equals Add for location and Euler, and is the
  only one that is right for quaternion rotation and scale. Add on a quaternion bone came out 38
  degrees off.
- A Combine layer that keys nothing changes nothing. Channels a layer does not key pass through.
- Custom properties combine around the property's default value.
- Axis-angle rotation is added per component, which is not a real rotation. Warn or refuse.
- Cost: about 0.4 ms per extra full-body layer on a 200 bone rig (1.4 ms base, 3.0 to 3.7 ms with
  six layers), without drawing.

### Keying into a layer

The animator poses the final result. Blender works out the key value so the stack gives exactly
that pose. This held on a four bone chain with mixed Euler and quaternion bones, an animated base,
two layers, one of them at influence 0.7, at a frame between keys.

Two ways to edit a layer:

1. **The layer is the active action, above the stack, set to Combine.** No tweak mode. The I key,
   autokey and Python keying are all exact. It survives save, reload and library overrides. It is
   a state the interface already produces. Only one layer per object can be edited this way.
2. **Tweak mode on a lower strip.** It is exact only when the tracks above are evaluated too
   (`nla.tweakmode_enter(use_upper_stack_evaluation=True)`). Bforartists' Tab key and Tweak button
   already do that. Without it the key is off by the upper layers' offset.

Refused, with a warning: keying at influence 0, or over a scale of 0. Wrong without a warning: a
Multiply layer over a zero value.

### What works from Python

- Add a layer with its own track, action and slot. Second and further layers.
- Mute, solo, strip range, repeat, scale.
- Reorder tracks: `anim.channels_move` in an NLA area. Push down: `nla.action_pushdown(track_index=...)`.
- Merge down by baking (`anim_utils.bake_action_objects`).
- Operators that need the NLA editor run in background through `context.temp_override`.

### What an animator would trip over

- **Influence.** The strip's influence slider is disabled until Animated Influence is on. After
  that, influence is a keyed property.
- **Merge down** bakes every transform channel of every bone on every frame, as plain keys. It
  drops animation that is not a transform (a constraint influence was wrong after merging) and
  switches the blend to Replace. Baking only on frames that had keys keeps the timing but is up to
  4.4 degrees off between keys.
- **Keys outside the layer's strip range** are stored, report success and have no effect.
- **The editors show a layer's stored offsets**, not the visible pose.
- **Clips as layers.** A clip made from the rest pose that keys some bones layers exactly with
  Combine. A clip made on top of another animation contains it, so Combine doubles it. A full-body
  clip can be limited to some bones by muting its other curves and using Replace. There is no
  per-bone mask on a strip and no converter from a full-pose clip to an offset clip.
- **A quaternion key with flipped sign** blends the long way round at partial influence.
- **A layer in another rotation mode than the bone** is ignored.
- **Unused layer actions** have no user and are dropped on save.
- **Slots.** A strip picks a slot only by name match, or when the action has one slot. Otherwise
  it plays nothing, with no warning.

### What needs C++ to be solid

- The Python property `use_tweak_mode` does not update the scene's tweak flag. Operators that
  should be blocked then run, and a wrong flag is saved with the file.
- Deleting the tweaked track with the flag out of sync, then leaving tweak mode, crashes.
- Deleting an action while it is tweaked crashes on the next evaluation.
- The "evaluate upper stack" option has no Python property.
- A library override saved in tweak mode reopens out of tweak mode with a wrong pose.

Whether the last four also happen in Blender is not checked.

### A Bforartists default to know

New animation data defaults to blend mode Combine in Bforartists (`anim_data.cc:126`). Blender
defaults to Replace. A pushed-down base action therefore becomes a Combine strip.

## 3. Slots

- Slots can be made and assigned from Python. One action can hold one slot per character.
  Armature bone keys, shape keys and materials all work, each with a slot of its own data type.
- **Auto-pick is by name, not "first free".** The order: the slot name the data-block used last,
  then a slot named exactly after the data-block, then the only slot if it has no type. Otherwise
  none. It never checks whether a slot is already in use.
- So an object with another name gets no slot and plays nothing, and two objects can end up on
  one slot. **A tool must set `action_slot` itself.**
- `anim.merge_animation` and `anim.separate_slots` already combine and split actions per slot.
- The old `action.fcurves`, `action.groups` and `action.id_root` are gone. Code reads curves
  through `strip.channelbag(slot)` or `bpy_extras.anim_utils.action_get_channelbag_for_slot`.

## 4. Key types

- All six types (Keyframe, Breakdown, Moving Hold, Extreme, Jitter, Generated) can be read,
  written, set on insert and survive save and reload. Evaluation ignores them.
- **A convention exists.** Fix to Scene Camera (`copy_global_transform.py`) writes Generated keys
  and overwrites only empty or Generated frames. Every other type is a hand-made anchor. Tweening
  should follow it.
- Keying a frame that already has a key keeps its old type. A tool must set the type to change it.
- The operator insert uses the tool setting for the key type. Python `keyframe_insert` does not,
  its `keytype` argument decides.
- A bake turns every key into a plain keyframe.
- `action.select_by_type` and `action.keyframe_type` run in background through `temp_override`.
  There is no filter by key type in the Dope Sheet.

## Not checked

- Anything in a window: drawing, drag and drop, undo, what the editors show while tweaking.
- Shape key and material slots evaluating. Only assignment and keying were checked.
- The I key and autokey inside tweak mode on a lower layer.
- Whether the crashes and the override problem exist in Blender.
- Cost with drawing, and on rigs with constraints and drivers.
- What Blender does with a file that holds two action layers.
