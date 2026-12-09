# #7182 What layered actions and key types allow today

Build tested: `bpy.app.version_string` = 5.4.0 Alpha, hash `eee8ff2b189a`, built 2026-12-04 14:55:10 (Bforartists 5.3.0).
Source read: checkout on branch `7175-animation---pose-mode---prototype-full-body-solver-with-pins`, HEAD dated 2026-12-06 (the build is about 2 days older than the checkout; the animation files read here were not diffed against the build).
All measurements are in background mode (`-b --factory-startup`). Scripts and their `.out.txt` are in this folder. Source paths are under `source/blender/`.

## Answers

Legend: Python = works from Python. C++ only = exists in C++, not reachable from Python. Not there = no code or guarded.

### 1. Layered actions

| What | Answer | Evidence |
|---|---|---|
| Create layer 1 (`action.layers.new`) | Python | t1_layers: PASS |
| Create a second layer | Not there (refused) | t1_layers: `An Action may not have more than one layer`; `makesrna/intern/rna_action.cc:250-255` |
| Second strip on a layer | Not there (refused) | t1_layers: `A layer may not have more than one strip`; `rna_action.cc:434-439` |
| Strip types | One: `KEYFRAME` | t1_layers enum items; `animrig/ANIM_action.hh:511` (`enum class Type { Keyframe = 0 }`) |
| Layer influence / mix mode from Python | Not there | t1_layers: layer props are only `name`, `strips`; `rna_action.cc:1978-2001` is under `#if 0` ("Disabled in RNA until layered animation is actually implemented") |
| Influence / mix mode in the data model | C++ only (DNA fields) | `makesdna/DNA_action_types.h:1241-1247` (`influence`, `layer_mix_mode`); modes Replace, Offset, Add, Subtract, Multiply in `animrig/intern/evaluation.cc:308-323` |
| Evaluation of a second layer | C++ code exists, never reached | `evaluation.cc:57-79` loops over layers and `blend_layer_results` (285-325) applies influence and mix mode. Not tested: no way to make a second layer from Python or through an operator I found |
| Strip overlap / cross-blend inside a layer | Not there | TODO at `evaluation.cc:339-346` (first strong result wins) |
| Explicit "phase 1" guards | C++ only | `assert_baklava_phase_1_invariants` (`animrig/intern/action.cc:3005-3030`): asserts 1 layer, 1 strip, Keyframe type, infinite strip, no offset. Called from `action.cc:311,692`, `editors/space_action/action_edit.cc:904`, `editors/animation/world_space_copy.cc:599`, `blenkernel/intern/action.cc:527`. These are `BLI_assert`, so a Release build does not stop on them |
| Code that assumes layer 0 / strip 0 | C++ only | `animrig/intern/action.cc:2615,2776,2836,3060`; `editors/animation/world_space_copy.cc:464`; comment on single layer at `evaluation.cc:184-186`; "only one strip" at `animrig/intern/animdata.cc:329` |
| C++ way to add a layer | C++ only | `Action::layer_add` (`ANIM_action.hh:127`, `action.cc:246`). It has no count limit; the limit is only in the RNA wrapper. Not run |
| Operators that combine animation | Exist, not tested | t1b_eval lists `anim.merge_animation`, `anim.slot_channels_move_to_new_action`, `anim.separate_slots`, `action.push_down`. I did not run them or read what they do |
| NLA with layered actions | Not there | `evaluation.cc:133` message: "NLA support was not ported to the layered animation system" |
| UI for layers | Not there | no `layers` use in the Dope Sheet, Graph, NLA Python UI; `grep` of `scripts/startup/bl_ui/space_dopesheet.py`, `space_graph.py`, `space_nla.py` found none for actions |

### 2. Slots

