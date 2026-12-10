# Plain chains: can a user drag-pose a rig that has no control rig? (tracker task #7175)

A study of the puppet kit (version 3, copied unchanged into `code/`) on rigs that have only plain bones: a hand-built chain, a meta rig, a game skeleton. Six test subjects: a plain biped (A, copied from the Mixamo deform skeleton), a second biped variant (B), and four chains (C1 3-bone arm, C2 tail, C3 two-bone lamp arm, C4 Y with two limbs).

| File | What |
|---|---|
| `PLAINCHAIN_REPORT.md` | the tester's report: what was built, the numbers, what works and what does not |
| `review/REVIEW.md` | the independent review: the headline answer does not hold as stated; list of new failures |
| `scripts/` | the tester's scripts (`build_subjects.py` makes the test rigs; `t1` to `t7` are the tests) |
| `code/` | the frozen kit used |
| `results/`, `review/out/`, `review/scripts/` | small result tables and the reviewer's scripts |

An overview of the whole puppet work is in `../PUPPET_ROUNDS.md`. Later kit versions that answer the findings are in `../kit/`.

## Paths were made relative

Local drive paths in text files are placeholders (`<work>`, `<rigs>`, `<bforartists>`); `<work>/plain-chains/` is this folder. In the scripts the places are read from the environment variables `PUPPET_WORK`, `PUPPET_RIGS` and `BFORARTISTS`. `run.sh` runs one headless Bforartists (`-b --factory-startup -t 1`) per test with a fresh `BLENDER_USER_RESOURCES` folder.

## Not included, and why

- **No Blender files.** The test rigs (`blends/*.blend`, `keyed_*.blend`) are generated; `scripts/build_subjects.py` rebuilds them from the rig the plain biped was copied from, `scripts/extract_src.py` reads that source. The source descriptions (`blends/src_*.json`) are not included either.
- **No numpy result files** (`results/keys_*.npz`): per-frame key samples, binary and large.
- No logs, `userres*` folders, scratch folders, caches; no JSON dump over 30 KB.
- `NOT_INCLUDED.md` lists everything left out.
