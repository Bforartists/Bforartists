# Not included in this folder

Folder: `_misc/spikes/7176-onion-skin/motion-view-v4`. Everything below was left out of the published copy of the work folders. The texts in this folder name some of these files; they exist only on the machine where the work was done. The counts come from the actual file lists of the work folders (v4, and v2, v3 and v3.1 for the earlier rounds).

## The v4 work folder

| Left out | Files | Size | Why |
|---|---|---|---|
| run copies of the review (review/run_*, rprobes, v2probes) | 376 | 5925 KB | scratch copies of code, tests and scenes made for each review run, with their own logs |
| .log files (raw console output) | 321 | 844 KB | raw console output; the JSON result tables and SUMMARY files are kept |
| __pycache__ and .pyc caches | 68 | 2654 KB | caches |
| tmp folders (scratch, probes, temporary scenes, run folders) | 49 | 1057 KB | scratch |
| PNG pictures not selected (14 kept) | 26 | 1511 KB | size and duplicates; the 14 pictures that explain the work best are kept (list below) |
| code_pre_review (add-on state before the review patch; the diff is kept) | 18 | 443 KB | earlier state; the diff `review/code_patch/motion_view_review6.diff` shows the change |
| full patched code copy review/code_patch/motion_view (the diff is kept) | 15 | 432 KB | duplicate of `code/`, which is the patched state; the diff is kept |
| Blender files (.blend, .blend1) | 15 | 3243 KB | Blender files; `scenes/make_scenes.py` builds them, the try-out scenes are not published |
| .npz (numpy data behind plots and the reviewer's depth proof) | 10 | 472 KB | binary numpy data |
| other PNG (reviewer depth-proof images) | 4 | 107 KB | debug pictures of the depth proof (colour and depth maps of the reviewer's probe); the numbers are in the kept JSON |
| copies of TRY_ME.md and UX_PROPOSAL.md under review/code_patch (published once at the top level) | 2 | 23 KB | duplicates of the top-level files |
| review/out/suite_patched_first (the reviewer's first run of the suite on the patched code, with the six checks that failed before the tests were updated) | 95 | 283 KB | a superseded run that would confuse readers; `review/REVIEW.md` describes it and `tests/out/` holds the final run (1565 checks, 0 failed) |
| JSON files over 30 KB | 0 | - | none existed in the kept paths (the over-size rule was applied by size, no file hit it) |
| text files over 250 KB (non-log) | 0 | - | none existed in the kept paths |
| folders `session`, `userres_motionview`, `logs` | 0 | - | the launcher writes them next to itself when it runs; none existed in the v4 work folder |

The launcher writes `session\`, `tmp\`, `logs\` and `userres_motionview\` next to itself when it runs; these folders are not part of the record.

## Earlier rounds (v2, v3, v3.1)

Only the files listed in `rounds/` were taken from them (the v2 report, the v2 review, and the four patch diffs). Everything else in those work folders was left out. The code of the rounds is not published: the final code is `code/`, and each round's change is in its diff. Counts are summed over the three folders.

| Left out | Files | Size | Of which v2 / v3 / v3.1 |
|---|---|---|---|
| run copies of the review (review/run_*, rprobes, v2probes) | 1031 | 15386 KB | 300 / 395 / 336 |
| .log files (raw console output) | 709 | 1967 KB | 292 / 214 / 203 |
| review material of the round (scripts, results; only the REVIEW and diffs listed are kept) | 567 | 2904 KB | 436 / 46 / 85 |
| tests of the round (the v4 suite includes them) | 407 | 1981 KB | 179 / 111 / 117 |
| __pycache__ and .pyc caches | 212 | 7262 KB | 108 / 53 / 51 |
| tmp folders (scratch, probes, temporary scenes, run folders) | 118 | 3209 KB | 29 / 49 / 40 |
| PNG pictures not selected (14 kept) | 95 | 5065 KB | 29 / 32 / 34 |
| Blender files (.blend, .blend1) | 77 | 14914 KB | 43 / 19 / 15 |
| other PNG (reviewer depth-proof images) | 58 | 3112 KB | 58 / 0 / 0 |
| code_pre_review (add-on state before the review patch; the diff is kept) | 48 | 1045 KB | 14 / 18 / 16 |
| code copy of the round (not published; only the final code of v4 is) | 46 | 1114 KB | 14 / 16 / 16 |
| full patched code copy review/code_patch/motion_view (the diff is kept) | 35 | 952 KB | 10 / 10 / 15 |
| .npz (numpy data behind plots and the reviewer's depth proof) | 22 | 468 KB | 10 / 6 / 6 |
| logs folder (console output and event logs of launcher runs) | 12 | 76 KB | 8 / 4 / 0 |
| top-level files of the round (TRY_ME, UX_PROPOSAL, launcher, report: superseded by the v4 ones) | 9 | 71 KB | 3 / 3 / 3 |
| session and userres_motionview folders (launcher working copies, private settings) | 9 | 1 KB | 5 / 4 / 0 |
| copies of TRY_ME.md and UX_PROPOSAL.md under review/code_patch (published once at the top level) | 5 | 51 KB | 1 / 2 / 2 |
| scene scripts of the round | 3 | 25 KB | 1 / 1 / 1 |

Total left out: 999 files of the v4 folder and 3463 files of the earlier three.

## PNG pictures of v4 not selected

```
pictures/biped_ghosts_and_paths_speed.png
pictures/biped_ghosts_bones.png
pictures/biped_ghosts_selected_part.png
pictures/biped_ghosts_solid.png
pictures/biped_ghosts_wire.png
pictures/biped_paths_jitter.png
pictures/biped_paths_none.png
pictures/offscreen_ghost_not_on_top_old_rigify.png
pictures/offscreen_ghost_on_top_rigify.png
pictures/offscreen_show_on_ball_rigify.png
pictures/plot_drag_before_after.png
pictures/plot_path_evenness_pop.png
pictures/plot_paths_speed.png
pictures/rigify_ghosts_and_paths_speed.png
pictures/rigify_ghosts_bones.png
pictures/rigify_ghosts_selected_part.png
pictures/rigify_ghosts_solid.png
pictures/rigify_ghosts_wire.png
pictures/rigify_paths_jitter.png
pictures/rigify_paths_none.png
pictures/tentacle_ghosts_and_paths_speed.png
pictures/tentacle_ghosts_bones.png
pictures/tentacle_ghosts_solid.png
pictures/tentacle_ghosts_wire.png
pictures/tentacle_paths_jitter.png
pictures/tentacle_paths_none.png
```

The reviewer's four depth-proof pictures (`review/out/d1_depth_*.png`) were also left out.

## Scripts that name left-out files

`review/scripts/run.sh` can run a probe against `v31`, `v4` or `patched` code folders; the `v31` and `patched` folders (`../v3_1/code`, `review/code_patch/motion_view`) are not published, and the scene files it opens (`scenes/*.blend`) are not either. The scripts are kept as the record of what was measured.
