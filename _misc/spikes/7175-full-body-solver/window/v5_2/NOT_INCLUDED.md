# Not included in this folder

Folder: `window/v5_2`. Everything below was left out of the published copy of the work folder. The reports in this folder name some of these files; they exist only on the machine where the work was done.

| Left out | Count | Why |
|---|---|---|
| folders `__pycache__` | 2 | Python caches |
| folders `logs` | 1 | raw console output |
| folders `screens` | 1 | screenshots of windows (large; may show the desktop) |
| folders `session` | 1 | working copies made by the window launcher |
| folders `tmp` | 1 | scratch copies and temporary run folders |
| folders `userres* (private settings folders of single runs)` | 6 | scratch |
| JSON files over 30 KB | 2 | raw per-frame or per-move dumps; the summary tables, reports and smaller result files are kept |
| byte-identical copies | 23 | files over 3 KB that are the same bytes as a file already published elsewhere in this record; listed below with the file they equal |

The shared rig test file and the paid add-ons (Auto-Rig Pro, Rig Creator) are not part of this record, and no add-on code is in it.

## JSON files over 30 KB (path, size in KB)

```
results/win_plain_s14-s15-s16-s17.json  64
results/win_rigify_s14-s15-s16-s17.json  62
```

## Byte-identical copies (left out = kept file)

```
window/v5_2/code/check_map.py = kit/v5/code/check_map.py
window/v5_2/code/drag_op.py = kit/v5_1/code/drag_op.py
window/v5_2/code/drag_run.py = kit/v4/code/drag_run.py
window/v5_2/code/inspect_rig.py = kit/v4/code/inspect_rig.py
window/v5_2/code/launch_user.py = window/v5/code/launch_user.py
window/v5_2/code/make_tables.py = kit/v4/code/make_tables.py
window/v5_2/code/puppet.py = kit/v5_2/code/puppet.py
window/v5_2/code/puppet_tests.py = kit/v4/code/puppet_tests.py
window/v5_2/code/rigtools.py = kit/v4/code/rigtools.py
window/v5_2/code/rig_tests.py = kit/v5/code/rig_tests.py
window/v5_2/code/run_headless.py = kit/v5/code/run_headless.py
window/v5_2/code/solver_study.py = kit/v4/code/solver_study.py
window/v5_2/code/window_setup.py = kit/v5_3/review/code_window_mem/window_setup.py
window/v5_2/code/maps/rigify__biped_light.json = kit/v4/code/maps/rigify__biped_light.json
window/v5_2/code/maps/rigify__biped_light__authored_example.json = kit/v5/code/maps/rigify__biped_light__authored_example.json
window/v5_2/code/maps/rigify__biped_light__gain2_test.json = kit/v4/code/maps/rigify__biped_light__gain2_test.json
window/v5_2/code/maps/rigify__biped_light__orgbone_noread_test.json = kit/v4/code/maps/rigify__biped_light__orgbone_noread_test.json
window/v5_2/code/maps/rigify__biped_light__readorg.json = kit/v4/code/maps/rigify__biped_light__readorg.json
window/v5_2/code/maps/rigify__biped_light__v2map.json = kit/v4/code/maps/rigify__biped_light__v2map.json
window/v5_2/code/solver/skel_gen.py = kit/v4/code/solver/skel_gen.py
window/v5_2/code/solver/solve_gen.py = kit/v4/code/solver/solve_gen.py
window/v5_2/code/solver/solve_puppet.py = kit/v5_2/code/solver/solve_puppet.py
window/v5_2/results/plain_map.json = kit/v5/results/s2_plain/joints/maps/A_auto.json
```

