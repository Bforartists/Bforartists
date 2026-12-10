# Edits made to the copied files (`window/v6_1`)

The files were copied from the work folder of the window edition and scanned for local paths, user-folder names, machine names, e-mail addresses, wording about how the work was produced, third-party rig sources and bulk. Only the edits below were made. Files not listed under a kind of edit were copied byte for byte. No figure, finding or measurement was changed. The edits follow the rules of [`../../EDITS_PUPPET_ROUNDS.md`](../../EDITS_PUPPET_ROUNDS.md) and the earlier window folders ([`../v6_0/EDITS.md`](../v6_0/EDITS.md)).

| Kind | What was done | Files |
|---|---|---|
| local path | a local drive path was replaced: in text files (reports, JSON `info` fields, text results) by a placeholder (`<work>`, `<rigs>`, `<bforartists>`, `<temp>`); in Python, shell and PowerShell scripts by an environment variable (`PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`), so the script reads the place from the environment. The work folder name `v6_1_window` was mapped onto this record (`window/v6_1`); `wp_f_plainchain` to `plain-chains` | 50 files differ from the work folder in all (some with the edits below as well) |
| process lines | short statements about how the runs were conducted on the work machine (which processes were left alone, use of version control, nothing written outside a folder) were removed from the first paragraph of `review/REVIEW.md` and of `FIX_REPORT_V6_1W.md`; no figure was in them | 2 files |
| session log names | in `review/REVIEW.md`, the names of the animator's session log files and folders were replaced by "the log of that session", "a quit save and an autosave" and similar; the findings were kept as written | 1 file |
| wording | sentences about how the work was organised were reworded to the neutral roles used elsewhere in the record (the builder, the reviewer, "a separate test run", "the regression run"): in `review/REVIEW.md` the first paragraph (who ran the regression battery), the places that named a helper run (now "a separate test run" or "regression run"), and the sentence about the copy of the v6.0 review (now says where it is published); in `code/puppet_v60_build.py` one comment line and one section title (a verb and a noun meaning "the part that coordinates the three methods"; the comment now says "Coordinates" and "the coordinator") | 3 files (listed below) |
| note | a marked note was added at the top of `TRY_ME.md`: the text is the builder's and was written before the review; the note gives the state after the review and the first hands-on (the normal-mode key finding, the patch, "nothing was tried in a real window" out of date). The builder's text below it was left as written | 1 file |
| pictures | this round has no pictures of its own. Two plots were drawn for publication from numbers that are in the texts (`pictures/v61_hold_error_raw_live_baked.png` from the builder's table "Hold error over the contact frames", whole frames, the largest listed joint per scene; `review/pictures/rv61_cost_per_held_frame.png` from review finding 2; its light-blue bars are the review's mean per frame on a second pass, the other bars per held frame on the first pass). Each plot names its source in a footnote. They show generic test figures only | 2 new files |
| index files | one row for `v6_1` in `../README.md` (the window index) and one row for window 6.1 in `../../PUPPET_ROUNDS.md` (table 3.2). Lines that read wrongly once 6.1 exists were brought up to date: "versions 5 to 6.0" now says 6.1 (title of `../README.md`; `PUPPET_ROUNDS.md` intro and folder table), "not tried in a real window: 5.7 to 6.0" now says that 5.7 to 6.1 were tested with stand-ins and seen in a real window only in the animator's hands-on tries (5.7, 5.9, 6.0, a first one with 6.1) (both files, and the matching "❓" line of `PUPPET_ROUNDS.md` section 2, which named 5.7 and 5.9 only), the 6.0 row's "no hands-on result is recorded yet" now points to the 6.1 README, `../README.md` names `v6_1_window\` | 2 files |
| left out | see `NOT_INCLUDED.md`; byte-identical copies of published files are listed in `KIT.md` | |

`../v6_0/README.md` (state line "no hands-on result is recorded yet for this version") was not changed; the hands-on with v6.0 is summarised in [`README.md`](README.md), section 2.

## Hash lists

`FREEZE.txt`, `V6_SHA256.txt` and `V61_SHA256.txt` of the work folder record the sha256 of the kit files as they were run; they equal the published ones in `../../kit/v6_1/code/` and are not repeated here. A file that carried a local path was edited as above, so its line no longer matches; files without an edit match.

## Files with a wording edit (3)

- `window/v6_1/FIX_REPORT_V6_1W.md`
- `window/v6_1/code/puppet_v60_build.py`
- `window/v6_1/review/REVIEW.md`

## Hand-over state of the code

`code/` is the work folder's current state, which equals the review patch (`review/code_patch/`): `puppet_window.py`, `puppet_v60_build.py` and `puppet_v61_live.py` with the review's changes (marked `# RV61 (finding N)`), and `puppet_v60.py` and `puppet_v60_layer.py` as the builder left them (marked `# V61w (item N)`). The diffs in `review/code_patch/` show the review patch alone. The Python files still compile and the JSON files still parse; the PowerShell launchers pass the PowerShell parser; the shell runners pass `bash -n`. Nothing was executed (Bforartists was not started when publishing).