| What | Answer | Evidence |
|---|---|---|
| Create slots (`action.slots.new(id_type, name)`) | Python | t2_slots: PASS. Identifier gets a 2-letter type prefix: `OBChar1`, `KESmile_key` |
| One action, one slot per character | Python | t2_slots: Char1 -> `OBChar1`, Char2 -> `OBChar2`, each with its own channelbag of `location` curves |
| Assign action to an object | Python | `obj.animation_data.action = act`; slot auto-picked (see next rows) |
| First assign of an action with no slot assigned | Python | t2_slots: o1 got the first suitable slot `OBChar1`; `last_slot_identifier` was set to `'OBChar1'` |
| Same action to a second object | Python | t2_slots: o2 auto-picked `OBChar2` (first suitable slot not used by another user). It did not share o1's slot |
| Force a shared slot | Python | t2_slots: `o2.animation_data.action_slot = s1` PASS; `s1.users()` lists both objects |
| `last_slot_identifier` effect | Python | t2_slots: unassign action on o2, set `last_slot_identifier = "OBChar1"`, reassign action: o2 got `OBChar1` |
| `action_suitable_slots` | Python | t2_slots: lists slots matching the ID type |
| `slot_handle` | Python | property is named `action_slot_handle` (int); slot `.handle` shows e.g. 929201142 |
| Armature object + bone keys in one slot | Python | t2_slots: channelbag has `pose.bones["b1"].location` |
| Shape keys (Key datablock) | Python, but needs its own KEY slot | t2_slots: assigning the action to `key.animation_data` auto-picked nothing (`suitable: []`, the existing slots are OBJECT type). A slot made with `id_type='KEY'` could be assigned and `sk.keyframe_insert("value")` worked. Assigning an OBJECT slot to a Key is refused: `This slot (OBChar1) is not suitable for this data-block type (KE)` |
| Material | Python, same rule | t2_slots: MATERIAL slot assigned and keyed. No auto-pick |
| Several data-blocks in one action | Python | t2_slots final slot list: OBChar1, OBChar2, OBRig (OBJECT), KESmile_key (KEY), plus a MATERIAL slot. Object and its shape keys need separate slots |
| Channelbag API name | Python | `bpy_extras.anim_utils.action_get_channelbag_for_slot(action, slot)` (`scripts/modules/bpy_extras/anim_utils.py:91`); also `action_ensure_channelbag_for_slot` (:144), `action_get_first_suitable_slot` (:119), `animdata_get_channelbag_for_assigned_slot` (:169). Native: `strip.channelbag(slot, ensure=True)` |
| Legacy `action.fcurves`, `action.groups` | Not there | t2_slots: `hasattr(act, "fcurves")` False, `AttributeError: 'Action' object has no attribute 'fcurves'`; `id_root` also gone. Use `channelbag.fcurves` |
| `is_action_legacy` | Python | an empty new action reported `True`; after keying it reported `False`. Source says every action is versioned, `rna_action.cc:1091-1095` |

### 3. Key types

