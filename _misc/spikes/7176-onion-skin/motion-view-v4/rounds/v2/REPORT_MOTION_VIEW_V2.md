# 🎬 Motion View prototype v2: report

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), Release, Windows. Headless runs only.

## 1. Overview

v2 turns the motion path into something you edit like a curve, in the viewport, with any tool active. Key points have tangent handles in the theme's curve colours. The idea behind every gesture is one rule: the arc and the timing are separate edits. Arc gestures bend the path and change no frame number; timing gestures slide the frame dots along the path. Paths show for the selection only, and a pin keeps one. A ghost of the body part appears on the handle you touch. The settings moved from the sidebar to the Overlays popover, the Motion Paths panels and an Onion Skinning panel laid out like Grease Pencil's. An independent review found and fixed nine blocking problems. The final suite passes with 1143 checks and 0 failures. Nothing has been run in a real window yet: the hands-on decides whether it feels right.

## 2. For the animator

### 🎯 Why

- A motion path today is a picture. You look, then fix it elsewhere.
- On the path, an arc problem and a timing problem are easy to tell apart: the line is the arc, the dot spacing is the timing.
- So the path should be where you fix both, with the mouse.

### ✋ What you can grab

![Path with key points and tangent handles](../../pictures/v2_1_path_handles.png)

| You grab | Gesture | What happens | Kind |
|---|---|---|---|
| ■ Key point | Click | Selects it, also in the Dope Sheet and Graph Editor | |
| ■ Key point | Drag | The pose at that key follows the mouse | 🏹 arc |
| ■ Key point | Shift-drag | The key slips in time; the pose stays | ⏱️ timing |
| ■ Key point | Ctrl-drag | The pose slides along the existing arc; the frame stays | 🏹 arc |
| ○ Tangent handle | Drag | Shapes how the arc enters and leaves the key | 🏹 arc |
| · Frame dot | Drag | Slips the spacing between two keys | ⏱️ timing |
| · Frame dot | Ctrl-click | Inserts a key | |

![Spacing slip: same curve, the dots move](../../pictures/v2_2_spacing_slip.png)

### 👀 What else is new

- 📌 **Selected only, pin to keep.** A path shows for the selected bone or object and follows the selection. Pin Path keeps it.
- 👻 **Edit ghost.** The body part of that path appears at the handle's frame while you hover or drag.
- ✨ **Fade.** The hover highlight, the hovered key's handles and the edit ghost fade in and out; nothing pops.
- 🎨 **Theme look.** Key points use the 3D View vertex colours, handles use the curve handle colours by type, hover uses the gizmo highlight colour. Onion skins use Grease Pencil's default colours.
- 🦴 **Bone Point: Automatic.** Roots and IK controls show their head path, FK bones their tip path.
- 🗂️ **Settings in place.** Overlays popover > Motion; Armature data > Onion Skinning; Motion Paths panel > Live Paths; Pose > Motion Paths menu.

![Drawn by the add-on, offscreen](../../pictures/offscreen_handles_biped.png)

### ⚖️ What to expect

| Status | Item |
|---|---|
| ✅ | Arc gestures are exact on every tested rig |
| ✅ | Timing gestures leave the path exactly in place for points moved only by their own keys: hips, objects, IK controls |
| ⚠️ | For a hand or foot on an FK chain, the body above keeps its own timing, so the path can shift 2–5 mm. The cursor text says so |
| ⚠️ | Timing gestures and handle drags freeze the touched handles as Free or Aligned. Setting them to Automatic again reshapes the edit |
| ⚠️ | Never run in a window: the gizmo with real mouse events, the fade timing, the panels in place, UI scale on screen |
| ❌ | Not built: tangent handles that solve two bones; timing in the parent's space for limbs |

## 3. Technical

### 3.1 The arc and timing model

Between two keys each channel is a Bezier with four value control points and four time control points. The path in channel space depends only on the values.

| Edit | Writes | Never writes |
|---|---|---|
| Key move | key value, both handle values shifted with it | times |
| Handle move | that handle's value (and the opposite one if Aligned) | times, key values |
| Slide along path | key value | times |
| Slip key in time | key time; handle times of the key and of the neighbours' facing handles, scaled to the new segment lengths | values |
| Slip spacing | the two handle times of the segment | values |

- **Tangent handle position.** The path point computed with the driving channels at their handle values, parent taken at the key frame from the cache. For a location-driven point this is the exact Bezier control polygon.
- **Spacing solve.** Out-handle time `t0 + a`, in-handle time `t1 - b`. One parameter `g` with `a = a0·exp(g)`, `b = b0·exp(-g)`. The time at the target curve parameter is monotonic in `g`; bisection finds it. `a` and `b` are clamped inside the segment.
- **Handle recalculation.** Blender's own f-curve update re-types and re-aligns handles. The add-on avoids it after handle and timing writes and uses a guarded update after key moves.
- **Limit found by the review.** "Path unchanged" holds in channel space. In world space it holds when nothing above the point moves and all driving channels share key frames and handle lengths.

