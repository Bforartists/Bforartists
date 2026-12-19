# Motion View, native prototype (#7176)

Onion skins and motion paths, built into the viewport in C++. This is the last step of the Tier 0
research: it tests whether the idea from the Python prototype (`../motion-view-v4/`) can be fast
and correct when it is part of the program.

It is a research prototype. The code is a record in `native.diff`, not a patch to merge as it is.

## 1. Overview

The Python prototype showed how paths and ghosts should look and how a path should be edited. It
was slow, it flickered on hover, and its ghosts drew over the character. Two parts carried the
technical risk of a native version: a cache that always holds the right poses and meshes without
disturbing the scene, and drawing ghosts that stay behind the real geometry. This prototype builds
those two parts and nothing else. Both work. Path handles, the settings panels and the menus are
not in it: their design is settled in the Python prototype and they are built once, in Tier 1.

| Part | Python prototype (design) | Native prototype (this folder) |
|---|---|---|
| Cache of poses and meshes over time | Rebuilt often, copies data | Built, two review rounds |
| Paths with speed colour, frame dots, key points, spacing ticks | Yes | Built |
| Onion skins | Draw over the character | Built, always behind the character |
| Hover ghost of one frame | Flickers | Built, calm: rest, fade in, hold, fade out |
| Ghosts coloured by speed (opt-in) | No | Built |
| Path handles, gestures, selection of path points | Yes | Not built, Tier 1 |
| Overlay dropdown, panels, menus | Yes | Not built, Tier 1 |
| Settings saved in the file | Yes (add-on properties) | Not built, Tier 1 |

## 2. For animators

**Why.** Ghosts and paths are only useful if they never get in the way: no waiting after an edit,
no flicker, and nothing painted over the pose you are working on.

**What you see in this prototype.**

- **Paths** of the selected bones or objects. Blue is slow, red is fast. Large dots are keys,
  small dots are frames, and a short tick crosses the path at every frame so the spacing reads as
  timing.
- **Onion skins.** Blue before the current frame, orange after, weaker with distance in time. They
  stay behind the character, also in wireframe and X-ray.
- **Hover.** A path point lights up at once. Rest on it and one ghost of that frame fades in; the
  onion skins then show only the section around that frame. Move away and it fades out. A quick
  sweep along the path starts no ghost. With Reduce Motion on, nothing fades.
- **Show all along the path** (opt-in): ghosts along the whole path. The highlight then marks only
  the hovered frame.
- **Ghost colour: Speed or Evenness** (opt-in): each ghost takes the colour of the path at its
  frame. Its rim stays blue or orange.
- **Cache state.** "Motion cache: filling 37/120" or "ready" near the character.

**What was learned by hand.** An animator tried the build once, before the last round. Better
than the Python prototype: speed, the depth drawing (ghosts behind the character), the ghost
colour option. Missed: the overlay panel, the spacing ticks, and clicking and dragging path
points. The ticks were added in the last round; the panel and the path points are Tier 1 work.
Autosave must keep working while the feature is on. The tried build ran as a modal operator,
which blocks autosave (found by reading the code). The last round removed it, and autosave then ran in the test. The last
round has not been tried by hand.

![Hover: one ghost of the hovered frame, onion skins around it](pictures/hover_section.png)

![Ghosts coloured by speed](pictures/heat_speed.png)

![X-ray: ghosts stay behind the character](pictures/xray_behind.png)

## 3. Technical details

### 3.1 The cache (`anim_motion_cache.cc`, `anim_motion_cache_inputs.cc`, `ED_anim_motion_cache.hh`)

- One cache per subject (armature or object). It owns two private dependency graphs that stay
  alive: one for poses only, one for poses and meshes. They are built from the subject's IDs with
  the visibility optimisation off, and are flagged "cache only" (`DEG_depsgraph_cache_only.hh`).
- Nothing the user sees is touched: the scene frame, the user's graph and the user's caches stay
  as they are. Code that would write user data from a private graph checks the flag: cloth,
  point caches, rigid body, fluid, dynamic paint, soft body, particles. The Scene Time node and
  the Build modifier read the time of their own graph.
