# 7176 native ghost cache: first report

Prototype of the recorded choice: a private evaluation (its own depsgraph) per character, built once and
kept alive, in C++ inside the worktree `D:\bfa_spikes_work\7176-native\src` (branch
`7176-native-ghost-prototype`, uncommitted). Everything below was measured on this machine on 6 December 2026
unless it says "inferred" or "not tested". The raw results are in `results\`.

## What was built

New files (no upstream file carries logic):

- `source/blender/editors/animation/anim_ghost_cache.cc` (about 1100 lines): the cache and the test operator.
- `source/blender/editors/include/ED_anim_ghost_cache.hh`: declares the operator function.

Edits to upstream files, all marked `BFA`:

- `source/blender/editors/animation/CMakeLists.txt`: one line, the new file.
- `source/blender/editors/animation/anim_ops.cc`: one include and one `WM_operatortype_append`.

What the cache does (`anim_ghost_cache.cc`):

- One `GhostCache` per (Main, armature, bones-only flag). It holds scene, view layer, armature and target meshes
  (found like the Python spike: visible meshes that depend on the armature, transitively), each with its
  `session_uid`, and a private `Depsgraph` made with `DEG_graph_new(..., DAG_EVAL_VIEWPORT)`,
  `DEG_disable_visibility_optimization` and `DEG_graph_build_from_ids(armature + targets)`. It is kept between fills.
- A fill calls `DEG_evaluate_on_framechange(graph, frame)` per ghost frame. This is already the time-only path:
  it tags the time source, sets the frame on the graph's own scene copy, flushes and evaluates only what is
  tagged. There is no cheaper entry point. It never changes the scene frame (checked: `scene_frame_unchanged`
  true in every fill) and never touches Main.
- It stores per ghost frame (absolute frame key): evaluated vertex positions and object matrix per mesh,
  triangles once per topology (re-checked per ghost: verts/corners/faces count), and world-space bone head and
  tail lines. Runtime only, nothing is saved or added to Main. There is no eviction yet (33 frames after
  a benchmark run).
- Lifetime: lazy registration of five `BKE_callback_add` hooks (`LOAD_PRE`, `UNDO_PRE`, `REDO_PRE`, `EXIT_PRE`,
  `LOAD_FACTORY_STARTUP_POST`) that free every cache while the old Main is still alive, plus
  `BKE_blender_atexit_register`, plus a check on every use (Main pointer, scene and view layer still in Main,
  objects looked up by `session_uid` and compared by pointer). The asset library service
  (`asset_library_service.cc`) is the precedent for the `LOAD_PRE` hook.
- Rebuild: when `DEG_relations_need_update(private graph)` is true, or a target was deleted, the targets are
  collected again and the same graph is rebuilt in place with `DEG_graph_build_from_ids` (not
  `DEG_graph_relations_update`, which would build the whole view layer: read from the code, not tested).
- Subdivision cap: on the evaluated Subdivision modifiers of the private objects (see below).
- Test operator `bpy.ops.anim.bfa_ghost_cache_test(action=BUILD|FILL|FRESH|STATUS|DUMP|FREE|REBUILD, ...)`
  writes a JSON result file. `FRESH` is the motion path way (new graph, fill, free, every time).
  A few environment switches switch a safety measure off to show what it prevents
  (`BFA_GHOST_NO_HOOKS`, `BFA_GHOST_NO_VALIDATE`, `BFA_GHOST_CAP_SCENE`). They are test code.

## Build state

- The baseline `make.bat lite ninja` built (exit 0) before any edit.
- The lite configuration forces `WITH_OPENSUBDIV=OFF`. In that build the Subdivision modifier does nothing
  ("Disabled, built without OpenSubdiv"), so no subdivision number could be measured. I switched it on with
  `cmake -DWITH_OPENSUBDIV=ON .` in the same build folder and `ninja install` (script `build_osd.ps1`,
  same visible-window pattern). `make.bat` only configures when `build.ninja` is missing, so later runs of
  `build.ps1` kept the option (checked in `CMakeCache.txt`). Every number below is from this build:
  Release with asserts on (`WITH_ASSERT_RELEASE=ON`, `WITH_ASSERT_ABORT=ON`), no Cycles.
- The worktree builds and runs right now (last `build.ps1` exit 0, all scripts ran on that exe).

## Numbers

Machine load: another build ran on the machine during parts of the work, so medians drift. The numbers in the
tables are the minimum over 12 rounds (the median is in `results\aggregate.txt`; it is close to the minimum
when the machine is quiet, and up to 2 to 3 times higher on the rounds with a build running). All methods of
one character were measured in the same process, interleaved, in the same rounds, so their ratios are
reliable even where the absolute values drift. "Per ghost" is the cost of 5 ghosts divided by 5. For playhead
and hidden scene the mesh result is read after each frame (`len(evaluated.data.vertices)`), because in background mode a
Subdivision modifier that comes last is delayed until someone reads the mesh, and the native fill reads it.

### Per ghost, ms (min of rounds)

Python spike columns are copied from `FINDINGS.md` (they include Python vertex copies and were taken on another
build, so only the in-process columns are comparable with each other).

| Character | Spike: playhead | Spike: hidden | Spike: hidden, subdiv capped | Here: playhead | Here: hidden scene | Here: hidden, simplify 0 | Here: native kept alive | Here: native, cap 0 | Here: native, new graph each time |
|---|---|---|---|---|---|---|---|---|---|
| stand-in S (25k, no subsurf) | 2.3 | 5.5 | 6.1 (off) | 1.67 | 5.72 | 5.80 | 1.03 | 0.97 | 6.39 |
| stand-in M (97k) | 12.0 | 15.9 | 8.3 (off) | 48.9 | 57.9 | 5.34 | 47.2 | 1.88 | 55.2 |
| stand-in L (497k) | 47.6 | 54.2 | 12.2 (off) | 758 | 756 | 4.92 | 756 | 2.32 | 752 |
| cartoon character | 7.5 | 7.5 | 7.1 | 8.65 | 8.35 | 8.53 | 7.23 | 7.58 | 9.01 |
| Body Mechanics | 0.9 | 2.9 | 2.9 | 0.96 | 2.82 | 2.59 | 0.52 | 0.49 | 3.09 |
| sky | 6.6 | 14.6 | 2.3 | 6.68 | 16.55 | 1.96 | 6.04 | 0.61 | 16.45 |
| Rain v2 (see caveat) | 14.4 | 20.1 | 20.0 | 13.93 | 9.34 | 8.74 | 11.38 | 11.44 | 21.38 |

Reading the table:

- Kept alive vs hidden scene: 2.7 to 5.5 times faster on the light characters (S, Body Mechanics, sky), equal
  on the heavy ones where evaluation dominates (M, L, cartoon).
- Kept alive vs playhead: 0.5 to 0.9 of its cost on S, cartoon, Body Mechanics, sky, equal on M and L.
  The playhead evaluates the whole scene and the native graph only the character, which is why native is not
  slower there, but the playhead also destroys unkeyed pose edits and fires handlers; native does neither.
- Native build and free every time (the motion path way) costs as much as the hidden scene: on sky 16.5 vs 6.0
  per ghost kept alive. Keeping the graph is what removes the cost, as the spike predicted.
- The M and L stand-ins here are far slower than in the spike (48 and 758 ms per ghost against 12 and 48). The
  stand-in files have a Subdivision modifier last (125k to 497k, 25k to 97k). With subdivision capped, native
  is 1.9 and 2.3 ms per ghost, in line with the spike's 8.3 and 12.2 (off). I did not find why the spike's
  playhead and hidden times at M and L were so low; one possibility is that its read did not force the delayed
  subdivision, and its build was a full build. Not verified. The in-process columns are the fair ones.
- Rain v2: the file only opens through data loading. In the main graph its meshes read back as empty here, so
  the exactness check could not be done, and the playhead and hidden columns for Rain are doubtful. Bone lines on
  Rain were checked and are exact. Treat the Rain row as timing only.

### Graph build, first fill, later fills, edits (ms, 5 ghosts per fill, median of the final run; run-to-run spread is large)

| Character | Build of the private graph | First fill (includes first evaluation) | Later fills, same frames | Fill after a pose edit | Rebuild in place | Memory of graph + 5 ghosts |
|---|---|---|---|---|---|---|
| stand-in S | 17 (min 15) | 17 | 5.5 | 12 | 18 | 10.7 MiB |
| stand-in M | 15 | 217 | min 236 (median 479 under load) | 439 | 24 | 26.3 MiB |
| stand-in L | 16 | 4230 | 3848 | 3959 | 14 | 100 MiB |
| cartoon | 7.5 | 58 | 48 | 43 | 7.8 | 7.2 MiB |
| Body Mechanics | 9.7 | 6.8 | 2.6 | 6.9 | 9.8 | 6.0 MiB |
| sky | 4.2 | 81 | 31 | 35 | 5.5 | 9.0 MiB |
| Rain v2 | 27 | 73 | 59 | 74 | 29 | 39.4 MiB |

The spike measured the hidden scene's graph build (its first frame set, build plus first evaluation) at 9.6, 9.1,
35 and 42 to 45 ms for cartoon, Body Mechanics, sky and Rain. The native build alone is 7.5, 9.7, 4.2 and 27 ms;
build plus first fill is 65, 17, 85 and 100. The build is cheap; the first evaluation is the cost, and it is paid
once per kept graph instead of once per fill. A fill right after a pose edit costs about the same as a later fill
(sky 35 vs 31, Body Mechanics 6.9 vs 2.6, where part of it is the first evaluation after a tag).

### Bone lines (fast mode), ms per ghost, min of 5 ghosts (all checked exact against the real pose, max difference 0.0)

| Character | Bones | Bone lines from the full graph | Bone lines from an armature-only graph |
|---|---|---|---|
| stand-in S | 706 | 0.97 | 0.61 |
| Body Mechanics | 346 | 0.57 | 0.47 |
| sky | 151 | 3.4 | 0.23 |
| Rain v2 | 2216 | 11.2 | 1.83 |

The spike measured 0.75 ms per ghost for bone lines on the stand-ins and 3.3 to 3.9 for an armature-only
hidden scene. An armature-only private graph is the fast mode: it does not evaluate the meshes.
(The `native_bones_graph` column in `compare_*.json` is polluted: the hidden scene step in the same round
tags relations, so that fill pays a rebuild. The numbers above come from `n4_bones.py`.)

### Exactness

Native ghost positions against the real playhead evaluation (`frame_set` in the main scene): maximum vertex
difference 0.0 on every ghost frame, on S, M, L, cartoon, Body Mechanics and sky (Rain: not measurable, see
above). Also 0.0 after a pose edit, a key edit, a constraint, a modifier added, a modifier edited, with the
subdivision cap against the main scene with `use_simplify` on (`simplify_subdivision` 0).

### Session disturbance (what a fill does to the main session)

| | native kept alive | playhead | hidden scene |
|---|---|---|---|
| `frame_change_pre/post` handlers per 5 ghost fill | 0 / 0 | 6 / 6 | 5 / 5 |
| `depsgraph_update_pre/post` handlers | 0 / 0 | 0 / 0 | 1 / 1 |
| Main graph update count change | 0 | n/a | n/a |
| Main graph relations tagged for rebuild | no (before and after) | no | yes: next `evaluated_depsgraph_get` takes 4.6 (sky) to 33 ms (Rain), 12.6 to 15.6 at S/M/L |
| 3D View redraws in the 1.5 s after the fill (windowed run, sky) | 0 (idle also 0) | 8 | 8 |
| Scene frame | unchanged | moved and restored | unchanged |

The windowed run is `w_redraw.py` (one window, started and tracked by PID, quit by itself). Redraws were counted
with a `POST_PIXEL` draw handler of the 3D View.

### Subdivision cap without touching the scene

- Route A, setting on the private graph's Scene copy (`DEG_get_evaluated_scene(graph)->r.mode |= R_SIMPLIFY`,
  `simplify_subsurf = 0`): does not work. The flag is set before the evaluation and gone after it, on every
  fill (measured: `dbg_cap_after_apply` 1, `dbg_cap_after_eval` 0; the scene copy is re-made when the graph is
  evaluated). Also `DEG_get_evaluated_scene` asserts before the first evaluation. Left in the code behind
  `BFA_GHOST_CAP_SCENE=1` only to show it.
- Route B, set `levels` to the cap on the evaluated Subdivision modifiers of the private objects (the original
  data is never touched): works. Tagging the geometry makes the depsgraph re-copy the object and the old
  level returns (measured), so the cap is set with no tag and applied on the next time evaluation (every fill
  moves the time, so the objects that deform with the pose re-run their stack). Objects whose geometry does not
  change with time keep the level they had when last evaluated. Covers Subdivision Surface modifiers only
  (not Multires, not Geometry Nodes subdivision).
- The first capped fill of a graph still needs one uncapped evaluation, because the evaluated objects do not
  exist before the first evaluation (S 13, M 30, L 63, sky 7.1 ms for the first capped fill of 5 ghosts, with a
  graph that was already evaluated).
- Gain per ghost (min): sky 6.04 to 0.61 ms (hidden scene with simplify: 16.55 to 1.96; spike 14.6 to 2.3), stand-in
  M 47.2 to 1.88, L 756 to 2.32. Evaluated vertices: sky 24,796 to 3,739, M 97,344 to 24,976, L 497,344 to 124,976.
  No gain where there is no Subdivision modifier (cartoon, Body Mechanics, Rain, S).
- Switching the cap on and off works in one fill (verified by vertex counts) and the cap survives a scene edit
  on the user's scene (not lost, since it does not live on the Scene).

## Lifetime of the kept graph

Tested on Body Mechanics (1 mesh) and sky (31 meshes), each case in its own process, headless, the result of every
fill compared with the real evaluation (0.0 difference unless it says otherwise). "Hooks" are the five callbacks
plus atexit; "validation" is the check on every use.

| Case | Result | Status |
|---|---|---|
| Pose edit on a bone that moves the mesh | graph marked not fully evaluated (`DEG_is_fully_evaluated` false); the next fill sees the edit, exact | tested |
| New key inserted on an animated channel | same, exact | tested |
| Playhead moved with the main scene | the private graph is NOT marked dirty (still fully evaluated). Absolute-frame ghosts stay right | tested |
| Unrelated object moved | not marked dirty | tested |
| Unrelated object added | relations tagged for the private graph (tags are global per Main, not per character): rebuild in place at the next fill, 5.3 ms sky | tested |
| Modifier setting changed (Armature `use_vertex_groups`) | relations flagged, rebuild in place, exact | tested |
| Constraint added to a pose bone | relations flagged on the private graph (main graph shows the same), rebuild in place 10 ms sky, 16 ms Body Mechanics, exact | tested |
| Constraint added, rebuild skipped on purpose | `BLI_assert` abort in `deg_flush_updates_and_refresh` (`!need_update_relations`), process exit 0xC0000409. In this build asserts are on. In a build without asserts: inferred undefined behaviour | tested (abort) |
| Modifier added (Subdivision) | relations flagged, rebuild, exact, vertex count follows | tested |
| Modifier added with an empty object pointer | relations flagged, rebuild, exact | tested |
| New mesh added that depends on the armature | relations flagged, targets collected again: 31 to 32 (sky), 1 to 2 | tested |
| Target hidden with `hide_set` | not flagged; the mesh stays in the graph and is skipped when storing (no ghost) | tested |
| Target `hide_viewport` set | relations flagged, rebuild, hidden mesh left out | tested |
| Mesh deleted (`bpy.data.objects.remove`) | validation sees it (`needs_rebuild`), targets collected again, rebuild in place, exact on the rest (31 to 30) | tested |
| Mesh deleted, validation off | stale relations: same assert abort at the next fill | tested (abort) |
| Armature deleted | the cache is freed at the next use (validation `DEAD`), no crash | tested |
| Armature deleted, validation off | cache stays with dangling pointers; not used again in the test; no crash | tested (not used) |
| Window scene switched to another scene (background window) | cache valid, fills exact (`validate` valid) | tested |
| Scene deleted | cache freed at the next use, no crash | tested |
| Scene deleted, validation off | cache stays alive with a freed scene pointer; not evaluated afterwards; no crash | tested (not used) |
| Undo (memfile) with the cache alive | `UNDO_PRE` hook frees it before the old Main goes; a new build and fill afterwards are exact | tested |
| Redo | same hook; cache absent afterwards, no crash | tested |
| Undo without the hooks | validation sees a different Main and frees it at the next use; no crash | tested; the order matters, see below |
| 5 edits, fills and 3 undos in a row with the cache rebuilt each time | no crash | tested |
| File open (`open_mainfile`) with the cache alive | `LOAD_PRE` hook frees it; new file builds and fills | tested |
| File open without the hooks | lazy purge, no crash, but the cache built in the new file leaks at exit (11 MB, 52,721 blocks reported by `--debug-memory`) | tested |
| New file (`read_homefile`) | cache gone, no crash | tested |
| Exit with the cache alive | with the hooks: no leak report. Without: 6.3 to 8 MB not freed | tested |
| 300 fills with edits, 100 in-place rebuilds, 50 free/build/fill cycles | memory flat (Body Mechanics 36.26 to 36.30 MiB, sky 32.99 to 33.00) | tested |
| Driver reading the scene frame through a scene variable | WRONG in the private graph: it reads the user's current frame. Error exactly 0.01 per frame from the current frame (sky: 0.10, 0.05, 0.05, 0.10, 0.15). The `frame` variable is right. Same fault as hidden scenes and native motion paths | tested |
| Memory and time of a kept cache in a long session | 300 fills flat; hours not tested | not tested |
| Undo that keeps the same Main address | not reachable in my tests (the Main changed every time) | not tested |
| Cache of a character not in the active scene | cache keyed by scene and view layer; not exercised beyond the scene switch above | inferred |
| Linked or overridden characters, local view, collections excluded | not exercised | not tested |
| Evaluation while the main depsgraph evaluates (draw callbacks, threads) | not exercised | not tested |
| Playback | not tested | not tested |
| NLA tweak mode | not tested | not tested |

Why validation is needed even with the hooks: hooks only cover events that go through the callbacks. Object,
scene and view layer deletion, and every relation change, do not. Why the hooks are still needed: validation
only runs when the cache is used; without the exit and load hooks the graph of the last file leaks and, by the
design of the registry (keyed by Main pointer), stays registered under a dead Main.

## What holds and what breaks

Holds:

- A kept private graph evaluates frames without touching the scene frame, the handlers, the redraw state or the
  relations of the main graph, with exactly the same vertices as the real playhead evaluation.
- Edits on the original (pose, key, modifier setting, constraint, added or deleted objects) reach the private
  graph through the normal tags (the registry sends every tag to every graph of the Main). The signals are:
  `DEG_is_fully_evaluated(private)` false means an input changed; `DEG_relations_need_update(private)` true
  means rebuild before evaluating.
- The cost model of the spike is confirmed: the build is cheap (4 to 30 ms), the first evaluation is the real
  cost and is paid once; kept-alive fills are 2.7 to 5.5 times cheaper than a hidden scene on light characters.
- Subdivision cap and bone-lines-only (armature-only graph) work and are exact.

Breaks or needs care:

- Skipping the rebuild after a relations change aborts (asserts on) or is undefined (asserts off). The rebuild
  check must be on every fill path.
- Relation tags are global to the Main: adding any object rebuilds every kept graph (5 to 40 ms each, at the next
  fill). Fine for a few characters; for many, rebuild only the ones that are on screen.
- Anything that frees Main (load, undo, redo, exit) must free the caches first; the hooks did that in all tested
  cases.
- The scene-frame driver fault stays (also in native motion paths today).
- The first capped fill needs one uncapped evaluation. Subdivision cap covers the modifier only.
- No eviction: frames are kept by absolute frame, 33 frames after a benchmark run, 175 MB at L.
- Memory of the second evaluated copy: 6 to 9 MiB (light characters), 39 MiB (Rain), 100 MiB at L with 5 ghosts.

## What a real implementation needs

1. A cache owner per (Main, scene, view layer, character) with the validation on every use and the five hooks
   plus the exit hook (or a proper place in `BKE_scene` / `wm` instead of lazy registration).
2. A single entry `ensure_ready(cache)`: validate, collect targets again if relations changed, rebuild in place,
   then evaluate. Never call evaluate without it.
3. Ghost frame store with eviction by absolute frame, cleared (or only the affected frames) when
   `DEG_is_fully_evaluated(private)` is false, with a rule for "refill only frames a changed key touches".
4. Draw from the stored meshes in the overlay engine (this prototype stores positions and triangles, nothing is
   drawn).
5. Decide the subdivision policy: modifier-level cap as measured, plus an answer for Multires and
   Geometry Nodes.
6. Decide what to do about scene-frame drivers (set the property on the private graph's scene copy before
   evaluating is not enough; the driver reads the original scene).
7. File versioning only for the ghost settings, as the spike said; the cache itself needs none.
8. Guard the work so it never runs inside a draw callback and never while the main graph evaluates.

## What was not done

- Item 5 (draw of the cached ghosts in the 3D viewport from C++, screenshots on OpenGL and Vulkan): not done. Drawing
  was already proven from Python; I spent the time on item 2. The operator and the cache give a draw callback
  everything it needs (positions, matrices, triangles per target and frame).
- OpenGL and Vulkan: nothing in this prototype touches the GPU, so nothing was run on either backend.
- Hours-long sessions, playback, NLA tweak mode, linked characters, GPU subdivision, local view,
  the user's own full build (this is lite plus OpenSubdiv), other graphics cards, Metal.
- Rain v2 exactness (the file opens only through data loading; the main graph reads back empty meshes).
- Non-assert builds: the behaviour after skipping a rebuild is inferred, not run.
- Why the spike's M and L playhead and hidden times were so much lower than mine.
- Scripts were run headless except `w_redraw.py` (one windowed instance).

## Files and commands to rerun

Folder `D:\bfa_spikes_work\7176-native\`:

- `src\` the worktree with the change (`prototype.diff` has the diff plus the new files; nothing committed).
- `scripts\n_common.py` helpers; `n1_bench.py` first fill, later fills, edits, fresh, cap; `n2_lifetime.py` lifetime
  cases; `n3_compare.py` interleaved comparison; `n4_bones.py` bone lines; `w_redraw.py` windowed redraw count;
  `run_bench.ps1`, `run_life.py`, `run_final.ps1`, `agg.py` runners; `dbg*.py` small probes used on the way.
- `results\` raw JSON (`bench_*`, `compare_*`, `bones_*`, `life_*`, `w_redraw_sky.json`), logs, `aggregate.txt`.
- `build.ps1` (make.bat lite ninja), `build_osd.ps1` (OpenSubdiv on, first time only), `build.log`.

Commands (PowerShell, from the folder):

```
# build, visible window, wait for build.done
Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','D:\bfa_spikes_work\7176-native\build.ps1'
# everything (about 25 minutes, run it on a quiet machine)
powershell -NoProfile -File scripts\run_final.ps1
python scripts\agg.py
# one character, one script
$env:PYTHONDONTWRITEBYTECODE=1
powershell -NoProfile -File scripts\run_bench.ps1 -Exe D:\bfa_spikes_work\7176-native\bfa_build_windows_Lite_x64_vc17_Release\bin\bforartists.exe -Key sky -Script n3_compare.py
python scripts\run_life.py sky constraint_add delete_mesh undo constraint_noguard
```

Keys: `S`, `M`, `L` (stand-ins), `cartoon`, `bodymech`, `sky`, `rain`. The scripts read the characters from
`C:\3D_Stuff\bfa_spikes\7176-onion-skin\` (read only) and set a fresh `BLENDER_USER_RESOURCES` per run. Windowed:

```
$p = Start-Process -PassThru bforartists.exe -ArgumentList '--factory-startup','--window-geometry','50','50','1000','700','--python','scripts\w_redraw.py','--','sky','results\w_redraw_sky.json'
```
