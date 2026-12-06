# Review of spike 7176 (onion skin ghosts)

Build 5.4.0 alpha (eee8ff2b189a), RTX 4090, Windows. Everything written by this review is in `review\`.
The key scripts were rerun from copies in `review\rerun\` (results there: `results.json`, `p2_compare.json`, `img\`, `logs\`).
Review scripts: `r_fill.py` (real characters), `r_catchup.py`, `r_pathproxy.py`, `r_shrink.py`, `r_shrink2.py`,
`r_scene_driver_private.py`, `w_review.py` (windowed). Results are the matching `*.json` files next to them.

## Verdict per claim

| # | Verdict | Notes |
|---|---------|-------|
| 1 | Confirmed | 706 bones; 24,976 / 97,344 / 497,344 evaluated verts. The mesh is one tube per bone, and the face is a cluster of small tubes. |
| 2 | Confirmed, explained | Rerun: S and M images differ in 6 to 35 of 1,024,000 px. The skeleton and no-ghost images are bit-identical. The differences sit where translucent ghosts overlap or coincide (head, spine) and on triangle edges: depth ties under `LESS_EQUAL` with the prepass, plus no MSAA in `GPUOffScreen`. It does not matter between backends. It does matter for usability: those same ties are z-fighting between coincident ghost parts. Offscreen `draw_view3d` skips POST_VIEW because the region callbacks only run when a context exists (`draw_context.cc:1654`). In my windowed runs the OpenGL and Vulkan screenshots differ in 1,488 px with ghosts and 1,509 px without, so ghosts add nothing to the difference. |
| 3 | Confirmed on this GPU; the rule is wider | Rerun: plain width 1/4/8/16 gives 1/4/8/16 px on Vulkan and 1/4/8/10 on OpenGL. Polyline gives 2/5/9/17 on both. See "Line width" below. |
| 4 | Numbers reproduce; incomplete | Rerun per ghost: F1 M 11.2, L 46.4; F2a M 15.1, L 57.9; F2arm M 3.2; F2bcage M 7.7, L 12.1; numpy 5.9 (M); bones 0.8. Naive lost the unkeyed edit in every run (also on all 4 real rigs). Missing from the numbers: the hidden scene's cost on the user's own graph (see 5), and on real rigs the hidden scene is slower than naive (table). |
| 5 | Confirmed, but understated | Nothing left behind (fingerprints identical, also on real rigs and after undo in a window). The notifier is `NC_WINDOW`, so the whole window redraws (`rna_scene_api.cc:94`). Not mentioned in the spike: (a) linking and removing the scene tags every graph for a relations rebuild, so the user's graph rebuilds on its next evaluation. That costs **4 to 35 ms per fill** (char_M scene 12.7 ms; same scene with 724 objects 34.6 ms; rain 31 ms), and it fires `depsgraph_update_post` once per fill on the user's scene (seen in the window), so an add-on that refills on depsgraph updates feeds itself. (b) `BKE_scene_graph_update_for_newframe` calls `BKE_image_editors_update_frame`, which moves animated images in Image Editors to the ghost frame (source only, not tested). (c) The graph build is 13 to 16 ms on the stand-in, but **35 to 45 ms on sky and rain**. |
| 6 | Numbers confirmed; "not the meshes" correct; but the proxy says nothing about meshes | Rerun S: 0.62 ms/frame, 14 to 22 ms fixed. Object motion paths on the subdivided mesh cost only 0.86 (M) / 1.38 (L) ms per extra frame, against 7.3 / 29.9 ms when the hidden scene evaluates and reads the same mesh. So the from-IDs graph does not evaluate the deformed and subdivided geometry the way a ghost needs (visibility optimization; see wall 2). Motion paths also **free** their graph after every recalculation (`pose_edit.cc:176`), so they are no precedent for a kept-alive graph. |
| 7 | Reproduced; cause found | Naive 10.1 to 53.3 ms per frame change with 20 monkeys; hidden scene 7.1 to 8.2. The 14 s is **not** the BVH and not the Shrinkwrap. It is CPU Subdivision with *Limit Surface* on an all-triangle cage. The Shrinkwrap forces the lazy subdivision wrapper into a CPU mesh (`BKE_mesh_wrapper_ensure_mdata` in `BKE_shrinkwrap_init_tree`), and every evaluated copy (every new graph) pays it again. ico6 (20k tris): 3.5 s with Limit Surface, 20 ms without; a quad grid of the same size takes 29 ms; ico7: 14.4 s, with NEAREST_VERTEX as slow as NEAREST_SURFACE; `BVHTree.FromObject` takes 14.5 s; no Subdivision: 0.2 ms. So yes, it is paid once per graph, and graphs must be kept alive. |
| 8 | Confirmed | Rerun added redraw cost 0.05 / 0.02 ms (S, GL/VK), 0.36 / 0.33 ms (M); batch 0.29 / 1.0 ms; `attr_fill` on a drawn buffer gives "Can't fill, static buffer already in use". Real rig (rain, 38.5k verts) in a window: about +0.1 ms per redraw on both backends. |
| 9 | Partly agree | See "Verdict on the recommendation". |
| 10 | References exist | All verified in `source\blender\`: `anim_motion_paths.cc:69/85`, `pose_edit.cc:146`, `BKE_object.hh:528`, `object_modifier.cc:1316`, `overlay_motion_path.hh`, gpencil onion code. Additions are under "Walls". Note that Grease Pencil onion skin draws *stored* drawings at other keys and evaluates nothing at other frames, so it is a settings and drawing precedent only. Blender 2.7x had armature ghosts (removed in 2.80; a leftover comment remains in `DNA_armature_types.h:62`). |

## What the images show

- The ghosts read as onion skin on the limbs. Blue before / orange after works, and the fade (alpha 0.60 down to 0.18) is visible.
- The prepass prevents self-overlap darkening, but nearer ghosts fully hide farther ones where they overlap.
- Coincident parts (head, spine) show speckle: z-fighting ties. The stand-in head is an unreadable cluster.
- The test walk is a symmetric loop, so ghost pairs nearly mirror. The IK legs look stretched in the ghosts.
- X-ray covers the current pose in orange, which is wrong for onion skin.
- The spike's window screenshots are covered by the auto-run warning dialog and the selected rig's orange widgets, so they prove little.
- My real-character window shots (`review\img\w_rain_{opengl,vulkan}_ghosts.png`) look identical on both backends. Ghosts are correctly hidden behind the current body. But the flat, unshaded fill loses all inner shape (an arm in front of the torso of the same ghost disappears), so ghosts need simple shading or an outline. Orange "after" also competes with Blender's selection orange.

## Real characters (r_fill.py; my own keyed test motion on visible controls; 5 ghosts at -10, -5, +5, +10, +15)

| Character | Bones / drivers / constraints | Ghosted meshes, eval verts | Naive ms/ghost | Hidden scene ms/ghost (build of 1st frame) | + user-graph catch-up per fill | Hidden, Simplify subdiv 0 | Max vertex diff (hidden vs real) |
|---|---|---|---|---|---|---|---|
| cartoon | 384 / 69 / 221 | 1, 10,567 (Edge Split) | 7.5 | 7.5 (9.6) | 4.5 ms | 7.1 (no subsurf) | 0.0 |
| bodymech | 346 / 90 / 385 | 1, 2,992 | 0.9 | 2.9 (9.1) | 8.5 to 10 ms | 2.9 | 0.0 |
| sky | 151 / 41 / 89 | 31 (+2 hidden Mesh Deform cages), 24,796; Subdivision *before* Armature on 25 meshes | 6.6 | 14.6 (35) | 4.9 ms | **2.3** (3,739 verts) | 0.0 |
| rain (opens only via libraries.load) | 2,216 / 519 / 2,787 | 16 (+4 hidden), 38,501; 147 shape keys mostly driven, Lattice on a bone, Mask, Corrective Smooth, Data Transfer, Geometry Nodes | 14.4 | 20.1 (42 to 45) | 31 ms | 20.0 (viewport subsurf already 0) | 0.0 |

- The hidden scene reproduces the real evaluation exactly on all four rigs. Linking only the rig and the visible meshes is enough; hidden dependencies (cages, lattice) are pulled in.
- Cage via object copies (F2bcage) is not workable on real rigs: every modifier, driver and constraint pointer would need repointing. Setting `render.use_simplify` with `simplify_subdivision = 0` on the hidden scene gives the cage without copies.

What breaks:
1. **Drivers reading `scene.frame_current` through a Scene target** are off by exactly (ghost frame − current frame) on all 4 rigs. The driver `frame` variable is correct. This is **also wrong in the native private graph**: an object motion path driven by `scene.frame_current` stays constant at the current frame (`r_scene_driver_private.json`). It is a general limit of other-frame evaluation, not a B-only problem.
2. **Visibility**: objects hidden in the user's view layer, or by a hidden collection, become visible and get evaluated in the hidden scene (true on all rigs). Targets must be filtered by the user's visibility.
3. Objects parented to bones (rain `Lattice_Head` on `DEF-Head`), modifiers reading other objects (Mesh Deform, Lattice, Data Transfer) and driven shape keys: no error.
4. Not tested: Python-expression drivers with auto-run on, and rain's real collections (the file opens only via `libraries.load`).

## Is "A and B cost the same" fair? (claim 5 and the choice)

- **Not demonstrated.** The A proxy evaluates no mesh (claim 6). Both use the same depsgraph engine, so per-frame evaluation should be equal. B adds the graph build per fill, the user-graph rebuild (4 to 35 ms), handlers, `NC_WINDOW` redraws and Python reads. Reading is the biggest part on L: 32.7 of the 54 ms per ghost.
- A native fill will be cheaper than every Python number in the spike. The decision for A rests on side effects and lifecycle, not on measured cost.
- **Keeping a hidden scene alive** (add-on route) removes the build and the catch-up (char_M: 58 ms down to 39 ms per fill, catch-up 0.01 ms) and still sees user edits. But in a window:
  - it is **saved into the user's .blend** (users = 1);
  - autosave writes it too, because `WM_autosave_write` runs no `save_pre` handlers;
  - after **any** undo the Python reference is dead (`ReferenceError`), even when the scene still exists;
  - undo past its creation deletes it, and redo brings it back.
- A scene created and removed inside one timer call leaves no trace in undo (same result in every window run).

## Line width (claim 3)

- Vulkan applies plain width only when the device reports the `wideLines` feature, otherwise 1.0 (`vk_context.cc:330`, `vk_backend.cc:554`). It is forced off with `--debug-gpu-force-workarounds`, and some GPUs lack it, which probably explains the earlier "ignored on Vulkan".
- OpenGL clamps to `GL_ALIASED_LINE_WIDTH_RANGE` (10 here).
- Metal stores the width and never applies it.
- Python `GPUBatch.draw` warns that wide or smooth lines with the builtin UNIFORM / FLAT / SMOOTH shaders are deprecated (`gpu_py_batch.cc:359`). Only immediate mode swaps in polyline shaders automatically.
- **Safe rule:** any width above 1 uses a `POLYLINE_*` shader. Scale `lineWidth` by the UI line width yourself, because `GPU_line_width` multiplies by the pixel size and the polyline uniform does not. A native overlay uses its own line shaders, so this only matters for an add-on prototype.

## Verdict on the recommendation

- **Fill method A (native private graph, kept alive): agree**, for these reasons: graph build 35 to 45 ms on real rigs, per-graph re-evaluation of heavy dependencies (14 s case), and the hidden scene's save, undo, handler and catch-up problems.
  - It has no precedent: motion paths and world-space copy build and free their graphs.
  - It must handle relation tags, undo and file load (see walls).
- **Ghost shape "mesh before subdivision": agree as an intent, but the named API does not deliver it.**
  - `BKE_object_get_evaluated_mesh_no_subsurf` only helps when Subdivision is the last modifier and GPU subdivision is active.
  - sky has Subdivision *before* Armature on 25 of 31 meshes; rain has Data Transfer or Geometry Nodes after Subdivision.
  - Use a subdivision level cap at evaluation time (what Simplify does: sky 15 down to 2.3 ms per ghost).
  - Or keep the full evaluated mesh and let the draw cache subdivide on the GPU.
- **Bone lines as the fast mode, no numpy skinning, runtime-only cache: agree.** numpy skinning would be wrong on sky and rain (shape keys, Mesh Deform, Lattice, Corrective Smooth).
  - Cache key: original object and frame.
  - Invalidate on any tag of the rig, its action or a dependency.
  - Topology can change per frame (Mask, Geometry Nodes), so check the vertex count or topology before sharing one index buffer.
- **Spreading the fill over redraws: fine**, but native per-ghost cost is likely a few ms (the mesh path cost is 1.4 ms/frame for 125k cage verts). The bigger stalls are the first build and heavy dependencies, which belong in a background job or behind an explicit "build" step.
- **Add to the recommendation:**
  - shading or outline on ghosts;
  - a depth bias (or a nearest-ghost resolve) against coincident surfaces;
  - no x-ray by default;
  - pause or limit refills during playback;
  - refresh after a transform ends, like `ED_pose_recalculate_paths` in `special_aftertrans_update`, instead of on every mouse move.

## Walls a native version will hit

1. **Persistent graph lifecycle.**
   - `DEG_graph_new` registers the graph in the bmain registry, so every `DEG_id_tag_update` reaches it (edits sync; confirmed indirectly, since a kept-alive scene saw a user edit).
   - Any `DEG_relations_tag_update(bmain)` (adding a modifier, constraint or object) marks it for a relations rebuild. Check `DEG_relations_need_update()` and rebuild with `DEG_graph_build_from_ids`, never `DEG_graph_relations_update` (that builds the whole view layer, `depsgraph_build.cc:349`). `world_space_copy.cc:760/786` shows the rebuild-from-IDs plus `DEG_graph_id_tag_update` pattern.
   - Free it on undo and file load: the graph holds original ID pointers, which memfile undo can replace.
2. **Geometry in a from-IDs graph.** Disable the visibility optimization (`object_modifier.cc:1316` precedent), or meshes are not evaluated as needed (indicated by the motion path numbers in claim 6).
3. **Scene-frame drivers** read the current frame in any other-frame graph (verified with native motion paths). Either accept it, document it, or set the frame on the graph's scene copy before evaluating.
4. **Dependency cost per new graph.** Each graph re-evaluates every dependency from scratch (14 s case). Build once, asynchronously, and keep it.
5. **Memory.** A second evaluated copy of the character and its dependencies (+190 MB for L in the spike).
6. **Where the overlay gets geometry.**
   - Not DNA: motion paths keep their batches on the saved `bMotionPath`.
   - Use a runtime map on the original object (`ObjectRuntime`) or an engine-owned map keyed by `session_uid`, looked up from the evaluated object with `DEG_get_original`.
   - Cheapest correct option: keep an implicit-sharing `Mesh` copy per ghost frame (topology shared, nearly free) and draw it through the existing mesh batch cache with a ghost shader. That also gets GPU subdivision for free.
7. **Incremental invalidation.**
   - `animviz_calc_motionpaths` re-evaluates outward from the modified frame until 2 stable frames; reuse that idea for ghost frames.
   - During transform, use a preview, as `animviz_update_motionpath_preview` does.
8. **Playback.**
   - Relative offsets need a new frame for every ghost on every step; with a cache by absolute frame that drops to one new frame per step at step 1.
   - Skip or limit refills while playing.
   - Private-graph evaluation on the main thread competes with playback evaluation.
9. **Tweak states.** NLA tweak mode, solo and upper-stack flags live on AnimData and are copied into the private graph, so ghosts should match what scrubbing shows. Not tested.
10. **Coincident surfaces and flat fill** (see images).

## Not verified

- Native costs (no C++ prototype).
- Metal / macOS, AMD and Intel GPUs, and devices without `wideLines`.
- GPU subdivision on.
- NLA tweak mode.
- Python drivers with auto-run.
- rain's original collections and visibility.
- The Image Editor frame side effect (source only).
- Long-session memory of a kept-alive graph.
- Behaviour during playback.

Windows opened: **4** (OpenGL, Vulkan, OpenGL, Vulkan; PIDs 60456, 31972, 59208, 61648, each tracked, all quit by themselves, none killed).
- Run 1 drew nothing, because the targets were found before the view layer synced.
- Run 2's screenshot was covered by the splash.
- Runs 3 and 4 opened `review\empty.blend` and gave the clean shots.
- Undo, save and handler results agree across all runs.
