# 🧭 Motion View: UX proposal for the native feature

## 1. Overview

Motion paths become something you edit like a curve, and onion skins become something you switch on like Grease Pencil's. The idea behind every gesture is one rule: **the arc and the timing are two separate things**. Arc gestures bend the path and never change a frame number. Timing gestures slide the frame dots along the path and never bend it. The settings sit where animators already look: an Animation popover next to Overlays, the Motion Paths panel and an Onion Skinning panel that mirrors the Grease Pencil one. The prototype tests these ideas by hand before anything is built natively (v1 to v3 were tried by hand; what v3.1 and v4 changed not yet).

## 2. For the animator

### 🎯 Why

- Today a motion path is a picture. You look at it, then go to the Graph Editor to fix what you saw.
- An arc problem and a timing problem look alike in curves. On the path they are easy to tell apart: the line is the arc, the dot spacing is the timing.
- So the path should be the place where you fix both, with the mouse, in the viewport.

### ✋ What you can grab

```
        handle                      handle
          o─────────────■─────────────o          ■  key point
                       ╱ ╲                       o  tangent handle
            ·  ·  · ·╱     ╲· ·  ·  ·            ·  frame dot (one per frame)
          ·        ╱         ╲        ·
        ■                               ■
```

| You grab | Gesture | What changes | What stays |
|---|---|---|---|
| ■ Key point | Drag | 🏹 The pose at that key (the arc passes through the mouse) | All frame numbers |
| ■ Key point | Shift-drag | ⏱️ The key's frame (the pose happens earlier or later) | The path |
| ■ Key point | Ctrl-drag | 🏹 The pose slides along the existing arc | The key's frame |
| o Tangent handle | Drag | 🏹 How the arc enters and leaves the key | All frame numbers |
| · Frame dot | Drag along the path | ⏱️ The spacing: ease in, ease out, favour one key | The path |
| · Frame dot | Ctrl-click | A new breakdown key | The path |

- 🏹 = arc edit, ⏱️ = timing edit.
- The handles work with any tool active, like the move gizmo. No mode to enter.
- 📌 A path shows for what you have selected and follows the selection. "Pin Path" keeps a path on a bone or object after you select something else.
- 👻 While you hover or drag a handle, a ghost of that body part appears at that frame. You see which hand, at which moment, you are moving.

### 🎨 How it looks

It borrows what Bforartists already draws, so nothing new has to be learnt:

| Element | Looks like | Theme colour used |
|---|---|---|
| Key point | Curve control point | 3D View vertex / selected vertex |
| Tangent handle | Curve handle, coloured by its type | Free, Auto, Vector, Aligned, Auto Clamped |
| Under the mouse | Gizmo highlight | Gizmo Highlight |
| Being dragged | Active gizmo | Gizmo Primary |
| Spacing slip | Secondary gizmo | Gizmo Secondary |
| Onion skins | Grease Pencil onion skins | Same before / after colours |

A key selected on the path is the same key selected in the Dope Sheet and Graph Editor. The tangent handle on the path is the Graph Editor handle, seen in 3D.

### 🗂️ Where the settings live (v4: one layout, three places)

One function draws each block, so the three places cannot drift apart: `draw_onion_settings` and `draw_paths_settings`. Every property is in each place **once**, one drop-down per row, children indented under their checkbox, the cosmetic options in a collapsed **Display** group.

```
 Onion Skin   [x] Onion Skin          Opacity [ 0.45 ]
                Show On [Active v]   Mode [Keyframes v]
                Keyframes Before [3]   Keyframes After [3]   Frame Step ...   Filter by Type ...
                > Display: Style, Fade, Follows Edit, Selected Part Only, Custom Colors
 Motion Paths [x] Motion Paths        Bone Point [Auto v]
                > Display: Lines + Thickness, Frame Dots, Spacing Ticks, Keyframes, Frame Numbers, Color By, Opacity
                > Handles: Path Handles, Handle Size, Edit Ghost
                > Spin Trails: Mode, Size, Opacity, Fade, Range, Step
```

| Place | What it holds | Operators |
|---|---|---|
| **Header "Animation" popover** (next to Overlays; in the prototype at the right end of the header; Object and Pose Mode; hidden for Grease Pencil objects) | both blocks; the one place for settings; a read-only "Pinned: N" | none |
| **Sidebar > Animation tab > "Motion View"** (the old Motion tab is gone) | both blocks; a closed **Housekeeping** sub-panel (Refresh, Handles: Gizmo or Tool, cache numbers) | none (Refresh lives in Housekeeping) |
| **Properties > Object / Armature data > Motion Paths** | header checkbox = live paths, Bone Point, a read-only hint, the sub-panels Display, Handles, Spin Trails; Blender's panels re-parented below as **Legacy Motion Paths** / **Legacy Display** holding "Live Paths Use This Range" and **Bake to Legacy Motion Paths** | only the bake |
| **Properties > Armature data and mesh Object > Onion Skinning** | the Onion Skin block | none |

**Operators live where operators live** (the layout is the same list everywhere): the left tool shelf (Pose tab, Object tab, and an Animation tab panel for Object / Pose Mode) and the menus (Pose > Motion Paths inline, Object > Animation sub-menu, the right-click menu on a path point):

```
   [x] Live Motion Paths   (toggle)
   Pin Path / Unpin Path / Clear Pins
   Insert Key Here / Delete Key
   Select All / Select None
   Automatic, Auto Clamped, Vector, Aligned, Free      (Set Handle Type)
   Bake to Legacy Motion Paths
```

