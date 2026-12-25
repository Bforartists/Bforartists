# 🧩 Findings: the Armature Asset tool in Edit Mode (#7405)

## 🔭 Overview
The Armature Asset tool is now an ordinary tool of the Armature Edit Mode tool shelf, so there is one way in and no mode of its own: drop assets, drag their handles, Build, and one Ctrl+Z takes the Build back. A strip at the top of the view says what a click, a drag and the keys do right now, and a single click can no longer switch you to another asset by accident.

## 🎨 For artists

### 🚪 One way in
- **Why:** a separate mode with its own keys was one more thing to learn.
- **What:** the tool in the tool shelf. The button beside the mode selector only switches it on and off. Add > Armature > Armature Assets gives an armature, Edit Mode, the tool and the shelf.
- **How:** leave it by picking another tool or leaving Edit Mode. What is not built yet waits and comes back with the tool.

### ✋ One handle editor
- **What:** the same handles after a drop, on a built asset, and in the guided steps. Drag, Shift for fine, Ctrl for snapping, box and Shift+click for several, G, Tweak / Move Selected, an optional move gizmo.
- **Switching:** single clicks and drags work on the active asset only. **Double-click** another asset (area, piece or handle) to switch. The sidebar list switches with one click.
- **Mirror:** with X-Axis Mirror on, a dropped limb comes on both sides, edits mirror live, Remove takes both. "Mirror to Other Side" does it later.

### 👀 Handles that explain themselves
- Bones to be are soft capsules in the asset's colour, with its name. All other bones stay visible, dimmed.
- Each dot kind has one look, named in the strip. Snap places light up.

### 🧭 The strip
- Top centre: the step or question, the line for what is under the cursor lit, and buttons (Build, Cancel, Remove, Back, Next).

### ⚠️ Still clunky
- The strip lies over the upper part of the model. It turns more see-through over handles, and handles and assets under it still work, but a model framed to the top is partly hidden.
- In a very narrow view it shrinks to title, one line and buttons; it is still a tall block there.
- A moved joint can sit on top of a piece: a click there is the handle's. Click the piece beside it.
- While the tool is on, the armature's bones are drawn by the tool (dimmed), not by Blender: custom shapes and axes are not shown.
- After Ctrl+Z of a Build, the handles you had dragged before it do not come back as waiting assets (Ctrl+Shift+Z brings the Build back).
- The mirror plane is the armature's middle, as in Blender. With the model off that middle the other side is **not** added, and a message says so.
- On a re-adjusted asset the capsules follow the handles live; the dimmed bone shapes move at Apply.

## 🔧 Technical

### 📊 Numbers first
| Check | Result | Method |
|---|---|---|
| Live, 3D body whole path | 26 / 26, OpenGL and Vulkan | real window, simulated mouse and keys |
| Live, flat character | 18 / 18, OpenGL and Vulkan | same |
| Live, hand-made armature, re-adjust, guided steps, save, file save/open | 25 / 25, OpenGL and Vulkan | same |
| Header pixels | add-on off = unchanged; on = one button, only in Armature Edit Mode | screenshot comparison, scale 1.0 OpenGL and 1.25 Vulkan |
| Headless data path | 34 / 34 | no window |
| Older add-on against this one | 21 rigs, 1068 matrices, 0 differ | flat and 3D, rest and posed (IK and FK) |
| Plain Blender opens the built rigs | 21 files, 0.00000 mm | saved posed files, no add-on |
| Rigs from the older add-on adjust | 2 / 2 | built and saved by the older one, adjusted here |
| Six humanoid characters, whole limbs, one Build | 6 / 6 | headless, after two fixes below |
| Register / unregister twice | passes | headless |

### ⏱️ Live bones: which was chosen
Capsules computed from the asset's real bones, following the handles.
- Computing them: 0.03 to 0.04 ms for 13 bones (200 calls, measured).
- Redraw of a 1300 x 800 window with a waiting change, tool on against another tool: OpenGL 16.5 against 16.4 ms (looks capped by the display rate, inferred); Vulkan 6.8 against 4.5 ms (147 against 225 fps).

### 🐞 Found and fixed by the tests
- **Crash on Ctrl+Z after Build.** Edit Mode's undo keeps edit bones only, not bone collections, weights or parents. Stepping back left them behind, and the program crashed while copying the armature. Build and Remove now take a whole-file undo step before and after, and Edit Mode is entered again after undo or redo.
- **A second asset on several objects failed:** a mesh skinned by an earlier asset of the same Build was also parented, making the armature its own parent. The roll back then raised its own error and hid the first.
- **A mirrored pair could be built as two left limbs** on a model away from the world's middle.
- **The guided steps stayed on after their armature was deleted**, and two limbs of one kind on a flat character could both become the right side (both fixes of the previous round, taken over).

### 🖱️ "The second limb's handles cannot be dragged"
- The reason found in hands-on use: the click went to taking pieces in and out, and nothing said what a click or a drag would do. The strip now runs after every drop and lights the line for what is under the cursor; a press on a handle is always the handle's.
- From reading the previous code (**inferred, not reproduced live**): its handle gizmos were rebuilt only on a refresh, which a second drop need not trigger. There are no per-handle gizmos now.
- Live: the first action after the second and third drop is a handle drag; it moves the handle and toggles no piece.

### 🏗️ Built
- New: `bfa_rigging/tool.py`, `editor.py`, `overlay.py`, `hint.py`, `mirror.py`, `picture.py`, an icon. The mode machinery of the previous round is removed.
- Interface script: three marked hunks (`intree/space_view3d.diff`): a list of small buttons beside the mode selector, and tags kept out of one shelf. With nothing added to them nothing changes.
- The 3D reading modules are unchanged.

### ❓ Not checked
- A real mouse double click (simulated clicks carry no double click; the tool then compares their times).
- Dragging the move gizmo's arrows (seen, not dragged).
- Ctrl snapping to vertex, edge, surface and volume in a window (only increments).
- Load Image, F (flip root end), Backspace in the guided steps, Save Asset from a built asset's details, Test from the details.
- Multi-object Edit Mode. Scenes with several 3D Views or windows beyond one split.
- A mouse and tablet in hand: all input was simulated.

### 🚧 Seen, not changed
- On three of six test characters the leg was read by its shape near the middle and was not mirrored.
- Two arms dropped one by one (without mirror) on a model away from the world's middle can still be named `.L` and `.L.001` on 3D meshes: the existing naming rule.
