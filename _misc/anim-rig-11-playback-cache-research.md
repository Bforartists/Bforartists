# Playback Cache: Would Caching Speed Up Heavy Character Rigs?

Research note, 19 December 2026. Status: **closed, not pursued**. Task: #7360, in the milestone "Animation and Rigging 2027" (overview #7165).

Companion documents:

- `anim-rig-04-research-and-puppetry.md`: the research track this question belongs to.
- The motion cache of #7176 (onion skins and motion paths), in `_misc/spikes/7176-onion-skin/`. It raised this question.

## 🌍 At a glance

We asked whether Bforartists could play heavy character animation much faster by **caching** it, the way Maya's Cached Playback does: store each frame once, play the stored result, and recompute only what an edit touched. The hope was two or three times the speed with many rigs in a shot, perhaps even rigged crowds. We measured where a played frame spends its time, on test characters and on a production character. **The answer is no, not for us.** The rig is a small part of a played frame, so a cache saves little. The slowest thing we found is posing, which no playback cache helps. And every version of the idea needs a change to Blender's core or to the file, which a soft fork should not carry. The idea is closed. This note keeps the numbers, so nobody has to measure them again.

| | Finding |
|---|---|
| 🦴 | **The rig is cheap in playback.** A production rig with 2,166 bones costs 2.2 to 3.4 ms of a 16 ms frame |
| 🖥️ | **Drawing is about half.** The mesh is rebuilt for the graphics card on every frame |
| 🧊 | **A cache would give 1.3 to 2 times, not 3.** By projection, and only where playback is already fast |
| ✋ | **Posing is the slow part.** About 60 ms per mouse move on the same character, in a simulation. No playback cache touches it |
| 🧱 | **The price is core architecture.** Every version changes the dependency graph, the draw code or the file |
| 🛑 | **Decision: stop.** Left to Blender. Nothing was built |

## 🎨 For artists

### 🤔 Why we looked

A heavy character plays as fast as the computer can work it out. The work is done again for every frame, also when nothing changed since the last loop. Maya solves this with a cache: a blue bar fills in the timeline, and from then on the shot plays from memory. Edit a key, and only that stretch of the bar empties. We wanted to know whether the same idea would make shots with several heavy characters play in real time.

### 🔬 What we found

One played frame has four parts. We measured each on Rain v3.4, a production character from Blender Studio (CC-BY), at her default quality:

| Part of one played frame | Time | Share |
|---|---|---|
| 🦴 The rig: bones, constraints, drivers | about 3.4 ms | 21 % |
| 🧥 Skinning and shape keys | about 2.5 ms | 15 % |
| 🧱 Other modifiers | about 2.5 ms | 16 % |
| 🖥️ Rebuild for the graphics card, and draw | about 7.8 ms | 48 % |
| **Total** | **about 16 ms, 60 frames per second** | |

- 🦴 **The rig is not the cost.** Even with 2,166 bones and 2,788 constraints it is a fifth of the frame.
- 🖥️ **About 40 % of the frame is handing the mesh to the graphics card.** The whole mesh is sent again each frame, although only the positions of its points changed.
- 🔁 **Motion does not matter.** A held pose costs the same as a full-body move. The cost is the structure of the rig.
- 🧊 **A cache would help a little.** Projected, not built: caching the rig saves up to about 3 ms, and only if the whole pose is replaced in one step. Caching the mesh saves about 4 to 5 ms. Both together bring 16 ms down to about 8.5 ms.

### ✋ Where it really is slow

| Situation | Time | What the animator feels |
|---|---|---|
| ▶️ Playback, default quality, Solid view | 16 ms per frame | Smooth |
| ▶️ Playback, Material Preview | 38 to 42 ms | At the limit of 24 frames per second |
| ▶️ Playback, highest quality (subdivided) | 60 ms | 17 frames per second |
| ✋ **Dragging a control** | **60 to 65 ms per mouse move** | Sluggish |
| ✋ Dragging a control, highest quality | 100 to 137 ms | Slow |
| ↩️ **Releasing the mouse, character with library override** | **160 to 180 ms** | A small hitch on every pose |

The dragging and releasing rows were simulated without a window. A playback cache stores frames for playing. It cannot help while a pose is being changed, because the changed pose is new. So it would speed up the part that is already acceptable and leave the slow part as it is.

