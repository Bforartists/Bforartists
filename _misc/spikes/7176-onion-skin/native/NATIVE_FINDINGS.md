# Onion skin, part 2: a private evaluation kept alive, in C++ (#7176)

Reviewed findings, 6 December 2026. Part 1 (`../FINDINGS.md`) chose the method: a private
evaluation per character, built once and kept alive. This part prototypes it in C++ and tests
whether it holds. `FIRST_REPORT.md` is the first pass; the review reran it, wrote its own probes
and found three faults. Where the two disagree, this file is right.

## Answer

**The method holds, on named conditions.** The prototype as first built does not: it gives wrong
ghosts after some edits, it writes into the user's cloth cache, and without its undo hook it
crashes. All three have a known fix, and with the fixes every case that was run worked: exact
ghosts, through undo, edits, handlers, playback and draw callbacks, with no cost on normal editing.

## What was built

- One new file, `source/blender/editors/animation/anim_ghost_cache.cc` (about 1,100 lines), a
  header, and two marked lines in existing files. The code is in `prototype.diff`. It is a
  prototype and is not meant to be merged.
- Each cache owns a private depsgraph (`DEG_graph_new`, `DEG_graph_build_from_ids`, visibility
  optimisation off, as motion paths do) and keeps it between fills.
- A fill evaluates the private graph at each ghost frame and stores vertex positions, triangles
  and bone lines. The scene frame never changes, nothing is added to the file.
- A test operator, `anim.bfa_ghost_cache_test`, reports timings and state.
- Drawing from C++ was not done. Drawing was proven in part 1.

## What it gives over the hidden scene

Per fill of five ghosts:

| | Private graph, kept | Moving the playhead | Hidden scene |
|---|---|---|---|
| Frame change handlers fired | 0 | 6 | 5 |
| Update handlers fired | 0 | 0 | 1 |
| Window redraws | 0 | 8 | 8 |
| User's scene rebuilds its relations afterwards | no | no | yes, 5 to 33 ms |

Cost per ghost, in ms (minimum of interleaved runs; first two columns from the review, the last column and the capped row from the first pass and the review together):

| Character | Private graph, kept | Hidden scene | New graph each time |
|---|---|---|---|
| Simple character, 25k vertices | 0.9 | 4.7 | 6.4 |
| Body Mechanics | 0.6 | 3.0 | 3.1 |
| sky | 5.7 | 17.0 | 16.5 |
| sky, subdivision capped | 0.7 | 2.0 | |
| cartoon character | 7.0 | 9.3 | 9.0 |

- Keeping the graph is what saves the time. A private graph that is built and freed each time, the
  way motion paths work, costs as much as the hidden scene.
- Building the graph is cheap (4 to 27 ms). The first evaluation is the cost (17 to 100 ms on real
  characters). Later fills run only what depends on time.
- Where the character itself is heavy, the saving is small: the ghost costs what the character
  costs per frame.
- Bone lines from an armature-only graph cost 0.2 to 1.8 ms per ghost.
- Normal editing is not slowed by kept graphs: moving an object, a pose edit, a frame step cost the
  same with 0, 1 or 5 graphs alive. Each graph costs 9 to 26 MiB on the characters tried.

The build used here (Lite, asserts on) runs CPU subdivision about 20 times slower than a release
build, so the numbers for subdivided heavy meshes from this prototype are not usable. Part 1's
numbers for those stand.

## The three faults, and their fixes

**1. Wrong ghosts after an object is moved.** The kept graph never cleared the update flags on its
own copies. After moving the rig or a mesh object, the next ghosts were 0.05 to 0.23 m off. The
first pass tested pose and key edits only, which happen to work.
Fix: `DEG_ids_clear_recalc(graph, false)` after every private evaluation.

The same missing call explains two other findings:

- **Drivers that read the scene frame** got the user's frame instead of the ghost's frame. With
  the flags cleared they are exact. The first frame after a rebuild is still off; one line after
  `depsgraph_ensure_view_layer` in `deg_eval.cc` (`BKE_scene_frame_set` on the graph's scene copy)
  closes that, and would fix the same fault in native motion paths.
- **Capping subdivision through the private scene copy** was reported as impossible. It works once
  the flags are cleared.

**2. It writes into the user's cloth cache.** Cloth has no check for which graph is evaluating. A
private fill wrote new frames into the user's disk cache. With the subdivision cap on and a
Subdivision modifier before the Cloth, the vertex count changed, the cloth reset, and 19 of the
user's 20 cached frames were deleted. Rigid body shares its cache and world between all graphs in
the same way (read in code, not run).
Fix: physics must stay out of the private graph. Every other write path checks for the active
graph, and the private graph is never active.

**3. Undo.** Undo always replaces the file's main database. The object, scene and action keep their
addresses; the view layer and the pose do not. A kept graph used after an undo without care reads
freed memory: a real crash in a window.

- Freeing the cache on every undo is safe but costs the first evaluation again: about 89 ms on sky.
  The Adjust Last Operation panel undoes on every slider step, so that cost would repeat while
  dragging.
- Carrying the graph across the undo is cheaper and worked in every run: about 37 ms. At undo and
  redo, find the owners again by session id, give the graph its new owners
  (`DEG_graph_replace_owners`), tag its relations, and replay the update tags of the undo onto it.
  Without the replay the ghosts were 0.30 m stale.

## Lifetime cases

| Case | Result | Tested |
|---|---|---|
| Pose edit, key edit | reaches the kept graph through the normal tags, exact | yes |
| Object moved | exact only with fault 1 fixed | yes |
| Constraint or modifier added, new dependent mesh, visibility changed | graph reports it needs new relations; rebuild in place, 5 to 29 ms | yes |
| Evaluating without that rebuild | aborts in a build with asserts; in a release build, reads of stale data and likely a crash | asserts yes, release from code |
| Unrelated object added | every kept graph rebuilds at its next fill, 7 to 15 ms each | yes |
| Mesh, armature or scene deleted | the cache notices at next use and rebuilds or frees itself | yes |
| Undo, redo | see fault 3 | yes, in a window too |
| File open, new file, quit | freed by callbacks | yes |
| Fill during playback, from an update handler, from a draw callback | no errors, exact; playback dropped to about 20 fps on sky | yes, in a window |
| Fill from another thread | not safe: tags that arrive during an evaluation are dropped | from code |
| Linked or overridden characters, make local, library reload | graph rebuilds or frees; after make local it may ghost the old linked rig | from code |
| 300 fills with edits, 100 rebuilds, 50 free and build cycles | memory stays flat | yes |

One correction to part 1: Blender does keep two private graphs alive already, for scene strips in
the sequencer and for the compositor preview. Both are dropped on undo.

## What the real implementation needs, in order

1. Clear the update flags after every private evaluation, and the one-line scene frame fix.
2. One check before every evaluation: owners still exist (by session id), relations up to date,
   rebuild in place if not. Never evaluate otherwise.
3. Carry the graph across undo and redo. Free it on file load and quit.
4. Its own graph builder that leaves out what a ghost does not need. `DEG_graph_build_from_ids`
   pulls in the whole view layer context: rigid body world, camera, every movie clip, mask and
   cache file, the sequencer. Physics modifiers must be muted or skipped in the private graph.
5. Subdivision cap through simplify on the private scene copy. Not by writing levels into the
   evaluated modifiers, which is fragile and can change the vertex count that physics depends on.
6. The cache lives in the scene's runtime data, keyed by view layer and character. Fills run on
   the main thread from a timer or handler, never during drawing; drawing only reads the cache.
7. A frame cache with eviction, cleared on the edits that matter.
8. Target discovery that scales: the prototype's search over all objects is quadratic.

Merge cost: the prototype touches two upstream lines. A real version touches scene runtime and
scene free, memfile undo, one depsgraph line, an overlay pass, and DNA and RNA for the settings.

## Not checked

- A build without asserts. What happens there after a skipped rebuild is read from code.
- Rigid body at run time (the Lite build has no Bullet), fluid, dynamic paint.
- Fills from a worker thread, and during a modal transform.
- Linked and overridden characters, NLA tweak mode, sessions of hours.
- Exactness on Rain v2 (its meshes read back empty in this build).
- Drawing the cache from C++, and any GPU backend.
- Which setting of the Lite build makes CPU subdivision 20 times slower.

## Files

- `prototype.diff`: the prototype as first built. `review/review_probes.diff`: the reviewer's
  probes on top (carry across undo, clear flags, debug output), all off by default.
- `FIRST_REPORT.md`, `scripts/`, `results/`: first pass. `review/`: the review's scripts and
  results. Large logs are left out.
