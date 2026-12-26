# Fix round after the second check (#7394)

The record of results is `../FINDINGS.md`; this file says what was done per point of the task.

| point | done | how it was checked |
|---|---|---|
| Second check's patch taken over | yes, then changed further | copy compared identical before the first edit; `../baseline_r2/` is the add-on before the round |
| Spine takes hips, belly, belt | yes; a thin small piece over the hips (a hanging hand) stays out | real characters, spine rows ask for the hips piece; live `hips` |
| Asset Edit Mode and the dropdown | yes: lit button reads "Asset Edit"; every mode choice and the mode keys leave; another active object leaves with a status line | live `modes`, 29 checks per backend |
| Active limb clearly shown | yes | screenshots `../screens/mu_*_08_arm_active.png` |
| Side names before a spine | yes; a side view goes by draw order | `tests/t_fix.py`, live `sw`, `sv` |
| Ask instead of refuse or guess | yes: one-piece bend always asked, ankle at the toes, hidden limb; both legs in one piece is said | numbers, live `legs` |
| Head drawn apart | yes: offered, clickable, said | `tests/t_fix.py`, live `head` |
| Records corrected | yes | `../FINDINGS.md`, section on corrections |
| Numbers on the final code | yes | `logs/num.log` (first hands-on, hardening round, final) |

The interface script had to change for the dropdown: stock `object.mode_set` does nothing and tells nobody when "Object Mode" is picked in Object Mode, and is greyed out while the guided steps hide the rig. The change is one class attribute, used in two places.

Two faults of this round's own rules were found by the tests and fixed before the final run: the trunk rule took a hand hanging over the hips (mannequin), and the side naming called the near limbs of a side view "R".

Scripts: `run_num.sh`, `tools/numbers.py`, `tools/all_head.sh` (headless with 3D regression), `tools/final.sh` (flat headless, numbers, live), `tools/selfchecks.sh` (try-out start lines). Logs in `logs/`.

