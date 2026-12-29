# Rigging kit, Tier 1: from prototype to reviewable pull requests (#7201)

The rigging kit lets an artist build a rig by dragging ready-made limbs onto a model, and turn their own bones into new parts for the shelf. The prototype works, but it is 21 414 lines of Python in one piece, which nobody can review. This plan cuts it into 14 stacked pull requests on the development branch `anim-2027-rigging-kit`. Each one turns on and off cleanly without the later ones. Behaviour stays as it is in the prototype; only dead code, leftovers and the convention breaks listed here change. The add-on lands in `scripts/addons_core/bfa_rigging` and stays off by default while it is research.

## 🎨 What each slice gives the artist

| # | Slice | What you can do after it |
|---|---|---|
| 1 | Assets and their rules | Turn the add-on on; arm, leg and spine appear as assets in the Asset Browser |
| 2 | Reading a mesh | Nothing visible yet: the kit can find limbs and joints in a mesh |
| 3 | Building bones | Nothing visible yet: a script can build an arm, leg or spine with controls |
| 4 | Safe building | Nothing visible yet: a build that fails leaves the scene as it was |
| 5 | The Build Rig from Assets tool | Add > Armature > Rig from Assets, the tool, its panels, Build, Cancel, Remove |
| 6 | Drag and handles | Drag a limb from the shelf onto the model, correct its joints, Build |
| 7 | Skin and pose | The mesh follows the new bones; switch and snap between IK and FK |
| 8 | Mirror, snap, sockets | Build both sides at once, snap handles, plug an arm into a spine |
| 9 | The guide | A strip at the bottom of the view says what to do next, with buttons |
| 10 | Make Armature Asset | Turn your own bones into an asset and edit its details |
| 11 | Guided steps, picture, Test Drop | Be led through making an asset, give it a picture, try it at once |
| 12 | Flat characters: reading | Nothing visible yet: the kit can read cutout characters |
| 13 | Flat characters: building | Drop limbs on a flat cutout character and build it |
| 14 | Icons, translations, manual | Final icons, translated text, manual notes |

---

# 🔧 Technical body

## 0. Working rules for every slice

**Line counts** are lines of the prototype, before removals and formatting. All 14 slices add up to the 21 414 lines. Two things move them:

- Removing dead code (section 3) takes about 450 lines out, mostly in slice 2.
- `make format` wraps at 120 characters. 2042 lines are longer, 194 of them over 180. Estimate: about +12 %. This is not measured. Slices 5 and 10 then come to about 3100 and 2600 lines, above the 2500 aim but under the 4000 cap. Slice 5 can shed about 120 lines (side header, options and flip entries) to slice 6 if needed.

**The guard: stand-in modules.** The import graph is acyclic at the top level, but 24 modules call each other from inside functions. So a slice often calls a module that comes later. Do not wrap those calls in `if`. Ship the later module early, under its final file name, as a few inert lines; the later slice replaces the whole file. Callers never change.

```python
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - stand-in until slice 11 (#7201), replaced as a whole
WZ = {}


def active():
    return False


def end(*_args, **_kwargs):
    pass
```

Two more forms, only where a file is cut across slices:

- **Function cut:** the function is left out and added later at its prototype position. Allowed only if nothing shipped calls it.
- **Line cut:** one line marked `# BFA - slice N (#7201)` that slice N removes or restores.

`grep -rn "stand-in until slice\|BFA - slice" scripts/addons_core/bfa_rigging` must list only later slices in every PR, and nothing after slice 13.

**The final check.** After slice 13, format the prototype and the add-on with the same formatter and compare them. The difference must contain only the items of sections 3 and 4. Do file renames after this check, never before.

**Branches.** Each slice branches from the previous one and its PR targets the previous branch. Open every PR with the merge order list. Merge a PR only when its base reads `anim-2027-rigging-kit`. Titles use the parent issue #7201; if a slice gets its own sub-issue, use that number.

**In every PR:**

- Full SPDX header, including `SPDX-FileCopyrightText`. All 37 modules have only the licence line today.
- Comments give the reason. Drop review and round history.
- User-visible words go through `iface_`, `tip_` or `rpt_` (section 4).
- `tests/test_register.py` passes. It turns the add-on on and off twice, checks that no class, property, handler or key is left, and that nothing is printed.

## 1. Dependency graph

### 1.1 Modules, imports and size

"Top" is imported when the module loads. "Lazy" is imported inside functions and is not already in Top.

| Module | Lines | Top | Lazy | Slice |
|---|---|---|---|---|
| `__init__` | 64 | all modules | – | 1, grows |
| contract | 614 | – | drop limb tube | 1 |
| shelf | 90 | – | partedit_ui | 1, 6, 10 |
| placement | 209 | – | – | 2 |
| proxy | 114 | – | – | 2 |
| tube | 486 | placement | – | 2 |
| limb | 944 | proxy tube | – | 2 |
| guess | 590 | limb tube | contract | 2 |
| build | 1266 | – | refit restore | 3, 7 |
| refit | 1274 | build contract | – | 3 |
| attach | 330 | – | – | 4 |
| bias | 153 | – | entry | 4 |
| prefs_aa | 9 | – | – | 4 |
| restore | 557 | – | build | 4 |
| drop | 1916 | attach bias build guess limb placement prefs_aa restore tube | adjust contract entry flat flat_attach flat_chain flat_ui hint overlay partedit refit tool wizard | 4, 6 |
| entry | 283 | adjust | adjust_ui tool | 4, 5 |
| adjust | 971 | attach build drop limb | contract entry flat_ui keep mirror placement refit restore | 5, 7 |
| adjust_ui | 876 | adjust heard mirror | entry flat_ui partedit partedit_ui picture restore states testdrop tool wizard | 5, 8, 10 |
| heard | 14 | – | – | 5 |
| keep | 270 | – | adjust drop flat | 5 |
| tool | 610 | adjust partedit wizard | adjust_ui drop editor entry keep overlay restore testdrop | 5, 10, 11 |
| mirror | 430 | adjust attach build contract drop limb | entry flat flat_chain partedit restore | 5, 8 |
| editor | 805 | adjust drop heard hint mirror overlay partedit wizard | flat_ui states tool | 6, 8, 9 |
| overlay | 1422 | adjust drop mirror prefs_aa | editor entry flat_ui hint partedit refit states tool wizard | 6, 9, 10 |
| ops | 427 | – | – | 7 |
| hint | 265 | adjust contract mirror partedit testdrop wizard | adjust_ui editor entry flat_ui overlay states tool | 9, 10, 11 |
| partedit | 1118 | adjust contract drop prefs_aa tile | entry overlay picture refit states tool wizard | 10 |
| partedit_ui | 665 | contract drop heard partedit | build refit states testdrop wizard | 10 |
| states | 278 | adjust contract partedit wizard | entry overlay | 10 |
| tile | 65 | – | – | 10 |
| wizard | 1006 | adjust contract heard partedit prefs_aa refit tile | overlay tool | 11 |
| picture | 261 | heard | tool | 11 |
| testdrop | 261 | adjust partedit | contract drop entry mirror refit restore tool | 11 |
| flat | 481 | – | – | 12 |
| flat_chain | 1307 | – | flat | 12 |
| flat_attach | 262 | flat | – | 13 |
| flat_ui | 721 | flat flat_attach flat_chain | adjust drop entry limb mirror tube | 13 |

