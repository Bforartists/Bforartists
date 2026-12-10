# Edits to the copied files (step 1)

Everything not listed is byte-identical to the work folder, apart from the licence header on source files and from files being left out. The edits were made for publishing; nothing was run after them (Bforartists was not started, nothing was built). Python files parse, JSON files parse, shell scripts pass `bash -n`, the launcher parses as PowerShell; the `.bat` files were not run. A later check compiled the published `src/puppet_native.cpp` (with its licence header) with MSVC 2022 and the default flags against the library folder: no error; nothing of that build is published.

General rules applied:

- **Local paths.** Every local folder (the work folder, the Bforartists source and build folders, the Visual Studio path, the rig file locations) was replaced: in text and result tables by placeholders (`<step1>`, `<work>`, `<bforartists>`, `<bforartists build>`, `<window v6.2>`), in scripts by environment variables or parameters (list below), so no drive letter or user folder remains.
- **Licence headers.** Every `.cpp`, `.hpp`, `.h`, `.py`, `.sh`, `.bat` and `.ps1` file starts with `SPDX-FileCopyrightText: 2026 Bforartists Authors` and `SPDX-License-Identifier: GPL-2.0-or-later` (after a shebang or `@echo off` where there is one). The spike's own copied sources carry no header (only the two Blender files of `review2/` do); the header here follows the repository's convention for new sources.
- **Wording.** No wording was changed in the review or the sources except the two items listed for `review/REVIEW.md`. In particular nothing in the texts refers to how the work was organised.
- **Source files not rewritten.** Apart from the licence header, the C++ sources (`src/`) and `shim/native_shim.py` are the reviewed files byte for byte (the C++ header comment still says "see REPORT": that is the builder's narrative report, which was never saved as a file).
- **Result tables.** Unchanged except the path placeholders and the files left out (see `NOT_INCLUDED.md`). `review/out/a_fuzz_patched_checked_small.json` is an earlier run (before fault 4 was fixed) and is kept as is.
- `README.md`, `NOT_INCLUDED.md` and `EDITS.md` are new.

Path and content edits by file (the licence header is not repeated here; it is on 37 files):

| File | Edit |
|---|---|
| `launcher/launch_user_window.ps1` | -NativeDir default (a local folder) removed: now required with -Native 1|shadow (1x); -NativeShim default (a local folder) removed: now required with -Native 1|shadow (1x); -NativeBoot default (a local folder) removed: now required with -Native 1|shadow (1x); executable from the environment variable PUPPET_BFA_EXE only (the local default path was removed) (1x); check for a missing PUPPET_BFA_EXE (1x); plain biped rig file from the environment variable PUPPET_PLAIN_BLEND (1x); Rigify biped rig file from the environment variable PUPPET_RIGIFY_BLEND (1x); check added: the rig file variable must be set for -Rig (1x); check added: the three -Native paths must be given (1x) |
| `review/REVIEW.md` | one process sentence removed from the first paragraph ("I never touched another Bforartists process.") (1x); local path replaced by a description (1x); "Defaults" paragraph rewritten (the defaults were local folders) (1x); path placeholder <window v6.2> (2x) |
| `review/out/a_boundary_checked.json` | path placeholder <bforartists> (1x) |
| `review/out/a_boundary_default.json` | path placeholder <step1> (2x) |
| `review/out/a_boundary_patched.json` | path placeholder <step1> (8x) |
| `review/out/a_boundary_patched_checked.json` | path placeholder <step1> (8x) |
| `review/out/a_fuzz_orig_checked.json` | path placeholder <step1> (1x); path placeholder <bforartists> (11x) |
| `review/out/a_fuzz_patched_checked.json` | path placeholder <step1> (1x) |
| `review/out/a_fuzz_patched_checked_small.json` | path placeholder <step1> (1x) |
| `review/out/probe/missing_dir.json` | path placeholder <step1> (1x) |
| `review/patch/launch_user_window.ps1.diff` | path placeholder <step1> (1x); path placeholder <step1> (3x); path placeholder <window v6.2> (1x); path placeholder <bforartists build> (1x) |
| `review/patch/native_boot.py.diff` | path placeholder <step1> (1x) |
| `review/patch/native_shim.py.diff` | path placeholder <step1> (2x) |
| `review/patch/puppet_native.cpp.diff` | path placeholder <step1> (2x) |
| `review/patch/puppet_solver.hpp.diff` | path placeholder <step1> (2x) |
| `review/scripts/batch_a.sh` | build python taken from the environment variable BFORARTISTS_PYTHON (1x); step1 folder from the environment variable NS1_ROOT (1x) |
| `review/scripts/batch_bc.sh` | step1 folder from the environment variable NS1_ROOT (1x); path placeholder <window v6.2> (1x) |
| `review/scripts/batch_d.sh` | build python taken from the environment variable BFORARTISTS_PYTHON (1x); executable taken from the environment variable BFORARTISTS_EXE (1x); step1 folder from the environment variable NS1_ROOT (1x) |
| `review/scripts/batch_e.sh` | step1 folder from the environment variable NS1_ROOT (1x) |
| `review/scripts/build_rvs.bat` | vcvars64.bat from %VCVARS64% and Bforartists source folder from %BFA_SRC% (checked at the top) (1x); folder taken from the location of the script (%~dp0..) (1x); Bforartists source folder from %BFA_SRC% (2x) |
| `review/scripts/replay_rvs.py` | path relative to the environment variable NS_WORK (1x) |
| `review/scripts/rvs_run.sh` | executable taken from the environment variable BFORARTISTS_EXE (1x); step1 folder from the environment variable NS1_ROOT (1x) |
| `scripts/build_module.bat` | vcvars64.bat from %VCVARS64% and Bforartists source folder from %BFA_SRC% (checked at the top) (1x); folder taken from the location of the script (%~dp0..) (1x); Bforartists source folder from %BFA_SRC% (2x) |
| `scripts/fuzz.py` | path from environment variable NS_WORK (1x) |
| `scripts/replay_module.py` | path from environment variable NS_WORK (1x) |
| `scripts/robust.py` | path from environment variable NS_WORK (1x) |
| `scripts/run_c_all.sh` | step1 folder from the environment variable NS1_ROOT (1x) |
| `scripts/run_hl.sh` | executable taken from the environment variable BFORARTISTS_EXE (1x); step1 folder from the environment variable NS1_ROOT (1x) |
| `scripts/run_session.sh` | executable taken from the environment variable BFORARTISTS_EXE (1x); step1 folder from the environment variable NS1_ROOT (1x) |
| `scripts/run_timing.sh` | step1 folder from the environment variable NS1_ROOT (1x) |
| `scripts/run_with_shim.py` | window folder required from environment variable PUPPET_WIN (1x); default shim folder = ../shim next to this scripts folder (1x) |
| `scripts/session.py` | window folder required from environment variable PUPPET_WIN (1x) |

The shell scripts keep their relative layout (`$S/win_copy`, `$R/win62`, `$R/build/patched`): those folders are not published, see `NOT_INCLUDED.md`.
