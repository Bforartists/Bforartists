# Test characters record (task 7173): where it stands

Date: 8 December 2026. This is the corrected record. A first pass produced a record; an independent review then reran every check with its own scripts. Where the two disagreed, the review's numbers are used here. Section 7 lists which statements of the first pass the review overturned. Table data is in `characters.json`; every change against the first record is in `CHANGES.md`.

## Summary

- The master file holds **79 rigs** (5 rig engines) and **16 unrigged mesh sets**, split into 95 files of 197.56 MB in total (the full file is 207.88 MB). There are 18 subjects: 3 leg pieces, 3 bipeds (light, heavy, tail), 4 full human bodies, 2 heads, a hand, a foot, 2 quadrupeds and 2 winged creatures.
- **Of the six asked characters, three exist and three do not.** Light biped (BIPED Light, 664 faces), heavy biped (BIPED Heavy, 6,288 faces with clothes) and quadruped (QUAD Dog 588 faces, QUAD Horse 688 faces) exist, each rigged and unrigged. **Cube, sphere and the machine with hinges and a piston do not exist** (section 6). The master has much more than was asked.
- **Inventory against `RIG_NOTES.txt` (the notes on how each rig was built): bone, deform-bone and face counts agree on every row** (79 rig rows, 14 mesh rows). The 7 Rig Creator "rest offset" values (the notes give 1.251 to 6.707 mm) agree once the rig's drivers are evaluated from the values stored in the file (1.251 to 6.772 mm). Without the add-on the drivers are dead and the offset is at most 0.20 mm. The review recounted the inventory with its own script and found the same numbers in every cell (0 mismatches).
- **A Rig Creator human opened without the Rig Creator add-on is not the rig its animator sees.** The values that drive it are stored in the file, but the drivers cannot read them without the add-on. The IK hand and IK foot controls then move nothing (0.000 mm). With the drivers evaluated by hand, moving them 0.15 m moves the limb 213 to 286 mm. The IK/FK and follow switches are frozen at stored values. Root, spine, head and jaw controls work either way. 21 of the 250 drivers per rig write to constraint targets that do not exist and stay invalid even with the add-on. The add-on was not run (section 1.7).
- **Split-file sanity (79 rig files):** all 79 load without errors, all 79 armatures evaluate, every mesh is bound to its rig. Every one of the 79 files has at least one control that moves the mesh by more than 1 mm (largest per file from 10 mm to 860 mm). The first pass's automatic pick (first visible, unlocked, non-root control with a custom shape) moves the mesh in 55 of 79 files. In the other 24 it picks a helper. The rule skips bones without a parent or a custom shape. Rig Creator LEG Pair is not broken: its IK foot target moves the leg 191 mm. But 7 of its 11 controls have no custom shape (the right leg, both toes and the hips).
- **Rest pose against the unrigged mesh (limit 0.1 mm):** with the armature in rest position every compared file is within 0.065 mm. As saved (constraints and drivers active), 9 of 71 compared files exceed 0.1 mm: worst 0.97 mm (CloudRig WING Bird) and 0.94 mm (CloudRig Body Female - Realistic). **Cause: bendy-bone tangent handles that do not sit at their rest orientation** (CloudRig: mid-forearm or mid-shin handle turned 0.09 to 0.81 degrees, eyelid handles up to 11 degrees). Putting the handles back on rest lowers WING Bird from 0.968 to 0.008 mm and Body Female - Realistic from 0.941 to 0.017 mm. The stored pose and the drivers play no part. Auto-Rig Pro LEG Digitigrade: toe copy-rotation from `c_toes_ik.l`. Rig Creator Body Male - Realistic: unfitted mouth bones (section 2.1). 8 files (hand and foot, 4 engines each) have no unrigged file to compare with.
- **Scripts (autoexec off):** no driver in any data-block of the 79 files needs Python autoexec (14,632 drivers, 0 with a non-simple expression). 36 of 79 files skip embedded text scripts at load (all 18 Rigify and all 18 CloudRig files): the rig panels and the snap and bake operators are lost; the values stay editable as bone custom properties. The 7 Rig Creator human rigs have 250 invalid drivers each (1,750 in total, all of their drivers). The values those drivers read are stored in the file on the rig object, as raw ID properties readable without the add-on. The 2 CloudRig head rigs have 30 invalid drivers each on the rig plus 30 more each on the metarig.
- **Blender:** 13 split files (all 5 engines, 4 mesh files) opened in a plain Blender 5.4.0 Alpha daily with exit code 0. The review reran 7 files in both programs, 118 position arrays: **all bit-identical** to Bforartists, also in poses that move IK targets. Every open prints "File written by newer Blender binary (504.14), expect loss of data!", because the split files are one file sub-version newer than that Blender.
- **Licences, per engine (texts only, not legal advice):** Blender Studio meshes: CC0, proven by metadata and by identical vertex positions. In-house meshes: no licence written yet. Rigify, CloudRig, Mixamo add-on rigs: could go in a GPL repository. Auto-Rig Pro: could, after stripping the unused `cs_*` shape objects (every shape its rigs use matches a CC0 shape). Rig Creator: cannot be decided from the texts, and its human rigs do not work without the paid add-on (section 5).
- **Size:** the full file is 207.88 MB. The 10 realistic-body rigs and 2 realistic-body mesh files alone are 155.76 MB (79 % of the split files). The corrected core repository subset is **11 files, 3.65 MB**: Rigify and CloudRig for light biped, heavy biped and dog, Mixamo for the two bipeds, and the three mesh files. The biped rig files alone are 2.48 MB. Auto-Rig Pro adds 3 files, 1.60 MB, after stripping. No Rig Creator file is in the subset.
- **Still missing for "done"** (full list in section 6): cube, sphere and machine; a short text file with one line per shipped file; a written licence for the in-house meshes; a decision on Auto-Rig Pro and Rig Creator; clean-up of foreign widget objects and stale Rigify UI text copies.

Terms. *Bendy bone*: a bone cut into several segments that bend smoothly; its *tangent handle* is a bone that sets the direction of a segment end. *Deform bone*: a bone whose weights move the mesh. *Evaluated*: after modifiers, constraints and drivers have run. *Driver*: a rule that sets one property from other properties. *Autoexec*: the Blender preference that lets scripts stored in a .blend file run on load; it is off here. *Custom shape*: the object a control bone is drawn with. *Rest position*: the armature display mode that ignores the pose. *Unrigged mesh set*: the same meshes in a file without any armature.

## 1. Inventory

Each of the 95 split files was opened headless in Bforartists (5.3.0, Blender 5.4.0 Alpha core, build hash daac4b00d943) and cross-checked against the split manifest, the inventory of the full file and `RIG_NOTES.txt`. The review recounted every cell of all 79 rig rows and all 16 mesh rows with its own script: 0 mismatches. Columns:

- *Mesh obj / Verts / Faces*: mesh objects bound to the rig (armature modifier on the rig, or parented to the rig or one of its bones; eyes and clothes included), summed raw mesh data (before modifiers). Widget (custom shape) objects are not counted.
- *Bones / Deform*: bones of the generated rig armature (metarigs excluded; metarig bone counts are in `characters.json`).
- *Constraints*: bone constraints on the rig. *Drivers*: driver curves on the rig object plus its armature data. *Bendy*: bones with more than one bendy-bone segment.
- *MB*: size of the split file on disk (compressed).

### 1.1 Rigify (18 rigs, 34.31 MB)

| Subject | Mesh obj | Verts | Faces | Bones | Deform | Constraints | Drivers | Bendy | MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 222 | 35 | 209 | 113 | 22 | 0.37 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 410 | 73 | 357 | 193 | 52 | 0.55 |
| BIPED Tail | 1 | 762 | 760 | 245 | 40 | 230 | 114 | 27 | 0.23 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 706 | 160 | 533 | 198 | 52 | 13.19 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 706 | 160 | 533 | 198 | 52 | 13.20 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 706 | 160 | 533 | 198 | 52 | 1.29 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 706 | 160 | 533 | 198 | 52 | 1.30 |
| LEG Single | 1 | 138 | 136 | 49 | 6 | 50 | 19 | 4 | 0.12 |
| LEG Pair | 1 | 290 | 288 | 100 | 13 | 101 | 42 | 8 | 0.14 |
| LEG Digitigrade | 1 | 146 | 144 | 52 | 7 | 55 | 26 | 6 | 0.12 |
| QUAD Dog | 1 | 590 | 588 | 283 | 46 | 263 | 146 | 34 | 0.23 |
| QUAD Horse | 1 | 690 | 688 | 283 | 46 | 263 | 146 | 34 | 0.23 |
| WING Bird | 1 | 738 | 730 | 203 | 36 | 179 | 76 | 23 | 0.20 |
| WING Dragon | 1 | 1,634 | 1,616 | 377 | 68 | 337 | 146 | 35 | 0.53 |
| Hand - Realistic | 1 | 831 | 820 | 101 | 21 | 76 | 40 | 15 | 0.35 |
| Foot - Realistic | 1 | 1,497 | 1,481 | 52 | 12 | 37 | 0 | 0 | 0.51 |
| Head - Stylized | 3 | 5,722 | 5,798 | 314 | 91 | 192 | 7 | 2 | 0.61 |
| Head (Animation) - Realistic | 5 | 5,134 | 5,122 | 314 | 91 | 192 | 7 | 2 | 1.12 |

### 1.2 Auto-Rig Pro 3.72.37 (18 rigs, 34.81 MB)

| Subject | Mesh obj | Verts | Faces | Bones | Deform | Constraints | Drivers | Bendy | MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 338 | 72 | 256 | 194 | 18 | 0.34 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 338 | 72 | 256 | 194 | 18 | 0.87 |
| BIPED Tail | 1 | 762 | 760 | 347 | 76 | 260 | 194 | 18 | 0.35 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 338 | 72 | 256 | 194 | 18 | 12.98 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 338 | 72 | 256 | 194 | 18 | 12.97 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 338 | 72 | 256 | 194 | 18 | 1.09 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 338 | 72 | 256 | 194 | 18 | 1.06 |
| LEG Single | 1 | 138 | 136 | 85 | 21 | 59 | 53 | 7 | 0.20 |
| LEG Pair | 1 | 290 | 288 | 183 | 45 | 118 | 106 | 16 | 0.24 |
| LEG Digitigrade | 1 | 146 | 144 | 85 | 21 | 59 | 53 | 7 | 0.20 |
| QUAD Dog | 1 | 590 | 588 | 500 | 128 | 310 | 271 | 40 | 0.38 |
| QUAD Horse | 1 | 690 | 688 | 514 | 128 | 324 | 275 | 40 | 0.38 |
| WING Bird | 1 | 738 | 730 | 319 | 59 | 242 | 216 | 18 | 0.34 |
| WING Dragon | 1 | 1,634 | 1,616 | 700 | 178 | 442 | 357 | 40 | 0.51 |
| Hand - Realistic | 1 | 831 | 820 | 102 | 25 | 66 | 43 | 0 | 0.45 |
| Foot - Realistic | 1 | 1,497 | 1,481 | 85 | 21 | 59 | 53 | 7 | 0.62 |
| Head - Stylized | 3 | 5,722 | 5,798 | 229 | 98 | 45 | 19 | 2 | 0.65 |
| Head (Animation) - Realistic | 5 | 5,134 | 5,122 | 229 | 98 | 45 | 19 | 2 | 1.18 |

