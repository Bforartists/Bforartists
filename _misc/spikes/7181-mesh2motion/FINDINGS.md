# Research 7181: licence and quality of the mesh2motion content

Checked on 6 December 2026.

- App: `Mesh2Motion/mesh2motion-app`, commit `342da14956893dab0d2a4687588c2ce09f423e01`.
- Assets: `Mesh2Motion/mesh2motion-assets`, commit `5f5b23426cca0de00093cd6ac81797cf95644278`, 494 MB.

The content was inspected once and then checked by an independent review that read the licence
files, the issues, the source files and reran the measurements. This file holds the reviewed
answer. `FIRST_REPORT.md` is the first report and has known mistakes, listed in `review\REVIEW.md`.
The clones are not part of this record. This is not legal advice.

## The answer

**Yes for a small first batch, no for taking the repository as a whole.**

- 73 human clips that come from the Quaternius animation library are clearly CC0 and pass the
  quality checks.
- Everything else is covered only by the repository's general CC0 statement, or is not CC0 at all.
  It waits for a written statement from the author.
- The nine skeletons are clean.

## Licence

What the repositories say: the app README states that all 3D models, rigs and animations are CC0.
The assets repository has a CC0 licence file. The app code is MIT. Nothing is stated per file.

(a) means CC0 is stated by the original author for that file or pack. (b) means only the general
statement covers it. (c) means something contradicts it.

| Group | Status | Note |
|---|---|---|
| Human clips tagged `quaternius` (87) | (a) | The pack's own licence file is in the repository and states CC0 1.0. The 87 clips match a source file of 87 actions one to one. |
| Human motion capture clips (16) | (b) | The raw files are in the format of a consumer capture suit and all commits are the author's. Nothing says who performed them or how the raw files are licensed. |
| Human clips with no tag (147) | (b), one (c) | The source file of `Ledge Hang` holds a take named `mixamo.com`. That shows a Mixamo take was in the file once. It does not prove the clip comes from it. |
| Creature clips (92) | (b) | The history reads as animated by the author. No statement. |
| Skeletons (9) | (b) | The human one follows the Quaternius layout. |
| Models | mixed | One is CC-SA 4.0, several are CC-BY. Unlisted models get the label CC0 from a default in the code. |
| Test files in the app | (c) | Mixamo's X Bot character is included as a retarget test file. |
| Pose library | (c) risk | Built with CMU motion capture files, which are free to use but not CC0. |
| Retarget add-on | (c) | GPL 3. |
| Props (48) | (a) | KayKit and Quaternius packs. KayKit's author has said he would not appreciate asset tools that bundle his packs. It is allowed, not welcome. |

### What we can take, and on what condition

1. **The 73 accepted Quaternius clips.** Best taken straight from quaternius.com and retargeted by
   us, which leaves mesh2motion out of the chain. Credit the author in the library. A courtesy
   note to him is worth sending, since bundling a free pack in a tool is what KayKit objects to.
   Still to confirm: that only animations from the free download are among them.
2. **The skeletons.** Fine, but include them in the written statement below.
3. **Wait for a written statement from the mesh2motion author** before taking anything else:
   - the motion capture clips: who performed them, and that the raw files and the clips are CC0;
   - the untagged human clips: that none were retargeted from Mixamo, KayKit, CMU or other outside
     data, naming `Ledge Hang`;
   - the creature clips: one line of authorship.
4. **Do not take:** the Mixamo test files, the CC-BY and CC-SA models, the pose library, the GPL
   add-on, KayKit content.

## Quality

### Skeletons

Nine plain deform skeletons, one root bone each, in metres, no constraints. They import as shipped.

| Skeleton | Bones |
|---|---|
| human | 66 |
| fox | 53 |
| horse | 56 |
| bird | 55 |
| dragon | 99 |
| kaiju | 58 |
| shark | 33 |
| snake | 28 |
| spider | 56 |

Naming is not one scheme: the human uses `pelvis`, the animals `hips`, the bird its own style.
The human rest pose is a T-pose.

### Clips

- 342 clips. All key every bone. Rest poses match the skeletons.
- The first pass accepted 286 (17.7 MB) by automatic checks. **That list needs redoing**, for the
  reasons below. The 73 Quaternius clips in it are 4.6 MB.
- **Creature foot sliding is real.** Measured with the true toe and hoof joints, as a share of the
  clip's travel speed: horse walk and trot 42 to 52%, fox walk 58 to 68%, spider walk 67 to 74%.
  The human walk is 12 to 21%.
- **The first test was weak.** It compared millimetres per frame between clips of different speed.
  Some accepted clips slide as much as rejected ones (dragon walk 74%, fox sneak 65%, a crouch walk
  60%). Fast runs were never tested. Loops were only checked where the manifest marks a loop, and
  four rigs have none marked.
- Wrong verdicts found: `Sprint` was rejected and is a clean loop. `Moonwalk` was flagged for
  sliding, which is the point of the clip.
- A better rule: sliding as a share of travel speed, on every clip, with a loop check on every
  cycle.

## Delivery

- The 342 clip files are glTF with meshopt compression. Skeletons, models and props are not
  compressed.
- **A Bforartists bug stops them from importing.** The glTF importer looks for its decoder in a
  folder named `blender.shared` (`scripts/addons_core/io_scene_gltf2/io/com/library.py:34`). Our
  build names it `bforartists.shared`. The decoder is there, the importer does not find it. Draco
  and KTX use the same lookup and are very likely affected on Windows too (not run). One line fixes it.
- The Blender source files hold each clip as an action on a control rig. Most human files point to
  a library by an absolute path that does not exist here, and need relinking and a bake.
- For the Quaternius clips there is a simpler source in the repository: one file with all 87
  actions on a plain 66 bone armature. Whether it matches the shipped clips key for key is not checked.
- Our rigs need a retarget step either way. The clips use mesh2motion's bone names.

## What this means for the plan

- A starter library can start small: 73 human clips, about 5 MB, with a clean licence.
- "Test with Animation" in the rig builder has content for humans. For creatures it does not yet:
  the licence is unconfirmed and the walks slide.
- The repository changes fast (182 commits in about a year). Pin a commit for anything we take.

## Not checked

- Which Quaternius animations are in the free download.
- Who performed the motion capture.
- Whether `Ledge Hang` comes from Mixamo.
- Foot sliding on every clip. The recheck covered 11.
- Skin weights, deformation, any playback by eye.
- The sibling repositories, the preview videos, the pose library content.
- The Draco and KTX failure.
