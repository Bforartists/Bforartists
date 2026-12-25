# 🧪 Skin weights research (#7356)

Start with **[RESULT.md](RESULT.md)**: the go or stop record. The design is [`anim-rig-10-skin-weights.md`](../../anim-rig-10-skin-weights.md).

This is throwaway research code. It is not part of the build and nothing installs it.

## 📁 What each folder is

Each step has its record (`RESULT.md`), its independent review (`review/REVIEW.md`), its method modules (`methods/`) and its test scripts (`tests/`, `review/tests/`).

| Folder | What | Code shipped |
|---|---|---|
| `bench/` | The test bench, version 2; 52 cases | Runner, measures, poses, today's and envelope methods, deliberately bad methods (`review/bad_methods/`). `RESULT_first_version.md` and the review belong to version 1 |
| `repair/` | The repair of today's automatic weights (**go**) | `native_repaired.py` with the review's fixes; three thin wrappers that change one default |
| `volume/` | First volume prototype | With the review's fixes and its optional thick bone core |
| `walls/` | Walls along the skin | With the review's fixes |
| `ring/` | Joint ring, cut, protect, clothes | With the review's fixes |
| `final/` | "With Volume Weights", merged (**stop**, research) | With the review's fixes. `review/replay/` are the review's experiments |
| `hybrid/` | Surface weights filtered by the volume (**closed**, not reviewed) | Both variants and the gate. It uses `final/methods` and `repair/methods` |
| `handson/` | A sidebar tab to try the methods | The module, launcher and tests. Start with [TRY_ME.md](handson/TRY_ME.md) |
| `pics/` | The four pictures the record shows | |

**Which version of each module.** Where a review fixed a module, only the fixed one is here; the first deliveries, older variants and patch files are left out. The module names repeat between `volume/`, `walls/`, `ring/` and `final/` on purpose: each folder is that step's own state.

**One default to know:** `final/methods/volume_weights.py` uses `radii="marked"` (the last review's proposal, not decided). Pass `{"radii": "auto"}` for the envelope-radius rule of the design.

## ▶️ Running

You need a Bforartists (or Blender) executable, and for the bench a system Python 3 with numpy. The bench runner reads memory through a Windows call, so it runs on Windows only; `run.sh` needs a POSIX shell such as Git Bash.

| Variable | What it names |
|---|---|
| `BFORARTISTS` | The executable |
| `SKIN_RIGS` | The folder with the test rig files (see below). Call that folder `rigs` |
| `SKIN_WORK` | Optional: where temporary files, the private settings folder and bench results go. Default: the system's temporary folder |

**Bench**, from `bench/`:

```
python run_bench.py --method ../repair/methods/native_repaired.py --cases biped_light,hand_realistic --no-pictures
python run_bench.py --method ../final/methods/volume_weights.py --cases all --no-pictures
python make_tables.py --methods native_auto,native_repaired --ref native_auto
```

Run `methods/native_auto.py` over the same cases before making tables against it. `--cases all` runs all 52. The method contract is in [`bench/METHOD_CONTRACT.md`](bench/METHOD_CONTRACT.md).

**Hands-on test**, in PowerShell from `handson/`:

```
.\try.ps1              (a window with a light biped)
.\try.ps1 -List        (the test characters)
.\try.ps1 -File <file> (your own character; needs no test rigs)
```

Headless: `sh run.sh handson/tests/test_headless.py register weigh_biped` from this folder.

**A step's own scripts**, from this folder: `sh run.sh <step>/tests/<script>.py <arguments>`. They write `results/`, `out/`, `tmp/` and Python caches beside their step; `.gitignore` keeps those out of the repository.

### ⚠️ How far the scripts were checked in this layout

- **Checked:** bench cases with the repaired and the merged method (weights identical to the recorded ones), the hands-on `register` and `weigh_biped` parts, the cut and protect test `final/tests/t3_marks.py`, the clean mesh comparison `repair/review/scripts/d_clean.py` (same numbers as recorded), and a few other step scripts.
- **Not checked:** the rest of the step scripts. They are here as the record of how numbers were made. Their paths were adapted, but some read stored results or weight files that are not shipped, some expect to be run after another script, and older ones now use bench version 2 and the fixed modules where they first used earlier ones, so their numbers can differ.

## 🧍 Test characters: not shipped

The bench builds every case **on the fly** from rig files named `rigify__<subject>.blend`: it takes the deform bones into a plain armature, then moves, scales, joins or cuts the mesh by script. Some rig tests also read `arp__`, `cloudrig__`, `rigcreator__` and `mixamo__` files. **None of these files is in this folder**, so the bench does not run from a plain checkout.

| Subjects | Where they come from |
|---|---|
| `biped_light`, `biped_heavy` (with clothes), `quad_dog`, `wing_bird` | Simple base meshes made for this project (the test character file of #7173) |
| `body_male_realistic`, `body_female_stylized`, `hand_realistic`, `foot_realistic`, `head_stylized` | A third party base mesh set. Its files are not redistributed here |

Each file holds one mesh object named `RGF ...`, bound to a generated Rigify armature named `RIG ...`, with today's automatic weights. Scripts stored in the files are never run.

To make your own: build the meshes, rig them with Rigify, bind with automatic weights, name the objects as above and save one file per subject. Numbers will differ from the record. Without any rig files, your own character works in the hands-on test, and several test scripts build simple shapes by script (tubes, sleeves, combs: `repair/tests/shapes.py`, `walls/tests/robust.py`, `final/extra/extra.py`; the last one also loads two bench characters).

## 📌 Reading the records

The step records were written in a research workspace. File and folder names in them may not match this layout, and their result files and most pictures are left out. Where a record and its review differ, the review's number counts. `bench/results_tables.md`, `final/results_tables.md`, `final/results_counts.md` and `ring/review/results_counts.md` keep the full result tables.
