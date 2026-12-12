# Motion View v2: independent review

Everything below was run headless (`-b --factory-startup`) or read in the application's C++ and Python source. Nothing was opened in a window. The code under review was not changed. Patches are in `review\code_patch\`, every hunk marked `# REVIEW2:`.

## Verdict

**Not ready as built. Ready for the hands-on with the patch set.**

As built, in the first minutes an animator would:

- lose clicks on the hands to the hips path,
- see the viewport stutter after Select All on Rigify,
- have Alt-drag write locked Rigify MCH bones,
- see Ctrl-drag slide keys off the arc by up to 7.6 cm.

## Findings, most severe first

"Before → after" means original code → patched copy.

1. **MUST, patched: the gizmo swallows clicks meant for bones.** `mv_edit.pick`. The gizmo keymap is "Generic Gizmo", left mouse press.
   - Any press within 9 px of any frame dot went to the gizmo. A plain click there did nothing.
   - Launcher's side view of the walk, hips selected, frame 25. Before: 53 % of each hand bone and 5 % of each forearm could not be clicked. After: only the drawn frame dot itself is a target when a bone is under the mouse (hands 32 %, exactly the visible dot area). Keys and handles keep priority.
2. **MUST, patched: v1 regression. Alt on a refused 2-bone chain writes the refused bones.** `mv_gesture.py`, the v1 `tb_ok` guard was lost.
   - Rigify `forearm_fk.L` tip: an Alt-drag wrote `MCH-upper_arm_parent.L` and `upper_arm_fk.L` although the refusal named them. Pressing Alt mid-drag did the same in both routes. The "2-bone aim" checkbox did nothing.
   - After: only `forearm_fk.L` is written. The checkbox works.
3. **MUST, patched: viewport hitch four times a second with many paths.** `PoseCache.set_window` bumped every cache revision on each 0.25 s tick, forcing a rebuild of every path.
   - Rigify Select All (444 paths): 151–158 ms rebuild after each tick. Walk with all bones: 21 ms.
   - After: 0 revision bumps and 0 rebuilds while idle.
4. **MUST, patched in part: Ctrl-drag "slide along the path" leaves the arc.** `_update_slide` sampled only the bone's own curves.

   | Case | Before | After |
   |---|---|---|
   | Walk upper arm tip | 75.6 mm off | 3.2 mm |
   | Walk upper leg tip | 69.5 mm | 20.3 mm |
   | Walk forearm tip | 30.6 mm | 22.7 mm |
   | Rigify FK arm | 3.9 mm | 0.3 mm |
   | Rotation key with location keyed on other frames | 251 mm | 126 mm |

   - The patch aims (tip) or moves (head) the point onto the old world arc after the curve sampling. An aimed tip cannot leave its sphere around the head, so some error remains. The cursor text now says "N mm off the path". Root-like points are exact (0.0 mm).
5. **MUST (honesty), partly patched: timing edits can bend the world path.** "Times only, the path stays" holds only when nothing above the point moves and all its channels share key frames and handle lengths. The builder's tests measured root-like points only.
   - Measured deviation: walk arm and leg tips 2.6–5.1 mm, Rigify FK tip 4.2–4.4 mm, per-channel Free handles 2.5 mm, location and rotation keyed on different frames 71–76 mm, axis-angle child of a moving parent 34 mm.
   - This cannot be fixed by retiming one bone. Patched: the cursor text warns, and TRY_ME is corrected.
6. **MUST, patched: gestures on a connected bone's head path wrote hidden edits.** The path shown is the parent's tip, but slip, slide and spacing wrote the child's channels. After: such paths are drawn but are not click targets, and all gestures are refused with a message.
7. **MUST, patched: Overlays off or header Gizmos off still took clicks.** Invisible paths kept swallowing presses. After: poll and hit test respect both. Handles are not drawn while Gizmos is off.
8. **MUST (with `-Blend`), patched: linked rigs and NLA tweak mode.**
   - Linked action: the drag wrote keys into a non-editable linked action in memory, lost at the next save.
   - NLA tweak mode: key points drawn 10 frames off, a drag landed 100 mm from the mouse.
   - After: both are refused with a message. Key markers in tweak mode are still drawn at action time (not patched).
9. **MUST, patched: the Motion Path tool selected nothing.** The tools lacked `bl_options={'KEYMAP_FALLBACK'}`, so a click on a bone selected nothing while the tool was active. A refused point also blocked the click. Both patched.
10. **Nice, patched: selection was one-way only.** Keys selected in the Graph Editor never showed their handles on the path. After an undo of a slip, the path selection pointed at a frame with no key. After: the selection is read back when the f-curve flags change.
    - Still open: a plain click on a path key deselects the Graph Editor keys of the other shown paths only, not of every bone.