### 1.2 Cycles

- **Top level:** none. Keep it so; a new top-level import can break start-up.
- **With lazy imports:** one cycle of 24 modules: adjust, adjust_ui, bias, build, contract, drop, editor, entry, flat_ui, guess, hint, keep, mirror, overlay, partedit, partedit_ui, picture, refit, restore, shelf, states, testdrop, tool, wizard.
- **Outside the cycle:** attach, flat, flat_attach, flat_chain, heard, limb, ops, placement, prefs_aa, proxy, tile, tube. These are the easiest to review on their own.

### 1.3 Registration

Order today: `drop, ops, adjust_ui, partedit_ui, shelf, wizard, entry, picture, states, testdrop, editor, overlay, tool`. Unregister runs in reverse. Keep this order and insert each module at its place when its slice arrives. `tool` must be last, because its keymap names operators of `editor`.

| Module | Classes | Properties | Handlers, timers, keys | Added to stock UI |
|---|---|---|---|---|
| shelf | asset shelf `VIEW3D_AST_bfa_rig_parts` | – | – | tag in `VIEW3D_AST_object.hidden_tags`; asset library entry in Preferences |
| drop | drop_part, remove_last | WindowManager `bfa_rig_variant`, `_flip_root`, `_max_radius` | draw handlers and timer only during a drag | – |
| ops | snap_fk_to_ik, snap_ik_to_fk, switch_ikfk, switch_parent; panel `VIEW3D_PT_bfa_rig` | – | – | – |
| adjust_ui | 15 operators; sidebar panels `VIEW3D_PT_bfa_rig_asset`, `_make`; tool shelf panels `_tools_build`, `_tools_make` | WindowManager `bfa_rig_adj_*` (5), Scene `bfa_rig_snap` | – | `VIEW3D_HT_tool_header`, `VIEW3D_PT_tools_armatureedit_options` |
| partedit | gizmo `BFA_RIG_GT_part_handle`, group `BFA_RIG_GGT_part` | WindowManager `bfa_rig_pe_*` (10), `bfa_rig_library_folder` | – | – |
| partedit_ui | preferences `BFA_RIG_AP_prefs`, menu `BFA_RIG_MT_part_names`, 17 operators | – | undo_post, redo_post, load_post | – |
| wizard | 9 operators | WindowManager `bfa_rig_wiz_name`, `_accepts` | own handlers | – |
| entry | say, armature_assets_add; menu `BFA_RIG_MT_armature_asset` | WindowManager `bfa_rig_disp_*` (6) | – | `VIEW3D_HT_header.mode_hooks`, `VIEW3D_MT_edit_armature`, `VIEW3D_MT_armature_add`, `VIEW3D_PT_overlay` |
| picture | 3 operators, preview collection | – | – | – |
| states | asset_bones | – | – | – |
| testdrop | test_back, test_again | – | – | – |
| editor | tool_hover, tool_press, tool_grab, tool_key, guide_press; group `BFA_RIG_GGT_move` | – | – | – |
| overlay | gizmos `BFA_RIG_GT_guide`, `BFA_RIG_GT_canvas`; group `BFA_RIG_GGT_guide` | – | fade and tooltip timers | – |
| tool | tools `bfa_rig.asset_tool`, `bfa_rig.make_tool` | – | save_pre, load_pre, load_post, undo_post, redo_post; two 3D View draw handlers; a 0.15 s timer (not in background mode); add-on keys Ctrl Z and Ctrl Shift Z in `Screen` | tool bar, Armature Edit Mode |

## 2. The slices

### 2.1 Overview

| # | Branch slug | Lines of code | Data | Main risk |
|---|---|---|---|---|
| 1 | `rigkit-01-contract-library` | 725 | parts.blend, 3 pictures, 1 interface hunk | stale library path in Preferences |
| 2 | `rigkit-02-mesh-reading` | 2343, about 1960 after removals | – | removing the old finder |
| 3 | `rigkit-03-build-bones` | 1959 | 1635 lines of recipe JSON | recipe changes nobody notices |
| 4 | `rigkit-04-drop-state-restore` | 2483 | – | the cut through `drop.py` |
| 5 | `rigkit-05-build-tool` | 2796 | 2 interface hunks, tool icon | largest slice, most stand-ins |
| 6 | `rigkit-06-drag-and-handles` | 2308 | – | mouse behaviour, only visible in a window |
| 7 | `rigkit-07-binding-posing` | 1016 | – | writes to the artist's meshes |
| 8 | `rigkit-08-mirror-snap-sockets` | 402 | – | wrong side fitted |
| 9 | `rigkit-09-guide` | 701 | – | 2D gizmo passes |
| 10 | `rigkit-10-make-asset-details` | 2350 | tool icon | overwriting an artist's armature |
| 11 | `rigkit-11-guided-steps-test-drop` | 1560 | – | Test Drop leaves something behind |
| 12 | `rigkit-12-flat-reading` | 1788 | – | hard to judge without pictures |
| 13 | `rigkit-13-flat-building` | 983 | – | touches the 3D path |
| 14 | `rigkit-14-icons-translations` | – | 11 SVG, 2 `.dat`, `toolbar.blend`, `.po` | needs a C++ build |

