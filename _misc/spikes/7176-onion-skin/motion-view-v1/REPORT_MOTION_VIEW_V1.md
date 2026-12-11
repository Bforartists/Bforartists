# Motion View prototype v1: report

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), Release, Windows, headless runs only. Folder: `<work>/motion-view-v1/`.

## Level 1: overview

`motion_view` is a plain-Python add-on (bpy, gpu, numpy) with a **Motion** sidebar tab and a **Motion Path** tool. One automatic pose cache feeds two drawings: onion-skin ghosts and live motion paths. The cache is filled in the background by a hidden scene, so the playhead never moves and your unkeyed pose survives. Paths show heads and tips, colour by speed or evenness, update by themselves, fall back to Blender's own motion paths (read its settings, take over its drawing, bake into it) and leave nothing in the file when off. Key points of a path are handles: dragging one edits the pose at that key. Everything that can run headless passed (about 330 checks, 0 failures). **Never run in a real window**: the modal drag, the sidebar, the tool icon and Take over are untested on screen. The hands-on session answers whether the interaction is right.

## Level 2: artist level

| You do | What happens | Status |
|---|---|---|
| Scrub / play | Ghosts and paths follow; filling pauses during play | data tested, never seen on screen |
| Turn Motion View off | No handler, no timer, no drawing | tested (0 calls in 600 frame changes) |
| Edit any key | Only the frames between the neighbouring keys of that bone refill; path and ghosts follow | tested, exact |
| Drag a key square | Pose at that key follows the mouse | maths tested to 0.0001 mm; modal never run |
| Drag a plain dot | Breakdown key inserted | tested |
| Shift-drag a key | Key slides in time | tested (core), not the mouse |
| Esc / Ctrl+Z | Back to the exact same keys (co and handles) | tested |
| Bake | Blender's own motion paths, identical to ours (0.0 m) | tested |

Ghost styles: Solid (shaded), Wire, Bone lines. Modes: keys only, every N, pinned frames; selected part only. Offscreen pictures drawn by the add-on's own code: `pictures\*_ghosts_*.png`, `*_ghosts_and_paths_speed.png`; matplotlib plots from the cache: `plot_paths_speed.png`, `plot_path_evenness_pop.png`, `plot_drag_before_after.png`.

Speed on the biped: hand tip slow at the swing ends, fast mid-swing; ball fast near the floor, slow at the top (plot). Evenness: a key pushed 18 cm turns the pop red.

Things to know: a pendulum path overlaps itself; dragging an unkeyed bone creates hold keys; keys are written with Auto Key off (said in the UI); Rigify's DEF/MCH bones are cached too (222 bones, 14 KB per frame).

## Level 3: technical

### Part 1: pose cache (`mv_cache.py`)
- Stores world matrices of ALL bones per frame (float32 [B,4,4], heads and tips derive from them), object world matrices (selection, camera), and evaluated world vertices per ghost frame ([V,3]). Window: scene/preview range or playhead +- N, widened to the path ranges.
- **Evaluation method.** Hidden scene linking the same objects (spike 7176 verdict), then: `scene.frame_set` once per burst to build its graph, afterwards `frame_current = f; Depsgraph.update()`. Found by testing: `view_layer.update()` makes the hidden graph the active one and **flushes its animation into the real objects**, wiping an unkeyed pose edit (and leaving the hidden frame's values in the original). The chosen method keeps unkeyed edits (checked, also after a plain update of the user's scene), moves no playhead, fires **1 frame_change handler per burst** (the first frame_set; the compared playhead method fires 2 per frame: 100 calls for 48 frames), and the hidden graph's depsgraph_update_post calls are ignored by our own handler. Other add-ons' frame handlers receive the hidden scene once per burst: not avoided. The playhead method (kept as a setting) is exact too but wipes unkeyed edits.
- Slices: 25 ms budget, nearest frames first, timer 20 ms while pending, 250 ms idle (idle slice 40 us). Not while playing.
- **Invalidation.** Snapshot of every f-curve (co + handles, [n,6]) per tracked object, plus hand-set (unanimated) channel values. Diff gives changed key rows; span = previous key before the first change .. next key after the last (handles of auto keys move neighbours: tested against truth). Dirty bones = the keyed bone + children + constraint targets/pole + IK chain parents + driver sources (closure). Meshes dirty fully on the span. `depsgraph_update_post` flags a scan (Action/Armature/Mesh/tracked ids), scan runs after 120 ms quiet (this stands in for "not during a modal transform", since Window has no modal list). Undo/redo sets the same flag. Unanimated edits seen: yes. Not seen: drivers' custom-property inputs, modifier settings, interpolation-only changes (use Refresh), NLA.
- Budget: mesh frames evicted farthest-from-playhead first, never wanted ones; `trim_wanted` caps the ghost frames to what the budget holds (found: without the cap fill/evict loops forever; fixed and tested).

