# Not included in this folder

Folder: `window/v6_11`. Everything below was left out of the published copy, or is needed to run the tool and is not here. The spec and the reviews name some of these files; they exist only on the machine where the work was done. Earlier rounds left out similar things, see [`../v6_6/NOT_INCLUDED.md`](../v6_6/NOT_INCLUDED.md).

## Needed to run the tool, and not shipped: the rig files

The launchers and the tests open one `.blend` file per test rig. None of them is in this folder. `try.ps1` looks for them as `<rig>.blend` in the folder named by `$env:PUPPET_RIGS` (default: a `rigs` folder next to the scripts).

| Rig name used here | Where it comes from |
|---|---|
| `body_male`, `body_female` | the stylised bodies in [`_misc/spikes/7173-test-characters/files/`](../../../7173-test-characters/files/): `body_male_stylized__rigify.blend`, `body_female_stylized__rigify.blend` (CC0 meshes, Rigify rig). Save a copy as `body_male.blend` and `body_female.blend`. |
| `body_male_real`, `body_female_real` | `body_male_realistic__rigify.blend`, `body_female_realistic__rigify.blend` in the same folder (13 MB each; the Multires modifier has 3 levels, all on). Save as `body_male_real.blend` and `body_female_real.blend`. |
| `biped_light`, `biped_heavy` | `biped_light__rigify.blend`, `biped_heavy__rigify.blend` in the same folder. Save as `biped_light.blend` and `biped_heavy.blend`. |
| `mixamo_light`, `mixamo_male` | **not published.** They are a game skeleton with a control layer made with the Mixamo add-on's control rig on the same CC0 meshes (the light biped and the stylised man); the notes `CHARACTERS.md` in the same folder (section "Mixamo add-on control rig") describe that rig. The tool reads these two with the automatic map (`auto`), so any similar skeleton works for a first try. |
| `tube_arm` | built by [`make_tube_arm.py`](make_tube_arm.py) (own work, a tube with three bones, two of them bendy): `bforartists -b --factory-startup --python make_tube_arm.py -- maps\tube_arm.blend` |

The CC0 test characters carry their own notes and licences in `7173-test-characters/README.md`.

**The maps in `maps/` name objects inside these files** (`armature` and `meshes` in each `map_<rig>.json`, `armature` in `launch_tube_arm.json`). The object names are the ones in the CC0 files: for example the Rigify armature of the stylised man is called as in the file, not renamed. If you rename an object, change the name in the map too. The maps themselves are the hand-made Rigify maps (version 3) that the tool uses for the Rigify rigs; see the open question about maps in the spec.

## Left out on purpose

| Left out | Why |
|---|---|
| Blender files (`.blend`) of any kind: rigs, session copies, `*_prebake.blend` and `*_baked.blend` saved by the animation runs | the rigs are named above; the rest are working copies |
| `session`, `tmp`, `logs`, `screens`, `userres*`, `k_out`, `anim_out`, `__pycache__`, `*.err.txt`, `*.out.txt` | scratch folders and raw console output of single runs; the result lines are in `results/` |
| Screenshots other than the eight in `pictures/` | the final runs wrote about 750 pictures (every rig, every check); eight were chosen and looked at one by one |
| The full logs | only the `MT|` result lines are published, one file per run |
| `chain_*.sh`, `final_runs.sh`, `runall.sh`, `runsc.sh`, `t_a.sh`, `t_bb.sh`, `t_f.sh`, `t_g4.sh`, `t_i.sh`, `s7.sh`, `summ.sh`, `table.sh`, `anim_report.py`, `anim_sheet.py`, `look_sheet.py`, `sheet.py` | scripts that only replay one builder's run, or make contact sheets and tables from the logs. The runners that a step in `TRY_ME.md` or `README.md` uses are published |
| `launch_bb_window.ps1`, `try_bb.ps1`, `code/launch_window.ps1` | older launcher variants for single test parts |
| Probe and study scripts of earlier rounds (`code/probe_*.py`, `bend_diag*.py`, `show_*.py`, `summarize_*.py`, `compare_head.py`, `solver_study.py`, `rig_tests.py`, `puppet_tests.py`, `tests_headless.py`, `win_test*.py`, `drag_run.py`, `drag_op.py`, `run_headless.py`, `check_map.py`, `map_fix.py`, `inspect_rig.py`, `make_*.py`, `puppet_v59.py`, `rigtools.py`) | nothing in the window tool or its tests imports them; they belong to the headless kit of earlier rounds (see [`../../kit/`](../../kit/)) |
| `_rough_code_unused`, `code/icons_png` | unused drafts, and the sources of the pin icons (the finished tool icon `code/icons_dat/puppet_pose.dat` is published) |
| The extra rig maps `rigify__biped_light__*_test.json`, `__v2map.json`, `__authored_example.json` | test variants; the two maps the window loads are in `code/maps/` |
| `code/FREEZE.txt`, `code/V6_SHA256.txt`, `code/V61_SHA256.txt`, `code/V6_ORIGIN.txt` | hash lists of the earlier kit freeze |
| The C++ solver experiment (`puppet_native.pyd`, shim, boot script) | not part of this round; the launcher's `-Native` switch stops with a message without it |
| The work folders named in the spec and the reviews (`v6_11_polish`, `v6_11_pfix_input`, `v6_11_pfix_keys`, `v6_11_scalemerge`, `v6_11_anim`, `v6_11_cache`, `v6_11_scale`, `v6_11_fix`, `v6_11_base`, `v6_11_merged_base`, `v6_11_review/snapshot`) | the spec and the reviews quote their logs; those logs and code copies are not published. The final build's own result lines are in `results/` |
| `SPEC_puppet_pose_v6_11_r2.md` and the first version of the spec | revision 3 replaces them |
| `review/REVIEW_4.md` | the review of the final build is still being written |
| Earlier rounds v6.7 to v6.10 as folders | their changes are in this folder; the earlier published rounds are in `../v5/` to `../v6_6/` |
