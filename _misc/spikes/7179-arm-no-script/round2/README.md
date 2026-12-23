# #7179: IK/FK and parent switching, closing round

The record is [RESULT.md](RESULT.md). Research prototype, not part of Bforartists.

| Folder or file | What |
|---|---|
| `code/bfa_rig_ops.py` | the operators and the Rig panel: snaps, keyed IK/FK switch, keyed parent switch |
| `code/rig_guess.py` | works out the rig description on a rig made elsewhere |
| `code/rig_guess_panel.py` | the "Set Up IK/FK" panel: guess, tick, confirm |
| `tests/kit_build/` | builder and data of the test arm (our own kit) |
| `tests/keys/`, `tests/keys_review/` | keyed switching: the builder's and the reviewer's tests |
| `tests/guess/`, `tests/guess_review/` | rigs made elsewhere: the builder's and the reviewer's tests |
| `tests/combo/` | the joined code: keyed switch on guessed rigs, plain-program reopen, the three decisions |
| `tests/final_review/` | the final check: two round trips, merged switches, staggered keys, scaled objects |
| `results/` | the JSON and text results of the joined code. "Before" numbers in the record come from earlier runs, see NOT_INCLUDED.md |
| `run_all.sh` | stages everything into a work folder and runs it headless |
| [NOT_INCLUDED.md](NOT_INCLUDED.md) | what was left out |

Comments in the code: `7179-keys` and `7179-guess` mark the two rounds, `REVIEW` marks reviewers' patches, `7179-merge`
marks decisions taken while joining them, `7179-final` marks fixes of the final check.

## Re-running

Git Bash. The test rigs are not part of this record; the scripts expect `rigs/<engine>__<subject>.blend`.

```sh
export RIG_TESTFILES=<folder that holds rigs/>
export BFORARTISTS=<path to bforartists executable>
export BLENDER=<path to a plain Blender executable>
export RIG_WORK=<scratch folder>          # optional
./run_all.sh                              # everything
./run_all.sh kit keys review              # or single stages; "kit" must run once first
```

Stages: `kit keys review guess guessreview combo decisions`. Everything runs with `-b -Y --factory-startup`: no window,
scripts stored in files stay off. Rig files are never saved over. Saved copies of the combo test are deleted after the
comparison.

The final check runs one script at a time (Bforartists or `bl` for plain Blender):

```sh
tests/final_review/rf.sh bfa <rig.blend> rf_anim.py <full path of code/> right+arm <out.json>
```

The reviewer's cause probes and rest-bend probe of the guess round (they depend on one rig's property names) are not
carried over.
