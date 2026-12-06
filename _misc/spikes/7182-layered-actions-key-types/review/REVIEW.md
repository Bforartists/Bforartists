# Review of FINDINGS.md (#7182)

Reran all six spike scripts on the same build: the output is identical (`review/rerun_*.out.txt`). New tests are `review/r1_nla.py`, `r2_autoslot.py`, `r3_ops.py` and `r4_merge.py`, each with its `.out.txt`. Everything ran in background with `-b --factory-startup`.
Side effect: rerunning `t3_keytypes.py` rewrote `../t3_keytypes.blend`, because the script saves next to itself. The content is the same.

## Build vs source

The build hash `eee8ff2b189a` sits on a side branch (stencil work in progress). It is not an ancestor of HEAD; the merge-base is `b6562a5c39b`. `git diff eee8ff2b189a HEAD` changes no animation code: no files under animrig, rna_action, rna_animation, editors/animation, space_action, space_graph, blenkernel, python or anim_utils. It only touches keymap scripts, icons and stencil/paint files. So the source that was read matches what was tested. The note says "about 2 days older", which doesn't describe the relationship correctly, but it has no effect on the findings.

## Claim by claim

### 1. Layered actions
| Claim | Verdict |
|---|---|
| Second layer and second strip are refused by RNA | Confirmed (rerun). The lines are actually `rna_action.cc:251-255` and `:435-439`. |
| One strip type, KEYFRAME | Confirmed (`ANIM_action.hh:511`). |
| Influence and mix mode exist in DNA and evaluation, but their RNA is under `#if 0` | Confirmed. The `#if 0` is at `rna_action.cc:1986`. The comment above it says the mixing "may not be mathematically identical to the eventual implementation", so upstream may change the maths. |
| `Action::layer_add` has no limit | Confirmed (`action.cc:246-269`). |
| Phase-1 guards are `BLI_assert` only | Confirmed, but the list of callers is incomplete. There are about 15 call sites, including `fcurves_for_action_slot` (`action.cc:2589/2599`), `channelbag_for_action_slot` (`:2526`), `move_slot` (`:3053`), `keyframing.cc:643`, `action_iterators.cc:50` and `sequencer/intern/animation.cc:96,117`. |
| Code assumes layer 0 / strip 0 | Confirmed, and it goes further than the note says. NLA evaluation (`anim_sys.cc:2427` -> `fcurves_for_action_slot` -> first channelbag found), `move_slot` and the forward-compat write (`blenkernel/intern/action.cc:523`, "bottom layer, first Keyframe strip") also read only the first layer/strip. |
| "Evaluation of a second layer: never reached" | Partly wrong. The C++ unit tests (`evaluation_test.cc`, `action_test.cc`) build several layers and strips. No user path, Python call or operator does. |
| "NLA with layered actions: Not there" (`evaluation.cc:133`) | **Wrong.** Line 133 is a `BLI_assert_msg` inside `animsys_construct_orig_pointer_rna`. It only says that the trick of writing NLA strip *control* values back to the original was not ported to the layered evaluator. The NLA itself evaluates slotted actions per strip slot (`anim_sys.cc:2427,2495-2529,2956`). Test r1: one action, two slots, two objects animated only by NLA strips give Alice 0/5/10 and Bob 0/-3.5/-7 at frames 1/6/11. A second strip on a new track with `blend_type='ADD'` adds on top (Alice.x = 10 + 5 = 15). NLA strips also auto-pick a slot by name, the same way animation data does. |
| Operators that combine animation (not tested) | Now tested (r4). `anim.merge_animation` moves the other objects' slots into the active object's action, on layer 0 / strip 0. `anim.separate_slots` splits them into one action per slot. Neither creates a layer or a strip. The only non-test callers of `layer_add`/`strip_add` work on new or empty actions: `anim_channels_edit.cc:5295,5364`, `anim_asset_ops.cc:126`, `versioning.cc:98`, plus `layer_keystrip_ensure` (also used by the FBX importer). **No existing operator can produce a second layer or strip.** |
| No UI for layers | Confirmed (no `layers` in `space_dopesheet.py`, `space_graph.py` or `space_nla.py`, apart from grease pencil). |

### 2. Slots
| Claim | Verdict |
|---|---|
| `slots.new`, slot per character, shared slot, `action_suitable_slots`, channelbag API, legacy `fcurves`/`groups`/`id_root` gone | Confirmed (rerun). |
| "o1 got the first suitable slot", "o2 auto-picked the first suitable slot not used by another user" | **Wrong; the test was confounded.** The objects were named `Char1`/`Char2` and the slots `OBChar1`/`OBChar2`, so the names matched. The rule (`generic_slot_for_autoassign`, `action.cc:1359-1448`) is: (1) `last_slot_identifier`, also trying its `XX`/typed variant; (2) a slot whose identifier equals the ID name, e.g. `OB` + object name; (3) the only slot, if it is untyped; otherwise (4) **nothing**. Whether a slot is already used is never checked. r2 results: object `Alice` gets None. `Char2` gets `OBChar2` even while `OBChar1` is free. `Bob` with `last_slot_identifier="OBChar2"` *shares* `OBChar2` with `Char2`. `Suzanne` on an action whose only slot is `OBCube` gets None, by design (comment at `action.cc:1428-1439`). |
| `last_slot_identifier` as a hint | Confirmed. It takes priority over the name match and can make a second object share a slot that is already in use. |
| Shape keys and materials: "nothing is auto-picked" | **Wrong as a rule.** They follow the same name rule. A Key datablock named `Key` picks a slot `KEKey`, and material `M` picks `MAM` (r2 G3, H). In the spike no KEY/MATERIAL slot existed when the action was assigned, and the KEY slot was named `Smile_key`. |
| UI path vs Python | Same code. Setting `animation_data.action` from either goes through `rna_AnimData_action_set` (`rna_animation.cc:213`) -> `assign_action` -> `generic_assign_action` -> `generic_slot_for_autoassign`. |
| Missing from the note | If nothing is picked, the ID has the action but no slot, so no animation plays. Keying it then *creates a new slot* named after the ID (`assign_action_ensure_slot_for_keying`, `action.cc:1250-1302`); r2 E/I produced `OBAlice` and `MAOther`. A tool must set `action_slot` explicitly and not rely on auto-pick. |

