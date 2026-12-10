# Motion View v1: ghosts and editable motion paths from a pose cache (tracker task #7176)

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details). This folder belongs to spike #7176 (onion skin ghosts); the spike's own findings are in [`../FINDINGS.md`](../FINDINGS.md) and [`../native/NATIVE_FINDINGS.md`](../native/NATIVE_FINDINGS.md). Every number below comes from `REPORT_MOTION_VIEW_V1.md` (the builder), `TRY_ME.md` or `review/REVIEW.md` (the independent review). Where the review corrected the builder, the review is used.

## 1. Overview

Motion View is a **research prototype written in Python** (bpy, gpu, numpy): a sidebar tab "Motion" and a "Motion Path" tool for the 3D View. One automatic pose cache feeds two drawings: onion-skin ghosts (the character's shape at other frames) and live motion paths (heads and tips of bones, objects, the camera). A hidden scene fills the cache in the background, so the playhead never moves and an unkeyed pose survives. Paths colour by speed or evenness, update by themselves when a key changes, fall back to Blender's own motion paths (read their settings, bake into them) and leave nothing in the file when switched off. The key points of a path are handles: dragging one edits the pose at that key. The builder's automated checks passed (about 330, 0 failed); the independent review found ten faults marked MUST, patched in the code published here (the patched state is `code/`), and the patched suite passes. **No hands-on result is recorded yet**: the modal drag, the sidebar, the tool icon and Take over have no on-screen test result. The pose cache is meant to become native (C++) later; this prototype is for a hands-on try to answer whether the interaction is right.

## 2. For artists

### Why

The idea tested here: ghosts and paths are always there and follow every edit by themselves (there is no "Update Paths" button), and the path is something you can grab and edit. A hands-on try has to say whether that is the right interaction.

### What it does

| You do | What happens | Status |
|---|---|---|
| 🎞️ Scrub or play | Ghosts and paths follow; filling pauses during play | data tested, never seen on screen |
| 🔌 Turn Motion View off | No handler, no timer, no drawing | tested (0 calls in 600 frame changes) |
| ✏️ Edit any key (Graph Editor, Dope Sheet, anywhere) | Only the frames between the neighbouring keys of that bone refill; path and ghosts follow | tested, exact |
| 🟦 Drag a key square on a path | The pose at that key follows the mouse | maths tested to 0.0001 mm; the mouse drag itself never run |
| ⚪ Drag a plain dot | A breakdown key is inserted | tested (now behind a drag threshold, see the review) |
| ↔️ Shift-drag a key | The key slides in time | tested (core), not with the mouse |
| ⎋ Esc / Ctrl+Z | Back to exactly the same keys (values and handles) | tested |
| 🧱 Bake | Blender's own motion paths, identical to ours (0.0 m difference) | tested |

Ghosts: blue before the current frame, orange after, fading with distance in time. Styles: Solid (shaded), Wire, Bone lines (cheapest). Modes: on keys only, every N frames, pinned frames; "selected part only" draws just the mesh weighted to the selected bones.

Paths: dots are frames, big squares are keys, white is now, little ticks across the path show the timing. Colour by Speed (slow blue, fast red) or Evenness (smooth green, a pop turns red). A bone shows its head, its tip or both.

### How to try it

1. You need a Bforartists build (this prototype was run on Bforartists 5.3.0, Blender 5.4.0 Alpha core, Windows, Release).
2. The add-on is the folder `code/motion_view/` (it has `bl_info` and `register()`). The intended way to start it is the launcher, which loads it into a separate Bforartists window with its own settings folder and a copy of the scene:
   ```
   $env:BFORARTISTS = "<bforartists>"          # the build folder that holds bin\bforartists.exe
   .\launch_motion_view.ps1 -Scene walk        # plain biped: walk cycle, bouncing ball, moving camera (48 frames)
   .\launch_motion_view.ps1 -Scene tentacle    # 12 connected bones
   .\launch_motion_view.ps1 -Scene rigify      # Rigify biped, arms and feet swing
   ```
   The launcher in this folder was edited for publishing (the build folder is now a parameter, see `EDITS.md`) and has not been run since. Its Python part, `code/launch_motion_view_user.py`, is covered by the headless test T7. Installing the folder by hand through Preferences was not tested.
3. The three scenes are Blender files and are **not** in this folder. `scenes/make_scenes.py` builds them from source files that are not published either (a plain biped, a Rigify biped, a tentacle). To try it you need your own animated armature: `-Blend <path to your file>.blend` opens a copy. The review advises not to use production files yet (heavy meshes, add-ons with frame handlers and topology-changing modifiers were untested on screen).
4. In the window: sidebar tab **Motion**, tool **Motion Path** (Pose Mode). Pins and ghosts are set up for you: ghosts on keys, paths on both hands' tips and the hips, coloured by speed.
5. Click-by-click text: `TRY_ME.md` (written before the review; see "Corrections to TRY_ME.md" below).

### Pictures

Drawn offscreen by the add-on's own drawing code (no window), on generic test figures, before the review patch (the patch changes the depth bias and the tick length in ortho views).

| | |
|---|---|
| ![Ghosts and speed-coloured paths on the biped](pictures/biped_ghosts_and_paths_speed.png) | ![Wire ghosts](pictures/biped_ghosts_wire.png) |
| Solid ghosts (blue before, orange after) and the paths of both hands' tips and the hips, coloured by speed | Wire ghosts: the same frames, cheaper and the inner shape stays readable |

Plots made from the cache data (matplotlib), measured on the biped:

| | |
|---|---|
| ![Paths coloured by speed](pictures/plot_paths_speed.png) | ![Evenness: a pop turns red](pictures/plot_path_evenness_pop.png) |
| Speed: the hand tip is slow at the ends of the swing and fast mid-swing; the ball is fast near the floor and slow at the top | Evenness: a key pushed 18 cm turns the pop red (right: second difference, clean vs with pop) |

![Drag before and after](pictures/plot_drag_before_after.png)

The path before and after dragging a key; the dragged path passes through the mouse target at that key.

Two pictures of the review: the ghost depth bias (ghosts cut by a floor) before and after the patch.

| | |
|---|---|
| ![Before: ghosts cut by the floor](review/pictures/r3_floor_addon.png) | ![After](review/pictures/r3p_floor.png) |
| Before: the floor swallows most ghost pixels (34% survive) | After the patch: 99.7% survive |

More: [bone-line ghosts](pictures/biped_ghosts_bones.png), [solid ghosts](pictures/biped_ghosts_solid.png), [selected part only](pictures/biped_ghosts_selected_part.png), [paths coloured by evenness](pictures/biped_paths_jitter.png), [Rigify biped](pictures/rigify_ghosts_and_paths_speed.png), [tentacle](pictures/tentacle_ghosts_and_paths_speed.png), [ghosts in front of walls](review/pictures/r3_ghosts_depth_walls.png), [heavy ghosts](review/pictures/r3_heavy_ghosts.png).

### What worked

- ✅ The pose cache equals direct evaluation to 0.0 on bones and meshes on all test scenes, and a refill after a key edit is exact.
- ✅ Paths equal Blender's own motion paths (heads and tails) to 1e-6 m on the hard cases, including Rigify and a camera.
- ✅ Dragging a key gives the right pose (0.0001 mm on the biped, 0.0 mm on Rigify), writes only that bone's channels, cancels exactly and undoes in one step.
- ✅ Off means off: no handler, no timer, no drawing.
- ✅ A file saved with the add-on on and opened without it has no leftovers; baked paths are still there.
- ✅ Drawing is cheap: 12 ghosts redraw in 0.04 ms of CPU (0.16 ms with GPU sync) on the biped.

### What did not work, or is not known

- ❌ As built, a scrub, a key and one Ctrl+Z broke Motion View for the rest of the session; a click on a path dot inserted keys; dragging a Rigify FK control wrote locked channels. All patched (see the review below).
- ⚠️ No on-screen test result yet: the drag with real mouse events, the sidebar, the tool icon, the cursor, flicker, UI scale, playback feel.
- ⚠️ Heavy characters: usable up to about 50k vertices; a 200k vertex mesh hitches on every edit and drag.
- ⚠️ Take over (hiding Blender's own motion paths) reaches only 3D views in open windows. The review says: keep it off for the hands-on and hide it until it is tried in a real window.
- ⚠️ A pendulum path overlaps itself; a click picks the point nearest in time to the playhead.
- ⚠️ Dragging an unkeyed bone creates hold keys on the channels it needs. Keys are written with Auto Key off on purpose, because you edit a key by hand.

### Questions for the hands-on (from the review)

1. After editing keys in the Graph Editor or Dope Sheet, or after Ctrl+Z, do paths and ghosts follow within a moment? Did anything look stale?
2. Ghosts on keys, 3 and 3, solid: helpful or cluttered? Which count and which style?
3. Dragging a key square: does the pose do what you expected? Are the refusal messages clear? Aim or 2-bone aim as the default?
4. Breakdown by dragging a dot, and Shift-drag retime: useful or accidental, and discoverable?
5. Any lag, flicker or pose change you did not ask for while scrubbing, playing, transforming or undoing?

## 3. Technical details

### Files

| Path | Content |
|---|---|
| `REPORT_MOTION_VIEW_V1.md` | the builder's report (three levels) |
| `TRY_ME.md` | text for the person trying it by hand |
| `launch_motion_view.ps1` | starts one separate window (parameter `-Bforartists <folder>` or `$env:BFORARTISTS`) |
| `code/motion_view/` | the add-on: `mv_cache.py` (pose cache, invalidation), `mv_draw.py` (ghosts, paths), `mv_paths.py` (paths, Blender fall-back, bake), `mv_manip.py` (dragging), `mv_ops.py` (operators, tools), `mv_runtime.py` (handlers, timer, undo), `__init__.py` (settings, panels); 3531 lines. This is the patched state, after the review |
| `code/launch_motion_view_user.py` | loaded by the launcher: registers the add-on and prepares the window |
| `tests/` | `run_all.sh`, `run_test.sh`, `common.py`, `gfx.py`, tests `t1` to `t10`, `plot_paths.py`; `out/` holds the small result tables (JSON) and `SUMMARY.txt` |
| `scenes/make_scenes.py` | builds the three try-out scenes (the scene files are not included) |
| `review/REVIEW.md` | the independent review |
| `review/scripts/` | the reviewer's scripts (`r1` to `r6`, `rcommon.py`, `scene_dep.py`) |
| `review/code_patch/` | `motion_view_review.diff` (305 changed lines, every hunk marked `# REVIEW:`), the per-file diffs `r6_*.diff`, and `tests_SUMMARY_patched_run.txt` |
| `review/out/` | the reviewer's small result tables (JSON) |
| `pictures/`, `review/pictures/` | 15 pictures (Git LFS) |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out, and what was changed in the copied files |

The diff was made against the builder's original code; that original is not published, `code/` is the state after the patch.

### How the cache works (`mv_cache.py`)

- Per frame it stores the world matrices of all bones (float32 [B,4,4]; heads and tips derive from them), the object world matrices (selection, camera) and, for ghost frames, the evaluated world vertices ([V,3]). The window is the scene or preview range, or the playhead plus or minus N, widened to the path ranges.
- **Filling.** A hidden scene links the same objects. `scene.frame_set` runs once per burst to build its graph; after that `frame_current = f; Depsgraph.update()` evaluates each frame. Found by testing: `view_layer.update()` makes the hidden graph the active one and flushes its animation into the real objects, which wipes an unkeyed pose edit. The chosen method keeps unkeyed edits, moves no playhead and fires one frame_change handler per burst (the playhead method fires 2 per frame: 100 calls for 48 frames). The "move the playhead" method is kept as a setting; it is exact too but wipes unkeyed edits (the review says to drop it from the UI).
- Fill slices: 25 ms budget, nearest frames first; timer 20 ms while work is pending, 250 ms idle. No filling while playing.
- **Invalidation.** A snapshot of every f-curve (value and handles) per tracked object plus unanimated channel values. A diff gives the changed key rows; the span runs from the previous key before the first change to the next key after the last (handles of auto keys move neighbours: tested against truth). Dirty bones are the keyed bone, its children, constraint targets and poles, IK chain parents and driver sources. `depsgraph_update_post` flags a scan; the scan runs after 120 ms of quiet (this stands in for "not during a modal transform"). Undo and redo set the same flag.
- **Review additions to invalidation:** interpolation and easing are part of the snapshot; extrapolation and f-curve modifiers dirty the whole channel; an NLA signature dirties the whole object; a dependency fall-back watches parents, constraint and driver targets and other armatures. Result in the review's dependency scene: 0 stale in 22 edits.
- Memory budget: mesh frames are evicted farthest from the playhead first, never the wanted ones; `trim_wanted` caps the ghost frames to what the budget holds (found: without the cap, fill and evict loop forever).

| Rig | bones | verts | fill ms per frame (bones only / with meshes) | KB per frame (bones / meshes) | vs direct evaluation |
|---|---|---|---|---|---|
| biped | 25 | 666 | 0.07 / 0.16 | 1.6 / 7.8 | 0.0 |
| tentacle | 12 | 878 | 0.08 / 0.20 | 0.8 / 10.3 | 0.0 |
| Rigify light | 222 | 666 | 0.50 / 0.60 | 13.9 / 7.8 | 0.0 |
| Rigify heavy (no animation) | 410 | 8310 | 0.42 / 1.08 | 25.6 / 123 | 0.0 |
| Auto-Rig Pro heavy (no animation) | 338 | 8310 | 0.34 / 0.89 | 21.1 / 119 | 0.0 |
| CloudRig heavy (no animation) | 452 | 8310 | 0.58 / 1.09 | 28.2 / 126 | 0.0 |

The heavy rigs have no animation in their files and no CPU-subdivided or very heavy mesh was tried: these timings are a floor. After one key edit: biped 19 frames dirty, 11 truly changed, refill 3.3 ms; Rigify 25 dependent bones (exactly the bones that moved), refill 18 ms. Dirty never missed a frame or bone that really changed.

### Drawing (`mv_draw.py`)

- One GPU batch per (mesh, frame, style, part), keyed by the cache entry version: a redraw without change rebuilds nothing; one refilled frame rebuilds exactly one batch.
- Solid: a custom shader (position plus baked shade, tint uniform, depth bias), a depth-only pass then a colour pass per ghost, farthest in time first; it falls back to the flat builtin shader if the custom one fails. Wire and bone lines use the flat builtin shader.
- Tested by drawing with the add-on's code into an offscreen buffer in background mode (1280x720). The draw callbacks were not run through `draw_handler_add` in a real region.

| Ghosts | verts | draw data | build once | redraw CPU / incl. GPU sync |
|---|---|---|---|---|
| 2 | 1.3k | 52 KB | 0.7 ms | 0.01 / 0.11 ms |
| 6 | 4.0k | 156 KB | 1.1 ms | 0.02 / 0.12 ms |
| 12 | 8.0k | 312 KB | 1.8 ms | 0.04 / 0.16 ms |

(Biped; Rigify the same; tentacle with 12 ghosts: 10.5k verts, 0.17 ms.) Light meshes only. Paths: 6 paths with 288 points redraw in 0.3 ms; rebuilding all 6 takes 3 ms. "Selected part" uses the weights of the selected bones and their children (a Rigify DEF- name fallback; the biped arm is 19% of the vertices) and falls back to the whole mesh if the evaluated mesh was subdivided. The point-on-skin path was not built.

### Paths, editing and fall-back

- **Equal to Blender's own paths.** Heads and tips of hands, hips, torso, ball and camera: max distance 0.0 m over every frame (biped and Rigify); the review confirms this to 1e-6 m on the hard cases. Found: baking over an existing path keeps its old heads/tails flag, so Bake clears first.

| Blender | Motion View |
|---|---|
| `animation_visualization.motion_path.type` | range mode (around frame / in range) |
| `frame_before`, `frame_after`, `frame_start`, `frame_end`, `frame_step` | the same, read live; own copies when "Use Blender's range" is off |
| `bake_location` HEADS / TAILS | head / tip |
| `show_frame_numbers`, `show_keyframe_highlight` | numbers, key points (written back by "Ours to Blender") |
| `pose_bone.motion_path`, `object.motion_path` (existing) | listed; shown by Blender unless Take over |
| `pose.paths_calculate`, `object.paths_calculate` | Bake (same range, heads/tails, per-object settings) |
| overlay `show_motion_paths` | Take over hides it; released on off, save and unregister |

- **Dragging (`mv_manip.py`).** The target is the mouse ray with the plane through the point, facing the view. Local values come from `Bone.convert_local_to_pose(invert=True)` with the cached parent pose (animated parents, connect and inherit flags are handled). Modes: LOC translates the world matrix; AIM is the minimal rotation about the head that takes head-to-tip onto head-to-target (a fixed-length bone cannot reach the point itself: residual 19 to 42 mm in the tests, as designed); TWO is an analytic two-bone aim that keeps the bend side and stretches toward unreachable targets. Only the channels of that bone are written; breakdown keys have type BREAKDOWN; retime slides all channels of the key and keeps values. The head of a connected bone cannot move by itself (reported).
- **Puppet tool and path edits.** Both write ordinary keys, so they compose. To keep a planted foot while dragging a path point, the drag would call the puppet solver with the dragged point as one more pin. Not built; there is no dependency between the two.
- **Sync, bake, file.** Settings are read from Blender's motion-path settings and written back ("Ours to Blender"); the sync has no loop. Bake writes our paths into Blender's with its own operator. A file saved with the hidden scene alive and reopened without the add-on has no errors, no hidden scene and no property of ours. Window-manager properties are not written to .blend files. Unregister leaves no handler, timer or draw handle.

### Tests (builder)

| Test | What | Checks (biped / Rigify / tentacle) | Failed |
|---|---|---|---|
| T1 | pose cache equals direct evaluation | 15 / 15 / 15 | 0 |
| T2 | invalidation: spans, dirty bones, refill (value, insert, delete, static edit) | 29 / 29 / 27 | 0 |
| T3 | paths equal Blender's, bake, settings sync, file round trip | 37 / 35 / - | 0 |
| T4 | path dragging (LOC, AIM, TWO, breakdown, retime, cancel, undo) | 44 / 39 / - | 0 |
| T5 | zero cost when off | 9 / 9 / - | 0 |
| T6 | drawing offscreen (GPU backend, batches built once, redraw without change) | 12 / 12 / 11 | 0 |
| T7 | launch flow (stand-in for the window) | 6 / 6 / 6 | 0 |
| T8 | hit test and mouse mapping (stand-in region and event) | 6 / 6 / - | 0 |
| T9 | data for the pictures | - | - |
| T10 | fill speed on other rigs (table above) | - | - |

`REPORT_MOTION_VIEW_V1.md` says "about 330 checks, 0 failures" for the builder's run on the original code (with T6). The files in `tests/out/` are mixed: `SUMMARY.txt` and the T1 to T5, T7, T8 and T10 tables come from a second run of `run_all.sh` on the patched code in `code/` (333 checks for T1 to T5, T7 and T8, 0 failed; T6 crashed in that run, see the review's environment note), while the `t6_*.json` tables and the T6 counts above are from the builder's run on the original code. The T10 timings in `tests/out/t10_*.json` differ from the rig table above, which is taken from the builder's report (for example Rigify heavy, bones only: 1.30 ms there, 0.42 ms in the report); the machine was shared, so read all timings as indicative. Selected results: cancel exact (values and handles) for bone, 2-bone, retime and object drags; undo, redo, undo exact; per mouse move with a 13-frame span, write plus refill takes 2.4 ms on the biped and 8 to 9 ms on Rigify; the 2-bone aim reaches a reachable target to 0.00007 mm (biped) and 0.0 mm (Rigify).

### The independent review

Verdict: **not ready as shipped; ready with warnings once the patch set is applied.** Headless runs only (`--factory-startup`). Findings, most severe first (all patched unless noted):

1. Memfile undo freed a changed Scene and the cache kept the dead reference: after scrub, key, Ctrl+Z every fill raised `ReferenceError` (900 timer errors in about 3 minutes, cache 0.52 m off). Fixed: after the patch 0 errors and 0.0 against direct evaluation.
2. No drag threshold: a click on a plain dot with 0 to 2 px of jitter inserted 3 keys (on a tip path, 4 rotation curves with 9 hold keys each, next frame moved 6 mm). Fixed with the user's drag threshold; a release without a real move is CANCELLED (no keys, no undo step).
3. Locked, constrained and driven bones were written (520 mm off on a locked bone; IK, Copy Rotation and drivers got keys that did nothing; 2-bone aim on Rigify FK hit MCH/ORG parents). Fixed: `DragSession.refusal()` reports the reason before any write.
4. Object paths with a parent or constraint jumped by metres (1.80 m camera with animated parent, 5.3 m prop on a bone, 3.15 m Child Of). Fixed: parent taken at the key frame (0.0 mm for cameras and plain objects); bone parents and constraints refused, except rotation-only constraints such as Track To.
5. Stale ghosts and paths with no sign: interpolation-only change, a key on the armature's parent empty, a second armature, a Child Of target, a Cycles modifier, a prop parented to a bone (0.2 to 3.0 m wrong). Fixed (see invalidation): 0 stale in 22 edits.
6. Ghosts cut by floors and walls: a fixed clip-space bias meant a ghost needed 0.8 m (at 5 m) in front of a surface to show; over a floor 34% of ghost pixels survived. Fixed with a per-view bias of about 1 cm at the character: 99.7%.
7. A topology-changing modifier made the refill endless (2201 frames filled for a 250-frame window, hidden scene stays, timer forever). Fixed: frames with another vertex count are skipped (256 filled, pending 0).
8. After a file load the panel switch stayed on while nothing ran. Fixed: the runtime switches back on after load.
9. Other add-ons' frame and depsgraph handlers saw the hidden scene and could write into the user's data (a test handler left the ball at the frame-19 value while the user was on frame 25). Fixed: the four handler lists are muted during a hidden fill and restored. The builder's report had called this "not avoided".
10. Bake left Pose Mode. Fixed: mode, active object and selection are restored.
11. Nice: filling continued during a modal transform; fixed (waits for 120 ms of quiet).
12. Nice, not patched: driven or NLA-animated channels re-dirty after every scrub (6 ms here, 24 ms per ghost frame on a 200k mesh); fix later by leaving them out of the static snapshot.
13. Nice, not patched: heavy meshes are not protected (50k vertices: ghost frame 5.2 ms, worst slice 27 ms; 200k: 23.6 ms and 97 ms, first draw of 6 ghosts 205 ms; meshes are linked into the hidden scene even when only bones are needed). The 25 ms budget is checked only after a whole frame.
14. Nice: ortho ticks were too long (10/50/200 px at 2/10/40 m against a 5 px target); patched to 5.0 px. Overlays off is now respected; Local View and clipping are still ignored.
15. Nice, not patched: one view direction is shared by all regions (with two 3D views every path is rebuilt each redraw, about 3 ms per region); Take over reaches only the 3D views of open windows (it hid 1 of 8 views in the factory file); ghosts silently dropped by the memory budget while the panel says "up to date"; registering twice raises `ValueError`; sizes ignore UI scale; within about 15 frames of a key on a dense path the key always wins the click.

Confirmed from the builder's claims: paths equal Blender's; speed and jitter match a hand computation; cancel is exact; location, Euler, quaternion and axis-angle drags are exact; retime keeps values; unkeyed edits survive a fill; playhead, selection, active object and mode are unchanged; playback fills nothing; saving mid-fill writes no hidden scene; settings sync works both ways with no loop; a file reopened without the add-on has no leftovers.

Proof of the patch: with the patch applied, `tests/run_all.sh` passes T1 x3, T2 x3, T3 x2, T4 x2, T5 x2, T7 x3, T8 x2 with 0 failed (`review/code_patch/tests_SUMMARY_patched_run.txt`). T6 could not run on the patched copy: headless GPU offscreen crashed in the graphics driver for the original copy as well, after the system drive had run full (see the environment note in the review). The draw patch was proven by earlier offscreen runs (`review/out/r3p_*`): same pixels, alphas and depth results as before, plus the fixes.

Recommendations of the review: ghosts on keys as default (switch to every N when keys are denser than 3 frames); aim as default and 2-bone aim on Alt; keep breakdown by drag behind the threshold (require Ctrl if accidents continue); write keys with Auto Key off, and say so in the tool header; reduce the key click bonus from 4 px to 2 px; drop the "move the playhead" filling method from the UI; hide Take over until tried in a window; keep Bake; no `-Blend` with production files yet.

### Corrections to TRY_ME.md and the report

`TRY_ME.md` and `REPORT_MOTION_VIEW_V1.md` are the builder's texts from before the patch. Where they differ from the review: object paths with a parent are no longer an "approximation" (parent taken at the key frame; bone parents and constraints refused); "dirty never missed a change" holds only after the invalidation patch; other add-ons' handlers are now muted during a fill; Take over should stay off for a first try.

### Known limits

- Python only; the pose cache copies data (0.1 to 1 ms per light frame here). Meshes with CPU subdivision show the subdivided shape; with GPU subdivision the ghost shows the base mesh.
- Not built: proportional falloff, shape and timing locks beyond plain retime, point-on-skin path, mesh subdivision cap, NLA and driver-input invalidation (partly caught by the review patch), several dragged bones at once, curved retime that keeps the shape.
- Not seen by the cache: drivers' custom-property inputs, modifier settings, interpolation-only changes before the patch (use "Refresh now" for what it cannot see). Edit-mode mesh changes do not invalidate the mesh cache (from reading the code).
- The hidden scene named `_MV_hidden` may show for a moment in the scene list while the cache fills.

### Not tested

- Anything in a real window: the modal drag with real events, the tool keymap against the Bforartists keymap and the default tools, the sidebar, the cursor, Take over on real overlays, timer cadence, playback, flicker, UI scale, quad view, camera view, Local View, several windows.
- Heavy production rigs with animation; autosave content (code reading only).
- Headless stand-ins were used for the GPU buffer, region and event, spaces and timer ticks.

### What a native version changes

- The cache lives with a private depsgraph kept per character (see the native part of the spike, [`../native/NATIVE_FINDINGS.md`](../native/NATIVE_FINDINGS.md)), not a Python scene.
- Drawing moves into the overlay engine from mesh copies per ghost frame (shading or outline, depth offset, no custom shader), paths become overlay primitives with real line widths; the settings go in the Overlays popover.
- Invalidation hooks the animation system's change notifications instead of diffing f-curves, and can dirty exactly by dependency graph, drivers included.
- Dragging goes through the transform system (standard move and rotate keys, proportional editing, undo steps, Auto Key as a user choice).
- Costs should stay of the same order: evaluation dominates (0.1 to 1 ms per light frame here, heavy meshes follow the spike's 3 to 20 ms); memory about 1 MB per 100 light frames, about 12 MB per 100 frames on an 8k vertex character.
