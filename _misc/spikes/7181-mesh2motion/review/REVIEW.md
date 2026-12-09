# Review of FINDINGS.md (task #7181, mesh2motion)

Date: 2026-12-06. Independent check against the clones (app `342da149`, assets `5f5b2342`, both still the default-branch heads on GitHub today), GitHub issues/PRs through `gh` (read only), two quaternius.com pages, and background runs of the Release build. Nothing from the clones was executed; `.blend` files were opened with autoexec off and never saved. Scripts used are in this folder (`check_import.py`, `slide_check.py`, `loop_check.py`, `blend_check.py`, `find_name.py`, `find_slot.py`, `dump_prop.py`, `scan_ext.py`); raw output in `slide_out.txt`, `slide_out2.txt`.

## Verdict in short

- The licence picture in the note is **mostly right but has three material errors**: (1) a Quaternius licence that names the animations *is* in the repository, and the Quaternius pack pages say CC0, so the Quaternius group is better documented than the note says; (2) "no Mixamo content found" is wrong: the app repo ships Mixamo's X Bot as test files, and one untagged human clip source (`Ledge Hang`) carries a `mixamo.com` trace; (3) the note does not mention CMU motion-capture data used for the pose library.
- The **first seed is defensible for the 73 Quaternius clips** (per-pack CC0 by their author, one-to-one match with a Quaternius pack file in the repo). The **16 mocap clips rest only on the blanket statement** plus commit messages; get one written sentence from the author before shipping them.
- The **meshopt failure is a Bforartists bug, not a missing DLL**: the DLL is built and installed; the glTF add-on looks in `blender.shared`, BFA names the folder `bforartists.shared`.
- **Creature foot sliding is real** for horse Walk/Trot, fox Walk and spider Walk (it survives a better contact-point measure). But the absolute mm/frame threshold is a weak test: it lets through creature and human clips that slide as much relative to their speed, and it never tests fast runs (too few contact frames). `Sprint` was rejected wrongly (it loops perfectly) and `Moonwalk` is meant to slide.

## 1. Claim by claim