### 3. Key types
| Claim | Verdict |
|---|---|
| All six types: read, write, insert with `keytype=`, survive save/reload; evaluation ignores type | Confirmed (rerun). |
| Python `keyframe_insert` ignores `tool_settings.keyframe_type` | Confirmed. Default `BEZT_KEYTYPE_KEYFRAME` at `bpy_rna_anim.cc:363`. `fcurve.keyframe_points.insert` ignores it too (r3). The operator `anim.keyframe_insert` uses it (`keyframing.cc:371`): with the setting at EXTREME it made 9 EXTREME keys (r3). This closes the "operator keying" item. |
| GENERATED not protected; `bake_action` replaces it | Confirmed. Bake writes only `co` and `interpolation`, so the new keys are KEYFRAME. |
| "No code in this tree creates GENERATED keys" | **Wrong.** `scripts/startup/bl_operators/copy_global_transform.py`: `object.fix_to_camera` keys with `keytype='GENERATED'` (:632, :744). It overwrites only frames with no key or a GENERATED key, and leaves every other type alone as a manual key (:774-782). `object.delete_fix_to_camera_keys` removes GENERATED keys (:785-801). This is Blender's own "generated = safe to overwrite, other types = anchors" convention, and the closest existing model for tween anchors. `bpy_extras.anim_utils.AutoKeying.options(keytype=...)` (:837-905) is the helper it uses. |
| Missing from the note | Re-keying a frame that already has a key **keeps the old type**: `insert_bezt_fcurve` -> `replace_bezt_keyframe_ypos` (`animrig/intern/fcurve.cc:148-183`) copies the value and selection but not the type, unless `INSERTKEY_OVERWRITE_FULL` is set (only paste does that). The spike saw this (GENERATED stayed GENERATED) but didn't explain it. To promote a key, a tool must set `.type`. |
| `action.select_by_type`, `action.keyframe_type`: "C++ only, editor needed" | **Corrected.** They run in background from Python with `context.temp_override(window, area, region)` on an area switched to `DOPESHEET_EDITOR` (r3). `select_by_type` with GENERATED, and with EXTREME plus extend, selected the right keys, and `keyframe_type(type='BREAKDOWN')` converted them. The `select_by_type` poll also accepts the Graph Editor. |
| `action.select_grouped`, `graph.keyframe_type` "exist" | **Wrong.** Neither is registered (`'select_grouped' in dir(bpy.ops.action)` is False, and calling it gives "could not be found"). `hasattr(bpy.ops.X, name)` is always True, so the check proved nothing: the spike's own output said that `select_key_type` "exists" too. The Graph Editor has no key-type operator (no `keyframe_type` op in `space_graph`). |
| No Dope Sheet filter by key type | Confirmed (r3 lists all `DopeSheet` properties). There is "Select > Type" (`space_dopesheet.py:731`). |

## Corrected conclusions

**Add as Layer.** Action layers can't be used today, and BFA shouldn't unlock them. RNA refuses a second layer, nothing exposes influence or mix mode, and upstream says its mixing maths may change. NLA, `move_slot`, channel lookup and the forward-compat writer all read only layer 0, so a BFA file with two layers would play and edit inconsistently, in both BFA and Blender. But the note is wrong that NLA doesn't work with layered actions. NLA strips take an action plus a slot, evaluate correctly, and blend with Replace/Add/Subtract/Multiply/Combine and influence, all from Python. So "Add as Layer" can ship now as "add a strip on a new NLA track above, with blend Add or Combine". That is real layering on supported data; it isn't a fallback. "Insert at Playhead" stays the simple mode.

**One action, one slot per character.** Works from Python, with one correction: there is no "first free slot" auto-pick. Assignment picks a slot only by `last_slot_identifier` or by an exact ID-name match (`OB<object name>`, `KE<key name>`, `MA<material name>`), and it never checks whether the slot is already used. A missed match leaves the character unanimated, and keying it then adds a new slot. The feature must set `animation_data.action_slot` (or `nla_strip.action_slot`) explicitly. `anim.merge_animation` and `anim.separate_slots` already combine and split per-character slots.

**Key types as tween anchors.** Usable, as the note says, and Blender already has the model: "Fix to Scene Camera" writes GENERATED keys, treats every other type as a manual anchor, overwrites only GENERATED, and has "Delete Generated Keys". Follow that convention. Note three points: a re-key keeps the existing type, operator keying uses the tool-setting type while Python keying does not, and `bake_action` turns everything into KEYFRAME. The Dope Sheet operators for selecting and setting types can be driven from Python with a context override.

## Still unverified
- Anything in a window: drag and drop of clips, popups, NLA tweak mode on a slotted strip.
- Depsgraph evaluation of Key and Material slots: r2 checked only assignment and keying, and r1 covered objects only.
- NLA Combine mode with quaternion rotations on a slotted action.
- Debug-build assert behaviour; library or override actions.
- What a file with two action layers (made through C++) does in stock Blender. This was inferred from the source only, not run.
