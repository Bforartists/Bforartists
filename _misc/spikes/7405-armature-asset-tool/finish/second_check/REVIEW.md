# 🔎 Second check: Armature Asset tool (#7405), finishing changes

"Measured" means run for this second check. "Live" is a real window with simulated mouse and keys. "Delivered" is the add-on as first round, "patched" is `code_patched/`.

## 1. ✅ Verdict
**Publishable with the patch.** The mirror change, the interface script and the guide are right, and no earlier result changed. As delivered, though, Remove can delete bone collections the artist made, and the status bar keeps the tool's keys after another file is opened.

## 2. 🐞 Defects
| # | What happens | New here? | State |
|---|---|---|---|
| 1 | Build a spine, make collections named IK, Mechanism or Deform, build an arm, remove the arm: your three collections are gone. The rule went by name as well as by the new mark | Yes for Mechanism and Deform | Patched: only the mark counts; names count only on rigs of an earlier version, which have no record |
| 2 | Removing the last asset deletes every empty collection made since the first one, whatever its name, also your own inside one of the tool's | Earlier code; the new mark makes it worse for those inside | Patched |
| 3 | Build deletes an artist's own collection "IK" once the limb's controls moved out of it, even one from before the first asset | Earlier code | Patched |
| 4 | Open another file while the tool is on: its keys (Move handle, Pick, Build) stay in the status bar in Object Mode (`screens/01`, patched `screens/02`) | Earlier code | Patched |
| 5 | The status bar is drawn again about 7 times a second while nothing happens (35 to 36 draws in 5 s). The viewport is not | Earlier code. The reason given for this round's change ("none happened by itself") does not hold | Patched: 0 in 5 s on OpenGL, 2 on Vulkan |
| 6 | In a view about 355 px wide the tool's buttons push the stock mirror button and Options out of the bar (`screens/03`) | Yes, a side effect of using the stock button | Open. The sidebar, tab Tool, still has it |

A collection that still holds a bone was never deleted, delivered or patched. A collection the tool made and the artist renamed still goes when it is empty.

## 3. 📖 The changes, point by point
- **Mirror:** nothing of the old toggle or of `tools_with_own_mirror` is left in the add-on, the tests' set-up or the script. Live, with the stock button on: one drop gives two sides, the other side follows a dragged handle, Build makes both, Remove takes both. The stock button is visible and lit (`screens/04`).
- **Guide hidden in a narrow view:** Build and Cancel All stay in words in the tool settings, Remove as an icon; Enter builds there. Questions (parents to replace, a blocked Build) are also reported as a message; this was read, not tried. Nothing says why the guide is missing. The patch adds a sentence to `README.md` and corrects a comment that said the guide is always there.
- **Guide in the view under the mouse:** one extra redraw when the mouse changes view, no loop.
- **Guided steps:** all step buttons are also in the tool shelf, so they stay reachable.
- `finish.diff` is complete: applied to the reviewed add-on it gives exactly the delivered one.

## 4. 📊 Numbers
| Check | Delivered | Patched |
|---|---|---|
| Earlier result files, 3D / flat | 41 of 41 and 5 of 5 the same | same |
| Drop sweep, 48 characters (24 of each half), 2003 rows, 0 errors | joints and weights identical in all rows. 18 rows differ in one text, the reworded edge-on sentence | identical to delivered, 0 rows differ |
| 21 built rigs against the reviewed add-on's | identical | identical |
| Plain Blender, no add-on, 21 rigs | 720 of 720 bone matrices bit-equal, mesh 0.0 mm, marks and collections intact, no invalid driver; the same after saving there and opening again | same |
| Headless sets | 14, 34, 26, 13, 12, 2, 2: all pass | same |
| Bone collections (`my/t_colls.py`) | 2 of 7 | 7 of 7 |
| Live: status bar, mirror, narrow view (`my/live_v.py`) | 10 of 12, OpenGL | 12 of 12 OpenGL, 11 of 12 Vulkan (the 2 draws of defect 5; the test allows 1) |
| Live: five further sets on **Vulkan** | 11, 19, 8, 1, 7: all pass | OpenGL: all pass |
| Live: `live_n.py` | 17 of 17, both backends | 17 of 17, both |
| Live: body, flat, own armature, saving and undo | not run again | 26, 18, 25, 19, both backends |
| Header pixels, scale 1.0 | 14 of 14, both backends | 14 of 14, OpenGL |
| Header with a hook that raises (`my/live_hk.py`) | same pixels as the unchanged script, 5 of 5, both | script not changed |
| Launcher (on a copy): `skinned`, `rig`, `real` on OpenGL, `body` on Vulkan | 4 of 4 ready, no errors | not run |

"4 of 14 before" for `t_finish.py` was repeated: 4. Its collection test passed on the delivered code because it only used names the tool does not use.

## 5. 🧩 Interface script
- The base file is byte for byte the one on the branch `7394-flat-cutouts-hardening`. The diff applies cleanly and gives the delivered script.
- Compared with stock, 3 hunks are left (4 places): the hook list, its loop, the hidden tags with their check. Each has a reason beside it. With the add-on off the header equals stock.


## 7. 🩹 Patch
`code_patch/7405c_review.diff`: 11 hunks in `build.py`, `restore.py`, `tool.py`, `wizard.py`, `README.md`. Applied to the delivered add-on it gives exactly `code_patched/bfa_rigging`. The interface script is an unchanged copy.

**One side effect:** a rig built with the version between the reviewed one and this one has a record but no marks, so its empty collections stay after Remove.

## 8. ❓ Not checked
- A real mouse, tablet or double click; more than two 3D Views; several windows.
- The other 111 characters of the sweep; header pixels at scale 1.25.
- The new edge-on sentence in a window; the questions in a narrow view.
- On a rig of an earlier version, an artist's own empty collection named like one of the tool's cannot be told apart and may still go.
- The launcher with the patched add-on.

