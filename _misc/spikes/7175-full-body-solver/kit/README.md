# Puppet kit versions 4 to 6.1: record (tracker task #7175)

The puppet kit is the throwaway code of the puppet posing spike: a solver that poses a plain skeleton of the main joints in memory, and a write-back that fits the rig's own controls to that pose and keys them. Earlier versions (1 to 3, and the first four engine runs) are in `../puppet-round/`. This folder holds the next versions, one folder each. The window tool that runs on top of the kit is in `../window/`.

An overview of all versions, with the verdict of each independent review, is in `../PUPPET_ROUNDS.md`.

## Folders

| Folder | Kit version | Main text | Independent review |
|---|---|---|---|
| `v4/` | 4: write-back fixes (location of FK controls, body control rotation, Euler and quaternion keys past 180 degrees, gain) | `PUPPET_REPORT_V4.md`, `TEST_INSTRUCTIONS.md`, `MAP_GUIDE.md` | `review/REVIEW.md` |
| `v4_1/` | 4.1: a touch writes nothing, axis-angle and quaternion keys | `PUPPET_REPORT_V4_1.md` (covers v4 and v4.1) | the four engine reviews in `v4_1_engines/*/review/` |
| `v4_1_engines/` | 4.1 on four engines: Auto-Rig Pro, CloudRig, Mixamo control rig, Rig Creator | `<engine>/ENGINE_PUPPET_V4_1.md` | `<engine>/review/REVIEW.md` |
| `v5/` | 5: write-back stage 1, and the new solver `puppet` (pins and locks) | `PUPPET_REPORT_V5.md`, `TEST_INSTRUCTIONS.md` | `review/REVIEW.md` |
| `v5_1/` | 5.1: returns after out-and-back, rig follows the solver every move, bracketed keys | not archived (see below) | `review/REVIEW.md` |
| `v5_2/` | 5.2: one-problem solve, anytime `step()`, no rebase on pin toggles | `FIX_REPORT_V5_2.md` | `review/REVIEW.md` |
| `v5_3/` | 5.3: removes the stall, three carry modes | `FIX_REPORT_V5_3.md` | `review/REVIEW.md` |
| `v6/` | 6: soft joint limits, waist, grab point, knee fold, chains, automap, `check_map` on any map | `FIX_REPORT_V6.md` | `review/REVIEW.md` (verdict: replace v5.3 after a one-file patch) |
| `v6_1/` | 6.1: the review patch plus the review's open items | `FIX_REPORT_V6_1.md` | no independent review on disk |

Each version folder has `code/` (the kit as run, with `FREEZE.txt` where the work froze it), `results/` (result tables), `review/` (`REVIEW.md`, `scripts/`, small `out/` tables, `code_*` / `code_patch` copies of the changed files) and `pictures/` where pictures exist. The old runners (`run_*.sh`, `scripts/`) are kept as they were run.

Some reports were never written to disk (the fix report of kit v5.1, the fix reports of window versions 5 to 5.4, the tester reports of four variety subjects). They are listed as "not archived" in `../PUPPET_ROUNDS.md` and are not invented here.

## Paths were made relative

The work was done in one local work folder. In this copy:

- a local drive path in a text file is replaced by a placeholder: `<work>` (the work folder, laid out as this record: `<work>/kit/v5_3/`, `<work>/window/v5_9/`, `<work>/variety/`, `<work>/plain-chains/`, `<work>/pins/`), `<rigs>` (the folder with the split rig files of the shared test file), `<setup notes>` (the setup notes of the test file), `<test file>`, `<bforartists>` (the build folder), `<temp>`;
- in the Python, shell and PowerShell scripts the same places are read from environment variables instead: `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS` (the build folder; the executable is `<build>/bin/bforartists.exe`). The change is a plain substitution of the literal path; no logic was changed;
- every edit is listed in `../EDITS_PUPPET_ROUNDS.md`; `FREEZE.txt` hash lines belong to the original files and no longer match a file that carried a path;
- folder names in the reports are the old names of the work folder: `v5_3\` there is `kit/v5_3/` here, `v5_3_window\` is `window/v5_3/`, `v4_1_engines\` is `kit/v4_1_engines/`, `variety\` is `variety/`, `wp_f_plainchain` is `plain-chains/`, `wp_g_pins` is `pins/`, and `wp_d_puppet` is the work folder that holds `kit/`, `window/` and `variety/` here.

## Not included, and why

- **No Blender files and no binaries**: rig and scene copies (`.blend`), numpy arrays (`.npz`, `.npy`), logs, caches, backups (`*.pre_*`), screenshots. The rigs are the test material: they come from the shared test file, are named by id in the scripts and maps, and are not part of this record. Generated test rigs can be regenerated with the scripts in the folders.
- **No third-party add-on code or files.** Auto-Rig Pro and Rig Creator are paid add-ons; none of their code is here. The scripts are ours and read the add-ons' property groups by name.
- **No private settings folders** (`userres*`), scratch folders (`tmp`, `work`), and no `session` folders of the window launcher.
- **Raw dumps**: JSON files over 30 KB (per-frame and per-move samples), complete rig inspection dumps over 30 KB. Summary tables, reports and smaller result files are kept.
- **Pictures**: only those up to 60 KB are published (charts and drawings of the generic test figure). Larger pictures and screenshots are not.
- **Byte-identical copies** of files over 3 KB are published once. Each folder's `NOT_INCLUDED.md` lists what was left out in that folder and, for copies, the file they equal.

Where a report names a file that is not here, it exists only on the machine where the work was done.

## Running the scripts again

Set `PUPPET_WORK` to a work folder laid out like this record, `PUPPET_RIGS` to the split rig files, `BFORARTISTS` to a Bforartists build, and run Bforartists in background mode (`-b --factory-startup -t 1`) with a fresh `BLENDER_USER_RESOURCES` folder per run. The paid add-ons are needed to rerun the Auto-Rig Pro and Rig Creator rows.
