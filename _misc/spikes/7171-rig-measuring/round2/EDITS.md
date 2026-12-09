# Edits made to copied files

Every file copied into this record was scanned for local paths, personal names, e-mail addresses and internal project wording. Only the edits below were made. Old text is shown with local paths replaced by `<local path>`. Line numbers refer to the file as published (after earlier edits in the same file shifted nothing, because every edit replaced text inside one line, except the inserted notes).

Files not listed here were copied byte for byte. `code/frozen/measure_frozen.py` is byte-identical to the first test's file. The four other files in `code/frozen/` (`rigload.py`, `run_measure.py`, `score.py`, `truth.py`) had only a folder constant replaced, so their hashes differ from `SHA256.txt`; `SHA256_published.txt` holds the hashes of the files as published.

| File | Line | Edit |
|---|---|---|
| `engines/rigify/ENGINE_REPORT.md` | 63 | a reference to an internal planning note reworded to `the four used in the run plan` |
| `engines/rigify/ENGINE_REPORT.md` | 100 | a reference to an internal planning note removed (now `as expected`) |
| `engines/rigify/ENGINE_REPORT.md` | 141 | `All in `<local path>`.` replaced by `All in `engines/rigify/`.` |
| `engines/arp/ENGINE_REPORT.md` | 126 | `## Files (all under `<local path>`)` replaced by `## Files (under `engines/arp/`)` |
| `engines/arp/review/REVIEW.md` | 301 | `## Files (under `<local path>`)` replaced by `## Files (under `engines/arp/review/`)` |
| `engines/cloudrig/ENGINE_REPORT.md` | 3 | `Build `5.4.0 Alpha daac4b00d943`. Frozen files unchanged (sha256 checked before and after, equal to `SHA256.txt`). Work folder: `<local path> ...` replaced by `Build `5.4.0 Alpha daac4b00d943`. Frozen files unchanged (sha256 checked before and after, equal to `SHA256.txt`).` |
| `engines/cloudrig/ENGINE_REPORT.md` | 19 | the description of other work on the machine reworded to `Other programs were running on the machine at the same time` |
| `engines/rigcreator/ENGINE_REPORT.md` | 3 | `Build `5.4.0 Alpha daac4b00d943`. Frozen files unchanged (sha256 checked before and after, all five OK). The add-on was not installed or run. Work folder: `<local path> ...` replaced by `Build `5.4.0 Alpha daac4b00d943`. Frozen files unchanged (sha256 checked before and after, all five OK). The add-on was not installed or run.` |
| `engines/rigcreator/ENGINE_REPORT.md` | 153 | `the notes that come with the file` replaces a reference to their author |
| `engines/rigcreator/ENGINE_REPORT.md` | 158 | `All under `<local path>`:` replaced by `All under `engines/rigcreator/`:` |
| `engines/rigcreator/review/REVIEW.md` | 181 | `## Files (all in `<local path>`)` replaced by `## Files (all in `engines/rigcreator/review/`)` |
| `engines/mixamo/ENGINE_REPORT.md` | 4 | ``biped_light`, `biped_heavy`, `biped_tail`, `body_male_realistic`, `body_female_stylized`. Folder: `<local path>`.` replaced by ``biped_light`, `biped_heavy`, `biped_tail`, `body_male_realistic`, `body_female_stylized`. Folder: `engines/mixamo/`.` |
| `engines/mixamo/ENGINE_REPORT.md` | 33 | `the notes that come with the file` replaces a reference to their author |
| `engines/mixamo/ENGINE_REPORT.md` | 119 | `All in `<local path>`:` replaced by `All in `engines/mixamo/`:` |
| `engines/mixamo/review/REVIEW.md` | 163 | `## Files (all in `<local path>`)` replaced by `## Files (all in `engines/mixamo/review/`)` |
| `engines/rigcreator/review/REVIEW.md` | 5 | `sha256 `5a8c264d...bf99`, same as `<work folder>/code/frozen`). The add-on was not installed or run. Its source was read (unzipped` replaced by `sha256 `5a8c264d...bf99`, same as `code/frozen`). The add-on was not installed or run. Its source was read (unzipped` |
| `PREP_REPORT.md` | 1 | an internal project label removed from the title |
| `PREP_REPORT.md` | 5 | `Everything is in `<local path>`.` replaced by `Everything is in the record folder.` |
| `PREP_REPORT.md` | 10 | the command that fetched the five files replaced by a reference to the first test's record, and a sentence added that four of them were edited (see below) |
| `TRUTH_GUIDE.md` | 3 | an internal project label removed |
| `RUN_PLAN.md` | 3 | an internal project label replaced by `Second test of the measurer.` |
| `RUN_PLAN.md` | 10 | a reference to an internal instruction file replaced by `Run only like this:`; `your work folder` became `your own work folder` |
| `RUN_PLAN.md` | 11 | a sentence removed; the rest of the line (`Do not touch other processes.`) is kept |
| `RUN_PLAN.md` | 15 | `Run from Git Bash (forward slashes). `W=<local path>`.` replaced by `Run from Git Bash (forward slashes). `W=<work folder>`.` |
| `RUN_PLAN.md` | 31 | `"<local path>" -b --factory-startup <local path> --python <work>\code\run ...` replaced by `"<bforartists executable>" -b --factory-startup <rigs folder>/<id>.blend --python <work>/code/run_master.py --python-exit-code 1 -- <id> mF` |
| `code/cost_estimate.py` | 8 | `rows = json.load(open("<local path>"))` replaced by `rows = json.load(open("rows.json"))` |
| `code/cost_estimate.py` | 17 | `json.dump(out, open("<local path>", "w"), indent=1)` replaced by `json.dump(out, open("cost_estimate.json", "w"), indent=1)` |
| `code/run_one.sh` | 3 | `W=<local path>` replaced by `W="$(cd "$(dirname "$0")/.." && pwd)"   # work folder = parent of code/` |
| `code/run_one.sh` | 8 | `"<local path>" -b --factory-startup <local path> --python <local path> --python-exit-code 1 -- $ID $TAG "${@:3}" > $W/logs/${TAG}_$ID.log 2>&1` replaced by `"${BFORARTISTS_EXE:?set to the bforartists executable}" -b --factory-startup "${RIGS_DIR:?set to the folder with the split rig files}/$ID.blend" --python "$W/code/run_mas ...` |
| `code/run_set.sh` | 3 | `W=<local path>` replaced by `W="$(cd "$(dirname "$0")/.." && pwd)"   # work folder = parent of code/` |
| `code/frozen/rigload.py` | 4 | `LIB = "<local path>"` replaced by `LIB = "<rig library folder>"` |
| `code/frozen/rigload.py` | 5 | `W = "<local path>"` replaced by `W = "<work folder>"` |
| `code/frozen/run_measure.py` | 20 | `R = "<local path>"` replaced by `R = "results"` |
| `code/frozen/score.py` | 6 | `R = "<local path>"` replaced by `R = "results/"` |
| `code/frozen/truth.py` | 4 | `T = "<local path>"` replaced by `T = "<folder with the skeleton tables of the earlier spike>/"` |
| `engines/rigify/ENGINE_REPORT.md` | 141 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/arp/ENGINE_REPORT.md` | 128 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/rigcreator/ENGINE_REPORT.md` | 158 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/mixamo/ENGINE_REPORT.md` | 119 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/rigify/review/REVIEW.md` | 186 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/arp/review/REVIEW.md` | 303 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/cloudrig/review/REVIEW.md` | 184 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/rigcreator/review/REVIEW.md` | 183 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/mixamo/review/REVIEW.md` | 165 | (inserted a note under the heading: (Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays li ... |
| `engines/cloudrig/ENGINE_REPORT.md` | 89 | (inserted the same not-published note under the heading) |
| `PREP_REPORT.md` | 19 | `a fixed output folder on the old spike drive` replaced by `a fixed output folder of the first test` |
| `PREP_REPORT.md` | 65 | a first-test rig name replaced by `the first test's 2216-bone production rig` |
| `RUN_PLAN.md` | 71 | first-test rig names replaced by `the first test's 2216-bone production rig and cartoon rig` |
| `TRUTH_GUIDE.md` | 23 | first-test rig names replaced by descriptions (`a wooden-doll rig`, `the first test's 2216-bone production rig`) |
| `TRUTH_GUIDE.md` | 128 | a first-test rig name replaced by `the first test's production rig` |
| `code/cost_estimate.py` | 3 | first-test rig names replaced by `the first test's production rig and cartoon rig` |
| `code/cost_estimate.py` | 5 | a first-test rig name replaced by `the first test's 2216-bone production rig` |
| `code/run_master.py` | 12 | `on the old spike folder` replaced by `of the first test` |
| `engines/cloudrig/review/REVIEW.md` | 6 | `next to anyone's frozen code` replaced by `next to the tester's frozen code` |

Reasons: local folder paths and build paths replaced by file names or placeholders; internal project labels and references to internal planning files removed or reworded; a note was added to each Files section saying which listed files are not part of the record; the reference to a branch of the first test was replaced by a reference to the first test's record.
Not edited on purpose: `code/frozen/rigload.py` and `code/frozen/truth.py` keep the first test's rig keys (`sky`, `rain`, `cartoon`, `mrb`, `doll`, `bm_jack`, `bm_jill`, `mixamo`, `rigify`), library file names (including two CC-BY author handles in file names) and bone names, apart from the folder constants named above. They are part of the frozen code and identical in the first test's published record.