| Rig | bones | verts | fill ms/frame (bones only / with meshes) | KB per frame (bones / meshes) | vs direct evaluation |
|---|---|---|---|---|---|
| biped | 25 | 666 | 0.07 / 0.16 | 1.6 / 7.8 | 0.0 |
| tentacle | 12 | 878 | 0.08 / 0.20 | 0.8 / 10.3 | 0.0 |
| Rigify light | 222 | 666 | 0.50 / 0.60 | 13.9 / 7.8 | 0.0 |
| Rigify heavy (no animation) | 410 | 8310 | 0.42 / 1.08 | 25.6 / 123 | 0.0 |
| ARP heavy (no animation) | 338 | 8310 | 0.34 / 0.89 | 21.1 / 119 | 0.0 |
| CloudRig heavy (no animation) | 452 | 8310 | 0.58 / 1.09 | 28.2 / 126 | 0.0 |

Heavy rigs have no animation in the library files and no CPU-subdivided or very heavy mesh was tried: those timings are a floor. Rigify's 666-vertex mesh evaluates to 666 (GPU subdivision keeps the base).

Invalidation after one key edit (frames dirty / truly changed / refill): biped value edit 19 / 11 / 3.3 ms; Rigify (25 dependent bones, exactly the bones that truly moved) 25 / 21 / 18 ms; insert and delete likewise. Dirty never missed a frame or bone that really changed (0 stale), every refill equals direct evaluation to 0.0.

### Part 2: ghosts (`mv_draw.py`)
One GPU batch per (mesh, frame, style, part) keyed by the cache entry version: redraw without change rebuilds nothing; one refilled frame rebuilds exactly one batch (tested). Solid: custom shader (position + baked shade, tint uniform, clip-space depth bias 0.0006), depth-only pass then colour pass per ghost, farthest in time first; falls back to the flat builtin if the shader fails. Wire and bone lines use the flat builtin. Drawn with the add-on's code into an offscreen buffer in background mode (1280x720).

| Ghosts | verts | draw data | build once | redraw CPU / incl. GPU sync |
|---|---|---|---|---|
| 2 | 1.3k | 52 KB | 0.7 ms | 0.01 / 0.11 ms |
| 6 | 4.0k | 156 KB | 1.1 ms | 0.02 / 0.12 ms |
| 12 | 8.0k | 312 KB | 1.8 ms | 0.04 / 0.16 ms |

(biped; Rigify the same; tentacle 12 ghosts 10.5k verts, 0.17 ms.) Light meshes only: the spike's heavy-character costs apply on top. Off = zero cost: the handler inventory has only save/load handlers; 600 frame changes gave 0 handler calls; timings equal baseline.
Selected part: weights of the selected bones and their children, with a Rigify DEF- name fallback (biped arm = 19% of vertices); falls back to the whole mesh if the evaluated mesh was subdivided.

### Part 3: paths and fall-back
- Paths from the cache: head, tip or both per bone (pins may fix one), objects, camera; ticks across the path in view space (rebuilt after a 3 degree view change); colour by speed (distance per frame) or evenness (second difference) with auto 95th-percentile scale or fixed; numbers via blf. Per redraw (6 paths, 288 points): 0.3 ms; rebuild of all 6: 3 ms (only paths whose armature changed). (e) point-on-skin path: not built.
- **Equal to Blender's own paths:** heads and tips of hands/hips/torso, ball and camera: max distance **0.0 m** over every frame (biped and Rigify). Found: baking over an existing path keeps its old heads/tails flag, so Bake clears first.

| Blender | Motion View |
|---|---|
| `animation_visualization.motion_path.type` | range mode (around frame / in range) |
| `frame_before`, `frame_after`, `frame_start`, `frame_end`, `frame_step` | same (read live; our own copies when "Use Blender's range" is off) |
| `bake_location` HEADS / TAILS | head / tip |
| `show_frame_numbers`, `show_keyframe_highlight` | numbers, key points (written back by "Ours to Blender") |
| `pose_bone.motion_path`, `object.motion_path` (existing) | listed; shown by Blender unless Take over |
| `pose.paths_calculate`, `object.paths_calculate` | Bake (same range, heads/tails, per-object settings) |
| overlay `show_motion_paths` | Take over hides it, releases on off / save / unregister |

Tested: (i) settings read, around-frame, write-back and read-back; (ii) existing paths found, Take over/release on **stand-in spaces only** (the real overlay flag was never exercised in a window), data never deleted; (iii) bake; (iv) a file saved with the hidden scene alive, reopened with the add-on absent: no errors, no hidden scene, no property of ours, same objects, baked paths present. Window-manager properties are not written to .blend files at all, so no cleanup was needed (the planned stash/restore was removed). Unregister leaves no handler, timer or draw handle.

