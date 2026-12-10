# Motion View v1: independent review

Reviewer runs: headless only (`bforartists.exe -b --factory-startup`), on copies of the scenes and on new scenes built in the scripts. The code under review was not changed. Patches are in `review\code_patch\`. Timings are indicative, because the machine was shared.

## Verdict

**Not ready as it is. Ready with warnings once the patch set in `review\code_patch\` is applied.**

As shipped, an animator would hit at least three of these in the first ten minutes:

- After a scrub, a key and one Ctrl+Z, Motion View breaks for the rest of the session. A red error shows and the cache goes stale.
- Any click with the Motion Path tool on a path dot inserts keys.
- Dragging a Rigify FK control writes locked channels.
- Opening a file leaves the panel switch on while nothing runs.

Several kinds of edit leave ghosts and paths stale with no sign, and there is no safe fall-back. Examples: a parent empty, a second armature, a Child Of target, a Cycles modifier, a change of interpolation, a prop parented to a bone.

With the patches, the builder's suite passes on the patched copy: T1 to T5, T7 and T8, 0 failed. T6 could not run at the end (see "Environment"). Every stale case I built is then caught.

## Findings, most severe first

Each finding says MUST or nice, then the place in the code, the numbers, and the patch status.

1. **MUST: undo kills the runtime.** `mv_runtime.py:275-281`, plus `PoseCache.scene`.
   - Memfile undo frees a changed Scene. The cache keeps the dead reference, so every later fill raises `ReferenceError` (`mv_cache.py:631`).
   - Sequence: fill, scrub 26 to 30, key at 30, Ctrl+Z. Result: "Motion View error" in the viewport, 900 timer errors in about 3 minutes of ticks, and a cache 0.52 m off after the next key.
   - The builder's undo test missed this because it builds a fresh cache.
   - Evidence: `out\r2b_undo.json`. Fixed: `out\r2b_undo_patched.json` shows 0 errors and 0.0 against direct evaluation after undo, redo and a new key.
   - Patched: `on_undo` points the cache at the current scene again, and `enable()` guards against a dead scene.
2. **MUST: accidental breakdowns.** `mv_ops.py:204-229`.
   - The drag writes on the first MOUSEMOVE. There is no drag threshold.
   - A click on a plain dot with 0-2 px of jitter inserts 3 keys. The pose at the next frame shifts 0.84 mm.
   - On a tip path, 1 mm of jitter creates 4 rotation curves with 9 hold keys each, and moves the next frame by 6 mm.
   - A click on a key square that moves nothing still pushes an undo step.
   - Evidence: `out\r6_ops.json`. Patched: moves inside the user's drag threshold are ignored, and a release without a real move returns CANCELLED (0 keys, no undo step). `GRAB_CURSOR` is dropped, because the code uses absolute mouse positions and would jump when the cursor wraps.
3. **MUST: locked, constrained and driven bones are written.** `mv_manip.py:352-376`.
   - A location drag on a bone with x and z locked wrote all three channels: 520 mm off.
   - Dragging a bone under IK, Copy Rotation or a driver writes 3-6 keys that do nothing. The point moves 0-2.7 mm and the aim is wrong by 10-32 degrees.
   - 2-bone aim on Rigify FK chains rotated the MCH/ORG parents, not the FK controls.
   - Evidence: `out\r6_manip.json`, `r6p_rigify_refusal.json`. Patched: `DragSession.refusal()` is called in invoke and reports the reason. The launcher's default pins on Rigify (hand_ik tips, torso) stay draggable.
4. **MUST: object paths with a parent or constraint jump by metres.** `mv_manip.py:378-397`.
   - The code uses the parent's matrix at the playhead.

     | Object | Error |
     |---|---|
     | Camera with an animated parent, key 40, playhead 12 | 1.80 m |
     | Object parented to a bone | 5.3 m |
     | Object with Child Of | 3.15 m |

   - `TRY_ME.md` calls this an approximation.
   - Patched: the parent is taken at the key frame (camera and plain objects: 0.0 mm). Bone parents and constraints are refused, except rotation-only constraints such as a Track To camera.
5. **MUST: stale ghosts and paths with no sign, and no safe fall-back.** `mv_cache.py:94-162`, `549-598`.
   - Scene built by `scripts\r1_deps.py`: a scaled and rotated armature parented to an animated empty, IK with a pole, Copy Rotation, a keyed constraint influence, drivers, an NLA strip, a second armature, a bone-parented prop, Child Of, and a camera with a parent and Track To.
   - The first fill is exact everywhere: 0.0 on bones, objects and the mesh.
   - Stale after an edit (cache marked valid but wrong):

     | Edit | Stale result |
     |---|---|
     | Interpolation change only | hand 12 frames, 0.45 m; ghost mesh 0.21 m |
     | Key on the armature's parent empty | all 18 bones, 39 frames, 1.0 m; ghosts and camera too |
     | Key on the second armature | xarm, 2.66 |
     | Key on the Child Of target | Follower path, 3.0 m |
     | Middle key under a Cycles modifier | 27 frames outside the span, 1.0 m |
     | Any key on the arm | path of the prop parented to the hand: 0.39-0.83 m, never refilled |

   - Fine as built: key value, move, insert and delete, handle, Bezier to Linear, extrapolation, armature object key, keyed constraint influence, IK target, driver inputs (bone transform and bone property), mute, Noise modifier.
   - NLA strip moves and unkeyed custom properties that feed drivers are caught by accident. The changed original value of the driven channel at the playhead triggers the static snapshot.
   - Patched (`out\r1_deps_patched.log`):
     - interpolation and easing are now part of the key snapshot;
     - extrapolation and f-curve modifiers dirty the whole channel;
     - an NLA signature dirties the whole object;
     - a dependency fall-back watches parents, constraint and driver targets and other armatures, and dirties the dependent item whole.
   - Result: **0 stale in all 22 edits**, every refill 0.0 against direct evaluation. The builder's T2 exact spans still pass on its three scenes.
6. **MUST (for a hands-on with anything but the shipped scenes): ghosts cut by floors and walls.** `mv_draw.py:254` and the shader at `:37`.
   - A fixed clip-space bias of 0.0006 means metres at clip start 0.01. A ghost needs 0.8 m (at 5 m) or more than 3.2 m (at 10 m) in front of a surface to show.
   - Over a floor, only 34% of ghost pixels survive. Pictures: `pictures\r3_floor_addon.png`, then `r3p_floor.png` with the patch.
   - Patched: a per-view bias of about 1 cm at the character keeps 99.7% of ghost pixels. A ghost that coincides with the mesh still adds no tint.
   - Pixel truth is otherwise fine (`out\r3_pixels.json`): ghosts land within 1 px of their projected place, blue and orange are right, alpha 0.449/0.310/0.176 against 0.45/0.315/0.18, the depth test against an occluder is right, and the shader compiles.
7. **MUST: endless refill with a topology-changing modifier.** `mv_cache.py:704-707`.
   - With a Build modifier after the armature modifier: 2201 frames filled for a 250-frame window, pending never reaches 0, the hidden scene stays in the scene list for good, and a tick runs every 20 ms forever.
   - Patched: frames with a different vertex count are skipped. Result: 256 filled, pending 0, hidden scene gone (`out\r3_stress_patched.log`).
8. **MUST: switch on, nothing running after a file load.** `mv_runtime.py:299-312`.
   - `on_load_pre` disables the runtime, but `wm.motion_view.enabled` stays True. The panel says on, and no handler, timer or drawing runs. Measured headless, where the WM is kept.
   - Patched: `on_load_post` switches the runtime back on.
9. **MUST: other add-ons' handlers see the hidden scene and can write into the user's data.** `mv_cache.py:337-356`.
   - Per fill burst: 1-2 `frame_change_pre/post` calls and one `depsgraph_update_post` per filled frame (47-52 per 48 frames), all with `_MV_hidden`.
   - A simulated frame handler that writes an object's scale left the user's Ball at the frame-19 value while the user was on frame 25 (`out\r2_runtime.json`, first run). Which frame wins depends on where the burst starts.
   - This is harmless with `--factory-startup` and no add-ons, but not in a real setup.
   - Patched: these four handler lists are muted during a hidden fill, then restored in order, keeping anything added meanwhile. Result: 0 foreign calls, Ball correct (`out\r2_runtime_patched.json`).
10. **MUST (small): Bake leaves Pose Mode.** `mv_paths.py:343-366`. The camera path is on by default, so Bake always ends in Object Mode. Patched: the mode, active object and selection are restored.
11. **Nice: filling continues during a modal transform.** `mv_runtime.py:226-228`.
    - With updates arriving every tick, 48 frames were filled and the hidden scene was linked mid-transform.
    - Patched: the tick waits until updates have been quiet for 120 ms. Result: 0 frames filled during the emulated modal.
12. **Nice: driven or NLA channels re-dirty after every scrub.** `static_snapshot`, `mv_cache.py:110-133`.
    - Their original values follow the playhead. On the dependency scene, every frame change plus any armature update refills the 40-frame window for 3 bones plus all ghost meshes: 6 ms here, but 24 ms per ghost frame on a 200k mesh.
    - Rigify scene: 0. Biped: 0.
    - Fix later: leave driven and NLA-animated channels out of the static snapshot, and snapshot ID properties instead.
13. **Nice: heavy meshes are not protected** (`out\r3_heavy_*.json`).

    | | 50k vertices | 200k vertices |
    |---|---|---|
    | Bones-only frame fill | 0.27 ms | 0.96 ms (meshes are linked into the hidden scene even when only bones are needed: 30x) |
    | Ghost frame | 5.2 ms | 23.6 ms |
    | Worst slice | 27 ms | 97 ms |
    | First draw of 6 ghosts | 49 ms | 205 ms (`vertex_shade` 28 ms each) |

    - There is no vertex cap, and the 25 ms slice budget is checked only after a whole frame.
    - Usable up to about 50k. A 200k character will hitch on every edit and drag.
14. **Nice: ortho ticks are too long.** `mv_draw.py:443`. In ortho they grow with view depth: 10/50/200 px at 2/10/40 m, against the target of 5 px. The launcher starts in an ortho side view. Patched: 5.0 px.
15. **Nice: Overlays off is ignored**, and so are Local View and clipping (`mv_draw.py:399-417`). Patched for Overlays only.
16. **Nice: one view direction is shared by all regions** (`mv_draw.py:290`). With two 3D views or quad view, every path is rebuilt on every redraw: about 3 ms per region at 6 paths. Not patched.
17. **Nice: Take over reaches only the 3D views in open windows** (`mv_paths.py:304-312`). It hid 1 of the 8 views in the factory file. Other workspaces show double paths, and an autosave skips `save_pre`. Keep it off for the hands-on (it is off by default).
18. **Nice: other small issues.**
    - Ghosts silently dropped by the budget: with 8 MB and 24 ghosts wanted, 13 are kept and the panel still says "up to date".
    - Register twice raises `ValueError`.
    - Sizes and hit radii ignore UI scale (16/10 px, raw point sizes).
    - Within about 15 frames of a key on a dense path, the key always wins the click (4 px bonus, `mv_ops.py:198`).
    - Rotation-only object keys draw key squares on a location path (`mv_cache.py:768`).
    - The first `refresh_targets` runs before `set_window`, so no ghosts for up to 0.25 s after switching on.
    - "Keys are written with Auto Key off" is only in a panel that is closed by default.

What the builder claimed and I confirm:

- Paths equal Blender's own, heads and tails, to 1e-6 m, on all the hard cases (`out\r6_paths.json`).
- Speed and jitter match a hand computation.
- Cancel is exact, and only the dragged bone's channels change.
- Location, Euler, quaternion and axis-angle drags are exact.
- Retime keeps values.
- Unkeyed edits survive a fill, on keyed and on unkeyed channels.
- Playhead, selection, active object and mode are unchanged.
- `is_dirty` is not set, and Auto Key adds no key.
- Playback fills nothing.
- Saving mid-fill writes no hidden scene, and unregistering mid-fill leaves nothing behind.
- An undo push with the hidden scene alive is swept on undo.
- Settings sync works both ways with no loop.
- A file reopened without the add-on has no leftovers and the baked paths are present.
- Off = no handler, timer or drawing.
- The launcher dry run is fine for all four modes, and the defaults are set (T7 passes).

## Patches to apply before hand-over

Diff: `review\code_patch\motion_view_review.diff` (305 changed lines, CRLF kept). Files: `review\code_patch\v1\code\motion_view\`. Every hunk is marked `# REVIEW:`.

