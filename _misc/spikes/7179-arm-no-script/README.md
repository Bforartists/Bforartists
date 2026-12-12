# Spike 7179: an arm rig with no script in the file

Research record for issue #7179 (Tier 0 of the Animation and Rigging 2027 plan). Built and measured on Bforartists 5.3.0 (Blender 5.4.0 Alpha core) and a plain Blender 5.4.0 Alpha daily, headless only, scripts auto-run off. Independently reviewed; the review's patch is in the delivered code.

## 🧭 In one paragraph

An arm rig was built from data (a recipe plus the landmarks of the light biped test character) with **no script in the file**: a one-slider IK/FK switch, a three-space parent switch for the hand (World, Chest, Hips) and a small description of the rig stored as plain custom properties. Opened in plain Blender with auto-run off, it works the same to 0.0 mm; the snap and switch buttons live outside the file as generic operators that read only that description. Of 111 driver expressions tested, 99 need no Python at all. The rig is enough for single static poses; keep-pose switching inside an existing animation and a few recipe limits (straight elbow, forearm twist with a bent wrist) are the open points.

## 🧑‍🎨 For the artist

- 🦴 One armature: three spine bones as a stand, the left arm, 234 vertices of the light biped bound to it. No helper objects, no text block, no animation.
- 🎚️ `ik` on the hand control is the IK/FK slider; `parent` is a dropdown World / Chest / Hips. Both are ordinary custom properties and work in plain Blender from the Custom Properties panel.
- 🧲 In Bforartists, a sidebar tab **Rig** adds the buttons: Snap FK to IK, Snap IK to FK, Switch to FK / IK (keep pose), Parent (keep pose). They come from `code/bfa_rig_ops.py`, not from the file. In plain Blender the tab is absent and nothing errors.
- ⚠️ Known limits: a forearm twist cannot be carried into IK (22 degrees on one bone); a truly straight elbow is 13.8 mm off after a snap (the recipe's rest bend); auto-key is right for a single key, not yet inside an animation; the forearm twist bones flip at large sideways wrist bends.

```mermaid
flowchart LR
  subgraph controls
    FK[fk_upper_arm / fk_forearm / fk_hand]
    IKH[ik_hand  ik slider, parent dropdown]
    POLE[ik_arm_pole]
  end
  subgraph mechanism
    IKC[ik_upper_arm / ik_forearm  IK chain]
    ARM[Armature constraint: World / Chest / Hips]
  end
  subgraph deform
    DEF[DEF-upper_arm / DEF-forearm / DEF-hand  + twist bones]
  end
  IKH --> ARM --> IKC
  POLE --> IKC
  IKH -. 3 Sum drivers .-> DEF
  IKH -. 3 clamp drivers .-> ARM
  FK -- Copy Transforms --> DEF
  IKC -- Copy Transforms, influence = ik --> DEF
```

## 🔧 Where to read

| file | what |
|---|---|
| `BUILD_REPORT.md` | the record in three levels: overview, artist level, technical (counts, state comparison, residuals, description fields, not checked) |
| `EXPRESSIONS.md` | the driver expression census, 111 cases in both programs |
| `review/REVIEW.md` | the independent review: verdict, what holds, what changed, 11 defects, the patch |
| `TRY_ME.md` | the hands-on text for the launcher |
| `code/` | `build_rig.py` (builder, changes marked `# 7179:`), `recipes/`, `patches/`, `bfa_rig_ops.py` (generic operators and panel, review patch marked `# REVIEW:`), `launch_user.py` |
| `tests/`, `results/` | the tests and their JSON results; `review/scripts/`, `review/results/` the reviewer's |
| `NOT_INCLUDED.md` | what was left out (Blender files, logs, settings, large dumps) |

## ▶️ Reproducing

The scripts read four environment variables: `RIG_WORK` (a folder holding this record as `7179_arm_noscript/`), `RIG_TESTFILES` (the split test characters: `rigs/rigify__biped_light.blend`), `BFORARTISTS` and `BLENDER` (the two executables). `run_all.sh` (Git Bash) builds the file and runs every test; `launch_user_window.ps1` opens the result in a window of its own. The built `.blend` files are not in the repository; the build takes a few seconds.