### 1.3 CloudRig 2.2.34 (18 rigs, 39.35 MB)

| Subject | Mesh obj | Verts | Faces | Bones | Deform | Constraints | Drivers | Bendy | MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 242 | 29 | 208 | 264 | 29 | 0.32 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 452 | 67 | 332 | 492 | 67 | 0.72 |
| BIPED Tail | 1 | 762 | 760 | 264 | 33 | 221 | 288 | 33 | 0.33 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 452 | 67 | 332 | 492 | 67 | 13.32 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 452 | 67 | 332 | 492 | 67 | 13.32 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 452 | 67 | 332 | 492 | 67 | 1.43 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 452 | 67 | 332 | 492 | 67 | 1.42 |
| LEG Single | 1 | 138 | 136 | 53 | 6 | 48 | 53 | 6 | 0.30 |
| LEG Pair | 1 | 290 | 288 | 112 | 13 | 100 | 112 | 13 | 0.35 |
| LEG Digitigrade | 1 | 146 | 144 | 53 | 6 | 48 | 53 | 6 | 0.30 |
| QUAD Dog | 1 | 590 | 588 | 278 | 35 | 229 | 300 | 35 | 0.58 |
| QUAD Horse | 1 | 690 | 688 | 288 | 37 | 234 | 306 | 36 | 0.58 |
| WING Bird | 1 | 738 | 730 | 264 | 33 | 221 | 288 | 33 | 0.57 |
| WING Dragon | 1 | 1,634 | 1,616 | 411 | 58 | 305 | 432 | 57 | 0.67 |
| Hand - Realistic | 1 | 831 | 820 | 142 | 24 | 96 | 159 | 24 | 0.65 |
| Foot - Realistic | 1 | 1,497 | 1,481 | 113 | 16 | 83 | 113 | 16 | 0.77 |
| Head - Stylized | 3 | 5,722 | 5,798 | 901 | 167 | 863 | 1302 | 164 | 1.62 |
| Head (Animation) - Realistic | 5 | 5,134 | 5,122 | 901 | 167 | 863 | 1302 | 164 | 2.10 |

### 1.4 Rig Creator 1.5.3 (18 rigs, 32.44 MB)

| Subject | Mesh obj | Verts | Faces | Bones | Deform | Constraints | Drivers | Bendy | MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 962 | 188 | 848 | 250 | 139 | 0.34 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 962 | 188 | 848 | 250 | 139 | 0.62 |
| BIPED Tail | 1 | 762 | 760 | 962 | 188 | 848 | 250 | 139 | 0.35 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 962 | 188 | 848 | 250 | 139 | 13.04 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 962 | 188 | 848 | 250 | 139 | 13.05 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 962 | 188 | 848 | 250 | 139 | 1.17 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 962 | 188 | 848 | 250 | 139 | 1.16 |
| LEG Single | 1 | 138 | 136 | 12 | 4 | 6 | 0 | 0 | 0.06 |
| LEG Pair | 1 | 290 | 288 | 26 | 9 | 13 | 0 | 0 | 0.07 |
| LEG Digitigrade | 1 | 146 | 144 | 12 | 4 | 6 | 0 | 0 | 0.06 |
| QUAD Dog | 1 | 590 | 588 | 76 | 30 | 38 | 0 | 0 | 0.09 |
| QUAD Horse | 1 | 690 | 688 | 76 | 30 | 38 | 0 | 0 | 0.09 |
| WING Bird | 1 | 738 | 730 | 64 | 28 | 32 | 0 | 0 | 0.09 |
| WING Dragon | 1 | 1,634 | 1,616 | 120 | 52 | 60 | 0 | 0 | 0.14 |
| Hand - Realistic | 1 | 831 | 820 | 42 | 21 | 21 | 0 | 0 | 0.31 |
| Foot - Realistic | 1 | 1,497 | 1,481 | 24 | 12 | 12 | 0 | 0 | 0.48 |
| Head - Stylized | 3 | 5,722 | 5,798 | 8 | 4 | 4 | 0 | 0 | 0.40 |
| Head (Animation) - Realistic | 5 | 5,134 | 5,122 | 8 | 4 | 4 | 0 | 0 | 0.93 |

### 1.5 Mixamo add-on 1.2.3 control rig (7 rigs, 27.94 MB)

| Subject | Mesh obj | Verts | Faces | Bones | Deform | Constraints | Drivers | Bendy | MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 98 | 25 | 84 | 100 | 0 | 0.13 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 168 | 65 | 114 | 100 | 0 | 0.40 |
| BIPED Tail | 1 | 762 | 760 | 98 | 25 | 84 | 100 | 0 | 0.13 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 168 | 65 | 114 | 100 | 0 | 12.76 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 168 | 65 | 114 | 100 | 0 | 12.77 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 168 | 65 | 114 | 100 | 0 | 0.88 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 168 | 65 | 114 | 100 | 0 | 0.87 |

### 1.6 Unrigged meshes (16 sets, 28.71 MB)

| Subject | Mesh obj | Verts | Faces | Verts after modifiers | Bones | MB |
|---|---:|---:|---:|---:|---:|---:|
| BIPED Light | 1 | 666 | 664 | 666 | - | 0.07 |
| BIPED Heavy | 5 | 6,388 | 6,288 | 8,310 | - | 0.23 |
| BIPED Tail | 1 | 762 | 760 | 762 | - | 0.07 |
| Body Male - Realistic | 3 | 11,674 | 11,678 | 678,534 | - | 12.57 |
| Body Female - Realistic | 3 | 11,674 | 11,678 | 678,534 | - | 12.58 |
| Body Male - Stylized | 3 | 14,106 | 14,164 | 14,106 | - | 0.69 |
| Body Female - Stylized | 3 | 14,106 | 14,164 | 14,106 | - | 0.68 |
| LEG Single | 1 | 138 | 136 | 138 | - | 0.05 |
| LEG Pair | 1 | 290 | 288 | 290 | - | 0.06 |
| LEG Digitigrade | 1 | 146 | 144 | 146 | - | 0.05 |
| QUAD Dog | 1 | 590 | 588 | 590 | - | 0.07 |
| QUAD Horse | 1 | 690 | 688 | 690 | - | 0.07 |
| WING Bird | 1 | 738 | 730 | 738 | - | 0.07 |
| WING Dragon | 1 | 1,634 | 1,616 | 1,634 | - | 0.09 |
| Head - Stylized | 3 | 5,722 | 5,798 | 5,722 | - | 0.41 |
| Head (Animation) - Realistic | 5 | 5,134 | 5,122 | 14,842 | - | 0.94 |
| foot realistic | no split file | | | | - | |
| hand realistic | no split file | | | | - | |

The realistic body objects evaluate to 677,442 vertices each (10,582 raw) because they carry a multiresolution modifier (the Blender Studio "scan data with multiresolution details"). This is why they are 12.6 MB each and why the 10 realistic-body rigs are 130.6 MB.

### 1.7 Notes against `RIG_NOTES.txt`

Bones and deform bones of all 79 rigs, and the face counts of the 9 base meshes and the 5 BIPED Heavy parts, were parsed from the notes and compared by script. Where the notes list a subject twice (before and after the face rigs), the last row was used.

**Rig Creator rest offsets: they agree.** The notes give a "rest offset" per Rig Creator human: the largest distance of any evaluated vertex from the unrigged mesh. The first pass measured the files as loaded and got 0.005 to 0.20 mm, and called that a disagreement. That measured a rig whose drivers are dead. The review evaluated the 250 drivers of each rig by hand from the values stored in the file, then measured again. All 7 values reproduce.

- The 250 drivers per rig sit on the rig object. 105 are scripted expressions, 145 are "average" drivers. 230 have a 2-point mapping curve, 20 a generator modifier. Every variable reads `RGC_Armature_GrupsProps[0].<name>` on the rig object (63 distinct names).
- The values are in the file: raw ID properties named `RGC_Armature_GrupsProps` on the rig object, for example `arm_ik_fk_L = 1.0`, `leg_ik_fk_L = 1.0`, `arm_rot_L = 1`, `arm_stretch_to_L = 1`, `eyes = 2.0`, `corner_mouth_L = 0.988`. All 63 names that the drivers read are present. The paths fail only because the property-group type is registered by the add-on. No defaults from the add-on's source were needed.
- 21 of the 250 drivers write to properties that do not exist in the rig: weights of Armature-constraint targets the constraint does not have (`ik_arm_L/R.003` targets 0 to 4, `ik_leg_L/R` targets 0 to 2, `subeyes` targets 0 to 2) and `use_stretch` on the IK constraints of `ik_thumb_L/R.002`. These are the 21 "Invalid driver" lines printed at load. They stay invalid even with the add-on installed.
- Evaluating the other 229 by hand gives 99 driven values that differ from the stored ones: arm and leg IK/FK blends, the arm-rotation IK constraints, IK stretch on arms and fingers, finger and arm "follow" switches, mouth-corner and eye/head blends.
- Method: evaluate the expression (simple arithmetic and comparisons) or take the average of the variables, apply the driver's own mapping curve, set the driven property, mute the driver.

| Rig Creator row | Notes (mm) | As loaded, drivers dead: max (mm) | As loaded, mean (mm) | Rest position max (mm) | Drivers evaluated by hand (mm) | IK foot / IK hand moved 0.15 m: dead, then evaluated (mm) |
|---|---:|---:|---:|---:|---:|---|
| biped_heavy | 1.345 | 0.0054 | 0.0011 | 0.0004 | 1.3450 | 0 / 0, then 285.9 / 213.3 |
| biped_light | 1.402 | 0.0052 | 0.0016 | 0.0005 | 1.4022 | 0 / 0, then 279.3 / 214.9 |
| biped_tail | 1.402 | 0.0051 | 0.0015 | 0.0005 | 1.4019 | 0 / 0, then 279.3 / 214.9 |
| body_male_realistic | 1.335 | 0.1955 | 0.009 | 0.0046 | 1.3336 | 0 / 0, then 268.5 / 213.8 |
| body_female_realistic | 6.707 | 0.0794 | 0.0049 | 0.0459 | 6.7721 | 0 / 0, then 269.2 / 215.5 |
| body_female_stylized | 1.251 | 0.0054 | 0.0018 | 0.0005 | 1.2513 | 0 / 0, then 269.6 / 215.7 |
| body_male_stylized | 2.475 | 0.0647 | 0.0029 | 0.0647 | 2.4749 | 0 / 0, then 260.4 / 215.6 |

Six of the seven agree within 0.002 mm. The realistic female body gives 6.772 mm here and 6.707 mm in the notes; this gap is not explained (a different multiresolution level when the notes were made is one possibility, not checked). The 7 Mixamo "rest offset" values in the notes also agree with the measured maximum (notes 0.018 to 0.065 mm; measured 0.018 to 0.066 mm).

