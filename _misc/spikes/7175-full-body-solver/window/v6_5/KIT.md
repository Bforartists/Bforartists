# Kit files used by this window version (`window/v6_5`)

The window tool runs on a version of the puppet kit (the solver and the write-back into the rig). The window folder of the work copied the kit files it runs on, and the test scripts of the earlier rounds. Where such a copy is byte-identical to a file already published in this record, it is not repeated here. This list says which published file each omitted copy equals. (Equality is checked on the file content with line endings normalised; the paths inside the files were made relative as in the other folders before comparing. For files marked `(path)` the work folder name `v6_5_window` / `window/v6_5` was read as the name of the folder of the published file, because the files name the folder they sit in.)

**Window v6.4** ([`../v6_4/`](../v6_4/README.md)) was merged with [#7286](https://github.com/Bforartists/Bforartists/pull/7286) while this folder was prepared, so every reference to it below resolves in this record. This pull request does not change the shared index files (`../README.md`, `../../PUPPET_ROUNDS.md`); the index rows for v6.5 follow in a later round.

**Runs on:** kit v6.1, that is `kit/v6_1/code/` (the same kit files as window v6.2, v6.1 and v6.0, v6.3 and v6.4). `KIT_FILES.txt` in this folder lists the sha256 of the kit files as they were run; its first line still says "v6.0" (the builder's label carried over, left as written), and a file with a local path was edited when published, so its line may not match; see `EDITS.md`.

`code/` here holds only the two files that changed in this window version: `puppet_window.py` (v6.5: gizmo consistency pass; markers `V65 (note N)` builder, `RV65 (finding N)` review patch) and `puppet_v57.py` (two builder hunks: `SectionDraw` drops colour arrays that the current draw does not use). Both differ from window v6.4 and from window v6.3. Every other file of the work folder's `code/` equals a file published in an earlier round (byte for byte, or after the edits those rounds documented: local paths, the key type written in lower case in two comments, one wording), and so is the solver: `code/solver/solve_puppet.py` is the window v6.3 file, the same one window v6.4 runs on. No file of `code/` is published only by window v6.4: its code folder held `puppet_window.py` only, and that file is replaced by the v6.5 one. The review patch is applied in the two files (`review/code_patch/` has its diff for `puppet_window.py`).

## `code/` files equal to a published kit file or to a file of an earlier window version, 52 files

```
code/FREEZE.txt = kit/v6_1/code/FREEZE.txt
code/V61_SHA256.txt = kit/v6_1/code/V61_SHA256.txt
code/V6_ORIGIN.txt = kit/v6_1/code/V6_ORIGIN.txt
code/V6_SHA256.txt = kit/v6_1/code/V6_SHA256.txt
code/automap.py = kit/v6_1/code/automap.py
code/check_map.py = kit/v6_1/code/check_map.py
code/compare_head.py = window/v5_9/code/compare_head.py
code/drag_op.py = kit/v5_1/code/drag_op.py
code/drag_run.py = kit/v4/code/drag_run.py
code/inspect_rig.py = kit/v4/code/inspect_rig.py
code/launch_user.py = kit/v6/review/window_v57/code_patch/launch_user.py
code/launch_window.ps1 = kit/v6_1/code/launch_window.ps1
code/make_tables.py = kit/v4/code/make_tables.py
code/map_fix.py = kit/v6_1/code/map_fix.py
code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
code/probe_hand_edit.py = window/v5_9/code/probe_hand_edit.py
code/probe_keys.py = window/v5_9/code/probe_keys.py
code/probe_undo_v54.py = window/v5_9/code/probe_undo_v54.py
code/probe_v54.py = window/v5_9/code/probe_v54.py
code/puppet.py = kit/v6_1/code/puppet.py
code/puppet_tests.py = kit/v4/code/puppet_tests.py
code/puppet_v59.py = window/v5_9/code/puppet_v59.py
code/puppet_v60.py = window/v6_2/code/puppet_v60.py
code/puppet_v60_build.py = window/v6_2/code/puppet_v60_build.py
code/puppet_v60_ik.py = window/v6_0/code/puppet_v60_ik.py
code/puppet_v60_layer.py = window/v6_2/code/puppet_v60_layer.py
code/puppet_v61_live.py = window/v6_2/code/puppet_v61_live.py
code/puppet_v62_edit.py = window/v6_2/code/puppet_v62_edit.py
code/rig_tests.py = kit/v5/code/rig_tests.py
code/rigtools.py = kit/v4/code/rigtools.py
code/run_bfa.sh = kit/v6_1/code/run_bfa.sh
code/run_headless.py = kit/v5/code/run_headless.py
code/run_kit.sh = kit/v6_1/code/run_kit.sh
code/show_hd.py = window/v5_9/code/show_hd.py
code/show_old.py = window/v5_9/code/show_old.py
code/solver/ORIGIN.txt = kit/v6_1/code/solver/ORIGIN.txt
code/solver/skel_gen.py = kit/v6/code/solver/skel_gen.py
code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
code/solver/solve_puppet.py = window/v6_3/code/solver/solve_puppet.py
code/solver_study.py = kit/v4/code/solver_study.py
code/summarize_head.py = window/v5_9/code/summarize_head.py
code/summarize_win.py = window/v5_9/code/summarize_win.py
code/tests_headless.py = window/v5_8/code/tests_headless.py
code/tests_v54_body.py = kit/v6/review/window_v57/code_patch/tests_v54_body.py
code/win_test.py = kit/v5_3/review/code_window_mem/win_test.py
code/win_test_v54.py = kit/v6/review/window_v57/code_patch/win_test_v54.py
code/window_setup.py = window/v5_8/code/window_setup.py
```

## Other files equal to a published file, 6 files

Test, review and runner scripts and small result tables that the work folder carried over from earlier rounds. `(path)` marks equality after reading the folder name as above. The path on the right is the published file, from the folder `_misc/spikes/7175-full-body-solver/`. Files of the second part (`priority_limits/`) appear here too, because the harness of the priority experiment is the harness of the window v6.3 review.

```
priority_limits/review/scripts/scen5.py = kit/v5/scripts/scen5.py
priority_limits/scripts/k_score.py = window/v6_5/priority_limits/review/scripts/k_score.py
priority_limits/scripts/scen5.py = kit/v5/scripts/scen5.py
review/out/fin_ctx_tentacle/entries_tentacle.json = window/v6_4/tests/out/p64_ctx_tentacle/entries_tentacle.json
scenes/tentacle_wall.py = window/v6_0/scenes/tentacle_wall.py
tests/p65/rv65.py = window/v6_0/review/scripts/rv.py (path)
```

## Test scripts of earlier rounds that are used here but not repeated

The review's runner `review/scripts/p65_all.sh` and the builder's `tests/p65/run_p65.sh` call scripts of window v6.4 and of earlier rounds: `tests/p64/t_ctx.py`, `tests/p64/t_panel_km.py` (`window/v6_4/tests/p64/`), `review/scripts/t_rv64.py` (`window/v6_4/review/scripts/`), `tests/run60.sh` (kept here), `code/tests_headless.py` (`window/v5_8/code/tests_headless.py`). They are not copied into this folder.