An entry that cannot work stays visible and disabled, and the tooltip says why ("Select a key on a motion path first", "Switch Motion Paths on first"). The Live toggle and the Bake use different icons.

#### Legacy Motion Paths

Blender's own motion paths are baked: they are calculated once, stored on the object and go stale. Ours are live. To keep both without two competing panels, Blender's panels become a **Legacy Motion Paths** sub-panel under ours, with its Display options under **Legacy Display**, and one operator of ours, **Bake to Legacy Motion Paths** (writes the live paths into the legacy ones; Blender's own Calculate / Update / Clear stay in the panel). "Live Paths Use This Range" lets the live path follow Blender's start/end frames.

#### Spin Trails (display only)

A path says where a point goes, not how the object turns on the way. Spin Trails add that: **Axes** draws the paths of the tips of the local X, Y and Z axes (theme axis colours), **Bounding Box** the paths of the eight corners of the object's box (a bone's box: length by width) in the path colour. Off by default; Size, Opacity, Fade, Step, and a Range of Around Edit (the sections next to the hovered, dragged or most recently selected key) or Whole Path. At most 24 paths get trails, the hovered or dragged one first; during playback they hold still. Thin, under the path and handles, never clickable, honouring the path Opacity and the Overlays and Gizmos switches. They cost nothing while Off.

### 🧭 Mode rules

| What | Pose Mode | Object Mode | Armature Edit Mode |
|---|---|---|---|
| Path of a selected bone | shown, editable | gone | gone |
| Path of a selected object | not shown | shown, editable | not shown |
| Pinned bone path | shown, editable | shown, display only | shown, display only |
| Pinned object path | shown, display only | shown, editable | shown, display only |

A display-only path never takes a click: it is not a hit target, so it cannot swallow a click meant for something else. Its keys are drawn at half strength without their light outline, and the menu, tool shelf and sidebar entries (Delete Key, Set Handle Type, Insert Key Here, Select All) leave it alone.

### 👻 The edit ghost, calmly

- One yellow ghost at a time, solid (no wire), drawn **on top of** the character and the onion skins, so it is always readable.
- It appears when the mouse has rested on a point for 0.04 s and fades in over 0.05 s (out over 0.08 s). Sweeping across a dense path at 20 dots a second shows a ghost per dot, never more than one full and one fading. The frames 8 each side of the hovered point are prepared ahead, so the next dot's ghost is ready, and the previous ghost stays until the new one is.
- Moving to another point crossfades: one ghost fades in while the old one fades out.
- While you drag, the ghost is bound to the drag and shows the frame you are on (slipping in time follows the key); it does not flicker or duplicate.
- **Onion Skin Follows Edit** (on by default): while a point is settled-hovered or dragged, the onion skins are centred on that frame instead of the playhead. The change is a crossfade.
- Onion skins are hidden during a transform only when they would be wrong: an unkeyed channel of the subject or something it depends on changed. Posing a keyed bone or object without a new key leaves them up.
- Reduce Motion (Preferences > Interface) turns all fades off; things switch.

## 3. Technical notes

- **Why arc and timing separate cleanly.** Between two keys, each channel is a Bezier with four value control points and four time control points. The path in space depends only on the values. The frame at which each spot is reached depends only on the times. Arc gestures write values. Timing gestures write times. The handles a timing gesture touches become Free, so they are not recomputed.
- **Tangent handle position.** It is the path point computed with the channels at their handle values. For a location-driven point (object, root, IK control) this is the exact Bezier control polygon of the path. For a rotation-driven bone tip it is a close visual stand-in.
- **Native mapping (v4).** The settings blocks are two functions in `properties_animviz.py` (`draw_onion_settings`, `draw_paths_settings`), called by the viewport Animation popover, the sidebar panel and the Properties panels; the Legacy panels are the existing motion path panels with a new parent (no re-parenting hack: just `bl_parent_id`). Spin Trails are one more line batch per path in the motion path overlay, built from the cached matrices (object `bound_box`, bone length and width), under the path and handle drawing; the ghost on top is its own overlay pass with its own depth, not a clearing of shared depth (the prototype resets the depth under the ghost's own silhouette; v4 as first built cleared the whole depth buffer, which the review replaced).
- **Native mapping.** Handles become a gizmo group in the overlay engine's motion path drawing. Selection shares the key selection flags. Drags run through the transform system, so proportional editing, snapping and axis locks come for free. Settings: the overlay switches go in `View3DOverlay`; the onion skin settings mirror the Grease Pencil onion settings on the armature; the live path settings extend `bAnimVizSettings`. Those last two are saved in the file, so they need a compatibility check with Blender before any native work.
- **Decided.** Shift-drag on a key slips it in time. Paths show for the selection only and rebuild live as the selection changes; "Pin Path" on a bone or object is the opt-in way to keep one.
- **v3 additions.** Onion skins also work for animated mesh objects (selected or pinned): a rigid object is evaluated once and only its world matrix changes per frame; an object with time-varying modifiers or animated shape keys gets per-frame vertices. A path's range grows to include its keys (up to 1000 frames beyond each end), so a key before the scene start or after Blender's range end can be grabbed. A key wins over frame dots drawn under it, whatever their distance in time from the playhead.
- **Open questions for the hands-on.** Whether frame dots are too small to grab on dense paths. Whether the edit ghost should be the part or the whole character. Whether gizmo-style handles ever get in the way of selecting bones.
