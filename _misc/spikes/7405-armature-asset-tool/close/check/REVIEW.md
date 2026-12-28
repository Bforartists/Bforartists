# 🔎 Independent check: the closing round of the two rig tools (#7405)

## ✅ Verdict

**Ready with the patch** (`code_patch/7405f_review.diff`). Every point of the round is there and works in a window, and nothing older broke. But saving an asset from *some* bones of a rig was not right yet: it renamed the artist's own armature, and saving again could delete another armature. Those two have to be fixed before the round can close; the rest of the patch is smaller.

## 🎨 For artists

- **Your rig keeps its name.** Saving "Limb" from three bones of the armature "Own" turned "Own" into "Limb" and called the asset "Limb Asset". Now the rig stays "Own" and the asset is "Limb".
- **Saving again never takes something that is not its own.** The old copy was found by its name only and removed before the new one was made, so an armature that had that name by then was deleted. Now a copy is recognised by a mark of its own and removed only after the new one is saved.
- **"Saved" means saved.** The tint and the list also said "saved" after the asset was deleted, a bone was rolled, or its parent was taken away.
- **The tool shelf shows what you can use.** The panel of the tool that is not active had up to six greyed buttons. It now shows the button that picks the tool and those that work from there (Adjust; Start and Edit Asset). The titles are "Build Rig" and "Asset", which fit.
- **Many assets no longer slow the view down.** With 40 assets on a rig a redraw took 56 ms, now 9 ms.

## 📋 Point by point

| Point | Builder says | My result | How |
|---|---|---|---|
| Build stays in Edit Mode, Tweak picked | done | **Done.** Build, Ctrl+Z and redo twice in turn; bone work after it is undone alone; a new drag from the shelf switches to the build tool. Changed bends of a built leg: 90 of 90 and 7 of 7 | Own window set, the round's sets |
| 1 Hint | done | **Done, one patch.** Neutral, icon, above the guide, never over it, same fade. The words stood 4 to 5 px lower than their icon: patched. Readable at 1.0 and 1.25; light theme looked at on Vulkan at 1.0 and OpenGL at 1.25 | Rectangles read, pictures looked at |
| 2 Snap and Ctrl | done | **Done.** All 8 combinations of magnet, Snap and Ctrl do what the rule says. Tooltip patched, see below | Drags in a window |
| 3 Ask for bones | done | **Done.** Start greyed with the reason | Window set |
| 4 Test Drop and back | done | **Partly, patched.** Bones, weights, groups, modifiers, parents, collections and undo are as before. Not put back: other selected objects. A test left by another tool was kept for the next file opened, if an armature there had the same name | Whole scene compared before and after in 6 cases; other armature, save, file load, add-on off in a window |
| 5 Capture on release | done | **Done.** Drags of 3 and 10 px take nothing and stay ready, 20 px is taken (limit 16) | Window |
| 6, 8 Tool shelf | done | **Partly, patched** (greyed lists, cut titles). Nothing of the two tools in Object or Pose Mode but the Add entry; the sidebar holds properties and the asset list | Panel polls and pictures |
| 7 Asset states | done | **Partly, patched.** Filled tints. The state was wrong in the cases above, the legend stayed when the tints were switched off, redraws grew with the number of assets | Own data checks, undo and redo in a window, timings |
| Tool icons | done | **Done.** Clear and at the size of their neighbours | the round's four pictures enlarged, 1.0 and 1.25, both backends |

## 🐞 Findings, by weight

1. **High, patched: saving selected bones renamed the armature they came from** (`partedit.py`). The rename is older; this round's fix of the Python error let the path run to its end.
2. **High, patched: saving again could delete an unrelated armature**, and a save that failed lost the asset saved before (`partedit.py`, `states.py`).
3. **Medium, patched: "saved" was not always true** (`states.py`): asset deleted or no longer marked as one, roll, parent.
4. **Medium, patched: a draft of some bones was also written as the contract of the whole armature.** With a bone of no asset selected, Edit Asset was then offered for the whole armature.
5. **Medium, patched: a test carried over to another file** (`tool.py`).
6. **Medium, patched: redraw cost of the tints** (`overlay.py`, `states.py`), see Timings.
7. **Low, patched:** selection after Back; legend without tints; hint words and icon; panel titles and greyed lists; two sentences in the add-on's read-me; the Snap tooltip.
8. **Low, open:** Cancel after a Test Drop does not take back the draft that starting the test wrote (read in the code).
9. **Low, open:** with assets waiting on one armature, Start on another is refused with "wait for Build on this armature". It is the other armature.
10. **Low, open:** the yellow warning line of the guide has little contrast in the light theme.