### 💡 The ideas, and what each would give

| Idea | What it stores | Playback gain on Rain | The catch |
|---|---|---|---|
| 🦴 **Rig cache**, skin stays live | Bone poses, 190 KB per frame | 16 ms to about 13 ms, only if the whole pose is replaced in one step | The dependency graph has no way to skip a rig. That is a core change |
| 🧱 **Cache point in the modifier stack** | The mesh at that level, 0.5 MB per frame | 16 ms to about 12 ms | A new modifier type is something Blender does not know. The file would not come back the same. It also needs a skip inside the stack, a core change |
| 🧊 **Both together** | Both | 16 ms to about 8.5 ms | Both catches |
| 🖥️ **Reuse unchanged mesh data on the graphics card** | Nothing extra | Not measured | A change in the middle of the draw code |
| 🎞️ **Keep graphics card data per frame** | Everything, in video memory | Down to about 1.5 ms in theory, not measured | Needs a lot of video memory. Also a core change |

At the highest quality the subdivision dominates (60 ms). The rig cache and the stack cache leave it untouched: 60 ms becomes about 52 ms.

### 🛑 Why we stop

- 📉 **The gain is small.** 1.3 to 2 times in playback, and nothing in posing. The hope was 2 to 3 times with many rigs.
- 🧱 **The price is architecture.** Skipping a rig, reusing draw data and caching evaluated frames all live in Blender's dependency graph and draw code. Those are the parts Bforartists leaves to Blender, so that the weekly merge stays possible.
- 📄 **Files must stay the same in Blender.** A cache modifier would be saved in the file. Blender does not know it and would drop it on load.
- 🤝 **It is Blender's question to solve.** Blender has had this on its list since 2019 and chose to make evaluation and drawing faster first. If Blender builds a cache, we get it with the merge.

### 👥 And crowds?

Not this way. With more characters the evaluation grows in step: one light test character with every control keyed costs about 1.6 ms, three cost 3.5 ms, five cost 6.4 ms. At five characters evaluation is half of the played frame. So a perfect cache of rig and mesh could at best double the playback speed of such a shot, and the drawing half stays. That is the upper limit, not the two or three times we hoped for. A crowd needs a different technique, for example instances that play a baked animation. That is outside this question.

## 🔧 Technical details

### 🧪 How it was measured

- **Build:** Bforartists 5.3.0 (Blender 5.4.0 Alpha core), release build, headless.
- **Machine:** 16-core desktop processor, 127 GB memory, a high-end graphics card. Other sessions shared it, so minimums are quoted. Medians were often up to two times higher.
- **Evaluation:** `scene.frame_set` over the frame range, mean per repetition, four to nine repetitions.
- **Drawing:** an offscreen viewport draw (`GPUOffScreen.draw_view3d`, Workbench Solid, 960x540, with a one-pixel readback so the graphics card has finished). This is a stand-in for a real window. It leaves out the interface, the buffer swap and other editors.
- **Review:** each part was checked by an independent second pass that re-ran the key measurements and re-read the code and the sources. Its corrections are included here.
- **Not measured:** playback in a real window, a real mouse drag, several subdivided characters, a cache that was actually built.

### 🧍 Test characters (stock Rigify human, 706 bones)

Whole played frame today, and the evaluation inside it:

| Mesh | Played frame | Evaluation |
|---|---|---|
| 25k vertices | about 4 ms | about 1 ms |
| 97k vertices, subdivided | about 10 ms | about 1 ms |
| 384k vertices, subdivided | about 19 ms | about 2 ms |
| 497k vertices, subdivided | about 27 ms | about 2.6 ms |

- The rig alone costs about 0.6 ms as saved, with only 9 animated curves. With all 215 controls keyed: 0.9 to 1.2 ms.
- Drawing the same frame a second time costs about 1 ms. Nearly all the rest is the first draw after a change.
- Finished positions pushed from memory instead of evaluating: 97k vertices 10.6 to 5.6 ms, 497k vertices 29.1 to 20.6 ms, 384k vertices no gain.
- Playing the two heaviest from an Alembic file that stores the subdivided mesh was slower than today (76 and 122 ms). Decoding the file costs more than the rig.
- Memory for positions: 12 bytes per vertex per frame. 497k vertices are 6 MB per frame, so 4.5 GB for three such characters over 250 frames.