11. **Nice, patched: untrue statements in TRY_ME** (range fields, the Linear-to-Bezier note, "ring = now", the gizmo caveat). Added: Bone Point Head on unconnected FK bones writes location keys; eased segments lose their overshoot when slipped; Automatic or a Graph Editor recalculation reshapes an edit.
12. **Nice, patched: small UI fixes.** Hit radius never smaller than the drawn dot. Title Case labels. Unpin Path has an icon like its neighbours.
13. **Nice, not patched in the review:**
    - `pick()` costs 12 ms per mouse move with 444 paths (1.4–2.1 ms with 50).
    - Hovering with Edit Ghost fills one mesh frame per dot: 20 dots at 200k vertices = 60 MB kept until the budget evicts.
    - The hover stays set when the mouse leaves the view.
    - Path targets do not update during playback.
    - Pins on renamed bones stay in the list.
    - Tip handle drags end 11–18 mm from the mouse over 15 cm (from the aim, not a bug).
    - Ticks and the cursor-text font ignore UI scale.

## Builder's claims confirmed

- The hit test **is called** for a 3D gizmo group whose gizmo has a hit test and no select drawing (`wm_gizmo_group.cc`, `wm_gizmo_map.cc`). It gets region pixel coordinates; 0 is a hit, -1 is none.
- `exit(cancel)` is True on Esc or right mouse, False on release.
- **No double undo:** the gizmo tweak operator does not push undo for Python gizmos, so the add-on's own push is the only one.
- 3D gizmos are disabled during playback. Running modals get events first. Each region, quad view included, has its own gizmo map.
- All 31 v1 review fixes are still there and work. v1 cases re-run on v2: dependency scene 0 stale; undo after scrub and key 0 errors; foreign handlers muted; Build modifier ends; file load re-enables the runtime; floor bias keeps 99.7 % of ghost pixels; Bake keeps Pose Mode.
- Launcher dry run is fine in all modes. It creates nothing and starts nothing.
- Icons exist; the UI draws in every branch.

## Patch set

| File | What changed |
|---|---|
| `mv_gesture.py` | 2-bone guard; checkbox honoured; connected-head refusal |
| `mv_edit.py` | Editable-path test; bone-yield and drawn-size radii in the hit test; data refusal; timing-risk note; slide onto the arc with the residual in the status; notes shown; selection read-back |
| `mv_manip.py` | Refusal for linked data and NLA tweak mode |
| `mv_gizmo.py` | Overlays and Gizmos toggles respected; stale hover cleared |
| `mv_ops.py` | Overlays check in the tool route and menu; pass-through on refusal; fallback keymap; labels; icon |
| `mv_cache.py` | `set_window` returns early when the window is unchanged |
| `mv_draw.py` | Handles hidden when Gizmos are off |
| `mv_runtime.py` | Selection sync |
| `__init__.py`, `mv_ui.py` | Labels, tooltip, icon |
| `TRY_ME.md` | 14 corrections |

Results:

- Builder suite on the patched copy: **1071 checks, 0 failed** (original: 1071 / 0).
- Reviewer probes, bad rows before → after:

  | Probe | Before | After |
  |---|---|---|
  | Gestures | 4 | 0 |
  | Robustness | 3 | 0 |
  | Status text | 1 | 0 |
  | Selection | 3 | 1 |
  | Timing, walk | 9 | 8 |
  | Timing, Rigify | 5 | 3 |
  | Idle rebuild | 1 per redraw | 0 |

- The rows still bad are the inherent world-path shifts of finding 5 (now announced in the status) and the not-patched items.

## Recommendations

- Keep the gizmo route and its press keymap: the select tools run on press.
- Do not add a custom gizmo keymap for Alt: an error there cannot be tested headless and can crash on hover.
- Choose Bone Point per bone automatically: Head for location-animated roots, Tip for rotation-only FK bones.
- Consider slip and slide in the parent's space for limbs, which would be exact.
- Project all paths in one pass in the hit test.

## Five questions for the hands-on

1. Over a bone, does a path ever take a click you meant for the bone, and is "only the visible dot" the right rule?
2. Do the timing warnings and the slide residual match what you see on arms and legs, or does the arc visibly drift?
3. Is Alt mid-drag or the tickbox a usable way to get 2-bone, or should it be a visible toggle in the Overlays block?
4. After Graph Editor edits, Automatic handles or Ctrl+Z, do the path selection and handles follow, and does anything look stale?
5. Gizmo or tool: with Select All on Rigify, does hovering feel laggy?

## Not tested

- Anything in a real window: real events through the gizmo, cursor, drawing, theme and UI scale on screen, quad view, the panels in place.
- The launcher's real start.
- Library overrides (only a direct link was tested).
- Production rigs with animation.
- Pixel contrast in a light theme.

## Files

- Scripts: `review\scripts\`. Raw output: `review\out\`.
- Run copies with their own suite results: `review\run_orig\`, `review\run_patched\`.
- Patch: `review\code_patch\motion_view_review2.diff`, plus the full patched files in `review\code_patch\motion_view\`.