### 2.2 When each stand-in exists

| Stand-in | From | Replaced in | Must provide |
|---|---|---|---|
| limb | 1 | 2 | `FINDERS = {}` |
| tube | 1 | 2 | `SPECS = {}` |
| flat | 4 | 12 | `is_flat` → False, `scene_of`, `clear` |
| flat_chain | 4 | 12 | `side_of`, `torso_of` |
| flat_attach | 4 | 13 | `attach`, `restore` |
| flat_ui | 4 | 13 | `state`, `blocked`, `snapshot` → None; `parent_questions` → []; `loose_words` → ""; `_batches = {}`; `APART`; no-ops `click, draw_adjust, draw_state, flip, legend, lying_recipe, other_limb, pending, replug, restore, settle_pair, status_text` |
| mirror (part of the file) | 5 | 8 | real: `remove_built`, `_remove_built`. Inert: `on` → False, `twin_of` → None, `partner_for` → (None, ""), `follow`, `pair_built`, `centre_of`, `model_middle`, `reflect` |
| editor | 5 | 6 | `busy` → False, `register`, `unregister` |
| overlay | 5 | 6 | `draw_view`, `draw_pixel`, `forget`, `register`, `unregister` |
| hint (part of the file) | 5 | 9 | real: `ctrl_words`, `plural`, `build_text` |
| partedit | 5 | 10 | `PE = {}`, `active` → False, `end_session`, `library_folder` → "", `_shown` → False, `_draw_labels` |
| wizard | 5 | 11 | `WZ = {}`, `active` and `wanted` → False, `end`, `step`, `draw`, `draw_header`, `draw_sidebar`, `register`, `unregister`. In slice 10 also `begin`, see there |
| testdrop | 5 | 11 | `LATER = {}`, `MARK`, `info` → None, `rigs` → [], `end`, `in_view`, `start`, `watch`, `register`, `unregister` |
| states | 5 | 10 | `selected_entry` → None, `draw_tints`, `register`, `unregister` |
| picture | 10 | 11 | `PICKED`, `clear`, `draw`, `register`, `unregister` |

This list comes from a static scan of attribute use. Calls through `getattr` or a stored function are not in it, so run the slice's tests with warnings visible before trusting a stand-in.

---

### Slice 1: contract, library, skeleton (725 lines)

- **PR title:** `Feat: 3D View > Asset Shelf > Rigging Kit - Armature assets and their contract #7201`
- **Whole files:** `contract.py` (614), `__init__.py` (64, registers only `shelf`), `parts.blend`, `part_{arm,leg,spine}_preview.png`, `README.md`, `tests/test_register.py`.
- **From `shelf.py` (47):** constants, `is_part`, `register_library`, `unregister_library`, and in `register`/`unregister` the library and the hidden tag. Not yet the shelf class.
- **Stand-ins:** limb, tube. The calls from `contract` to `drop` sit inside `try` and need nothing.
- **Interface hunk** in `scripts/startup/bl_ui/space_view3d.py`, class `VIEW3D_AST_object`. It is needed now: once the library is registered, its assets would also show in the Object Mode shelf.

```python
    # BFA - add-ons list asset tags here to keep their assets out of the Object Mode shelf
    hidden_tags = set()
    ...
        # in asset_poll, before the final return
        if cls.hidden_tags and any(tag.name in cls.hidden_tags for tag in asset.metadata.tags):
            return False
```

- **Fix here:** `register_library` never updates the path of an existing entry, so an upgrade or a second install shows assets of the old folder. Update the path, as `partedit.register_library` already does. Also decide whether the entry goes away on disable (question 1).
- **Tests:** test_register exists. Write `test_contract.py`: read the contract of all three shipped assets, refuse a broken one with a clear message, no asset with the tag in the Object Mode shelf poll, library path refreshed.
- **Pictures:** the three assets in the Asset Browser.
- **Risk: low.** The library entry is saved in user preferences.

### Slice 2: reading a mesh (2343 lines, about 1960 after removals)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Rigging Kit - Find limbs and joints in a mesh #7201`
- **Whole files:** `limb.py` (944), `guess.py` (590), `tube.py` (486), `placement.py` (209), `proxy.py` (114).
- **Replaces stand-ins:** limb, tube.
- **Remove here:** the old "tube" finder and the other dead functions of these files (section 3.1). What is left of `tube.py` is mainly the specification of the limb kinds.
- **Note:** `proxy.py` uses the voxel Remesh modifier for dense meshes. `limb` falls back to the real mesh when the proxy fails.
- **Tests:** m1_finder, m1_spine and g1_guess call the finder directly and run as they are; m1_leg makes one call into `drop`, so cut it out. Write `test_reading.py`: arm, leg and spine on the 3D test body, joints within a tolerance.
- **Pictures:** one drawing of the found joints over the body.
- **Risk: low to medium.** Numeric code. Compare the joints before and after the removals on all test bodies.

### Slice 3: building bones (1959 lines, plus 1635 lines of JSON)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Rigging Kit - Build limbs from recipes #7201`
- **Whole files:** `refit.py` (1274), `recipes/{arm,leg,spine,chain2,chain3}.json`.
- **From `build.py` (685 of 1266):** everything except the binding functions listed in slice 7. Included on purpose: `_is_bound`, `_write_group`, `ensure_hold`, because slices 4 and 5 call them.
- **Not reachable yet:** binding runs only when a mesh is passed, and no caller passes one. `restore.BASE` is only reached through `made_by_kit` during a removal.
- **Tests:** the existing build sets all go through `drop` and start in slice 4, so this slice needs its own. Write `test_build.py`: every recipe at three sizes and rotations; bone names, parents, rest matrices, constraints and collections; one FK and one IK pose.
- **Pictures:** arm, leg and spine built, shown in Pose Mode.
- **Risk: medium.** IK needs a build with the IK solvers on (section 5.1). Without them the constraints do nothing and a test can pass wrongly, so test first that IK moves a bone.