Evaluation-heavy variants, built on the 25k character without subdivision:

| Variant | Evaluation | Share of the played frame |
|---|---|---|
| 3 characters | 3.5 ms | 46 % |
| 5 characters | 6.4 ms | 51 % |
| 200 Python drivers, 60 of them on shape keys | 5.3 ms | 64 % |
| Corrective Smooth and a Geometry Nodes deform | 7.3 ms | 68 % |
| Drivers, shape keys, Corrective Smooth and Geometry Nodes together | 14.6 ms | 79 % |

Threads matter: five characters evaluate in 5 ms on 16 threads and in 22 ms on one.

### 🌧️ Production character (Rain v3.4)

- **Rig:** CloudRig, 2,166 bones (392 deform, 303 bendy), 2,788 constraints, 774 drivers, none of them a Python expression. 18 meshes, 40k vertices, 644k at the highest quality.
- **Playback evaluation, default quality:** rig 2.2 to 3.4 ms, rig and skinning 4.2 ms, full stack 7.1 to 7.2 ms. First draw 7.8 ms, repeat draw 1.4 ms.
- **The rig is fully evaluated in these numbers.** All pose matrices, bendy bone segments and drivers were compared with the full scene and are identical.
- **Constraints are a small part.** With every constraint muted the rig still costs 2.1 to 2.3 ms. That remainder is the node graph of the bones itself.
- **Drivers:** all 774 together under 0.5 ms.
- **Local and library override:** identical results and equal playback cost.
- **Threads, played frame at default quality:** 37 ms on one thread, 18 ms on four, 16.5 ms on sixteen.
- **Highest quality:** 60 ms per frame with subdivision on the graphics card, 95 to 100 ms where it has to run on the processor. In a window 17 of the 18 meshes can use the graphics card.
- **Material Preview:** 38 to 42 ms at default quality, about 92 ms at the highest quality and 1920x1080.

Posing and undo, simulated without a window (a control moved through the Python interface, then one dependency graph update):

- **One posing step:** 51 to 55 ms of evaluation, against 7.7 to 8.1 ms for a frame change in the same process.
- **It is a fixed cost.** It stays at 45 to 49 ms with the meshes excluded, with all constraints muted and with no action. The likely cause: on every user edit the evaluated copy of the whole armature is made again (`depsgraph_tag.cc`, the copy-on-evaluation tag).
- **Undo step:** 25 to 39 ms for a local character, 162 to 181 ms with a library override. Every undo step compares all overridden data with the library (`undo_system.cc`).
- These two are the largest costs found. They are a simulation and should be confirmed in a window before anyone relies on them.

Projected playback with a cache (from measured parts, nothing was built):

| Case | Default quality (today 16.5 ms) | Highest quality (today 60 ms) |
|---|---|---|
| Rig cache, whole pose replaced in one step | 13.1 ms | 57 ms |
| Rig cache, as a skip inside each bone | 15.9 ms | 60 ms |
| Mesh cache below the subdivision | about 12 ms | 55 ms |
| Rig and mesh cache | about 8.5 ms | 52 ms |
| Finished mesh in memory (7.7 MB per frame) | not needed | about 40 ms |
| Graphics card data kept per frame | floor about 1.5 ms, not measured | floor about 1.6 ms, not measured |
| Any of these, while posing | no gain | no gain |

A rig cache also has to reproduce what reads the bones: 205 shape key drivers, 29 driven modifier settings and a lattice parented to a bone with hooks. They can run from cached bone matrices, but the skip has to sit inside the pose evaluation and keep those relations, or the corrective shapes and the head lattice freeze.

### 🧭 How one played frame runs

1. The animation timer fires and `screen_animation_step_invoke` picks the frame. Frame dropping and audio sync are decided here.
2. `ED_update_for_newframe` tags the time source and calls `BKE_scene_graph_update_for_newframe_ex`.
3. The `frame_change_pre` handlers run, then the dependency graph evaluation on a thread pool, then sound, then the `frame_change_post` handlers.
4. Per character: the action, the pose, then one geometry node that runs the whole modifier stack.
5. Redraw tags, then the viewport draw: the draw manager validates the mesh batch cache and extracts the buffers.

What that means for a cache:

