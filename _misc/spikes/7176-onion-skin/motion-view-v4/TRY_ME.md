# Motion View v4: try it

Onion-skin ghosts and editable motion paths for the 3D View, with handles that work like curve handles. A research prototype: it may be rough. It never touches your original files. v4 answers your notes from the hands-on with v3 (v3.1 answered the first of them): one settings layout in every place, the operators in the tool shelf and menus, a yellow ghost that is always on top and appears fast, and a new display-only helper, **Spin Trails**.

## 🚀 Start (PowerShell, in this folder)

```
$env:BFORARTISTS = "<bforartists>"                           # the Bforartists build folder (or pass -Bforartists <folder> to each call)
.\launch_motion_view.ps1 -Scene walk                  # biped walk, bouncing Ball, moving camera (48 frames)
.\launch_motion_view.ps1 -Scene walk -Handles tool    # handles only with the Motion Path tool
.\launch_motion_view.ps1 -Scene tentacle              # 12 connected bones
.\launch_motion_view.ps1 -Scene rigify                # Rigify biped, arms and feet swing
.\launch_motion_view.ps1 -Blend <path to your file>.blend      # your own file (a copy is opened; no bone is selected at the start)
```
The three `-Scene` files are not in the repository; from a repository copy use `-Blend` with a file of yours.

A separate Bforartists window opens with its own settings. Close it yourself when done. The walk starts in Pose Mode with the **hips selected** and the key nearest the playhead selected. Nothing is pinned. Select a bone to see its path; **Pin Path** keeps it. To see the Ball's exact curve handles: Object Mode, select the Ball. On the Rigify start the torso only bobs in place, so its keys sit on top of each other in pairs: select the IK hand to try the handles.

A small **event log** is written to `logs\events_<time>.jsonl` (every press that reaches Motion View, gesture, refusal, key selection, setting change, path change, what the mouse is over, when and why the path handles stop taking clicks, caught errors). If something does not work, attach that file to the issue with a sentence about what you did.

## 🆕 What changed since v3.1 (keyed to your notes)

