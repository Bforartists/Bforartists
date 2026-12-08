# Run plan: the measurer on the controlled master file

Second test of the measurer. Written for the people who run the measurer per engine and for their reviewers.
Everything here was set up and tried on three Rigify files only (`rigify__biped_light`, `rigify__leg_single`, `rigify__quad_dog`). No other file has been measured.

## 0. Ground rules

- The measurer is **frozen**: `code/frozen/measure_frozen.py`, sha256 `5a8c264d...bf99` (all five frozen files and their hashes are in `code/frozen/SHA256.txt`; the sha is the one in the earlier experiment's freeze record). Do not edit it. If you want to change a rule, write a new file next to it with a new name, state the hash, and say which file it replaces. Anything tuned on a file you have already scored does not count as a result for that file.
- **Truth before results.** Write and verify `truth/<id>.json` before you open any measurer output for that file (see TRUTH_GUIDE.md).
- Run only like this: background mode, `--factory-startup`, a fresh `BLENDER_USER_RESOURCES`, nothing written outside your own work folder, never save a split file. `code/run_one.sh` does exactly this.
- Do not touch other processes.

## 1. The commands

Run from Git Bash (forward slashes). `W=<work folder>`.

| Step | Command | Output |
|---|---|---|
| measure one file | `bash $W/code/run_one.sh <id> mF` | `results/mF_<id>.json`, `results/mF_<id>_resp.npz`, `logs/mF_<id>.log` |
| measure a list | `bash $W/code/run_set.sh mF <id> <id> ...` | the same, plus one DONE line per file |
| what the measurer reported (no truth needed) | `python $W/code/summarize_run.py mF <id> > $W/results/summary_mF_<id>.txt` | per-bone best control, IK candidates, switches, cost |
| check the truth table by posing | see TRUTH_GUIDE.md section 5 | `<out>.json` |
| score against a truth table | `python $W/code/score_master.py mF <id>` | printed misses, `results/scoreM_mF_<id>.json` |
| score against another truth file | `python $W/code/score_master.py mF <id>:<truth file stem>` | |

`<id>` is the split file name without `.blend` (for example `arp__biped_light`). `mF` is the result tag; use another tag if you run again (the earlier tag is overwritten otherwise).

What `run_one.sh` runs (so it can be repeated without the script):
```
set TEMP, TMP to <work>/tmp ; set BLENDER_USER_RESOURCES=<work>/userres/<id>
"<bforartists executable>" -b --factory-startup <rigs folder>/<id>.blend --python <work>/code/run_master.py --python-exit-code 1 -- <id> mF
```
Check after every run (`run_set.sh` prints them):
1. The log line `rig <name> <n> armature of the bound mesh`: the name must be the generated rig (`ARP RIG ...`, `CLOUD RIG ...`, `RC RIG ...`, `MX RIG ...`, `RIG ...`), not a metarig, not a control-shape rig.
2. `DONE ... unchanged True []`: the rig was left as it was. If it says False, the result is not valid.
3. No `Dependency cycle` lines in the log. The earlier experiment found that a cycle makes responses lag one step; if the log has them, rerun with the same command and compare (results are deterministic: three repeat runs of each of the three Rigify files gave bit-identical response arrays).
4. `evals` and `sec` against the table in section 3.

## 2. Which files, in which order

The point of the master file: **same engine with different bodies** (is the result a property of the engine or of the body?) and **same body with different engines** (is the result a property of the engine?). Humans have 22 scored joints, which is where the earlier experiment's numbers (17 to 19 of 22) can be compared. Non-human subjects test whether the approach carries beyond bipeds.

Round 1 (seconds to about a minute of computing per engine; Rig Creator `biped_light` has 962 bones, 40 to 120 s estimated): the cross-engine row and the smallest part.
| File per engine | Why |
|---|---|
| `<engine>__biped_light` | Same body, five engines: the cleanest engine comparison. 22 joints. |
| `<engine>__leg_single` | Four joints, runs in seconds. Tests parts without a torso, calibrates the time, and the truth table is written in minutes. |

Round 2 (same engine, other bodies and subject types):
| File | Why | Engines |
|---|---|---|
| `biped_heavy` | Same rig type as the light biped but with fingers, clothes and heavy weights: does body detail change the answer? | all 5 |
| `body_male_realistic`, `body_female_stylized` | Real body meshes on the same rig template: body shape against engine. Two bodies are enough: for Rig Creator and Mixamo the rigs are the same on all seven humans (962 and 98 or 168 bones), only mesh and weights differ. Run one extra body there (`body_female_realistic` for Rig Creator: the largest rest offset, 6.7 mm). | Rigify, ARP, CloudRig: both; Rig Creator, Mixamo: one |
| `quad_dog` | Non-human with a spine chain, four legs. About 30 joints. | Rigify, ARP, CloudRig, Rig Creator (no Mixamo file) |
| `wing_bird` | FK chains (wings, feathers), tail. Tests chain scoring. | same four |
| `leg_digitigrade` | One more bend per leg than a human. | same four |
| `hand_realistic`, `head_stylized` | A hand (15 finger joints) and a head. Head files with face rigs are large (CloudRig 901 bones): run last. | same four |

Left for later (little new information, higher cost): `biped_tail` (same as light plus a tail chain), `quad_horse`, `wing_dragon`, `body_female_realistic`/`body_male_stylized` on Rigify/ARP/CloudRig, `leg_pair`, `foot_realistic`, `head_animation_realistic`. Run them only if round 1 and 2 leave a question that one of them would answer.

## 3. What it costs

Measured on three files (same machine, build `5.4.0 Alpha daac4b00d943`, three repeats each, collect time without Blender start-up of about 1 s):

| File | Pose bones | Deform | Candidate controls | Evaluations | Time (collect) | ms per evaluation |
|---|---|---|---|---|---|---|
| `rigify__leg_single` | 49 | 6 | 17 | 365 | 0.16 s | 0.32 |
| `rigify__biped_light` | 222 | 35 | 76 | 2690 | 3.1 s | 1.02 |
| `rigify__quad_dog` | 283 | 46 | 95 | 2675 | 4.0 s | 1.31 |

Estimate for all 79 files from bone counts (`code/cost_estimate.py`, `results/cost_estimate.json`): time is about `candidates x evaluations per candidate x ms per evaluation`, with ms per evaluation about 0.0047 ms per pose bone, evaluations per candidate 18 to 37 (28 typical, 5 to 6 for a rig without IK/FK states) and candidates 0.34 of the bones for Rigify (0.31 to 0.35 over four Rigify rigs) but near 1.0 for the first test's 2216-bone production rig and cartoon rig of the earlier experiment. The time therefore grows with the square of the bone count.

| Engine | Files | Estimate, Rigify-like (candidates 0.34 of bones) | Estimate, all bones are candidates | Largest file |
|---|---|---|---|---|
| Rigify | 18 | 2 min | 6 min | `body_male_realistic`, 706 bones: 22 s to 66 s |
| Auto-Rig Pro | 18 | 1.5 min | 4.5 min | `wing_dragon`, 700 bones |
| CloudRig | 18 | 2.5 min | 7 min | `head_stylized`, 901 bones: 36 s to 107 s |
| Rig Creator | 18 | 5 min | 14 min | seven human files with 962 bones: 41 s to 122 s each |
| Mixamo | 7 | 7 s | 21 s | 168 bones |
| all 79 | | **about 11 min** | **about 33 min** | |

Add about 2 s per file for start-up. The model underestimates the three timed files by up to 40 % (`biped_light`: model 2.2 s, measured 3.1 s), so read the numbers as "minutes, not hours". It was not tested on a rig with many drivers; the earlier experiment's heavy rig took 12.7 ms per evaluation at 2216 bones, which this model reproduces, but ARP and CloudRig rigs may have more drivers per bone than Rigify. After the first ARP, CloudRig and Rig Creator file, compare `evals` and `sec` with the model and correct it. The recommended rounds 1 and 2 add up to about 1 to 3 minutes of computing for Rigify, ARP and CloudRig each, 3 to 8 minutes for Rig Creator (the 962-bone humans), seconds for Mixamo. **The time that matters is the human time for the truth tables**, not the computing time.

Result files are small (a few hundred kB per file for these three; the 91 MB of the earlier heavy rig came from 2200 candidates). Folder limit 1 GB: delete `_resp.npz` files only after the scores are final.

## 4. What each per-engine tester writes

1. **Read the engine's notes** in `texts/RIG_NOTES.txt` and the rig itself: `code/dump_rig.py` writes every bone with parent, collections, locks, constraints and custom properties to JSON; the engine's UI or text blocks (Rigify `*_ui.py`, `cloudrig.py`) name the switches. Run it as `bforartists ... --python code/dump_rig.py -- "<rig object>" <out.json>`.
2. **Truth for `biped_light` first**, then verify it by posing (TRUTH_GUIDE.md sections 2 and 5). Truth for the other human subjects of the same engine usually has the same control names (same template): write them by script from the first table, then pose-verify each one. Truth for non-human subjects needs its own joint list (TRUTH_GUIDE.md section 4).
3. **Run** round 1, then round 2 (section 1). **Then score** (`score_master.py`). Do not look at results before the table is verified.
4. **Report, per engine,** in one file:
   - a table with one row per file: joints in the list, A strict, A valid, A any route, A in qualifying list, IK ends found, poles found, IK/FK switches found, body control right or wrong, evaluations, seconds, rig unchanged;
   - a cross-subject table (engine fixed: which subjects are better or worse and why) and, for round 1, the cross-engine row for `biped_light` that the reviewers will put together;
   - every missed joint with a cause from this list: truth control not valid on re-posing, valid but another valid control was chosen, truth control missing from the qualifying list, wrong switch state, IK false positive, switch not found, joint without bone of its own, rig defect;
   - **hand corrections:** the number of joints a user would have to correct by hand, counted per file as 22 minus A any route (or the list size minus it);
   - what the earlier experiment found on a comparable item (17 to 19 of 22 on untuned rigs; control valid in 189 of 198 joints; failure causes: helpers ranked first, parent/twin controls, world-space targets, spines without own controls) and whether it repeats;
   - what was not checked.
5. **Do not tune.** A rule change, a new threshold, another ranking: new file, new name, run on a rig you have not looked at, state it in the report. If you try one, report the leave-one-engine-out number, not the fit.
6. Defects already known (from the earlier experiment, reproduced here on Rigify): the measurer reports the state with all switches flipped for a joint where one limb switch would do (`foot_fk.L` shown at state 1 on `biped_light`); the pole switch is never switched on (poles found 0 of 4 on the Rigify biped although the pole controls work when switched on); false IK ends (`forearm_tweak`, `shin_tweak`, `foot_spin_ik`). Counting these again for each engine is not new information; note whether they appear.

## 5. What each reviewer should attack

A reviewer gets the truth tables, the result files and the report, and reruns with their own code where they can.
1. **The truth tables.** Re-pose a sample (at least a third of the claims, all `primary: null` and `reject` entries, every spine and every IK-route entry) with a different step (0.1 and 0.4 rad) and in a different state of the other switches. Look for: a `primary` that is valid but not the control the engine's UI offers; a `reject` that passes at another state; a joint with null that has a valid control the author did not try. A table that fails re-posing makes every score against it void.
2. **The choice of `primary`.** Where several controls pass, was the engine's design used or the author's taste? Look at bone collections, UI text, which controls are selectable and visible.
3. **The scoring.** Joint to bone mapping (twist segments, ORG against DEF, virtual joints), rows where the measured control equals a helper that happens to be valid, `A any route` counted where the measurer's state does not match the route.
4. **The run.** Hash unchanged, rig name right (not a metarig), dependency cycles, scripts-off effects on drivers (does the IK/FK switch of the engine change the response of the limb at all in this headless setup? If it does not, FK and IK results are not valid), file not saved, repeat run bit-identical.
5. **Claims of "works" or "fails".** A claim from a single file or a single subject is not an engine result. A comparison between engines on `biped_light` is about the engine only when the joint lists and truth rules are the same (same 22 joints, same rule for twist segments, same definition of primary).
6. **Overfitting and drift.** Were any measurer rules changed after seeing a result? Is the earlier "pass mark" (4 of 5 rigs with no hand correction) judged the same way as before, or was the definition moved?
7. **Whether the body-shape and engine questions are separated.** Any statement that a score "depends on the engine" needs the same engine on at least one other body; any statement that it "depends on the body" needs another engine on that body.
