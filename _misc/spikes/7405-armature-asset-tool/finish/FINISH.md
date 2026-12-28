# 🏁 Armature Asset tool (#7405): finishing changes

## 🔭 Overview
The tool now uses the armature's own X-Axis Mirror button and no toggle of its own, so the interface script needs one hunk set less, and the change to that script is ported to the research branch's version of it. The small open points are closed: the status bar names only keys that work, the guide stays inside what is visible and opens only in the view under the mouse, removing an asset leaves no empty bone collections of the tool behind, and the guided steps no longer repeat their buttons in the sidebar. All headless and live tests pass on both graphics backends.

## 🎨 For artists

### 🪞 One mirror button
- **Why:** the tool hid Blender's mirror button to draw its own for the same setting.
- **What:** the normal X-Axis Mirror button in the tool settings now drives drops, handle edits, Remove and Build. Mirroring behaves as before.
- **How:** click the X button next to Options. It is also in the sidebar, tab Tool, under Options. The extra checkbox in the Rig tab and in the Options popover is gone.

### 🧭 Guide and status bar
- **Why:** the status bar offered Build when nothing waited; with split views the guide was cut in half by the sidebar and opened in every view.
- **What:** keys appear only while they do something. The guide stays in the visible part of the view and opens only where the mouse is.
- **How:** in a very narrow view (under about 100 to 200 px free, depending on the buttons) there is no guide at all; the buttons are in the tool settings and tool shelf.

### 🧹 Smaller things
- Removing an asset takes its now empty bone collections with it, also the last asset of a rig made by an earlier version.
- The guided steps: step buttons in the guide and the tool settings, the sidebar shows what you set.
- A cutout piece seen edge-on now says: "this flat piece is seen edge-on: drop on a piece that faces you, or turn the view until the drawing does".

### 🖼️ Pictures (`screens/`)
| File | Shows |
|---|---|
| `01_waiting_assets_and_guide.png` | four waiting assets, capsules, the guide, the stock mirror button |
| `02_built_bound_posed.png` | the built and bound body, posed |
| `03_guided_steps.png` | guided steps, sidebar with properties only |
| `04_tool_settings_stock_mirror.png` | the tool settings bar before the first drop |
| `05_narrow_views.png` | two narrow views with the sidebar open |

## 🔧 Technical

### 🧩 Interface script (research branch)
`intree_research/space_view3d.diff` is made against the script as it stands on that branch. After it, the script differs from stock in **3 hunks; before, 4** (the version for the main branch had 5):

| Hunk (compared with stock) | Why | With the add-on off or raising |
|---|---|---|
| `VIEW3D_HT_header.mode_hooks = []` | list for the button beside the mode dropdown | empty list |
| the loop that calls the hooks, after the mode dropdown | draws that button | nothing to call; an error is printed and the header goes on |
| `VIEW3D_AST_object.hidden_tags` and its check | armature assets stay out of the Object Mode shelf | empty set |

Removed from the branch's script: `mode_operator` (header dropdown and mode pie go back to `object.mode_set`). The mirror hook (`tools_with_own_mirror`) is not ported.

### 🛠️ Changes in the add-on (`finish.diff`)
- **Mirror:** `adjust_ui.py`, `entry.py`.
- **Status bar:** `tool.py`. The words now change with the state, so the bar is also given a redraw when they do (a timer has no window, so none happened by itself).
- **Narrow views:** `overlay.py`, `editor.py` (the hovered view is remembered with what is hovered).
- **Remove:** `mirror.py`, `build.py` (`remove_emptied`), `refit.py`. New collections carry `bfa_rigging_made`; collections from before the first asset are kept.
- **Guided steps:** `wizard.draw_sidebar`; the unused `draw_shelf` is gone. The picture controls (Capture, Load, Clear) stay with the picture in the sidebar.
- **Dead code and text:** `OFFER` and both unused `flat_anchors` removed; the opening text of `attach.py` says what binding does now; README updated.
- Licence lines added to 9 test files and the runner scripts.

### 📊 Tests
Live: a real window with simulated mouse and keys. Headless: background mode, no GPU. "Before" is the add-on without these changes.

| Set | Before | After | Backends |
|---|---|---|---|
| Live: 3D body whole path | 26/26 | 26/26 | OpenGL, Vulkan |
| Live: flat character | 18/18 | 18/18 | both |
| Live: hand-made armature, re-adjust, guided steps | 25/25 | 25/25 | both |
| Live: saving, undo, quit, Remove | 19/19 | 19/19 | both |
| Live: header pixels, scale 1.0 | 14/14 | 14/14 | both |
| Live: five further sets | 46/46 | 46/46 | OpenGL |
| Live: these changes (`live_n.py`) | new | 17/17 | both |
| Headless: data path / saved and undone | 34/34, 26/26 | 34/34, 26/26 | |
| Headless: side names / scale / older rigs / Mirror to Other Side / register | 13, 12, 2, 2, no errors | same | |
| Headless: these changes (`t_finish.py`) | 4/14 | 14/14 | |
| Built rigs compared bone by bone with the earlier add-on's | 4 of 21 differ | the same 4 | |
| Launcher self-check: body, flat, own, two test characters | | 5/5 ready, no errors | OpenGL |

"Before" for the live sets is the count recorded earlier; they were not run again without the changes. The headless sets were.

## ✏️ Corrections
To earlier records:
1. "1080 matrices, 4 differ" should read: **4 of 21 rigs differ (177 matrices).**
2. "A Multires body takes about 2 to 3 s per drop and about 3 s to Build" should read: **a Multires body builds three assets in about 6 s.**
3. Binding by default, measured on all 159 characters with one drop per fresh armature: **of 275 right arm and leg drops, 7 give bones only and 237 have at least 80 % of the limb following.**
4. Loose pieces on right drops: **2813 went to the limb they belong to, 211 to another limb, none to the head, 2299 lie in no clear region.**

## 📌 Open
- Dressed characters: not all objects follow (unchanged).
- The guide can still lie over the model when the model fills the view; handles are drawn over it.
- Narrow views: tool shelf, sidebar, statistics and navigation gizmo still crowd each other; some sidebar labels are cut off.
- Long dashed parent lines to a root bone beside the character.
- A rig from an earlier version whose own asset used collection names of its own keeps those collections when empty.
- `keep.py` reports an asset it cannot store to the console only.

## ❓ Not checked
- A real mouse, tablet or double click.
- The drop sweep, the earlier saved 3D and flat result files, and opening the built rigs without the add-on: not run again (no change to how limbs are read or weights are bound).
- The new edge-on sentence in a window (text change only).
- The five further sets on Vulkan; header pixels at scale 1.25.
- Launcher subjects `skinned`, `rig`, `real`, and the launcher on Vulkan.
- More than two 3D Views; quadrupeds from the side; Multires timing (an earlier measurement).