- Invalidation comes from the recalculation flags of the evaluated IDs, a diff of the keys
  against the evaluated action, and a hash of everything else that feeds the subject's evaluation
  (drivers, constraints and their targets, F-curve modifiers, custom properties, time remapping).
  Selecting, switching mode, hiding, or posing a keyed bone loses no frames. A key edit drops only
  the frames its curve segment covers.
- Readers hold a handle. Frames are immutable shared blocks with a version number, so the drawing
  code can keep a block while the cache moves on. The contract is in `ED_anim_motion_cache.hh`.
- Filling is by frame set, in time slices from an idle timer on the main thread. Meshes have a
  byte budget; frames farthest from the wanted set are dropped first. Subdivision can be capped
  for ghosts.
- All caches are freed before an undo step that reloads the file from memory, on file load and on
  exit.

### 3.2 Drawing (`overlay_motion_view.hh`, `overlay_motion_view.bsl.hh`)

- A new overlay class, called from four small marked places in `overlay_instance.cc`.
  Blender's own motion path overlay is not touched.
- Paths: line, dots and ticks in the colour-only pass. Ticks are expanded perpendicular to the
  path in screen space in the vertex shader, so one batch serves every view.
- Ghosts, drawn far-in-time first, the hover ghost last. Per ghost: clear a private depth
  texture, depth pass, colour pass (one program, two passes). Ghosts are not depth tested against
  each other, so overlapping ghosts do not fight.
- Behind the character: the subject's real meshes are drawn into a private depth mask first. A
  ghost fragment is dropped where the mask is set (3 by 3 pixels, the mask has no anti-aliasing),
  and where it is farther than the scene depth, compared as view distance with a tolerance of
  0.2 % plus 1 mm. In X-ray and wireframe there is no scene depth, the mask still applies.
- Shading needs no normals: a flat normal from screen derivatives, a facing term and a rim.
- One GPU batch per subject, mesh and frame, rebuilt only when the block version changes; one
  index buffer per topology.

### 3.3 Runtime (`anim_motion_view.cc`, `ED_anim_motion_view.hh`)

- Chooses subjects from the selection, plans paths and ghost frames, runs the hover state machine
  (rest 0.08 s, fade in 0.15 s, fade out 0.25 s, at most one hover ghost plus one fading out), and
  hands the overlay an immutable snapshot under a mutex.
- It holds a window event handler and a timer, not a modal operator, so autosave keeps running
  and no event is consumed. Idle costs no redraws.
- Settings are static in memory in this prototype: no DNA, no RNA. For Tier 1 the plan is to save
  them as system properties on an ID, which keeps files loadable in Blender.

### 3.4 What the reviews found

Each step was built, then checked by an independent review that wrote its own probes and fixed
what it could prove. The review fixes are marked `REVIEW7` to `REVIEW10` in the code.

| Step | Verdict | Proven and fixed |
|---|---|---|
| 1 Cache | Ready with patch | 8: stale frames after edits to curves with a Cycles modifier, F-curve modifier settings, textures, drivers, time remapping; soft body and particles wrote the user's caches; Scene Time and Build read the user's playhead |
| 2A Cache hardening | Not ready as built, ready with patch | 7: cache blind after a kept rebuild, Action constraint edits, empty curves, Armature constraint targets, partly keyed property arrays, reused deform weights, budget blocking wanted frames |
| 2B Drawing | Not ready as built, ready with patch | 10: the modal operator consumed every event, a use-after-free in the ghost batches, ghosts through objects in front, ghost colour on the character's soft edge, ghosts over the character in X-ray and wireframe, a pop when the hover reverses, drawing in windows of another scene, the head or tip rule, two small code faults |
| 2B round 2: spacing ticks, no modal operator | Ready with patch | 1: with the new event handler the mouse wheel no longer reached buttons (Ctrl+wheel on a number field) |