- **Serial.** Evaluation, then drawing, one frame at a time. Nothing looks ahead for the 3D scene.
- **A new mesh every frame.** A deforming mesh is copied and deformed each frame. Its batch cache starts empty, and the old one is freed with the old mesh. Even an unchanged mesh would be tagged dirty after evaluation (`BKE_object_eval_uber_data`).
- **No positions-only path.** Index buffers are rebuilt every frame although the topology is constant. Only Sculpt Mode has such a path.
- **No skip flag.** The dependency graph schedules a node when it is visible and needs an update. There is no flag to say "not this frame". Modifier nodes are placeholders; the stack runs inside one node.
- **Background filling is unsafe as it stands.** A user edit made while a second graph evaluates is dropped, and the time tag is written without a guard.
- **Stopping playback does not re-evaluate the frame.** A cache would have to force a true evaluation at stop.

### 🪝 Hook points that were weighed

| Hook | Removes | Cost |
|---|---|---|
| Swap in a stored evaluated mesh and keep its batch cache | The mesh evaluation, and the upload if the dirty tag is skipped. The rig still runs unless it is skipped too | Medium change in object evaluation. Video memory without a limit, stale pointers after undo |
| Cache modifier at the end of the stack | Little on its own. The modifiers above it only with a skip inside the stack | Small change without the skip, large with it. Saves nothing of the rig. A new modifier type in the file |
| Per-frame buffers in the draw code | Extraction and upload | Large change in a central file. Many places still need the mesh on the processor |
| One evaluated graph per frame | Everything | Heaviest in memory. Breaks the single active graph model |

Nearest model in our tree for the interface: the compositor playback cache, with a memory limit, a line in the timeline and invalidation on user edits. Nearest model for invalidation: the motion cache of #7176, which compares the edited keys with the previous ones and drops only the frames they change.

### 📚 Prior art

- **Maya Cached Playback** has three modes. The evaluation cache keeps node data in memory. The viewport software cache keeps draw buffers in memory. The viewport hardware cache keeps them in video memory and is the fastest. It fills in the background, outward from the playhead. A key edit invalidates a range around the key, usually up to two keys on each side; a change to an unanimated attribute that affects the animation invalidates everything. Caching is switched off for deforming subdivision surfaces and several dynamics systems. Autodesk suggests keeping total memory use around 60 to 75 %. [Whitepaper](https://damassets.autodesk.net/content/dam/autodesk/www/html/maya-cached-playback/2026/MayaCachedPlaybackWhitePaper.html), [preferences](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Customizing/files/GUID-3CB35662-DB1D-4CF3-9135-E09B973635DE.htm).
- **Disney** reports real-time playback of production rigs from a system that replaces the drawing as well as caching the rig. [Publication](https://disneyanimation.com/publications/achieving-real-time-playback-with-production-rigs).
- **Blender** listed an animation cache as the third step of "Faster Animation Playback" in 2019, after faster evaluation and drawing (step one) and GPU subdivision (step two). The third step never started, and the task was archived in 2024. [blender/blender#68908](https://projects.blender.org/blender/blender/issues/68908). A design task from 2020 compared three approaches and reached no decision. [blender/blender#73481](https://projects.blender.org/blender/blender/issues/73481).
- **Blender's compositor** got a playback cache in June 2026. [blender/blender#159902](https://projects.blender.org/blender/blender/pulls/159902).
- An independent test on a one-million-vertex mesh with a light rig found the same pattern as ours: evaluation was a few milliseconds of a frame of about 290 ms. [Article](https://www.3dredboxstudio.com/blog/three-times-faster-was-four-per-cent).
- No statement was found in which a Blender developer says why the cache was dropped. The record suggests it lost priority to faster evaluation and drawing.

### 🔭 If the question comes back

- ✋ **Measure posing first.** The fixed cost per edit and the undo cost with library overrides are larger than what a rig or mesh cache would save in playback. Both sit in Blender's core and are better reported upstream than patched here.
- 🖥️ **The drawing side is where the time is.** Reusing index buffers while only positions change could help every playback and every pose drag, with no cache and no invalidation. It is also a core change, so it is a proposal for Blender, not a Bforartists patch.
- 🔄 **Watch upstream.** If Blender adds a skip flag to the dependency graph or a positions-only draw path, the numbers in this note say what each would be worth.
