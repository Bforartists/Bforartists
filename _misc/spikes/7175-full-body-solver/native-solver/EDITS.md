# Edits to the copied files

Everything else is byte-identical to the work folder (the C++ sources in `cpp/` and `review/cpp/` are unchanged, and the result tables are unchanged except the path placeholders listed below). The edits are made for publishing; nothing was run after them (Bforartists was not started). Python files compile, JSON files parse, shell scripts pass `bash -n`; the `.bat` files were not run.

General rules applied:

- Local folders were replaced by placeholders in text and result tables (`<work>`, `<bforartists>`, `<puppet window v6.1>`), and by environment variables in scripts so they still parse: `NS_WORK`, `BFORARTISTS`, `PUPPET_CODE`, `PUPPET_TESTS` in `.py` and `.sh` (the shell scripts stop with a message if a required variable is not set); `%VCVARS64%`, `%BFA_SRC%` and a `cd` relative to the script in `.bat`.
- `review/REVIEW.md`: one sentence about the machine reworded to "a shared workstation, other jobs running, CPU load 8-80 %"; four phrases that described how the Live frame is built were reworded in plain terms ("Python glue code", "how the Live frame is built", "the way the frame is built"); the internal work-folder label was removed from the title; one sentence about other processes on the machine was removed from the first paragraph.
- The C++ sources are not edited. Their header comment says "see REPORT": that is the builder's narrative report, which was never saved as a file (see `README.md`, 3.1).
- `README.md`, `NOT_INCLUDED.md` and `EDITS.md` are new.

| File | Edit |
|---|---|
| `review/REVIEW.md` | machine sentence and four phrases reworded, title label and one sentence removed (see the general rules) |
| `review/out/compare_recorded.txt` | path placeholder (5x) |
| `review/out/pyprof_plain_drag.txt` | path placeholder (14x); path placeholder (10x) |
| `review/scripts/agg_bench.py` | path from environment variable NS_WORK (1x) |
| `review/scripts/build_fast.bat` | vcvars64.bat taken from %VCVARS64% (1x); cd to the cpp folder next to this script folder; Bforartists source folder from %BFA_SRC% (1x); rem line added: the two environment variables |
| `review/scripts/build_grab.bat` | vcvars64.bat taken from %VCVARS64% (1x); cd to the cpp folder next to this script folder; Bforartists source folder from %BFA_SRC% (1x); rem line added: the two environment variables |
| `review/scripts/build_review.bat` | vcvars64.bat taken from %VCVARS64% (1x); cd to the cpp folder next to this script folder; Bforartists source folder from %BFA_SRC% (1x); rem line added: the two environment variables |
| `review/scripts/pyprof.py` | path from environment variable PUPPET_CODE (1x); path from environment variable NS_WORK (1x) |
| `review/scripts/pyreplay.py` | path from environment variable PUPPET_CODE (1x); path from environment variable NS_WORK (1x) |
| `review/scripts/run_bench_review.sh` | path from environment variable NS_WORK (1x); path from environment variable BFORARTISTS (1x); guard lines added: the environment variables are required |
| `review/scripts/run_bf_review.sh` | PUPPET_CODE taken from the environment (1x); path from environment variable NS_WORK (1x); path from environment variable BFORARTISTS (1x); guard lines added: the environment variables are required |
| `review/scripts/rv_profile.py` | path from environment variable PUPPET_TESTS (1x) |
| `review/scripts/rv_record.py` | path from environment variable PUPPET_TESTS (1x); path from environment variable NS_WORK (1x) |
| `scripts/aggregate_bench.py` | path from environment variable NS_WORK (3x) |
| `scripts/bf_profile.py` | path from environment variable PUPPET_TESTS (1x) |
| `scripts/bf_record.py` | path from environment variable PUPPET_TESTS (1x) |
| `scripts/build_cpp.bat` | vcvars64.bat taken from %VCVARS64% (1x); cd to the cpp folder next to this script folder; Bforartists source folder from %BFA_SRC% (1x); rem line added: the two environment variables |
| `scripts/build_cpp_avx2.bat` | vcvars64.bat taken from %VCVARS64% (1x); cd to the cpp folder next to this script folder; Bforartists source folder from %BFA_SRC% (1x); rem line added: the two environment variables |
| `scripts/project.py` | path from environment variable NS_WORK (1x) |
| `scripts/replay_py.py` | path from environment variable PUPPET_CODE (was a fixed local path) (1x) |
| `scripts/run_bench.sh` | path from environment variable NS_WORK (2x); path from environment variable BFORARTISTS (1x); guard lines added: the environment variables are required |
| `scripts/run_bf.sh` | PUPPET_CODE taken from the environment (1x); path from environment variable NS_WORK (1x); path from environment variable BFORARTISTS (1x); guard lines added: the environment variables are required |
| `scripts/run_profiles.sh` | path from environment variable NS_WORK (2x); guard lines added: the environment variables are required |
| `scripts/run_rec.sh` | path from environment variable NS_WORK (2x); guard lines added: the environment variables are required |
| `scripts/trial.py` | path from environment variable PUPPET_TESTS (1x) |
