# Task #7181: licence and quality of the mesh2motion content

Date of the check: 2026-12-06. Checked by running scripts on the downloaded files. Nothing from the downloads was executed.

## Headline answer

**Qualified yes, for a small opt-in starter library. Not a blind yes.**

- The author of mesh2motion (Scott Petrovic) states, in several places, that the rigs, animations and models are CC0. The two repositories carry a CC0 notice.
- That statement is a claim, not proof. No clip or rig has its own licence line. Provenance is only partly recorded.
- The **blanket CC0 is wrong for some parts of the repositories**. Some models are CC-BY or CC-SA, and the Blender add-on is GPL. Those must stay out.
- No Mixamo content, no Sketchfab content and no KayKit animations were found in the shipped clips. The author wrote in issue 119 that he decided not to add KayKit animations.
- Quality: **286 of 342 clips pass my automatic checks** (17.7 MB). 56 clips are flagged. Some flags are harmless (see the list).
- **The GLB clips cannot be read by our current build.** They use meshopt compression and `bf_intern_meshopt_bridge.dll` is missing from the build folder. I decoded them with a separate tool for the checks. Shipping them needs either that DLL or a re-export.

Recommended seed (if the maintainer agrees to the risk): the 89 accepted clips with clear provenance (5.7 MB), meaning 73 tagged Quaternius clips and 16 clips the author captured himself with a Sony mocopi suit, plus the 9 plain deform skeletons (142 KB). The rest can follow after the open risks below are cleared.

## 1. What was checked