### Slice 4: from target to built rig, all or nothing (2483 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Rigging Kit - Build at a target and undo failed builds #7201`
- **Whole files:** `restore.py` (557), `attach.py` (330), `bias.py` (153), `prefs_aa.py` (9).
- **From `drop.py` (1295 of 1916):** all state functions (`definition_from_object` to `_build_from_state`), and the highlight data functions `silhouette_prepare`, `build_highlight`, `light_highlight`, `ensure_highlights`. The last four compute arrays only, and `get_cache` needs them.
- **Left for slice 6:** `view3d_under_mouse`, `_circle`, `_tangent_basis`, `preview_geometry`, `_draw_faces`, `silhouette_edges`, `_draw_target`, `_draw_polylines`, `_draw_preview`, `DropSession`, `_redraw_3d`, `BFA_RIG_OT_drop_part`.
- **From `entry.py` (139):** `disp`, `show_shelf`, `new_armature`, `starter_untouched`, `back_to_edit` and constants. Leave out the top import of `adjust` until slice 5 (line cut).
- **Stand-ins:** flat, flat_chain, flat_attach, flat_ui.
- **Binding off:** one line cut in `attach.skin_info`: `offered=False, default=False`. Slice 7 restores it. Then `_rebind`, `read_dense_weights` and `held_by` are not reached.
- **Remove here:** `remove_last_built`, `last_built_valid` and the operator `remove_last` (section 3.2). Keep `LAST_BUILT`; `adjust._build_new` uses it.
- **Tests:** a1_robot, m2_build, m4_flow, m5_second, m7_scale; from m8_remove only what doesn't use Remove Last. Their checks on skin weights wait for slice 7. Write `test_restore.py`: make a build fail halfway, then compare the scene with the one before it (objects, bones, weights, modifiers, parents, drivers).
- **Pictures:** before and after a build on the 3D body.
- **Risk: medium to high.** This is the deepest cut through a file. Review `drop.py` side by side with the prototype.

### Slice 5: the Build Rig from Assets tool and its session (2796 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Tool Shelf - New Build Rig from Assets tool #7201`
- **Whole files:** `keep.py` (270), `heard.py` (14).
- **`adjust.py` (963):** all except `reskin` (slice 7).
- **`adjust_ui.py` (665):** all except the mirror and snap parts (slice 8) and the Make parts (slice 10). Line cuts in `entries` and `register`.
- **`entry.py`:** the rest (144).
- **`mirror.py` (157):** `remove_built`, `_remove_built`, constants, plus the inert functions of section 2.2.
- **`tool.py` (583):** all except `BFA_RIG_WT_make`, `_draw_make_settings` and `_drop_test`. The predicates `make_on`, `wizard_on`, `details_on` and `making` ship now; they return False because the Make tool isn't registered.
- **Key map guard:** the tool names operators of `editor`, which arrive in slice 6. Ship `bl_keymap = ()` and leave out the two `Screen` keys (line cuts). Slice 6 restores both.
- **Binding off, second cut:** `adjust._build_new` calls `attach.follow_pieces` for a group of more than `GROUP_SKIN_MAX` meshes whatever the skin option says, and that writes vertex groups and an Armature modifier. Line cut until slice 7.
- **Interface hunks** in `VIEW3D_HT_header`, for the button beside the mode menu:

```python
    bl_space_type = 'VIEW_3D'
    mode_hooks = []  # BFA - add-ons append fn(layout, context), drawn beside the mode menu
    ...
        # in draw(), after the "object.mode_set" menu in `sub`
        for hook in VIEW3D_HT_header.mode_hooks:  # BFA - see mode_hooks
            try:
                hook(sub, context)
            except Exception:  # a broken add-on must not take the whole header away
                import traceback
                traceback.print_exc()
```

- **Tool icon:** `ops.armature.rig_build_from_assets.dat` inside the add-on, loaded by absolute path. Slice 14 moves it.
- **What works:** Rig from Assets opens an armature with the tool, panels and menus. Existing assets can be selected in the panel, removed, flipped, kept over save and load, and built. There is no way to add an asset with the mouse yet; tests add them by script. Say so in the PR.
- **Tests:** t_undo, h0_register, and from t_join: save_load, undo_build, failed_build, remove_all; from t_finish: status_bar, remove_one, artists_collection; from t_tool: body3d, hand_made. Most of these must move from the flat test file to the 3D body (section 5.2). Do that first.
- **Window sets:** live_hdr, rv1, rv5.
- **Pictures:** Add menu, header button, tool shelf, sidebar.
- **Risk: high.** Undo and file handlers, a permanent timer and most stand-ins arrive together.

### Slice 6: drag from the shelf, handles (2308 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Asset Shelf - Drag limbs onto a model and adjust their handles #7201`
- **`drop.py`:** the rest (621).
- **`shelf.py` (43):** the class `VIEW3D_AST_bfa_rig_parts`. Line cut: the `partedit_ui.asset_context_menu` call waits for slice 10.
- **`editor.py` (677):** all except `_zones`, `_increment`, `scene_snap` (slice 8) and `guide_press` (slice 9). Until slice 8 give `_Drag` inert versions: `_zones` → [], `_increment` → 1.0, `scene_snap` → `(at, "")`.
- **`overlay.py` (967):** shapes, asset capsules, names, handles, bend arrow, drop preview, plus the small layout helpers `free_span`, `top_of`, `in_gizmos`, `forget`. Inert until slice 9: `layout`, `button_under`, `over`, `_draw_strip`.
- **Move:** `wizard.bottom` (7 lines) into `overlay`. The layout needs it in all modes, not only in the guided steps.
- **Restores:** the key maps of slice 5.
- **Tests:** t_join and t_split parts for hover and pick. Write `test_handles.py`: move, multi-select, undo and redo of handles, cancel. A drag itself needs a window.
- **Window sets:** live_t, live_shelf, live_j, live_bend, my_multi, my_more, rv2 (handles), rv3 (undo).
- **Pictures:** a drag over the body with the preview; handles after the drop; the built rig. A short clip is best here.
- **Risk: high.** Pointer behaviour can't be tested headless. Test with OpenGL and Vulkan.

### Slice 7: binding and posing (1016 lines)