What this means: a Rig Creator human rig in this file, opened in Bforartists or Blender without Rig Creator, is a different rig from the one its animator saw. Its IK hand and IK foot controls do nothing, the IK/FK and follow switches are frozen at values the add-on would not produce, and its rest shape differs by 1.25 to 6.8 mm from the shape with the add-on running. Limits: the hand evaluation assumes the add-on does nothing during evaluation beyond supplying those stored values (no update callbacks were run). The add-on itself was not run, so confirmation with the add-on registered is still open.

**Differences that are not errors but matter when reading the notes:**

- The notes list Rigify bodies and heads twice: 410 bones / 73 deform (body) and 18 / 4 (head) before the face rigs, 706 / 160 and 314 / 91 after. The files have the later numbers.
- The notes say Rig Creator "ships human templates only, so only the 7 human-shaped pieces are here", then add 11 generator rigs further down. The files have 18 Rig Creator rigs (7 + 11).
- The notes' bone table header has a column for a fourth engine that has no rows and no files in the master. Dashes only.
- The face-count table in the notes covers the 9 in-house base meshes only. Face counts of the realistic bodies (10,590), stylized bodies (12,500), heads (3,234 and 4,134), hand (820) and foot (1,481) are not in the notes; they come from the files.
- The notes have no row for the unrigged Hand and Foot, and the master has no split mesh file for them (see 2.2).

**Checked and found equal (no disagreement):** the split manifest against the files (bones, deform bones, bound-mesh vertices and faces, 79 rigs); the full-file inventory against the files (bones, deform, bendy bones, constraints, drivers, 79 rigs); BIPED Heavy set total 6,288 faces; the copy offsets (+8, +16, +24, +32, +40 m along +Y for Rigify, Auto-Rig Pro, CloudRig, Rig Creator, Mixamo, measured from object positions, all exact).

**Manifest quirks (not errors in the files):** the manifest lists 11 extra mesh objects in `rigify__head_stylized` (Mixamo-style custom shapes `cs_user_Ctrl_*` with no faces, parent `cs_grp`). The probe counts 3 bound meshes there. Several files carry objects of other rigs or unused widgets. Every Auto-Rig Pro file carries unused `cs_*` shape objects: 86 to 120 per file, 772 in BIPED Heavy (the first pass counted 40 to 718 with another, unstated rule). `rigify__biped_light` carries 720 widget objects named after the BIPED Heavy rig and `rigify__wing_dragon` 1,125 named after the Body Female - Realistic rig. They add file size and clutter and do not belong in a repository subset.

## 2. Sanity of the split files

Each of the 79 rig files was opened in a fresh Bforartists process (background mode, factory settings, autoexec off, fresh user-resources folder). Tests:

1. **Load**: process exit code 0 and no ERROR line. Warning lines are counted and listed.
2. **Armature evaluates**: the evaluated pose has finite matrices for every bone.
3. **Binding**: each bound mesh has an enabled armature modifier whose object is the generated rig, or is parented to a bone that exists.
4. **Pose test (first pass's rule)**: pick the first pose bone (file order) that is visible, has a rotation axis not locked, has a parent, and has a custom shape. Rotate it 0.3 rad about its first unlocked axis; compare evaluated vertices of the bound meshes with the unposed ones; "moves" means at least one vertex more than 0.1 mm. Where it moves nothing, the probe goes on down the list (up to 40 candidates) and records the first control that moves any vertex and the first that moves only part of the mesh. The CloudRig light, heavy and tail files have no custom shapes at all; for them the test uses the first visible, unlocked, non-root, non-deform bone that is not a mechanism or original bone.
5. **Pose test (review's rule)**: candidates per engine: IK foot and hand targets moved, root, torso and head rotated 0.3 rad; for the Rig Creator generator rigs every `cont_ik_*.003` IK target and every `FK*.001` chain root. Pass: at least one control moves the mesh more than 1 mm.
6. **Rest pose**: evaluated vertices of each rig mesh compared with the same-named mesh in the unrigged mesh file (same program, same local coordinates). Two readings: (a) *as loaded* = file as saved, constraints and drivers live; (b) *rest position* = armature pose position set to Rest. Limit 0.1 mm. Object transforms were compared too: largest difference of the 3x3 part 0.00001, placement of eyes relative to the body 0.000 mm. The review also compared the raw mesh data of the rig files with the unrigged files: identical (0.0 mm).

Results per file (first pass's rule). *Load* "ok" = exit 0, no error. *Bound* = meshes with a modifier on the rig / bone-parented / total. *First control* = bone chosen by the rule and the largest vertex displacement it caused (mm). *Moves part* = first control that moves some but not nearly all vertices and how much of the mesh it moves. *Rest as loaded* and *rest position* = worst vertex distance to the unrigged mesh, mm ("n/a" = no unrigged file).

| File | Load | Evaluates | Bound | First control (max move mm) | First control that moves part of the mesh (share) | Rest as loaded | Rest position |
|---|---|---|---|---|---|---|---|
| rigify__biped_light | ok | yes | 1/0/1 | VIS_upper_arm_ik_pole.L (0.0) | torso (89 %) | 0.002 | 0.001 |
| rigify__biped_heavy | ok | yes | 5/0/5 | VIS_upper_arm_ik_pole.L (0.0) | torso (88 %) | 0.002 | 0.001 |
| rigify__biped_tail | ok | yes | 1/0/1 | VIS_upper_arm_ik_pole.L (0.0) | torso (91 %) | 0.002 | 0.001 |
| rigify__body_male_realistic | ok | yes | 1/2/3 | eyes (0.0) | torso (73 %) | 0.005 | 0.005 |
| rigify__body_female_realistic | ok | yes | 1/2/3 | eyes (0.0) | torso (85 %) | 0.010 | 0.003 |
| rigify__body_male_stylized | ok | yes | 1/2/3 | eyes (0.0) | torso (92 %) | 0.012 | 0.001 |
| rigify__body_female_stylized | ok | yes | 1/2/3 | eyes (0.0) | torso (82 %) | 0.002 | 0.000 |
| rigify__leg_single | ok | yes | 1/0/1 | foot_tweak.L (21.239) | foot_tweak.L (57 %) | 0.001 | 0.000 |
| rigify__leg_pair | ok | yes | 1/0/1 | foot_tweak.L (21.238) | foot_tweak.L (27 %) | 0.001 | 0.000 |
| rigify__leg_digitigrade | ok | yes | 1/0/1 | toe_tweak.L (18.252) | toe_tweak.L (52 %) | 0.000 | 0.000 |
| rigify__quad_dog | ok | yes | 1/0/1 | VIS_front_thigh_ik_pole.L (0.0) | torso (84 %) | 0.007 | 0.000 |
| rigify__quad_horse | ok | yes | 1/0/1 | VIS_front_thigh_ik_pole.L (0.0) | torso (82 %) | 0.031 | 0.001 |
| rigify__wing_bird | ok | yes | 1/0/1 | VIS_thigh_ik_pole.L (0.0) | torso (91 %) | 0.005 | 0.001 |
| rigify__wing_dragon | ok | yes | 1/0/1 | VIS_front_thigh_ik_pole.L (0.0) | torso (93 %) | 0.017 | 0.002 |
| rigify__hand_realistic | ok | yes | 1/0/1 | f_index.01_master.L (25.602) | f_index.01_master.L (18 %) | n/a | n/a |
| rigify__foot_realistic | ok | yes | 1/0/1 | toe_big.01.L (10.318) | toe_big.01.L (17 %) | n/a | n/a |
| rigify__head_stylized | ok | yes | 1/2/3 | master_eye.L (12.501) | master_eye.L (13 %) | 0.001 | 0.000 |
| rigify__head_animation_realistic | ok | yes | 1/4/5 | master_eye.L (3.558) | master_eye.L (13 %) | 0.002 | 0.001 |
| arp__biped_light | ok | yes | 1/0/1 | c_traj (540.79) | c_root_master.x (85 %) | 0.004 | 0.000 |
| arp__biped_heavy | ok | yes | 5/0/5 | c_traj (543.244) | c_root_master.x (85 %) | 0.008 | 0.000 |
| arp__biped_tail | ok | yes | 1/0/1 | c_traj (540.79) | c_root_master.x (87 %) | 0.015 | 0.000 |
| arp__body_male_realistic | ok | yes | 1/2/3 | c_traj (503.555) | c_root_master.x (69 %) | 0.008 | 0.003 |
| arp__body_female_realistic | ok | yes | 1/2/3 | c_traj (490.711) | c_root_master.x (69 %) | 0.010 | 0.010 |
| arp__body_male_stylized | ok | yes | 1/2/3 | c_traj (536.241) | c_root_master.x (90 %) | 0.004 | 0.000 |
| arp__body_female_stylized | ok | yes | 1/2/3 | c_traj (482.228) | c_root_master.x (79 %) | 0.004 | 0.000 |
| arp__leg_single | ok | yes | 1/0/1 | c_traj (296.85) | c_toes_pinky1.l (5 %) | 0.001 | 0.000 |
| arp__leg_pair | ok | yes | 1/0/1 | c_traj (328.118) | c_root_master.x (19 %) | 0.003 | 0.000 |
| arp__leg_digitigrade | ok | yes | 1/0/1 | c_traj (308.629) | c_thigh_b.l (48 %) | **0.212** | 0.000 |
| arp__quad_dog | ok | yes | 1/0/1 | c_traj (330.934) | c_root_master.x (84 %) | 0.034 | 0.000 |
| arp__quad_horse | ok | yes | 1/0/1 | c_traj (726.019) | c_root.x (36 %) | 0.013 | 0.000 |
| arp__wing_bird | ok | yes | 1/0/1 | c_traj (273.244) | c_root_master.x (78 %) | 0.049 | 0.000 |
| arp__wing_dragon | ok | yes | 1/0/1 | c_traj (974.019) | c_root_master.x (51 %) | 0.046 | 0.001 |
| arp__hand_realistic | ok | yes | 1/0/1 | c_traj (61.347) | c_pinky1_base.l (68 %) | n/a | n/a |
| arp__foot_realistic | ok | yes | 1/0/1 | c_traj (63.727) | c_thigh_b.l (31 %) | n/a | n/a |
| arp__head_stylized | ok | yes | 1/2/3 | c_traj (99.685) | c_skull_01.x (61 %) | 0.002 | 0.000 |
| arp__head_animation_realistic | ok | yes | 1/4/5 | c_traj (130.611) | c_skull_01.x (61 %) | 0.001 | 0.001 |
| cloudrig__biped_light | ok | yes | 1/0/1 | Properties_Character_Human (0.0) [no shapes: fallback] | TORSO-Spine (86 %) | 0.037 | 0.000 |
| cloudrig__biped_heavy | ok | yes | 5/0/5 | Properties_Character_Human (0.0) [no shapes: fallback] | TORSO-Spine (87 %) | 0.041 | 0.000 |
| cloudrig__biped_tail | ok | yes | 1/0/1 | Properties_Character_Human (0.0) [no shapes: fallback] | TORSO-Spine (88 %) | 0.036 | 0.000 |
| cloudrig__body_male_realistic | ok | yes | 1/2/3 | TORSO-Spine (253.759) | TORSO-Spine (72 %) | **0.164** | 0.004 |
| cloudrig__body_female_realistic | ok | yes | 1/2/3 | TORSO-Spine (231.64) | TORSO-Spine (72 %) | **0.941** | 0.007 |
| cloudrig__body_male_stylized | ok | yes | 1/2/3 | TORSO-Spine (279.568) | TORSO-Spine (91 %) | **0.117** | 0.001 |
| cloudrig__body_female_stylized | ok | yes | 1/2/3 | TORSO-Spine (231.12) | TORSO-Spine (81 %) | 0.091 | 0.000 |
| cloudrig__leg_single | ok | yes | 1/0/1 | IK-Foot.L (76.155) | IK-Foot.L (47 %) | 0.055 | 0.000 |
| cloudrig__leg_pair | ok | yes | 1/0/1 | IK-Foot.L (76.154) | IK-Foot.L (22 %) | **0.113** | 0.000 |
| cloudrig__leg_digitigrade | ok | yes | 1/0/1 | IK-Foot.L (129.762) | IK-Foot.L (58 %) | 0.002 | 0.000 |
| cloudrig__quad_dog | ok | yes | 1/0/1 | TORSO-Spine (270.873) | TORSO-Spine (71 %) | 0.009 | 0.000 |
| cloudrig__quad_horse | ok | yes | 1/0/1 | TORSO-Spine (596.487) | TORSO-Spine (65 %) | 0.009 | 0.001 |
| cloudrig__wing_bird | ok | yes | 1/0/1 | TORSO-Spine (179.997) | TORSO-Spine (72 %) | **0.968** | 0.000 |
| cloudrig__wing_dragon | ok | yes | 1/0/1 | TORSO-Spine (855.784) | TORSO-Spine (90 %) | 0.013 | 0.001 |
| cloudrig__hand_realistic | ok | yes | 1/0/1 | IK-Hand.L (73.743) | IK-Hand.L (all) | n/a | n/a |
| cloudrig__foot_realistic | ok | yes | 1/0/1 | IK-Foot.L (59.942) | IK-Foot.L (89 %) | n/a | n/a |
| cloudrig__head_stylized | ok | yes | 1/2/3 | ACT-Eyelid_Upper.L (0.0) | ROOT-Eye.L (11 %) | **0.128** | 0.000 |
| cloudrig__head_animation_realistic | ok | yes | 1/4/5 | ACT-Eyelid_Upper.L (0.0) | ROOT-Eye.L (under 1 %) | **0.150** | 0.002 |
| rigcreator__biped_light | ok (21 warn) | yes | 1/0/1 | ik_arm_L.003 (0.0) | shoulders (59 %) | 0.005 | 0.001 |
| rigcreator__biped_heavy | ok (21 warn) | yes | 5/0/5 | ik_arm_L.003 (0.0) | shoulders (56 %) | 0.005 | 0.000 |
| rigcreator__biped_tail | ok (21 warn) | yes | 1/0/1 | ik_arm_L.003 (0.0) | shoulders (52 %) | 0.005 | 0.001 |
| rigcreator__body_male_realistic | ok (21 warn) | yes | 1/2/3 | ik_arm_L.003 (0.0) | shoulders (67 %) | **0.196** | 0.005 |
| rigcreator__body_female_realistic | ok (21 warn) | yes | 1/2/3 | ik_arm_L.003 (0.0) | shoulders (67 %) | 0.079 | 0.046 |
| rigcreator__body_male_stylized | ok (21 warn) | yes | 1/2/3 | ik_arm_L.003 (0.0) | shoulders (64 %) | 0.065 | 0.065 |
| rigcreator__body_female_stylized | ok (21 warn) | yes | 1/2/3 | ik_arm_L.003 (0.0) | shoulders (65 %) | 0.005 | 0.001 |
| rigcreator__leg_single | ok | yes | 1/0/1 | FKtoe.L.001 (28.629) | FKtoe.L.001 (24 %) | 0.000 | 0.000 |
| rigcreator__leg_pair | ok | yes | 1/0/1 | cont_ik_thigh.L.001 (0.001) | none moves | 0.001 | 0.000 |
| rigcreator__leg_digitigrade | ok | yes | 1/0/1 | FKtoe.L.001 (65.666) | FKtoe.L.001 (39 %) | 0.001 | 0.000 |
| rigcreator__quad_dog | ok | yes | 1/0/1 | FKfront_toe.L.001 (28.782) | FKfront_toe.L.001 (6 %) | 0.003 | 0.000 |
| rigcreator__quad_horse | ok | yes | 1/0/1 | FKfront_toe.L.001 (70.114) | FKfront_toe.L.001 (6 %) | 0.003 | 0.000 |
| rigcreator__wing_bird | ok | yes | 1/0/1 | FKwing.01.L.001 (260.36) | FKwing.01.L.001 (21 %) | 0.002 | 0.000 |
| rigcreator__wing_dragon | ok | yes | 1/0/1 | FKfront_toe.L.001 (86.367) | FKfront_toe.L.001 (2 %) | 0.005 | 0.001 |
| rigcreator__hand_realistic | ok | yes | 1/0/1 | FKpalm.01.L.001 (54.485) | FKpalm.01.L.001 (36 %) | n/a | n/a |
| rigcreator__foot_realistic | ok | yes | 1/0/1 | FKtoe_big.01.L.001 (8.331) | FKtoe_big.01.L.001 (17 %) | n/a | n/a |
| rigcreator__head_stylized | ok | yes | 1/2/3 | FKneck.01.001 (96.522) | FKneck.01.003 (95 %) | 0.000 | 0.000 |
| rigcreator__head_animation_realistic | ok | yes | 1/4/5 | FKneck.01.001 (83.572) | FKneck.01.002 (95 %) | 0.001 | 0.002 |
| mixamo__biped_light | ok | yes | 1/0/1 | Ctrl_Hips (253.991) | Ctrl_Hips (89 %) | 0.021 | 0.000 |
| mixamo__biped_heavy | ok | yes | 5/0/5 | Ctrl_Thumb1_Left (35.963) | Ctrl_Thumb1_Left (3 %) | 0.022 | 0.000 |
| mixamo__biped_tail | ok | yes | 1/0/1 | Ctrl_Hips (266.527) | Ctrl_Hips (90 %) | 0.021 | 0.000 |
| mixamo__body_male_realistic | ok | yes | 1/2/3 | Ctrl_Thumb1_Left (31.182) | Ctrl_Thumb1_Left (2 %) | 0.051 | 0.005 |
| mixamo__body_female_realistic | ok | yes | 1/2/3 | Ctrl_Thumb1_Left (36.058) | Ctrl_Thumb1_Left (2 %) | 0.018 | 0.002 |
| mixamo__body_male_stylized | ok | yes | 1/2/3 | Ctrl_Thumb1_Left (38.204) | Ctrl_Thumb1_Left (2 %) | 0.023 | 0.000 |
| mixamo__body_female_stylized | ok | yes | 1/2/3 | Ctrl_Thumb1_Left (30.563) | Ctrl_Thumb1_Left (2 %) | 0.066 | 0.000 |

### 2.1 Findings

**Load, evaluation, binding: no failure** in 79 of 79 files. Load warnings: the 7 Rig Creator human files print 21 "Invalid driver" warnings each (section 3); the 36 Rigify and CloudRig files print "scripts disabled ... skipping" lines (section 3).

**Pose test, first control moves nothing** (24 files, first pass's rule). The control the rule picks is a helper, not a deforming control:

- `ik_arm_L.003` (7): rigcreator__biped_heavy, rigcreator__biped_light, rigcreator__biped_tail, rigcreator__body_female_realistic, rigcreator__body_female_stylized, rigcreator__body_male_realistic, rigcreator__body_male_stylized. Next control that moves the mesh: `Root_move.001`.
- `eyes` (4): rigify__body_female_realistic, rigify__body_female_stylized, rigify__body_male_realistic, rigify__body_male_stylized. Next control that moves the mesh: `torso`.
- `Properties_Character_Human` (3): cloudrig__biped_heavy, cloudrig__biped_light, cloudrig__biped_tail. Next control that moves the mesh: `TORSO-Spine`.
- `VIS_upper_arm_ik_pole.L` (3): rigify__biped_heavy, rigify__biped_light, rigify__biped_tail. Next control that moves the mesh: `torso`.
- `VIS_front_thigh_ik_pole.L` (3): rigify__quad_dog, rigify__quad_horse, rigify__wing_dragon. Next control that moves the mesh: `torso`.
- `ACT-Eyelid_Upper.L` (2): cloudrig__head_animation_realistic, cloudrig__head_stylized. Next control that moves the mesh: `FK-Neck`.
- `cont_ik_thigh.L.001` (1): rigcreator__leg_pair. The first pass found no control within 40 candidates; the review did (see below).
- `VIS_thigh_ik_pole.L` (1): rigify__wing_bird. Next control that moves the mesh: `torso`.

Cause by engine. Rigify: the `VIS_*_ik_pole` bones only show or hide pole targets, and `eyes` is a target. CloudRig: `Properties_Character_Human` is a bone that holds switches, and `ACT-Eyelid_Upper.L` is an eyelid action bone. These are not rig failures; they show that "first control with a custom shape" is a poor automatic pick. **Rig Creator human files are different:** `ik_arm_L.003` is the IK hand target, and it moves nothing because the IK/FK drivers are dead without the add-on (section 1.7). That is a failure for anyone who opens the file without Rig Creator. A better rule for a real test is "first control that a measurement shows moves the mesh", as in the earlier rig-measuring work.

**Rig Creator LEG Pair.** The first pass's rule found no working control in its 3 candidates: the IK limb root (IK re-solves to the same target: 0.001 mm), the IK chain's first bone (overridden by the IK constraint) and the pole target (rotating a pole does nothing). The rule skips bones without a parent (both IK targets and `FKhips.001` have none) and bones without a custom shape. The review found: the IK foot target `cont_ik_thigh.L.003` moves the leg 191.4 mm (53 % of the vertices), `FKhips.001` turns the whole mesh 47.4 mm, `FKtoe.L.001` 28.6 mm. So the rig works. But **7 of its 11 controls have no custom shape**: the whole right leg (`cont_ik_thigh.R.001/.003/.004`, `ik_thigh.R.001`), both toes and `FKhips.001`. The other 10 Rig Creator generator rigs have shapes on all controls.

**Auto-Rig Pro: the first pass's rule picks `c_traj`** (the whole-rig trajectory control) in all 18 files; it moves 99 to 100 % of the mesh. That passes the rule but is a weak test. The "moves part" column shows the first control that moves only part of the mesh (for Auto-Rig Pro 5 to 91 % of the vertices).

**Every file has a working control (review's rule): 79 of 79.** At least one control moves the mesh more than 1 mm in each file; the largest per file runs from 10 mm (Rigify foot, toe) to 860 mm (Auto-Rig Pro dragon).

**Rest pose against the unrigged mesh, as loaded: 9 files above 0.1 mm** (the other 62 compared files are at or below it):

| File | Worst (mm) | Vertices over 0.1 mm | Same file, rest position (mm) |
|---|---:|---:|---:|
| arp__leg_digitigrade | 0.2125 | 34 of 146 | 0.0001 |
| cloudrig__body_female_realistic | 0.9411 | 36794 of 677,442 | 0.0073 |
| cloudrig__body_male_realistic | 0.1643 | 6094 of 677,442 | 0.0035 |
| cloudrig__body_male_stylized | 0.1169 | 72 of 12,502 | 0.0006 |
| cloudrig__head_animation_realistic | 0.15 | 39 of 12,950 | 0.0016 |
| cloudrig__head_stylized | 0.1284 | 8 of 4,118 | 0.0001 |
| cloudrig__leg_pair | 0.1129 | 6 of 290 | 0.0002 |
| cloudrig__wing_bird | 0.9678 | 72 of 738 | 0.0002 |
| rigcreator__body_male_realistic | 0.1955 | 25109 of 677,442 | 0.0046 |

With the armature in rest position the review found every compared file within 0.0647 mm (the first pass's nine files above 0.1 mm are within 0.008 mm in rest position). Worst case 0.97 mm is on a model about 2 m long. Positions are compared in object-local space, so the 8 to 40 m offsets of the copies do not enter.

**Cause of the offsets: bendy-bone handles that are not at rest.** Method: per-vertex offset against the unrigged mesh, the deform bones that carry the worst vertices, each deform bone's evaluated deviation from rest (including every bendy segment), then every constraint switched off one at a time and every bendy-bone driver reset to neutral one at a time. Multiresolution was set to level 0 on both sides during the sweeps (worst 0.957 instead of 0.941 mm on the female body); the confirming test ran at full resolution.

- **CloudRig WING Bird (0.968 mm), worked case:** the worst 40 vertices belong to `DEF-Forearm_1.L/R`. The forearm deform bones sit at rest (0.004 mm at head and tail); their bendy segments do not (0.16 to 0.18 mm). Their tangent handle `STR-Forearm_2.L/R` is turned 0.262 / 0.265 degrees from its rest orientation. Its parent `STR-H-Forearm_2` copies `STR-Forearm_1` fully, then 50 % of `STR-Hand`, then aims at `STR-Hand`, so any mismatch between hand and forearm rest orientation turns the handle. Setting the two handles back onto their rest matrices: **0.968 to 0.008 mm**.
- **CloudRig Body Female - Realistic (0.941 mm), worked case:** same mechanism on the shins. `STR-Knee_2.L/R` are turned 0.806 / 0.807 degrees; worst vertices on `DEF-Knee_1/2`. Handles back on rest: **0.941 to 0.017 mm**.
- **Ruled out for both:** the stored pose (no pose bone off identity; clearing the pose changes nothing), drivers (196 bendy-bone drivers on the bird reset one by one: no change), bendy pose values (none off neutral on the bird). No single constraint lowers the offset when switched off. Switching off the `Copy Transforms (Last)` constraint of an `STR-H-*` bone collapses the bone (NaN values); an early version of the sweep read that as 0.0 mm until a NaN guard was added.
- **The other 7 files:** CloudRig Body Male - Realistic, Body Male - Stylized and LEG Pair have the same shin handle turn (0.09 to 0.13 degrees). The two CloudRig heads have eyelid tangent handles `STR-TAN-Eyelid_*` turned 0.14 to 11 degrees. Auto-Rig Pro LEG Digitigrade (0.21 mm): the toe bones copy rotation from `c_toes_ik.l`; switching off `toes_01.l / ik_rot` gives 0.0017 mm. Rig Creator Body Male - Realistic (0.20 mm): mouth bones (`def_mouth_*`); switching off `rot_mouth / Damped Track` lowers it to 0.128 mm only (face bones were not fitted, per the notes).
- The notes already describe this mechanism for wrists and calves: "hand/foot roll adjusted (untwist) until STR-Hand / STR-Foot is not twisted against the forearm / shin, otherwise the bendy segments turn the wrist / calf at rest". The residual turn is what is left after that fix.

**Saved pose is not identity** (pose bones off identity by more than 1e-6 as loaded) in 10 files, with 1 or 2 bones each: 5 Auto-Rig Pro files (`arp__biped_heavy`, `arp__biped_light`, `arp__body_female_realistic`, `arp__body_female_stylized`, `arp__quad_horse`) and 5 Rig Creator files (the bone is `ik_tongue.004`). `rigify__quad_dog` has only float noise. Clearing the stored pose changes no rest offset in any of the 71 compared files (0.000 mm). Not an error, but "as loaded" is then not strictly rest.

**CloudRig light, heavy and tail biped files have no custom shapes** (0 bones with a shape; 24 on the CloudRig bodies, quadrupeds and wings, 4 to 10 on legs, hand and foot, 514 on the heads). Their controls draw as plain bones. The notes list a `_widgets` collection for the CloudRig row; whether the widget objects exist in these three files was not checked, but no bone uses one.

### 2.2 Cross-engine check, hand and foot

No unrigged mesh file exists for Hand - Realistic and Foot - Realistic, so these were compared in rest position against the Rigify copy of the same subject. Largest difference: Auto-Rig Pro hand 0.0006 mm, CloudRig hand 0.0006 mm, Rig Creator hand 0.0006 mm, Auto-Rig Pro foot 0.0011 mm, CloudRig foot 0.0008 mm, Rig Creator foot 0.001 mm (limit 0.1 mm: pass). That shows the four rigs hold the same mesh; it does not show the mesh equals the original, because no original is in the split set. (Not rerun by the review.)

Mixamo has no hand or foot rig. Weight quality, deformation quality at larger poses, IK/FK switching and constraint stretching were not judged.

## 3. Scripts in the file (autoexec off)

Scripts were never enabled. Drivers were read after load and after one frame update, using Blender's validity flag and, in the review, a second test that resolves every variable target by hand. The load log shows which text scripts were skipped.

**Result in one line:** no driver anywhere needs Python (0 drivers with a non-simple scripted expression in 14,632 drivers across all data-blocks of the 79 files; 14,572 of them on the rig objects and their armature data). What is lost with scripts off is the rig user interface that lives in text blocks, plus (independent of autoexec) the drivers that need an add-on or a bone property that is not in the file.

| Engine | Files | Drivers (rig object and armature data) | Scripted, simple expression | Need Python autoexec | Invalid after load | Files that skip text scripts | Text blocks skipped | Script text in files (KB, uncompressed) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rigify | 18 | 1867 | 655 | 0 | 0 | 18 | 33 | 2422 |
| Auto-Rig Pro 3.72.37 | 18 | 2823 | 2823 | 0 | 0 | 0 | 0 | 0 |
| CloudRig 2.2.34 | 18 | 7432 | 6609 | 0 | 60 | 18 | 18 | 2343 |
| Rig Creator 1.5.3 | 18 | 1750 | 735 | 0 | 1750 | 0 | 0 | 0 |
| Mixamo add-on 1.2.3 control rig | 7 | 700 | 700 | 0 | 0 | 0 | 0 | 0 |

Across all data-blocks (not only the rig) the review found 1,870 invalid drivers: the 1,750 Rig Creator ones, the 60 CloudRig ones in the table and 60 more on the CloudRig head metarigs. Drivers inside embedded material node trees were not covered.

**What each engine loses without autoexec (read from the text blocks and the log; the UI itself was not run):**

- **Rigify** (18 files): each file has 1 to 4 text blocks `RIG <name>_ui.py` (about 93 to 97 KB each, flagged "register" so they would run on load). 8 of the 18 files hold 2 to 4 blocks: stale copies from regeneration (`.001`, `.002`, `.003`); for example `rigify__body_male_realistic` has 4. The script registers the "Rig Main Properties" panel and "Rig Layers" panel in the sidebar plus the operators for IK to FK snapping, pole toggling, parent switching and baking (`POSE_OT_rigify_*`). Without autoexec none of that appears. The rig still deforms and the switches (below) still exist as bone custom properties.
- **CloudRig** (18 files): one text block `cloudrig.py` (130 KB) that draws the CloudRig sidebar panel (settings, bone-collection panel, snap and bake operators, hotkeys). Lost likewise. The drivers that show and hide IK and FK bone collections are plain expressions and keep working.
- **Auto-Rig Pro, Mixamo, Rig Creator**: no text blocks. Their panels come from the add-on, which is not part of the file. The rigs load and evaluate without it; for Rig Creator humans the result is a changed rig (section 1.7).

**Invalid drivers (independent of autoexec):**

- **Rig Creator, 7 human rigs: all 250 drivers of each rig (1,750 in total) are invalid**, with 21 warnings at load, the same in Blender. They read `RGC_Armature_GrupsProps[0].<name>` (for example `arc_L`, `corner_mouth_L`, `arm_ik_fk_L`, the finger IK/FK blends), a property group type that the Rig Creator add-on registers. Without the add-on the path cannot be resolved, so the 250 driven values (constraint influences and weights, IK stretch flags) stay at their stored values. The values the drivers read are stored in the file on the rig object as raw ID properties (63 values, all present), readable without the add-on. 21 of the 250 drivers write to constraint targets that do not exist and stay invalid even with the add-on. Without the add-on the IK hand and IK foot controls move nothing. The 11 Rig Creator generator rigs have no drivers.
- **CloudRig head rigs, 2 files: 30 invalid drivers on each rig's armature data, plus 30 more in each file on the metarig's armature data** (`CMETA Head - ...`). They drive the visibility of bone collections (`Spine IK`, `Left Arm FK`, ...) and read bone properties `ik_spine`, `ik_left_arm` and so on on the `Properties` bone. The head-only rig has only `fk_hinge_neck`, `fk_hinge_head`, `sticky_eyelids_eyes` there. The collections they would control do not matter for a head; harmless, but the rig is not fully clean.

**Custom properties that rig UI scripts would show** (bone custom properties on the generated rig, numeric; first-pass lists, not rerun). Totals per file are in the table below and in `characters.json` (`custom_props_by_name`).

- Rigify (14 distinct names; all 14 are referenced by the `_ui.py` script): `rubber_tweak`, `FK_limb_follow`, `IK_FK`, `IK_Stretch`, `pole_vector`, `IK_parent`, `pole_parent`, `neck_follow`, `head_follow`, `torso_parent`, `finger_curve`, `eyes_follow`, `mouth_lock`, `tail_follow`.
- Auto-Rig Pro (22): `stretch_length`, `auto_stretch`, `pole_parent`, `ik_fk_switch`, `thigh_twist`, `leg_pin`, `fix_roll`, `head_free`, `arm_twist`, `elbow_pin`, `fingers_grasp`, `bend_all`, `auto_eyelid`, `lips_retain`, `lips_stretch`, `eye_target`, `autolips`, `three_bones_ik`, `leg 001.l`, `leg 001.r`, `neck_twist`, `neck_global_twist`.
- CloudRig (49 distinct; 20 of them are action-influence sliders named `RIG-sintel_actions.00N <arrow> ...` on the two head rigs): `fk_hinge_left_leg`, `ik_stretch_left_leg`, `ik_left_leg`, `ik_pole_follow_left_leg`, `fk_hinge_neck`, `fk_hinge_head`, `fk_hinge_left_arm`, `ik_stretch_left_arm`, `ik_left_arm`, `fk_hinge_right_leg`, `ik_stretch_right_leg`, `ik_right_leg`, `ik_pole_follow_left_arm`, `ik_pole_follow_right_leg`, `Hairstyle`, `Pants`, `Top`, `Hair_Length`, `Spine_ik`, `squash_Spine`, `fk_hinge_right_arm`, `ik_stretch_right_arm`, `ik_right_arm`, `ik_parents_left_arm`, `ik_parents_right_arm`, `ik_pole_follow_right_arm`, `ik_parents_left_leg`, `ik_parents_right_leg`, `sticky_eyelids_eyes`.
- Mixamo (1): `ik_fk_switch` (on the IK hand and foot controls).
- Rig Creator (2, not rig controls: `active_constraint`, `Bone_Constraint_list_index`). The rig controls (63 values) are stored on the rig object as raw ID properties under `RGC_Armature_GrupsProps`, readable without the add-on.

Per rig:

| File | Drivers | Need autoexec | Invalid | Text blocks skipped | Bone custom props (total / distinct) |
|---|---:|---:|---:|---:|---|
| rigify__biped_light | 113 | 0 | 0 | 2 | 39 / 10 |
| rigify__biped_heavy | 193 | 0 | 0 | 1 | 49 / 11 |
| rigify__biped_tail | 114 | 0 | 0 | 1 | 40 / 11 |
| rigify__body_male_realistic | 198 | 0 | 0 | 4 | 51 / 13 |
| rigify__body_female_realistic | 198 | 0 | 0 | 4 | 51 / 13 |
| rigify__body_male_stylized | 198 | 0 | 0 | 3 | 51 / 13 |
| rigify__body_female_stylized | 198 | 0 | 0 | 4 | 51 / 13 |
| rigify__leg_single | 19 | 0 | 0 | 1 | 9 / 7 |
| rigify__leg_pair | 42 | 0 | 0 | 1 | 18 / 7 |
| rigify__leg_digitigrade | 26 | 0 | 0 | 1 | 11 / 7 |
| rigify__quad_dog | 146 | 0 | 0 | 1 | 48 / 11 |
| rigify__quad_horse | 146 | 0 | 0 | 1 | 48 / 11 |
| rigify__wing_bird | 76 | 0 | 0 | 1 | 26 / 11 |
| rigify__wing_dragon | 146 | 0 | 0 | 1 | 48 / 11 |
| rigify__hand_realistic | 40 | 0 | 0 | 2 | 5 / 1 |
| rigify__foot_realistic | 0 | 0 | 0 | 1 | 0 / 0 |
| rigify__head_stylized | 7 | 0 | 0 | 2 | 4 / 4 |
| rigify__head_animation_realistic | 7 | 0 | 0 | 2 | 4 / 4 |
| arp__biped_light | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__biped_heavy | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__biped_tail | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__body_male_realistic | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__body_female_realistic | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__body_male_stylized | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__body_female_stylized | 194 | 0 | 0 | 0 | 55 / 12 |
| arp__leg_single | 53 | 0 | 0 | 0 | 12 / 7 |
| arp__leg_pair | 106 | 0 | 0 | 0 | 24 / 7 |
| arp__leg_digitigrade | 53 | 0 | 0 | 0 | 12 / 7 |
| arp__quad_dog | 271 | 0 | 0 | 0 | 70 / 16 |
| arp__quad_horse | 275 | 0 | 0 | 0 | 75 / 18 |
| arp__wing_bird | 216 | 0 | 0 | 0 | 45 / 11 |
| arp__wing_dragon | 357 | 0 | 0 | 0 | 100 / 20 |
| arp__hand_realistic | 43 | 0 | 0 | 0 | 15 / 8 |
| arp__foot_realistic | 53 | 0 | 0 | 0 | 12 / 7 |
| arp__head_stylized | 19 | 0 | 0 | 0 | 6 / 5 |
| arp__head_animation_realistic | 19 | 0 | 0 | 0 | 6 / 5 |
| cloudrig__biped_light | 264 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__biped_heavy | 492 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__biped_tail | 288 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__body_male_realistic | 492 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__body_female_realistic | 492 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__body_male_stylized | 492 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__body_female_stylized | 492 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__leg_single | 53 | 0 | 0 | 1 | 4 / 4 |
| cloudrig__leg_pair | 112 | 0 | 0 | 1 | 8 / 8 |
| cloudrig__leg_digitigrade | 53 | 0 | 0 | 1 | 4 / 4 |
| cloudrig__quad_dog | 300 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__quad_horse | 306 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__wing_bird | 288 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__wing_dragon | 432 | 0 | 0 | 1 | 28 / 28 |
| cloudrig__hand_realistic | 159 | 0 | 0 | 1 | 4 / 4 |
| cloudrig__foot_realistic | 113 | 0 | 0 | 1 | 4 / 4 |
| cloudrig__head_stylized | 1302 | 0 | 30 (+30 on metarig) | 1 | 13 / 13 |
| cloudrig__head_animation_realistic | 1302 | 0 | 30 (+30 on metarig) | 1 | 13 / 13 |
| rigcreator__biped_light | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__biped_heavy | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__biped_tail | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__body_male_realistic | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__body_female_realistic | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__body_male_stylized | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__body_female_stylized | 250 | 0 | 250 | 0 | 3 / 2 |
| rigcreator__leg_single | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__leg_pair | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__leg_digitigrade | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__quad_dog | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__quad_horse | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__wing_bird | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__wing_dragon | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__hand_realistic | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__foot_realistic | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__head_stylized | 0 | 0 | 0 | 0 | 0 / 0 |
| rigcreator__head_animation_realistic | 0 | 0 | 0 | 0 | 0 / 0 |
| mixamo__biped_light | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__biped_heavy | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__biped_tail | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__body_male_realistic | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__body_female_realistic | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__body_male_stylized | 100 | 0 | 0 | 0 | 4 / 1 |
| mixamo__body_female_stylized | 100 | 0 | 0 | 0 | 4 / 1 |

Other things found in the files: Auto-Rig Pro and Rig Creator files carry object-level properties of unrelated add-ons that were enabled when they were saved (five or more per file). They are inert but ship with the file.

## 4. Opens in Blender

**Builds used.** Bforartists 5.3.0 (Blender 5.4.0 Alpha core) (hash daac4b00d943, built 2026-12-08, file version 5.4.14) and plain Blender 5.4.0 Alpha daily (hash 4fbd8b2332fd, built 2026-12-04, file version 5.4.13). The split files are 5.4.14 (re-saved by Bforartists when split); the full master file is 5.4.11. So this Blender is one file sub-version older than the split files, which is why the warning appears, and newer than the full master file. A newer plain Blender was not available. A Blender older than 5.4 was not tried.

**Method (first pass).** The same probe ran in both programs on 13 files (one per engine, mesh files, plus a quadruped, a head and a body). Evaluated vertex positions (local space, mm) were compared at rest position, as loaded and with one control rotated 0.3 rad. Blender had none of the rig add-ons registered (same as the Bforartists runs).

| File | Opens (exit code) | Same counts (bones, deform, constraints, drivers, invalid drivers, meshes) | Pose control | Worst difference, rest / as loaded / pose (mm) |
|---|---|---|---|---:|
| arp__biped_light | 0 | yes | c_root_master.x | 0.0 |
| arp__quad_dog | 0 | yes | c_root_master.x | 0.0 |
| cloudrig__biped_light | 0 | yes | TORSO-Spine | 0.0 |
| cloudrig__head_stylized | 0 | yes | ROOT-Eye.L | 0.0 |
| mesh__biped_light | 0 | yes | (mesh file, no pose) | 0.0 |
| mesh__body_male_stylized | 0 | yes | (mesh file, no pose) | 0.0 |
| mesh__head_stylized | 0 | yes | (mesh file, no pose) | 0.0 |
| mesh__quad_dog | 0 | yes | (mesh file, no pose) | 0.0 |
| mixamo__biped_light | 0 | yes | Ctrl_Hips | 0.0 |
| mixamo__body_male_stylized | 0 | yes | Ctrl_Thumb1_Left | 0.0 |
| rigcreator__biped_light | 0 | yes | shoulders | 0.0 |
| rigify__biped_light | 0 | yes | torso | 0.0 |
| rigify__quad_dog | 0 | yes | torso | 0.0 |

**Result:** all 13 files open with exit code 0. Evaluated vertex positions are bit-identical to Bforartists for every array compared: rest, as loaded and the pose, including the realistic-head eyes parented to bones. Counts of bones, constraints, drivers and invalid drivers are equal. Warnings printed: "File written by newer Blender binary (504.14), expect loss of data!" on every file, and for the Rig Creator rig the same 21 "Invalid driver" warnings as in Bforartists.

**Reruns by the review (7 files, 118 position arrays):** `rigcreator__biped_light` (invalid drivers), `cloudrig__head_stylized` (invalid drivers), `rigify__biped_light`, `arp__biped_light`, `arp__quad_dog`, `mixamo__biped_light`, `cloudrig__body_male_stylized`. States: as loaded, rest position, stored pose cleared, 4 to 7 single controls, and 3 combined poses built from IK targets: P1 = IK foot moved 8 % of character size forward and up; P2 = IK hand moved plus root and torso rotated 0.3 rad; P3 = IK foot, IK hand, root, torso and head (head file: eye target moved, neck, head and jaw rotated). 118 of 118 arrays are bit-identical (compared with `numpy.array_equal`). Counts, invalid-driver counts and every pose measurement are equal.

- The zero is real, not a fault of the comparison. The two runs report different binaries and build hashes. Every pose moved the mesh in both programs by the same amount, 1.4 mm (eye target) to 541 mm (Rig Creator root). A deliberately mismatched pair (pose P3 against as loaded) differs by 309 mm.
- Exactly zero is plausible: Bforartists runs Blender's own evaluation code, unchanged by the fork, on the same machine and CPU, and evaluation is deterministic.
- Limit: in the Rig Creator file the IK poses move nothing in either program (section 1.7), so for that file only the root and head parts of the poses test anything. No add-on was registered in either program.

Limits: only 13 of 95 files were opened in Blender. The full 5.4.11 master file was not opened. No GUI, no Rendered view.

## 5. Licences

Not legal advice. This section reports what the texts say, with the file they are in, and flags what a person must confirm. Paid add-ons were read from their packages only; nothing from them is copied into this record beyond short quotes of licence text. The review compared the unpacked copies the first pass read with the original packages: identical (20 and 13 files equal, 0 different).

### 5.1 Mesh sources

| Source | Where in the master | What is known | What is not known |
|---|---|---|---|
| In-house base meshes: LEG Single / Pair / Digitigrade, BIPED Light / Tail / Heavy (with Hair, Shirt, Shoes, Trousers), QUAD Dog / Horse, WING Dragon / Bird | `BASEMESH` collection, copies in every rig row | `RIG_NOTES.txt`, line 3: "Licence: in-house, to confirm (no third-party geometry used)." The text blocks that build them (`basemesh_topo.py`, `basemesh_parts.py`, `basemesh_build.py`) are scripts without a licence header. The meshes are generated by loft code, not copied from a model. | No licence has been chosen or written. Nobody has confirmed that no third-party geometry was used: it is a statement in the notes, not a check. The clothes are cut from the body's own loops. Not checked: whether any outside reference (images, proportions) was used. |
| Blender Studio human base meshes: Body Male / Female - Realistic, Body Male / Female - Stylized, Head - Stylized, Head (Animation) - Realistic, Hand - Realistic, Foot - Realistic (with their eye objects) | collections of those names, hand and foot loose in the scene collection | Blender's asset repository (local copy): `LICENSE` is "Creative Commons Legal Code / CC0 1.0 Universal" (lines 1 to 3). `README.md` lines 10 to 12: "Author: the author(s) names / Copyright: keep the field empty / License: 'CC0 - Public Domain' ...". `work_to_ready.py` line 29: `ASSET_META_EXPECTED_LICENSE = "CC0 - Public Domain"`. All 14 published `human_base_meshes__*.blend` files: every asset-marked data-block has licence "CC0 - Public Domain" and an empty copyright field. **All 22 Studio mesh objects in the master (bodies, heads, eyes, iris and sclera, hand, foot) are vertex-identical (0.0 mm, raw data) to objects in the published assets** (`body-realistic-female`, `body-realistic-male`, `body-stylized`, `stylized`, `head-realistic-animation`, `realistic`). | The realistic pieces are described as "Realistic scan data model with multiresolution details": CC0 covers copyright; the CC0 text itself says the affirmer "disclaims responsibility for clearing rights of other persons", so any model-release or likeness question for scanned people is not answered by the licence. The Bforartists repository has `assets\LICENSE` (CC0 1.0) but no copy of the human base meshes. |

### 5.2 Rigs (the generated armatures, bones, constraints, drivers, widgets, text blocks)

| Engine | Licence of the tool | What it says about generated rigs |
|---|---|---|
| Rigify | Bundled in the Bforartists repository: `scripts\addons_core\rigify\__init__.py` line 3 and `rig_ui_template.py` line 3: "SPDX-License-Identifier: GPL-2.0-or-later". | Nothing about output. Every Rigify file embeds the generated UI script (93 to 97 KB, GPL code) as text blocks, so redistributing the file redistributes that script under its licence. Widget shapes are made by Rigify code. |
| CloudRig 2.2.34 | Extension manifest (installed copy), lines 14 to 16: `license = ["SPDX:GPL-3.0-or-later"]`, copyright "2019-2026 ... Blender Studio"; `LICENSE` lines 1 to 2: GNU GPL version 3; `cloudrig.py` starts "SPDX-License-Identifier: GPL-3.0-or-later". | Nothing about output. Each file embeds `cloudrig.py` (GPL-3.0-or-later). Widget shapes and metarigs come from the add-on folder (GPL). |
| Auto-Rig Pro 3.72.37 (paid) | In the package: `LICENSE.txt` line 2: "source code components ... GNU General Public License, version 3"; line 3: "Assets files such as icon image components, and rig components in .blend format, are released under the terms of the Royalty Free license and CC0."; line 6: "NOTE: in any case, a rig generated with Auto-Rig Pro by the end-user ... is the sole property of the end-user who has full rights on it." `blender_manifest.toml` lines 17 to 19: `license = ["SPDX:GPL-2.0-or-later", "Royalty Free", "CC0"]`. `src\LICENSE.txt` lines 1 to 6: GPL "version 2 ... or (at your option) any later version". | The generated rig is stated to belong to the user. Per folder: `armature_presets\LICENSE.txt` line 1: "Asset files in .blend format containing rig components in this folder are released under the CC0 License." `limb_presets\LICENSE.txt` line 3, `icons\LICENSE.txt` line 3: "Files cannot be freely redistributed and sold." `misc_presets\LICENSE.txt` line 1: "... The asset files cannot be freely redistributed and sold." **Shapes, by geometry** (vertex positions to 0.1 mm, hashed): every custom shape the 18 rigs use (12 to 69 per rig) is identical to a shape in at least one CC0 `armature_presets` file (the same shapes also exist in the royalty-free `limb_presets\modules.blend`). **Unused `cs_*` objects:** 86 to 120 per file and 772 in BIPED Heavy, of which 665 match no Auto-Rig Pro file at all. (Counting all `cs_*` meshes, used or not: 131 to 154 per file plus one empty, and 799 meshes in BIPED Heavy.) They should be removed before any of these files is shipped. A person should still confirm with the seller. |
| Rig Creator 1.5.3 (paid) | The package has no licence file. `blender_manifest.toml` lines 27 to 29: `license = ["SPDX:GPL-2.0-or-later"]`. `__init__.py` lines 1 to 4: GNU GPL "either version 3 of the License, or (at your option) any later version". The two disagree on the version. The manifest is largely unedited template text (lines 3 to 4 "Example of manifest file ... Change the values", line 8 tagline "This is another extension", line 18 tags "Animation", "Sequencer"), so its licence line is weak evidence. | No text about generated rigs, about the "Reference Human" template armature the rig structure comes from, or about its asset file `assets\Rig_Creator.blend`. No purchase terms in the package. A person must read the seller's terms. |
| Mixamo add-on 1.2.3 | Installed extension manifest: `license = ["SPDX:GPL-3.0-or-later"]`, copyright "2024 Adobe, ..." and "2021 Adobe". Older copies carry the "GPL LICENSE BLOCK" header; `README.md` says "Based on: ... mixamo-in-blender". | Nothing about output. The skeletons here are built locally with Mixamo's bone names (`mixamorig:`), not downloaded from the web service (per the notes), so the web service terms should not apply. The bone naming scheme is a vendor convention; flag only. |

### 5.3 `RIG-sintel_actions.*` and `Materiales_RIG_CREATOR.*`

- **Two actions `RIG-sintel_actions.001` and `.002`** (frames 0 to 20, 243 users each) are in the two CloudRig head rigs only: `.001` in `cloudrig__head_stylized`, `.002` in `cloudrig__head_animation_realistic`. They are key-for-key identical to the action `RIG-sintel_actions` in the CloudRig add-on's `metarigs\MetaRigs.blend` (same 2,037 F-curves, same keys). They drive the face bones (`ACT-Eyelid_*`, `ACT-Eyebrow_*`, `ACT-MouthCorner`, the `lips_smile`, `lips_wide`, ... sliders). The head rigs' 9 custom shapes come from the add-on's `Widgets.blend` (one also in `MetaRigs.blend`). **Licence that follows them:** CloudRig's, GPL-3.0-or-later. Not stated anywhere read: whether the "Sintel" name or the pose data carries a separate licence from the Blender Studio film character. A question for a person, not a licence blocker found in the texts.
- **Seven asset-marked objects `Materiales_RIG_CREATOR.001, .005, .012, .013, .017, .021, .025`** are empties (custom-shape helpers) with Blender's built-in display types (sphere, cube, circle, arrow): no mesh data. There is one in each of the 7 Rig Creator human rigs (`.001` BIPED Light, `.005` BIPED Tail, `.012` BIPED Heavy, `.013` Body Male - Realistic, `.017` Body Female - Realistic, `.021` Body Female - Stylized, `.025` Body Male - Stylized). The master has 94 empties with the prefix `Materiales_RIG_CREATOR` (28 numbered, 66 named SPHERE, CUBE, ARROWS, CIRCLE, PLAIN_AXES, SINGLE_ARROW), all in the "RC ... shapes" collections. The add-on's own `assets\Rig_Creator.blend` contains objects with those names, so they were copied in by the add-on when the rigs were made (the review confirmed the source). **Licence that follows them:** the add-on's: manifest GPL-2.0-or-later, source header version 3 or later, no separate text for the asset file. Flag together with the Rig Creator question.

### 5.4 Could the files go into a public GPL repository? (from the texts only)

| Subject | Answer | Why |
|---|---|---|
| Rigify | Could | Generated by GPL-2.0-or-later code; embedded UI script is GPL-2.0-or-later; shapes made by code. |
| CloudRig | Could | Add-on, embedded `cloudrig.py`, widgets and the Sintel actions all ship under GPL-3.0-or-later. The files would then be GPL-3.0-or-later. The "Sintel" name is a question for a person. |
| Mixamo add-on | Could | GPL-3.0-or-later add-on; skeletons built locally, not from the web service. The `mixamorig:` naming is a vendor convention (flag only). |
| Auto-Rig Pro | Could, after stripping the unused `cs_*` objects | The licence states the generated rig is the user's property "in any case"; every shape the rigs use is identical to a CC0 shape. The 665 unmatched and the other unused `cs_*` objects should be removed first. A person should still confirm with the seller. |
| Rig Creator | Cannot be decided from the texts | Two GPL versions disagree, the manifest is template text, and nothing is said about generated rigs or the template armature. The human rigs also do not work without the add-on (section 1.7). |
| Blender Studio meshes | Could | CC0, proven by metadata and by identical geometry. |
| In-house meshes | Cannot be decided | No licence written yet. |

### 5.5 What a person must confirm

1. Choose and write down the licence of the in-house base meshes (the notes say "to confirm"); confirm the "no third-party geometry" statement.
2. Auto-Rig Pro: confirm with the seller that generated rigs, after stripping the unused `cs_*` objects, may be redistributed. Rig Creator: read the seller's terms for redistribution of generated rigs, of the template armature and of the shipped shapes, and whether any template content carries terms of its own.
3. Whether CC0 for scan-derived realistic meshes (bodies, head animation, hand, foot) is enough for the project's needs (likeness rights are outside CC0).
4. The "Sintel" actions and the Mixamo bone naming (vendor conventions).
5. The generated text blocks (Rigify, CloudRig) are GPL; if the repository wants a single licence for test files, say so in the file list.

## 6. Gap against the task, and size

The task asks for six characters, rigged and unrigged, a short text with face count, bone count and licence, opening in Bforartists and Blender, redistributable licences, small enough for Git LFS.

| Asked | In the master? | Evidence |
|---|---|---|
| Cube | **No** | No object named or shaped as a character cube. `cs_cube*` objects exist, but they are Auto-Rig Pro custom-shape widgets, not characters; the Rig Creator `Materiales_RIG_CREATOR_CUBE*` are empties. |
| Sphere / ball | **No** | Same: `cs_semi_sphere*` widgets and `Materiales_RIG_CREATOR_SPHERE*` empties only. |
| Light biped | Yes | BIPED Light, 664 faces, 666 vertices. 5 rigs (Rigify 222 bones / 35 deform, Auto-Rig Pro 338 / 72, CloudRig 242 / 29, Rig Creator 962 / 188, Mixamo 98 / 25). Unrigged file `mesh__biped_light`. No face. |
| Heavy biped | Yes | BIPED Heavy, 6,288 faces in 5 objects (body 4,464, hair 120, shirt 584, shoes 480, trousers 640). 5 rigs (410 / 73, 338 / 72, 452 / 67, 962 / 188, 168 / 65). Unrigged file `mesh__biped_heavy`. The four Blender Studio bodies are heavier alternatives (10,590 and 12,500 faces). The record reads "heavy biped" as the dense mesh BIPED Heavy (the notes call it "the density test"). If the task meant a heavy-set body, that is a different subject; to confirm. |
| Quadruped | Yes | QUAD Dog (588 faces) and QUAD Horse (688 faces), 4 rigs each (Rigify, Auto-Rig Pro, CloudRig, Rig Creator generators), no Mixamo (humans only). Unrigged files exist. |
| Machine with hinges and a piston | **No** | No object, collection or rig for a mechanical subject. Name search for piston, hinge, machine, robot, mech: nothing (first pass; the full master file was not opened again). No rig in the master is a mechanism rig. |

Other task points:

- **Rigged and unrigged for each:** true for the 16 mesh sets. Hand - Realistic and Foot - Realistic are rigged (4 engines each) but their unrigged objects stay in the master only (loose in the scene collection) and are not in a split mesh file. `BASEMESH v1` (12 objects, first Skin-modifier versions) is also only in the master.
- **Text file with face count, bone count, licence:** `RIG_NOTES.txt` has bone counts for every rig, face counts for the 9 base meshes and the heavy set, and the licence line "in-house, to confirm". It has no face counts for the Blender Studio pieces and no licence per source. It also cannot ship as is, because its second line holds a personal name and a remark on how the work was produced. Tables 1.1 to 1.6 fill the numbers; section 5 fills what is known about licences.
- **Opens in Bforartists and Blender:** yes (sections 2 and 4), with the 5.4.13 / 5.4.14 version warning. Opening in a Blender older than 5.4 was not tried.
- **Licences that allow redistribution:** not settled (5.4). Studio meshes: yes per CC0. In-house: unwritten. Rigs: Rigify, CloudRig, Mixamo add-on GPL; Auto-Rig Pro after stripping and confirmation; Rig Creator undecided.
- **Small enough for Git LFS:** the full file, no. A subset, yes (below).

**Still missing for "done":**

1. Cube, sphere and machine, each unrigged and rigged. The machine needs a hinge-and-piston rig, which none of the five generators makes; it has to be built by hand.
2. The text file. This record is a research record, not that file. `RIG_NOTES.txt` lacks per-file licences and Studio face counts and cannot ship as is (see above). A new short file with one line per shipped file (faces, bones, licence, source) is needed.
3. A written licence for the in-house meshes.
4. A decision on Auto-Rig Pro and Rig Creator.
5. Clean-up of foreign widgets (720 in `rigify__biped_light`) and of stale Rigify UI text copies. Strip the unused `cs_*` objects of the Auto-Rig Pro files.

**Beyond the ask:** 18 subjects instead of 6; 5 rig engines (the ask names none); four full human bodies, two heads (with face rigs on the Rigify row), hand, foot, three leg pieces, tail biped, winged subjects (dragon, bird), a GROUND collection (floor shader and labels), 30 text labels, a camera, 47 text blocks with the build scripts, `BASEMESH v1`, one HDR world image (`sunrise-4k.exr`, 4096 x 2048, packed, with an absolute local file path stored), 2 CloudRig actions, 94 Rig Creator shape empties.

### Size

| Set | Files | MB |
|---|---:|---:|
| Full master file | 1 | 207.88 |
| All split files | 95 | 197.56 |
| Split rigs, by engine | 79 | Rigify 34.31, Auto-Rig Pro 34.81, CloudRig 39.35, Rig Creator 32.44, Mixamo 27.94 (total 168.85) |
| Realistic bodies (10 rigs + 2 mesh files) | 12 | 155.76 |
| Everything except realistic bodies | 83 | 41.80 |
| **Corrected core subset** (below) | 11 | **3.65** |
| Auto-Rig Pro for the same subjects (optional, after stripping) | 3 | 1.60 |

**Cost in the repository.** `.blend` files are LFS-tracked in the Bforartists repository (checked with `git check-attr`). The full file would add 207.88 MB of LFS storage with the first commit and another 207.88 MB for every later re-save (an LFS object is stored whole; there is no delta). Every clone or LFS fetch of that branch pulls the current version. The core subset is 3.65 MB, and a re-save costs that much. The host quota for LFS storage and bandwidth was not checked.

**Corrected core subset.** It covers the three characters that exist. Rigify and CloudRig for light biped, heavy biped and dog; Mixamo for the two bipeds (humans only); and the three unrigged mesh files. Sizes in MB are rounded per file; the total is computed from bytes (3,654,631 bytes).

| File | MB |
|---|---:|
| `mesh__biped_light.blend` | 0.07 |
| `mesh__biped_heavy.blend` | 0.23 |
| `mesh__quad_dog.blend` | 0.07 |
| `rigify__biped_light.blend` | 0.37 |
| `rigify__biped_heavy.blend` | 0.55 |
| `rigify__quad_dog.blend` | 0.23 |
| `cloudrig__biped_light.blend` | 0.32 |
| `cloudrig__biped_heavy.blend` | 0.72 |
| `cloudrig__quad_dog.blend` | 0.58 |
| `mixamo__biped_light.blend` | 0.13 |
| `mixamo__biped_heavy.blend` | 0.40 |
| **Total, 11 files** | **3.65** |

The biped rig files alone (Rigify, CloudRig, Mixamo, light and heavy) are 2.48 MB. **Optional:** `arp__biped_light.blend`, `arp__biped_heavy.blend`, `arp__quad_dog.blend` (3 files, 1.60 MB), after stripping the unused `cs_*` objects (107 in the light biped file, 772 in the heavy one) and after confirmation with the seller. **Left out:** all Rig Creator files. The two Rig Creator biped rigs have dead IK controls and a different rest shape without the paid add-on, so they should not be in a repository test set whatever the licence answer. `rigcreator__quad_dog` (a generator rig with no drivers) works without the add-on, but its licence cannot be decided.

Before adding: strip unused widget objects (the `cs_*` objects in Auto-Rig Pro files if included, and the 720 foreign widget objects in `rigify__biped_light`), purge the stale Rigify UI text copies, and write one licence line per file. Add cube, sphere and a hinge-and-piston machine as small new meshes (a few KB each) with at least one rig; those need to be made.

If the realistic scan bodies are wanted, keep them as one unrigged mesh file plus one rig each (about 12.6 to 13.3 MB per file) or point to the CC0 online asset instead of copying them.

**Open items for a person:** confirm the in-house licence; confirm the Auto-Rig Pro and Rig Creator redistribution terms; decide on cube, sphere and machine (not built yet); confirm the Rig Creator rest offsets with the add-on registered (the hand evaluation of its drivers reproduces the notes); confirm what "heavy biped" meant.

## 7. How it was checked

**First pass.** Each of the 95 split files was opened headless in Bforartists with a probe script (inventory, load, evaluation, binding, pose test, rest comparison, drivers, text blocks, custom properties). 13 files were also opened in plain Blender and compared. Licence texts were read from the add-on packages, the installed add-on folders and the asset repository. The raw per-file results are kept as json.

**Independent review.** A second, independent check reran everything with its own scripts: a full recount of the inventory, the rest comparison, a recount of the drivers in all data-blocks, a hand evaluation of the Rig Creator drivers, a cause search for the rest offsets, a new pose test with a better rule, a cross-program rerun on 7 files with 118 arrays, a geometry comparison of the Studio meshes and Auto-Rig Pro shapes against published CC0 files, and a re-read of every licence text. It reproduced the inventory (0 mismatches), the rest comparison (the same 9 files above 0.1 mm, same worst values to 4 decimals), the driver counts, the Blender comparison, the sizes and the Rig Creator and CloudRig provenance.

**Statements of the first pass that the review overturned:**

1. The 7 Rig Creator rest offsets are "real disagreements" with the notes. They are not: with the drivers evaluated from the stored values they match (section 1.7). The first pass measured a rig with dead drivers.
2. Rig Creator `ik_arm_L.003` "does not move the mesh in the saved IK settings ... not rig failures". In all 7 Rig Creator humans the IK hand and IK foot move nothing without the add-on. That is a failure for anyone without it.
3. The Rig Creator control values are "in the add-on property group stored on the armature data". They are on the rig object, as raw ID properties readable without the add-on.
4. Auto-Rig Pro shapes: "which folder a given shape came from cannot be told". Every used shape is geometry-identical to a CC0 shape.
5. "Saved pose is not identity in 11 files, 10 bones each in 5 Rig Creator files". It is 10 files with 1 or 2 bones each.
6. "Rigify + CloudRig + Mixamo for the biped subjects would be 3.65 MB". 3.65 MB is 11 files including the three mesh files and the Rigify and CloudRig dogs; the biped rig files alone are 2.48 MB.
7. Cause of the rest offsets: "constraints or drivers acting in the saved pose", cause not found. It is bendy-bone handles off rest; drivers and the stored pose play no part.
8. Rig Creator LEG Pair: "none of its 3 candidates moves it". The rig works; the first pass's rule could not find its controls. The 7 controls without custom shape were missed.
9. The CloudRig head invalid drivers were counted on the rig only; the metarig adds 30 per file.
10. The proposed 17-file subset included the two Rig Creator biped rigs and the Auto-Rig Pro files with unused shapes; and the Studio mesh link rested on counts only (now proven by positions).

**What the review did not overturn** is carried as stated. Several first-pass counts of `cs_*` objects differ from the review's, because the counting rule was not stated; the review's figures are used.

## 8. Not checked

- Rig Creator and Auto-Rig Pro were not run. The Rig Creator result rests on a hand evaluation of its drivers; update callbacks of the add-on were not run.
- The seller terms of Auto-Rig Pro and Rig Creator (outside the package), and whether any Rig Creator template content (the "Reference Human" armature) carries terms of its own.
- Why the Rig Creator realistic female body gives 6.772 mm here and 6.707 mm in the notes.
- Whether the split files carry `RIG_NOTES.txt` as a text block (the probe lists none; not re-checked).
- The first pass's own pose rule was not rerun: its "55 of 79" and "23 of 24" figures are first-pass figures. The 2.2 hand and foot cross-engine figures, the object 3x3 and copy-offset checks, the 94 `Materiales_RIG_CREATOR` empties in the full master, the Rigify text-block sizes and the custom-property name lists are also first-pass figures, not rerun.
- The name search for cube, sphere, piston, hinge, machine, robot and mech in the full master file (the full file was not opened again).
- Drivers inside material node trees.
- Whether the widget objects of the CloudRig light, heavy and tail files exist (no bone uses one).
- Weight quality, deformation quality at larger poses, IK/FK switching and constraint stretching were not judged; the pose tests move one control (or, for the review, a few) per file.
- Opening in a Blender older than 5.4, a Blender newer than 5.4.0 Alpha 5.4.13, a GUI session or a Rendered view.
- The host's LFS quota and bandwidth.
- Whether any outside reference (images, proportions) was used for the in-house meshes, and whether CC0 is enough for the project's needs with scan-derived meshes.

## 9. Files

`CHARACTERS.md` (this file), `characters.json` (all table data: per-rig inventory, sanity, scripts, Blender comparison, Rig Creator rest offsets, licence table, subsets) and `CHANGES.md` (each change against the first record and the review finding it comes from).
