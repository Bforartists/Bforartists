# Edits made to the copied files (kit, window, variety, plain-chains, pins)

Every file copied into these folders was scanned for local paths, user-folder names, machine names, e-mail addresses, wording about how the work was produced, third-party rig sources and bulk. Only the edits below were made. Files not listed under a kind of edit were copied byte for byte. No figure, finding or measurement was changed.

| Kind | What was done | Files |
|---|---|---|
| local path | a local drive path was replaced: in text files (reports, JSON `info` fields, text results) by a placeholder: `<work>`, `<rigs>`, `<setup notes>`, `<test file>`, `<bforartists>`, `<temp>`; in Python, shell and PowerShell scripts by an environment variable (`PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`), so the script reads the place from the environment. The folder names under the work folder were mapped onto this record (`v5_3` to `kit/v5_3`, `v5_3_window` to `window/v5_3`, `variety` to `variety`, `wp_f_plainchain` to `plain-chains`, `wp_g_pins` to `pins`) | 2556 files |
| wording | a sentence about how the work was organised was reworded to the neutral roles used elsewhere in the record (the tester, the reviewer, the builder, "the test instructions", "other jobs"); the instruction file `ENGINE_BRIEF.md` was renamed `TEST_INSTRUCTIONS.md` as in `puppet-round/` | 28 files (listed below) |
| rewritten by hand | single lines about folders outside the work folder, about tools, or about who did what | 11 files (listed below) |
| left out | complete rig inspection dumps over 30 KB (bulk of rigs made by third-party add-ons or of whole rig files) | see each folder's `NOT_INCLUDED.md` |

## Hash lists

`FREEZE.txt`, `V6_SHA256.txt`, `V61_SHA256.txt` and similar lists record the sha256 of the files as they were run. A file that carried a local path was edited as above, so its line no longer matches; files without an edit match. The result files record the sha256 of the original `puppet.py` they ran with. The original code is the code of the numbers; the edit changed only the path or a comment.

## Wording edits (28 files)

- `kit/v4/TEST_INSTRUCTIONS.md`
- `kit/v4/MAP_GUIDE.md`
- `kit/v4/PUPPET_REPORT_V4.md`
- `kit/v4_1/TEST_INSTRUCTIONS.md`
- `kit/v4_1/MAP_GUIDE.md`
- `kit/v4_1/PUPPET_REPORT_V4_1.md`
- `kit/v4_1_engines/arp/ENGINE_PUPPET_V4_1.md`
- `kit/v4_1_engines/rigcreator/ENGINE_PUPPET_V4_1.md`
- `kit/v5/TEST_INSTRUCTIONS.md`
- `kit/v5/MAP_GUIDE.md`
- `kit/v5/PUPPET_REPORT_V5.md`
- `kit/v5/scripts/report_stage1.tpl`
- `kit/v5/scripts/report_stage2.tpl`
- `kit/v5_1/MAP_GUIDE.md`
- `kit/v6/review/REVIEW.md`
- `variety/BRIEF.md`
- `variety/REVIEWER.md`
- `variety/arp/review/REVIEW.md`
- `variety/cloudrig/review/REVIEW.md`
- `variety/mixamo/review/REVIEW.md`
- `variety/quadruped/review/REVIEW.md`
- `variety/rigcreator/REPORT.md`
- `variety/rigcreator/review/REVIEW.md`
- `variety/tube/REPORT.md`
- `variety/tube/review/REVIEW.md`
- `window/v5_5/review/REVIEW.md`
- `window/v5_6/FIX_REPORT_V5_6.md`
- `window/v5_7/review/REVIEW.md`

## Files rewritten by hand (11 files)

- `kit/v6/review/REVIEW.md`
- `variety/BRIEF.md`
- `variety/REVIEWER.md`
- `window/v5_4/TRY_ME.md`
- `window/v5_5/TRY_ME.md`
- `window/v5_6/FIX_REPORT_V5_6.md`
- `window/v5_7/FIX_REPORT_V5_7.md`
- `window/v5_7/review/REVIEW.md`
- `window/v5_8/FIX_REPORT_V5_8.md`
- `window/v5_9/FIX_REPORT_V5_9.md`
- `window/v5_9/code/puppet_v59.py`
