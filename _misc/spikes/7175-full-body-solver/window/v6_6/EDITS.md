# Edits made to the copied files (`window/v6_6`)

The files were copied from the work folder of window v6.6 (and the two Rigify plots of the soft-limits work) and scanned for local paths, user-folder names, wording about how the work was produced, bulk and binary files. Files not listed here were copied byte for byte after the path rule. No figure, finding or measurement was changed. The rules are those of [`../v6_5/EDITS.md`](../v6_5/EDITS.md).

| Kind | What was done |
|---|---|
| local path | local drive paths in text files became placeholders (`<work>`, `<rigs>`, `<bforartists>`, `<temp>`); in Python, shell and PowerShell scripts the places are read from `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`. The work folder name `v6_6_window` is `window/v6_6` |
| launcher | `launch_user_window.ps1`: `-NativeDir`, `-NativeShim`, `-NativeBoot` default to "" and a line throws when one is empty with `-Native 1|shadow` (as in v6.4 and v6.5) |
| wording | sentences about the work machine and who ran the review were reworded to neutral statements (other processes on the machine were not touched; timings come from a shared machine); a sentence naming the review request now says "review request" or "instructions"; the sentence about the solver builder's report now says the report is not part of this record |
| added files | `README.md`, `NOT_INCLUDED.md`, `EDITS.md`, `review/code_patch/*.diff` (diffs between the code before and after the review patch, made when publishing) |
| left out | see `NOT_INCLUDED.md` |
| marked note | a marked note on top of `FIX_REPORT_V6_6W.md`: the text is the builder's, written before the review; the code here is the patched state; files named in it that are not published are listed in `NOT_INCLUDED.md` |
| unchanged names | the work folder name `wp_l_softlimits` appears in one comment of `code/solver/solve_priority.py` and was left (code is copied as it ran) |
