# Edits made to the copied files (`window/v6_0`)

The files were copied from the work folder of the window edition and scanned for local paths, user-folder names, machine names, e-mail addresses, wording about how the work was produced, third-party rig sources and bulk. Only the edits below were made. Files not listed under a kind of edit were copied byte for byte. No figure, finding or measurement was changed. The edits follow the rules of [`../../EDITS_PUPPET_ROUNDS.md`](../../EDITS_PUPPET_ROUNDS.md).

| Kind | What was done | Files |
|---|---|---|
| local path | a local drive path was replaced: in text files (reports, JSON `info` fields, text results) by a placeholder (`<work>`, `<rigs>`, `<bforartists>`, `<temp>`); in Python, shell and PowerShell scripts by an environment variable (`PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`), so the script reads the place from the environment. The work folder name `v6_0_window` was mapped onto this record (`window/v6_0`); `wp_f_plainchain` to `plain-chains` | 211 files (192 plus 19 of the review's kit and regression scripts) |
| process lines | short statements about how the runs were conducted on the work machine (which processes were left alone, use of version control) were removed from the first paragraph of `review/REVIEW.md` and of `FIX_REPORT_V6_0.md`; no figure was in them | 2 files |
| correction | a dated, marked "Correction" note was added to `review/REVIEW.md` under "Verdict in short": the review's "5 of 6 blind cases" is 4 of 6 by its own tables; the note gives the six numbers and what the two large ones measure. The reviewer's sentence was left as written | 1 file |
| wording | sentences about how the work was organised were reworded to the neutral roles used elsewhere in the record (the builder, the reviewer, "the test instructions", "separate test runs", "the regression run"): two phrases in `FIX_REPORT_V6_0.md` (who asked for a read-only look at an earlier findings file, and who described the NLA strip type), two phrases in `review/REVIEW.md` (who ran the kit battery and the regression runs, and who found the missing-end bug first), and one comment line and one section title in `code/puppet_v60_build.py` (a verb and a noun meaning "the part that coordinates the three methods"; the comment now says "Coordinates" and "the coordinator") | 3 files (listed below) |
| index files | one row for `v6_0` in `../README.md` (the window index) and one row for window 6.0 in `../../PUPPET_ROUNDS.md` (table 3.2). Lines that read wrongly once 6.0 exists were brought up to date: "versions 5 to 5.9" now says 6.0 (title of `../README.md`; `PUPPET_ROUNDS.md` intro, overview and folder table), "not tried in a real window: 5.7 to 5.9" now includes 6.0 (both files), "no independent review of kit v6.1" now points to the kit runs of the v6.0 review, `../README.md` names `v6_0_window\`, the diffs in `code_patch` and the 72 KB picture | 2 files |
| left out | see `NOT_INCLUDED.md`; byte-identical copies of published files are listed in `KIT.md` | |

## Hash lists

`FREEZE.txt`, `V6_SHA256.txt` and `V61_SHA256.txt` of the work folder record the sha256 of the files as they were run; they equal the published ones in `../../kit/v6_1/code/` and are not repeated here. A file that carried a local path was edited as above, so its line no longer matches; files without an edit match. The code files that carry the numbers were edited only in paths or in the comment named above.

## Review scripts of the kit and regression runs

`review/kit/scripts/` and `review/reg/scripts/` were added after the first copy, because `KIT_RESULTS.md` and `REG_RESULTS.md` name them (`flip.py`, `battery.sh`, `run_rig.py` and others). Same rules: paths as above (19 files), no other edit; three files equal published files and are listed in `KIT.md`.

## Files with a wording edit (3)

- `window/v6_0/FIX_REPORT_V6_0.md`
- `window/v6_0/code/puppet_v60_build.py`
- `window/v6_0/review/REVIEW.md`

## Local-path edits (211 files)

The full list is the set of files whose text differs from the work folder after replacing the placeholders; every launcher, runner and script of `tests/` and `review/scripts/` is in it. The Python files still compile and the JSON files still parse; the PowerShell launchers pass the PowerShell parser; the shell runners pass `bash -n`. Nothing was executed (Bforartists was not started when publishing).

## Hand-over edits that are part of the code, not of the publishing

`code/puppet_window.py` is the work folder's current file: the review patch plus one line (the sidebar property `contacts_how`, the choice of the contact method, is no longer drawn; marked `# RV60 (finding 15)`). `launch_user_window.ps1` sets `PUPPET_CHEST_HOLD_W` to `0.01` unless it is already set (marked `# RV60`). The diffs in `review/code_patch/` show the review patch alone, without these two edits.
