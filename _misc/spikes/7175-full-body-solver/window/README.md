# Puppet Pose window tool, versions 5 to 6.6: record (tracker task #7175)

The window tool is the hands-on edition of the puppet kit: a Python add-on-style prototype that adds a "Puppet Pose" tool to Pose Mode (drag a joint or the skin, pins, locks, auto key). It runs on a version of the kit in `../kit/`. Each version folder is one window edition. An overview with the verdict of each independent review is in `../PUPPET_ROUNDS.md`.

## Folders

| Folder | Kit it runs on | What the version is | Texts | Independent review |
|---|---|---|---|---|
| `v5/` | `kit/v5` | first window: drag, pins, locks, sidebar tab | `TRY_ME.md` | none on disk |
| `v5_1/` | `kit/v5_1` | window on kit 5.1 | `TRY_ME.md` | none on disk |
| `v5_2/` | `kit/v5_2` | window on kit 5.2 | `TRY_ME.md` | none on disk |
| `v5_3/` | `kit/v5_3` | window on kit 5.3 | `TRY_ME.md` | none on disk |
| `v5_4/` | `kit/v5_3` | undo and redo with the pins, leaving the tool, pins from the rig, generic launcher | `TRY_ME.md` | `review/REVIEW.md` |
| `v5_5/` | `kit/v5_3` | fixes after the review of 5.4 | `FIX_REPORT_V5_5.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v5_6/` | `kit/v5_3` | pins and locks hold only while the tool is used; colours, error text, notes box, dry run | `FIX_REPORT_V5_6.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v5_7/` | `kit/v5_3` | mesh sections, drag by the skin, frame ranges for pins, how to hold animated pins | `FIX_REPORT_V5_7.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v5_8/` | `kit/v6` plus the review patch | grab point, automap, holds with blend, plant follows edits | `FIX_REPORT_V5_8.md`, `TRY_ME.md` | none on disk |
| `v5_9/` | `kit/v6` plus the review patch | contacts: one animation track, derived plant, automatic in-betweens | `FIX_REPORT_V5_9.md`, `TRY_ME.md`, `scenes/` | none on disk |
| `v6_0/` | `kit/v6_1` | contacts over time as keys on the bone, held on a hidden NLA layer; one-way rule, re-entry, mouse first | `README.md`, `FIX_REPORT_V6_0.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_1/` | `kit/v6_1` | skin drag restored, right-click pie menu instead of hover badges, contacts held live (no layer, no generated keys), bake only on request, flip guard | `README.md`, `FIX_REPORT_V6_1W.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_2/` | `kit/v6_1` | the animator's own key wins on its frame (normal-mode keys on a held limb), the bake is muted while working and on only inside a save, state gaps closed | `README.md`, `FIX_REPORT_V6_2W.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_3/` | `kit/v6_1` | Ctrl and Alt drags follow the mouse on the screen, contact pie with key, end and remove entries, shorter labels and separate colours for recorded marks; limits that give way gradually tried and left off | `README.md`, `FIX_REPORT_V6_3W.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_4/` | `kit/v6_1` | right-click on a joint or the skin is an ordinary context menu that opens on click (a right-drag orbits again), the v6.3 pie stays behind a setting, the launcher can start the window with the C++ solver | `README.md`, `FIX_REPORT_V6_4W.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_5/` | `kit/v6_1` | gizmo consistency pass (one size for dot and square, two colour families, theme colours, smooth edges, calmer hover, Overlays > Puppet) and a priority solver experiment for limits that give way gradually | `README.md`, `FIX_REPORT_V6_5W.md`, `TRY_ME.md`, `priority_limits/README.md` | `review/REVIEW.md`, `priority_limits/review/REVIEW.md` |
| `v6_6/` | `kit/v6_1` | off frees the frame (turning a contact off frees that same frame), contact keys are Hold keys, an open contact holds to the end, a Soft limits dial (0 to 1, default 0.5, on the mouse wheel during a drag) with a faster solve | `README.md`, `FIX_REPORT_V6_6W.md`, `TRY_ME.md` | `review/REVIEW.md` |
| `v6_11/` | own copy in `code/` | one tool for body, face, hands and bendy bones with one set of gestures (drag, Ctrl, Alt, right button, Shift), Level up to Full Body on Ctrl + wheel, scale that keeps the children's size, instant re-entry, first-key hold, scoped contact keys, Release Blend, trimmed settings, Crisp highlight with an outline, gestures that give way to the keymap's navigation; versions 6.7 to 6.10 were hands-on rounds and are not archived | `README.md`, `TRY_ME.md`, `SPEC_puppet_pose_v6_11.md` | `review/REVIEW.md` to `REVIEW_4.md` |

Each folder has `code/` (the window code only), `KIT.md` (which kit version it runs on, and which kit files are not repeated), `TRY_ME.md` (the text for the person trying it by hand), the launchers `launch_user_window.ps1` (starts one separate window for a hands-on try) and `launch_test_window.ps1`, the headless runners (`run_*.sh`), and where they exist `tests/` (test scripts and small result tables), `review/` (`REVIEW.md`, scripts, small `out/` tables, `code_patch` copies or, from 6.0 on, diffs) and `pictures/`.

Where the kit files of a window folder are byte-identical to a published kit version, they are not duplicated: `KIT.md` says which file each omitted copy equals.

The fix reports of window versions 5 to 5.4 were never written to disk and are listed as "not archived" in `../PUPPET_ROUNDS.md`.

## Paths were made relative

Same rules as in `../kit/README.md`: local drive paths in text files are placeholders (`<work>`, `<rigs>`, `<bforartists>`, `<temp>`); in the Python, shell and PowerShell scripts the places are read from the environment variables `PUPPET_WORK`, `PUPPET_RIGS` and `BFORARTISTS`. The PowerShell launcher of version 5.4 and later derives its work folder from its own location. In the texts, `v5_9_window\` is `window/v5_9/` and `v6_0_window\` is `window/v6_0/` and `v6_1_window\` is `window/v6_1/` and `v6_2_window\` is `window/v6_2/` and `v6_3_window\` is `window/v6_3/` and `v6_4_window\` is `window/v6_4/`.

## Not included, and why

- No Blender files, screenshots, logs, `session` folders (working copies made by the launcher), `userres*` folders (private settings folders of single runs), scratch folders (`tmp`), `__pycache__`, backup files (`*.pre_*`, `old_*_results`).
- No raw per-frame dumps: JSON files over 30 KB. Summary tables and smaller result files are kept (exception in `v6_4/`: the key map dumps and step lists that the review's keymap finding rests on, up to 170 KB).
- Pictures up to 60 KB only (`v6_0/`: up to 72 KB).
- The scene of version 5.9 (`scenes/tentacle_wall.blend`) is a Blender file and is not included; `scenes/tentacle_wall.py` builds it and `scenes/launch_tentacle_wall.json` opens it. The rig copies the TRY_ME launch lines refer to (plain biped, Rigify light biped) come from the plain-chain test (`../plain-chains/`) and the shared rig test file (`<rigs>`).
- Each folder's `NOT_INCLUDED.md` lists what was left out and why.

In the tests of versions 5.7 to 6.6, GPU drawing, sidebar layout and mouse feel were checked with stand-ins only (see the reports' "not tested" sections); a real window was seen only in the animator's hands-on tries (5.7, 5.9, 6.0, a first one with 6.1 and a round trip with 6.2 that reported no fault); for 6.3 to 6.6 none was recorded at staging time. The 6.0 and 6.1 tries are summarised in `v6_1/README.md`, the 6.2 try in `v6_2/README.md`.