- **PR title:** `Feat: 3D View > Pose Mode > Rig - Bind the mesh and switch between IK and FK #7201`
- **`build.py` (581):** `_keep_place, bind_mesh, _points_of, held_by, _rebind, _bone_dist, _dilate, _mask, _set_weights, bind_via_proxy, _nearest_index, _smooth_seams, _prune_far, _side_lock, finalize_weights, read_dense_weights, restore_dense_weights`.
- **`adjust.py`:** `reskin` (8). **Whole file:** `ops.py` (427).
- **Restores:** `attach.skin_info`.
- **Fix here:** the pose operators live only in the sidebar. Add them to the Pose Mode tool shelf and the Pose menu; the sidebar keeps the IK/FK slider. Replace the `SNAP_ON` icon on the switch operators.
- **Tests:** the 3D part of t_same (rest and posed matrices), r2_rebend (90 checks), "3d skinned" in t_tool. Write `test_binding.py`: weights sum to one, foreign groups untouched, shared or linked mesh data left alone.
- **Window sets:** r2_rebend_live, live_m.
- **Pictures:** the body in a pose; weights of one limb.
- **Risk: high.** This is the first slice that writes to the artist's mesh. The path for meshes above 40 000 vertices needs the Remesh modifier (section 5.1).

### Slice 8: mirror, snap, sockets (402 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Build Rig from Assets - Mirror, snapping and sockets #7201`
- **`mirror.py`:** the rest (273). **`editor.py` (71):** `_zones`, `_increment`, `scene_snap`.
- **`adjust_ui.py` (58):** `asset_mirror`, `snap_toggle`, `snap_entry`.
- **Already present:** socket search and plugging in `drop` and `adjust` ship earlier, because `make_state` uses them. This slice shows them during handle moves.
- **Tests:** r2_mirror (34), rh1 (13; its picture capture check waits for slice 11), t_scale (12), one_mirror in t_finish, mirror_beside and mirror_nothing_there in t_polish, sides and socket_pair_and_waiting_socket in t_split. Port the flat ones to the 3D body.
- **Window sets:** live_socket, my_view, the snap part of rv2, the mirror part of live_depth.
- **Pictures:** both arms from one drop; a lit socket; the Snap toggle.
- **Risk: medium.** `_fitted` reads the other limb from the mesh and may pick the wrong one on a model away from the armature's middle.

