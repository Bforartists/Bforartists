# Spike 7176: onion skin ghosts on OpenGL and Vulkan

> Part 2, the C++ prototype of the chosen method and its review, is in
> [native/NATIVE_FINDINGS.md](native/NATIVE_FINDINGS.md). It corrects one statement below: Blender
> does keep two private evaluations alive already (sequencer scene strips, compositor preview).

Run on 6 December 2026 in a Bforartists build of 4 December (5.4.0 Alpha), on one machine with one
graphics card (RTX 4090, Windows 11). The prototype is Python. It was run once and then rerun and
probed by an independent review, which also repeated it on four real characters. This file holds
the reviewed answer. The review is in `review\REVIEW.md`.

A ghost is the character's shape at another frame, drawn in the 3D View. It is never an object.

## The answer in six lines

1. Drawing ghosts works and looks the same on OpenGL and Vulkan.
2. Drawing is cheap: five ghosts add 0.1 to 1.7 ms per redraw.
3. Filling is the cost. A ghost costs what one frame of the character costs: 1 to 20 ms on the
   real characters tried, 50 ms on a 500k vertex mesh.
4. A hidden scene fills ghosts exactly and leaves nothing behind, but it disturbs the session each
   time. It is good enough for an add-on trial, not for the product.
5. The product needs a native private evaluation that is built once per character and kept alive.
   Nothing in Blender does that yet. Motion paths build theirs and free it every time.
6. Ghosts need shading or an outline. A flat tint loses the inner shape.

## Drawing

- Both backends draw the ghosts from a script, also in background mode after `gpu.init()`.
- Images of the two backends differ in 6 to 39 of 1,024,000 pixels. The differing pixels are where
  translucent ghosts overlap at the same depth. In a real viewport the two backends differ as much
  with ghosts as without.
- Method used: per ghost, a depth pass, then a colour pass with alpha, farthest in time first.
  Earlier frames blue, later frames orange, fading with distance in time.
- Cost of five ghosts per redraw: 0.05 ms at 25k vertices, 0.35 ms at 97k, 1.65 ms at 497k, the
  same on both backends. On the heaviest real character about 0.1 ms.
- Building the GPU data for one ghost: 0.3, 1.0 and 5.6 ms at the three sizes. From Python a used
  buffer cannot be refilled, a new one is made each time.

**What the pictures show**

- Limbs read as onion skin, and before and after are easy to tell apart.
- A flat fill loses all inner shape: an arm in front of the same ghost's body disappears.
- Parts that barely move, such as head and spine, flicker where ghosts lie on top of each other.
- X-ray style paints over the current pose. It should not be the default.
- Orange for "after" competes with the selection colour.

**Line width**

- "Plain line width is ignored on Vulkan" did not show on this card. The rule is wider: Vulkan
  honours it only when the card reports wide line support, OpenGL clamps at the driver's maximum
  (10 px here), Metal never applies it.
- Safe rule for a script: any line wider than 1 px uses a polyline shader. A native overlay has its
  own line shaders, so this only concerns add-on code.

## Filling

### On a stand-in character

A generated Rigify rig (706 bones) with a tube mesh at three sizes. Times in ms per ghost.

| Method | 25k | 97k | 497k | Side effects |
|---|---|---|---|---|
| Move the real playhead and back | 2.3 | 12.0 | 47.6 | Wipes an unkeyed pose edit. Fires handlers. Evaluates the whole scene. |
| Hidden scene, same objects | 5.5 | 15.9 | 54.2 | See below |
| Hidden scene, armature only | 3.4 | 3.9 | 3.3 | See below |
| Hidden scene, subdivision off | 6.1 | 8.3 | 12.2 | See below |
| Skinning done in the script | 5.9 | 7.1 | 27.4 | Up to 1.6 mm off. Not worth it. |
| Bone lines only | 0.75 | 0.86 | 0.76 | See below |

A large part of these times is Python copying vertex data (33 of the 54 ms at 497k). Native code
does not pay that.

### On real characters

Five ghosts, a test motion keyed by script. The hidden scene matched the real evaluation exactly on
all four (largest vertex difference 0.0).