### Snap and the program's own snapping
With the magnet off, Ctrl no longer reaches vertex, edge, face or step snapping. An artist used to "Ctrl snaps to steps" will notice, mostly when moving along an axis. The smallest consistent rule is the one that is built: **Snap says whether handles snap, the magnet says to what, Ctrl turns Snap round.** One click on the magnet brings the program's targets back; a second meaning for Ctrl would break the rule. So the behaviour is kept, and the tooltip now says what the magnet does.

### Expectations the round changed
Legitimate. Build in Edit Mode, capture on release and Ctrl turning Snap round were all asked for, and the sets still measure the same things (steps, vertex, edge and face targets with the magnet on). One check was dropped: undo of a pose made directly after a Build. A mode switch lies between the two now. The removed operator for picking an asset from the sidebar list has no caller, key or text left.

### The older-file check
It needs two rigs built by an earlier version (a flat arm and a flat leg). They are in the folder of the round before and were not copied when this round's folder was made. With copies of them the check runs: 2 of 2 on the delivered and on the patched add-on. No coverage is lost once the two files are copied.

## ✏️ Corrected claims

- Closing report: "one older-file check that cannot run here": it can, 2 of 2.
- Closing report: "an asset dropped into a rig and then tested ... has no check of its own" and "Test drop on a dense mesh, and with painted weights": checked here.
- `SPLIT.md`: "'unsaved changes' is any difference from it": with the patch it is the bones' places, rolls and parents, the answers, and whether the asset is still there. **Changed constraints and drivers are not noticed.**
- "Back to Make Asset ... without a trace": true for the rig and meshes; the selection of other objects needed the patch.
- When the patch is taken: `SPLIT.md` "the one that is not active greyed where it cannot act" and "A tool shelf panel title is cut", and in the closing report "Both tool shelf panels are listed ... titles are cut".
- `TRY_ME.md` has local paths in its start lines: fine as a local page, not to be published as it is.

True as written: "What the prototype settled" agrees with the history in `SPLIT.md`, and "Native needs" holds the four entries of the join round and the later ones. No private model names, nothing about how the work was made.

## 🖼️ Pictures
All 9 looked at: only the script-made flat character and drawn bones, so none has to be held back. With the patch the tool shelf looks different in three (`build_tool_shelf_snap_hint`, `make_tints_list_legend`, `test_state_back`): take them again.

## 📊 Counts and timings

Method: headless sets in background mode without a GPU; window sets with simulated mouse and keys, one window at a time.

| Set | Delivered | Patched |
|---|---|---|
| Headless data checks | 101 of 101, older files 2 of 2 | the same |
| Split, polish, bend, flat, mirror, test drop | 19, 17, 90, 4, 34, 4 | the same |
| Opened in plain Blender 5.4 | 21 files, 0.00 mm | the same |
| Window sets, OpenGL | 365 of 365 in 25 sets | 365 of 365 |
| Window sets, Vulkan | not run again | 365 of 365 |
| The set at interface scale 1.25, each backend | not run again | 42 of 42 |
| New: asset states (data) | 19 of 30 | 30 of 30 |
| New: Test Drop leaves no trace (data) | 24 of 25 | 25 of 25 |
| New: undo, files, look, add-on off (window) | only undo, on Vulkan: no failure in the 19 checks it reached | 20, 5, 4, 7 on each backend, no failure |
| Launcher: body, flat, own | not run again | 6 of 6 starts, no error |

Header pixels with the add-on off equal the stock ones (part of the window sets). Switched off with guide, hint or tints showing, or with a test waiting for its click, the add-on leaves no handler, timer, class or test behind.

**Redraw of the view**, Make Armature Asset active, assets of 6 bones each. Method: one window, smallest of 4 runs of 25 forced redraws. The machine was in use, so differences of 2 to 3 ms say nothing.

| Assets on the rig | Delivered, Vulkan | Patched, Vulkan | Patched, OpenGL | Patched, Tweak tool, Vulkan |
|---|---|---|---|---|
| 0 | 3.1 ms | 5.2 | 10.1 | 2.2 |
| 1 | 5.2 | 4.8 | 10.0 | 3.2 |
| 10 | 18.3 | 6.2 | 8.2 | 2.0 |
| 40 | 55.9 | 8.8 | 10.5 | 2.6 |

This is for a view that stands still. While the view turns, the tints are worked out again at every step, which should cost about what it did before (not measured).

**Test Drop on a dense mesh with weights** (background mode): 42 000 vertices 0.07 s to start and 0.2 s to go back; 680 000 vertices 1.0 s and 3.4 s. The delivered add-on is the same within 0.2 s.

## 🔓 Open
- Findings 8 to 10.
- Tints with many assets while the view turns.
- The records and three pictures have to follow the patch, and the two older files have to be copied.

## ❔ Not checked
- A real hand at a real mouse; two windows; high-density screens.
- A test drop by mouse on a dense mesh and of a built copy: there the drop was made by the same functions without a mouse.
- Header pixels at interface scale 1.25.
- The painted cutout subject of the launcher (its input is not there).