### Slice 9: the guide (701 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Build Rig from Assets - Guide with next steps and buttons #7201`
- **`hint.py` (195):** all except `_partedit`, `state_legend`, `_make_idle` (slice 10), `_wizard`, `back_button` (slice 11).
- **`overlay.py` (449 including the moved `bottom`):** text layout, buttons, tooltip, fade, strip, `BFA_RIG_GT_guide`, `BFA_RIG_GT_canvas`, `BFA_RIG_GGT_guide`.
- **`editor.py`:** `guide_press` (57).
- **Known workaround:** 2D gizmo groups are drawn twice per redraw (#7451). `_PASS`, `_PASSES` and `covered` count the passes, so the code works with one or two. Remove it after that fix is merged, in a PR of its own.
- **Tests:** t_polish (names, words, arrow), words_and_entries in t_split, r2_text (contrast), the text wrap test.
- **Window sets:** live_guide, live_polish, live_depth, r2_guide, wrap_layout.
- **Pictures:** the guide before a drop, with an asset selected and after Build; dark and light theme; a narrow view.
- **Risk: medium.** All text here is drawn by hand, so translation and long words matter. Check 1.0, 1.25 and 2.0 interface scale.

### Slice 10: Make Armature Asset, details and states (2350 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Tool Shelf - New Make Armature Asset tool #7201`
- **Whole files:** `partedit.py` (1118), `partedit_ui.py` (665), `states.py` (278), `tile.py` (65).
- **Cut parts:** `adjust_ui.py` (153: make_toggle, make_asset, asset_save, `_asset_of_bone`, `make_entries`, `emphasised`, both Make panels, their settings); `tool.py` (23: the Make tool); `hint.py` (35); `overlay.py` (13: `_legend_name`, `_legend_mark`).
- **Tool icon:** `ops.armature.rig_make_asset.dat`.
- **Bridge:** `wizard.begin(context, rig, subset=None)` in the stand-in calls `partedit.begin(context, rig, subset=subset)`, so Start opens the details with the first guess.
- **Why `states` is here:** it holds the saved copy and the record that stop Save from renaming or deleting an artist's armature. Never ship Save without it.
- **Fix here:** the "Asset Edit Mode" wording, the hidden registration errors, stale docstrings (sections 3 and 4).
- **Tests:** c_states (30). Split make_asset_and_rigs from t_tool: the details part here, the steps part in slice 11. Write: save, edit, save again, and compare the source armature.
- **Window sets:** live_n, live_r (details parts), rv4.
- **Pictures:** own bones, the details panel, the saved asset in the shelf.
- **Risk: high.** It writes files into the user's asset library.

### Slice 11: guided steps, picture, Test Drop (1560 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Make Armature Asset - Guided steps, picture and Test Drop #7201`
- **Whole files:** `wizard.py` (999, without `bottom`), `picture.py` (261), `testdrop.py` (261).
- **Cut parts:** `hint._wizard`, `hint.back_button` (35), `tool._drop_test` (4).
- **Replaces stand-ins:** wizard, picture, testdrop.
- **Tests:** c_testdrop (25), t_testdrop (4), the steps part of make_asset_and_rigs.
- **Window sets:** live_n, live_r, live_close, c_live.
- **Pictures:** each step once; Capture; a Test Drop on the body.
- **Risk: medium.** A Test Drop builds for real. Check that Back leaves no object, bone, group or modifier, also after undo and after save and load.

### Slice 12: flat characters, reading (1788 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Rigging Kit - Read flat cutout characters #7201`
- **Whole files:** `flat_chain.py` (1307), `flat.py` (481).
- **Replaces stand-ins:** flat, flat_chain.
- **Guard:** none beyond the stand-in. `flat_ui.state` decides whether a drop takes the flat path, and the stand-in still returns None. The only visible change is that a flat cutout no longer gets the white highlight during a drag, because `is_flat` is real now. Until slice 13 a drop on a cutout uses the 3D guesses; say so in the PRs from slice 6 on.
- **Tests:** f_finder goes through the drop, so it waits for slice 13. Write `test_flat_reading.py`: read the flat test character with `flat` and `flat_chain` directly and compare the joints with the known ones.
- **Pictures:** found joints over a cutout character.
- **Risk: low.** Nothing calls it yet.

### Slice 13: flat characters, drop, correct, attach (983 lines)

- **PR title:** `Feat: 3D View > Armature Edit Mode > Build Rig from Assets - Flat cutout characters #7201`
- **Whole files:** `flat_ui.py` (721), `flat_attach.py` (262).
- **Tests:** f_finder; flat_path, flat_mirror, same_kind_pair in t_tool; flat_follow in t_split; my_flat, my_links, t_mirror_op, r2_reflat, t_build, t_parents, t_guards, my_mirror.
- **Window sets:** live_fl, my_flatlive.
- **Then:** run every 3D set again and do the final check of section 0.
- **Pictures:** a cutout character before, during and after.
- **Risk: medium.** The shared functions in `drop`, `adjust` and `mirror` now take their flat branches.

### Slice 14: in-tree icons, translations, manual notes

- **PR title:** `Icon: 3D View > Armature Edit Mode > Rigging Kit - Icons and translations #7201`

**An SVG interface icon** needs three files, then a C++ build:

1. `release/datafiles/icons_svg/<name>.svg`
2. the name in the SVG list of `source/blender/editors/datafiles/CMakeLists.txt`, in alphabetical order
3. `DEF_ICON_COLOR(<NAME>)` in `source/blender/editors/include/UI_icons.hh`, in alphabetical order

Then Python uses `icon='<NAME>'`.

**A tool shelf icon** needs:

1. the source meshes in the `Export` collection of `release/datafiles/icons_blend/toolbar.blend` (Git LFS)
2. `release/datafiles/icons/ops.armature.<name>.dat`, exported with `make icons_geom` (Git LFS)
3. the name between `BEGIN ICON_GEOM_NAMES` and `END ICON_GEOM_NAMES` in the same `CMakeLists.txt`; the install step reads this list

Then the tool uses `bl_icon = "ops.armature.<name>"` and the copy inside the add-on goes.

| Drawn icon | Replaces | Used for |
|---|---|---|
| rig_build_from_assets | `ASSET_MANAGER` | header button, Rig from Assets in the Add menu, tool icon |
| rig_make_asset | the add-on's own tool icon | Make Armature Asset, tool icon |
| rig_asset_build | `CHECKMARK` | Build |
| rig_asset_remove | `TRASH` | Remove |
| rig_asset_flip_root | `ARROW_LEFTRIGHT` | Flip Root |
| rig_asset_flip_bend | `UV_SYNC_SELECT` | Flip Bend |
| rig_asset_mirror_other_side | `MOD_MIRROR` | Mirror |
| rig_handle_move_selected | stock icon | Move selected handles |
| rig_asset_start | `BONE_DATA` | Start |
| rig_asset_edit | `GREASEPENCIL` | Edit Armature Asset |
| rig_asset_save | `ASSET_MANAGER` in the details, `CHECKMARK` in the guided steps | Save Armature Asset |

Check each pair against the code while swapping. Places to change: `entries`, `flip_entries` and `make_entries` in `adjust_ui`; the buttons in `hint`; `overlay.BUTTONS`; `entry`; the shelf context menu. Stock icons that stay: `X` for Cancel, `MAKE_SCREENSHOT` for Capture, `FILE_FOLDER` for Load.

- **Translations:** section 4.2. **Manual:** one page per tool and one on making assets, as notes in the PR.
- **Do not** add the add-on to the default list in `source/blender/blenkernel/intern/blendfile.cc`.
- **Pictures:** all icons at 16 px in dark and light theme.
- **Risk: low**, but it needs a full build on all platforms.

## 3. Leftovers to remove or rename

### 3.1 Dead code (no caller in the add-on, not used by tests)

| Where | What | Evidence | Slice |
|---|---|---|---|
| tube | `Cast, _run, find_axis, _walk, _trim_growth, find_tube, _try, _done` (289 lines) | only reached when `drop.FINDER` is "tube"; it is always "limb" | 2 |
| drop | `FINDER` and its three "tube" branches | constant never changed | 4 |
| placement | `longest_axis, orient_template, place_part`, `thickness_centre`, `_body_cache` | no caller; `thickness_centre` only from the tube finder | 2 |
| limb | `_components` | no caller | 2 |
| refit | `bone_closure, rest_lengths` | no caller | 3 |
| overlay | `_shader` | no caller | 6 |
| wizard | `_lines`, `COL_JOINT` | no caller | 11 |
| `__init__` | `reload_all`, `_modules` | no caller | 1 |
| partedit | `_handlers()` | returns an empty list | 10 |
| partedit_ui | the `compact=False` branch of `draw_settings` | only called with `compact=True` | 10 |
| contract, drop, guess, tube | `FINDER_USES`; `COL_OK, SEED_OUT, HL_MAX_EDGES`; `ROOT_WORDS`; `BEYOND_MAX` | never read | with the file |
| adjust, drop, editor, flat_attach, guess, ops, refit | unused imports | name never used in the module | with the file |

### 3.2 Unreachable or test-only

- **`remove_last`** with `remove_last_built` and `last_built_valid`: no button, key or test. It also makes every build read dense weights. Remove in slice 4. `drop.BUILT_EARLIER` goes with them, since nothing else reads it: slices 5 (`adjust._build_new`, two lines), 5 (`mirror.remove_built`) and 11 (`testdrop`) leave out their lines that write it. Each of them lies on a path that every Build, Remove or Back takes, so a forgotten one shows at once.
- **`part_make`** ("Armature Asset Wizard") and **`wizard_start`**: registered, but no caller. Remove in slices 10 and 11. The contract error text still names the first one; change it.
- **Drop outside Armature Edit Mode**, building at release: the shelf shows only in Edit Mode, so only a script reaches it. See question 3.
- **Keep** `adjust_undo`, `adjust_redo`, `part_undo`, `part_redo`. They have no button but the keys run them.
- **Logs for tests:** `drop.INVOKES`, `CACHE_LOG` and `SIL_LOG`, `flat_ui.DRAW_LOG`, `overlay.LABELS` and `HINT`. The first two grow without limit. Bound them with `del INVOKES[:-50]` after each append; the window sets slice the list, so a `deque` would break them.
- **Readers for older prototypes:** the renaming of "Rig Kit Parts" and "Rig Kit User Parts" (shelf, partedit) and `contract.from_legacy`. Before removing `from_legacy`, check that the assets in `parts.blend` store `bfa_rigging_part` and not `bfa_part_recipes`. This has not been checked.

### 3.3 Debug output

About 38 `print("BFA_RIG ...")` lines in adjust, adjust_ui, drop, editor, entry, flat_ui, keep, partedit, partedit_ui, shelf, testdrop, tool and wizard. Remove them, or put them behind `bpy.app.debug_python`. Some window sets may read them; check before removing.

### 3.4 Words

- **"Asset Edit Mode"** is still shown to users in `partedit`, `partedit_ui`, a tooltip in `wizard` and the description of `drop_part`. There is no such mode any more. Use "asset details". The `drop_part` description also shows an issue number.
- **`bl_info`:** name "Rigging Kit (prototype)" → "Rigging Kit"; author "Bforartists research" → "Bforartists"; category "Rigging" → "Bforartists"; add `tracker_url`.
- **Docstrings:** `partedit_ui` describes a key map and wrapper that don't exist. `drop` names a panel that doesn't exist. `ops` says it isn't installed. `contract` points to a document that isn't shipped.
- **`make_parts.py`:** comments point to it and it is needed to rebuild `parts.blend`, but it isn't shipped. Add it under the add-on's `tools/` in slice 1, or drop the references.
- **History in comments:** "round 2/3/4", "(review)", "(polish)", "adjust mode". Keep the reason, drop the history. Most are in drop, overlay, flat_chain, build and adjust.

### 3.5 Names

| Today | Suggested | Why |
|---|---|---|
| `adjust.py` | `session.py` | it holds the working session, there is no adjust mode |
| `adjust_ui.py` | `tool_ui.py` | operators and panels of both tools |
| `partedit.py`, `partedit_ui.py` | `asset_details.py`, `asset_details_ui.py` | the UI says asset details |
| `wizard.py` | `guided_steps.py` | the UI says steps |
| `bfa_rig.adjust_*` | `bfa_rig.build_*` | the UI says Build |
| `bfa_rig.part_*` | `bfa_rig.asset_*` | the UI says asset; check for clashes with existing `asset_*` names |

Do this as one mechanical commit after the final check (question 4). **Never rename stored data:** `bfa_rig_part`, `bfa_rigging_part`, `bfa_rig_id`, `bfa_rig_waiting`, `bfa_rig_socket*`, `bfa_rigging_*`. They are saved in files.

**The rename is done.** Two names differ from the table: `bfa_rig.part_remove` became `bfa_rig.asset_remove_joint` (`asset_remove` is taken by Remove of a whole asset), and `bfa_rig.wizard_*` became `bfa_rig.guided_*`. The other sections keep the old names.

## 4. Convention breaks to fix

### 4.1 Interface rules

| Rule | Break | Fix | Slice |
|---|---|---|---|
| Operators in tool shelf, header menu and tool settings | the four pose operators are only in the sidebar | add tool shelf panel and Pose menu entries | 7 |
| Icon fits the operator | `SNAP_ON` on "Switch to FK/IK" | stock IK or constraint icon | 7 |
| Sidebar holds properties | the asset details have Select, Move, Set as Plug, Remove and Add Socket in the sidebar | keep the small list buttons beside their rows; add Plug, Remove and Add Socket to tool shelf and menu | 10 |
| Checkbox is a property | the steps draw a socket toggle as an operator with a checkbox icon | use a real property if possible, else comment why | 11 |
| Reachable from a menu | Clear Picture is only in the sidebar, Go to Asset only in the guide | add to the Make and Build menus | 9, 11 |
| Errors stay visible | `partedit_ui.register` swallows exceptions | register normally | 10 |

Checked and fine: every operator button has an icon; panel titles and sub-menu entries have none; checkboxes are on the left and their children collapse; display switches are under Overlays.

### 4.2 Translations

- The add-on has no `iface_`, `tip_` or `rpt_` call. Labels and tooltips of properties and operators are translated by the interface. **Guide text, step cards, drawn names, the status bar and composed reports are not.**
- Wrap those strings in the slice that adds them. Translate the format, then fill it in: `rpt_("%s built") % name`.
- The audit script finds 225 strings: partedit_ui 56, adjust_ui 53, wizard 29, partedit 17, entry 15, drop 14, ops 14, editor 11, picture 8, tool 5, testdrop 4, states 3, overlay 3, guess 3, hint 1, shelf 1. It misses text passed to `said()` and `button()`, so the real number is higher. Wrapping makes them visible to it.
- Add the entries to the BFA section at the end of each `locale/po/*.po` file, marked as machine translated. Doing it once in slice 14 avoids 50 changed files in every PR.
- `guess` recognises limbs by English object names. Say so in the manual.

### 4.3 Code

- SPDX copyright line in all 37 modules.
- Every `except Exception: pass` gets a reason or a narrower exception.
- The three interface hunks carry a `# BFA - why` comment. The add-on must also work without them, since it already checks for `mode_hooks` and `hidden_tags`.

## 5. Test plan

### 5.1 The build

The Lite build turns several things off that the kit needs:

| CMake option | Needed for | Without it |
|---|---|---|
| `WITH_IK_SOLVER`, `WITH_IK_ITASC` | IK in slices 3, 7, 8 | constraints do nothing, silently |
| `WITH_MOD_REMESH`, `WITH_OPENVDB` | proxy for dense meshes in slices 2, 7 | proxy path not tested |

Use a Lite build with the IK options on. Run the proxy tests in a full build, or skip them with a clear message. CTest is disabled in this tree, so the tests live in `scripts/addons_core/bfa_rigging/tests/` and run like this:

```sh
bforartists -b --factory-startup --python-exit-code 1 --python scripts/addons_core/bfa_rigging/tests/<test>.py
```

### 5.2 First job: free the tests from the flat characters

The shared test helper imports `flat`, and most sections of t_tool, t_split, t_join, t_finish and t_polish open a flat test character by default. Flat characters arrive in slices 12 and 13, so **as they are, these tests can't cover slices 5 to 11.** Before slice 5:

1. Write a small helper with `open_body3d`, `new_armature`, `add(kind, side)`, `points` and `check`, without flat imports.
2. Move the general sections onto the 3D body. Keep the flat versions for slice 13.
3. Drop `flib.build()`; it calls `begin_drop` and `apply_session`, which no longer exist.
4. Run the ported tests on the unchanged prototype first. They must pass there before they judge a slice.

**Test files:** the 3D body is 67 KB, a flat character about 69 KB. The whole prototype test folder is 11 MB; don't ship it.

### 5.3 Per slice

| # | Headless | Window sets | New or split |
|---|---|---|---|
| 1 | test_register | – | test_contract |
| 2 | m1_finder, m1_leg, m1_spine, g1_guess | – | test_reading |
| 3 | – | – | test_build |
| 4 | a1_robot, m2_build, m4_flow, m5_second, m7_scale, m8_remove | – | test_restore |
| 5 | t_undo, parts of t_join, t_finish, t_tool | live_hdr, rv1, rv5 | port to the 3D body |
| 6 | parts of t_join, t_split | live_t, live_shelf, live_j, live_bend, my_multi, my_more, rv2, rv3 | test_handles |
| 7 | t_same (3D part), r2_rebend | r2_rebend_live, live_m | test_binding |
| 8 | r2_mirror, rh1, t_scale, parts of t_split, t_finish, t_polish | live_socket, my_view, rv2, live_depth | port to the 3D body |
| 9 | t_polish, r2_text, text wrap | live_guide, live_polish, live_depth, r2_guide, wrap_layout | – |
| 10 | c_states | live_n, live_r, rv4 | split make_asset_and_rigs |
| 11 | c_testdrop, t_testdrop | live_n, live_r, live_close, c_live | split make_asset_and_rigs |
| 12 | – | – | test_flat_reading |
| 13 | f_finder; flat sections of t_tool, t_split; all of t_same; my_flat, my_links, t_mirror_op, r2_reflat, t_build, t_parents, t_guards, my_mirror | live_fl, my_flatlive | – |
| 14 | test_register, i18n audit | live_hdr, live_guide | – |

- **Every slice** also runs test_register and all headless tests of the slices below it.
- **t_same** compares rigs bone by bone with a baseline add-on; use the unchanged prototype as the baseline. Its 3D part is the best guard against a silent change from slice 7 on; its flat part joins in slice 13. Split the two.
- **The m*, g1, a1, f_finder, t_build, t_parents and t_guards sets** are older regression sets kept apart from the current ones. They use larger character files that should stay out of the tree, so run them beside it, not as add-on tests.
- **t_older** needs two rigs from an earlier prototype. Drop it together with the readers for older data.
- **Window sets** are not part of the tree. Run them with OpenGL and Vulkan before a PR leaves draft. In slices 6 to 8 the guide isn't there yet, so checks that read guide text must be skipped until slice 9.
- The mapping of window sets to slices is by subject. None of them has been run against a cut slice.

### 5.4 Known limits to state in the PRs

- Interface scales other than 1.0 and 1.25, two windows, and work with a real mouse are not covered.
- Narrow views hide the guide.
- The yellow warning is weak in the light theme.
- Changes to constraints or drivers made by hand on a built asset are not noticed.
- Redraw costs about twice as much while the tool is on.
- Start on another armature is refused with wording that speaks of "this armature".

## 6. Decisions taken for the slicing (open to change in review)

| # | Question | Decision |
|---|---|---|
| 1 | Should the asset library entry stay in Preferences when the add-on is turned off? | Keep it as today, since removing and adding it again left the shelf empty in the same session; refresh its path at every start |
| 2 | Do the IK/FK switch and snap operators belong in this kit? | Yes, in slice 7, because the built rigs need them |
| 3 | Keep the script-only drop outside Armature Edit Mode, and Remove Last? | Remove both; the interface offers neither |
| 4 | Rename modules and operators that still say adjust, part, wizard? | Yes, as one mechanical commit after the final check |
| 5 | Put the two small CC0 test files into the tree? | Yes, one 3D body and one flat character, through Git LFS |
| 6 | Translations once at the end or in every PR? | Wrap strings in every PR, add the `.po` entries once in slice 14 |
| 7 | Compiled-in icons for an add-on that is off by default? | Yes, in slice 14; until then stock icons and the add-on's own tool icons |
| 8 | Wait for the 2D gizmo fix (#7451) before slice 9? | No, the workaround works either way |
| 9 | Is slice 5 fine at about 3100 formatted lines? | Yes, it is under the cap; splitting it further needs more stand-ins |
| 10 | Merge slices with nothing visible (2, 3, 4, 12) on their own? | Yes, on the development branch; `master` only gets the whole |

## 7. Corrections after the tests were moved to the 3D body

The general headless checks now run on the 3D body without the flat modules, in seven files (tool session, handles, binding, mirror/snap/sockets, guide text, asset states, test drop): 396 checks, 394 pass on the unchanged prototype, with the same result when the flat modules are inert stand-ins.

The two failing checks are faults of the prototype and are fixed in their slices:

| Slice | Fault | Fix |
|---|---|---|
| 5 | Removing a built rig that has no baseline record leaves two helper bones (`bfa_rig_trunk_xc`, `bfa_rig_trunk_zc`) | Add both to the delete list of `mirror.remove_built` |
| 7 | When one Build adds several limbs, binding also scales the artist's own vertex groups | Scale only groups that are named after a bone of the rig |

Changes to table 5.3:

- Slice 6: the handles test is new and checks data only; hover and picking stay with the window sets.
- Slice 7: 10 of the 90 re-bend checks need mirror and move to slice 8.
- Slice 9: the numbered names belong to slice 5, the bend arrow to slice 6; text wrap is a window set.
- Slice 10: 2 of the 30 asset state checks need Test Drop and move to slice 11.
- Snapping, dragging and buttons have no headless test.