In steps 1 to 2B the cache test matrix ran again each time: 83 kinds of edit, each compared against a
separate evaluation of the scene, 0 stale frames. One more probe, converting keys to samples,
leaves one frame different; Blender's own evaluation shows the same difference, so it is not
counted as stale.

### 3.5 Numbers

Lite build, on a machine that was doing other work: orders of magnitude only.

Cache, headless:

| 250-frame bone path | 222-bone rig | 706-bone rig |
|---|---|---|
| Cache, cold | 115 ms | 170 ms |
| Blender's motion paths, calculate | 135 ms | 167 ms |
| Cache after one key edit | 6.3 ms | 15 ms |
| Blender's motion paths, update | 131 ms | 170 ms |

Ghost drawing per redraw, OpenGL / Vulkan, ms:

| Ghosts | 1.3k triangles | 990k triangles |
|---|---|---|
| 5 | 0.88 / 0.43 | 5.1 / 3.9 |
| 10 | 0.71 / 0.43 | 7.6 / 6.5 |
| 20 | 0.80 / 0.63 | 8.9 / 7.1 |

- The cost follows the vertex count (two passes per ghost), not the window size.
- Idle: 0 redraws; 180 timer ticks in 3 s cost 8 to 10 ms in total, about 0.05 ms per tick.
- Spacing ticks on 20 paths (960 points): no measurable cost.
- Autosave with the feature on, during hover and during a cache fill: the file appears at the
  set interval (1 minute in the test).
- Ten ghosts of the 990k-triangle character fill in 1.3 to 1.5 s; the slowest tick takes 80 to
  86 ms. A light character fills in 0.2 s.
- GPU memory for the heavy character: 68 MB at 10 ghosts, 125 MB at 20, per 3D view.
- Path points equal the scene's own evaluation within 0.008 mm. No ghost pixel on the character in
  11 views with anti-aliasing off; 0 to 3 edge pixels with it on, up to 15 on thin features.

### 3.6 Known limits

- Grid lines draw over ghosts, because ghosts do not write scene depth.
- In X-ray and wireframe other objects do not hide ghosts; the character does.
- When the hovered frame changes, up to about 15 onion ghosts show for a moment.
- Heavy characters stutter while ghosts fill unless subdivision is capped.
- Undo in Pose Mode frees the cache; it refills.
- Each 3D view keeps its own GPU batches. Caches of earlier subjects stay alive after stop.
- Hover reads the mouse only in the window where the feature was started. Closing that window,
  opening a file, Revert and New File stop the feature.
- The path line shader does not handle a segment with one end behind the camera (read in the
  review, not seen); the tick shader does.
- With Lock Interface during a render nothing ticks (read in the review, not run).
- Not tested: a real drag edit, Auto Key, sculpt or paint undo, linked or overridden characters,
  4K windows, quad view, stereo, a render running at the same time as a fill. The window tests
  used simulated events, not real input. The last round did not run on an asserts-on build.

### 3.7 For Tier 1

Carried to #7197, with `../motion-view-v4/` as the design reference:

1. Path handles as native gizmos: drag, time slip, tangent handles, insert key; box select and
   multi-select of path points.
2. Overlay dropdown next to the Overlays button, panels and menu entries; a shorter popover.
3. Settings saved in the file as system properties (no DNA change).
4. Keep the event handler, not a modal operator, so autosave works while the feature is on; hover
   in every window.
5. Heat map per body part; a cache bar in the timeline.
6. Timing edits solved in parent space (an FK limb shifts 2 to 5 mm in the Python prototype).
7. Grid over ghosts; ghosts hidden by other objects in X-ray.

## Files

- `native.diff`: all C++ changes against `master` at `4ade3777af8` (30 files, 8163 added lines). Every hunk
  in an upstream file carries a `BFA - ...` comment that says why it is there. The test operator
  `anim.bfa_motion_cache_test` and the parts marked `PROTOTYPE ONLY` are for the research only.
- `pictures/`: screenshots of a generic test figure.
- Not included: the test scripts, the test scenes and the launcher. They are tied to one machine.