| Your note | What v4 does |
|---|---|
| Options feel not consistent, lump them together | **One layout function** draws the settings in all three places (header Animation popover, sidebar, Properties editor). Each property appears once per place, one drop-down per row, a collapsible **Display** group for the cosmetic options. The Onion Skin block is the same everywhere, the Motion Paths block is the same everywhere. |
| Too many places | The Animation popover is **the** settings place. The sidebar has no "Motion" tab any more: one panel **Motion View** in the sidebar **Animation** tab (settings only, no buttons, a closed Housekeeping at the bottom). |
| Operators belong in the tool shelf and menus | Pin / Unpin / Clear Pins, Insert / Delete Key, Select All / None, the five handle types, the Live toggle and Bake are in the **left tool shelf** (Pose tab, Object tab, and a new **Animation** tab) and the menus (Pose > Motion Paths, Object > Animation). The settings places keep only "Pinned: N" (how many paths are pinned); the popover also has **Pin This Frame** for onion skins in Selected mode. |
| Properties editor: Motion Paths | The **Motion Paths** panel is ours now (checkbox = live paths, Bone Point, Display / Handles / Spin Trails sub-panels). Blender's own bake settings moved into a sub-panel **Legacy Motion Paths** with **Bake to Legacy Motion Paths** (our only button there; Blender's own Calculate / Update / Clear stay in it). In this prototype our Motion Paths panel sits near the bottom of the tab (an add-on panel cannot be placed in the middle); natively it takes the old panel's place. **Onion Skinning** on Armature data and on mesh objects uses the same layout. |
| Edit ghost should be on top | The yellow ghost is drawn **over the onion skins and the character** (it resets the depth under its own shape first; the rest of the scene's depth is kept, so gizmos and other overlays drawn after it are not affected). Measured offscreen on the final code: 99-100 percent of its silhouette shows in the ghost's own colour with onion skins in front. The builder's first v4 run measured 73-79 percent for the ghost drawn the old way (not on top); that run used a first method (clearing the whole depth buffer), which the review replaced by the current one, and the review showed both give the identical picture (0 pixels differ). |
| Ghost too slow to appear | Dwell **0.15 s -> 0.04 s**, fade in 0.05 s, fade out 0.08 s. The frames **8 each side** of the hovered point are prefetched (nearest first), the previous ghost stays until the new mesh is ready (at most half a second, and never after the mouse left the path). Only one ghost is fully drawn at a time, also while you sweep. |
| Onion skins vanish when I pose a keyed bone | They hide during a transform **only** when an unkeyed channel or something the subject depends on changed. Moving a keyed bone or object without a new key leaves them up, so you can pose against them. When a key is written (Auto Key at the end of a move, a key edited in the Graph Editor) the onion skins between its neighbouring keys hide for a moment until the new in-betweens are cached, instead of showing the old ones; the others stay. |
| (new) Spin Trails | Shows how an object or bone **turns** along its path. See below. |

## 🌀 Spin Trails in five lines
1. **Spin Mode**: Off (default), **Axes** (three faint lines that the tips of the local X, Y, Z axes draw, in your theme's axis colours) or **Bounding Box** (the eight corners of the object's box, or of a bone's box, in the path colour).
2. **Size** (0.5 for axes, 1.0 for the box), **Opacity** 0.35, **Fade** (fainter away from the point you work on), **Step** (every N-th frame).
3. **Range**: **Around Edit** (the sections around the hovered, dragged or most recently selected key; default) or **Whole Path**.
4. An axis cross or box wire is drawn at the current frame and at the hovered / dragged frame. Trails sit under the path and handles, are thin, never take a click, follow pins, modes and live edits, and cost nothing while Off. They are drawn on at most 24 paths (the one you hover or drag first); during playback they hold still and follow again when you stop.
5. Display only: nothing is written to your file. Cost measured on six paths, Whole Path: about 1.3 ms (Axes) and 1.8 ms (Box) to build; the marks of one path took 0.1 ms per redraw in the builder's run and 0.5 to 0.6 ms in the final run (shared machine). Rigify with every bone selected (222 paths, 24 with trails): a frame change with Fade costs about 22 ms instead of 12 ms with trails Off.

## 🖱️ Gestures (unchanged)

| On | Gesture | What happens |
|---|---|---|
| Key point | Click / Shift-click | Selects (also in the Dope Sheet and Graph Editor) / adds or removes |
| Key point | Drag | Moves the pose at that key. Several selected keys move together. |
| Key point | Shift-drag | **Slips the key in time**, the path shape stays. |
| Key point | Ctrl-drag | **Slides along the path**, the frame stays. |
| Handle dot | Drag | Bends the arc (handle values only). |
| Frame dot | Drag | **Slips the spacing**: the dots slide along the same curve. |
| Frame dot | Ctrl-click | Inserts a key. |
| A path point | Right-click | The menu, with everything below. |
| Any gesture | Esc / right mouse | Cancels exactly. One Ctrl+Z per gesture. |

Keys are written **even with Auto Key off**. Some points are refused with a message (locked channels, IK, drivers, constraints, connected head, linked rig, NLA tweak mode).

## 🎛️ Where things are now
- **Header, Animation popover** (the onion skin button; in this prototype it sits at the **far right of the 3D View header, after the shading buttons**, because an add-on cannot insert into the middle; natively it is one more button right after Overlays): all settings. Shown in Object and Pose Mode, hidden for Grease Pencil objects.
- **Sidebar > Animation tab > Motion View**: the same settings. A closed **Housekeeping** panel holds Refresh, Handles: Gizmo or Tool, the cache numbers and Experimental.
- **Left tool shelf**: Pose tab > Motion Paths, Object tab > Motion Paths, and the **Animation** tab > Motion Paths (needs the shelf tabs switched on in the View menu). Entries that cannot work are greyed with a reason.
- **Menus**: Pose > Motion Paths, Object > Animation > Live Motion Paths, and the right-click menu on a path point (unchanged).
- **Properties editor**: Object / Armature data > **Motion Paths** (ours), with **Legacy Motion Paths** and **Legacy Display** inside; Armature data and mesh Object > **Onion Skinning**.
- **Bone Point** is Automatic: the head for bones whose location keys really move them (roots, IK controls), the tip for limbs.

## ⚠️ Known rough edges (v4's changes were not tried in a window yet)
- What v3.1 and v4 changed was tested **headless** only: the faster hover, the ghost on top, the popover, the sidebar panel, the menus and tool shelf panels in their new place, Legacy Motion Paths and the spin trails. The gizmo route, the hover, the right-click menu and the gestures worked by hand in v3.
- **Selecting keys after the Edit Ghost switch** could not be reproduced (see the table). The log now says when and why the path handles stop taking clicks.
- **A key under another gizmo.** Blender asks the gizmos that existed before Motion View started first: the Object Gizmos of the Viewport Gizmos popover, and the gizmo of the tool that was active at the start, take a press on a key under them (at the object's origin, i.e. a key under the playhead). With the default Select tool nothing is there; a tool picked later does not take it.
- Two keys on one spot (a hold): the one nearest the playhead is taken. Put the playhead near the other to grab it.
- A pendulum path (arm swing) overlaps itself on screen; clicking picks the point closest in time to the playhead.
- A handle drag leaves the pose at its key unchanged, so the edit ghost does not move during it.
- Slipping a key, slipping spacing and changing handle types turn the affected handles to Free or Aligned; Automatic is gone until you set it again.
- Slip spacing refuses a held (Constant) segment; Linear and eased segments are converted to Bezier.
- An object counts as deforming when it has a modifier of a type that can change over time (also when it does not, e.g. a static Geometry Nodes, Displace or Simple Deform modifier) or animated shape keys: its onion skin then takes per-frame vertices and costs more. Only mesh objects get onion skins.
- The edit ghost on top resets the depth only under its own shape. Gizmos drawn later in the same spot treat the ghost as solid (as any object); not seen in a window.
- The re-parented Legacy panels in the Properties editor were checked headless only (attributes and registration restored exactly on switching off, also after a half-failed start, File > New, Load Factory Settings and Reload Scripts). If a Blender build refuses the re-parenting, the add-on falls back: Blender's own "Motion Paths" stays where it was (with the Bake button added) and ours, also called "Motion Paths", sits near the bottom of the tab. After switching Motion View off in a running session, a Properties editor opened later lists Blender's Motion Paths panel near the bottom until Bforartists restarts. "Reload Scripts" in the prototype window removes the header button and the menu entries (restart the prototype).
- Spin Trails: the Axes of a bone use the half bone length as their size at Size 0.5; very long chains of tiny bones look noisy in Whole Path.
- The "Reduce Motion" preference turns the fades off; this was only tested by switching the preference in code.

## ❓ Tell us after trying
1. Hover speed: the ghost now appears after 0.04 s. Right, too eager, still slow? Does sweeping over a dense path feel calm, or does it flicker?
2. Ghost on top: is the yellow ghost always readable now? Does it ever hide something you need?
3. Consistency: are the three places (popover, sidebar, Properties) now the same to you? Is anything still in the wrong place or twice?
4. Operators: do you find Pin, Insert Key, the handle types and Bake where you look for them (tool shelf, menus)? Which of the three do you use?
5. The name **Legacy Motion Paths** for Blender's baked paths and its panel: clear, or would you name it differently?
6. Spin Trails: Axes or Bounding Box, which one tells you more? Too noisy, too faint, wrong default range or size?
7. Onion Follows Edit and Show On: any change after the transform rule (skins stay while you pose a keyed bone)?
8. Did any key fail to be grabbed, did anything flicker, lag or look stale after Ctrl+Z? Attach the event log.
