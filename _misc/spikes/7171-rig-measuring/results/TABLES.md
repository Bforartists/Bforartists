### Development rigs, frozen version v1

| rig | A strict | A truth control in qualifying list | A or truth control found as a coupled (non 1:1) rotator | B strict | B in qualifying | guess.py only | body control (measured / truth) | mirror pairs (truth pairs found / 8) | C (optional, names-free labelling) |
|---|---|---|---|---|---|---|---|---|---|
| sky | 21/22 | 22/22 | 21/22 | 21/22 | 22/22 | 21/22 | torso_assistant / torso WRONG | 0/8 (0) | 7/22 |
| rigify | 18/22 | 20/22 | 18/22 | 18/22 | 20/22 | 5/22 | torso / torso ok | 0/8 (0) | 11/22 |
| mixamo | 22/22 | 22/22 | 22/22 | 18/22 | 18/22 | 18/22 | mixamorig:Hips / mixamorig:Hips ok | 8/8 (8) | 22/22 |
| **sum (3 rigs)** | 61/66 | 64 | 61 | 57 | 60 | 44 | | | |

### Held-out rigs, frozen version v1 (hash in FREEZE.txt)

| rig | A strict | A truth control in qualifying list | A or truth control found as a coupled (non 1:1) rotator | B strict | B in qualifying | guess.py only | body control (measured / truth) | mirror pairs (truth pairs found / 8) | C (optional, names-free labelling) |
|---|---|---|---|---|---|---|---|---|---|
| cartoon | 5/22 | 20/22 | 6/22 | 4/22 | 18/22 | 14/22 | torso / torso ok | 1/8 (0) | 1/22 |
| bm_jack | 20/22 | 21/22 | 21/22 | 20/22 | 21/22 | 5/22 | torso / torso ok | 1/8 (1) | 10/22 |
| bm_jill | 18/22 | 21/22 | 19/22 | 18/22 | 21/22 | 5/22 | torso / torso ok | 1/8 (1) | 10/22 |
| mrb | 18/22 | 20/22 | 20/22 | 16/22 | 18/22 | 18/22 | bodyRoot / bodyRoot ok | 5/8 (5) | 17/22 |
| doll | 17/22 | 22/22 | 17/22 | 8/22 | 13/22 | 4/22 | waist / waist.001 WRONG | 7/8 (6) | 16/22 |
| rain | 14/22 | 19/22 | 14/22 | 14/22 | 19/22 | 13/22 | MSTR-Hips / MSTR-Pelvis WRONG | 0/8 (0) | 2/22 |
| **sum (6 rigs)** | 92/132 | 123 | 97 | 80 | 110 | 59 | | | |

### Development rigs, version v2

| rig | A strict | A truth control in qualifying list | A or truth control found as a coupled (non 1:1) rotator | B strict | B in qualifying | guess.py only | body control (measured / truth) | mirror pairs (truth pairs found / 8) | C (optional, names-free labelling) |
|---|---|---|---|---|---|---|---|---|---|
| sky | 21/22 | 22/22 | 21/22 | 21/22 | 22/22 | 21/22 | torso_assistant / torso WRONG | 2/8 (2) | 7/22 |
| rigify | 18/22 | 20/22 | 18/22 | 18/22 | 20/22 | 5/22 | torso / torso ok | 6/8 (6) | 11/22 |
| mixamo | 22/22 | 22/22 | 22/22 | 18/22 | 18/22 | 18/22 | mixamorig:Hips / mixamorig:Hips ok | 8/8 (8) | 22/22 |
| **sum (3 rigs)** | 61/66 | 64 | 61 | 57 | 60 | 44 | | | |

### Held-out rigs, version v2 (NOT held-out for the changes it carries, see report)

| rig | A strict | A truth control in qualifying list | A or truth control found as a coupled (non 1:1) rotator | B strict | B in qualifying | guess.py only | body control (measured / truth) | mirror pairs (truth pairs found / 8) | C (optional, names-free labelling) |
|---|---|---|---|---|---|---|---|---|---|
| cartoon | 21/22 | 22/22 | 21/22 | 19/22 | 20/22 | 14/22 | torso / torso ok | 7/8 (7) | 1/22 |
| bm_jack | 20/22 | 21/22 | 21/22 | 20/22 | 21/22 | 5/22 | torso / torso ok | 7/8 (7) | 10/22 |
| bm_jill | 18/22 | 21/22 | 19/22 | 18/22 | 21/22 | 5/22 | torso / torso ok | 7/8 (7) | 10/22 |
| mrb | 18/22 | 20/22 | 20/22 | 16/22 | 18/22 | 18/22 | bodyRoot / bodyRoot ok | 6/8 (6) | 17/22 |
| doll | 6/22 | 22/22 | 6/22 | 5/22 | 13/22 | 4/22 | waist / waist.001 WRONG | 8/8 (1) | 16/22 |
| rain | 14/22 | 19/22 | 14/22 | 14/22 | 19/22 | 13/22 | MSTR-Hips / MSTR-Pelvis WRONG | 5/8 (4) | 2/22 |
| **sum (6 rigs)** | 97/132 | 125 | 101 | 92 | 112 | 59 | | | |

### Cost, development rigs (frozen)

| rig | pose bones | deform flagged | tracked deform | candidates | evaluations | wall seconds (collect) | eval ms each | nudge passes (states) | unchanged |
|---|---|---|---|---|---|---|---|---|---|
| sky | 151 | 52 | 54 | 129 | 4786 | 13.2 | 2.56 | 16 | True |
| rigify | 706 | 160 | 182 | 216 | 4752 | 15.6 | 2.99 | 18 | True |
| mixamo | 67 | 67 | 52 | 67 | 496 | 0.2 | 0.17 | 1 | True |

### Cost, held-out rigs (frozen)

| rig | pose bones | deform flagged | tracked deform | candidates | evaluations | wall seconds (collect) | eval ms each | nudge passes (states) | unchanged |
|---|---|---|---|---|---|---|---|---|---|
| cartoon | 384 | 126 | 121 | 380 | 6921 | 10.7 | 1.35 | 16 | True |
| bm_jack | 346 | 71 | 63 | 132 | 3231 | 6.5 | 1.81 | 16 | True |
| bm_jill | 346 | 71 | 63 | 132 | 3228 | 6.4 | 1.78 | 16 | True |
| mrb | 133 | 107 | 65 | 121 | 567 | 0.4 | 0.48 | 1 | True |
| doll | 92 | 69 | 54 | 92 | 549 | 0.2 | 0.26 | 1 | True |
| rain | 2216 | 395 | 372 | 2204 | 45575 | 606.0 | 12.73 | 12 | True |