| What | Answer | Evidence |
|---|---|---|
| Types available | Python | t3_keytypes: KEYFRAME, BREAKDOWN, MOVING_HOLD, EXTREME, JITTER, GENERATED |
| Read `keyframe_point.type` | Python | t3_keytypes: PASS |
| Write `keyframe_point.type` | Python | t3_keytypes: PASS; an invalid name raises a clear enum error |
| Set type on insert, object `keyframe_insert(..., keytype=)` | Python | t3_keytypes: all 6 types PASS (`python/intern/bpy_rna_anim.cc:258,355`) |
| Set type on insert, `fcurve.keyframe_points.insert(..., keyframe_type=)` | Python | t3_keytypes: GENERATED PASS |
| Tool setting `scene.tool_settings.keyframe_type` | Python (read/write); NOT used by Python `keyframe_insert` | t3_keytypes: with EXTREME set, `keyframe_insert(...)` made a KEYFRAME, because `keytype` defaults to 'KEYFRAME'. C++ UI inserts read it (`editors/animation/keyframing.cc:1454`). I did not run an operator insert |
| Survive save and reload | Python | t3_keytypes: all 6 types identical after `save_as_mainfile` + `open_mainfile` |
| Set type on selected keys in the Dope Sheet | C++ only (operator needs the editor) | `bpy.ops.action.keyframe_type` exists with enum `type`; `poll()` False in background. `editors/space_action/action_edit.cc:1790`. Also `bpy.ops.graph.keyframe_type` exists. Not run inside a real editor |
| Select by type | C++ only (editor operator) | `bpy.ops.action.select_by_type(type, extend)` exists, `poll()` False in background; `editors/space_action/action_select.cc:2208-2217` |
| `action.select_grouped` | Exists, not tested | operator is present; I did not check what it groups by (type or not) |
| Dope Sheet filter by key type | Not there | `bpy.types.DopeSheet` has no key-type filter (t3_keytypes lists only `show_shapekeys`) |
| Evaluation reads type | No | t3_keytypes: interpolated values identical with mixed types, all KEYFRAME, all GENERATED. Source: type is read only for drawing/keylist (`keyframes_keylist.cc:500-843`), selection and conversion; none in `evaluation.cc` or `blenkernel/intern/fcurve.cc`. One exception: MOVING_HOLD is used to draw hold bars (`keyframes_keylist.cc:837-843`), drawing only |
| Is GENERATED protected | Not there | `BEZT_KEYTYPE_GENERATED` appears only in drawing (`keyframes_draw.cc:82,113,256`), the set operator (`keyframes_edit.cc:1447,1470`), icon (`interface_icons.cc:358`), RNA enum (`rna_fcurve.cc:119`). Nothing skips or protects it |
| Re-bake overwrites GENERATED | measured: yes | t3b_bake: `anim_utils.bake_action` over an action with GENERATED keys at 1 and 10 replaced them with KEYFRAME keys on 1..10. A plain `keyframe_insert` (default keytype) over a GENERATED key at the same frame kept the GENERATED type and changed the value |
| Which code sets GENERATED on its own | Not there | no code in this tree creates GENERATED keys except the set-type operator; `animrig/intern/fcurve.cc:631` makes BREAKDOWN keys in one path (not investigated which) |

## What it means for the three features

**"Add as Layer".** Not possible today: the Python and operator path refuses a second layer and a second strip, there is one strip type, and layer influence and mix mode are hidden from RNA. The C++ evaluation code already blends layers, but a lot of code assumes layer 0 and strip 0, so shipping this means removing the RNA limits and checking those callers, or falling back to "Insert at Playhead" or "Add as NLA Strip" for the first release.

**Key types as tween anchors.** Fully usable: all six types can be read, written, set on insert and they survive save and reload, and evaluation ignores them. GENERATED has no protection, so a tool that wants to treat it as "safe to overwrite" must do that itself, and a re-bake replaces it with plain keys.

**One action, one slot per character.** Works from Python today: slots per character, auto-pick when the same action goes to a second object, `last_slot_identifier` as a hint, one channelbag per slot. Shape keys and materials each need their own slot of the matching ID type, and the old `action.fcurves` API is gone, so code must go through `strip.channelbag(slot)`.

## Not checked

- Anything in a windowed session (Dope Sheet UI, drag and drop, popups). Operators `action.keyframe_type`, `action.select_by_type`, `action.select_grouped` were only checked for existence and `poll()`, not run.
- Whether `anim.merge_animation` and `anim.slot_channels_move_to_new_action` could produce a second layer (not run).
- Actual evaluation of a second layer (could not create one); the blend code was only read.
- Debug build behaviour of the phase-1 asserts (tested a Release build only).
- Shape key and material animation actually evaluating in the depsgraph (only keying and assignment were checked).
- Behaviour of operator-based keying (`bpy.ops.anim.keyframe_insert`) with `tool_settings.keyframe_type`.
- Linked or library actions, overrides, the NLA with layered actions, the Graph Editor and Timeline.
- Whether the build is exactly the checkout: the build is dated 2026-12-04, the checkout HEAD 2026-12-06; no diff of animation files made.
- `keyframe_points.insert` default type vs tool setting (only GENERATED and default checked).

## Files

t0_version.py/.out.txt, t1_layers.py/.out.txt, t1b_eval.py/.out.txt, t2_slots.py/.out.txt, t3_keytypes.py/.out.txt, t3b_bake.py/.out.txt, t3_keytypes.blend, FINDINGS.md.
Run each: `"C:\3D_Stuff\bfa_build_windows_Release_x64_vc17_Release\bin\bforartists.exe" -b --factory-startup --python <script>`.