| File | What |
|---|---|
| `mv_runtime.py` | Undo re-points the scene (1), `enable()` guards a dead scene, the runtime switches back on after load (8), no fill while updates arrive (11) |
| `mv_cache.py` | Interpolation, easing, extrapolation, f-curve modifiers and NLA in the snapshot; dependency fall-back (5); skip frames whose vertex count differs (7); mute foreign handlers during a hidden fill (9) |
| `mv_ops.py` | Drag threshold, CANCELLED when nothing moved, no `GRAB_CURSOR`, refusal message before any write (2, 3) |
| `mv_manip.py` | `refusal()`: locks, constraints, IK chain, drivers, bone or vertex parents; object parent at the key frame (3, 4) |
| `mv_paths.py` | Bake restores mode, active object and selection (10) |
| `mv_draw.py` | Per-view depth bias (6), ortho tick length (14), Overlays off (15) |

Proof:

- My scripts against the patched copy, with `MV_CODE` pointing at it: `out\*_patched*`, `r3p_*`, `r6p_*`.
- `tests\run_all.sh` on the patched copy (`review\code_patch\v1\tests\out\SUMMARY.txt`): T1 x3, T2 x3, T3 x2, T4 x2, T5 x2, T7 x3, T8 x2, **0 failed**. T3 was rerun after I created the `tmp\` folder that the copy was missing.
- T6 crashed in `nvoglv64.dll` for the patched **and the original** copy. A bare `gpu.init(); GPUOffScreen(64,64)` crashes too (see "Environment").
- The draw patch was proven earlier by the r3p offscreen runs: same pixels, alphas and depth results as before, plus the fixes.

## Recommendations on the open questions

- **Ghosts on keys as the default:** yes. The walk is keyed every 6 frames, so 3 before and 3 after reads well. Switch to "every N" automatically when keys are denser than 3 frames apart (mocap), or the ghosts pile up on the current pose.
- **Aim or 2-bone aim for tips:** keep aim as the default and 2-bone on Alt. Aim is predictable and refused less often. 2-bone on Rigify FK hits MCH/ORG parents and is now refused.
- **Breakdown by plain drag:** keep it, now behind the drag threshold. If the hands-on still shows accidental keys, require Ctrl.
- **Write keys with Auto Key off:** yes for editing an existing key, since that is an explicit tool. Say it in the tool header (`MV_TOOL_pose.draw_settings`), not only in a closed panel.
- **Pendulum tie-break (nearest the playhead):** keep it. Reduce the key bonus from 4 px to 2 px, or apply it only within the key's radius, so dense paths can pick plain frames near a key.
- **Cuts:**
  - Drop the "Move the playhead" filling method from the UI. It wipes unkeyed edits.
  - Hide Take over until it has been tried in a real window.
  - Keep Bake.
  - Do not offer `-Blend` with production files yet. Heavy meshes, topology modifiers and add-ons with handlers are untested on screen.

**Five questions the hands-on must answer**

1. After editing keys in the Graph Editor or Dope Sheet, or after Ctrl+Z, do the paths and ghosts follow within a moment, and did anything ever look stale?
2. Ghosts on keys, 3 and 3, solid: helpful or cluttered? Which count and which style?
3. Dragging a key square: does the pose do what you expected? Are the refusal messages clear? Aim or 2-bone as the default?
4. Breakdown by dragging a dot, and Shift-drag retime: useful or accidental, and discoverable?
5. Any lag, flicker, or pose change you did not ask for while scrubbing, playing, transforming or undoing?

## Not tested

- Anything in a real window: the modal drag with real events, the tool keymap against the BFA keymap and the default tools, the sidebar, the cursor, Take over on real overlays, the timer cadence, playback, flicker, UI scale on screen, region and view matrices in quad view, camera view and Local View, multiple windows.
- Heavy production rigs with animation.
- Edit-mode mesh changes (the mesh cache is not invalidated by a shape edit, from reading the code).
- Autosave content (from code reading only).

## Environment (affects the reviewer's last runs, not the code)

- **The system drive is full (0 GB free).** `<temp>\quit.blend` is 4.4 GB, written at 09:35:12. Bforartists writes quit.blend only from a UI session, never in `-b`, so it is not from this review. I did not delete it.
- Since then, headless GPU offscreen crashes in `nvoglv64.dll` even without the add-on. Stdout capture also failed once with "No space left on device".

## Files

- Scripts: `review\scripts\`
  - `r1_deps.py`, `scene_dep.py`, `r1b_scrub.py`: dependencies and invalidation.
  - `r2_runtime.py`, `r2b_undo.py`: user scene, handlers, undo, save, unregister.
  - `r3_*.py`: pixels, bias, heavy mesh, stress.
  - `r6_*.py`: paths, manipulation, operator, file, hit test.
  - `rcommon.py`: shared helpers.
- Raw output: `review\out\`.
- Pictures: `review\pictures\`
  - `r3_ghosts_known_places.png`, `r3_ghosts_depth_walls.png`
  - `r3_floor_addon.png` (before), `r3p_floor.png` (after)
  - `r3_heavy_ghosts.png`, `r3_tentacle_wall_front.png`
- Patch: `review\code_patch\motion_view_review.diff`, plus the full patched copy in `review\code_patch\v1\`.
