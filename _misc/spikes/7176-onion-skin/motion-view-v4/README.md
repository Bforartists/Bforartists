# 🎬 Motion View prototype v4: curve-like path editing, onion skins on the active subject, spin trails (task #7176)

Three levels: [1. Overview](#1-overview), [2. For animators](#2-for-animators), [3. Technical details](#3-technical-details). This folder belongs to spike #7176 (onion skin ghosts). The first prototype is in [`../motion-view-v1/README.md`](../motion-view-v1/README.md); the spike's own findings are in [`../FINDINGS.md`](../FINDINGS.md). This folder is the final state of the work from v2 to v4, plus the record of each round ([`ROUNDS.md`](ROUNDS.md)).

## 1. Overview

Motion View is a **research prototype written in Python** (bpy, gpu, numpy) for the 3D View. It turns the motion path into something you edit like a curve, in the viewport, with any tool active: key points, tangent handles and frame dots can be grabbed, and one rule keeps the edits clean (arc edits change only values, timing edits change only times). Paths show for the selection, a yellow edit ghost of the touched body part follows the mouse, onion skins are drawn for the active character or object only, and display-only spin trails show how things turn along a path. It exists to find out how the interaction should feel before a native (C++) version is built on it. It was built and reviewed independently in four rounds (v2, v3, v3.1, v4); the headless suite has 1565 checks and 0 failed. An animator tried v1, v2 and v3 by hand in a real window: the gizmo route, the hover, the right-click menu and the gestures worked. The feedback from the hands-on with v3 led to v3.1 and v4; what those two rounds changed has only been tested headless so far, not by hand. All measured numbers come from headless runs on a shared machine.

## 2. For animators

### 🎯 Why

- A motion path today is a picture. You look at it, then go to the Graph Editor to fix what you saw.
- On the path, an arc problem and a timing problem are easy to tell apart: the line is the arc, the dot spacing is the timing. So the path should be where you fix both, with the mouse.
- Onion skins should be as easy to switch on as Grease Pencil's, and should show only what you are working on.

### ✋ What you can grab

![Path with key points and tangent handles](pictures/v2_1_path_handles.png)

| You grab | Gesture | What happens | Kind |
|---|---|---|---|
| ■ Key point | Click / Shift-click | Selects it (also in the Dope Sheet and Graph Editor) / adds or removes | |
| ■ Key point | Drag | The pose at that key follows the mouse; selected keys move together | 🏹 arc |
| ■ Key point | Shift-drag | The key slips in time; the path shape stays | ⏱️ timing |
| ■ Key point | Ctrl-drag | The pose slides along the existing arc; the frame stays | 🏹 arc |
| ○ Tangent handle | Drag | Shapes how the arc enters and leaves the key | 🏹 arc |
| · Frame dot | Drag | Slips the spacing: the dots slide along the same curve | ⏱️ timing |
| · Frame dot | Ctrl-click | Inserts a key | |
| A path point | Right-click | The menu with all of the above | |
| Any gesture | Esc / right mouse | Cancels exactly. One Ctrl+Z per gesture | |

Keys are written even with Auto Key off. Some points are refused with a message (locked channels, IK, drivers, constraints, connected head, linked rig, NLA tweak mode).

| Spacing slip: the dots move, the curve stays | Handle drag: the arc bends, key and times stay |
|---|---|
| ![Spacing slip](pictures/v2_2_spacing_slip.png) | ![Handle drag](pictures/v2_3_handle_drag.png) |

![Slide along the path](pictures/v2_4_slide.png)

### 👀 What else is in it

- 📌 **Selection-only paths, pins to keep.** A path shows for the selected bone or object and follows the selection. Pin Path keeps one. Mode rules: bone paths in Pose Mode, object paths in Object Mode; pinned paths always show and take clicks only where they can be edited.
- 👻 **Edit ghost.** One solid yellow ghost of the body part (or object) at the frame you hover or drag, shown after the mouse rests (0.04 s), always drawn over the onion skins. "Onion Skin Follows Edit" centres the onion skins on that frame.
- 🧅 **Onion skins on the active subject.** Blue before, orange after, for the active armature or object (or the selected ones, with Show On). A subject with no animation gets no onion skins, no path and no edit ghost. They stay up while you pose a keyed bone and hide only when an unkeyed channel or something the subject depends on changes.
- 🌀 **Spin trails** (display only): Axes (three lines in the theme's axis colours) or Bounding Box (eight corner lines), with size, opacity, fade, range and step.
- 🎨 **Theme look.** Key points use the 3D View vertex colours, handles the curve handle colours, hover the gizmo highlight colour.

| Edit ghost with Onion Skin Follows Edit | Ghost drawn on top of the onion skins |
|---|---|
| ![Edit ghost follows the edit, biped](pictures/offscreen_edit_ghost_follow_biped.png) | ![Ghost on top, biped](pictures/offscreen_ghost_on_top_biped.png) |
| ![Edit ghost follows the edit, Rigify arm](pictures/offscreen_edit_ghost_follow_rigify.png) | ![Ghost not on top: the v4 comparison](pictures/offscreen_ghost_not_on_top_old_biped.png) |

The picture at the lower right is older than the final code: the builder's v4 test drew it before the review patch, with the on-top step switched off, so it shows the ghost the old way (v3.1), partly covered by the onion skins. It was not drawn again after the patch. The picture above it is from the final code.

| Handles on the biped | Handles on a Rigify arm |
|---|---|
| ![Handles, biped](pictures/offscreen_handles_biped.png) | ![Handles, Rigify](pictures/offscreen_handles_rigify.png) |

| Onion skins on an animated cube | Show On: the bouncing ball only |
|---|---|
| ![Cube onion skins](pictures/offscreen_cube_onion.png) | ![Show On with the Ball](pictures/offscreen_show_on_ball_biped.png) |

| Spin trails: Axes | Spin trails: Bounding Box |
|---|---|
| ![Spin trails, Axes](pictures/offscreen_spin_axes_cube.png) | ![Spin trails, Box](pictures/offscreen_spin_box_cube.png) |

All pictures are drawn offscreen by the add-on's own drawing code (no window) or plotted from its data, on generic test figures (a plain biped, a Rigify arm, a cube, a ball).

### 🗂️ Where things are

- 🎛️ **Settings: the *Animation* popover in the 3D View header** (Object and Pose Mode; the onion skin icon). In the prototype the button sits at the right end of the header, after the shading buttons, because an add-on cannot insert into the middle. Natively it goes right after Overlays.
- 📋 **Sidebar: *Animation* tab, panel *Motion View*.** The same settings, options only. A closed *Housekeeping* sub-panel holds the prototype's Refresh, the handle route and the cache numbers.
- 🧰 **Operators: the left tool shelf and the menus.** Tool shelf: Pose, Object and Animation tabs. Menus: Pose > Motion Paths, Object > Animation > Live Motion Paths, and the right-click menu on a path point.
- 🗃️ **Properties editor: *Motion Paths*** on the Object tab and the Armature data tab. The header checkbox switches live paths on. Its sub-panels are *Display*, *Handles*, *Spin Trails* and *Legacy Motion Paths*.
- 🕰️ **Legacy Motion Paths:** Blender's own baked motion path panels, moved inside ours (with *Legacy Display* inside). This is the default. It holds the one operator button in the Properties editor: **Bake to Legacy Motion Paths**. In the prototype our panel sits near the bottom of the tab; natively it takes the old panel's place.
- 🧅 **Onion Skinning:** on the Armature data tab, and on the Object tab of mesh objects.
- Each property appears once per place, with one collapsible Display group.
- **Bone Point** is Automatic: the head for bones moved by their own location keys (roots, IK controls), the tip for limbs.

### ⚖️ What to expect

| Status | Item |
|---|---|
| ✅ | Arc gestures change values only, never a key's time, on every rig tested |
| ✅ | Timing gestures leave the path exactly in place for points moved only by their own keys: hips, objects, IK controls |
| ⚠️ | Slide along the path (Ctrl-drag) is exact for those points; on limb tips it ends 0.3 to 23 mm off the arc (shown at the cursor) |
| ⚠️ | For a hand or foot on an FK chain the body above keeps its own timing, so the world path shifts 2 to 5 mm (2.6 to 5.1 mm walk, 4.2 to 4.4 mm Rigify). The cursor text says so |
| ⚠️ | If location and rotation are keyed on different frames, a timing edit shifts the path 71 to 76 mm (warned) |
| ⚠️ | Timing gestures and handle drags set the touched handles to Free or Aligned; setting them to Automatic again reshapes the edit |
| ⚠️ | The motion path itself stays stale for about 0.15 s after a key edit |
| ⚠️ | Eased segments (Back, Elastic) lose their overshoot when slipped |
| ⚠️ | Switching Motion View off in a running session: a Properties editor opened afterwards lists Blender's Motion Paths panel near the bottom of the tab until Bforartists restarts (cosmetic). If a build refused the re-parenting, the fall-back would show two panels titled "Motion Paths" |
| ❌ | Not built: tangent handles that solve two bones; timing edits in the parent's space for limbs |
| 🔍 | **Not seen in a window yet** (review and notes): everything that v3.1 and v4 changed (see "What was tried by hand" below), the look at UI scale 2, the tool shelf in its column modes, panel positions in a real Properties editor, undo of a move through the real undo system, the fade alpha of the spin trails, trails with Overlays or Gizmos off, a prop parented to a moved bone |

📝 **Open items named by the reviews** (not patched):

- Insert Key with the playhead on a key only reports "Cannot insert a key here".
- The popover has 34 rows with every group open and 14 with the groups closed. The v4 review suggests dropping the hint row and keeping the groups closed.
- The motion path itself stays stale for about 0.15 s after a key edit.
- Hidden property names are not Title Case.
- As of v2: path targets do not update during playback, pins on renamed bones stay in the list, and hovering with the edit ghost on a 200k-vertex mesh keeps up to 60 MB of ghost frames until the budget evicts them.

### 🧪 What was tried by hand, and what was not

- ✅ **Tried by hand in a real window:** v1, v2 and v3, by an animator. The gizmo route (handles working with any tool), the hover, the right-click menu and the gestures worked. The event log of the v3 session has 28 presses through the gizmo route, 27 finished gestures, one refusal with its message (a frame dot with no Bezier segment on both sides) and no errors.
- 💬 **Where the feedback came from:** v3 answers the hands-on with v2; v3.1 and v4 both answer the hands-on with v3. Each round's notes are the "Feedback" part in [`ROUNDS.md`](ROUNDS.md).
- ⏳ **Not confirmed by hand yet:** what v3.1 and v4 changed, including their review patches (Show On, the Animation popover, the one settings layout, Legacy Motion Paths as a sub-panel, the edit ghost on top, the faster hover, the spin trails).
- 🧪 **Everything else** (all numbers below, the test results, the review findings) comes from headless runs (`-b --factory-startup`) on a shared machine, so timings are indicative.

### 🚀 Try it

You need a Bforartists build (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), Windows, Release was used). The three try-out scenes are Blender files and are **not** in this folder; `scenes/make_scenes.py` builds them from source files that are not published either. The launcher opens a copy of a Blender file of yours with `-Blend <path to your file>.blend` (the review advises against production files for now). Step by step: [`TRY_ME.md`](TRY_ME.md). The design behind the choices: [`UX_PROPOSAL.md`](UX_PROPOSAL.md).

```
$env:BFORARTISTS = "<bforartists>"                          # the build folder that holds bin\bforartists.exe
.\launch_motion_view.ps1 -Blend <path to your file>.blend -DryRun   # prints what would start
.\launch_motion_view.ps1 -Blend <path to your file>.blend
```

`-Scene walk`, `-Scene tentacle` and `-Scene rigify` (used in [`TRY_ME.md`](TRY_ME.md)) need the three scene files, which are not published.

The launcher in this folder was edited for publishing (the build folder is a parameter, see [`EDITS.md`](EDITS.md)); the published launcher was only parse-checked, not run (its dry run was run in the work folder before the edit).

## 3. Technical details

### 3.1 The arc and timing model

Between two keys each channel is a Bezier with four value control points and four time control points. The path in channel space depends only on the values; the frame at which each spot is reached depends only on the times.

| Edit | Writes | Never writes |
|---|---|---|
| Key move | key value, both handle values shifted with it | times |
| Handle move | that handle's value (and the opposite one if Aligned) | times, key values |
| Slide along path | key value | times |
| Slip key in time | key time; handle times of the key and of the neighbours' facing handles, scaled to the new segment lengths | values |
| Slip spacing | the two handle times of the segment | values |

- **Tangent handle position:** the path point computed with the driving channels at their handle values, the parent taken at the key frame from the cache. For a location-driven point this is the exact Bezier control polygon.
- **Spacing solve:** out-handle time `t0 + a`, in-handle time `t1 - b`, with one parameter `g`: `a = a0*exp(g)`, `b = b0*exp(-g)`. The time at the target curve parameter is monotonic in `g`, so bisection finds it; `a` and `b` are clamped inside the segment.
- **Handle recalculation:** Blender's own f-curve update re-types and re-aligns handles; the add-on avoids it after handle and timing writes and uses a guarded update after key moves.
- **Limit:** "path unchanged" holds in channel space. In world space it holds when nothing above the point moves and all driving channels share key frames and handle lengths.
- **Pose cache:** one automatic cache, filled by a hidden scene so the playhead never moves; paths and onion skins read it. A key edit invalidates only the frames between the neighbouring keys of the subject (v4: those frames wait for the cache scan instead of showing old skins).

### 3.2 Measured (headless, shared machine)

Numbers from [`rounds/v2/REPORT_MOTION_VIEW_V2.md`](rounds/v2/REPORT_MOTION_VIEW_V2.md) (v2 final code), [`ROUNDS.md`](ROUNDS.md), [`review/REVIEW.md`](review/REVIEW.md) (v4) and [`tests/out/SUMMARY.txt`](tests/out/SUMMARY.txt).

| Quantity | Result | Source |
|---|---|---|
| Handle direction vs numeric path tangent | 0.008° biped, 0.034° Rigify | v2 report |
| Handle dot lands on the target | 8e-5 mm | v2 report |
| Spacing slip, path vs original (root-like points) | 5e-7 m worst; landing error below 3e-8 m | v2 report |
| Slip key in time, path vs original (root-like points) | 7.8e-6 m worst | v2 report |
| Slide along path, limb tips, after the v2 review patch | 0.3 to 23 mm off the arc (shown at the cursor) | v2 report |
| Cancel and undo | exact, all f-curves bit-identical | v2 report |
| Cost per mouse move | 2.2 to 3.7 ms biped, 5.5 to 9.3 ms Rigify | v2 report |
| Hit test per mouse move | 0.49 ms with 444 paths (12.1 ms before the one-pass rewrite) | v2 report |
| Idle redraw requests when nothing fades | 0 | v2 report |
| Spin trail positions vs direct evaluation | within 3e-7 m | v4 review |
| Spin trails, Rigify with all 222 bones selected: frame change plus redraw | 164 ms (Axes), 184 ms (Box) before the review patch; 22 to 25 ms after | v4 review |
| Same, steady redraw | 29 ms before; 11 to 13 ms after | v4 review |
| Same, trail memory | 1.7 MB (Axes), 4.5 MB (Box) before; 0.18 MB, 0.48 MB after | v4 review |
| Edit ghost on top: colour vs the full depth clear | 0 pixels differ (OpenGL and Vulkan) | v4 review |
| Edit ghost on top: depth outside the ghost kept | 99.98 % (0 % with the full clear) | v4 review |
| Hover rest time and prefetch | 0.04 s, neighbouring frames prefetched | ROUNDS |
| Headless suite | 1565 checks, 0 failed (v4 final) | SUMMARY |

### 3.3 Input routes

- **Gizmo route (default):** one gizmo group with one gizmo. Its hit test runs the shared pick and stores the hover; the gizmo draws nothing, the draw handler draws everything. The v2 review confirmed from the application source that the hit test is called for this kind of 3D gizmo and that no second undo step is pushed. Any exception switches the route off and leaves the tool route.
- **Tool route (fall-back):** the Motion Path tool with the same gesture code and a Select Box fall-back keymap.
- **Pick rules:** keys beat handles beat frame dots only when really closer. Ties go to the frame nearest the playhead. Over a bone, a frame dot takes the click only on the drawn dot itself. A key beats the frame dots under it (the "first key" fix of v3).

### 3.4 The edit ghost "on top" without a depth clear

v4 put the edit ghost on top by clearing the whole depth buffer of the viewport. The v4 review found that this also removes depth for everything drawn later in the same redraw (depth-tested gizmos, other add-ons' view drawing, the gizmo hit test and orbit code that read the depth of the last redraw). The final code does it in two passes: pass 1 writes the far depth only under the ghost's own silhouette (colour off, depth test always), then the normal pre-pass and colour pass run. Colour is identical and the depth outside the ghost is kept (table above). When the mesh of the wanted frame is not filled yet, the previous ghost frame stays for at most 0.5 s and is dropped when the mouse leaves the path.

### 3.5 Review record, round by round

| Round | Subject | Checks | Review verdict | Record |
|---|---|---|---|---|
| v1 | Pose cache, ghosts, live paths, drag a key | 333 | Ready with patches (10 blocking) | [`../motion-view-v1/review/REVIEW.md`](../motion-view-v1/review/REVIEW.md) |
| v2 | Curve-like path editing | 1143 | Ready with patches (9 blocking, then 3 more after the fade pass) | [report](rounds/v2/REPORT_MOTION_VIEW_V2.md), [review](rounds/v2/review/REVIEW.md), diffs [2](rounds/v2/review/code_patch/motion_view_review2.diff) and [3](rounds/v2/review/followup/code_patch/motion_view_review3.diff) |
| v3 | Calm edit ghost, object onion skins, mode rules, discoverable operators | 1402 | Ready with patches (6 blocking) | diff [4](rounds/v3/review/code_patch/motion_view_review4.diff) |
| v3.1 | Onion skins on the active subject, no stale ghost, Animation popover | 1477 | Ready with patches (3 blocking) | diff [5](rounds/v3_1/review/code_patch/motion_view_review5.diff) |
| v4 | One settings layout, legacy sub-panel, ghost on top, spin trails | 1565 | Not ready as built, ready for the hands-on with the patch set (6 blocking). The code here is the patched state | [review](review/REVIEW.md), diff [6](review/code_patch/motion_view_review6.diff) |

The review texts of v3 and v3.1 are not published; the findings of every round are summarised in [`ROUNDS.md`](ROUNDS.md). The diffs are a record of what each review changed, not patches to apply: the code in `code/` already contains all of them, and a few comment words in them were reworded for publishing (see [`EDITS.md`](EDITS.md)). Check counts for v1 to v3.1 are from `ROUNDS.md`. In the code, review fixes are marked `# REVIEW:` (v1) up to `# REVIEW6:` (v4). The v4 review found six blocking problems (stale onion skins after a key write, one stale update when a dependency moves, two full edit ghosts during a sweep, the ghost held forever, the cost of spin trails, the depth clear) and the six feedback points of the round were met after the patch. The reviewer's scripts and result tables are in [`review/scripts/`](review/scripts/) and [`review/out/`](review/out/).

On the way to the final suite: the builder's suite on the original v4 copy had 1551 checks and 0 failed; on the patched copy six checks failed because they had been written against the replaced implementation (a count of "Clear Pins" entries, the order of the hold calls, a switch for the removed full depth clear). The behaviour they check is still met. The tests were rewritten (the path pin and the onion skin pin entries are counted separately; the drawn frame of the hold is asserted, plus the rule that the hold ends after at most 0.5 s and on leave; the depth check now measures that the ghost's silhouette is its own colour with onion skins in front and that the depth outside the silhouette is unchanged, allowing a 4 px rim and at least 99.99 % of the outside pixels), which gives 1565 checks, 0 failed.

### 3.6 How to run

Tests (headless; they need the three scene files that are not published, except the `cube` runs):

```
export BFORARTISTS="<bforartists>"      # or BFA_EXE=<path to bforartists.exe>
bash tests/run_all.sh                   # about 5 minutes; writes tests/out/ and the offscreen pictures
bash tests/run_test.sh t31_hover_ghost_v4 cube
```

`tests/out/SUMMARY.txt` ends with the totals. Three lines "Traceback" in it come from the test that makes the draw callback fail on purpose (T6, the guard). The launcher is described above and in [`TRY_ME.md`](TRY_ME.md).

### 3.7 What a native version changes

From [`UX_PROPOSAL.md`](UX_PROPOSAL.md), the v2 report and the v4 review:

- Handles become a gizmo group in the 3D View with the overlay engine drawing paths and ghosts; the edit ghost becomes its own overlay pass with its own depth (measure gizmo hit testing over the ghost first).
- Drags go through the transform system: proportional editing, snapping, axis locks.
- Limb timing can be solved in the parent's space, which removes the world-path shift.
- The cache hooks the animation system's change notifications instead of comparing f-curves; key edits invalidate the exact span at the moment of the edit (measure the cost during Graph Editor drags). Dependency signatures come from the dependency graph's relations, not from polling.
- Spin trails need a cap or a level of detail (the prototype caps them at 24 paths).
- Settings live on the overlay, the motion path settings and the armature; the last two are saved in files and need a compatibility check with Blender first. The Legacy sub-panel is one parent id on the existing panels.
- Every module in `code/motion_view/` starts with a "Native mapping" note, and Python-only workarounds are marked `# PROTOTYPE ONLY:`.

### 3.8 What is in this folder

| Path | Content |
|---|---|
| `README.md`, `ROUNDS.md`, `TRY_ME.md`, `UX_PROPOSAL.md` | this text; the round-by-round record; the click-by-click try-out text; the UX proposal |
| `code/` | the add-on `motion_view/` (final reviewed state) and `launch_motion_view_user.py` |
| `tests/`, `scenes/make_scenes.py` | the headless suite with its result tables; the scene builder |
| `pictures/` | 14 pictures (Git LFS) |
| `review/` | the v4 review, its scripts, result tables and the patch diff |
| `rounds/` | the v2 report and review, and the patch diffs of v2, v3 and v3.1 |
| `launch_motion_view.ps1` | the launcher |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out, with counts; the edits made to copied files |