**Manipulation** (`mv_manip.py`): target = mouse ray with the plane through the point facing the view (round trip 0.001 px). Local values via `Bone.convert_local_to_pose(invert=True)` with the cached parent pose (handles animated parents, connect, inherit flags). LOC: translate the world matrix. AIM: minimal rotation about the head taking head-to-tip onto head-to-target (the tip lies on the ray; a fixed-length bone cannot reach the point itself: residual 19-42 mm in the tests, as designed). TWO: analytic two-bone aim keeping the bend side, effector rigid with the lower bone, clamps and stretches toward unreachable targets. Writes only the channels of that bone (existing fcurves edited, handles shifted; missing channels created holding their old value on the sibling keys); breakdown keys typed BREAKDOWN; retime slides all channels of the key, values kept.

| Test (biped / Rigify) | Result |
|---|---|
| path through target at the key (direct evaluation) | 0.0001 mm / 0.0 mm |
| only that bone's channels changed | yes / yes (location only, or rotation only) |
| 2-bone reaches a reachable target | 0.00007 mm / 0.0 mm; unreachable: fully stretched, within 0.1 mm of chain length |
| breakdown insert (3 channels, type BREAKDOWN) | 0.0 mm |
| cancel exact (co + handles, cache back to pre-drag) | exact / exact (also bone, 2-bone, retime, objects, created curves removed) |
| undo, redo, undo (memfile) | exact |
| latency per mouse move, 13-frame span, write + refill | 2.4 ms / 8-9 ms (write 0.2 ms) |
| head of a connected bone | reported not movable |

Hit test and mouse mapping tested with stand-in region and event; key points win over plain dots only within 4 px of advantage; ties go to the frame nearest the playhead. The modal operator, tool keymap, status text and cursor were **never run**.

**Puppet and path edits (one paragraph):** both write ordinary keys, so they compose: a pinned contact (foot planted) is a constraint the path edit must respect. Practical rule: the puppet solves a whole pose at one frame and keys it; Motion View edits one key's bones and the cache refills the span. To keep a plant while dragging a path point, the path drag would call the puppet solver with the dragged point as one more pin instead of rotating or translating a single bone. Not built; no dependency exists.

### What was not built
Proportional falloff (described only: weight neighbouring keys by frame distance or screen radius), shape/timing locks beyond plain retime, point-on-skin path, mesh subdivision cap, NLA/driver-input invalidation, several dragged bones at once, curved retime that preserves shape.

### Never run in a window
Modal drag, tool keymap and icon, sidebar layout, draw callbacks inside a real 3D View region (drawn offscreen instead, so the draw code ran, but not through `draw_handler_add`), Take over on real overlays, active_panel_category (read-only headless), frame-number text (blf), launcher start (dry run only), play-back behaviour, flicker. Headless stand-ins: offscreen GPU buffer, fake region/event, fake spaces, manual timer ticks, plain `ed.undo` (an undo push must be requested in -b).

### What a native C++ version changes
- Cache lives with a private depsgraph kept per character (spike 7176 part 2: 0 handlers, 0 redraws, 0 relation rebuilds in the user's scene, no hidden scene in the scene list), not a Python scene; Python still copies data (here 0.1-1 ms per frame, fine), native avoids it.
- Drawing moves into the overlay engine from mesh copies per ghost frame (shading/outline, depth offset, no custom shader), paths as overlay primitives with real line widths; settings go in the Overlays popover (Ghosts, Paths, count, style, colour by).
- Invalidation hooks the animation system's change notifications instead of diffing f-curves, and can dirty exactly by dependency graph, drivers included.
- Dragging goes through the transform system: standard move/rotate keys, proportional editing, undo steps, Auto Key respect as a user choice.
- Expect fill costs of the same order (evaluation dominates: 0.1-1 ms per light frame here; heavy meshes follow the spike's 3-20 ms), drawing cost the same, and memory the same per frame (shapes are the cost: ~1 MB per 100 light frames, ~12 MB per 100 frames on an 8k-vertex character).

### Files
`code\motion_view\` (add-on: `mv_cache.py`, `mv_paths.py`, `mv_draw.py`, `mv_manip.py`, `mv_runtime.py`, `mv_ops.py`, `__init__.py`), `code\launch_motion_view_user.py`, `launch_motion_view.ps1`, `scenes\` (+ `make_scenes.py`), `tests\` (`run_all.sh`, `t1`-`t10`, `out\` raw logs and json, `out\SUMMARY.txt`), `pictures\`, `TRY_ME.md`.
