# Rig variety round: record (tracker task #7175)

The question of the round: how does the puppet tool behave on other kinds of rig, and what does it need to know about a rig to work on it? The kit under test was v5.3 (`../kit/v5_3/`), frozen, with the window call pattern of `../kit/v5_3/review/scripts/rvw.py`. Six subjects were tested headless by a tester and then checked by an independent reviewer. The common instructions are `BRIEF.md` (testers and reviewers) and `REVIEWER.md` (reviewers). An overview is in `../PUPPET_ROUNDS.md`.

## Subjects

| Folder | Subject | Tester's report | Independent review |
|---|---|---|---|
| `tube/` | plain tubes: a tail, a tentacle, a snake with jaws, a Y with two limbs | `REPORT.md` | `review/REVIEW.md` |
| `quadruped/` | a plain quadruped (deform skeleton only) and a Rigify quadruped in FK | not archived | `review/REVIEW.md` |
| `mixamo/` | the Mixamo control rig on a light biped | not archived | `review/REVIEW.md` |
| `arp/` | the Auto-Rig Pro light biped, already generated (the add-on was never run) | not archived | `review/REVIEW.md` |
| `cloudrig/` | the CloudRig light biped, as stored (IK) | not archived | `review/REVIEW.md` |
| `rigcreator/` | the Rig Creator light biped, add-on not run | `REPORT.md` | `review/REVIEW.md` |

Each subject folder has `maps/` (the maps the tester and reviewer wrote, with the check results in `check/` where they exist), `launch.json` (what a window needs to open it), `scripts/` (the tester's scripts), `results/` or `out/` (small result tables), `review/` (the review, its scripts in `scripts/`, small `out/` tables, patched kit copies in `code_*` where made), and `pictures/`.

The tester's reports of `quadruped`, `mixamo`, `arp` and `cloudrig` were never written to disk: not archived. The reviews quote the claims they checked.

## Paths were made relative

Local drive paths in text files are placeholders (`<work>`, `<rigs>`, `<bforartists>`); `<work>/variety/<subject>/` is this folder. In the scripts the places are read from the environment variables `PUPPET_WORK`, `PUPPET_RIGS` and `BFORARTISTS`. The instructions `BRIEF.md` and `REVIEWER.md` were reworded so that they address testers and reviewers in general; the technical content is as it was.

## Not included, and why

- **No Blender files.** `rig/` (prepared working copies of the test rigs) and `launch.json`'s targets are Blender files made from the split rig files of the shared test file; they are not part of this record. The scripts that prepared them are in `scripts/`. The generated tube rigs can be rebuilt with the scripts in `tube/scripts/`.
- **No third-party add-on code.** Auto-Rig Pro and Rig Creator are paid add-ons; none of their code or full rig structure is here.
- No logs, `userres*` folders, scratch folders, caches, backup files; no raw dumps over 30 KB; pictures up to 60 KB only.
- Each subject's `NOT_INCLUDED.md` lists what was left out there.