| # | Claim in FINDINGS.md | Result | Evidence |
|---|---|---|---|
| 1 | App `README.md:59`: "...art assets (3d models, rigs, animations) are all licensed under CC0" | Confirmed (exact wording) | `src/mesh2motion-app/README.md:59` |
| 2 | `LICENSE-CC0.MD`: "All 3d models, blend files, rigs, animations / CC0 1.0 Universal" | Confirmed (4 lines, not 3) | line 1 and line 3 |
| 3 | Assets `LICENSE` is the full CC0 legal code, GitHub reports `CC0-1.0`; app reports `NOASSERTION` | Confirmed | 121 lines; `gh api repos/...` |
| 4 | Assets `README.md` has no licence sentence | Confirmed | |
| 5 | 87 human clips tagged `quaternius` | Confirmed | manifest: 87 tagged, 16 `motion-capture`, 147 other (one with no tag at all) |
| 6 | Meaning of the tag | **Clarified.** Tags are search categories. Folder names give the category tags; `quaternius` is an extra tag the author typed into the action's custom property `m2m_tags` (`python-scripts/export-to-app/blender_export_rig.py:111-113,176,226`, export `README.md` "Tags"). So it is the author's own source label, set by hand. | |
| 7 | Tagged clips really are Quaternius | **Stronger than the note says.** `CC0-packs/Quaternius/Quaternius-human-packs.blend` holds exactly 87 actions on a 66-bone deform armature, matching the 87 tagged names one-to-one (the pack's `Pistol_Reload` is the app's `Pistol_Reload_2`). No untagged human source file contains the string "quaternius"; all 87 tagged source files do. | `blend_check.py`, byte scan of decompressed `.blend` |
| 8 | "The Quaternius animation pack licence text is not in either repository. The only Quaternius licence file belongs to the Modular Character Outfits pack." | **Wrong.** There are two files. `CC0-packs/Quaternius/License.txt` opens with "Explore all the animations in the Animation Viewer! https://quaternius.com/animviewer.html", then "License: CC0 1.0 Universal (CC0 1.0) Public Domain Dedication" (lines 1-8). That is the animation library's licence file. The outfits pack has its own `Modular Character Outfits - Fantasy[Standard]/License_Standard.txt`. | |
| 9 | Quaternius pages not checked | Now checked (WebFetch, 2026-12-06): quaternius.com Universal Animation Library and Universal Animation Library 2 pages both list the licence as **CC0** ("Free to use in personal, educational and commercial projects"). Both have a free Standard part and paid Pro/Source parts; no different licence is stated for the paid parts. The author wrote in app issue 110 (2026-04-24): "I actually added those a month or two ago with all the free ones. He has more in there, but those only come with the pa[i]d version." Which of the 87 are Standard and which (if any) Pro could not be checked (the animation viewer is script-rendered). | |
| 10 | Assets issue 2: "I just added a number of animations from the new Quaternius animation pack 2" | Confirmed (comment 2026-01-25) | |
| 11 | App issue 119: KayKit author "asked that people do not ship extra assets from my packs in an asset tool" | **Overstated.** The mesh2motion author pasted a general FAQ from the KayKit Discord, not a reply to him. It says redistribution is "legally ... totally fine"; Kay Lousberg "would not appreciate" an "asset implementation tool" that includes "all the extra assets from my packs", and leaves it to the user's judgement. The mesh2motion author read it as "ok with the free portion". He then dropped the KayKit **animations for quality** ("need so much cleanup with missing bones ... I might use these as reference when I manually make some new animations, but I am not going to be adding them as-is", 2026-05-24), and later added KayKit **props** (assets commit 2026-09-27). His email to Kay got no recorded answer. | `gh issue view 119` |
| 12 | No KayKit animations shipped | Confirmed. The two KayKit `.blend` files in `CC0-packs/Kaykit/` only hold one-frame import actions, no clips. | `blend_check.py` |
| 13 | "No Mixamo content ... found" | **Wrong.** (a) App repo `static/test-files/retarget testing/mixamo-original-rig.fbx` is Mixamo's X Bot (FBX strings: "Mixamo, Inc.", `C:\Users\zachary\Dropbox (Adobe)\Mixamo\Characters\X Bot`, take "mixamo.com", `mixamorig:` bones) plus `mixamo-sample-rig.glb`. They sit under the "All 3d models ... CC0" notice but are Adobe's. (b) `rigs/human/locomotion/animation-human-ledge-hang.blend` (untagged clip `Ledge Hang`) holds an ID-property list with two entries, `Ledge Hang` and **`mixamo.com`** (the default Mixamo take name), each with an `action_ptr`, next to a `retargeting_context` property on the armature. So a Mixamo take was in that file at some point. That is a trace, not proof the clip is Mixamo-derived. The note only grepped text; 423 of 443 `.blend` files are zstd-compressed, which I decompressed in memory and scanned. No other clip source contains "mixamo". | `find_slot.py`, `dump_prop.py`, byte scan |
| 14 | Other third-party sources | **Missed:** CMU motion-capture data. `python-scripts/bvh-retarget-scripts.py:16` and `rigs/human-pose/human-poses.blend` (script text inside) load `cmuconvert-daz-...\75_17.bvh` to make **poses**. CMU data is free for any use but it is not CC0 and not the author's. It affects the pose library (not in the seed), not the clips. No hits for Truebones, ActorCore/Reallusion, Synty, Sketchfab, Unreal or DeepMotion in either clone (decompressed `.blend` included). | |
| 15 | Mocap: 16 clips "the author captured himself with a Sony mocopi suit" | **Partly supported, overstated in the headline.** Supported: the raw `.bvh` files use mocopi joint names (`root`, `torso_1`, `torso_2`, 60 fps); all mocap commits and the GPL add-on (maintainer "Scotty P") are the author's; commit "start testing out mocopi motion capture rig/process" (2026-09-12). Not found anywhere: who performed, or any licence or ownership line for the `.bvh` files. Raw-to-clip mapping is not one-to-one by name (15 raw files; `cheering.bvh` and `help.bvh` each feed two clips; `Turn_*_90` have only `turn-45-*` raws; `Golf_idle` has none). The table row in the note is honest about this; the headline sentence is not. | |
| 16 | One external PR (#6, gamephiledev, walk/sprint with root motion), files no longer in the tree; 181/182 commits by the author | Confirmed (`gh pr view 6`, contributors API: scottpetrovic 181, gamephiledev 1). Note: the local clones are depth 1, so the history comes from GitHub, not the clone. | |
| 17 | Model licences: `RigConfig.ts:46-49`, `:63`, default CC0 at `:154`; `VariationSettings.ts:3,7-8` | Confirmed, all line numbers correct. | |
| 18 | Props: `props/README.md:7-16` | Confirmed. | |
| 19 | GPL add-on: `blender_manifest.toml:11`, `NOTICE.md` (LGPL Rokoko port) | Confirmed. | |
| 20 | Credits page `Generators.ts:28` "Quaternius: Base human model, rig, animations, and props" | Confirmed. The same list credits Kay Lousberg for props; no animator other than Quaternius is credited. | |
| 21 | App issues 36, 138 | Confirmed as described. Also relevant: issue 8 (2025-08-28, author: "The quaternius animations are what I use currently for all the human animations"), issue 10 (2025-08-22, "The main animations are the Quaternius ones"), issue 71 (2025-11-15, author: "All the animations, models, and rigs for the project are CC0"), issue 110 (above). | |

## 2. Corrected licence table

Groups: **(a)** CC0 stated per file or per pack by the original author; **(b)** only the repository's blanket statement; **(c)** contradicted somewhere.

| Group | Status | Basis / what contradicts it |
|---|---|---|
| Human clips tagged `quaternius` (87; 73 accepted) | **(a)** | Quaternius pack pages: CC0. `CC0-packs/Quaternius/License.txt` (animation-library licence file). One-to-one match with `Quaternius-human-packs.blend`. Author's edits (rig/neck/finger retarget, knockback fix) are his and fall under his blanket CC0. Open: whether all 87 are from the free Standard part (author says yes). |
| Human mocap clips (16) | **(b)** | Blanket CC0 + author's commits + mocopi-format BVH. No statement of performer or BVH licence. |
| Human untagged clips (147) | **(b)**, with **(c)** for at least `Ledge Hang` | `mixamo.com` trace in its source. The author also said in issue 119 he might use KayKit clips "as reference". In 2025 he said all human clips were Quaternius; today 147 are untagged, so the tagging may not have been applied to every file from the start (not proven either way). |
| Creature clips (92) | **(b)** | Commit messages only. No contradiction found. |
| 9 deform skeletons | **(b)**; human skeleton partly **(a)** | Human rig derived from the Quaternius rig (CC0). Others: commits only. |
| Models | **(c)** for Sophia (CC-SA 4.0), Jay/Sintel/Bunny (CC-BY), Carrot (CC-BY); (a) for PSX (`source.txt`) and Kenney; (b) for the rest | As in the note. |
| Mixamo X Bot test files (app repo) | **(c)** | Adobe/Mixamo content under the "All 3d models ... CC0" notice. |
| Props | (a) per README for KayKit and Quaternius; KayKit carries the creator's "please don't bundle in an asset tool" wish | Not in scope. |
| Pose library (`rigs/human-pose`) | **(c)** risk | Built from CMU BVH data (not CC0, free use). |
| mocopi add-on | **(c)** | GPL-3.0-or-later with LGPL Rokoko code. |

## 3. The first seed

- **73 Quaternius clips: yes, defensible.** CC0 is stated per pack by Quaternius himself, the licence file is in the repo, and the files match a Quaternius pack file. Two caveats: confirm with the mesh2motion author that only the free Standard animations were used (or check them against the Standard download from quaternius.com), and consider asking Quaternius as a courtesy: his business model (free part, paid Source part, Patreon) is the same one KayKit's Discord note was about, and Bforartists bundling a slice of it in a tool is the case that note describes. Credit him in the library description. Cleanest alternative: take the same clips straight from the Standard pack on quaternius.com and retarget them ourselves; then mesh2motion is not in the chain at all.
- **16 mocap clips: not yet.** Only the blanket statement covers them. Needed from the mesh2motion author, in writing: "I recorded the mocopi captures in `motion-capture/raw captures/` myself (I am the performer, or the performer agreed), and the BVH files and the 16 clips made from them are CC0."
- **9 skeletons: acceptable** (blanket CC0 plus the Quaternius origin of the human; low risk as bone data), but put them in the same written confirmation.
- **Later groups**: the untagged human clips need a per-group statement from the author ("all clips in `rigs/human/` without the `quaternius` tag were animated by me from scratch; none were retargeted from Mixamo, KayKit, CMU or other third-party data"), with `Ledge Hang` named explicitly; the creature clips need the same one-line statement.

## 4. Quality corrections

Reruns (background, factory startup, autoexec off):

- **Bone counts confirmed**: human 66, fox 53, horse 56, bird 55, dragon 99, kaiju 58, shark 33, snake 28, spider 56, each with one root `root`.
- **Meshopt message confirmed** on the original `human/animations/walk.glb`: "Meshopt decoder library not found at ...\bin\bf_intern_meshopt_bridge.dll". Only the 342 **animation** GLBs use `EXT_meshopt_compression`; the 58 model/skeleton/variation GLBs and 48 props are uncompressed and import fine (original `horse/skeleton.glb` imported).
- **Foot slide.** The spike's script (`scripts/clips.py:92-110`) takes bone **heads** of chosen foot bones, counts a frame as planted within 3 cm of the lowest height of all feet together, subtracts the median planted velocity (the treadmill speed of an in-place cycle) and reports the mean leftover in mm/frame. Root-motion clips are measured in world space, where the subtraction gives zero treadmill speed, so both kinds are handled (`kaiju Walk RM` gives 2 mm/f). I re-measured with the real contact joints (head of the leaf bone: `back_leg_tip`, `front_leg_tip`, `Toes_tip`, `*_leaf`), per-foot ground level and a 1 cm plant threshold, and as a percentage of the treadmill speed:

  | Clip | Spike (mm/f) | Contact tip, per foot, 3 cm | 1 cm | Leftover as % of speed |
  |---|---|---|---|---|
  | human Walk (Q) | 3.8 | 7.0 | too few frames | 12-21 % |
  | human Jog (Q) | 3.3 | 5.1 | 1.5 | 1-3 % |
  | human Walk_Backwards (rejected) | 27.0 | 35.4 | 23.7 | 56-136 % |
  | horse Walk | 21.8 | 23.1 | 20.8 | 42-45 % |
  | horse Trot | 47.2 | 47.8 | 48.6 | 50-52 % |
  | fox Walk | 27.2 | 28.6 | 34.5 | 58-68 % |
  | fox Trot | 26.8 | 29.1 | 28.3 | 33 % |
  | spider Walk | 35.2 | 35.4 | 34.4 | 67-74 % |
  | bird Walk | 30.3 | 24.7 | 11.1 (3 frames) | 9-29 % |

  Conclusion: **real fault for horse Walk/Trot, fox Walk, spider Walk; fox Trot likely; bird Walk inconclusive** (11 frames). Not an artefact of bone choice, units or space. But "22 to 47 mm against 3.8 mm" compares clips of very different speed and frame rate (horse at 30 fps). Relative to speed, the spike's own numbers show accepted clips that slide as much: dragon Walk 74 % (17.9 mm/f), fox Sneak 65 %, kaiju Walk 47 %, human Crouch_Walk (Q) 60 %, Zombie_Walk_3 65 %, Walk_Stealth 41 %. Fast runs are never tested: fox Run (92.5 mm/f), horse Run (79.7), Run_Anime (52), Run_Female (38), Zombie Run (34) passed only because they have fewer than 10 contact frames. So the **accepted list contradicts the note's own "do not use creature Walk/Trot/Run"** (it contains fox Run, horse Run, dragon Walk, fox Sneak, kaiju Walk). Better test: leftover as a fraction of treadmill speed, with no minimum contact-frame count.
- **Loops are only checked where the manifest says `loop: true`.** Horse, kaiju, snake and spider have **zero** clips marked as loops, so their Walk/Trot/Run/Idle loop closure was never tested; same for human `Run_Anime`, `Walk_Female`, `Walk_Large`, `Zombie_Walk_2/3` and others.
- **Sample verdicts.** Accepted `Walk`, `Idle_A`, `Sword_Attack` (all Q): sensible, clean numbers. Rejected:
  - `Sprint` (Q): **wrong rejection.** Hips height repeats with a 10-frame period; the last-to-first step (3.5 cm) equals the step from frame 9 to 10. It is a seamless loop without a duplicated end frame. The hips-height loop check has no one-step allowance, unlike the rotation check. The note's advice "Sprint is not [clean]" should be dropped; Sprint is usable.
  - `Moonwalk`: false positive by design (sliding is the point).
  - `Hit_Knockback` (Q, in place): sensible. Foot 0.45 m under the ground while the root-motion twin `Hit_Knockback_RM` stays above it (0.015 m); the in-place version is broken.
  - `Sword_Regular_B` (Q): plausible. 141 deg pelvis change on the last frame.
  - `Shark Rest Pose`: harmless, as the note says.

## 5. Delivery

- **Meshopt: Bforartists bug, not Blender's and not a missing DLL.** The build has `WITH_MESHOPTIMIZER=ON` and installs `bin\bforartists.shared\bf_intern_meshopt_bridge.dll` (also `meshoptimizer.dll`, the Draco and KTX bridges). `scripts/addons_core/io_scene_gltf2/io/com/library.py:34` looks for a folder named `blender.shared`; BFA renames it `bforartists.shared` (`scripts/site/sitecustomize.py:11`, `source/creator/CMakeLists.txt:426`), so the lookup falls back to `bin\` and fails. It came in with upstream commits `b0d4550cb9a5` (2026-07-23, Fix #161653) and `a11e112ee9cf` (2026-08-23). Upstream Blender finds its DLL. The same `dll_path()` serves Draco and KTX, so Draco-compressed glTF import/export and KTX textures are very likely broken on Windows BFA builds too (inferred from the code, not run). A one-line BFA-marked fix (`'bforartists.shared'`) solves it; worth its own issue. Re-exporting uncompressed is still the simplest for a shipped library.
- **Source `.blend` files: usable, with work.** Every animation `.blend` holds its clip as a local action (for example `Walk`, 229 curves, fake user), on the **control rig** (147 bones for human), not on the 66 deform bones. Library paths: human (234 files), bird, fox, kaiju, iguana and 8 dragon files use the absolute `C:\git\mesh2motion-assets\rigs\rig-*.blend` (broken here). Horse, shark, snake, spider and 4 dragon files use relative `//..\rig-*.blend`, which **resolves**. So "broken absolute path" is true for most, not all; a relocate pass (the author's own `python-scripts/library-override-fix.py` does this) plus a bake to deform bones would make them a source. For the seed's main group there is a cleaner source: `CC0-packs/Quaternius/Quaternius-human-packs.blend` has all 87 Quaternius actions on a plain 66-bone deform armature, with no library and no compression problem (it may predate the author's later fixes such as the knockback edit; not compared). The mocap `.blend` files have no library link; each has its action on a 141-bone rig copy.

## 6. Still unverified

- Which Quaternius animations are in the free Standard download (the viewer is script-rendered); KayKit, Blender Studio, David Revoy, itch.io pages not read.
- Whether `Ledge Hang` (or any other untagged clip) is actually derived from Mixamo; the trace only shows a Mixamo take was in the file.
- Who performed the mocap; any BVH licence statement.
- Whether the mesh2motion actions in `Quaternius-human-packs.blend` match the shipped GLBs key for key.
- Loop closure for the 0-loop rigs; my foot-slide check covered 11 clips, not all.
- Draco/KTX failure (inferred from shared code, not run).
- No legal advice.
