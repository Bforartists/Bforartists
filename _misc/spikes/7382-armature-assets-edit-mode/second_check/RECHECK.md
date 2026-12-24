# Second look at #7382 after the fix round

Headless only (`-b -Y --factory-startup`), on a copy of the round's folder. No window was opened. Nothing in the code was changed.

## Verdict

**Push after these fixes.** Two are needed in the record (1 and 2), one in the code or, if left, one honest line in the record (3). Nothing private was found in the text or the pictures.

## Findings

| # | Severity | Where | What | Proposed fix |
|---|---|---|---|---|
| 1 | Medium (record) | `FINDINGS.md:7` | "35 of 35" joints on "the eight clean test rigs" matches no count. The table under it adds up to 37 of 37 (seven rigs, the wing twice). The headless rerun gives 34 of 34 on the seven rigs. | "On the seven clean test rigs the wizard proposed every joint right (34 of 34)". `second_check/REVIEW.md:41` quotes the old number. |
| 2 | Low (record) | published `second_check/REVIEW.md:108` | Names `7382_second_check.diff`; the published file is `7382_second_check.diff`. | Rename the file or correct the name. |
| 3 | Medium (code) | `bias.py`, `by_body()` and the arm order in `decide()` | An arm hanging at 80, 85 or 90 degrees comes in with the hand as the shoulder: the middle of the body is nearer to the hand. It opens the adjust mode, F turns it back. Without other bones, or after a leg, this was so before the fix round at 90 degrees. With the user's own plain chest and shoulder bones in the armature it is **new**: right at 90 degrees before, wrong now. The record's 16 of 16 stops at 75 degrees. | In `by_body()`, for an arm, give no answer when the chosen end is the lower one and not above the middle of the body (`recheck\proposed_bias_fix.diff`, two lines). Tried on a copy, see below. Else say it in FINDINGS 3.3. |
| 4 | Low (code) | `bias.py` header text | Says the mesh's evidence comes before the armature for arms. True, but the body still comes before the mesh, which is what goes wrong in 3. | Say the order: socket, body, mesh, armature. |
| 5 | Low (code) | `contract.py`, `outside_limb()` | Controls that nothing links to the limb are counted as "not part of this limb" (pole and FK controls of the arm with clavicle, `ik` of the leg with gaps). Constraint targets in another armature are matched by bone name only. | Note in the README; check `con.target == rig`. |
| 6 | Low (code) | `space_view3d.py`, `_bfa_call_hook` and the label hook loop | A hook object that cannot be hashed still gets through the guard (TypeError). A label hook that returns something other than a pair fails outside the guard (read in the code). | Remember `id(hook)` or the name; not needed for this push. |
| 7 | Low (record) | `run_fix.sh:2-3` | "the reviewer's headless tests", "my new tests": working notes. | "the second check's tests", "the new tests". |

## Numbers

| Test | Claimed | Measured |
|---|---|---|
| `test_register.py` | passes | passes |
| Hooks on / off | 1 / 0 | 1, 1, 1 / 0, 0, 0; hidden tags empty after |
| Raising hook, 5 calls | printed once | 1 traceback, 1 remembered; KeyboardInterrupt and SystemExit pass through |
| `rv_relaxed` | 16 of 16 | 16 of 16 |
| `b1`: robot, alien, skeleton arm | 84, 27, 27 | 84 of 84, 27 of 27, 27 of 27 (3 of them the short measure) |
| `b4`, male | 16/16, 12/12, 8/8 | the same |
| `f1_limb` | warning on save, no splitting | 0 bones outside on the 7 clean rigs, 4 on the chest with two arms; both ways of saving return the warning |
| `f2_squeeze` | "too short from this socket" | 690 mm fine; with F 60 mm, doubtful, with that reason |
| `w0_headless` | all save, 0.0001 mm at rest | all 7 save, 0.0001 mm at most, 34 of 34 joints |
| Warning on full rigs, 222 to 338 bones | none | 20 to 43 ms once, then 0.04 ms per redraw |

Hanging arm, two aims per case, light biped:

| Other bones in the armature | Angle | Before the fix round | Now | With the proposed fix |
|---|---|---|---|---|
| none | 75 | right | right | right |
| none | 90 | wrong | wrong | right |
| leg | 75 | wrong | right | right |
| leg | 90 | wrong | wrong | right |
| own chest and shoulder bones | 75 | right | right | right |
| own chest and shoulder bones | 90 | right | **wrong** | right |

At 80 and 85 degrees: wrong now, right with the proposed fix; not run on the code from before the fix round. With the fix, `b1`, `b2` and `b4` give the same results, and an arm raised by 60 degrees stays right.

## The staged commit

- Add-on text files equal the work folder (line endings aside). `parts.blend` and the three pictures are not in the commit. The committed `parts.blend` is not the file the round tested with; `rv_relaxed` and `f2_squeeze` give the same output with the committed one, and `t3_parts` passes.
- `space_view3d.py` equals the work folder's copy. Every hunk is marked with a reason, except the one-line `classes` entry, which points to the class comment.
- Scan of all added text lines: no drive letters, user folders, names, e-mail addresses, web links, business words, or words about how the work was made. "maintainer" appears 6 times as a role: false positives. Short names of rig generators appear in test file names (`arp_leg`, `cloudrig_leg`); the published records already name these generators.
- The nine pictures show no path or name.
- To confirm by whoever knows the file: `arms_test.blend` is named 16 times or more; the file is not included and no source is given.

## Not checked

Everything that needs a window: Enter at the name step, the Adjust button in the bar, the warning's place on screen, frame rates, header pictures (code read only). The kit spine as the other part did not build in the hanging arm test, so sockets with a hanging arm are not covered. The full headless set, `b4` against the record for bodies other than those it prints, the timing table, and the text of `PART_CONTRACT.md`.

Scripts and logs are in `recheck\`; the test copy they ran on was removed.

## Afterwards

Findings 1, 2, 3, 4 and 7 were corrected before this record was published, and the two hook guard points of finding 6 as well. For finding 3 the proposed change went into `bias.py`; the which-way-up tests gave the same results afterwards, except the rule named on three drops on the dense sculpt (see `FINDINGS.md` 3.3). Finding 5 is listed in `FINDINGS.md` under what is rough.