| Character | Bones | Meshes, vertices | Playhead | Hidden scene | Its graph build | Extra rebuild in the user's scene, per fill | Hidden scene, subdivision capped |
|---|---|---|---|---|---|---|---|
| cartoon character | 384 | 1, 10.6k | 7.5 | 7.5 | 9.6 | 4.5 | 7.1 |
| Body Mechanics (Rigify) | 346 | 1, 3.0k | 0.9 | 2.9 | 9.1 | 8.5 to 10 | 2.9 |
| sky | 151 | 31, 24.8k | 6.6 | 14.6 | 35 | 4.9 | 2.3 |
| Rain v2 | 2216 | 16, 38.5k | 14.4 | 20.1 | 42 to 45 | 31 | 20.0 |

### What the hidden scene costs beyond time

- Nothing is left in the file, and creating and removing it inside one timer call leaves no undo step.
- Each fill makes the user's own scene rebuild its relations on the next update: 4 to 35 ms.
- Each fill fires frame change handlers with the hidden scene, fires an update handler on the
  user's scene, and redraws the whole window. An add-on that refills on updates would trigger itself.
- Keeping the hidden scene alive avoids the rebuilds, but then it is saved into the user's file,
  autosave writes it too, and any undo breaks the script's reference to it.
- Objects hidden by the user become visible in it and get evaluated. Targets must be filtered.

### What is wrong at another frame, in any method

- Drivers that read the scene's current frame through a scene property give the current frame, not
  the ghost's. Native motion paths have the same fault. The driver's own `frame` variable is right.

### Why the evaluation must be kept alive

- A new evaluation builds everything the character depends on from scratch. On real rigs the build
  alone is 35 to 45 ms.
- One test scene took 14 seconds for its first evaluation. The cause: a Shrinkwrap target with CPU
  subdivision and Limit Surface on a triangle mesh. Every new evaluation pays that again.

## Recommendation

1. **Fill natively, with a private evaluation per character that is kept alive** and rebuilt only
   when relations change. Free it on undo and on file load.
2. **Ghost shape: the mesh with subdivision capped**, as the default. On `sky` that takes a ghost
   from 15 ms to 2.3 ms. Blender's "mesh without subdivision" call is not enough: it only helps when
   subdivision is the last modifier. Full mesh as an option.
3. **Bone lines as the fast mode**, under 1 ms, for scrubbing and dragging.
4. **Cache per object and frame, runtime only**, nothing saved in the file. Check the topology per
   ghost, since Mask and Geometry Nodes can change it. Refill only the frames a changed key affects.
5. **Draw in the overlay engine** from a mesh copy per ghost frame, through the existing mesh
   drawing code. Shading or an outline, a small depth offset, no x-ray by default.
6. **Refresh when a transform ends**, as motion paths do, with a cheap preview during it. Limit or
   skip refills during playback.
7. **The hidden scene stays an option for an add-on trial** of the look and the controls, created
   and removed inside one call.

## Walls for the native version

- No precedent for an evaluation that is kept alive. Motion paths free theirs after each use.
- The visibility optimisation must be turned off for it, or meshes are not evaluated.
- Memory: a second evaluated copy of the character and what it depends on (about 190 MB at 500k
  vertices in the test).
- Scene frame drivers, as above.
- Playback: ghosts at relative frames change every step. A cache by absolute frame cuts that to one
  new frame per step.
- Ghost settings need saved data, with file versioning. The cache does not.

Source pointers: `editors/animation/anim_motion_paths.cc`, `editors/armature/pose_edit.cc`
(`ED_pose_recalculate_paths`), `editors/animation/world_space_copy.cc` (rebuild and tag pattern),
`editors/object/object_modifier.cc` (visibility optimisation), `draw/engines/overlay/overlay_motion_path.hh`,
and Grease Pencil onion skin for settings and tint only (`draw/engines/gpencil/gpencil_cache_utils.cc`).
There is no mesh ghost in the source.

## Not checked

- Native costs. There is no C++ prototype, every number is from Python.
- Other graphics cards, and Metal.
- GPU subdivision switched on.
- Behaviour during playback, and in NLA tweak mode.
- Long sessions with an evaluation kept alive.
- Rain's own collections and visibility. The file opens only through data loading in this build.
- The look, with animators.

## Files

Scripts and results are in this folder, the review's in `review\`. Pictures are in `img\` and
`review\img\` and are not part of the committed record. Characters used: a generated Rigify human,
and from the 7175 spike's rig list the cartoon character, Body Mechanics, sky and Rain v2 (credits
in `_misc/spikes/7175-full-body-solver/README.md`).
