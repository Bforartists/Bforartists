# 🧩 Findings: the Armature Asset tool joined with the 3D drop fixes (#7405)

## 🔭 Overview
The tool and the 3D drop fixes are now one add-on, and both earlier sets of tests pass on it. A limb found on a mesh is now bound when built, waiting work is part of the file and asks before it is lost, Remove cleans up what Build made, and the guided steps, the strip, the bar and the sidebar look and behave as one tool. The joints themselves are still often wrong on quadrupeds, creatures and multi-piece stylised characters.

## 🎨 For artists

### 🔗 Binding
- **Why:** most right drops used to give bones only, so nothing moved when posed.
- **What:** Build binds the mesh when the limb was found on the mesh, also after you dragged handles. Loose pieces lying along a limb are weighted to the nearest bone.
- **How:** if no limb was found the strip says "No limb found here: place the joints" and a Bind box decides.

### 💾 Nothing lost by accident
- Waiting assets mark the file as changed, so quitting asks; save and open keeps them.
- Esc only cancels a running drag. Cancel All is a button and asks when more than one waits.
- Ctrl+Z of a Build brings the assets back as waiting, handles where you dragged them.

### 🧹 Remove
- Removing assets takes their bones, hold bone, vertex groups, modifier, parenting and empty collections with them.

### 👀 One look, less clutter
- Guided steps use the same capsules, handles and strip as everything else. Captured pictures show the asset framed.
- The strip is one row and opens when the mouse is on it or a question waits. It moves out of the way of the active asset. It offers "Go to" the other armature when assets wait there.
- One mirror button in the tool settings (X Mirror). The other two marks were the Mirror to Other Side operator (now in the tool shelf, menu and sidebar) and the stock armature mirror button (hidden while the tool is on).
- Tweak / Move Selected move into an Options popover in a narrow view. The sidebar opens its Rig tab the first time: assets, then properties, operators folded.
- The status bar names the tool's keys. The Overlays "Bones" box is left alone.

### ⚠️ Still clunky (most annoying first)
1. **Wrong joints** on quadrupeds, creatures and stylised characters: legs often off or on another limb. The spine is often refused.
2. **Dressed characters with many objects:** not all of them follow (in one of the test characters 6 of 13).
3. **Multi-piece characters:** loose pieces are weighted rigidly, each to its nearest bone; joints between pieces can show gaps when posed (inferred).
4. **The strip can still lie over a part of the model**, or an arm that is not the active one, when the model fills the view. Handles under it can still be dragged.
5. **Narrow views:** the strip covers a good part of the view.
6. **Dashed parent lines** show on parented pieces.
7. A Multires body takes about 2 to 3 s per drop and about 3 s to Build.

## 🔧 Technical

### 📊 Numbers first
| Check | Result | Method |
|---|---|---|
| Live: 3D body whole path | 26 / 26, OpenGL and Vulkan | real window, simulated mouse and keys |
| Live: flat character | 18 / 18, both | same |
| Live: hand-made armature, re-adjust, guided steps, save and open | 25 / 25, both | same |
| Live: this round's points | 19 / 19, both | same |
| Second check's sets | 11 / 11, 8 / 8, 19 / 19, and two smaller ones 7 / 7 and 1 / 1, OpenGL | same |
| Header pixels | 14 / 14, both | screenshot comparison |
| Headless: tool data path | 34 / 34 | no window |
| Headless: saved, loaded, undone, Remove | 26 / 26 | no window |
| Headless: side names and mirror | 13 / 13 | no window |
| Rigs built by the older add-on adjust | 2 / 2 | no window |
| Headless: scale 0.1 and 10 | 12 / 12 | no window |
| Older add-on against this one | 21 rigs, 1080 matrices, 4 differ | three 3D legs from the drop fixes and one arm now bound by default |
| Plain Blender opens the built rigs | 21 files, 0.00000 mm | no add-on |
| Saved results of the earlier drop rounds | 41 3D and 5 flat files, 0 differ | rerun and compare |

### 🎯 Drop sweep, 159 characters, 6774 rows, 0 errors
Arm and leg, share judged right. "Tune" and "hold" are the two halves of the set; in brackets the add-on before the drop fixes.

| Measure | Tune | Hold |
|---|---|---|
| Wrist, limits 9 % / 12 % of height | 46 % (35) | 53 % (41) |
| Wrist, strict 5 % / 5 % | 35 % (30) | 40 % (33) |
| Hand tip, 9 % / 12 % | 42 % (32) | 46 % (36) |
| Hand tip, 5 % / 5 % | 15 % (11) | 18 % (12) |
| Wrong limb or wrong way (wrist) | 11 % (35) | 17 % (36) |

The sweep was run again on the final code: every row is the same except the timing. It builds from the drop directly, so it does not measure the loose-piece weighting or the pile selection.

### 🛠️ What changed, by point
- **Join:** 3D reading modules from the drop fixes, tool modules from the tool round.
- **Binding** (`attach.py`, `adjust.py`): skin by default when found on the mesh; loose pieces along built limbs get weights; an armature being edited counts as the kit's own.
- **Waiting work** (`keep.py`, `restore.py`, `tool.py`): stored on the armature, one whole-file mechanism for undo and restore.
- **Look** (`overlay.py`, `wizard.py`, `hint.py`, `picture.py`): shared capsules and handles, name tags clear of handles, strip placement by what it would cover.
- **Bar and panels** (`adjust_ui.py`, `entry.py`): one mirror control; `intree/space_view3d.diff` has one more marked hunk set for it.
- **Size limits** (`limb.py`): follow the model's size, so Mirror to Other Side works at scale 0.1 and 10.

### 🐞 Found and fixed by the tests
- A quadruped with several objects failed to Build (parented twice).
- Removing a mirrored pair could leave an added vertex group.
- The strip could cover another asset's handle with a button, so a double click did not switch (9 live checks failed until fixed).
- The strip could not stand at a side once its open width was large.

### ❓ Not checked
- A real mouse, tablet or double click: all input was simulated.
- How many of all right drops are now bound (the 65 of 140 figure was not measured again).
- Quit through the window's close button (tested through the quit command).
- Quadrupeds from the side view.
- Painted cutout characters in a live window.
- Multi-object Edit Mode beyond the second check's set, several windows.