| Item | Value |
|---|---|
| App repository | https://github.com/Mesh2Motion/mesh2motion-app (the older address `scottpetrovic/mesh2motion-app` redirects here) |
| App commit | `342da14956893dab0d2a4687588c2ce09f423e01`, dated 2026-11-29 |
| App size on disk | 79 MB files, 42 MB `.git` (shallow). Shipped GLB assets are in `static/assets` (75 MB) |
| Assets repository | https://github.com/Mesh2Motion/mesh2motion-assets |
| Assets commit | `5f5b23426cca0de00093cd6ac81797cf95644278`, dated 2026-11-24 |
| Assets size on disk | 494 MB files, 256 MB `.git` (shallow). 443 `.blend`, 15 `.bvh` |
| Git LFS | Neither repository uses LFS. No pointer files. |
| Other repositories seen (not cloned) | `mesh2motion-web` (marketing site), `mesh2motion-desktop`, `mesh2motion-godot`, `mesh2motion-funding` |
| Where the files are | `C:\3D_Stuff\bfa_spikes\7181-mesh2motion\src\<repo>\` |
| Tools | Bforartists 5.4 alpha build `eee8ff2b189a`, background mode, factory startup, autoexec off. GLB import through the glTF importer. |

How the clips were read: the shipped GLB clips in `mesh2motion-app/static/assets/` use `EXT_meshopt_compression`. The build here refuses them ("Meshopt decoder library not found"). I decoded all 448 GLB files with a small Node script (`scripts/node_tools/decode.mjs`, using the public npm packages `@gltf-transform/*` and `meshoptimizer`) into `decoded/`. The decode only removes the compression. Then Blender read them. The "Corrupt .blend file" bug did not show up: all 11 `.blend` files I opened (the 10 `rig-*.blend` files and one animation file, `animation-human-walk.blend`) opened normally.

Clip numbers come from the shipped GLB files, not from the source `.blend` files. The source animation `.blend` files are library overrides of `rigs/rig-<name>.blend` with a broken absolute path (`C:\git\mesh2motion-assets\...`). They open, but the rig is missing, so they are not a clean source for us.

## 2. Licence findings

### What the two repositories say

- Assets repository `LICENSE` (121 lines): the full CC0 1.0 legal code for the whole repository. GitHub reports `CC0-1.0`.
- Assets repository `README.md`: **no licence sentence at all.**
- App repository `LICENSE-CC0.MD` (3 lines): "All 3d models, blend files, rigs, animations / CC0 1.0 Universal ..." A short notice, not the legal text.
- App repository `LICENSE-MIT.MD` line 1: "All the code and software is licensed under MIT". Copyright (c) 2025 Scott Petrovic.
- App repository `README.md` line 59: "The code and platform are all licensed under the very permissive MIT license. The art assets (3d models, rigs, animations) are all licensed under CC0."
- GitHub reports the app licence as `NOASSERTION` because two licence files exist. **The code licence (MIT) differs from the asset licence (CC0).** MIT needs the notice kept. CC0 needs nothing. We would only take assets.

### Table per asset group

| Asset group | Licence that covers it | Where it says so | What weakens it |
|---|---|---|---|
| 9 deform skeletons (`<rig>/skeleton.glb`), human, fox, horse, bird, dragon, kaiju, shark, snake, spider | CC0 by the blanket statement only | app `README.md:59`, `LICENSE-CC0.MD:1-3`, assets `LICENSE` | No per-file statement. The GLB has no `copyright` field (generator line only: glTF-Transform 4.5.1). The human skeleton uses "the new Quaternius format" (assets commit 2026-01-25), and the credits page lists Quaternius for the "Base human model, rig, animations, and props" (`src/lib/Generators.ts:28`). The Quaternius part is CC0 only if Quaternius's own statement holds (see next rows). The other 8 skeletons are described in commits as built by the author. Bone names are not copyrightable material in any case I know of, but I did not take legal advice. |
| Human clips tagged `quaternius` (87 clips) | CC0 by Quaternius, one step removed | App manifest tag `quaternius` per clip. `CC0-packs/Quaternius/License.txt:5-8` states CC0 1.0 for "Models by @Quaternius". Assets issue 2 comment: "I just added a number of animations from the new Quaternius animation pack 2". Commit 2026-01-24: "Bring in a combined Quaternius human rig and combine both packs". | The Quaternius animation pack licence text itself is **not in either repository**. The only Quaternius licence file belongs to the "Modular Character Outfits" pack. I did not check quaternius.com. Some tagged clips were edited by the author (commit 2026-06-26 "Fix knockback animation from Quaternius that I messed up"). The tag is the author's own claim. |
| Human clips with no tag (147 clips) | CC0 by the blanket statement only | `README.md:59`, `LICENSE` | **No per-file provenance.** The assets issue 2 checklist ("Hanging on ledge", "Backflip", "Greeting", ...) and commits suggest the author made most of them, but 181 of 182 assets commits are the author's and one external pull request (number 6, "added walk and sprint animation with root motion", user gamephiledev) was merged. Those two files are no longer in the tree, but the current untagged clips could still contain converted work. I cannot prove who made each one. |
| Human motion capture clips (16 clips) | CC0 by the blanket statement | tag `motion-capture`. Raw `.bvh` files in `motion-capture/raw captures/` (15 files). Commits 2026-09-12 to 2026-09-24: "start testing out mocopi motion capture rig/process". | Captured by the author with a Sony mocopi suit, from the commit history. No statement that the performer is the author. The retarget add-on is GPL (see the last row). One clip (`Golf_idle`) has no matching raw `.bvh` that I checked by name. |
| Creature clips (bird 9, dragon 12, fox 21, horse 14, kaiju 10, shark 7, snake 8, spider 11) | CC0 by the blanket statement | `README.md:59`, `LICENSE` | Commit messages describe hand-animating them ("Add more horse animations", "better bird animation keys"). No per-file statement. |
| Models (`model.glb`, `variations/*.glb`) | Mixed. **Not all CC0.** | `src/lib/RigConfig.ts:46-49` and `:63`; default CC0 at `RigConfig.ts:154`; `interfaces/VariationSettings.ts:3,7-8` | Sophia: CC-SA 4.0 (Tysan Tan). Jay, Sintel, Bunny: CC-BY (Blender Studio). Carrot (the fox variation `cat`): CC-BY (David Revoy). **Every model without an entry is shown as CC0 by default in code** (`license: settings?.license ?? 'CC0'`), so the label is a default, not a check. Models credited to Quaternius, Kenney.nl and elbolilloduro carry only the default CC0 label (for the PSX pack, `CC0-packs/psx-lowpoly/source.txt` says "under the CC0 license" and points to itch.io). For fox, horse, dragon, dog, panda and other models in `3d-models/` I found **no source recorded**. The CC-SA folder is `3d-models/CC-SA/`. The blanket CC0 `LICENSE` of the assets repository includes this folder, so the blanket statement is wrong for it. |
| Props (48 GLB) | CC0 by KayKit and Quaternius | `props/README.md:7-16`: "These props are not original Mesh2Motion artwork", CC0 1.0 | KayKit asked on his Discord that people do not ship "extra assets from my packs" in an asset tool (quoted in app issue 119). The KayKit rows are not part of what we would take. |
| Source `.blend` files and textures | CC0 by the blanket statement | `LICENSE` | Same limits as the groups above. For the textures `Dog.png`, `T-Rex.png`, `DragonTexture.png`, `sophia.png`, `CarrotTexture.png` and `rabbit.png` I found no source recorded. |
| Third-party packs inside the assets repository | CC0 per pack | `CC0-packs/Quaternius/License.txt`, `CC0-packs/psx-lowpoly/source.txt`; `Kaykit/` has **no licence file** | KayKit files are in the repository without a licence file (the app issue 119 text is the only evidence). |
| Blender add-on for mocopi retargeting (`motion-capture/blender-plugin`) | **GPL-3.0-or-later**, with LGPL-3 code ported from Rokoko | `blender_manifest.toml:11`, `NOTICE.md` | Not CC0, although the blanket `LICENSE` suggests it. We would not take it. |
| Mixamo | Not used for any shipped asset I found | grep of text files for "mixamo": only the app's importer, exporter and bone-name mapper code | The app can import and export Mixamo bone names. I did not find Mixamo clips. `.blend` files may be compressed, so my text search of them is weak. |

Repository history and issues: I searched issues for "licen", "CC0", "attribution", "copyright" in both repositories. Relevant results: app issue 36 ("Show attributions for animations in app", closed, resolved with a global credits dialog), app issue 119 (KayKit, closed without adding the clips), app issue 138 (PSX pack, closed, added). No dispute about the licence was found. I only read the issues I list.

## 3. Quality findings

### Method and limits

- Clips were read at their own frame rate (24, 30 or 60 fps from the manifest). Poses were sampled on every frame. The GLB files are not "baked every frame": an export cleanup removed repeated keys (curves have 1 to N keys, fewer than the frame count). The pose on each frame is still correct by interpolation. All clips key every bone.
- **Pop** = the largest rotation change of any bone between two frames. Over 130 degrees in one frame, or over 60 degrees and more than six times the clip's typical step, is flagged. Fast kicks and spins can be legitimate. Treat these flags as "look at it".
- **Loop** = difference between first and last frame. For clips marked as loops in the manifest, it is flagged when the worst bone differs by more than 8 degrees and by more than twice the clip's typical frame step (a loop without a duplicated end frame legitimately differs by one step). The hip height difference is flagged above 2 cm.
- **Root motion or in place** = horizontal hip travel from first to last frame. In place clips travelling over 0.5 m (or loops over 0.1 m) are flagged.
- **Foot sliding (rough)**: for walk and run style clips only. I took the foot/ball/toe bones. A foot counts as planted when it is within 3 cm of the lowest foot height of the whole clip. For planted frame pairs I took the horizontal foot movement per frame. In place clips legitimately move all planted feet at the same treadmill speed, so I subtracted the median planted-foot velocity and report the mean left-over in mm per frame. Flagged above 20 mm per frame. This is crude. It has no ground model and no real contact data.
- Rest pose and bone checks come from `skeleton.glb`. Bone **roll** was not checked: the glTF importer recomputes bone orientation, so the original roll is not in the GLB. Rest pose was classified for the human only (T-pose, upper arms 0.3 degrees below horizontal on both sides). The animal rest poses were not classified.
- Raw numbers: `clips_all.json`, `clips_all.csv`, `rigs_raw.json`, `results/blends_rigs.json`, `summary_groups.json`.

### Table per rig

All 9 skeletons are plain deform skeletons in the GLB: one root bone named `root`, no constraints, no controls. Scale is 1 and metres. The source `.blend` rigs have control rigs on top (last column).

| Rig | Bones (deform GLB) | Roots | Depth | Mirrored L/R | Centre | Worst mirror error | Skeleton height or span (m) | Model height (m) | Source control rig (bones / constraints / drivers) | Skeleton + model file size |
|---|---|---|---|---|---|---|---|---|---|---|
| human | 66 | 1 (root) | 12 | 58 | 8 | 0.0 mm | 1.708 tall, 1.99 long/wide | 1.83 | 147 / 80 / 18 | 19 KB + 532 KB |
| fox | 53 | 1 (root) | 11 | 32 | 21 | 0.0 mm | 1.762 tall, 3.85 long/wide | 1.694 | 115 / 59 / 0 | 15 KB + 118 KB |
| horse | 56 | 1 (root) | 12 | 34 | 22 | 0.0 mm | 2.059 tall, 3.57 long/wide | 2.035 | 66 / 10 / 0 | 16 KB + 220 KB |
| bird | 55 | 1 (root) | 10 | 40 | 15 | 1.6 mm | 0.69 tall, 3.32 long/wide | 0.719 | 114 / 77 / 18 | 16 KB + 128 KB |
| dragon | 99 | 1 (root) | 10 | 78 | 21 | 0.0 mm | 1.507 tall, 9.60 long/wide | 1.309 | 165 / 96 / 42 | 28 KB + 333 KB |
| kaiju | 58 | 1 (root) | 11 | 38 | 20 | 0.0 mm | 2.002 tall, 4.69 long/wide | 2.101 | 124 / 63 / 0 | 16 KB + 157 KB |
| shark | 33 | 1 (root) | 10 | 16 | 17 | 0.0 mm | 1.23 tall, 6.10 long/wide | 2.013 | 33 / 0 / 0 | 10 KB + 243 KB |
| snake | 28 | 1 (root) | 23 | 0 | 28 | 0.0 mm | 0.198 tall, 4.19 long/wide | 0.217 | 38 / 23 / 0 | 8 KB + 93 KB |
| spider | 56 | 1 (root) | 8 | 46 | 10 | 0.0 mm | 0.676 tall, 3.87 long/wide | 0.744 | 75 / 20 / 0 | 16 KB + 80 KB |

Reading the table:

- Human: 66 bones with fingers, T-pose, names `pelvis`, `spine_01..03`, `clavicle_l`, `upperarm_l`, `thigh_l`, `ball_l`. Mirror error 0.0 mm. Its source rig has 147 bones, 80 constraints and 18 drivers.
- Naming is not one scheme. Human uses `pelvis`; the animals use `hips`; shark uses `pelvis`. Side suffix is `_l/_r` almost everywhere, but **bird uses `_L/_R`, and CamelCase legs (`UpperLeg_L`, `Toes_L`)**. Spider has 8 legs with names `leg_a_1_l` to `leg_d_3_r`. Bird has 1.6 mm mirror error.
- Snake is a 28 bone chain with depth 23. No left/right.
- The "skeleton height" is a bounding box of heads and tails, so it is only a rough size. Dragon spans 9.6 m wing to wing against a 1.3 m high model.
- Models in the `model.glb` files: 1 mesh, 1 material, a colour palette texture, 1,200 to 13,800 polygons. Shark has 2 meshes.

### Table per clip set

| Clip set | Clips | Size | Loop flagged (manifest) | Root motion flagged | Keyed bones (all bones keyed) | Median of worst frame step | Clean | Not accepted |
|---|---|---|---|---|---|---|---|---|
| bird | 9 | 0.47 MB | 5 | 0 | 9/9 | 24 deg | 8 (0.42 MB) | 1 |
| dragon | 12 | 1.16 MB | 5 | 0 | 12/12 | 17 deg | 11 (1.05 MB) | 1 |
| fox | 21 | 1.13 MB | 9 | 0 | 21/21 | 23 deg | 16 (0.84 MB) | 5 |
| horse | 14 | 0.81 MB | 0 | 0 | 14/14 | 35 deg | 10 (0.58 MB) | 4 |
| human, untagged (author-made or unrecorded) | 147 | 9.30 MB | 47 | 6 | 147/147 | 28 deg | 121 (7.63 MB) | 26 |
| human, tagged quaternius | 87 | 5.51 MB | 36 | 7 | 87/87 | 19 deg | 73 (4.62 MB) | 14 |
| human, author mocopi capture | 16 | 1.12 MB | 0 | 0 | 16/16 | 11 deg | 16 (1.12 MB) | 0 |
| kaiju | 10 | 0.64 MB | 0 | 1 | 10/10 | 10 deg | 8 (0.51 MB) | 2 |
| shark | 7 | 0.22 MB | 2 | 0 | 7/7 | 1 deg | 6 (0.19 MB) | 1 |
| snake | 8 | 0.24 MB | 0 | 0 | 8/8 | 21 deg | 8 (0.24 MB) | 0 |
| spider | 11 | 0.59 MB | 0 | 0 | 11/11 | 17 deg | 9 (0.49 MB) | 2 |

Findings across all 342 clips:

- Every clip keys every bone of its skeleton (66 for human). The rest pose in each clip matches `skeleton.glb` to within 0.0 mm.
- Manifest frame counts for 60 fps motion capture clips are at 60 fps while the manifest `duration` is correct. The importer at 24 fps gives fewer frames. My table uses the clip's own frame rate.
- Human clips: 83 loops, 13 root motion clips (named `_RM`). Mocap clips are clean on pops (largest step 48.6 degrees, `Golf_Drive`) and ground contact (lowest foot 0.003 to 0.018 m above the plane, one at -0.005 m).
- Quaternius-tagged clips: 73 of 87 pass. Failures are short fast attacks and a few feet-under-ground poses (see list).
- Creature clips: the walks and trots are the weakest. Bird Walk, fox Walk and Trot, horse Trot and Walk, spider Walk slide by 22 to 47 mm per frame in my rough measure. Compare the human Walk at 3.8 mm.
- Shark Rest Pose is a single-frame clip. It fails my frame check only because the manifest says 36 frames. It is harmless.

### Clips not accepted (56 clips)

Reasons are my automatic flags. Some are harmless in context: "hips drift" on Death or Land clips (the body falls), "foot below ground" on swim, hang, climb and fall clips (there is no ground), and speed spikes on fast attacks. They are listed so a person can look. They are **not accepted** until someone has.

| Rig | Clip | Frames at fps | Why not accepted |
|---|---|---|---|
| bird | Walk | 11 at 24 | foot slide mean 30.33mm/f |
| dragon | Take_Off | 81 at 24 | pop 170.5deg back_foot_r@34 |
| fox | Flip | 89 at 24 | spike 95.0deg ratio 7.5 back_leg_upper_l@67 |
| fox | Jump | 52 at 24 | spike 104.5deg ratio 6.7 front_leg_lower_l@10 |
| fox | Shake_Off | 90 at 24 | spike 78.3deg ratio 11.6 ear_2_r@53 |
| fox | Trot | 16 at 24 | foot slide mean 26.75mm/f |
| fox | Walk | 23 at 24 | foot slide mean 27.21mm/f |
| horse | Death | 46 at 30 | hips drift 0.9123m although flagged in place |
| horse | lay_to_idle | 81 at 30 | hips drift 0.6728m although flagged in place |
| horse | Trot | 21 at 30 | foot slide mean 47.19mm/f |
| horse | Walk | 29 at 30 | foot slide mean 21.78mm/f |
| human | Drumming | 97 at 24 | spike 76.3deg ratio 12.7 hand_r@91; loop rot gap 102.5deg hand_r |
| human | Throw Object | 45 at 24 | spike 89.7deg ratio 18.1 hand_l@11 |
| human | Attack_Jump | 59 at 24 | spike 85.0deg ratio 9.1 lowerarm_r@27 |
| human | Polearm_Run | 20 at 24 | foot slide mean 29.29mm/f |
| human | Sword_Attack_Air_Vertical | 117 at 24 | pop 167.5deg foot_r@24 |
| human | Sword_Dash_RM | 39 at 24 | spike 70.7deg ratio 9.0 upperarm_r@8 |
| human | Sword_Regular_A_Rec | 23 at 24 | foot below ground -0.0925m |
| human | Sword_Regular_B_Rec | 24 at 24 | foot below ground -0.11m |
| human | Sword_Regular_B | 14 at 24 | pop 141.3deg pelvis@13 |
| human | Sword_Regular_Combo | 72 at 24 | spike 111.1deg ratio 8.2 pelvis@69 |
| human | Pistol_Reload | 61 at 24 | spike 83.1deg ratio 6.7 hand_l@32 |
| human | Rifle_Run | 20 at 24 | foot slide mean 25.43mm/f |
| human | Death_A | 111 at 24 | hips drift 0.7402m although flagged in place |
| human | Hit_Knockback | 20 at 24 | foot below ground -0.4456m |
| human | Kick_Spin | 46 at 24 | pop 177.5deg hand_r@5 |
| human | Punch_Cross | 30 at 24 | spike 64.2deg ratio 9.7 lowerarm_r@7 |
| human | Punch_Jab | 26 at 24 | spike 63.6deg ratio 18.3 lowerarm_l@6 |
| human | Clapping | 36 at 24 | loop rot gap 12.8deg upperarm_l |
| human | Moonwalk | 24 at 24 | foot slide mean 42.81mm/f |
| human | Victory | 45 at 24 | spike 108.7deg ratio 7.8 hand_r@30 |
| human | Backflip | 61 at 24 | pop 146.5deg upperarm_r@22 |
| human | Crawl RM | 41 at 24 | foot slide mean 70.73mm/f |
| human | Crawl | 41 at 24 | foot slide mean 70.46mm/f |
| human | Drunk Walk | 40 at 24 | loop rot gap 19.5deg calf_l |
| human | Jump_2_RM | 41 at 24 | flagged root motion but no travel |
| human | Jump_air | 75 at 24 | foot below ground -0.0743m |
| human | Jump_Start | 41 at 24 | spike 86.8deg ratio 20.2 thumb_03_r@1; foot below ground -0.0739m |
| human | Land_Three_Point | 36 at 24 | hips drift 0.6719m although flagged in place |
| human | Ledge Climb Up | 84 at 24 | foot below ground -0.0833m |
| human | Ledge Hang | 45 at 24 | foot below ground -0.0835m |
| human | NinjaJump_Start | 24 at 24 | spike 94.7deg ratio 34.5 calf_r@1 |
| human | Slide_Start | 20 at 24 | foot below ground -0.2213m |
| human | Sprint | 20 at 24 | loop hips vertical gap 0.0352m |
| human | Strafe_left | 24 at 24 | foot slide mean 20.5mm/f |
| human | Swim_Idle | 100 at 24 | foot below ground -0.0869m |
| human | Walk_Texting | 28 at 24 | loop rot gap 24.1deg calf_l |
| human | Walk_Backwards | 24 at 24 | foot slide mean 26.97mm/f |
| human | Walk Injured | 40 at 24 | loop rot gap 17.9deg calf_l |
| human | Zombie_Rise | 91 at 24 | foot below ground -0.6126m |
| human | Zombie_Walk_2 | 70 at 24 | foot slide mean 20.61mm/f |
| kaiju | Death | 137 at 30 | hips drift 0.6863m although flagged in place |
| kaiju | Tail Attack | 83 at 30 | pop 178.1deg front_leg_upper_l@31 |
| shark | Rest Pose | 1 at 24 | frames 1!=manifest 36 |
| spider | Death | 36 at 24 | spike 92.7deg ratio 11.9 leg_c_2_r@4 |
| spider | Walk | 25 at 24 | foot slide mean 35.18mm/f |

## 4. Accepted list

Rule: no automatic flag, and the licence situation stated above. Full list with file names and sizes: `accepted_clips.json`.

| Group | Accepted clips | Size |
|---|---|---|
| bird | 8 | 0.42 MB |
| dragon | 11 | 1.05 MB |
| fox | 16 | 0.84 MB |
| horse | 10 | 0.58 MB |
| human, untagged (author-made or unrecorded) | 121 | 7.63 MB |
| human, tagged quaternius | 73 | 4.62 MB |
| human, author mocopi capture | 16 | 1.12 MB |
| kaiju | 8 | 0.51 MB |
| shark | 6 | 0.19 MB |
| snake | 8 | 0.24 MB |
| spider | 9 | 0.49 MB |
| **All accepted clips** | **286** | **17.69 MB** |
| 9 deform skeleton GLB files (one per rig) | 9 | 142 KB |

- **Seed for the starter library, first release:** the 73 accepted Quaternius tagged clips and 16 mocap clips (89 clips, 5.74 MB) and the 9 skeletons. For the "Test with Animation" feature, pick from these: `Walk`, `Jog`, `Idle_A`, `Sword_Attack`, `Walk_Formal` and `Zombie_Walk` are all in the clean set (`Sprint` is not: its loop ends 3.5 cm higher than it starts). The exact names are in `accepted_clips.json`.
- **Second release, after the risks below are settled:** the other 197 clips in the table (121 untagged human and 76 creature clips, 11.9 MB).
- **Do not use:** Walk, Trot and Run style clips for creatures (foot sliding), anything in the not accepted table, all models with CC-BY or CC-SA labels, all KayKit files, the GPL add-on, props.

## 5. Open risks

1. **Provenance gap.** 147 untagged human clips and all creature clips have only the blanket statement behind them. One external pull request was merged. A fix would be a short written statement from the author, listing authorship per clip group.
2. **Quaternius pack licence not on file.** The animation pack licence text is not in the repositories. Someone should read it on quaternius.com and record the date.
3. **The blanket CC0 `LICENSE` is wrong for part of the assets repository.** CC-BY and CC-SA models and a GPL add-on sit inside it. Anyone redistributing "the repository" needs to know that. Take files one by one, not the whole repository.
4. **Model licence labels are a code default.** "CC0" appears for any model not listed with a licence. Many model sources are not recorded.
5. **Delivery format.** The GLB clips need the meshopt decoder. Our build has no `bf_intern_meshopt_bridge.dll` in the bin folder. Without it the importer fails. Options: ship the DLL, re-export uncompressed (the `decoded/` copy proves it works: all 448 GLB files are 50 MB decoded against 49 MB as shipped, so size is no problem), or convert to Blender actions.
6. **Bone names only fit the mesh2motion rigs.** Clips apply to skeletons with these exact bone names. Our own rigs need a retarget step first.
7. **Moving target.** The repositories change often (182 assets commits since 2025-11-19). The commit hashes above pin what I checked.
8. **Credit.** CC0 requires none, but both the app and the PSX/Quaternius packs ask politely for credit. A credits line in the library description costs nothing.

## 6. What was not checked

- No legal advice. I read licence text and code; I did not interpret CC0 for any jurisdiction.
- quaternius.com, kaylousberg.com, itch.io and Blender Studio pages (no outside web page was fetched, only GitHub).
- Whether any untagged clip is derived from a third party. The `.blend` files may be compressed, so text searches over them prove little.
- Source `.blend` clips (`rigs/*/animation-*.blend`): only one opened (human walk); the rig link is broken. All clip numbers come from the GLB files.
- Bone roll, rest poses of the animals, skin weights and mesh quality (no deformation test, no render).
- Visual review: no clip was watched. All numbers are from calculation.
- The `mesh2motion-web`, `-desktop`, `-godot`, `-funding` repositories, the pose library (assets issue 7), the iguana rig, the `human-pose` file, `props` quality, `.kra`/`.af` graphic files.
- The preview videos (`static/animpreviews`, 684 mp4) and the licence of those.
- Whether the foot-slide threshold (20 mm per frame) suits our own tolerance. It is only a ranking tool.
- A second independent check of my clip scripts. They are in `scripts/` (`clips.py`, `rigs.py`, `aggregate.py`, `make_findings.py`, `blends.py`, `node_tools/decode.mjs`).

## Files

- `FINDINGS.md` (this file)
- `clips_all.json`, `clips_all.csv`, `accepted_clips.json`, `summary_groups.json`, `rigs_raw.json`
- `results/` (per rig clip JSON, `blends_rigs.json`, `assets_commits.txt`, logs)
- `scripts/` (all scripts), `decoded/` (decompressed copies of the 448 GLB files, 49 MB), `src/` (the two clones)
