# 🧪 Try it: two tools, build a rig or make an asset

## 📄 In one paragraph

Two tools in Armature Edit Mode build a rig from ready-made pieces or make a new piece from your own bones. This page is for trying both by hand, so that what only a real mouse and eye can judge gets judged.

## 🚀 Start

Each line starts one window on a copy of the test file. Swap `vulkan` for `opengl` to try the other backend.

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405f_close\launch_user_window.ps1 -Backend vulkan -Subject body
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405f_close\launch_user_window.ps1 -Backend vulkan -Subject flat
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405f_close\launch_user_window.ps1 -Backend vulkan -Subject own
```

- **body**: a 3D body, start from nothing (Add menu, "Rig from Assets", or drag from the shelf in Edit Mode)
- **flat**: a flat character
- **own**: a small arm of your own bones, opens in **Make Armature Asset**

## ✅ Per point: what to do, what to expect

| # | Do | Expect |
|---|---|---|
| Two tools | Look at the two buttons at the bottom of the tool shelf, switch between them | Each has its own tool settings, guide, tool shelf panel and sidebar properties. Make's handles take another theme colour than Build's yellow ones |
| 1 | Turn X-Axis Mirror on, drop a Spine, drag one side socket | The socket on the other side follows |
| 3 | Click a shelf tile once, then drag one. Drop an arm, a leg, another arm. Leave Edit Mode and pick "Rig from Assets" again | The first drag works, all wait together on the same armature, the second arm is named .001 |
| 4 | Mirror on: drop a leg on the right side of the screen, then start over and drop on the left | Both give a pair, legs do not cross |
| 5, 11, 12 | Move the mouse around, open and close the sidebar (N) | A slim row at the bottom middle, wizard mark in its corner. Rest the mouse on the words: the keys fade in above. A button lights up, goes down, has a tooltip and acts on release. Build, Cancel and Remove keep their place, also when only Remove is left |
| Slim guide | Drop an asset onto the guide, and drag a handle that lies under its words | Both reach the view; only the buttons keep a click |
| 6 | Preferences, Viewport Anti-Aliasing off, or Smooth Wires Overlay off | Handles and guide lines get hard edges |
| 7 | Click a waiting limb, look next to the mirror button | Flip Root, Flip Bend, **Mirror to Other Side** |
| Mirror later | Mirror off, drop one arm, press Mirror to Other Side | A second arm appears and the two follow each other |
| 8, 9 | Open **Options** at the right of the tool settings | Tweak and Move Selected have icons; the tool's options are in there |
| 10 | Press Build (or Enter) | You stay in **Edit Mode** with the Tweak tool. Ctrl+Z goes back to the waiting pieces |
| 13 | flat: drop arm and leg without a Spine | The guide names the loose pieces. With a Spine they follow |
| Mirror beside the middle | body: move the mesh a little along X in Object Mode, Mirror on, drop a leg | The other leg sits in the model's other leg; the guide says it was fitted |
| Icons | Options popover, the name step, any Cancel | Tweak shows the Tweak tool icon, Capture Picture the screenshot icon, Load Picture the folder, Cancel the white cross |
| 14 | In Edit Mode pick Select Box or Move, then drag a piece from the shelf | The first drag works and the tool switches to Build Rig from Assets |
| 15 | own: press Start in the guide, walk the steps | 4 steps, no "drag to test" |
| 17 | At the name step press Capture Picture, drag a square anywhere, let go | A preview picture of just that square. Esc or right click during the drag cancels |
| 18 | Drop a leg, look from the front, the side and at a slant | The bend arrow is a flat shaded pyramid; face on you see its tip and four faces |
| 19 | Drop a Spine, then drag a leg and release near a hip socket | The socket lights up, the leg starts on it and follows the mesh down, the guide says "attached to Spine: hip L" |

## 🏁 Closing round: what to try

| Point | Do | Expect |
|---|---|---|
| Build | Drop an arm, press Build, then Ctrl+Z | Edit Mode, Tweak tool; Ctrl+Z gives the waiting arm back in the build tool |
| Hint | Rest the mouse on a handle, then on the guide's words | A line, then the full help, both just above the guide with an info icon; nothing looks selected |
| Snap | Drag a joint a little; do it again with Ctrl; then click **Snap** (magnet icon beside the mirror button) and repeat | On: it snaps, Ctrl moves freely. Off: the other way round. The program's magnet in the header only says **what** to snap to; with it off, snapping (also by Ctrl) means sockets, joints and the mesh middle, not the program's snapping |
| Tool shelf | Open the toolbar (T), tab **Rig**; then switch to Object and Pose Mode | Panels **Build Rig** and **Asset** in Edit Mode. The one for the other tool shows only what works from there (its tool button, then Adjust, or Start and Edit Asset). Nothing of the kit elsewhere except Add > Armature |
| Make start | own: deselect all, pick Make Armature Asset | Start greyed, the guide asks for bones; select some and it counts them |
| State | own: Start, leave the steps, Save Asset, click one of its bones, then move a bone end | Green tint "saved", Edit Asset emphasised, then "unsaved changes". A new roll or parent, or deleting the saved asset, does the same; a changed constraint or driver does **not** |
| Your names | own: save an asset from some of the bones, then save it again | Your armature keeps its name; the saved copy is replaced, nothing else is touched |
| Test and back | Select another object too, then in the details press Test Drop, click a limb, Build, **Back to Make Asset** | The test is gone, the details are open again, your selection is back. Switching tools or saving ends it too. Cancel afterwards keeps the draft |

## 🦵 Changed bend, step by step

Start with **body**.

| Step | Do | Expect |
|---|---|---|
| 1 | Drop a leg, press **Build**, switch to Pose Mode | The leg is rigged |
| 2 | Move the foot control up | The leg bends, the skin follows |
| 3 | Go back to Edit Mode with Build Rig from Assets active, click the leg (double-click if another asset is active) | Its handles show; the mesh is at rest |
| 4 | Press **Flip Bend**, or drag the knee handle sideways | Only the knee changes sides, the ankle stays. The button says **Apply** |
| 5 | Press **Apply** | You stay in Edit Mode; the report says "its pose was cleared". No twist in bones or skin |
| 6 | Switch to Pose Mode | The mesh stands as before the rig. Lift the foot again: the knee goes the new way |
| 7 | Keys | A key set on the foot control before step 3 is still in the action |

## ⚙️ Technical

- The launcher works on a copy of the test file, uses its own settings folder and enables the add-on from its own folder; nothing is installed.
- Options of the start line: `-DryRun` shows what would start; `-SelfCheck` takes a picture and quits by itself.
- "Unsaved changes": bone places, rolls, parents among the asset's bones, the answers, and whether the saved asset is still there.

## 👀 Worth judging

- Ctrl with the program's magnet off no longer reaches its vertex, edge, face or step snapping. Is that right?
- Is the yellow warning line readable enough in the light theme?
- With many assets on a rig, turn the view in Make Armature Asset: does it stay smooth?

- The guide covers a strip at the bottom of the view; a drop preview behind it is hidden.
- The button icons are a little fainter than in the header, and they do not brighten on hover.
- In narrow views (for example scale 1.25 with tool shelf and sidebar open) the captions go and the buttons are icons with tooltips; narrower still, the guide is not shown.
