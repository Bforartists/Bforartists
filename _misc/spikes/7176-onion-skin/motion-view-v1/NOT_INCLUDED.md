# Not included in this folder

Folder: `_misc/spikes/7176-onion-skin/motion-view-v1`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done. The counts come from the actual file list of the work folder.

| Left out | Files | Size | Why |
|---|---|---|---|
| Blender files: `scenes/*.blend` (and `.blend1` backups), the working copies the launcher made in `session/`, and the settings file in `userres_motionview/config`. `scenes/make_scenes.py` builds the scenes from source files that are not published | 12 | 2069 KB | Blender files; the record keeps text and a few pictures |
| folders `tmp` (scratch copies, probes, temporary scenes and run folders; they include Blender files and the earlier unpatched copy of the code under `review/tmp`) | 99 | 4506 KB | scratch |
| folder `logs` (console output of the launcher runs) | 15 | 1551 KB | raw console output |
| text files in the folders `session` and `userres_motionview` (process-id notes, recent-files lists and asset-library tracking of the launcher's private settings folder) | 6 | 1 KB | working copies and private settings of single runs |
| `.log` files (raw console output of test runs; the JSON result tables and the SUMMARY files are kept) | 56 | 688 KB | raw output; results are in the tables |
| folders `__pycache__` (`.pyc` caches) | 10 | 290 KB | caches |
| `.npz` (numpy arrays behind the plots: `pictures/path_data.npz`) | 1 | 21 KB | binary numpy data |
| PNG pictures not selected (15 are kept): see the list below | 15 | 593 KB | size and duplicates: 15 pictures that explain the work best are kept |
| folder `code_pre_review` (the add-on code before the review patch; `review/code_patch/motion_view_review.diff` shows the change; `code/` is the patched state) | 14 | 367 KB | earlier state; the diff is kept |
| `review/code_patch/v1/`: the full copy of the patched state. Its files are byte-identical to `code/`, `tests/`, `scenes/` and `pictures/` (56 files, not repeated); the rest are logs, result files, Blender files and pictures of the patched runs. Its `tests/out/SUMMARY.txt` is kept as `review/code_patch/tests_SUMMARY_patched_run.txt` | 101 | 1717 KB | duplicate of kept files, or scratch |
| JSON files over 30 KB | 0 | - | none existed in the kept folders; raw logs above were left out by type |
| text files over 250 KB | 0 | - | the largest text left out is a `.log` (`review/out/r2b_undo.log`, 557 KB, 900 repeated error lines) |

The launcher writes `session\`, `tmp\`, `logs\` and `userres_motionview\` next to itself when it runs; these folders are not part of the record.

## PNG pictures not selected

```
pictures/biped_paths_none.png
pictures/rigify_ghosts_bones.png
pictures/rigify_ghosts_selected_part.png
pictures/rigify_ghosts_solid.png
pictures/rigify_ghosts_wire.png
pictures/rigify_paths_jitter.png
pictures/rigify_paths_none.png
pictures/tentacle_ghosts_bones.png
pictures/tentacle_ghosts_solid.png
pictures/tentacle_ghosts_wire.png
pictures/tentacle_paths_jitter.png
pictures/tentacle_paths_none.png
review/pictures/r3_floor_viewbias.png
review/pictures/r3_ghosts_known_places.png
review/pictures/r3_tentacle_wall_front.png
```

## Not published for other reasons

- The scene source files (a plain biped, a Rigify biped, a tentacle) and the rig files used by test T10 (`tests/run_rigs_speed.sh` reads Rigify, Auto-Rig Pro and CloudRig heavy test rigs from a folder given by `MV_RIGS`) are Blender files from a shared test file and are not part of this record. The T10 result tables (`tests/out/t10_*.json`) are kept.
- No add-on code of other authors is in this folder.
- No file was dropped for containing a name that must not be published.