### 3.2 Measured

| Quantity | Result |
|---|---|
| Handle direction vs numeric path tangent | 0.008° biped, 0.034° Rigify |
| Handle dot lands on the target | 8e-5 mm |
| Spacing slip, path vs original (root-like points) | 5e-7 m worst |
| Spacing slip, landing error | below 3e-8 m |
| Slip key in time, path vs original (root-like points) | 7.8e-6 m worst |
| Timing edits on FK limb tips, world path shift | 2.6–5.1 mm (walk), 4.2–4.4 mm (Rigify) |
| Timing edits, location and rotation keyed on different frames | 71–76 mm (warned) |
| Slide along path, limb tips, after the review patch | 0.3–23 mm off the arc (shown at the cursor) |
| Cancel and undo | exact, all f-curves bit-identical |
| Cost per mouse move | 2.2–3.7 ms biped, 5.5–9.3 ms Rigify |
| Hit test per mouse move | 0.49 ms with 444 paths (12.1 ms before the one-pass rewrite) |
| Idle redraw requests when nothing fades | 0 |

### 3.3 Input routes

- **Gizmo route (default).** One gizmo group with one gizmo. Its hit test runs the shared pick and stores the hover. The gizmo draws nothing; the draw handler draws everything. The review confirmed from the application source that the hit test is called for this kind of 3D gizmo and that no second undo step is pushed. Any exception switches the route off and leaves the tool route.
- **Tool route (fall-back).** The Motion Path tool with the same gesture code and the Select Box fallback keymap.
- **Pick rules.** Keys beat handles beat frame dots only when really closer. Ties go to the frame nearest the playhead. Over a bone, a frame dot takes the click only on the drawn dot itself.

### 3.4 Review

Full text: `review/REVIEW.md`. Verdict: not ready as built, ready with the patch set. Patched: clicks swallowed over bones; 2-bone guard lost from v1; rebuild of every path four times a second; slide leaving the arc; hidden edits on connected-head paths; Overlays and Gizmos toggles ignored; linked data and NLA tweak mode; the tool selecting nothing; one-way selection. All v1 review fixes are still present and proven again.

After the review, one more pass added the hover fade, Automatic bone point, the one-pass hit test, UI scale for ticks and text, and comments for maintenance and a native port. The reviewer's probes were run again on the final code: same recorded rows, one improved (hit test cost).

That pass got its own independent check (`review/followup/`, hunks marked `# REVIEW3:`). It compared the code to the reviewed baseline with comments stripped and found no change outside the four intended items. It found and patched three problems: the tool route lost its hover (and so its right-click menu) because the gizmo group's poll cleared it; with two 3D views or quad view the hover flickered because each region's gizmo cleared the other's hover; Automatic bone point counted constant location curves, which would give every limb a head path in files keyed with Whole Character. The one-pass hit test gave identical hits to the reviewed one on 267,524 mouse positions. Eleven wrong comments were corrected. Open from that check: the fades do not honour the Reduce Motion preference, and a fast sweep over many dots keeps up to about 20 ghost frames wanted for half a second.

### 3.5 Tests

Final suite: **1143 checks, 0 failed.**

| Suite | Subject |
|---|---|
| t1–t7, t10 | v1: cache, invalidation, paths, manipulation, zero cost when off, drawing, launcher flow, rig speed |
| t11 | Tangent handles |
| t12 | Spacing slip |
| t13, t14 | Slip in time, slide along path |
| t15 | Selection, pins, operators |
| t16 | Pick, gizmo and tool routes on stand-in events |
| t17 | UI registration and draw code on a recording layout |
| t18 | Edit ghost, onion filter, drawing |
| t19 | Cost per mouse move |
| t21 | Fade state machine, Automatic bone point, pick cache |

### 3.6 Known open items

- Path targets do not update during playback.
- Pins on renamed bones stay in the list.
- Hovering with the edit ghost on a 200k-vertex mesh keeps up to 60 MB of ghost frames until the budget evicts them.
- A click on a path key deselects the Graph Editor keys of the other shown paths only.
- Key markers in NLA tweak mode are drawn at action time (edits are refused there).
- Eased segments (Back, Elastic) lose their overshoot when slipped.

### 3.7 What a native version changes

- Handles become a gizmo group in the 3D View with the overlay engine drawing paths and ghosts.
- Drags go through the transform system: proportional editing, snapping, axis locks.
- Limb timing can be solved in the parent's space, which removes the world-path shift.
- The cache hooks the animation system's change notifications instead of comparing f-curves.
- Settings live on the overlay, the motion path settings and the armature. The last two are saved in files and need a compatibility check with Blender first.
- Every module in `code/motion_view/` starts with a "Native mapping" note, and Python-only workarounds are marked `# PROTOTYPE ONLY:`.

### 3.8 Files

`code/motion_view/` (add-on), `code/launch_motion_view_user.py`, `launch_motion_view.ps1`, `scenes/`, `tests/`, `pictures/`, `TRY_ME.md`, `UX_PROPOSAL.md`, `review/`.
