# Bench tables

Methods: native_auto, repaired_centre, volume_default, volume_centre, volume_centre_sharp2. ❌ = the case failed, no quality number is shown. ⚠ = solved with a problem, see the first table.

**How to read.** ✅ measures say what is broken; none of them notices weights without any blend, and the leak measures even like stiff weights. A method is better only if it loses on no ✅ measure, on neither *points to repaint* nor *all or nothing borders*, and looks right in the side by side pictures.

### Cases

| case | points | pieces | bones | how it was made |
|---|---|---|---|---|
| biped_light | 666 | 1 | 35 | the rig file's mesh, untouched (base level, no subdivision) |
| biped_heavy | 4466 | 1 | 73 | the rig file's mesh, untouched (base level, no subdivision) |
| body_male_realistic | 10582 | 1 | 73 | the rig file's mesh, untouched (base level, no subdivision) |
| body_female_stylized | 12502 | 1 | 73 | the rig file's mesh, untouched (base level, no subdivision) |
| hand_realistic | 831 | 1 | 21 | the rig file's mesh, untouched (base level, no subdivision) |
| foot_realistic | 1497 | 1 | 12 | the rig file's mesh, untouched (base level, no subdivision) |
| quad_dog | 590 | 1 | 46 | the rig file's mesh, untouched (base level, no subdivision) |
| wing_bird | 738 | 1 | 36 | the rig file's mesh, untouched (base level, no subdivision) |
| head_stylized | 4118 | 1 | 91 | the rig file's mesh, untouched (base level, no subdivision) |
| biped_light_tiny | 666 | 1 | 35 | mesh and bones times 0.01 |
| biped_light_huge | 666 | 1 | 35 | mesh and bones times 100 |
| body_male_tiny | 10582 | 1 | 73 | mesh and bones times 0.01 |
| body_male_huge | 10582 | 1 | 73 | mesh and bones times 100 |
| body_male_eyes | 11674 | 3 | 73 | body plus its own two eyeballs as separate objects |
| body_male_face | 10582 | 1 | 160 | body with the face bones kept (all 160 deform bones) |
| biped_light_loose | 830 | 1 | 35 | 2 eyeballs, 6 teeth, 4 buttons added as closed loose pieces in the same mesh, partly inside |
| biped_light_floating | 682 | 1 | 35 | 2 closed cubes 8 mm behind the skin of the back, in the same mesh: the skin hides every bone from them |
| biped_light_holes | 649 | 1 | 35 | 4 face patches deleted (chest, upper arm, thigh, back) |
| body_male_neckcut | 7256 | 1 | 73 | every face above the neck base deleted (no head) |
| biped_heavy_dressed | 6388 | 5 | 73 | body plus the file's hair, shirt, shoes and trousers: open shells, separate objects |
| body_male_shell_sep | 11885 | 2 | 73 | torso copied, pushed 12 mm out along normals, as a second object |
| body_male_shell_joined | 11885 | 1 | 73 | the same shell joined into the body mesh |
| biped_light_legs_together | 666 | 1 | 35 | legs slid towards each other (mesh and bones) until the inner sides nearly touch |
| biped_light_arm_on_torso | 666 | 1 | 35 | arms swung down (mesh and bones) until they nearly touch the sides |
| biped_heavy_dense200k | 218738 | 1 | 73 | body edges cut 6 times (flat, shape unchanged) |
| biped_heavy_dense500k | 540146 | 1 | 73 | body edges cut 10 times (flat, shape unchanged) |
| biped_light_far8 | 666 | 1 | 35 | mesh and bones moved 8 m along each axis |
| biped_light_far100 | 666 | 1 | 35 | mesh and bones moved 100 m along each axis |
| body_male_far8 | 10582 | 1 | 73 | mesh and bones moved 8 m along each axis |
| body_male_far100 | 10582 | 1 | 73 | mesh and bones moved 100 m along each axis |
| hand_far8 | 831 | 1 | 21 | mesh and bones moved 8 m along each axis |
| hand_far100 | 831 | 1 | 21 | mesh and bones moved 100 m along each axis |
| hand_nudged | 831 | 1 | 21 | mesh and bones moved 3.1, 1.7 and 2.3 mm |
| biped_light_nudged | 666 | 1 | 35 | mesh and bones moved 3.1, 1.7 and 2.3 mm |
| hand_turned | 831 | 1 | 21 | mesh and bones turned 20 degrees about a slanted axis |
| hand_closed | 831 | 1 | 21 | index, ring and little finger swung sideways (mesh and bones) until they touch |
| female_legs_touch | 12502 | 1 | 73 | legs slid into each other (mesh and bones), inner sides pressed flat against each other |
| heavy_arm_touch | 4466 | 1 | 73 | arms swung into the sides (mesh and bones), arm points pressed flat onto the body |
| head_off0p5 | 4118 | 1 | 91 | mesh and bones moved 0.5 m along each axis |
| head_off2 | 4118 | 1 | 91 | mesh and bones moved 2 m along each axis |
| head_off5 | 4118 | 1 | 91 | mesh and bones moved 5 m along each axis |
| hand_off0p5 | 831 | 1 | 21 | mesh and bones moved 0.5 m along each axis |
| hand_off2 | 831 | 1 | 21 | mesh and bones moved 2 m along each axis |
| hand_off5 | 831 | 1 | 21 | mesh and bones moved 5 m along each axis |
| female_turn7_up | 12502 | 1 | 73 | mesh and bones turned 7 degrees about a vertical axis |
| female_turn7_tilt | 12502 | 1 | 73 | mesh and bones turned 7 degrees about a tilted axis |
| female_turn30_up | 12502 | 1 | 73 | mesh and bones turned 30 degrees about a vertical axis |
| female_turn30_tilt | 12502 | 1 | 73 | mesh and bones turned 30 degrees about a tilted axis |
| male_objscale | 10582 | 1 | 73 | object scale 0.01 not applied on mesh and armature (data 100 times larger) |
| heavy_flipped | 4466 | 1 | 73 | face normals of the left arm and of the head point inwards |
| dog_groups_other | 590 | 1 | 46 | two vertex groups that belong to no bone already on the mesh (must survive) |
| female_groups_stale | 12502 | 1 | 73 | old, wrong weights already in the deform bones' groups (beyond what the contract promises) |

## Read this first

### What worked — ✅ USE

❌ = crashed, did not finish, 10 % or more of the points without weight, 10 % or more only tied to the nearest bone, or posed differently by the real modifier.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | ✅ | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| biped_heavy | ✅ | ✅ | ✅ | ⚠ fallback used: 2509 points from the nearest heated cube | ⚠ fallback used: 2509 points from the nearest heated cube |
| body_male_realistic | ✅ | ✅ | ✅ | ⚠ fallback used: 5731 points from the nearest heated cube | ⚠ fallback used: 5731 points from the nearest heated cube |
| body_female_stylized | ✅ | ✅ | ✅ | ⚠ fallback used: 6477 points from the nearest heated cube | ⚠ fallback used: 6477 points from the nearest heated cube |
| hand_realistic | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| foot_realistic | ✅ | ✅ | ✅ | ⚠ fallback used: 868 points from the nearest heated cube | ⚠ fallback used: 868 points from the nearest heated cube |
| quad_dog | ✅ | ✅ | ✅ | ⚠ fallback used: 355 points from the nearest heated cube | ⚠ fallback used: 355 points from the nearest heated cube |
| wing_bird | ✅ | ✅ | ✅ | ⚠ fallback used: 481 points from the nearest heated cube | ⚠ fallback used: 481 points from the nearest heated cube |
| head_stylized | ✅ | ✅ | ✅ | ⚠ fallback used: 2113 points from the nearest heated cube | ⚠ fallback used: 2113 points from the nearest heated cube |
| biped_light_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| biped_light_huge | ✅ | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| body_male_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ fallback used: 5731 points from the nearest heated cube | ⚠ fallback used: 5731 points from the nearest heated cube |
| body_male_huge | ✅ | ✅ | ✅ | ⚠ fallback used: 5731 points from the nearest heated cube | ⚠ fallback used: 5731 points from the nearest heated cube |
| body_male_eyes | ✅ | ✅ | ✅ | ⚠ fallback used: 6106 points from the nearest heated cube | ⚠ fallback used: 6106 points from the nearest heated cube |
| body_male_face | ✅ | ✅ | ✅ | ⚠ fallback used: 5716 points from the nearest heated cube | ⚠ fallback used: 5716 points from the nearest heated cube |
| biped_light_loose | ✅ | ✅ | ⚠ fallback used: 8 points from the nearest heated cube | ⚠ fallback used: 477 points from the nearest heated cube | ⚠ fallback used: 477 points from the nearest heated cube |
| biped_light_floating | ⚠ 16 points have no weight | ✅ | ⚠ fallback used: 8 points from the nearest heated cube | ⚠ fallback used: 423 points from the nearest heated cube | ⚠ fallback used: 423 points from the nearest heated cube |
| biped_light_holes | ✅ | ✅ | ✅ | ⚠ fallback used: 410 points from the nearest heated cube | ⚠ fallback used: 410 points from the nearest heated cube |
| body_male_neckcut | ✅ | ✅ | ✅ | ⚠ fallback used: 4101 points from the nearest heated cube | ⚠ fallback used: 4101 points from the nearest heated cube |
| biped_heavy_dressed | ✅ | ✅ | ✅ | ⚠ fallback used: 2643 points from the nearest heated cube | ⚠ fallback used: 2643 points from the nearest heated cube |
| body_male_shell_sep | ✅ | ✅ | ✅ | ⚠ fallback used: 6139 points from the nearest heated cube | ⚠ fallback used: 6139 points from the nearest heated cube |
| body_male_shell_joined | ✅ | ✅ | ✅ | ⚠ fallback used: 6139 points from the nearest heated cube | ⚠ fallback used: 6139 points from the nearest heated cube |
| biped_light_legs_together | ✅ | ✅ | ✅ | ⚠ fallback used: 395 points from the nearest heated cube | ⚠ fallback used: 395 points from the nearest heated cube |
| biped_light_arm_on_torso | ✅ | ✅ | ✅ | ⚠ fallback used: 427 points from the nearest heated cube | ⚠ fallback used: 427 points from the nearest heated cube |
| biped_heavy_dense200k | ✅ | ✅ | ✅ | ⚠ fallback used: 117446 points from the nearest heated cube | ⚠ fallback used: 117446 points from the nearest heated cube |
| biped_heavy_dense500k | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ fallback used: 290011 points from the nearest heated cube | ⚠ fallback used: 290011 points from the nearest heated cube |
| biped_light_far8 | ✅ | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| biped_light_far100 | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| body_male_far8 | ✅ | ✅ | ✅ | ⚠ fallback used: 5730 points from the nearest heated cube | ⚠ fallback used: 5730 points from the nearest heated cube |
| body_male_far100 | ✅ | ✅ | ✅ | ⚠ fallback used: 5731 points from the nearest heated cube | ⚠ fallback used: 5731 points from the nearest heated cube |
| hand_far8 | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| hand_far100 | ✅ | ✅ | ✅ | ⚠ fallback used: 481 points from the nearest heated cube | ⚠ fallback used: 481 points from the nearest heated cube |
| hand_nudged | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| biped_light_nudged | ✅ | ✅ | ✅ | ⚠ fallback used: 413 points from the nearest heated cube | ⚠ fallback used: 413 points from the nearest heated cube |
| hand_turned | ✅ | ✅ | ✅ | ⚠ fallback used: 485 points from the nearest heated cube | ⚠ fallback used: 485 points from the nearest heated cube |
| hand_closed | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| female_legs_touch | ✅ | ✅ | ✅ | ⚠ fallback used: 6651 points from the nearest heated cube | ⚠ fallback used: 6651 points from the nearest heated cube |
| heavy_arm_touch | ✅ | ✅ | ✅ | ⚠ fallback used: 2425 points from the nearest heated cube | ⚠ fallback used: 2425 points from the nearest heated cube |
| head_off0p5 | ✅ | ✅ | ✅ | ⚠ fallback used: 2113 points from the nearest heated cube | ⚠ fallback used: 2113 points from the nearest heated cube |
| head_off2 | ✅ | ✅ | ✅ | ⚠ fallback used: 2113 points from the nearest heated cube | ⚠ fallback used: 2113 points from the nearest heated cube |
| head_off5 | ✅ | ✅ | ✅ | ⚠ fallback used: 2113 points from the nearest heated cube | ⚠ fallback used: 2113 points from the nearest heated cube |
| hand_off0p5 | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| hand_off2 | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| hand_off5 | ✅ | ✅ | ✅ | ⚠ fallback used: 480 points from the nearest heated cube | ⚠ fallback used: 480 points from the nearest heated cube |
| female_turn7_up | ✅ | ✅ | ✅ | ⚠ fallback used: 6501 points from the nearest heated cube | ⚠ fallback used: 6501 points from the nearest heated cube |
| female_turn7_tilt | ✅ | ✅ | ✅ | ⚠ fallback used: 6681 points from the nearest heated cube | ⚠ fallback used: 6681 points from the nearest heated cube |
| female_turn30_up | ✅ | ✅ | ✅ | ⚠ fallback used: 6436 points from the nearest heated cube | ⚠ fallback used: 6436 points from the nearest heated cube |
| female_turn30_tilt | ✅ | ✅ | ✅ | ⚠ fallback used: 6606 points from the nearest heated cube | ⚠ fallback used: 6606 points from the nearest heated cube |
| male_objscale | ✅ | ✅ | ✅ | ⚠ fallback used: 5731 points from the nearest heated cube | ⚠ fallback used: 5731 points from the nearest heated cube |
| heavy_flipped | ✅ | ✅ | ✅ | ⚠ fallback used: 2511 points from the nearest heated cube | ⚠ fallback used: 2511 points from the nearest heated cube |
| dog_groups_other | ✅ | ✅ | ✅ | ⚠ fallback used: 355 points from the nearest heated cube | ⚠ fallback used: 355 points from the nearest heated cube |
| female_groups_stale | ✅ | ✅ | ✅ | ⚠ fallback used: 6477 points from the nearest heated cube | ⚠ fallback used: 6477 points from the nearest heated cube |

### Cases not solved (❌) / solved with a problem (⚠), per situation — ✅ USE

| situation | cases | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| untouched characters | 9 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 9 ⚠ | 0 ❌ / 9 ⚠ |
| tiny or huge | 4 | 2 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 4 ⚠ | 0 ❌ / 4 ⚠ |
| pieces, clothes, holes | 9 | 0 ❌ / 1 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 9 ⚠ | 0 ❌ / 9 ⚠ |
| parts touching | 5 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 5 ⚠ | 0 ❌ / 5 ⚠ |
| dense | 2 | 1 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 2 ⚠ |
| 8 to 100 m away | 6 | 1 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 6 ⚠ | 0 ❌ / 6 ⚠ |
| a few mm to 5 m away | 8 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 8 ⚠ | 0 ❌ / 8 ⚠ |
| turned | 5 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 5 ⚠ | 0 ❌ / 5 ⚠ |
| files as artists have them | 4 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 4 ⚠ | 0 ❌ / 4 ⚠ |
| all | 52 | 4 ❌ / 1 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 52 ⚠ | 0 ❌ / 52 ⚠ |

### Points filled and fallbacks, as the method reports them — ✅ USE

filled / of which nearest bone. Only cases where a method reports either.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| biped_heavy | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2509 points from the nearest heated cube) | 0 / 0 (2509 points from the nearest heated cube) |
| body_male_realistic | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5731 points from the nearest heated cube) | 0 / 0 (5731 points from the nearest heated cube) |
| body_female_stylized | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6477 points from the nearest heated cube) | 0 / 0 (6477 points from the nearest heated cube) |
| hand_realistic | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| foot_realistic | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (868 points from the nearest heated cube) | 0 / 0 (868 points from the nearest heated cube) |
| quad_dog | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (355 points from the nearest heated cube) | 0 / 0 (355 points from the nearest heated cube) |
| wing_bird | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (481 points from the nearest heated cube) | 0 / 0 (481 points from the nearest heated cube) |
| head_stylized | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2113 points from the nearest heated cube) | 0 / 0 (2113 points from the nearest heated cube) |
| biped_light_tiny | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| biped_light_huge | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| body_male_tiny | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5731 points from the nearest heated cube) | 0 / 0 (5731 points from the nearest heated cube) |
| body_male_huge | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5731 points from the nearest heated cube) | 0 / 0 (5731 points from the nearest heated cube) |
| body_male_eyes | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6106 points from the nearest heated cube) | 0 / 0 (6106 points from the nearest heated cube) |
| body_male_face | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5716 points from the nearest heated cube) | 0 / 0 (5716 points from the nearest heated cube) |
| biped_light_loose | 0 / 0 | 0 / 0 | 0 / 0 (8 points from the nearest heated cube) | 0 / 0 (477 points from the nearest heated cube) | 0 / 0 (477 points from the nearest heated cube) |
| biped_light_floating | 0 / 0 | 0 / 0 | 0 / 0 (8 points from the nearest heated cube) | 0 / 0 (423 points from the nearest heated cube) | 0 / 0 (423 points from the nearest heated cube) |
| biped_light_holes | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (410 points from the nearest heated cube) | 0 / 0 (410 points from the nearest heated cube) |
| body_male_neckcut | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (4101 points from the nearest heated cube) | 0 / 0 (4101 points from the nearest heated cube) |
| biped_heavy_dressed | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2643 points from the nearest heated cube) | 0 / 0 (2643 points from the nearest heated cube) |
| body_male_shell_sep | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6139 points from the nearest heated cube) | 0 / 0 (6139 points from the nearest heated cube) |
| body_male_shell_joined | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6139 points from the nearest heated cube) | 0 / 0 (6139 points from the nearest heated cube) |
| biped_light_legs_together | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (395 points from the nearest heated cube) | 0 / 0 (395 points from the nearest heated cube) |
| biped_light_arm_on_torso | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (427 points from the nearest heated cube) | 0 / 0 (427 points from the nearest heated cube) |
| biped_heavy_dense200k | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (117446 points from the nearest heated cube) | 0 / 0 (117446 points from the nearest heated cube) |
| biped_heavy_dense500k | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (290011 points from the nearest heated cube) | 0 / 0 (290011 points from the nearest heated cube) |
| biped_light_far8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| biped_light_far100 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| body_male_far8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5730 points from the nearest heated cube) | 0 / 0 (5730 points from the nearest heated cube) |
| body_male_far100 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5731 points from the nearest heated cube) | 0 / 0 (5731 points from the nearest heated cube) |
| hand_far8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| hand_far100 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (481 points from the nearest heated cube) | 0 / 0 (481 points from the nearest heated cube) |
| hand_nudged | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| biped_light_nudged | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (413 points from the nearest heated cube) | 0 / 0 (413 points from the nearest heated cube) |
| hand_turned | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (485 points from the nearest heated cube) | 0 / 0 (485 points from the nearest heated cube) |
| hand_closed | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| female_legs_touch | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6651 points from the nearest heated cube) | 0 / 0 (6651 points from the nearest heated cube) |
| heavy_arm_touch | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2425 points from the nearest heated cube) | 0 / 0 (2425 points from the nearest heated cube) |
| head_off0p5 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2113 points from the nearest heated cube) | 0 / 0 (2113 points from the nearest heated cube) |
| head_off2 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2113 points from the nearest heated cube) | 0 / 0 (2113 points from the nearest heated cube) |
| head_off5 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2113 points from the nearest heated cube) | 0 / 0 (2113 points from the nearest heated cube) |
| hand_off0p5 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| hand_off2 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| hand_off5 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (480 points from the nearest heated cube) | 0 / 0 (480 points from the nearest heated cube) |
| female_turn7_up | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6501 points from the nearest heated cube) | 0 / 0 (6501 points from the nearest heated cube) |
| female_turn7_tilt | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6681 points from the nearest heated cube) | 0 / 0 (6681 points from the nearest heated cube) |
| female_turn30_up | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6436 points from the nearest heated cube) | 0 / 0 (6436 points from the nearest heated cube) |
| female_turn30_tilt | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6606 points from the nearest heated cube) | 0 / 0 (6606 points from the nearest heated cube) |
| male_objscale | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5731 points from the nearest heated cube) | 0 / 0 (5731 points from the nearest heated cube) |
| heavy_flipped | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2511 points from the nearest heated cube) | 0 / 0 (2511 points from the nearest heated cube) |
| dog_groups_other | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (355 points from the nearest heated cube) | 0 / 0 (355 points from the nearest heated cube) |
| female_groups_stale | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (6477 points from the nearest heated cube) | 0 / 0 (6477 points from the nearest heated cube) |

### The same character moved, sized, turned or stored differently — ✅ USE

Share of points (%) whose weights differ by more than 0.1 from the same method on the character as it stands, and the largest difference. 0 / 0.00 is what an artist expects. `female_groups_stale` shows whether old weights leak through.

| case | compared with | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| biped_light_tiny | biped_light | ❌ | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_huge | biped_light | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| body_male_tiny | body_male_realistic | ❌ | 0.0 / 0.05 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| body_male_huge | body_male_realistic | 0.0 / 0.05 | 0.0 / 0.05 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_far8 | biped_light | 40.8 / 1.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_far100 | biped_light | ❌ | 0.0 / 0.00 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 |
| body_male_far8 | body_male_realistic | 40.6 / 1.00 | 0.0 / 0.03 | 0.0 / 0.16 | 0.0 / 0.02 | 0.0 / 0.02 |
| body_male_far100 | body_male_realistic | 95.8 / 1.00 | 0.0 / 0.20 | 0.1 / 0.19 | 0.0 / 0.15 | 0.0 / 0.11 |
| hand_far8 | hand_realistic | 86.8 / 1.00 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_far100 | hand_realistic | 91.7 / 1.00 | 0.0 / 0.01 | 0.0 / 0.09 | 0.0 / 0.05 | 0.0 / 0.10 |
| hand_nudged | hand_realistic | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_nudged | biped_light | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_turned | hand_realistic | 0.0 / 0.01 | 0.0 / 0.01 | 8.5 / 0.29 | 20.5 / 0.67 | 22.3 / 0.84 |
| head_off0p5 | head_stylized | 15.2 / 1.00 | 15.2 / 1.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| head_off2 | head_stylized | 62.9 / 1.00 | 1.7 / 0.80 | 0.0 / 0.00 | 0.0 / 0.17 | 0.0 / 0.16 |
| head_off5 | head_stylized | 86.4 / 1.00 | 2.3 / 0.80 | 0.0 / 0.00 | 0.0 / 0.17 | 0.0 / 0.25 |
| hand_off0p5 | hand_realistic | 0.0 / 0.01 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_off2 | hand_realistic | 34.9 / 0.88 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_off5 | hand_realistic | 86.6 / 1.00 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| female_turn7_up | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 3.7 / 0.34 | 6.9 / 0.61 | 8.0 / 0.81 |
| female_turn7_tilt | body_female_stylized | 0.0 / 0.23 | 0.0 / 0.23 | 5.7 / 0.53 | 8.1 / 1.00 | 9.2 / 1.00 |
| female_turn30_up | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 3.9 / 0.32 | 6.9 / 1.00 | 8.0 / 1.00 |
| female_turn30_tilt | body_female_stylized | 0.2 / 0.27 | 0.2 / 0.27 | 5.7 / 0.36 | 10.0 / 0.69 | 10.8 / 0.82 |
| male_objscale | body_male_realistic | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| heavy_flipped | biped_heavy | 12.0 / 0.97 | 12.0 / 0.97 | 0.0 / 0.20 | 0.0 / 0.01 | 0.0 / 0.01 |
| dog_groups_other | quad_dog | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| female_groups_stale | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 95.0 / 0.50 | 95.2 / 0.50 | 96.7 / 0.50 |

## Medians per family

### Dead joints, median per character — ✅ USE

| character | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy | 5 of 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 10 of 11 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_female_stylized | 7 of 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_realistic | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| foot_realistic | 1 of 1 | 1.0 | 1.0 | 3.0 | 2.0 | 2.0 |
| quad_dog | 2 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| wing_bird | 1 of 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_stylized | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

### Dead joints, median per situation — ✅ USE

| situation | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| tiny or huge | 2 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| pieces, clothes, holes | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| parts touching | 5 of 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| dense | 1 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| 8 to 100 m away | 5 of 6 | 5.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| a few mm to 5 m away | 8 of 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| turned | 5 of 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| files as artists have them | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

### Weight from an unrelated part, mean (%), median per character — ✅ USE

| character | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.10 | 0.10 | 0.21 | 0.20 | 0.11 |
| biped_heavy | 5 of 6 | 0.50 | 0.50 | 3.86 | 0.76 | 0.51 |
| body_male_realistic | 10 of 11 | 0.24 | 0.24 | 0.42 | 0.27 | 0.24 |
| body_female_stylized | 7 of 7 | 0.31 | 0.31 | 1.42 | 0.50 | 0.35 |
| hand_realistic | 9 of 9 | 0.70 | 0.63 | 1.18 | 0.59 | 0.48 |
| foot_realistic | 1 of 1 | 1.48 | 1.48 | 6.42 | 1.57 | 0.67 |
| quad_dog | 2 of 2 | 0.03 | 0.03 | 0.00 | 0.00 | 0.00 |
| wing_bird | 1 of 1 | 0.62 | 0.62 | 1.07 | 0.95 | 0.81 |
| head_stylized | 4 of 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

### Weight from an unrelated part, mean (%), median per situation — ✅ USE

| situation | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.31 | 0.31 | 1.07 | 0.43 | 0.30 |
| tiny or huge | 2 of 4 | 0.17 | 0.17 | 0.32 | 0.23 | 0.18 |
| pieces, clothes, holes | 9 of 9 | 0.21 | 0.21 | 0.37 | 0.24 | 0.22 |
| parts touching | 5 of 5 | 0.31 | 0.31 | 5.42 | 0.45 | 0.33 |
| dense | 1 of 2 | 0.57 | 0.57 | 3.84 | 0.77 | 0.54 |
| 8 to 100 m away | 5 of 6 | 13.03 | 0.24 | 0.42 | 0.27 | 0.24 |
| a few mm to 5 m away | 8 of 8 | 0.37 | 0.37 | 0.69 | 0.39 | 0.30 |
| turned | 5 of 5 | 0.31 | 0.31 | 1.40 | 0.52 | 0.41 |
| files as artists have them | 4 of 4 | 0.27 | 0.27 | 2.14 | 0.52 | 0.37 |

### Points to repaint (%), median per character — ⚠ WITH CARE

| character | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.8 | 0.8 | 3.3 | 3.3 | 0.2 |
| biped_heavy | 5 of 6 | 2.0 | 2.0 | 19.8 | 6.4 | 1.9 |
| body_male_realistic | 10 of 11 | 3.4 | 3.4 | 13.5 | 12.4 | 4.1 |
| body_female_stylized | 7 of 7 | 2.2 | 2.2 | 11.3 | 7.0 | 2.1 |
| hand_realistic | 9 of 9 | 1.9 | 1.3 | 9.3 | 2.6 | 4.5 |
| foot_realistic | 1 of 1 | 4.2 | 4.2 | 38.7 | 11.3 | 1.5 |
| quad_dog | 2 of 2 | 14.1 | 14.1 | 8.5 | 1.7 | 10.8 |
| wing_bird | 0 of 1 | - | - | - | - | - |
| head_stylized | 4 of 4 | 0.1 | 1.5 | 0.3 | 1.0 | 3.0 |

### Points to repaint (%), median per situation — ⚠ WITH CARE

| situation | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| untouched characters | 8 of 9 | 2.1 | 2.1 | 10.2 | 4.4 | 2.5 |
| tiny or huge | 2 of 4 | 2.1 | 2.1 | 8.4 | 7.8 | 2.1 |
| pieces, clothes, holes | 9 of 9 | 3.0 | 3.0 | 11.8 | 11.0 | 3.7 |
| parts touching | 5 of 5 | 1.8 | 1.8 | 24.2 | 6.9 | 2.0 |
| dense | 1 of 2 | 2.0 | 2.0 | 19.8 | 6.4 | 1.9 |
| 8 to 100 m away | 5 of 6 | 35.6 | 1.3 | 9.3 | 3.3 | 4.1 |
| a few mm to 5 m away | 8 of 8 | 1.0 | 1.3 | 6.3 | 2.6 | 3.7 |
| turned | 5 of 5 | 2.2 | 2.2 | 11.2 | 6.9 | 2.1 |
| files as artists have them | 4 of 4 | 3.3 | 3.3 | 16.4 | 8.9 | 7.5 |

### All or nothing borders (%), median per character — ⚠ WITH CARE

| character | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy | 5 of 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.4 |
| body_male_realistic | 10 of 11 | 0.0 | 0.0 | 0.0 | 0.6 | 1.5 |
| body_female_stylized | 7 of 7 | 0.1 | 0.1 | 0.0 | 0.1 | 0.3 |
| hand_realistic | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 4.9 |
| foot_realistic | 1 of 1 | 0.0 | 0.0 | 0.0 | 0.6 | 0.6 |
| quad_dog | 2 of 2 | 14.3 | 14.3 | 0.0 | 0.0 | 10.3 |
| wing_bird | 1 of 1 | 14.7 | 14.7 | 2.8 | 9.7 | 15.1 |
| head_stylized | 4 of 4 | 0.1 | 2.2 | 0.4 | 1.4 | 4.7 |

### All or nothing borders (%), median per situation — ⚠ WITH CARE

| situation | cases compared | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.1 | 0.1 | 0.0 | 0.1 | 1.5 |
| tiny or huge | 2 of 4 | 0.5 | 0.5 | 0.0 | 0.3 | 0.8 |
| pieces, clothes, holes | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.1 | 1.5 |
| parts touching | 5 of 5 | 0.1 | 0.1 | 0.0 | 0.1 | 0.4 |
| dense | 1 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.2 |
| 8 to 100 m away | 5 of 6 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 |
| a few mm to 5 m away | 8 of 8 | 0.0 | 0.1 | 0.0 | 0.0 | 4.8 |
| turned | 5 of 5 | 0.1 | 0.1 | 0.0 | 0.3 | 0.9 |
| files as artists have them | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 |

## Per case: may be used

### Points without weights (%) — ✅ USE

Points whose deform weights add up to less than 0.0001.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_female_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| quad_dog | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| wing_bird | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_tiny | 100.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_huge | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_tiny | 100.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_face | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_loose | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 2.3 ⚠ | 0.0 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_legs_together | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_arm_on_torso | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy_dense500k | 100.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_far100 | 100.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_far100 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_nudged | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_nudged | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_turned | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_closed | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_legs_touch | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn7_up | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn7_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn30_up | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn30_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| dog_groups_other | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_groups_stale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |

### Dead joints — ✅ USE

Limb joints where under half of the segment follows when that joint alone turns.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| foot_realistic | 1 | 1 | 3 | 2 ⚠ | 2 ⚠ |
| quad_dog | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| wing_bird | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_tiny | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_huge | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_tiny | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_huge | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_eyes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_face | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 0 | 0 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 0 ⚠ | 0 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_arm_on_torso | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense200k | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense500k | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far8 | 3 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far100 | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far8 | 23 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 25 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 5 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far100 | 4 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_nudged | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_nudged | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_turned | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_closed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_legs_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off0p5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off2 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off0p5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off2 | 1 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off5 | 5 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_up | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| male_objscale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_flipped | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 0 | 0 | 42 | 42 ⚠ | 37 ⚠ |

### Weight from an unrelated part, mean (%) — ✅ USE

Next finger, other leg: a real leak.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.10 | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| biped_heavy | 0.50 | 0.50 | 3.86 | 0.76 ⚠ | 0.51 ⚠ |
| body_male_realistic | 0.24 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| body_female_stylized | 0.31 | 0.31 | 1.29 | 0.43 ⚠ | 0.30 ⚠ |
| hand_realistic | 0.63 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| foot_realistic | 1.48 | 1.48 | 6.42 | 1.57 ⚠ | 0.67 ⚠ |
| quad_dog | 0.03 | 0.03 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 0.62 | 0.62 | 1.07 | 0.95 ⚠ | 0.81 ⚠ |
| head_stylized | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_tiny | ❌ | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| biped_light_huge | 0.10 | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| body_male_tiny | ❌ | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| body_male_huge | 0.24 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| body_male_eyes | 0.22 | 0.22 | 0.38 | 0.25 ⚠ | 0.22 ⚠ |
| body_male_face | 0.24 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| biped_light_loose | 0.08 | 0.08 | 0.17 ⚠ | 0.13 ⚠ | 0.08 ⚠ |
| biped_light_floating | 0.10 ⚠ | 0.10 | 0.21 ⚠ | 0.20 ⚠ | 0.11 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 0.16 | 0.15 ⚠ | 0.09 ⚠ |
| body_male_neckcut | 0.35 | 0.35 | 0.62 | 0.40 ⚠ | 0.35 ⚠ |
| biped_heavy_dressed | 0.41 | 0.41 | 4.08 | 0.66 ⚠ | 0.47 ⚠ |
| body_male_shell_sep | 0.21 | 0.21 | 0.37 | 0.24 ⚠ | 0.22 ⚠ |
| body_male_shell_joined | 0.21 | 0.21 | 0.37 | 0.24 ⚠ | 0.22 ⚠ |
| biped_light_legs_together | 0.11 | 0.11 | 1.07 | 0.42 ⚠ | 0.33 ⚠ |
| biped_light_arm_on_torso | 0.10 | 0.10 | 0.44 | 0.34 ⚠ | 0.26 ⚠ |
| biped_heavy_dense200k | 0.57 | 0.57 | 3.84 | 0.77 ⚠ | 0.54 ⚠ |
| biped_heavy_dense500k | ❌ | 0.57 | 3.84 | 0.77 ⚠ | 0.54 ⚠ |
| biped_light_far8 | 0.10 | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| biped_light_far100 | ❌ | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| body_male_far8 | 3.40 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| body_male_far100 | 13.03 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| hand_far8 | 15.50 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| hand_far100 | 30.73 | 0.63 | 1.17 | 0.59 ⚠ | 0.49 ⚠ |
| hand_nudged | 0.63 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| biped_light_nudged | 0.10 | 0.10 | 0.21 | 0.20 ⚠ | 0.11 ⚠ |
| hand_turned | 0.63 | 0.63 | 1.23 | 0.71 ⚠ | 0.58 ⚠ |
| hand_closed | 0.70 | 0.70 | 8.23 | 3.35 ⚠ | 2.20 ⚠ |
| female_legs_touch | 0.31 | 0.31 | 6.05 | 0.45 ⚠ | 0.32 ⚠ |
| heavy_arm_touch | 0.49 | 0.49 | 5.42 | 1.25 ⚠ | 0.86 ⚠ |
| head_off0p5 | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off2 | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off5 | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_off0p5 | 0.63 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| hand_off2 | 0.77 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| hand_off5 | 9.22 | 0.63 | 1.18 | 0.59 ⚠ | 0.48 ⚠ |
| female_turn7_up | 0.31 | 0.31 | 1.42 | 0.54 ⚠ | 0.42 ⚠ |
| female_turn7_tilt | 0.31 | 0.31 | 1.52 | 0.52 ⚠ | 0.41 ⚠ |
| female_turn30_up | 0.31 | 0.31 | 1.40 | 0.42 ⚠ | 0.32 ⚠ |
| female_turn30_tilt | 0.31 | 0.31 | 1.40 | 0.50 ⚠ | 0.35 ⚠ |
| male_objscale | 0.24 | 0.24 | 0.42 | 0.27 ⚠ | 0.24 ⚠ |
| heavy_flipped | 0.50 | 0.50 | 3.86 | 0.76 ⚠ | 0.51 ⚠ |
| dog_groups_other | 0.03 | 0.03 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.31 | 0.31 | 39.02 | 38.62 ⚠ | 38.57 ⚠ |

### Neighbouring fingers or toes, mean (%) — ✅ USE

Mean over the points of those parts.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | - | - | - | - ⚠ | - ⚠ |
| biped_heavy | 0.89 | 0.89 | 7.94 | 1.20 ⚠ | 0.74 ⚠ |
| body_male_realistic | 1.40 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| body_female_stylized | 1.63 | 1.63 | 10.86 | 2.54 ⚠ | 1.75 ⚠ |
| hand_realistic | 1.12 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| foot_realistic | 3.98 | 3.98 | 17.21 | 4.20 ⚠ | 1.80 ⚠ |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | - | - | - ⚠ | - ⚠ |
| biped_light_huge | - | - | - | - ⚠ | - ⚠ |
| body_male_tiny | ❌ | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| body_male_huge | 1.40 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| body_male_eyes | 1.40 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| body_male_face | 1.40 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| biped_light_loose | - | - | - ⚠ | - ⚠ | - ⚠ |
| biped_light_floating | - ⚠ | - | - ⚠ | - ⚠ | - ⚠ |
| biped_light_holes | - | - | - | - ⚠ | - ⚠ |
| body_male_neckcut | 1.40 | 1.40 | 2.74 | 1.29 ⚠ | 1.02 ⚠ |
| biped_heavy_dressed | 0.89 | 0.89 | 11.84 | 1.27 ⚠ | 0.87 ⚠ |
| body_male_shell_sep | 1.40 | 1.40 | 2.67 | 1.32 ⚠ | 1.19 ⚠ |
| body_male_shell_joined | 1.40 | 1.40 | 2.67 | 1.32 ⚠ | 1.19 ⚠ |
| biped_light_legs_together | - | - | - | - ⚠ | - ⚠ |
| biped_light_arm_on_torso | - | - | - | - ⚠ | - ⚠ |
| biped_heavy_dense200k | 0.95 | 0.95 | 7.87 | 1.22 ⚠ | 0.80 ⚠ |
| biped_heavy_dense500k | ❌ | 0.95 | 7.87 | 1.22 ⚠ | 0.80 ⚠ |
| biped_light_far8 | - | - | - | - ⚠ | - ⚠ |
| biped_light_far100 | ❌ | - | - | - ⚠ | - ⚠ |
| body_male_far8 | 10.12 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| body_male_far100 | 19.56 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| hand_far8 | 23.64 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| hand_far100 | 37.63 | 1.12 | 2.09 | 1.05 ⚠ | 0.86 ⚠ |
| hand_nudged | 1.12 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| biped_light_nudged | - | - | - | - ⚠ | - ⚠ |
| hand_turned | 1.12 | 1.12 | 2.19 | 1.26 ⚠ | 1.04 ⚠ |
| hand_closed | 1.24 | 1.24 | 14.67 | 5.98 ⚠ | 3.93 ⚠ |
| female_legs_touch | 1.68 | 1.68 | 11.80 | 2.69 ⚠ | 1.99 ⚠ |
| heavy_arm_touch | 0.89 | 0.89 | 7.49 | 0.93 ⚠ | 0.59 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 1.12 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| hand_off2 | 1.38 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| hand_off5 | 15.67 | 1.12 | 2.10 | 1.05 ⚠ | 0.86 ⚠ |
| female_turn7_up | 1.63 | 1.63 | 11.87 | 3.42 ⚠ | 2.60 ⚠ |
| female_turn7_tilt | 1.63 | 1.63 | 12.67 | 2.99 ⚠ | 2.32 ⚠ |
| female_turn30_up | 1.63 | 1.63 | 11.76 | 2.26 ⚠ | 1.85 ⚠ |
| female_turn30_tilt | 1.63 | 1.63 | 11.76 | 2.91 ⚠ | 1.89 ⚠ |
| male_objscale | 1.40 | 1.40 | 2.65 | 1.25 ⚠ | 1.06 ⚠ |
| heavy_flipped | 0.89 | 0.89 | 7.94 | 1.20 ⚠ | 0.74 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 1.63 | 1.63 | 23.43 | 19.58 ⚠ | 19.28 ⚠ |

### The other leg, mean (%) — ✅ USE

Mean over the points of the legs.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.26 | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| biped_heavy | 0.29 | 0.29 | 0.60 | 0.57 ⚠ | 0.38 ⚠ |
| body_male_realistic | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_female_stylized | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_realistic | - | - | - | - ⚠ | - ⚠ |
| foot_realistic | - | - | - | - ⚠ | - ⚠ |
| quad_dog | 0.05 | 0.05 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 0.11 | 0.11 | 0.09 | 0.08 ⚠ | 0.08 ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| biped_light_huge | 0.26 | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| body_male_tiny | ❌ | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_huge | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_eyes | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_face | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_loose | 0.26 | 0.26 | 0.53 ⚠ | 0.41 ⚠ | 0.24 ⚠ |
| biped_light_floating | 0.26 ⚠ | 0.26 | 0.53 ⚠ | 0.51 ⚠ | 0.30 ⚠ |
| biped_light_holes | 0.30 | 0.30 | 0.41 | 0.38 ⚠ | 0.23 ⚠ |
| body_male_neckcut | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_heavy_dressed | 0.33 | 0.33 | 0.70 | 0.62 ⚠ | 0.44 ⚠ |
| body_male_shell_sep | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_shell_joined | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_legs_together | 0.29 | 0.29 | 2.71 | 1.07 ⚠ | 0.85 ⚠ |
| biped_light_arm_on_torso | 0.26 | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| biped_heavy_dense200k | 0.35 | 0.35 | 0.61 | 0.57 ⚠ | 0.40 ⚠ |
| biped_heavy_dense500k | ❌ | 0.35 | 0.62 | 0.57 ⚠ | 0.39 ⚠ |
| biped_light_far8 | 0.27 | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| biped_light_far100 | ❌ | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| body_male_far8 | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_far100 | 0.23 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_far8 | - | - | - | - ⚠ | - ⚠ |
| hand_far100 | - | - | - | - ⚠ | - ⚠ |
| hand_nudged | - | - | - | - ⚠ | - ⚠ |
| biped_light_nudged | 0.26 | 0.26 | 0.53 | 0.50 ⚠ | 0.29 ⚠ |
| hand_turned | - | - | - | - ⚠ | - ⚠ |
| hand_closed | - | - | - | - ⚠ | - ⚠ |
| female_legs_touch | 0.00 | 0.00 | 14.56 | 0.00 ⚠ | 0.00 ⚠ |
| heavy_arm_touch | 0.29 | 0.29 | 0.52 | 0.52 ⚠ | 0.36 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | - | - | - | - ⚠ | - ⚠ |
| hand_off2 | - | - | - | - ⚠ | - ⚠ |
| hand_off5 | - | - | - | - ⚠ | - ⚠ |
| female_turn7_up | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_turn7_tilt | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_turn30_up | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_turn30_tilt | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| male_objscale | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| heavy_flipped | 0.29 | 0.29 | 0.60 | 0.57 ⚠ | 0.38 ⚠ |
| dog_groups_other | 0.05 | 0.05 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.00 | 0.00 | 4.29 | 4.29 ⚠ | 4.29 ⚠ |

## Per case: use with care

† = not valid on this case (flat wing: joint zones too small).

### Points to repaint (%) — ⚠ WITH CARE

No weight, over 10 % from an unrelated part or a wrong segment of the same limb, or on an all or nothing border. A lower bound: it knows nothing of beauty. Fixed limits, chosen, not tuned.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.8 | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_heavy | 2.0 | 2.0 | 19.4 | 5.5 ⚠ | 1.9 ⚠ |
| body_male_realistic | 3.4 | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| body_female_stylized | 2.2 | 2.2 | 11.1 | 7.2 ⚠ | 2.1 ⚠ |
| hand_realistic | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| foot_realistic | 4.2 | 4.2 | 38.7 | 11.3 ⚠ | 1.5 ⚠ |
| quad_dog | 14.1 | 14.1 | 8.5 | 1.7 ⚠ | 10.8 ⚠ |
| wing_bird | 32.7 † | 32.7 † | 27.6 † | 32.0 † ⚠ | 27.5 † ⚠ |
| head_stylized | 1.4 | 1.4 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| biped_light_tiny | ❌ | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_light_huge | 0.8 | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| body_male_tiny | ❌ | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| body_male_huge | 3.4 | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| body_male_eyes | 3.1 | 3.1 | 12.2 | 11.2 ⚠ | 3.7 ⚠ |
| body_male_face | 3.8 | 3.8 | 13.5 | 14.5 ⚠ | 7.5 ⚠ |
| biped_light_loose | 0.6 | 0.6 | 2.7 ⚠ | 2.7 ⚠ | 0.1 ⚠ |
| biped_light_floating | 3.1 ⚠ | 0.7 | 3.2 ⚠ | 3.2 ⚠ | 0.1 ⚠ |
| biped_light_holes | 1.1 | 1.1 | 3.2 | 3.2 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 4.9 | 4.9 | 20.0 | 16.6 ⚠ | 5.9 ⚠ |
| biped_heavy_dressed | 1.7 | 1.7 | 21.4 | 8.6 ⚠ | 1.9 ⚠ |
| body_male_shell_sep | 3.0 | 3.0 | 11.8 | 11.0 ⚠ | 4.0 ⚠ |
| body_male_shell_joined | 3.0 | 3.0 | 11.8 | 11.0 ⚠ | 4.0 ⚠ |
| biped_light_legs_together | 0.8 | 0.8 | 5.7 | 3.6 ⚠ | 0.5 ⚠ |
| biped_light_arm_on_torso | 1.4 | 1.4 | 4.2 | 3.6 ⚠ | 1.1 ⚠ |
| biped_heavy_dense200k | 2.0 | 2.0 | 19.8 | 6.4 ⚠ | 1.9 ⚠ |
| biped_heavy_dense500k | ❌ | 2.0 | 19.6 | 6.3 ⚠ | 1.9 ⚠ |
| biped_light_far8 | 7.4 | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_light_far100 | ❌ | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| body_male_far8 | 21.9 | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| body_male_far100 | 35.6 | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| hand_far8 | 39.4 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| hand_far100 | 56.1 | 1.3 | 9.3 | 2.5 ⚠ | 4.5 ⚠ |
| hand_nudged | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| biped_light_nudged | 0.8 | 0.8 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| hand_turned | 1.3 | 1.3 | 8.1 | 2.8 ⚠ | 4.1 ⚠ |
| hand_closed | 1.9 | 1.9 | 27.3 | 8.2 ⚠ | 8.5 ⚠ |
| female_legs_touch | 2.1 | 2.1 | 25.1 | 7.0 ⚠ | 2.0 ⚠ |
| heavy_arm_touch | 1.8 | 1.8 | 24.2 | 6.9 ⚠ | 3.0 ⚠ |
| head_off0p5 | 0.1 | 0.1 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| head_off2 | 0.0 | 1.6 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| head_off5 | 0.0 | 1.6 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| hand_off0p5 | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| hand_off2 | 18.7 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| hand_off5 | 33.6 | 1.3 | 9.3 | 2.6 ⚠ | 4.5 ⚠ |
| female_turn7_up | 2.2 | 2.2 | 11.3 | 7.3 ⚠ | 2.2 ⚠ |
| female_turn7_tilt | 2.2 | 2.2 | 11.5 | 7.0 ⚠ | 2.1 ⚠ |
| female_turn30_up | 2.2 | 2.2 | 11.2 | 6.9 ⚠ | 2.0 ⚠ |
| female_turn30_tilt | 2.2 | 2.2 | 10.6 | 6.5 ⚠ | 1.8 ⚠ |
| male_objscale | 3.4 | 3.4 | 13.5 | 12.4 ⚠ | 4.1 ⚠ |
| heavy_flipped | 3.2 | 3.2 | 19.4 | 5.5 ⚠ | 1.9 ⚠ |
| dog_groups_other | 14.1 | 14.1 | 8.5 | 1.7 ⚠ | 10.8 ⚠ |
| female_groups_stale | 2.2 | 2.2 | 79.2 | 79.1 ⚠ | 79.0 ⚠ |

### ... of which leaks and wrong segment (%) — ⚠ WITH CARE

Without the border points.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.2 | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_heavy | 2.0 | 2.0 | 19.4 | 5.5 ⚠ | 1.7 ⚠ |
| body_male_realistic | 3.4 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| body_female_stylized | 2.2 | 2.2 | 11.1 | 7.1 ⚠ | 2.0 ⚠ |
| hand_realistic | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| foot_realistic | 4.2 | 4.2 | 38.7 | 11.2 ⚠ | 1.4 ⚠ |
| quad_dog | 0.2 | 0.2 | 8.5 | 1.7 ⚠ | 0.0 ⚠ |
| wing_bird | 22.4 † | 22.4 † | 26.0 † | 24.7 † ⚠ | 16.4 † ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_tiny | ❌ | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_light_huge | 0.2 | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| body_male_tiny | ❌ | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| body_male_huge | 3.4 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| body_male_eyes | 3.1 | 3.1 | 12.2 | 11.1 ⚠ | 3.4 ⚠ |
| body_male_face | 3.4 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| biped_light_loose | 0.1 | 0.1 | 2.7 ⚠ | 2.7 ⚠ | 0.1 ⚠ |
| biped_light_floating | 2.5 ⚠ | 0.1 | 3.2 ⚠ | 3.2 ⚠ | 0.1 ⚠ |
| biped_light_holes | 0.2 | 0.2 | 3.2 | 3.2 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 4.9 | 4.9 | 20.0 | 16.6 ⚠ | 5.4 ⚠ |
| biped_heavy_dressed | 1.7 | 1.7 | 21.4 | 8.6 ⚠ | 1.8 ⚠ |
| body_male_shell_sep | 3.0 | 3.0 | 11.8 | 10.8 ⚠ | 3.4 ⚠ |
| body_male_shell_joined | 3.0 | 3.0 | 11.8 | 10.8 ⚠ | 3.4 ⚠ |
| biped_light_legs_together | 0.2 | 0.2 | 5.7 | 3.6 ⚠ | 0.5 ⚠ |
| biped_light_arm_on_torso | 0.2 | 0.2 | 3.6 | 3.6 ⚠ | 0.5 ⚠ |
| biped_heavy_dense200k | 2.0 | 2.0 | 19.8 | 6.4 ⚠ | 1.9 ⚠ |
| biped_heavy_dense500k | ❌ | 2.0 | 19.6 | 6.3 ⚠ | 1.9 ⚠ |
| biped_light_far8 | 7.4 | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| biped_light_far100 | ❌ | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| body_male_far8 | 21.9 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| body_male_far100 | 35.6 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| hand_far8 | 39.4 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| hand_far100 | 56.1 | 1.3 | 9.3 | 2.5 ⚠ | 1.1 ⚠ |
| hand_nudged | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| biped_light_nudged | 0.2 | 0.2 | 3.3 | 3.3 ⚠ | 0.2 ⚠ |
| hand_turned | 1.3 | 1.3 | 8.1 | 2.3 ⚠ | 1.2 ⚠ |
| hand_closed | 1.9 | 1.9 | 27.3 | 7.6 ⚠ | 4.5 ⚠ |
| female_legs_touch | 2.1 | 2.1 | 25.1 | 6.9 ⚠ | 1.9 ⚠ |
| heavy_arm_touch | 1.8 | 1.8 | 24.2 | 6.9 ⚠ | 2.9 ⚠ |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_off0p5 | 1.3 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| hand_off2 | 18.7 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| hand_off5 | 33.6 | 1.3 | 9.3 | 2.6 ⚠ | 1.1 ⚠ |
| female_turn7_up | 2.2 | 2.2 | 11.3 | 7.2 ⚠ | 2.1 ⚠ |
| female_turn7_tilt | 2.2 | 2.2 | 11.5 | 6.8 ⚠ | 1.8 ⚠ |
| female_turn30_up | 2.2 | 2.2 | 11.2 | 6.8 ⚠ | 1.9 ⚠ |
| female_turn30_tilt | 2.2 | 2.2 | 10.6 | 6.5 ⚠ | 1.8 ⚠ |
| male_objscale | 3.4 | 3.4 | 13.5 | 12.2 ⚠ | 3.8 ⚠ |
| heavy_flipped | 3.2 | 3.2 | 19.4 | 5.5 ⚠ | 1.7 ⚠ |
| dog_groups_other | 0.2 | 0.2 | 8.5 | 1.7 ⚠ | 0.0 ⚠ |
| female_groups_stale | 2.2 | 2.2 | 79.2 | 79.1 ⚠ | 78.9 ⚠ |

### ... of which on an all or nothing border (%) — ⚠ WITH CARE

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.6 | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.2 ⚠ |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| body_female_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.1 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.1 ⚠ |
| quad_dog | 13.9 | 13.9 | 0.0 | 0.0 ⚠ | 10.8 ⚠ |
| wing_bird | 10.3 | 10.3 | 2.0 | 7.7 ⚠ | 11.5 ⚠ |
| head_stylized | 1.4 | 1.4 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| biped_light_tiny | ❌ | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_huge | 0.6 | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_tiny | ❌ | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.3 ⚠ |
| body_male_face | 0.4 | 0.4 | 0.0 | 2.3 ⚠ | 3.7 ⚠ |
| biped_light_loose | 0.5 | 0.5 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 0.6 ⚠ | 0.6 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 0.9 | 0.9 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.5 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.2 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 0.2 ⚠ | 0.6 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 0.2 ⚠ | 0.6 ⚠ |
| biped_light_legs_together | 0.6 | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_arm_on_torso | 1.2 | 1.2 | 0.6 | 0.0 ⚠ | 0.6 ⚠ |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_far8 | 0.0 | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_far100 | ❌ | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.3 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| hand_far100 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| hand_nudged | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| biped_light_nudged | 0.6 | 0.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_turned | 0.0 | 0.0 | 0.0 | 0.5 ⚠ | 2.9 ⚠ |
| hand_closed | 0.0 | 0.0 | 0.0 | 1.0 ⚠ | 4.9 ⚠ |
| female_legs_touch | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.1 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.2 ⚠ |
| head_off0p5 | 0.1 | 0.1 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| head_off2 | 0.0 | 1.6 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| head_off5 | 0.0 | 1.6 | 0.3 | 1.0 ⚠ | 3.0 ⚠ |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| hand_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| hand_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 3.4 ⚠ |
| female_turn7_up | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.1 ⚠ |
| female_turn7_tilt | 0.0 | 0.0 | 0.0 | 0.2 ⚠ | 0.3 ⚠ |
| female_turn30_up | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.2 ⚠ |
| female_turn30_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.2 ⚠ |
| dog_groups_other | 13.9 | 13.9 | 0.0 | 0.0 ⚠ | 10.8 ⚠ |
| female_groups_stale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.5 ⚠ |

### All or nothing borders (%) — ⚠ WITH CARE

Of the edges where the leading bone segment changes, the share across which more than 0.9 of the weight changes hands. 100 = no blend at all. Catches no blend, not a blend that is only too narrow.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 1.0 | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.4 ⚠ |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| body_female_stylized | 0.1 | 0.1 | 0.0 | 0.1 ⚠ | 0.3 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 0.6 ⚠ |
| quad_dog | 14.3 | 14.3 | 0.0 | 0.0 ⚠ | 10.3 ⚠ |
| wing_bird | 14.7 | 14.7 | 2.8 | 9.7 ⚠ | 15.1 ⚠ |
| head_stylized | 2.0 | 2.0 | 0.4 | 1.4 ⚠ | 4.7 ⚠ |
| biped_light_tiny | ❌ | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_huge | 1.0 | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_tiny | ❌ | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| body_male_face | 0.7 | 0.7 | 0.0 | 5.8 ⚠ | 9.3 ⚠ |
| biped_light_loose | 1.0 | 1.0 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 1.0 ⚠ | 1.0 | 0.0 ⚠ | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 1.6 | 1.6 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 1.5 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.1 ⚠ | 0.4 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 0.8 ⚠ | 2.5 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 0.8 ⚠ | 2.5 ⚠ |
| biped_light_legs_together | 1.0 | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_arm_on_torso | 1.9 | 1.9 | 1.0 | 0.0 ⚠ | 0.9 ⚠ |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.2 ⚠ |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.0 ⚠ | 0.1 ⚠ |
| biped_light_far8 | 0.0 | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_far100 | ❌ | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| hand_far100 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| hand_nudged | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| biped_light_nudged | 1.0 | 1.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_turned | 0.0 | 0.0 | 0.0 | 0.7 ⚠ | 4.4 ⚠ |
| hand_closed | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 8.0 ⚠ |
| female_legs_touch | 0.1 | 0.1 | 0.0 | 0.1 ⚠ | 0.3 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.2 ⚠ | 0.4 ⚠ |
| head_off0p5 | 0.2 | 0.2 | 0.4 | 1.4 ⚠ | 4.7 ⚠ |
| head_off2 | 0.0 | 2.3 | 0.4 | 1.4 ⚠ | 4.6 ⚠ |
| head_off5 | 0.0 | 2.3 | 0.4 | 1.4 ⚠ | 4.7 ⚠ |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| hand_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| hand_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 4.9 ⚠ |
| female_turn7_up | 0.1 | 0.1 | 0.0 | 0.2 ⚠ | 0.6 ⚠ |
| female_turn7_tilt | 0.1 | 0.1 | 0.0 | 1.3 ⚠ | 2.0 ⚠ |
| female_turn30_up | 0.1 | 0.1 | 0.0 | 0.3 ⚠ | 0.9 ⚠ |
| female_turn30_tilt | 0.1 | 0.1 | 0.0 | 0.0 ⚠ | 0.2 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 1.5 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.4 ⚠ |
| dog_groups_other | 14.3 | 14.3 | 0.0 | 0.0 ⚠ | 10.3 ⚠ |
| female_groups_stale | 0.1 | 0.1 | 0.0 | 0.0 ⚠ | 0.1 ⚠ |

### All or nothing borders, limit 0.7 instead of 0.9 (%) — ⚠ WITH CARE

Shows how much the limit matters.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 28.6 | 28.6 | 0.5 | 0.9 ⚠ | 14.1 ⚠ |
| biped_heavy | 6.9 | 6.9 | 0.0 | 0.4 ⚠ | 14.2 ⚠ |
| body_male_realistic | 7.5 | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| body_female_stylized | 0.1 | 0.1 | 0.0 | 0.1 ⚠ | 5.8 ⚠ |
| hand_realistic | 19.2 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.6 ⚠ | 11.9 ⚠ |
| quad_dog | 42.2 | 42.2 | 1.0 | 10.8 ⚠ | 30.9 ⚠ |
| wing_bird | 33.8 | 33.8 | 15.5 | 17.4 ⚠ | 26.8 ⚠ |
| head_stylized | 6.1 | 6.1 | 2.3 | 6.5 ⚠ | 12.4 ⚠ |
| biped_light_tiny | ❌ | 28.6 | 0.5 | 0.9 ⚠ | 14.1 ⚠ |
| biped_light_huge | 28.6 | 28.6 | 0.5 | 0.9 ⚠ | 14.1 ⚠ |
| body_male_tiny | ❌ | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| body_male_huge | 7.5 | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| body_male_eyes | 7.5 | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| body_male_face | 8.1 | 8.1 | 0.5 | 11.5 ⚠ | 21.1 ⚠ |
| biped_light_loose | 28.6 | 28.6 | 2.1 ⚠ | 2.5 ⚠ | 17.6 ⚠ |
| biped_light_floating | 28.6 ⚠ | 28.6 | 0.5 ⚠ | 0.5 ⚠ | 14.0 ⚠ |
| biped_light_holes | 23.4 | 23.4 | 2.4 | 2.7 ⚠ | 16.0 ⚠ |
| body_male_neckcut | 8.3 | 8.3 | 0.0 | 1.3 ⚠ | 10.9 ⚠ |
| biped_heavy_dressed | 5.0 | 5.0 | 0.2 | 0.7 ⚠ | 11.2 ⚠ |
| body_male_shell_sep | 6.2 | 6.2 | 0.0 | 2.5 ⚠ | 8.9 ⚠ |
| body_male_shell_joined | 6.9 | 6.9 | 0.0 | 2.5 ⚠ | 8.9 ⚠ |
| biped_light_legs_together | 28.6 | 28.6 | 0.5 | 0.9 ⚠ | 13.0 ⚠ |
| biped_light_arm_on_torso | 25.7 | 25.7 | 2.6 | 1.9 ⚠ | 13.7 ⚠ |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.2 ⚠ | 7.1 ⚠ |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.1 ⚠ | 7.0 ⚠ |
| biped_light_far8 | 12.9 | 28.6 | 0.5 | 0.9 ⚠ | 14.1 ⚠ |
| biped_light_far100 | ❌ | 28.6 | 0.5 | 0.9 ⚠ | 14.4 ⚠ |
| body_male_far8 | 0.0 | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| body_male_far100 | 0.0 | 7.5 | 0.0 | 2.0 ⚠ | 11.2 ⚠ |
| hand_far8 | 0.0 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| hand_far100 | 0.0 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| hand_nudged | 19.2 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| biped_light_nudged | 28.6 | 28.6 | 0.5 | 0.9 ⚠ | 14.1 ⚠ |
| hand_turned | 19.2 | 19.2 | 0.0 | 2.6 ⚠ | 22.5 ⚠ |
| hand_closed | 19.4 | 19.4 | 0.0 | 7.6 ⚠ | 21.3 ⚠ |
| female_legs_touch | 0.7 | 0.7 | 0.2 | 0.4 ⚠ | 6.3 ⚠ |
| heavy_arm_touch | 5.7 | 5.7 | 0.6 | 0.4 ⚠ | 14.3 ⚠ |
| head_off0p5 | 1.9 | 1.9 | 2.3 | 6.5 ⚠ | 12.4 ⚠ |
| head_off2 | 0.1 | 6.5 | 2.3 | 6.5 ⚠ | 12.4 ⚠ |
| head_off5 | 0.0 | 6.4 | 2.3 | 6.5 ⚠ | 12.5 ⚠ |
| hand_off0p5 | 19.2 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| hand_off2 | 1.5 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| hand_off5 | 0.0 | 19.2 | 0.0 | 3.1 ⚠ | 16.7 ⚠ |
| female_turn7_up | 0.1 | 0.1 | 0.0 | 0.5 ⚠ | 4.6 ⚠ |
| female_turn7_tilt | 0.1 | 0.1 | 0.0 | 2.1 ⚠ | 6.8 ⚠ |
| female_turn30_up | 0.1 | 0.1 | 0.0 | 0.8 ⚠ | 5.9 ⚠ |
| female_turn30_tilt | 0.1 | 0.1 | 0.0 | 0.3 ⚠ | 5.5 ⚠ |
| male_objscale | 7.5 | 7.5 | 0.0 | 2.1 ⚠ | 11.2 ⚠ |
| heavy_flipped | 6.1 | 6.1 | 0.0 | 0.4 ⚠ | 14.2 ⚠ |
| dog_groups_other | 42.2 | 42.2 | 1.0 | 10.8 ⚠ | 30.9 ⚠ |
| female_groups_stale | 0.1 | 0.1 | 0.1 | 0.6 ⚠ | 1.7 ⚠ |

### Places to repaint — ⚠ WITH CARE

Separate areas made of the points to repaint.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 3 | 3 | 3 | 3 ⚠ | 1 ⚠ |
| biped_heavy | 9 | 9 | 35 | 35 ⚠ | 15 ⚠ |
| body_male_realistic | 15 | 15 | 39 | 42 ⚠ | 28 ⚠ |
| body_female_stylized | 15 | 15 | 26 | 28 ⚠ | 12 ⚠ |
| hand_realistic | 3 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| foot_realistic | 2 | 2 | 5 | 8 ⚠ | 6 ⚠ |
| quad_dog | 17 | 17 | 6 | 6 ⚠ | 9 ⚠ |
| wing_bird | 15 † | 15 † | 15 † | 15 † ⚠ | 10 † ⚠ |
| head_stylized | 26 | 26 | 6 | 15 ⚠ | 31 ⚠ |
| biped_light_tiny | ❌ | 3 | 3 | 3 ⚠ | 1 ⚠ |
| biped_light_huge | 3 | 3 | 3 | 3 ⚠ | 1 ⚠ |
| body_male_tiny | ❌ | 15 | 39 | 42 ⚠ | 28 ⚠ |
| body_male_huge | 15 | 15 | 39 | 42 ⚠ | 28 ⚠ |
| body_male_eyes | 15 | 15 | 39 | 42 ⚠ | 28 ⚠ |
| body_male_face | 32 | 32 | 39 | 70 ⚠ | 70 ⚠ |
| biped_light_loose | 3 | 3 | 3 ⚠ | 3 ⚠ | 1 ⚠ |
| biped_light_floating | 5 ⚠ | 3 | 3 ⚠ | 3 ⚠ | 1 ⚠ |
| biped_light_holes | 4 | 4 | 4 | 4 ⚠ | 1 ⚠ |
| body_male_neckcut | 15 | 15 | 51 | 35 ⚠ | 29 ⚠ |
| biped_heavy_dressed | 10 | 10 | 34 | 46 ⚠ | 18 ⚠ |
| body_male_shell_sep | 15 | 15 | 42 | 48 ⚠ | 31 ⚠ |
| body_male_shell_joined | 15 | 15 | 42 | 48 ⚠ | 31 ⚠ |
| biped_light_legs_together | 3 | 3 | 3 | 3 ⚠ | 3 ⚠ |
| biped_light_arm_on_torso | 5 | 5 | 5 | 5 ⚠ | 5 ⚠ |
| biped_heavy_dense200k | 9 | 9 | 47 | 75 ⚠ | 23 ⚠ |
| biped_heavy_dense500k | ❌ | 9 | 49 | 88 ⚠ | 21 ⚠ |
| biped_light_far8 | 9 | 3 | 3 | 3 ⚠ | 1 ⚠ |
| biped_light_far100 | ❌ | 3 | 3 | 3 ⚠ | 1 ⚠ |
| body_male_far8 | 20 | 15 | 39 | 42 ⚠ | 28 ⚠ |
| body_male_far100 | 5 | 15 | 39 | 42 ⚠ | 27 ⚠ |
| hand_far8 | 2 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| hand_far100 | 3 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| hand_nudged | 3 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| biped_light_nudged | 3 | 3 | 3 | 3 ⚠ | 1 ⚠ |
| hand_turned | 3 | 3 | 13 | 7 ⚠ | 9 ⚠ |
| hand_closed | 2 | 2 | 7 | 12 ⚠ | 14 ⚠ |
| female_legs_touch | 16 | 16 | 29 | 20 ⚠ | 14 ⚠ |
| heavy_arm_touch | 9 | 9 | 19 | 31 ⚠ | 15 ⚠ |
| head_off0p5 | 3 | 3 | 6 | 15 ⚠ | 31 ⚠ |
| head_off2 | 0 | 27 | 6 | 15 ⚠ | 31 ⚠ |
| head_off5 | 0 | 27 | 6 | 15 ⚠ | 31 ⚠ |
| hand_off0p5 | 3 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| hand_off2 | 10 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| hand_off5 | 4 | 3 | 11 | 10 ⚠ | 8 ⚠ |
| female_turn7_up | 15 | 15 | 27 | 36 ⚠ | 16 ⚠ |
| female_turn7_tilt | 15 | 15 | 26 | 39 ⚠ | 18 ⚠ |
| female_turn30_up | 15 | 15 | 30 | 35 ⚠ | 16 ⚠ |
| female_turn30_tilt | 15 | 15 | 26 | 32 ⚠ | 23 ⚠ |
| male_objscale | 15 | 15 | 39 | 42 ⚠ | 28 ⚠ |
| heavy_flipped | 10 | 10 | 35 | 35 ⚠ | 15 ⚠ |
| dog_groups_other | 17 | 17 | 6 | 6 ⚠ | 9 ⚠ |
| female_groups_stale | 15 | 15 | 49 | 48 ⚠ | 48 ⚠ |

### Weakest joint — ⚠ WITH CARE

Share of the segment that follows its own joint; 1 is best.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.84 | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| biped_heavy | 0.86 | 0.86 | 0.73 | 0.76 ⚠ | 0.76 ⚠ |
| body_male_realistic | 0.73 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| body_female_stylized | 0.70 | 0.70 | 0.53 | 0.59 ⚠ | 0.63 ⚠ |
| hand_realistic | 0.81 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| foot_realistic | 0.33 | 0.33 | 0.11 | 0.00 ⚠ | 0.00 ⚠ |
| quad_dog | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| wing_bird | 0.67 | 0.67 | 0.67 | 0.67 ⚠ | 0.67 ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| biped_light_huge | 0.84 | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| body_male_tiny | ❌ | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| body_male_huge | 0.73 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| body_male_eyes | 0.73 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| body_male_face | 0.73 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| biped_light_loose | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ | 0.84 ⚠ |
| biped_light_floating | 0.84 ⚠ | 0.84 | 0.86 ⚠ | 0.84 ⚠ | 0.84 ⚠ |
| biped_light_holes | 0.84 | 0.84 | 0.88 | 0.88 ⚠ | 0.88 ⚠ |
| body_male_neckcut | 0.73 | 0.73 | 0.70 | 0.70 ⚠ | 0.72 ⚠ |
| biped_heavy_dressed | 0.86 | 0.86 | 0.78 | 0.81 ⚠ | 0.79 ⚠ |
| body_male_shell_sep | 0.73 | 0.73 | 0.71 | 0.71 ⚠ | 0.78 ⚠ |
| body_male_shell_joined | 0.73 | 0.73 | 0.71 | 0.71 ⚠ | 0.78 ⚠ |
| biped_light_legs_together | 0.84 | 0.84 | 0.83 | 0.83 ⚠ | 0.86 ⚠ |
| biped_light_arm_on_torso | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| biped_heavy_dense200k | 0.85 | 0.85 | 0.76 | 0.82 ⚠ | 0.81 ⚠ |
| biped_heavy_dense500k | ❌ | 0.85 | 0.76 | 0.82 ⚠ | 0.81 ⚠ |
| biped_light_far8 | 0.00 | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| biped_light_far100 | ❌ | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| body_male_far8 | 0.00 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| body_male_far100 | 0.00 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| hand_far8 | 0.00 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| hand_far100 | 0.00 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| hand_nudged | 0.81 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| biped_light_nudged | 0.84 | 0.84 | 0.86 | 0.86 ⚠ | 0.89 ⚠ |
| hand_turned | 0.81 | 0.81 | 0.74 | 0.75 ⚠ | 0.81 ⚠ |
| hand_closed | 0.81 | 0.81 | 0.56 | 0.63 ⚠ | 0.79 ⚠ |
| female_legs_touch | 0.69 | 0.69 | 0.61 | 0.59 ⚠ | 0.63 ⚠ |
| heavy_arm_touch | 0.86 | 0.86 | 0.79 | 0.73 ⚠ | 0.73 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 0.81 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| hand_off2 | 0.39 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| hand_off5 | 0.00 | 0.81 | 0.72 | 0.65 ⚠ | 0.81 ⚠ |
| female_turn7_up | 0.70 | 0.70 | 0.59 | 0.57 ⚠ | 0.59 ⚠ |
| female_turn7_tilt | 0.70 | 0.70 | 0.61 | 0.61 ⚠ | 0.67 ⚠ |
| female_turn30_up | 0.70 | 0.70 | 0.59 | 0.61 ⚠ | 0.65 ⚠ |
| female_turn30_tilt | 0.70 | 0.70 | 0.57 | 0.61 ⚠ | 0.67 ⚠ |
| male_objscale | 0.73 | 0.73 | 0.72 | 0.72 ⚠ | 0.78 ⚠ |
| heavy_flipped | 0.64 | 0.64 | 0.73 | 0.76 ⚠ | 0.76 ⚠ |
| dog_groups_other | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| female_groups_stale | 0.70 | 0.70 | 0.00 | 0.00 ⚠ | 0.04 ⚠ |

### Weight from the wrong segment of the same limb, mean (%) — ⚠ WITH CARE

Forearm weight on the upper arm.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.12 | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| biped_heavy | 0.01 | 0.01 | 3.37 | 1.96 ⚠ | 0.15 ⚠ |
| body_male_realistic | 1.63 | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| body_female_stylized | 0.66 | 0.66 | 4.03 | 3.52 ⚠ | 0.96 ⚠ |
| hand_realistic | 0.06 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| foot_realistic | 0.03 | 0.03 | 2.49 | 2.10 ⚠ | 0.22 ⚠ |
| quad_dog | 0.66 | 0.66 | 3.92 | 1.66 ⚠ | 0.15 ⚠ |
| wing_bird | 12.61 † | 12.61 † | 12.39 † | 11.57 † ⚠ | 8.62 † ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| biped_light_huge | 0.12 | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| body_male_tiny | ❌ | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| body_male_huge | 1.62 | 1.62 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| body_male_eyes | 1.63 | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| body_male_face | 1.63 | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| biped_light_loose | 0.12 | 0.12 | 2.86 ⚠ | 2.18 ⚠ | 0.16 ⚠ |
| biped_light_floating | 0.12 ⚠ | 0.12 | 2.71 ⚠ | 1.87 ⚠ | 0.11 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 2.73 | 1.88 ⚠ | 0.11 ⚠ |
| body_male_neckcut | 1.63 | 1.63 | 6.69 | 6.51 ⚠ | 2.92 ⚠ |
| biped_heavy_dressed | 0.03 | 0.03 | 3.84 | 2.97 ⚠ | 0.37 ⚠ |
| body_male_shell_sep | 1.63 | 1.63 | 6.57 | 6.34 ⚠ | 2.62 ⚠ |
| body_male_shell_joined | 1.63 | 1.63 | 6.57 | 6.34 ⚠ | 2.62 ⚠ |
| biped_light_legs_together | 0.12 | 0.12 | 2.58 | 1.84 ⚠ | 0.10 ⚠ |
| biped_light_arm_on_torso | 0.12 | 0.12 | 2.55 | 1.80 ⚠ | 0.10 ⚠ |
| biped_heavy_dense200k | 0.01 | 0.01 | 3.32 | 2.02 ⚠ | 0.16 ⚠ |
| biped_heavy_dense500k | ❌ | 0.01 | 3.29 | 2.00 ⚠ | 0.15 ⚠ |
| biped_light_far8 | 6.05 | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| biped_light_far100 | ❌ | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| body_male_far8 | 9.54 | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| body_male_far100 | 22.56 | 1.63 | 6.61 | 6.33 ⚠ | 2.64 ⚠ |
| hand_far8 | 13.58 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| hand_far100 | 15.29 | 0.06 | 3.37 | 1.12 ⚠ | 0.05 ⚠ |
| hand_nudged | 0.06 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| biped_light_nudged | 0.12 | 0.12 | 2.70 | 1.86 ⚠ | 0.10 ⚠ |
| hand_turned | 0.06 | 0.06 | 3.05 | 1.00 ⚠ | 0.03 ⚠ |
| hand_closed | 0.06 | 0.06 | 1.86 | 1.00 ⚠ | 0.06 ⚠ |
| female_legs_touch | 0.64 | 0.64 | 2.82 | 3.31 ⚠ | 0.89 ⚠ |
| heavy_arm_touch | 0.01 | 0.01 | 2.85 | 1.61 ⚠ | 0.12 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 0.07 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| hand_off2 | 5.96 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| hand_off5 | 12.85 | 0.06 | 3.37 | 1.11 ⚠ | 0.05 ⚠ |
| female_turn7_up | 0.66 | 0.66 | 4.00 | 3.48 ⚠ | 0.91 ⚠ |
| female_turn7_tilt | 0.66 | 0.66 | 3.85 | 3.26 ⚠ | 0.82 ⚠ |
| female_turn30_up | 0.66 | 0.66 | 3.92 | 3.42 ⚠ | 0.89 ⚠ |
| female_turn30_tilt | 0.66 | 0.66 | 3.65 | 3.01 ⚠ | 0.71 ⚠ |
| male_objscale | 1.63 | 1.63 | 6.58 | 6.33 ⚠ | 2.64 ⚠ |
| heavy_flipped | 0.66 | 0.66 | 3.37 | 1.96 ⚠ | 0.15 ⚠ |
| dog_groups_other | 0.66 | 0.66 | 3.92 | 1.66 ⚠ | 0.15 ⚠ |
| female_groups_stale | 0.66 | 0.66 | 3.51 | 3.30 ⚠ | 2.29 ⚠ |

### Worst stretched edge, 30 degree limb turns (times) — ⚠ WITH CARE

Finds hard edges; blind to dead joints.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 1.44 | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| biped_heavy | 1.43 | 1.43 | 2.46 | 1.67 ⚠ | 1.74 ⚠ |
| body_male_realistic | 1.52 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| body_female_stylized | 1.67 | 1.67 | 2.09 | 5.08 ⚠ | 6.69 ⚠ |
| hand_realistic | 1.61 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| foot_realistic | 1.37 | 1.37 | 1.44 | 1.65 ⚠ | 2.07 ⚠ |
| quad_dog | 1.45 | 1.45 | 1.26 | 1.33 ⚠ | 1.41 ⚠ |
| wing_bird | 1.46 | 1.46 | 1.37 | 1.39 ⚠ | 1.47 ⚠ |
| head_stylized | 1.24 | 1.24 | 2.41 | 3.24 ⚠ | 2.57 ⚠ |
| biped_light_tiny | ❌ | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| biped_light_huge | 1.44 | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| body_male_tiny | ❌ | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| body_male_huge | 1.52 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| body_male_eyes | 1.52 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| body_male_face | 1.52 | 1.52 | 1.71 | 1.84 ⚠ | 3.10 ⚠ |
| biped_light_loose | 1.44 | 1.44 | 1.27 ⚠ | 1.44 ⚠ | 1.52 ⚠ |
| biped_light_floating | 1.44 ⚠ | 1.44 | 1.43 ⚠ | 1.42 ⚠ | 1.49 ⚠ |
| biped_light_holes | 1.44 | 1.44 | 1.42 | 1.44 ⚠ | 1.50 ⚠ |
| body_male_neckcut | 1.52 | 1.52 | 1.71 | 1.79 ⚠ | 2.79 ⚠ |
| biped_heavy_dressed | 1.43 | 1.43 | 2.74 | 1.90 ⚠ | 1.98 ⚠ |
| body_male_shell_sep | 1.52 | 1.52 | 1.98 | 3.64 ⚠ | 3.42 ⚠ |
| body_male_shell_joined | 1.54 | 1.54 | 1.98 | 3.64 ⚠ | 3.42 ⚠ |
| biped_light_legs_together | 1.44 | 1.44 | 1.59 | 1.43 ⚠ | 1.52 ⚠ |
| biped_light_arm_on_torso | 1.44 | 1.44 | 3.06 | 2.59 ⚠ | 2.61 ⚠ |
| biped_heavy_dense200k | 1.54 | 1.54 | 9.07 | 16.86 ⚠ | 20.96 ⚠ |
| biped_heavy_dense500k | ❌ | 1.54 | 13.50 | 25.52 ⚠ | 32.56 ⚠ |
| biped_light_far8 | 1.42 | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| biped_light_far100 | ❌ | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| body_male_far8 | 1.64 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| body_male_far100 | 2.03 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| hand_far8 | 1.51 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| hand_far100 | 1.84 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| hand_nudged | 1.61 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| biped_light_nudged | 1.44 | 1.44 | 1.30 | 1.43 ⚠ | 1.49 ⚠ |
| hand_turned | 1.61 | 1.61 | 1.38 | 2.32 ⚠ | 3.91 ⚠ |
| hand_closed | 1.61 | 1.61 | 3.97 | 10.64 ⚠ | 11.93 ⚠ |
| female_legs_touch | 1.70 | 1.70 | 10.19 | 5.92 ⚠ | 6.61 ⚠ |
| heavy_arm_touch | 1.42 | 1.42 | 10.88 | 8.86 ⚠ | 8.12 ⚠ |
| head_off0p5 | 1.32 | 1.32 | 2.41 | 3.24 ⚠ | 2.57 ⚠ |
| head_off2 | 1.32 | 1.24 | 2.41 | 3.24 ⚠ | 2.57 ⚠ |
| head_off5 | 1.23 | 1.24 | 2.41 | 3.24 ⚠ | 2.57 ⚠ |
| hand_off0p5 | 1.61 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| hand_off2 | 1.62 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| hand_off5 | 1.87 | 1.61 | 1.62 | 1.94 ⚠ | 3.11 ⚠ |
| female_turn7_up | 1.67 | 1.67 | 2.34 | 5.96 ⚠ | 7.04 ⚠ |
| female_turn7_tilt | 1.67 | 1.67 | 2.35 | 4.25 ⚠ | 6.22 ⚠ |
| female_turn30_up | 1.67 | 1.67 | 2.21 | 3.92 ⚠ | 4.55 ⚠ |
| female_turn30_tilt | 1.67 | 1.67 | 2.48 | 2.58 ⚠ | 3.62 ⚠ |
| male_objscale | 1.52 | 1.52 | 1.72 | 1.96 ⚠ | 3.10 ⚠ |
| heavy_flipped | 1.74 | 1.74 | 2.46 | 1.67 ⚠ | 1.74 ⚠ |
| dog_groups_other | 1.45 | 1.45 | 1.26 | 1.33 ⚠ | 1.41 ⚠ |
| female_groups_stale | 1.67 | 1.67 | 379.15 | 379.15 ⚠ | 379.15 ⚠ |

### Edge stretch over all poses, worst edge (times) — ⚠ WITH CARE

One edge decides it.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 2.20 | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| biped_heavy | 2.99 | 2.99 | 2.90 | 3.02 ⚠ | 4.21 ⚠ |
| body_male_realistic | 2.71 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| body_female_stylized | 3.18 | 3.18 | 5.51 | 7.31 ⚠ | 9.03 ⚠ |
| hand_realistic | 2.89 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| foot_realistic | 2.63 | 2.63 | 1.76 | 2.37 ⚠ | 3.00 ⚠ |
| quad_dog | 2.74 | 2.74 | 1.66 | 2.40 ⚠ | 3.12 ⚠ |
| wing_bird | 2.59 | 2.59 | 1.80 | 1.89 ⚠ | 2.16 ⚠ |
| head_stylized | 11.95 | 11.95 | 7.79 | 21.16 ⚠ | 24.65 ⚠ |
| biped_light_tiny | ❌ | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| biped_light_huge | 2.20 | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| body_male_tiny | ❌ | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| body_male_huge | 2.71 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| body_male_eyes | 2.71 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| body_male_face | 2.71 | 2.71 | 5.19 | 5.53 ⚠ | 4.53 ⚠ |
| biped_light_loose | 2.20 | 2.20 | 1.85 ⚠ | 3.43 ⚠ | 2.58 ⚠ |
| biped_light_floating | 2.20 ⚠ | 2.20 | 2.17 ⚠ | 2.16 ⚠ | 2.39 ⚠ |
| biped_light_holes | 2.17 | 2.17 | 2.14 | 2.22 ⚠ | 2.45 ⚠ |
| body_male_neckcut | 2.71 | 2.71 | 4.16 | 6.63 ⚠ | 4.71 ⚠ |
| biped_heavy_dressed | 3.03 | 3.03 | 2.96 | 4.19 ⚠ | 4.74 ⚠ |
| body_male_shell_sep | 2.71 | 2.71 | 5.10 | 8.44 ⚠ | 7.80 ⚠ |
| body_male_shell_joined | 2.71 | 2.71 | 5.10 | 8.44 ⚠ | 7.80 ⚠ |
| biped_light_legs_together | 2.26 | 2.26 | 2.52 | 2.22 ⚠ | 2.59 ⚠ |
| biped_light_arm_on_torso | 2.23 | 2.23 | 6.52 | 5.21 ⚠ | 5.26 ⚠ |
| biped_heavy_dense200k | 2.94 | 2.94 | 12.70 | 19.02 ⚠ | 22.95 ⚠ |
| biped_heavy_dense500k | ❌ | 2.93 | 19.47 | 30.19 ⚠ | 36.00 ⚠ |
| biped_light_far8 | 2.20 | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| biped_light_far100 | ❌ | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| body_male_far8 | 3.42 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| body_male_far100 | 6.94 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| hand_far8 | 3.31 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| hand_far100 | 3.42 | 2.90 | 2.42 | 2.86 ⚠ | 4.08 ⚠ |
| hand_nudged | 2.89 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| biped_light_nudged | 2.20 | 2.20 | 1.97 | 2.22 ⚠ | 2.44 ⚠ |
| hand_turned | 2.89 | 2.89 | 2.26 | 3.11 ⚠ | 5.58 ⚠ |
| hand_closed | 2.89 | 2.89 | 10.02 | 24.43 ⚠ | 27.67 ⚠ |
| female_legs_touch | 3.55 | 3.55 | 26.32 | 19.80 ⚠ | 8.92 ⚠ |
| heavy_arm_touch | 2.99 | 2.99 | 32.10 | 22.27 ⚠ | 20.25 ⚠ |
| head_off0p5 | 8.19 | 8.19 | 7.79 | 21.16 ⚠ | 24.65 ⚠ |
| head_off2 | 4.56 | 12.23 | 7.79 | 21.16 ⚠ | 24.65 ⚠ |
| head_off5 | 3.44 | 12.23 | 7.79 | 21.16 ⚠ | 24.64 ⚠ |
| hand_off0p5 | 2.89 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| hand_off2 | 2.56 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| hand_off5 | 2.80 | 2.89 | 2.41 | 2.86 ⚠ | 4.08 ⚠ |
| female_turn7_up | 3.18 | 3.18 | 5.08 | 6.89 ⚠ | 9.03 ⚠ |
| female_turn7_tilt | 3.18 | 3.18 | 4.89 | 5.47 ⚠ | 7.42 ⚠ |
| female_turn30_up | 3.18 | 3.18 | 5.51 | 5.25 ⚠ | 5.97 ⚠ |
| female_turn30_tilt | 3.18 | 3.18 | 7.64 | 8.24 ⚠ | 8.77 ⚠ |
| male_objscale | 2.71 | 2.71 | 3.38 | 5.54 ⚠ | 4.53 ⚠ |
| heavy_flipped | 2.99 | 2.99 | 2.90 | 3.02 ⚠ | 4.21 ⚠ |
| dog_groups_other | 2.74 | 2.74 | 1.66 | 2.40 ⚠ | 3.12 ⚠ |
| female_groups_stale | 3.18 | 3.18 | 1077.45 | 1077.45 ⚠ | 1077.45 ⚠ |

### Segment volume change at single joint bends, mean (%) — ⚠ WITH CARE

Smaller keeps more volume. Weights without blend score well here.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 4.5 | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| biped_heavy | 5.7 | 5.7 | 11.2 | 8.1 ⚠ | 6.3 ⚠ |
| body_male_realistic | 8.0 | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| body_female_stylized | 6.6 | 6.6 | 14.3 | 10.0 ⚠ | 6.0 ⚠ |
| hand_realistic | 10.4 | 10.4 | 14.4 | 11.9 ⚠ | 10.2 ⚠ |
| foot_realistic | 6.2 | 6.2 | 8.1 | 6.6 ⚠ | 5.2 ⚠ |
| quad_dog | 5.7 | 5.7 | 8.8 | 7.1 ⚠ | 5.2 ⚠ |
| wing_bird | 9.4 | 9.4 | 9.3 | 7.9 ⚠ | 5.1 ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| biped_light_huge | 4.5 | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| body_male_tiny | ❌ | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| body_male_huge | 8.0 | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| body_male_eyes | 8.0 | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| body_male_face | 8.0 | 8.0 | 11.8 | 9.0 ⚠ | 7.7 ⚠ |
| biped_light_loose | 4.5 | 4.5 | 6.4 ⚠ | 6.1 ⚠ | 4.5 ⚠ |
| biped_light_floating | 4.5 ⚠ | 4.5 | 6.4 ⚠ | 6.0 ⚠ | 4.6 ⚠ |
| biped_light_holes | 9.5 | 9.5 | 9.6 | 9.5 ⚠ | 8.8 ⚠ |
| body_male_neckcut | 8.0 | 8.0 | 11.4 | 9.8 ⚠ | 7.7 ⚠ |
| biped_heavy_dressed | 5.7 | 5.7 | 12.4 | 10.4 ⚠ | 7.0 ⚠ |
| body_male_shell_sep | 8.0 | 8.0 | 12.0 | 9.1 ⚠ | 8.1 ⚠ |
| body_male_shell_joined | 8.0 | 8.0 | 12.0 | 9.1 ⚠ | 8.1 ⚠ |
| biped_light_legs_together | 4.4 | 4.4 | 6.4 | 5.8 ⚠ | 4.3 ⚠ |
| biped_light_arm_on_torso | 3.5 | 3.5 | 6.2 | 5.4 ⚠ | 3.7 ⚠ |
| biped_heavy_dense200k | 4.4 | 4.4 | 10.7 | 7.0 ⚠ | 4.7 ⚠ |
| biped_heavy_dense500k | ❌ | 4.5 | 10.7 | 7.0 ⚠ | 4.6 ⚠ |
| biped_light_far8 | 8.6 | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| biped_light_far100 | ❌ | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| body_male_far8 | 32.2 | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| body_male_far100 | 32.0 | 8.0 | 11.7 | 9.0 ⚠ | 7.6 ⚠ |
| hand_far8 | 49.4 | 10.4 | 14.4 | 11.9 ⚠ | 10.2 ⚠ |
| hand_far100 | 47.7 | 10.4 | 14.4 | 11.8 ⚠ | 10.2 ⚠ |
| hand_nudged | 10.3 | 10.3 | 14.4 | 11.8 ⚠ | 10.1 ⚠ |
| biped_light_nudged | 4.5 | 4.5 | 6.4 | 6.0 ⚠ | 4.5 ⚠ |
| hand_turned | 10.4 | 10.4 | 14.0 | 12.0 ⚠ | 10.1 ⚠ |
| hand_closed | 10.3 | 10.3 | 20.6 | 16.8 ⚠ | 15.0 ⚠ |
| female_legs_touch | 6.1 | 6.1 | 14.7 | 7.3 ⚠ | 4.8 ⚠ |
| heavy_arm_touch | 5.7 | 5.7 | 16.9 | 8.5 ⚠ | 5.7 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 10.4 | 10.4 | 14.4 | 11.9 ⚠ | 10.2 ⚠ |
| hand_off2 | 21.4 | 10.4 | 14.4 | 11.9 ⚠ | 10.2 ⚠ |
| hand_off5 | 50.4 | 10.4 | 14.4 | 11.9 ⚠ | 10.2 ⚠ |
| female_turn7_up | 6.6 | 6.6 | 14.1 | 10.1 ⚠ | 5.9 ⚠ |
| female_turn7_tilt | 6.6 | 6.6 | 14.3 | 10.4 ⚠ | 7.3 ⚠ |
| female_turn30_up | 6.6 | 6.6 | 13.8 | 9.5 ⚠ | 6.2 ⚠ |
| female_turn30_tilt | 6.6 | 6.6 | 13.8 | 9.6 ⚠ | 6.0 ⚠ |
| male_objscale | 8.0 | 8.0 | 11.7 | 9.0 ⚠ | 7.7 ⚠ |
| heavy_flipped | 8.1 | 8.1 | 11.2 | 8.1 ⚠ | 6.3 ⚠ |
| dog_groups_other | 5.7 | 5.7 | 8.8 | 7.1 ⚠ | 5.2 ⚠ |
| female_groups_stale | 6.6 | 6.6 | 52.9 | 53.7 ⚠ | 52.3 ⚠ |

### Segment volume change, worst segment (%) — ⚠ WITH CARE

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 14 | 14 | 18 | 16 ⚠ | 12 ⚠ |
| biped_heavy | 23 | 23 | 40 | 28 ⚠ | 24 ⚠ |
| body_male_realistic | 39 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| body_female_stylized | 31 | 31 | 56 | 39 ⚠ | 31 ⚠ |
| hand_realistic | 34 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| foot_realistic | 19 | 19 | 29 | 28 ⚠ | 21 ⚠ |
| quad_dog | 29 | 29 | 33 | 32 ⚠ | 30 ⚠ |
| wing_bird | 36 | 36 | 29 | 25 ⚠ | 25 ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 14 | 18 | 16 ⚠ | 12 ⚠ |
| biped_light_huge | 14 | 14 | 18 | 16 ⚠ | 12 ⚠ |
| body_male_tiny | ❌ | 39 | 59 | 46 ⚠ | 39 ⚠ |
| body_male_huge | 39 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| body_male_eyes | 39 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| body_male_face | 39 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| biped_light_loose | 14 | 14 | 18 ⚠ | 17 ⚠ | 11 ⚠ |
| biped_light_floating | 14 ⚠ | 14 | 18 ⚠ | 16 ⚠ | 12 ⚠ |
| biped_light_holes | 29 | 29 | 31 | 30 ⚠ | 29 ⚠ |
| body_male_neckcut | 39 | 39 | 52 | 44 ⚠ | 34 ⚠ |
| biped_heavy_dressed | 23 | 23 | 56 | 42 ⚠ | 29 ⚠ |
| body_male_shell_sep | 39 | 39 | 62 | 48 ⚠ | 40 ⚠ |
| body_male_shell_joined | 39 | 39 | 62 | 48 ⚠ | 40 ⚠ |
| biped_light_legs_together | 14 | 14 | 19 | 16 ⚠ | 12 ⚠ |
| biped_light_arm_on_torso | 14 | 14 | 23 | 17 ⚠ | 11 ⚠ |
| biped_heavy_dense200k | 18 | 18 | 41 | 25 ⚠ | 17 ⚠ |
| biped_heavy_dense500k | ❌ | 18 | 41 | 25 ⚠ | 16 ⚠ |
| biped_light_far8 | 49 | 14 | 18 | 16 ⚠ | 12 ⚠ |
| biped_light_far100 | ❌ | 14 | 18 | 16 ⚠ | 12 ⚠ |
| body_male_far8 | 89 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| body_male_far100 | 94 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| hand_far8 | 96 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| hand_far100 | 97 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| hand_nudged | 34 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| biped_light_nudged | 14 | 14 | 18 | 16 ⚠ | 12 ⚠ |
| hand_turned | 34 | 34 | 42 | 38 ⚠ | 35 ⚠ |
| hand_closed | 35 | 35 | 80 | 53 ⚠ | 57 ⚠ |
| female_legs_touch | 25 | 25 | 51 | 31 ⚠ | 24 ⚠ |
| heavy_arm_touch | 23 | 23 | 81 | 35 ⚠ | 25 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 34 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| hand_off2 | 57 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| hand_off5 | 97 | 34 | 44 | 40 ⚠ | 36 ⚠ |
| female_turn7_up | 31 | 31 | 56 | 44 ⚠ | 29 ⚠ |
| female_turn7_tilt | 31 | 31 | 57 | 48 ⚠ | 38 ⚠ |
| female_turn30_up | 31 | 31 | 56 | 46 ⚠ | 37 ⚠ |
| female_turn30_tilt | 31 | 31 | 50 | 35 ⚠ | 25 ⚠ |
| male_objscale | 39 | 39 | 59 | 46 ⚠ | 39 ⚠ |
| heavy_flipped | 34 | 34 | 40 | 28 ⚠ | 24 ⚠ |
| dog_groups_other | 29 | 29 | 33 | 32 ⚠ | 30 ⚠ |
| female_groups_stale | 31 | 31 | 462 | 518 ⚠ | 486 ⚠ |

### Change in self intersections, all poses — ⚠ WITH CARE

Also counts normal contact. Up to 40,000 faces.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 64 | 64 | 4 | 8 ⚠ | 43 ⚠ |
| biped_heavy | 316 | 316 | 56 | 129 ⚠ | 368 ⚠ |
| body_male_realistic | 821 | 822 | 276 | 338 ⚠ | 646 ⚠ |
| body_female_stylized | 1859 | 1859 | 1141 | 1486 ⚠ | 1981 ⚠ |
| hand_realistic | 302 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| foot_realistic | 0 | 0 | 0 | 0 ⚠ | 7 ⚠ |
| quad_dog | 119 | 119 | 106 | 121 ⚠ | 140 ⚠ |
| wing_bird | 119 | 119 | 111 | 124 ⚠ | 190 ⚠ |
| head_stylized | -56 | -56 | 45 | 63 ⚠ | 85 ⚠ |
| biped_light_tiny | ❌ | 64 | 4 | 8 ⚠ | 43 ⚠ |
| biped_light_huge | 64 | 64 | 4 | 8 ⚠ | 43 ⚠ |
| body_male_tiny | ❌ | 822 | 276 | 338 ⚠ | 646 ⚠ |
| body_male_huge | 822 | 822 | 276 | 338 ⚠ | 646 ⚠ |
| body_male_eyes | 912 | 913 | 280 | 341 ⚠ | 649 ⚠ |
| body_male_face | 683 | 683 | 378 | 441 ⚠ | 696 ⚠ |
| biped_light_loose | 55 | 55 | 7 ⚠ | 4 ⚠ | 38 ⚠ |
| biped_light_floating | 92 ⚠ | 64 | 6 ⚠ | 8 ⚠ | 43 ⚠ |
| biped_light_holes | 36 | 36 | 2 | 2 ⚠ | 24 ⚠ |
| body_male_neckcut | 613 | 613 | 290 | 341 ⚠ | 538 ⚠ |
| biped_heavy_dressed | 1143 | 1143 | 110 | 210 ⚠ | 842 ⚠ |
| body_male_shell_sep | 1238 | 1239 | 582 | 856 ⚠ | 1281 ⚠ |
| body_male_shell_joined | 2944 | 2945 | 582 | 856 ⚠ | 1281 ⚠ |
| biped_light_legs_together | 36 | 36 | 31 | 34 ⚠ | 63 ⚠ |
| biped_light_arm_on_torso | 46 | 46 | 82 | -15 ⚠ | 24 ⚠ |
| biped_heavy_dense200k | - | - | - | - ⚠ | - ⚠ |
| biped_heavy_dense500k | ❌ | - | - | - ⚠ | - ⚠ |
| biped_light_far8 | 33 | 63 | 4 | 8 ⚠ | 42 ⚠ |
| biped_light_far100 | ❌ | 62 | 4 | 8 ⚠ | 41 ⚠ |
| body_male_far8 | 862 | 901 | 364 | 417 ⚠ | 721 ⚠ |
| body_male_far100 | 892 | 899 | 364 | 418 ⚠ | 718 ⚠ |
| hand_far8 | 242 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| hand_far100 | 334 | 302 | 208 | 230 ⚠ | 320 ⚠ |
| hand_nudged | 302 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| biped_light_nudged | 64 | 64 | 4 | 8 ⚠ | 43 ⚠ |
| hand_turned | 302 | 302 | 210 | 230 ⚠ | 301 ⚠ |
| hand_closed | 279 | 279 | 551 | 810 ⚠ | 901 ⚠ |
| female_legs_touch | 2284 | 2284 | 2268 | 2005 ⚠ | 2390 ⚠ |
| heavy_arm_touch | 374 | 374 | 7612 | 1906 ⚠ | 1960 ⚠ |
| head_off0p5 | -41 | -41 | 42 | 62 ⚠ | 85 ⚠ |
| head_off2 | -70 | -59 | 41 | 82 ⚠ | 82 ⚠ |
| head_off5 | -88 | -57 | 42 | 61 ⚠ | 84 ⚠ |
| hand_off0p5 | 302 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| hand_off2 | 233 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| hand_off5 | 219 | 302 | 209 | 230 ⚠ | 320 ⚠ |
| female_turn7_up | 1867 | 1867 | 1157 | 1476 ⚠ | 1933 ⚠ |
| female_turn7_tilt | 1885 | 1885 | 1112 | 1545 ⚠ | 1968 ⚠ |
| female_turn30_up | 1873 | 1873 | 1106 | 1541 ⚠ | 1926 ⚠ |
| female_turn30_tilt | 1875 | 1875 | 1133 | 1532 ⚠ | 1998 ⚠ |
| male_objscale | 821 | 822 | 276 | 338 ⚠ | 646 ⚠ |
| heavy_flipped | 247 | 247 | 52 | 129 ⚠ | 368 ⚠ |
| dog_groups_other | 119 | 119 | 106 | 121 ⚠ | 140 ⚠ |
| female_groups_stale | 1859 | 1859 | 9888432 | 9893523 ⚠ | 9906301 ⚠ |

### Roughness, 99th percentile — ⚠ WITH CARE

Distance from the average of the neighbours; noise raises it.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.429 | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| biped_heavy | 0.250 | 0.250 | 0.175 | 0.263 ⚠ | 0.372 ⚠ |
| body_male_realistic | 0.201 | 0.201 | 0.135 | 0.197 ⚠ | 0.267 ⚠ |
| body_female_stylized | 0.146 | 0.146 | 0.127 | 0.197 ⚠ | 0.244 ⚠ |
| hand_realistic | 0.224 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| foot_realistic | 0.133 | 0.133 | 0.112 | 0.228 ⚠ | 0.319 ⚠ |
| quad_dog | 0.484 | 0.484 | 0.305 | 0.336 ⚠ | 0.465 ⚠ |
| wing_bird | 0.461 | 0.461 | 0.440 | 0.440 ⚠ | 0.452 ⚠ |
| head_stylized | 0.401 | 0.401 | 0.373 | 0.460 ⚠ | 0.499 ⚠ |
| biped_light_tiny | ❌ | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| biped_light_huge | 0.429 | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| body_male_tiny | ❌ | 0.201 | 0.135 | 0.197 ⚠ | 0.267 ⚠ |
| body_male_huge | 0.201 | 0.201 | 0.135 | 0.197 ⚠ | 0.267 ⚠ |
| body_male_eyes | 0.198 | 0.198 | 0.134 | 0.195 ⚠ | 0.263 ⚠ |
| body_male_face | 0.325 | 0.325 | 0.263 | 0.482 ⚠ | 0.500 ⚠ |
| biped_light_loose | 0.424 | 0.424 | 0.270 ⚠ | 0.276 ⚠ | 0.342 ⚠ |
| biped_light_floating | 0.429 ⚠ | 0.429 | 0.259 ⚠ | 0.260 ⚠ | 0.321 ⚠ |
| biped_light_holes | 0.427 | 0.427 | 0.283 | 0.279 ⚠ | 0.365 ⚠ |
| body_male_neckcut | 0.212 | 0.212 | 0.145 | 0.216 ⚠ | 0.305 ⚠ |
| biped_heavy_dressed | 0.219 | 0.219 | 0.178 | 0.268 ⚠ | 0.330 ⚠ |
| body_male_shell_sep | 0.198 | 0.198 | 0.154 | 0.209 ⚠ | 0.267 ⚠ |
| body_male_shell_joined | 0.198 | 0.198 | 0.154 | 0.209 ⚠ | 0.267 ⚠ |
| biped_light_legs_together | 0.429 | 0.429 | 0.278 | 0.277 ⚠ | 0.339 ⚠ |
| biped_light_arm_on_torso | 0.458 | 0.458 | 0.410 | 0.319 ⚠ | 0.382 ⚠ |
| biped_heavy_dense200k | 0.013 | 0.013 | 0.066 | 0.142 ⚠ | 0.176 ⚠ |
| biped_heavy_dense500k | ❌ | 0.005 | 0.053 | 0.125 ⚠ | 0.126 ⚠ |
| biped_light_far8 | 0.379 | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| biped_light_far100 | ❌ | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| body_male_far8 | 0.069 | 0.201 | 0.136 | 0.197 ⚠ | 0.267 ⚠ |
| body_male_far100 | 0.009 | 0.202 | 0.135 | 0.197 ⚠ | 0.267 ⚠ |
| hand_far8 | 0.077 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| hand_far100 | 0.039 | 0.224 | 0.148 | 0.230 ⚠ | 0.305 ⚠ |
| hand_nudged | 0.224 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| biped_light_nudged | 0.429 | 0.429 | 0.261 | 0.260 ⚠ | 0.323 ⚠ |
| hand_turned | 0.224 | 0.224 | 0.158 | 0.279 ⚠ | 0.363 ⚠ |
| hand_closed | 0.233 | 0.233 | 0.189 | 0.372 ⚠ | 0.461 ⚠ |
| female_legs_touch | 0.156 | 0.156 | 0.133 | 0.199 ⚠ | 0.249 ⚠ |
| heavy_arm_touch | 0.255 | 0.255 | 0.222 | 0.279 ⚠ | 0.389 ⚠ |
| head_off0p5 | 0.310 | 0.310 | 0.373 | 0.460 ⚠ | 0.499 ⚠ |
| head_off2 | 0.220 | 0.401 | 0.373 | 0.460 ⚠ | 0.499 ⚠ |
| head_off5 | 0.116 | 0.401 | 0.373 | 0.460 ⚠ | 0.499 ⚠ |
| hand_off0p5 | 0.224 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| hand_off2 | 0.229 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| hand_off5 | 0.080 | 0.224 | 0.149 | 0.230 ⚠ | 0.305 ⚠ |
| female_turn7_up | 0.146 | 0.146 | 0.127 | 0.177 ⚠ | 0.241 ⚠ |
| female_turn7_tilt | 0.146 | 0.146 | 0.126 | 0.200 ⚠ | 0.254 ⚠ |
| female_turn30_up | 0.146 | 0.146 | 0.120 | 0.187 ⚠ | 0.264 ⚠ |
| female_turn30_tilt | 0.145 | 0.145 | 0.130 | 0.182 ⚠ | 0.253 ⚠ |
| male_objscale | 0.201 | 0.201 | 0.135 | 0.197 ⚠ | 0.267 ⚠ |
| heavy_flipped | 0.244 | 0.244 | 0.173 | 0.263 ⚠ | 0.372 ⚠ |
| dog_groups_other | 0.484 | 0.484 | 0.305 | 0.336 ⚠ | 0.465 ⚠ |
| female_groups_stale | 0.146 | 0.146 | 0.555 | 0.588 ⚠ | 0.617 ⚠ |

### Left and right differ — ⚠ WITH CARE

0 is a perfect mirror; - = mesh or skeleton not symmetric.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_heavy | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| body_male_realistic | 0.004 | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| body_female_stylized | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| hand_realistic | - | - | - | - ⚠ | - ⚠ |
| foot_realistic | - | - | - | - ⚠ | - ⚠ |
| quad_dog | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| wing_bird | 0.017 | 0.017 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| head_stylized | 0.000 | 0.000 | 0.000 | 0.001 ⚠ | 0.000 ⚠ |
| biped_light_tiny | ❌ | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_huge | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| body_male_tiny | ❌ | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| body_male_huge | 0.004 | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| body_male_eyes | 0.004 | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| body_male_face | 0.013 | 0.013 | 0.011 | 0.027 ⚠ | 0.027 ⚠ |
| biped_light_loose | 0.017 | 0.017 | 0.000 ⚠ | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_floating | 0.000 ⚠ | 0.000 | 0.000 ⚠ | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_holes | 0.012 | 0.012 | 0.010 | 0.008 ⚠ | 0.009 ⚠ |
| body_male_neckcut | 0.005 | 0.005 | 0.005 | 0.013 ⚠ | 0.015 ⚠ |
| biped_heavy_dressed | 0.001 | 0.001 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| body_male_shell_sep | 0.005 | 0.005 | 0.006 | 0.008 ⚠ | 0.009 ⚠ |
| body_male_shell_joined | 0.010 | 0.010 | 0.006 | 0.008 ⚠ | 0.009 ⚠ |
| biped_light_legs_together | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_arm_on_torso | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_heavy_dense200k | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_heavy_dense500k | ❌ | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_far8 | 0.116 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_far100 | ❌ | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| body_male_far8 | 0.163 | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| body_male_far100 | 0.209 | 0.004 | 0.006 | 0.007 ⚠ | 0.007 ⚠ |
| hand_far8 | - | - | - | - ⚠ | - ⚠ |
| hand_far100 | - | - | - | - ⚠ | - ⚠ |
| hand_nudged | - | - | - | - ⚠ | - ⚠ |
| biped_light_nudged | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| hand_turned | - | - | - | - ⚠ | - ⚠ |
| hand_closed | - | - | - | - ⚠ | - ⚠ |
| female_legs_touch | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| heavy_arm_touch | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| head_off0p5 | 0.019 | 0.019 | 0.000 | 0.001 ⚠ | 0.000 ⚠ |
| head_off2 | 0.101 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| head_off5 | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| hand_off0p5 | - | - | - | - ⚠ | - ⚠ |
| hand_off2 | - | - | - | - ⚠ | - ⚠ |
| hand_off5 | - | - | - | - ⚠ | - ⚠ |
| female_turn7_up | 0.000 | 0.000 | 0.021 | 0.031 ⚠ | 0.032 ⚠ |
| female_turn7_tilt | 0.000 | 0.000 | 0.016 | 0.027 ⚠ | 0.029 ⚠ |
| female_turn30_up | 0.000 | 0.000 | 0.019 | 0.028 ⚠ | 0.032 ⚠ |
| female_turn30_tilt | 0.000 | 0.000 | 0.018 | 0.028 ⚠ | 0.031 ⚠ |
| male_objscale | 0.004 | 0.004 | 0.005 | 0.007 ⚠ | 0.007 ⚠ |
| heavy_flipped | 0.070 | 0.070 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| dog_groups_other | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| female_groups_stale | 0.000 | 0.000 | 0.494 | 0.494 ⚠ | 0.496 ⚠ |

### Time of the method (s) — ⚠ WITH CARE

Wall clock. The machine was shared: compare only the dense cases.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.010 | 0.053 | 7.594 | 6.751 ⚠ | 6.743 ⚠ |
| biped_heavy | 0.271 | 0.664 | 32.207 | 30.189 ⚠ | 29.810 ⚠ |
| body_male_realistic | 1.680 | 2.417 | 59.094 | 58.763 ⚠ | 60.028 ⚠ |
| body_female_stylized | 1.182 | 2.378 | 39.459 | 32.110 ⚠ | 38.234 ⚠ |
| hand_realistic | 0.030 | 0.025 | 0.319 | 1.978 ⚠ | 1.810 ⚠ |
| foot_realistic | 0.089 | 0.149 | 0.835 | 1.060 ⚠ | 0.851 ⚠ |
| quad_dog | 0.024 | 0.026 | 2.898 | 1.651 ⚠ | 2.045 ⚠ |
| wing_bird | 0.014 | 0.058 | 10.893 | 7.409 ⚠ | 9.902 ⚠ |
| head_stylized | 0.345 | 1.231 | 139.436 | 158.270 ⚠ | 177.573 ⚠ |
| biped_light_tiny | 0.009 | 0.037 | 9.077 | 9.277 ⚠ | 9.885 ⚠ |
| biped_light_huge | 0.012 | 0.037 | 13.292 | 9.162 ⚠ | 9.507 ⚠ |
| body_male_tiny | 0.114 | 0.922 | 90.259 | 100.587 ⚠ | 81.998 ⚠ |
| body_male_huge | 0.777 | 1.559 | 76.950 | 92.062 ⚠ | 80.895 ⚠ |
| body_male_eyes | 0.808 | 0.888 | 78.518 | 85.042 ⚠ | 94.451 ⚠ |
| body_male_face | 1.662 | 3.369 | 181.511 | 204.185 ⚠ | 176.368 ⚠ |
| biped_light_loose | 0.013 | 0.046 | 45.701 ⚠ | 39.835 ⚠ | 30.427 ⚠ |
| biped_light_floating | 0.022 ⚠ | 0.045 | 12.906 ⚠ | 13.615 ⚠ | 12.298 ⚠ |
| biped_light_holes | 0.013 | 0.040 | 18.208 | 14.304 ⚠ | 12.385 ⚠ |
| body_male_neckcut | 0.498 | 0.788 | 167.956 | 162.078 ⚠ | 197.272 ⚠ |
| biped_heavy_dressed | 0.234 | 0.468 | 152.715 | 88.574 ⚠ | 128.633 ⚠ |
| body_male_shell_sep | 0.553 | 1.232 | 122.022 | 168.118 ⚠ | 128.632 ⚠ |
| body_male_shell_joined | 0.962 | 1.154 | 98.481 | 154.890 ⚠ | 151.894 ⚠ |
| biped_light_legs_together | 0.011 | 0.019 | 20.068 | 12.831 ⚠ | 11.529 ⚠ |
| biped_light_arm_on_torso | 0.012 | 0.018 | 19.125 | 31.507 ⚠ | 18.714 ⚠ |
| biped_heavy_dense200k | 31.092 | 25.887 | 61.207 | 64.867 ⚠ | 51.901 ⚠ |
| biped_heavy_dense500k | 7.446 | 133.148 | 74.941 | 57.147 ⚠ | 63.864 ⚠ |
| biped_light_far8 | 0.014 | 0.024 | 16.635 | 15.776 ⚠ | 20.537 ⚠ |
| biped_light_far100 | 0.014 | 0.019 | 17.724 | 21.017 ⚠ | 19.947 ⚠ |
| body_male_far8 | 0.951 | 1.181 | 109.325 | 125.753 ⚠ | 97.342 ⚠ |
| body_male_far100 | 0.858 | 1.202 | 130.001 | 101.826 ⚠ | 101.545 ⚠ |
| hand_far8 | 0.022 | 0.027 | 0.806 | 2.154 ⚠ | 3.134 ⚠ |
| hand_far100 | 0.028 | 0.025 | 0.312 | 5.027 ⚠ | 7.339 ⚠ |
| hand_nudged | 0.022 | 0.027 | 0.427 | 4.758 ⚠ | 3.428 ⚠ |
| biped_light_nudged | 0.031 | 0.020 | 16.171 | 12.905 ⚠ | 11.231 ⚠ |
| hand_turned | 0.020 | 0.025 | 0.707 | 10.861 ⚠ | 3.340 ⚠ |
| hand_closed | 0.036 | 0.038 | 0.292 | 2.716 ⚠ | 7.853 ⚠ |
| female_legs_touch | 1.026 | 1.060 | 63.647 | 60.460 ⚠ | 71.360 ⚠ |
| heavy_arm_touch | 0.486 | 0.658 | 76.924 | 84.992 ⚠ | 72.484 ⚠ |
| head_off0p5 | 0.359 | 0.348 | 227.756 | 292.367 ⚠ | 292.552 ⚠ |
| head_off2 | 0.246 | 0.337 | 216.747 | 265.434 ⚠ | 265.081 ⚠ |
| head_off5 | 0.190 | 0.241 | 222.789 | 341.128 ⚠ | 310.413 ⚠ |
| hand_off0p5 | 0.015 | 0.023 | 0.468 | 7.493 ⚠ | 1.719 ⚠ |
| hand_off2 | 0.021 | 0.023 | 0.390 | 3.248 ⚠ | 2.499 ⚠ |
| hand_off5 | 0.019 | 0.026 | 0.289 | 3.819 ⚠ | 6.296 ⚠ |
| female_turn7_up | 0.796 | 1.046 | 72.937 | 36.902 ⚠ | 66.093 ⚠ |
| female_turn7_tilt | 1.190 | 1.109 | 79.897 | 52.528 ⚠ | 47.630 ⚠ |
| female_turn30_up | 0.933 | 0.719 | 82.716 | 53.175 ⚠ | 56.368 ⚠ |
| female_turn30_tilt | 0.657 | 0.646 | 90.812 | 61.048 ⚠ | 54.217 ⚠ |
| male_objscale | 0.635 | 1.239 | 95.558 | 96.464 ⚠ | 97.082 ⚠ |
| heavy_flipped | 0.229 | 0.384 | 47.918 | 44.832 ⚠ | 56.475 ⚠ |
| dog_groups_other | 0.013 | 0.025 | 2.498 | 3.697 ⚠ | 2.051 ⚠ |
| female_groups_stale | 0.768 | 1.023 | 61.316 | 39.754 ⚠ | 44.585 ⚠ |

## Per case: information only

### Weight from a joined part beyond the joint zone, mean (%) — ⛔ DO NOT DECIDE ON THIS

Wide hips and shoulders. Often on purpose.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.54 | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| biped_heavy | 0.42 | 0.42 | 0.90 | 0.74 ⚠ | 0.31 ⚠ |
| body_male_realistic | 0.45 | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| body_female_stylized | 0.21 | 0.21 | 1.16 | 1.04 ⚠ | 0.19 ⚠ |
| hand_realistic | 3.26 | 3.26 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| foot_realistic | 3.94 | 3.94 | 5.96 | 5.91 ⚠ | 5.39 ⚠ |
| quad_dog | 0.22 | 0.22 | 0.08 | 0.03 ⚠ | 0.01 ⚠ |
| wing_bird | 0.70 | 0.70 | 0.72 | 0.71 ⚠ | 0.70 ⚠ |
| head_stylized | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_tiny | ❌ | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| biped_light_huge | 0.54 | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| body_male_tiny | ❌ | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| body_male_huge | 0.45 | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| body_male_eyes | 0.41 | 0.41 | 3.63 | 3.13 ⚠ | 0.68 ⚠ |
| body_male_face | 0.40 | 0.40 | 0.94 | 0.80 ⚠ | 0.40 ⚠ |
| biped_light_loose | 0.44 | 0.44 | 2.27 ⚠ | 1.68 ⚠ | 0.10 ⚠ |
| biped_light_floating | 0.54 ⚠ | 0.67 | 2.08 ⚠ | 1.35 ⚠ | 0.09 ⚠ |
| biped_light_holes | 0.60 | 0.60 | 2.23 | 1.41 ⚠ | 0.09 ⚠ |
| body_male_neckcut | 0.58 | 0.58 | 1.36 | 1.18 ⚠ | 0.58 ⚠ |
| biped_heavy_dressed | 0.38 | 0.38 | 0.99 | 0.82 ⚠ | 0.32 ⚠ |
| body_male_shell_sep | 0.41 | 0.41 | 2.95 | 2.52 ⚠ | 0.64 ⚠ |
| body_male_shell_joined | 0.41 | 0.41 | 2.95 | 2.52 ⚠ | 0.64 ⚠ |
| biped_light_legs_together | 0.54 | 0.54 | 2.10 | 1.40 ⚠ | 0.09 ⚠ |
| biped_light_arm_on_torso | 0.62 | 0.62 | 2.74 | 1.59 ⚠ | 0.23 ⚠ |
| biped_heavy_dense200k | 0.45 | 0.45 | 0.96 | 0.79 ⚠ | 0.35 ⚠ |
| biped_heavy_dense500k | ❌ | 0.45 | 0.96 | 0.80 ⚠ | 0.35 ⚠ |
| biped_light_far8 | 5.36 | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| biped_light_far100 | ❌ | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| body_male_far8 | 4.32 | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| body_male_far100 | 40.78 | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| hand_far8 | 23.96 | 3.25 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| hand_far100 | 31.52 | 3.25 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| hand_nudged | 3.26 | 3.26 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| biped_light_nudged | 0.54 | 0.54 | 2.19 | 1.40 ⚠ | 0.09 ⚠ |
| hand_turned | 3.25 | 3.25 | 6.22 | 5.82 ⚠ | 3.61 ⚠ |
| hand_closed | 3.28 | 3.28 | 6.39 | 5.88 ⚠ | 3.64 ⚠ |
| female_legs_touch | 0.20 | 0.20 | 0.95 | 1.02 ⚠ | 0.18 ⚠ |
| heavy_arm_touch | 0.51 | 0.51 | 3.19 | 1.94 ⚠ | 1.26 ⚠ |
| head_off0p5 | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off2 | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off5 | 0.02 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_off0p5 | 3.27 | 3.25 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| hand_off2 | 5.59 | 3.25 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| hand_off5 | 21.70 | 3.25 | 6.40 | 6.01 ⚠ | 3.76 ⚠ |
| female_turn7_up | 0.21 | 0.21 | 1.18 | 1.08 ⚠ | 0.20 ⚠ |
| female_turn7_tilt | 0.21 | 0.21 | 1.13 | 1.04 ⚠ | 0.18 ⚠ |
| female_turn30_up | 0.21 | 0.21 | 1.15 | 1.04 ⚠ | 0.17 ⚠ |
| female_turn30_tilt | 0.21 | 0.21 | 1.10 | 1.01 ⚠ | 0.17 ⚠ |
| male_objscale | 0.45 | 0.45 | 3.18 | 2.76 ⚠ | 0.67 ⚠ |
| heavy_flipped | 2.97 | 2.97 | 0.90 | 0.74 ⚠ | 0.31 ⚠ |
| dog_groups_other | 0.22 | 0.22 | 0.08 | 0.03 ⚠ | 0.01 ⚠ |
| female_groups_stale | 0.21 | 0.21 | 7.08 | 7.03 ⚠ | 6.77 ⚠ |

### Weight from the wrong part as one number, mean (%) — ⛔ DO NOT DECIDE ON THIS

Mostly measures how wide a blend is.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.65 | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| biped_heavy | 0.92 | 0.92 | 4.76 | 1.50 ⚠ | 0.81 ⚠ |
| body_male_realistic | 0.69 | 0.69 | 3.60 | 3.03 ⚠ | 0.91 ⚠ |
| body_female_stylized | 0.51 | 0.51 | 2.45 | 1.47 ⚠ | 0.48 ⚠ |
| hand_realistic | 3.88 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| foot_realistic | 5.42 | 5.42 | 12.38 | 7.48 ⚠ | 6.06 ⚠ |
| quad_dog | 0.26 | 0.26 | 0.08 | 0.03 ⚠ | 0.01 ⚠ |
| wing_bird | 1.32 | 1.32 | 1.79 | 1.66 ⚠ | 1.51 ⚠ |
| head_stylized | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_tiny | ❌ | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| biped_light_huge | 0.65 | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| body_male_tiny | ❌ | 0.69 | 3.60 | 3.03 ⚠ | 0.91 ⚠ |
| body_male_huge | 0.69 | 0.69 | 3.60 | 3.03 ⚠ | 0.91 ⚠ |
| body_male_eyes | 0.63 | 0.63 | 4.02 | 3.38 ⚠ | 0.90 ⚠ |
| body_male_face | 0.64 | 0.64 | 1.36 | 1.07 ⚠ | 0.64 ⚠ |
| biped_light_loose | 0.52 | 0.52 | 2.43 ⚠ | 1.81 ⚠ | 0.17 ⚠ |
| biped_light_floating | 0.65 ⚠ | 0.77 | 2.29 ⚠ | 1.54 ⚠ | 0.20 ⚠ |
| biped_light_holes | 0.72 | 0.72 | 2.39 | 1.57 ⚠ | 0.18 ⚠ |
| body_male_neckcut | 0.93 | 0.93 | 1.98 | 1.58 ⚠ | 0.93 ⚠ |
| biped_heavy_dressed | 0.80 | 0.80 | 5.07 | 1.48 ⚠ | 0.79 ⚠ |
| body_male_shell_sep | 0.62 | 0.62 | 3.32 | 2.76 ⚠ | 0.85 ⚠ |
| body_male_shell_joined | 0.62 | 0.62 | 3.32 | 2.76 ⚠ | 0.85 ⚠ |
| biped_light_legs_together | 0.66 | 0.66 | 3.17 | 1.82 ⚠ | 0.43 ⚠ |
| biped_light_arm_on_torso | 0.72 | 0.72 | 3.18 | 1.93 ⚠ | 0.49 ⚠ |
| biped_heavy_dense200k | 1.02 | 1.02 | 4.80 | 1.57 ⚠ | 0.89 ⚠ |
| biped_heavy_dense500k | ❌ | 1.02 | 4.80 | 1.57 ⚠ | 0.89 ⚠ |
| biped_light_far8 | 5.46 | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| biped_light_far100 | ❌ | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| body_male_far8 | 7.72 | 0.69 | 3.60 | 3.03 ⚠ | 0.91 ⚠ |
| body_male_far100 | 53.81 | 0.69 | 3.60 | 3.03 ⚠ | 0.92 ⚠ |
| hand_far8 | 39.46 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| hand_far100 | 62.25 | 3.88 | 7.58 | 6.60 ⚠ | 4.25 ⚠ |
| hand_nudged | 3.88 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| biped_light_nudged | 0.65 | 0.65 | 2.40 | 1.60 ⚠ | 0.21 ⚠ |
| hand_turned | 3.88 | 3.88 | 7.44 | 6.53 ⚠ | 4.19 ⚠ |
| hand_closed | 3.97 | 3.97 | 14.62 | 9.24 ⚠ | 5.85 ⚠ |
| female_legs_touch | 0.51 | 0.51 | 7.01 | 1.47 ⚠ | 0.50 ⚠ |
| heavy_arm_touch | 1.00 | 1.00 | 8.61 | 3.19 ⚠ | 2.12 ⚠ |
| head_off0p5 | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off2 | 0.01 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| head_off5 | 0.02 | 0.01 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_off0p5 | 3.89 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| hand_off2 | 6.36 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| hand_off5 | 30.92 | 3.88 | 7.58 | 6.59 ⚠ | 4.25 ⚠ |
| female_turn7_up | 0.51 | 0.51 | 2.59 | 1.62 ⚠ | 0.61 ⚠ |
| female_turn7_tilt | 0.51 | 0.51 | 2.64 | 1.56 ⚠ | 0.60 ⚠ |
| female_turn30_up | 0.51 | 0.51 | 2.55 | 1.46 ⚠ | 0.50 ⚠ |
| female_turn30_tilt | 0.51 | 0.51 | 2.51 | 1.50 ⚠ | 0.52 ⚠ |
| male_objscale | 0.69 | 0.69 | 3.60 | 3.03 ⚠ | 0.91 ⚠ |
| heavy_flipped | 3.47 | 3.47 | 4.76 | 1.50 ⚠ | 0.81 ⚠ |
| dog_groups_other | 0.26 | 0.26 | 0.08 | 0.03 ⚠ | 0.01 ⚠ |
| female_groups_stale | 0.51 | 0.51 | 46.10 | 45.65 ⚠ | 45.34 ⚠ |

### Weight from the wrong part, worst point (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 25 | 25 | 28 | 26 ⚠ | 27 ⚠ |
| biped_heavy | 98 | 98 | 86 | 100 ⚠ | 100 ⚠ |
| body_male_realistic | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_female_stylized | 97 | 97 | 82 | 94 ⚠ | 99 ⚠ |
| hand_realistic | 90 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| foot_realistic | 100 | 100 | 100 | 100 ⚠ | 100 ⚠ |
| quad_dog | 14 | 14 | 15 | 8 ⚠ | 2 ⚠ |
| wing_bird | 100 | 100 | 100 | 100 ⚠ | 100 ⚠ |
| head_stylized | 3 | 3 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_tiny | ❌ | 25 | 28 | 26 ⚠ | 27 ⚠ |
| biped_light_huge | 25 | 25 | 28 | 26 ⚠ | 27 ⚠ |
| body_male_tiny | ❌ | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_male_huge | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_male_eyes | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_male_face | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| biped_light_loose | 25 | 25 | 28 ⚠ | 27 ⚠ | 29 ⚠ |
| biped_light_floating | 25 ⚠ | 25 | 29 ⚠ | 26 ⚠ | 27 ⚠ |
| biped_light_holes | 47 | 47 | 30 | 24 ⚠ | 22 ⚠ |
| body_male_neckcut | 92 | 92 | 89 | 92 ⚠ | 99 ⚠ |
| biped_heavy_dressed | 98 | 98 | 89 | 100 ⚠ | 100 ⚠ |
| body_male_shell_sep | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_male_shell_joined | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| biped_light_legs_together | 26 | 26 | 52 | 60 ⚠ | 70 ⚠ |
| biped_light_arm_on_torso | 25 | 25 | 68 | 47 ⚠ | 48 ⚠ |
| biped_heavy_dense200k | 100 | 100 | 100 | 100 ⚠ | 100 ⚠ |
| biped_heavy_dense500k | ❌ | 100 | 100 | 100 ⚠ | 100 ⚠ |
| biped_light_far8 | 48 | 25 | 28 | 26 ⚠ | 27 ⚠ |
| biped_light_far100 | ❌ | 25 | 28 | 26 ⚠ | 27 ⚠ |
| body_male_far8 | 100 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| body_male_far100 | 100 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| hand_far8 | 81 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| hand_far100 | 100 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| hand_nudged | 90 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| biped_light_nudged | 25 | 25 | 28 | 26 ⚠ | 27 ⚠ |
| hand_turned | 90 | 90 | 82 | 100 ⚠ | 100 ⚠ |
| hand_closed | 92 | 92 | 84 | 100 ⚠ | 100 ⚠ |
| female_legs_touch | 96 | 96 | 85 | 94 ⚠ | 99 ⚠ |
| heavy_arm_touch | 98 | 98 | 100 | 90 ⚠ | 100 ⚠ |
| head_off0p5 | 3 | 3 | 0 | 0 ⚠ | 0 ⚠ |
| head_off2 | 3 | 3 | 0 | 0 ⚠ | 0 ⚠ |
| head_off5 | 3 | 3 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off0p5 | 90 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| hand_off2 | 92 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| hand_off5 | 95 | 90 | 85 | 100 ⚠ | 100 ⚠ |
| female_turn7_up | 97 | 97 | 85 | 94 ⚠ | 99 ⚠ |
| female_turn7_tilt | 97 | 97 | 84 | 100 ⚠ | 100 ⚠ |
| female_turn30_up | 97 | 97 | 87 | 100 ⚠ | 100 ⚠ |
| female_turn30_tilt | 97 | 97 | 81 | 94 ⚠ | 100 ⚠ |
| male_objscale | 92 | 92 | 88 | 90 ⚠ | 98 ⚠ |
| heavy_flipped | 98 | 98 | 86 | 100 ⚠ | 100 ⚠ |
| dog_groups_other | 14 | 14 | 15 | 8 ⚠ | 2 ⚠ |
| female_groups_stale | 97 | 97 | 91 | 97 ⚠ | 100 ⚠ |

### Points with over 10 % wrong weight (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.2 | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| biped_heavy | 2.8 | 2.8 | 16.0 | 4.3 ⚠ | 2.2 ⚠ |
| body_male_realistic | 1.6 | 1.6 | 10.2 | 6.6 ⚠ | 1.5 ⚠ |
| body_female_stylized | 1.4 | 1.4 | 6.1 | 2.5 ⚠ | 1.2 ⚠ |
| hand_realistic | 10.5 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| foot_realistic | 12.2 | 12.2 | 35.5 | 13.0 ⚠ | 7.1 ⚠ |
| quad_dog | 0.3 | 0.3 | 0.3 | 0.0 ⚠ | 0.0 ⚠ |
| wing_bird | 2.3 | 2.3 | 4.5 | 4.2 ⚠ | 3.1 ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_tiny | ❌ | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| biped_light_huge | 0.2 | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| body_male_tiny | ❌ | 1.6 | 10.2 | 6.6 ⚠ | 1.5 ⚠ |
| body_male_huge | 1.6 | 1.6 | 10.2 | 6.6 ⚠ | 1.5 ⚠ |
| body_male_eyes | 1.4 | 1.4 | 9.2 | 6.0 ⚠ | 1.3 ⚠ |
| body_male_face | 1.6 | 1.6 | 4.2 | 2.9 ⚠ | 1.5 ⚠ |
| biped_light_loose | 0.1 | 0.1 | 8.8 ⚠ | 1.6 ⚠ | 0.4 ⚠ |
| biped_light_floating | 0.2 ⚠ | 1.3 | 10.7 ⚠ | 1.9 ⚠ | 0.1 ⚠ |
| biped_light_holes | 0.2 | 0.2 | 11.2 | 1.8 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 2.3 | 2.3 | 6.0 | 4.4 ⚠ | 2.1 ⚠ |
| biped_heavy_dressed | 2.5 | 2.5 | 18.6 | 4.3 ⚠ | 2.5 ⚠ |
| body_male_shell_sep | 1.4 | 1.4 | 9.8 | 6.3 ⚠ | 1.4 ⚠ |
| body_male_shell_joined | 1.4 | 1.4 | 9.8 | 6.3 ⚠ | 1.4 ⚠ |
| biped_light_legs_together | 0.2 | 0.2 | 13.5 | 2.3 ⚠ | 0.5 ⚠ |
| biped_light_arm_on_torso | 0.5 | 0.5 | 14.0 | 3.2 ⚠ | 1.1 ⚠ |
| biped_heavy_dense200k | 2.9 | 2.9 | 16.7 | 4.6 ⚠ | 2.4 ⚠ |
| biped_heavy_dense500k | ❌ | 2.9 | 16.7 | 4.6 ⚠ | 2.4 ⚠ |
| biped_light_far8 | 19.5 | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| biped_light_far100 | ❌ | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| body_male_far8 | 12.0 | 1.6 | 10.3 | 6.6 ⚠ | 1.5 ⚠ |
| body_male_far100 | 74.0 | 1.6 | 10.3 | 6.6 ⚠ | 1.5 ⚠ |
| hand_far8 | 81.3 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| hand_far100 | 90.4 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| hand_nudged | 10.5 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| biped_light_nudged | 0.2 | 0.2 | 11.1 | 2.0 ⚠ | 0.2 ⚠ |
| hand_turned | 10.5 | 10.5 | 23.3 | 18.8 ⚠ | 10.7 ⚠ |
| hand_closed | 11.0 | 11.0 | 46.0 | 24.3 ⚠ | 14.1 ⚠ |
| female_legs_touch | 1.4 | 1.4 | 22.6 | 2.6 ⚠ | 1.2 ⚠ |
| heavy_arm_touch | 2.9 | 2.9 | 30.5 | 10.1 ⚠ | 5.6 ⚠ |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_off0p5 | 10.5 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| hand_off2 | 19.5 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| hand_off5 | 78.2 | 10.5 | 23.1 | 18.7 ⚠ | 11.6 ⚠ |
| female_turn7_up | 1.4 | 1.4 | 6.6 | 2.9 ⚠ | 1.3 ⚠ |
| female_turn7_tilt | 1.4 | 1.4 | 7.1 | 2.6 ⚠ | 1.2 ⚠ |
| female_turn30_up | 1.4 | 1.4 | 6.6 | 2.5 ⚠ | 1.1 ⚠ |
| female_turn30_tilt | 1.4 | 1.4 | 6.5 | 2.8 ⚠ | 1.2 ⚠ |
| male_objscale | 1.6 | 1.6 | 10.2 | 6.6 ⚠ | 1.5 ⚠ |
| heavy_flipped | 10.3 | 10.3 | 16.0 | 4.3 ⚠ | 2.2 ⚠ |
| dog_groups_other | 0.3 | 0.3 | 0.3 | 0.0 ⚠ | 0.0 ⚠ |
| female_groups_stale | 1.4 | 1.4 | 90.1 | 90.0 ⚠ | 90.3 ⚠ |

### Torso weight on the arms, mean (%) — ⛔ DO NOT DECIDE ON THIS

A joined pair: blend width.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.00 | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| biped_heavy | 0.00 | 0.00 | 0.40 | 0.33 ⚠ | 0.00 ⚠ |
| body_male_realistic | 0.86 | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| body_female_stylized | 0.11 | 0.11 | 0.40 | 0.35 ⚠ | 0.12 ⚠ |
| hand_realistic | - | - | - | - ⚠ | - ⚠ |
| foot_realistic | - | - | - | - ⚠ | - ⚠ |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| biped_light_huge | 0.00 | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| body_male_tiny | ❌ | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| body_male_huge | 0.86 | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| body_male_eyes | 0.86 | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| body_male_face | 0.86 | 0.86 | 1.07 | 1.06 ⚠ | 0.81 ⚠ |
| biped_light_loose | 0.00 | 0.00 | 0.66 ⚠ | 0.55 ⚠ | 0.00 ⚠ |
| biped_light_floating | 0.00 ⚠ | 0.00 | 0.69 ⚠ | 0.56 ⚠ | 0.00 ⚠ |
| biped_light_holes | 0.00 | 0.00 | 0.59 | 0.47 ⚠ | 0.00 ⚠ |
| body_male_neckcut | 0.86 | 0.86 | 1.07 | 1.06 ⚠ | 0.81 ⚠ |
| biped_heavy_dressed | 0.00 | 0.00 | 0.92 | 0.81 ⚠ | 0.00 ⚠ |
| body_male_shell_sep | 0.86 | 0.86 | 1.06 | 1.05 ⚠ | 0.82 ⚠ |
| body_male_shell_joined | 0.86 | 0.86 | 1.06 | 1.05 ⚠ | 0.82 ⚠ |
| biped_light_legs_together | 0.00 | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| biped_light_arm_on_torso | 0.00 | 0.00 | 3.14 | 1.54 ⚠ | 0.50 ⚠ |
| biped_heavy_dense200k | 0.00 | 0.00 | 0.43 | 0.36 ⚠ | 0.00 ⚠ |
| biped_heavy_dense500k | ❌ | 0.00 | 0.43 | 0.36 ⚠ | 0.00 ⚠ |
| biped_light_far8 | 0.42 | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| biped_light_far100 | ❌ | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| body_male_far8 | 0.92 | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| body_male_far100 | 49.97 | 0.86 | 1.08 | 1.06 ⚠ | 0.81 ⚠ |
| hand_far8 | - | - | - | - ⚠ | - ⚠ |
| hand_far100 | - | - | - | - ⚠ | - ⚠ |
| hand_nudged | - | - | - | - ⚠ | - ⚠ |
| biped_light_nudged | 0.00 | 0.00 | 0.68 | 0.55 ⚠ | 0.00 ⚠ |
| hand_turned | - | - | - | - ⚠ | - ⚠ |
| hand_closed | - | - | - | - ⚠ | - ⚠ |
| female_legs_touch | 0.11 | 0.11 | 0.40 | 0.35 ⚠ | 0.12 ⚠ |
| heavy_arm_touch | 0.00 | 0.00 | 7.60 | 3.60 ⚠ | 0.85 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | - | - | - | - ⚠ | - ⚠ |
| hand_off2 | - | - | - | - ⚠ | - ⚠ |
| hand_off5 | - | - | - | - ⚠ | - ⚠ |
| female_turn7_up | 0.11 | 0.11 | 0.39 | 0.34 ⚠ | 0.12 ⚠ |
| female_turn7_tilt | 0.11 | 0.11 | 0.39 | 0.34 ⚠ | 0.12 ⚠ |
| female_turn30_up | 0.11 | 0.11 | 0.37 | 0.33 ⚠ | 0.12 ⚠ |
| female_turn30_tilt | 0.11 | 0.11 | 0.38 | 0.33 ⚠ | 0.12 ⚠ |
| male_objscale | 0.86 | 0.86 | 1.08 | 1.05 ⚠ | 0.81 ⚠ |
| heavy_flipped | 6.15 | 6.15 | 0.40 | 0.33 ⚠ | 0.00 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 0.11 | 0.11 | 4.74 | 4.71 ⚠ | 4.69 ⚠ |

### Arm weight on the torso, mean (%) — ⛔ DO NOT DECIDE ON THIS

A joined pair: blend width.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.30 | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| biped_heavy | 0.90 | 0.90 | 1.03 | 0.87 ⚠ | 0.47 ⚠ |
| body_male_realistic | 0.62 | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| body_female_stylized | 0.51 | 0.51 | 0.61 | 0.34 ⚠ | 0.19 ⚠ |
| hand_realistic | - | - | - | - ⚠ | - ⚠ |
| foot_realistic | - | - | - | - ⚠ | - ⚠ |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| biped_light_huge | 0.30 | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| body_male_tiny | ❌ | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| body_male_huge | 0.62 | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| body_male_eyes | 0.62 | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| body_male_face | 0.74 | 0.74 | 1.67 | 1.53 ⚠ | 0.94 ⚠ |
| biped_light_loose | 0.21 | 0.21 | 0.43 ⚠ | 0.35 ⚠ | 0.23 ⚠ |
| biped_light_floating | 0.30 ⚠ | 0.84 | 0.41 ⚠ | 0.36 ⚠ | 0.21 ⚠ |
| biped_light_holes | 0.53 | 0.53 | 0.58 | 0.41 ⚠ | 0.19 ⚠ |
| body_male_neckcut | 0.62 | 0.62 | 1.34 | 1.23 ⚠ | 0.75 ⚠ |
| biped_heavy_dressed | 0.98 | 0.98 | 1.70 | 1.38 ⚠ | 0.84 ⚠ |
| body_male_shell_sep | 0.31 | 0.31 | 1.10 | 0.90 ⚠ | 0.52 ⚠ |
| body_male_shell_joined | 0.31 | 0.31 | 1.10 | 0.90 ⚠ | 0.52 ⚠ |
| biped_light_legs_together | 0.30 | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| biped_light_arm_on_torso | 0.96 | 0.96 | 4.46 | 1.36 ⚠ | 0.89 ⚠ |
| biped_heavy_dense200k | 0.97 | 0.97 | 1.09 | 0.87 ⚠ | 0.45 ⚠ |
| biped_heavy_dense500k | ❌ | 0.98 | 1.09 | 0.87 ⚠ | 0.45 ⚠ |
| biped_light_far8 | 0.54 | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| biped_light_far100 | ❌ | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| body_male_far8 | 0.67 | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| body_male_far100 | 0.00 | 0.61 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| hand_far8 | - | - | - | - ⚠ | - ⚠ |
| hand_far100 | - | - | - | - ⚠ | - ⚠ |
| hand_nudged | - | - | - | - ⚠ | - ⚠ |
| biped_light_nudged | 0.30 | 0.30 | 0.50 | 0.43 ⚠ | 0.25 ⚠ |
| hand_turned | - | - | - | - ⚠ | - ⚠ |
| hand_closed | - | - | - | - ⚠ | - ⚠ |
| female_legs_touch | 0.51 | 0.51 | 0.61 | 0.34 ⚠ | 0.19 ⚠ |
| heavy_arm_touch | 1.46 | 1.46 | 18.53 | 9.89 ⚠ | 9.03 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | - | - | - | - ⚠ | - ⚠ |
| hand_off2 | - | - | - | - ⚠ | - ⚠ |
| hand_off5 | - | - | - | - ⚠ | - ⚠ |
| female_turn7_up | 0.51 | 0.51 | 0.65 | 0.40 ⚠ | 0.21 ⚠ |
| female_turn7_tilt | 0.51 | 0.51 | 0.66 | 0.38 ⚠ | 0.20 ⚠ |
| female_turn30_up | 0.51 | 0.51 | 0.69 | 0.41 ⚠ | 0.21 ⚠ |
| female_turn30_tilt | 0.51 | 0.51 | 0.60 | 0.40 ⚠ | 0.19 ⚠ |
| male_objscale | 0.62 | 0.62 | 1.38 | 1.23 ⚠ | 0.77 ⚠ |
| heavy_flipped | 0.45 | 0.45 | 1.03 | 0.87 ⚠ | 0.47 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 0.51 | 0.51 | 5.25 | 5.11 ⚠ | 5.03 ⚠ |

### Limb follows its bone, middle limb — ⛔ DO NOT DECIDE ON THIS

Turns only the first bone of a limb.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.977 | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| biped_heavy | 0.980 | 0.980 | 0.958 | 0.953 ⚠ | 0.970 ⚠ |
| body_male_realistic | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| body_female_stylized | 0.956 | 0.956 | 0.867 | 0.923 ⚠ | 0.938 ⚠ |
| hand_realistic | 0.950 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| foot_realistic | 0.889 | 0.889 | 0.764 | 0.822 ⚠ | 0.822 ⚠ |
| quad_dog | 0.975 | 0.975 | 0.975 | 0.975 ⚠ | 0.975 ⚠ |
| wing_bird | 0.960 | 0.960 | 0.957 | 0.953 ⚠ | 0.976 ⚠ |
| head_stylized | 0.970 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| biped_light_tiny | ❌ | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| biped_light_huge | 0.977 | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| body_male_tiny | ❌ | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| body_male_huge | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| body_male_eyes | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| body_male_face | 0.980 | 0.980 | 0.936 | 0.960 ⚠ | 0.966 ⚠ |
| biped_light_loose | 0.977 | 0.977 | 0.938 ⚠ | 0.938 ⚠ | 0.977 ⚠ |
| biped_light_floating | 0.977 ⚠ | 0.977 | 0.939 ⚠ | 0.947 ⚠ | 0.969 ⚠ |
| biped_light_holes | 0.976 | 0.976 | 0.946 | 0.954 ⚠ | 0.969 ⚠ |
| body_male_neckcut | 0.974 | 0.974 | 0.964 | 0.960 ⚠ | 0.973 ⚠ |
| biped_heavy_dressed | 0.980 | 0.980 | 0.947 | 0.955 ⚠ | 0.970 ⚠ |
| body_male_shell_sep | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.962 ⚠ |
| body_male_shell_joined | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.962 ⚠ |
| biped_light_legs_together | 0.977 | 0.977 | 0.916 | 0.924 ⚠ | 0.962 ⚠ |
| biped_light_arm_on_torso | 0.977 | 0.977 | 0.987 | 0.949 ⚠ | 0.969 ⚠ |
| biped_heavy_dense200k | 0.976 | 0.976 | 0.949 | 0.948 ⚠ | 0.958 ⚠ |
| biped_heavy_dense500k | ❌ | 0.975 | 0.949 | 0.948 ⚠ | 0.958 ⚠ |
| biped_light_far8 | 1.000 | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| biped_light_far100 | ❌ | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| body_male_far8 | 0.628 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| body_male_far100 | 0.425 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| hand_far8 | 0.598 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| hand_far100 | 0.654 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| hand_nudged | 0.950 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| biped_light_nudged | 0.977 | 0.977 | 0.939 | 0.947 ⚠ | 0.969 ⚠ |
| hand_turned | 0.950 | 0.950 | 0.938 | 0.930 ⚠ | 0.956 ⚠ |
| hand_closed | 0.950 | 0.950 | 0.890 | 0.920 ⚠ | 0.923 ⚠ |
| female_legs_touch | 0.965 | 0.965 | 0.903 | 0.923 ⚠ | 0.949 ⚠ |
| heavy_arm_touch | 0.980 | 0.980 | 0.949 | 0.955 ⚠ | 0.970 ⚠ |
| head_off0p5 | 0.982 | 0.982 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| head_off2 | 0.982 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| head_off5 | 0.981 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| hand_off0p5 | 0.950 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| hand_off2 | 0.922 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| hand_off5 | 0.563 | 0.950 | 0.930 | 0.926 ⚠ | 0.940 ⚠ |
| female_turn7_up | 0.956 | 0.956 | 0.880 | 0.901 ⚠ | 0.956 ⚠ |
| female_turn7_tilt | 0.956 | 0.956 | 0.883 | 0.912 ⚠ | 0.938 ⚠ |
| female_turn30_up | 0.956 | 0.956 | 0.889 | 0.923 ⚠ | 0.956 ⚠ |
| female_turn30_tilt | 0.956 | 0.956 | 0.897 | 0.940 ⚠ | 0.947 ⚠ |
| male_objscale | 0.980 | 0.980 | 0.936 | 0.959 ⚠ | 0.973 ⚠ |
| heavy_flipped | 0.980 | 0.980 | 0.958 | 0.953 ⚠ | 0.970 ⚠ |
| dog_groups_other | 0.975 | 0.975 | 0.975 | 0.975 ⚠ | 0.975 ⚠ |
| female_groups_stale | 0.956 | 0.956 | 0.108 | 0.324 ⚠ | 0.460 ⚠ |

### Limb follows its bone, worst limb — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| biped_heavy | 0.944 | 0.944 | 0.907 | 0.925 ⚠ | 0.946 ⚠ |
| body_male_realistic | 0.881 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| body_female_stylized | 0.825 | 0.825 | 0.734 | 0.721 ⚠ | 0.753 ⚠ |
| hand_realistic | 0.888 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| foot_realistic | 0.791 | 0.791 | 0.682 | 0.659 ⚠ | 0.682 ⚠ |
| quad_dog | 0.960 | 0.960 | 0.960 | 0.960 ⚠ | 0.960 ⚠ |
| wing_bird | 0.844 | 0.844 | 0.935 | 0.931 ⚠ | 0.956 ⚠ |
| head_stylized | 0.970 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| biped_light_tiny | ❌ | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| biped_light_huge | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| body_male_tiny | ❌ | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| body_male_huge | 0.881 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| body_male_eyes | 0.881 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| body_male_face | 0.881 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| biped_light_loose | 0.967 | 0.967 | 0.899 ⚠ | 0.924 ⚠ | 0.949 ⚠ |
| biped_light_floating | 0.911 ⚠ | 0.911 | 0.899 ⚠ | 0.899 ⚠ | 0.899 ⚠ |
| biped_light_holes | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| body_male_neckcut | 0.820 | 0.820 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_heavy_dressed | 0.944 | 0.944 | 0.888 | 0.941 ⚠ | 0.944 ⚠ |
| body_male_shell_sep | 0.881 | 0.881 | 0.813 | 0.806 ⚠ | 0.858 ⚠ |
| body_male_shell_joined | 0.881 | 0.881 | 0.813 | 0.806 ⚠ | 0.858 ⚠ |
| biped_light_legs_together | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| biped_light_arm_on_torso | 0.911 | 0.911 | 0.911 | 0.899 ⚠ | 0.899 ⚠ |
| biped_heavy_dense200k | 0.942 | 0.942 | 0.904 | 0.926 ⚠ | 0.940 ⚠ |
| biped_heavy_dense500k | ❌ | 0.941 | 0.904 | 0.926 ⚠ | 0.939 ⚠ |
| biped_light_far8 | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| biped_light_far100 | ❌ | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| body_male_far8 | 0.000 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| body_male_far100 | 0.000 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| hand_far8 | 0.544 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| hand_far100 | 0.544 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| hand_nudged | 0.888 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| biped_light_nudged | 0.911 | 0.911 | 0.899 | 0.899 ⚠ | 0.899 ⚠ |
| hand_turned | 0.888 | 0.888 | 0.850 | 0.860 ⚠ | 0.888 ⚠ |
| hand_closed | 0.888 | 0.888 | 0.841 | 0.794 ⚠ | 0.879 ⚠ |
| female_legs_touch | 0.818 | 0.818 | 0.727 | 0.721 ⚠ | 0.760 ⚠ |
| heavy_arm_touch | 0.944 | 0.944 | 0.898 | 0.946 ⚠ | 0.951 ⚠ |
| head_off0p5 | 0.982 | 0.982 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| head_off2 | 0.982 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| head_off5 | 0.981 | 0.970 | 1.000 | 1.000 ⚠ | 0.973 ⚠ |
| hand_off0p5 | 0.888 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| hand_off2 | 0.841 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| hand_off5 | 0.542 | 0.888 | 0.841 | 0.804 ⚠ | 0.888 ⚠ |
| female_turn7_up | 0.825 | 0.825 | 0.734 | 0.727 ⚠ | 0.753 ⚠ |
| female_turn7_tilt | 0.825 | 0.825 | 0.740 | 0.734 ⚠ | 0.786 ⚠ |
| female_turn30_up | 0.825 | 0.825 | 0.740 | 0.734 ⚠ | 0.786 ⚠ |
| female_turn30_tilt | 0.825 | 0.825 | 0.740 | 0.734 ⚠ | 0.786 ⚠ |
| male_objscale | 0.881 | 0.881 | 0.821 | 0.828 ⚠ | 0.866 ⚠ |
| heavy_flipped | 0.468 | 0.468 | 0.907 | 0.925 ⚠ | 0.946 ⚠ |
| dog_groups_other | 0.960 | 0.960 | 0.960 | 0.960 ⚠ | 0.960 ⚠ |
| female_groups_stale | 0.825 | 0.825 | 0.026 | 0.054 ⚠ | 0.260 ⚠ |

### Rest of the body stays, worst limb — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 1.000 | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| biped_heavy | 0.999 | 0.999 | 0.965 | 0.998 ⚠ | 1.000 ⚠ |
| body_male_realistic | 0.997 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| body_female_stylized | 0.999 | 0.999 | 0.993 | 0.997 ⚠ | 1.000 ⚠ |
| hand_realistic | 0.889 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| foot_realistic | 0.935 | 0.935 | 0.589 | 0.633 ⚠ | 0.967 ⚠ |
| quad_dog | 0.994 | 0.994 | 0.996 | 0.996 ⚠ | 1.000 ⚠ |
| wing_bird | 0.998 | 0.998 | 0.998 | 1.000 ⚠ | 1.000 ⚠ |
| head_stylized | - | - | - | - ⚠ | - ⚠ |
| biped_light_tiny | ❌ | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_huge | 1.000 | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| body_male_tiny | ❌ | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| body_male_huge | 0.997 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| body_male_eyes | 0.997 | 0.997 | 0.992 | 0.994 ⚠ | 0.998 ⚠ |
| body_male_face | 0.997 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| biped_light_loose | 1.000 | 1.000 | 0.989 ⚠ | 0.999 ⚠ | 1.000 ⚠ |
| biped_light_floating | 1.000 ⚠ | 0.985 | 0.987 ⚠ | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_holes | 1.000 | 1.000 | 0.986 | 0.998 ⚠ | 1.000 ⚠ |
| body_male_neckcut | 0.995 | 0.995 | 0.989 | 0.992 ⚠ | 0.997 ⚠ |
| biped_heavy_dressed | 0.999 | 0.999 | 0.972 | 0.996 ⚠ | 0.999 ⚠ |
| body_male_shell_sep | 0.997 | 0.997 | 0.992 | 0.993 ⚠ | 0.998 ⚠ |
| body_male_shell_joined | 0.997 | 0.997 | 0.992 | 0.993 ⚠ | 0.998 ⚠ |
| biped_light_legs_together | 1.000 | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_arm_on_torso | 0.998 | 0.998 | 0.987 | 0.994 ⚠ | 0.996 ⚠ |
| biped_heavy_dense200k | 0.999 | 0.999 | 0.966 | 0.998 ⚠ | 1.000 ⚠ |
| biped_heavy_dense500k | ❌ | 0.999 | 0.966 | 0.998 ⚠ | 1.000 ⚠ |
| biped_light_far8 | 0.935 | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_far100 | ❌ | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| body_male_far8 | 0.960 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| body_male_far100 | 0.360 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| hand_far8 | 0.000 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| hand_far100 | 0.000 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| hand_nudged | 0.889 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| biped_light_nudged | 1.000 | 1.000 | 0.986 | 1.000 ⚠ | 1.000 ⚠ |
| hand_turned | 0.889 | 0.889 | 0.044 | 0.089 ⚠ | 0.822 ⚠ |
| hand_closed | 0.889 | 0.889 | 0.044 | 0.133 ⚠ | 0.844 ⚠ |
| female_legs_touch | 0.999 | 0.999 | 0.863 | 0.997 ⚠ | 0.999 ⚠ |
| heavy_arm_touch | 0.997 | 0.997 | 0.948 | 0.965 ⚠ | 0.978 ⚠ |
| head_off0p5 | - | - | - | - ⚠ | - ⚠ |
| head_off2 | - | - | - | - ⚠ | - ⚠ |
| head_off5 | - | - | - | - ⚠ | - ⚠ |
| hand_off0p5 | 0.889 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| hand_off2 | 0.889 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| hand_off5 | 0.022 | 0.889 | 0.044 | 0.044 ⚠ | 0.756 ⚠ |
| female_turn7_up | 0.999 | 0.999 | 0.992 | 0.997 ⚠ | 1.000 ⚠ |
| female_turn7_tilt | 0.999 | 0.999 | 0.991 | 0.996 ⚠ | 0.999 ⚠ |
| female_turn30_up | 0.999 | 0.999 | 0.991 | 0.997 ⚠ | 0.999 ⚠ |
| female_turn30_tilt | 0.999 | 0.999 | 0.992 | 0.997 ⚠ | 0.999 ⚠ |
| male_objscale | 0.997 | 0.997 | 0.991 | 0.993 ⚠ | 0.997 ⚠ |
| heavy_flipped | 0.964 | 0.964 | 0.965 | 0.998 ⚠ | 1.000 ⚠ |
| dog_groups_other | 0.994 | 0.994 | 0.996 | 0.996 ⚠ | 1.000 ⚠ |
| female_groups_stale | 0.999 | 0.999 | 0.670 | 0.670 ⚠ | 0.670 ⚠ |

### Edge stretch over all poses, 99th percentile (times) — ⛔ DO NOT DECIDE ON THIS

Misses hard edges on few edges.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 1.11 | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| biped_heavy | 1.15 | 1.15 | 1.14 | 1.17 ⚠ | 1.14 ⚠ |
| body_male_realistic | 1.09 | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| body_female_stylized | 1.11 | 1.11 | 1.11 | 1.11 ⚠ | 1.11 ⚠ |
| hand_realistic | 1.38 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| foot_realistic | 1.27 | 1.27 | 1.28 | 1.27 ⚠ | 1.33 ⚠ |
| quad_dog | 1.13 | 1.13 | 1.13 | 1.13 ⚠ | 1.14 ⚠ |
| wing_bird | 1.11 | 1.11 | 1.08 | 1.08 ⚠ | 1.07 ⚠ |
| head_stylized | 1.40 | 1.40 | 1.55 | 1.60 ⚠ | 1.56 ⚠ |
| biped_light_tiny | ❌ | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| biped_light_huge | 1.11 | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| body_male_tiny | ❌ | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| body_male_huge | 1.09 | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| body_male_eyes | 1.08 | 1.08 | 1.08 | 1.09 ⚠ | 1.07 ⚠ |
| body_male_face | 1.09 | 1.09 | 1.10 | 1.10 ⚠ | 1.08 ⚠ |
| biped_light_loose | 1.07 | 1.07 | 1.10 ⚠ | 1.10 ⚠ | 1.08 ⚠ |
| biped_light_floating | 1.11 ⚠ | 1.11 | 1.12 ⚠ | 1.12 ⚠ | 1.12 ⚠ |
| biped_light_holes | 1.09 | 1.09 | 1.11 | 1.10 ⚠ | 1.09 ⚠ |
| body_male_neckcut | 1.12 | 1.12 | 1.13 | 1.13 ⚠ | 1.12 ⚠ |
| biped_heavy_dressed | 1.15 | 1.15 | 1.17 | 1.17 ⚠ | 1.16 ⚠ |
| body_male_shell_sep | 1.10 | 1.10 | 1.13 | 1.13 ⚠ | 1.11 ⚠ |
| body_male_shell_joined | 1.08 | 1.08 | 1.13 | 1.13 ⚠ | 1.11 ⚠ |
| biped_light_legs_together | 1.11 | 1.11 | 1.14 | 1.12 ⚠ | 1.13 ⚠ |
| biped_light_arm_on_torso | 1.12 | 1.12 | 1.20 | 1.13 ⚠ | 1.16 ⚠ |
| biped_heavy_dense200k | 1.16 | 1.16 | 1.11 | 1.13 ⚠ | 1.13 ⚠ |
| biped_heavy_dense500k | ❌ | 1.16 | 1.11 | 1.12 ⚠ | 1.12 ⚠ |
| biped_light_far8 | 1.21 | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| biped_light_far100 | ❌ | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| body_male_far8 | 1.13 | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| body_male_far100 | 1.59 | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| hand_far8 | 1.71 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| hand_far100 | 1.68 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| hand_nudged | 1.38 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| biped_light_nudged | 1.11 | 1.11 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| hand_turned | 1.38 | 1.38 | 1.32 | 1.37 ⚠ | 1.41 ⚠ |
| hand_closed | 1.38 | 1.38 | 2.72 | 3.09 ⚠ | 3.10 ⚠ |
| female_legs_touch | 1.11 | 1.11 | 1.95 | 1.11 ⚠ | 1.10 ⚠ |
| heavy_arm_touch | 1.14 | 1.14 | 5.82 | 1.58 ⚠ | 1.54 ⚠ |
| head_off0p5 | 1.41 | 1.41 | 1.55 | 1.60 ⚠ | 1.56 ⚠ |
| head_off2 | 1.38 | 1.40 | 1.55 | 1.60 ⚠ | 1.56 ⚠ |
| head_off5 | 1.30 | 1.39 | 1.55 | 1.60 ⚠ | 1.56 ⚠ |
| hand_off0p5 | 1.38 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| hand_off2 | 1.40 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| hand_off5 | 1.78 | 1.38 | 1.32 | 1.36 ⚠ | 1.39 ⚠ |
| female_turn7_up | 1.11 | 1.11 | 1.11 | 1.11 ⚠ | 1.11 ⚠ |
| female_turn7_tilt | 1.11 | 1.11 | 1.11 | 1.11 ⚠ | 1.10 ⚠ |
| female_turn30_up | 1.11 | 1.11 | 1.11 | 1.12 ⚠ | 1.11 ⚠ |
| female_turn30_tilt | 1.11 | 1.11 | 1.11 | 1.11 ⚠ | 1.11 ⚠ |
| male_objscale | 1.09 | 1.09 | 1.10 | 1.10 ⚠ | 1.09 ⚠ |
| heavy_flipped | 1.17 | 1.17 | 1.14 | 1.17 ⚠ | 1.14 ⚠ |
| dog_groups_other | 1.13 | 1.13 | 1.13 | 1.13 ⚠ | 1.14 ⚠ |
| female_groups_stale | 1.11 | 1.11 | 112.97 | 112.97 ⚠ | 112.97 ⚠ |

### Edges stretched over 1.5 times (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.10 | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| biped_heavy | 0.14 | 0.14 | 0.13 | 0.18 ⚠ | 0.20 ⚠ |
| body_male_realistic | 0.09 | 0.09 | 0.14 | 0.16 ⚠ | 0.11 ⚠ |
| body_female_stylized | 0.11 | 0.11 | 0.14 | 0.16 ⚠ | 0.14 ⚠ |
| hand_realistic | 0.49 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| foot_realistic | 0.41 | 0.41 | 0.16 | 0.27 ⚠ | 0.58 ⚠ |
| quad_dog | 0.13 | 0.13 | 0.01 | 0.06 ⚠ | 0.18 ⚠ |
| wing_bird | 0.13 | 0.13 | 0.00 | 0.02 ⚠ | 0.10 ⚠ |
| head_stylized | 0.74 | 0.74 | 1.11 | 1.21 ⚠ | 1.12 ⚠ |
| biped_light_tiny | ❌ | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| biped_light_huge | 0.10 | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| body_male_tiny | ❌ | 0.09 | 0.14 | 0.16 ⚠ | 0.11 ⚠ |
| body_male_huge | 0.09 | 0.09 | 0.14 | 0.16 ⚠ | 0.11 ⚠ |
| body_male_eyes | 0.08 | 0.08 | 0.13 | 0.14 ⚠ | 0.10 ⚠ |
| body_male_face | 0.09 | 0.09 | 0.16 | 0.17 ⚠ | 0.12 ⚠ |
| biped_light_loose | 0.08 | 0.08 | 0.03 ⚠ | 0.05 ⚠ | 0.08 ⚠ |
| biped_light_floating | 0.09 ⚠ | 0.09 | 0.02 ⚠ | 0.02 ⚠ | 0.05 ⚠ |
| biped_light_holes | 0.08 | 0.08 | 0.02 | 0.03 ⚠ | 0.06 ⚠ |
| body_male_neckcut | 0.11 | 0.11 | 0.20 | 0.21 ⚠ | 0.13 ⚠ |
| biped_heavy_dressed | 0.16 | 0.16 | 0.20 | 0.24 ⚠ | 0.24 ⚠ |
| body_male_shell_sep | 0.08 | 0.08 | 0.26 | 0.26 ⚠ | 0.17 ⚠ |
| body_male_shell_joined | 0.08 | 0.08 | 0.26 | 0.26 ⚠ | 0.17 ⚠ |
| biped_light_legs_together | 0.11 | 0.11 | 0.09 | 0.07 ⚠ | 0.13 ⚠ |
| biped_light_arm_on_torso | 0.11 | 0.11 | 0.46 | 0.25 ⚠ | 0.26 ⚠ |
| biped_heavy_dense200k | 0.14 | 0.14 | 0.21 | 0.37 ⚠ | 0.33 ⚠ |
| biped_heavy_dense500k | ❌ | 0.14 | 0.20 | 0.37 ⚠ | 0.34 ⚠ |
| biped_light_far8 | 0.22 | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| biped_light_far100 | ❌ | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| body_male_far8 | 0.14 | 0.09 | 0.15 | 0.16 ⚠ | 0.11 ⚠ |
| body_male_far100 | 1.25 | 0.09 | 0.15 | 0.16 ⚠ | 0.11 ⚠ |
| hand_far8 | 2.23 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| hand_far100 | 1.74 | 0.49 | 0.31 | 0.47 ⚠ | 0.61 ⚠ |
| hand_nudged | 0.49 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| biped_light_nudged | 0.10 | 0.10 | 0.02 | 0.02 ⚠ | 0.05 ⚠ |
| hand_turned | 0.49 | 0.49 | 0.36 | 0.54 ⚠ | 0.61 ⚠ |
| hand_closed | 0.52 | 0.52 | 3.02 | 2.88 ⚠ | 2.46 ⚠ |
| female_legs_touch | 0.10 | 0.10 | 1.66 | 0.16 ⚠ | 0.15 ⚠ |
| heavy_arm_touch | 0.13 | 0.13 | 4.45 | 1.12 ⚠ | 1.04 ⚠ |
| head_off0p5 | 0.79 | 0.79 | 1.11 | 1.21 ⚠ | 1.12 ⚠ |
| head_off2 | 0.64 | 0.73 | 1.11 | 1.21 ⚠ | 1.12 ⚠ |
| head_off5 | 0.35 | 0.73 | 1.11 | 1.21 ⚠ | 1.12 ⚠ |
| hand_off0p5 | 0.49 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| hand_off2 | 0.57 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| hand_off5 | 2.59 | 0.49 | 0.31 | 0.45 ⚠ | 0.62 ⚠ |
| female_turn7_up | 0.11 | 0.11 | 0.14 | 0.15 ⚠ | 0.15 ⚠ |
| female_turn7_tilt | 0.11 | 0.11 | 0.13 | 0.15 ⚠ | 0.15 ⚠ |
| female_turn30_up | 0.11 | 0.11 | 0.14 | 0.16 ⚠ | 0.14 ⚠ |
| female_turn30_tilt | 0.11 | 0.11 | 0.14 | 0.16 ⚠ | 0.14 ⚠ |
| male_objscale | 0.09 | 0.09 | 0.14 | 0.16 ⚠ | 0.11 ⚠ |
| heavy_flipped | 0.16 | 0.16 | 0.13 | 0.18 ⚠ | 0.20 ⚠ |
| dog_groups_other | 0.13 | 0.13 | 0.01 | 0.06 ⚠ | 0.18 ⚠ |
| female_groups_stale | 0.11 | 0.11 | 29.04 | 29.05 ⚠ | 29.00 ⚠ |

### Edges squashed under half (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.14 | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| biped_heavy | 0.13 | 0.13 | 0.09 | 0.11 ⚠ | 0.11 ⚠ |
| body_male_realistic | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_female_stylized | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.08 ⚠ |
| hand_realistic | 0.57 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| foot_realistic | 0.30 | 0.30 | 0.07 | 0.08 ⚠ | 0.13 ⚠ |
| quad_dog | 0.03 | 0.03 | 0.04 | 0.05 ⚠ | 0.03 ⚠ |
| wing_bird | 0.15 | 0.15 | 0.12 | 0.13 ⚠ | 0.10 ⚠ |
| head_stylized | 0.19 | 0.19 | 0.11 | 0.13 ⚠ | 0.14 ⚠ |
| biped_light_tiny | ❌ | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| biped_light_huge | 0.14 | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| body_male_tiny | ❌ | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_huge | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_eyes | 0.06 | 0.06 | 0.05 | 0.06 ⚠ | 0.07 ⚠ |
| body_male_face | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| biped_light_loose | 0.11 | 0.11 | 0.10 ⚠ | 0.12 ⚠ | 0.11 ⚠ |
| biped_light_floating | 0.14 ⚠ | 0.14 | 0.10 ⚠ | 0.10 ⚠ | 0.08 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 0.10 | 0.08 ⚠ | 0.09 ⚠ |
| body_male_neckcut | 0.09 | 0.09 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| biped_heavy_dressed | 0.12 | 0.12 | 0.10 | 0.14 ⚠ | 0.14 ⚠ |
| body_male_shell_sep | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| body_male_shell_joined | 0.06 | 0.06 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| biped_light_legs_together | 0.13 | 0.13 | 0.11 | 0.10 ⚠ | 0.10 ⚠ |
| biped_light_arm_on_torso | 0.08 | 0.08 | 0.11 | 0.07 ⚠ | 0.05 ⚠ |
| biped_heavy_dense200k | 0.12 | 0.12 | 0.08 | 0.07 ⚠ | 0.08 ⚠ |
| biped_heavy_dense500k | ❌ | 0.12 | 0.07 | 0.06 ⚠ | 0.07 ⚠ |
| biped_light_far8 | 0.10 | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| biped_light_far100 | ❌ | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| body_male_far8 | 0.15 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_far100 | 0.18 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| hand_far8 | 4.05 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| hand_far100 | 6.22 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| hand_nudged | 0.57 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| biped_light_nudged | 0.14 | 0.14 | 0.10 | 0.10 ⚠ | 0.09 ⚠ |
| hand_turned | 0.57 | 0.57 | 0.25 | 0.36 ⚠ | 0.44 ⚠ |
| hand_closed | 0.60 | 0.60 | 1.01 | 0.53 ⚠ | 0.52 ⚠ |
| female_legs_touch | 0.07 | 0.07 | 0.10 | 0.07 ⚠ | 0.08 ⚠ |
| heavy_arm_touch | 0.13 | 0.13 | 0.27 | 0.17 ⚠ | 0.17 ⚠ |
| head_off0p5 | 0.18 | 0.18 | 0.11 | 0.13 ⚠ | 0.14 ⚠ |
| head_off2 | 0.15 | 0.19 | 0.11 | 0.13 ⚠ | 0.14 ⚠ |
| head_off5 | 0.13 | 0.19 | 0.11 | 0.13 ⚠ | 0.14 ⚠ |
| hand_off0p5 | 0.57 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| hand_off2 | 0.33 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| hand_off5 | 3.43 | 0.57 | 0.14 | 0.32 ⚠ | 0.36 ⚠ |
| female_turn7_up | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.08 ⚠ |
| female_turn7_tilt | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.08 ⚠ |
| female_turn30_up | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.08 ⚠ |
| female_turn30_tilt | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.08 ⚠ |
| male_objscale | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| heavy_flipped | 0.12 | 0.12 | 0.09 | 0.11 ⚠ | 0.11 ⚠ |
| dog_groups_other | 0.03 | 0.03 | 0.04 | 0.05 ⚠ | 0.03 ⚠ |
| female_groups_stale | 0.07 | 0.07 | 0.13 | 0.13 ⚠ | 0.13 ⚠ |

### Weight change along the surface, mean — ⛔ DO NOT DECIDE ON THIS

Cannot tell a hard edge from a soft one.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.059 | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| biped_heavy | 0.218 | 0.218 | 0.203 | 0.246 ⚠ | 0.260 ⚠ |
| body_male_realistic | 0.088 | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| body_female_stylized | 0.099 | 0.099 | 0.083 | 0.096 ⚠ | 0.109 ⚠ |
| hand_realistic | 0.045 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| foot_realistic | 0.020 | 0.020 | 0.021 | 0.021 ⚠ | 0.022 ⚠ |
| quad_dog | 0.058 | 0.058 | 0.038 | 0.048 ⚠ | 0.058 ⚠ |
| wing_bird | 0.043 | 0.043 | 0.032 | 0.038 ⚠ | 0.045 ⚠ |
| head_stylized | 0.103 | 0.103 | 0.098 | 0.103 ⚠ | 0.112 ⚠ |
| biped_light_tiny | ❌ | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| biped_light_huge | 0.059 | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| body_male_tiny | ❌ | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| body_male_huge | 0.088 | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| body_male_eyes | 0.080 | 0.080 | 0.066 | 0.078 ⚠ | 0.085 ⚠ |
| body_male_face | 0.308 | 0.308 | 0.291 | 0.347 ⚠ | 0.361 ⚠ |
| biped_light_loose | 0.047 | 0.047 | 0.033 ⚠ | 0.036 ⚠ | 0.044 ⚠ |
| biped_light_floating | 0.059 ⚠ | 0.058 | 0.039 ⚠ | 0.043 ⚠ | 0.053 ⚠ |
| biped_light_holes | 0.057 | 0.057 | 0.038 | 0.042 ⚠ | 0.053 ⚠ |
| body_male_neckcut | 0.111 | 0.111 | 0.094 | 0.112 ⚠ | 0.129 ⚠ |
| biped_heavy_dressed | 0.171 | 0.171 | 0.176 | 0.193 ⚠ | 0.207 ⚠ |
| body_male_shell_sep | 0.086 | 0.086 | 0.072 | 0.086 ⚠ | 0.093 ⚠ |
| body_male_shell_joined | 0.080 | 0.080 | 0.072 | 0.086 ⚠ | 0.093 ⚠ |
| biped_light_legs_together | 0.059 | 0.059 | 0.040 | 0.043 ⚠ | 0.054 ⚠ |
| biped_light_arm_on_torso | 0.060 | 0.060 | 0.042 | 0.045 ⚠ | 0.055 ⚠ |
| biped_heavy_dense200k | 0.211 | 0.211 | 0.217 | 0.290 ⚠ | 0.309 ⚠ |
| biped_heavy_dense500k | ❌ | 0.211 | 0.221 | 0.295 ⚠ | 0.313 ⚠ |
| biped_light_far8 | 0.045 | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| biped_light_far100 | ❌ | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| body_male_far8 | 0.051 | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| body_male_far100 | 0.011 | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| hand_far8 | 0.015 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| hand_far100 | 0.011 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| hand_nudged | 0.045 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| biped_light_nudged | 0.059 | 0.059 | 0.039 | 0.043 ⚠ | 0.054 ⚠ |
| hand_turned | 0.045 | 0.045 | 0.037 | 0.043 ⚠ | 0.048 ⚠ |
| hand_closed | 0.045 | 0.045 | 0.046 | 0.053 ⚠ | 0.058 ⚠ |
| female_legs_touch | 0.098 | 0.098 | 0.088 | 0.095 ⚠ | 0.107 ⚠ |
| heavy_arm_touch | 0.220 | 0.220 | 0.218 | 0.250 ⚠ | 0.264 ⚠ |
| head_off0p5 | 0.097 | 0.097 | 0.098 | 0.103 ⚠ | 0.112 ⚠ |
| head_off2 | 0.070 | 0.102 | 0.098 | 0.103 ⚠ | 0.112 ⚠ |
| head_off5 | 0.047 | 0.101 | 0.098 | 0.103 ⚠ | 0.112 ⚠ |
| hand_off0p5 | 0.045 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| hand_off2 | 0.045 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| hand_off5 | 0.017 | 0.045 | 0.038 | 0.044 ⚠ | 0.049 ⚠ |
| female_turn7_up | 0.099 | 0.099 | 0.083 | 0.095 ⚠ | 0.109 ⚠ |
| female_turn7_tilt | 0.099 | 0.099 | 0.085 | 0.098 ⚠ | 0.111 ⚠ |
| female_turn30_up | 0.099 | 0.099 | 0.083 | 0.095 ⚠ | 0.109 ⚠ |
| female_turn30_tilt | 0.098 | 0.098 | 0.085 | 0.097 ⚠ | 0.110 ⚠ |
| male_objscale | 0.088 | 0.088 | 0.072 | 0.085 ⚠ | 0.094 ⚠ |
| heavy_flipped | 0.215 | 0.215 | 0.203 | 0.246 ⚠ | 0.260 ⚠ |
| dog_groups_other | 0.058 | 0.058 | 0.038 | 0.048 ⚠ | 0.058 ⚠ |
| female_groups_stale | 0.099 | 0.099 | 1.060 | 1.067 ⚠ | 1.078 ⚠ |

### Weight change along the surface, 99th percentile — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0.367 | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| biped_heavy | 2.164 | 2.164 | 0.920 | 2.351 ⚠ | 2.787 ⚠ |
| body_male_realistic | 1.052 | 1.052 | 0.634 | 0.913 ⚠ | 1.193 ⚠ |
| body_female_stylized | 0.987 | 0.987 | 0.639 | 0.903 ⚠ | 1.278 ⚠ |
| hand_realistic | 0.256 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| foot_realistic | 0.198 | 0.198 | 0.131 | 0.240 ⚠ | 0.306 ⚠ |
| quad_dog | 0.305 | 0.305 | 0.127 | 0.191 ⚠ | 0.273 ⚠ |
| wing_bird | 0.380 | 0.380 | 0.165 | 0.242 ⚠ | 0.348 ⚠ |
| head_stylized | 0.546 | 0.546 | 0.473 | 0.627 ⚠ | 0.723 ⚠ |
| biped_light_tiny | ❌ | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| biped_light_huge | 0.367 | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| body_male_tiny | ❌ | 1.052 | 0.634 | 0.913 ⚠ | 1.193 ⚠ |
| body_male_huge | 1.052 | 1.052 | 0.634 | 0.913 ⚠ | 1.193 ⚠ |
| body_male_eyes | 1.033 | 1.033 | 0.624 | 0.883 ⚠ | 1.130 ⚠ |
| body_male_face | 2.480 | 2.480 | 2.081 | 3.643 ⚠ | 3.962 ⚠ |
| biped_light_loose | 0.363 | 0.363 | 0.183 ⚠ | 0.225 ⚠ | 0.308 ⚠ |
| biped_light_floating | 0.367 ⚠ | 0.365 | 0.189 ⚠ | 0.218 ⚠ | 0.295 ⚠ |
| biped_light_holes | 0.365 | 0.365 | 0.193 | 0.224 ⚠ | 0.302 ⚠ |
| body_male_neckcut | 1.206 | 1.206 | 0.671 | 0.988 ⚠ | 1.405 ⚠ |
| biped_heavy_dressed | 1.934 | 1.934 | 0.997 | 2.337 ⚠ | 2.638 ⚠ |
| body_male_shell_sep | 1.030 | 1.030 | 0.617 | 0.886 ⚠ | 1.143 ⚠ |
| body_male_shell_joined | 1.030 | 1.030 | 0.617 | 0.886 ⚠ | 1.143 ⚠ |
| biped_light_legs_together | 0.367 | 0.367 | 0.194 | 0.223 ⚠ | 0.311 ⚠ |
| biped_light_arm_on_torso | 0.375 | 0.375 | 0.197 | 0.220 ⚠ | 0.302 ⚠ |
| biped_heavy_dense200k | 2.113 | 2.113 | 1.278 | 6.173 ⚠ | 6.126 ⚠ |
| biped_heavy_dense500k | ❌ | 2.106 | 1.399 | 5.967 ⚠ | 5.402 ⚠ |
| biped_light_far8 | 0.257 | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| biped_light_far100 | ❌ | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| body_male_far8 | 0.251 | 1.052 | 0.634 | 0.913 ⚠ | 1.193 ⚠ |
| body_male_far100 | 0.150 | 1.051 | 0.634 | 0.911 ⚠ | 1.193 ⚠ |
| hand_far8 | 0.049 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| hand_far100 | 0.057 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| hand_nudged | 0.256 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| biped_light_nudged | 0.367 | 0.367 | 0.194 | 0.223 ⚠ | 0.302 ⚠ |
| hand_turned | 0.256 | 0.256 | 0.135 | 0.212 ⚠ | 0.295 ⚠ |
| hand_closed | 0.257 | 0.257 | 0.145 | 0.262 ⚠ | 0.326 ⚠ |
| female_legs_touch | 1.031 | 1.031 | 0.656 | 0.943 ⚠ | 1.240 ⚠ |
| heavy_arm_touch | 2.164 | 2.164 | 0.997 | 2.451 ⚠ | 2.976 ⚠ |
| head_off0p5 | 0.444 | 0.444 | 0.473 | 0.627 ⚠ | 0.723 ⚠ |
| head_off2 | 0.235 | 0.535 | 0.473 | 0.627 ⚠ | 0.723 ⚠ |
| head_off5 | 0.196 | 0.540 | 0.473 | 0.627 ⚠ | 0.723 ⚠ |
| hand_off0p5 | 0.256 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| hand_off2 | 0.194 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| hand_off5 | 0.054 | 0.256 | 0.135 | 0.215 ⚠ | 0.281 ⚠ |
| female_turn7_up | 0.987 | 0.987 | 0.637 | 0.905 ⚠ | 1.192 ⚠ |
| female_turn7_tilt | 0.987 | 0.987 | 0.647 | 1.008 ⚠ | 1.305 ⚠ |
| female_turn30_up | 0.987 | 0.987 | 0.621 | 0.914 ⚠ | 1.241 ⚠ |
| female_turn30_tilt | 0.987 | 0.987 | 0.648 | 0.958 ⚠ | 1.272 ⚠ |
| male_objscale | 1.052 | 1.052 | 0.634 | 0.913 ⚠ | 1.193 ⚠ |
| heavy_flipped | 2.164 | 2.164 | 0.920 | 2.351 ⚠ | 2.787 ⚠ |
| dog_groups_other | 0.305 | 0.305 | 0.127 | 0.191 ⚠ | 0.273 ⚠ |
| female_groups_stale | 0.987 | 0.987 | 3.534 | 3.574 ⚠ | 3.600 ⚠ |

### Bones per point, average — ⛔ DO NOT DECIDE ON THIS

Counted above 0.001.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 2.24 | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| biped_heavy | 2.21 | 2.21 | 3.72 | 3.19 ⚠ | 2.40 ⚠ |
| body_male_realistic | 2.59 | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| body_female_stylized | 2.30 | 2.30 | 3.77 | 3.66 ⚠ | 2.54 ⚠ |
| hand_realistic | 2.32 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| foot_realistic | 1.90 | 1.90 | 3.34 | 2.92 ⚠ | 2.08 ⚠ |
| quad_dog | 2.47 | 2.47 | 3.63 | 3.36 ⚠ | 2.63 ⚠ |
| wing_bird | 2.31 | 2.31 | 3.13 | 2.83 ⚠ | 2.20 ⚠ |
| head_stylized | 4.46 | 4.46 | 3.89 | 3.83 ⚠ | 3.58 ⚠ |
| biped_light_tiny | ❌ | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| biped_light_huge | 2.24 | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| body_male_tiny | ❌ | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| body_male_huge | 2.59 | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| body_male_eyes | 2.54 | 2.54 | 3.72 | 3.61 ⚠ | 3.08 ⚠ |
| body_male_face | 3.18 | 3.18 | 3.64 | 3.43 ⚠ | 2.81 ⚠ |
| biped_light_loose | 2.20 | 2.20 | 3.53 ⚠ | 3.47 ⚠ | 2.37 ⚠ |
| biped_light_floating | 2.24 ⚠ | 2.31 | 3.43 ⚠ | 3.30 ⚠ | 2.38 ⚠ |
| biped_light_holes | 2.20 | 2.20 | 3.40 | 3.27 ⚠ | 2.30 ⚠ |
| body_male_neckcut | 2.41 | 2.41 | 3.56 | 3.42 ⚠ | 2.71 ⚠ |
| biped_heavy_dressed | 2.28 | 2.28 | 3.79 | 3.41 ⚠ | 2.56 ⚠ |
| body_male_shell_sep | 2.72 | 2.72 | 3.71 | 3.62 ⚠ | 3.07 ⚠ |
| body_male_shell_joined | 2.76 | 2.76 | 3.71 | 3.62 ⚠ | 3.07 ⚠ |
| biped_light_legs_together | 2.24 | 2.24 | 3.41 | 3.28 ⚠ | 2.34 ⚠ |
| biped_light_arm_on_torso | 2.23 | 2.23 | 3.41 | 3.27 ⚠ | 2.34 ⚠ |
| biped_heavy_dense200k | 2.22 | 2.22 | 3.73 | 3.21 ⚠ | 2.40 ⚠ |
| biped_heavy_dense500k | ❌ | 2.22 | 3.73 | 3.21 ⚠ | 2.40 ⚠ |
| biped_light_far8 | 2.98 | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| biped_light_far100 | ❌ | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| body_male_far8 | 3.53 | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| body_male_far100 | 6.95 | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| hand_far8 | 7.34 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| hand_far100 | 5.82 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| hand_nudged | 2.32 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| biped_light_nudged | 2.24 | 2.24 | 3.41 | 3.28 ⚠ | 2.33 ⚠ |
| hand_turned | 2.32 | 2.32 | 3.53 | 3.30 ⚠ | 2.53 ⚠ |
| hand_closed | 2.33 | 2.33 | 3.83 | 3.58 ⚠ | 2.66 ⚠ |
| female_legs_touch | 2.30 | 2.30 | 3.93 | 3.63 ⚠ | 2.51 ⚠ |
| heavy_arm_touch | 2.22 | 2.22 | 3.74 | 3.17 ⚠ | 2.37 ⚠ |
| head_off0p5 | 4.76 | 4.76 | 3.89 | 3.83 ⚠ | 3.58 ⚠ |
| head_off2 | 6.10 | 4.42 | 3.89 | 3.83 ⚠ | 3.58 ⚠ |
| head_off5 | 7.23 | 4.42 | 3.89 | 3.83 ⚠ | 3.58 ⚠ |
| hand_off0p5 | 2.32 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| hand_off2 | 2.98 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| hand_off5 | 7.27 | 2.32 | 3.57 | 3.35 ⚠ | 2.58 ⚠ |
| female_turn7_up | 2.30 | 2.30 | 3.78 | 3.66 ⚠ | 2.55 ⚠ |
| female_turn7_tilt | 2.30 | 2.30 | 3.77 | 3.63 ⚠ | 2.47 ⚠ |
| female_turn30_up | 2.30 | 2.30 | 3.77 | 3.64 ⚠ | 2.54 ⚠ |
| female_turn30_tilt | 2.30 | 2.30 | 3.75 | 3.61 ⚠ | 2.45 ⚠ |
| male_objscale | 2.59 | 2.59 | 3.69 | 3.57 ⚠ | 2.98 ⚠ |
| heavy_flipped | 2.49 | 2.49 | 3.72 | 3.19 ⚠ | 2.40 ⚠ |
| dog_groups_other | 2.47 | 2.47 | 3.63 | 3.36 ⚠ | 2.63 ⚠ |
| female_groups_stale | 2.30 | 2.30 | 4.72 | 4.61 ⚠ | 3.51 ⚠ |

### Bones per point, maximum — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| biped_heavy | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_realistic | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_female_stylized | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_realistic | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| foot_realistic | 5 | 5 | 4 | 4 ⚠ | 4 ⚠ |
| quad_dog | 8 | 8 | 4 | 4 ⚠ | 4 ⚠ |
| wing_bird | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| head_stylized | 13 | 13 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_tiny | ❌ | 6 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_huge | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_tiny | ❌ | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_huge | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_eyes | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_face | 16 | 16 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_loose | 6 | 6 | 4 ⚠ | 4 ⚠ | 4 ⚠ |
| biped_light_floating | 6 ⚠ | 6 | 4 ⚠ | 4 ⚠ | 4 ⚠ |
| biped_light_holes | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_neckcut | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| biped_heavy_dressed | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_shell_sep | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_shell_joined | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_legs_together | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_arm_on_torso | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| biped_heavy_dense200k | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| biped_heavy_dense500k | ❌ | 7 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_far8 | 7 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_far100 | ❌ | 6 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_far8 | 9 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| body_male_far100 | 12 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_far8 | 9 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_far100 | 6 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_nudged | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| biped_light_nudged | 6 | 6 | 4 | 4 ⚠ | 4 ⚠ |
| hand_turned | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_closed | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| female_legs_touch | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| heavy_arm_touch | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| head_off0p5 | 14 | 14 | 4 | 4 ⚠ | 4 ⚠ |
| head_off2 | 14 | 12 | 4 | 4 ⚠ | 4 ⚠ |
| head_off5 | 19 | 12 | 4 | 4 ⚠ | 4 ⚠ |
| hand_off0p5 | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_off2 | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| hand_off5 | 10 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| female_turn7_up | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| female_turn7_tilt | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| female_turn30_up | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| female_turn30_tilt | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| male_objscale | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| heavy_flipped | 7 | 7 | 4 | 4 ⚠ | 4 ⚠ |
| dog_groups_other | 8 | 8 | 4 | 4 ⚠ | 4 ⚠ |
| female_groups_stale | 7 | 7 | 5 | 5 ⚠ | 5 ⚠ |

### Points whose weights do not add up to 1 — ⛔ DO NOT DECIDE ON THIS

Blender evens this out while posing.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 305 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy | 2288 | 2288 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_realistic | 7225 | 7225 | 0 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 7681 | 7681 | 0 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 584 | 584 | 0 | 0 ⚠ | 0 ⚠ |
| foot_realistic | 629 | 629 | 0 | 0 ⚠ | 0 ⚠ |
| quad_dog | 356 | 356 | 0 | 0 ⚠ | 0 ⚠ |
| wing_bird | 333 | 333 | 0 | 0 ⚠ | 0 ⚠ |
| head_stylized | 3915 | 3915 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_tiny | ❌ | 305 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_huge | 305 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_tiny | ❌ | 7227 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_huge | 7224 | 7224 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_eyes | 7225 | 7225 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_face | 7224 | 7224 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 305 | 305 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 305 ⚠ | 305 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 285 | 285 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 4105 | 4105 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 3310 | 3310 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 8488 | 8488 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 8194 | 8194 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 305 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_arm_on_torso | 305 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense200k | 103955 | 103917 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense500k | ❌ | 255666 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far8 | 510 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far100 | ❌ | 305 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far8 | 9075 | 7224 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 10577 | 7224 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 485 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far100 | 147 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| hand_nudged | 584 | 584 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_nudged | 305 | 305 | 0 | 0 ⚠ | 0 ⚠ |
| hand_turned | 582 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| hand_closed | 575 | 575 | 0 | 0 ⚠ | 0 ⚠ |
| female_legs_touch | 7657 | 7657 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 2214 | 2214 | 0 | 0 ⚠ | 0 ⚠ |
| head_off0p5 | 4070 | 4070 | 0 | 0 ⚠ | 0 ⚠ |
| head_off2 | 4114 | 3900 | 0 | 0 ⚠ | 0 ⚠ |
| head_off5 | 4114 | 3898 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off0p5 | 582 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off2 | 710 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off5 | 773 | 582 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_up | 7681 | 7681 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_tilt | 7677 | 7677 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 7681 | 7681 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_tilt | 7672 | 7672 | 0 | 0 ⚠ | 0 ⚠ |
| male_objscale | 7225 | 7225 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_flipped | 2488 | 2488 | 0 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 356 | 356 | 0 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 7681 | 7681 | 11871 | 11898 ⚠ | 12094 ⚠ |

### Negative weights — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| foot_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| quad_dog | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| wing_bird | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_tiny | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_huge | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_tiny | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_huge | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_eyes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_face | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 0 | 0 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 0 ⚠ | 0 | 0 ⚠ | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_arm_on_torso | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense200k | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dense500k | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far8 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_far100 | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far8 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far100 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_nudged | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_nudged | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_turned | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_closed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_legs_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off0p5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off2 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_off5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off0p5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off2 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_off5 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_up | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn7_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| male_objscale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_flipped | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |

### Peak extra memory of the method (MB) — ⛔ DO NOT DECIDE ON THIS

Only the dense cases show it; 0 or - = too small to see.

| case | native_auto | repaired_centre | volume_default | volume_centre | volume_centre_sharp2 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 365 | 326 ⚠ | 324 ⚠ |
| biped_heavy | 14 | 14 | 696 | 609 ⚠ | 609 ⚠ |
| body_male_realistic | 19 | 13 | 794 | 852 ⚠ | 870 ⚠ |
| body_female_stylized | 38 | 41 | 667 | 611 ⚠ | 612 ⚠ |
| hand_realistic | 0 | - | 8 | 46 ⚠ | 46 ⚠ |
| foot_realistic | 0 | 0 | 19 | 14 ⚠ | 16 ⚠ |
| quad_dog | 1 | 1 | 82 | 75 ⚠ | 75 ⚠ |
| wing_bird | 1 | 1 | 374 | 374 ⚠ | 374 ⚠ |
| head_stylized | 19 | 19 | 1642 | 1810 ⚠ | 1812 ⚠ |
| biped_light_tiny | 0 | 1 | 361 | 320 ⚠ | 320 ⚠ |
| biped_light_huge | 0 | 0 | 361 | 320 ⚠ | 320 ⚠ |
| body_male_tiny | 0 | 19 | 782 | 825 ⚠ | 788 ⚠ |
| body_male_huge | 19 | 19 | 791 | 829 ⚠ | 865 ⚠ |
| body_male_eyes | 19 | 19 | 775 | 809 ⚠ | 806 ⚠ |
| body_male_face | 19 | 17 | 907 | 932 ⚠ | 936 ⚠ |
| biped_light_loose | 0 | 0 | 611 ⚠ | 512 ⚠ | 512 ⚠ |
| biped_light_floating | 0 ⚠ | 0 | 364 ⚠ | 323 ⚠ | 323 ⚠ |
| biped_light_holes | 0 | 0 | 339 | 301 ⚠ | 301 ⚠ |
| body_male_neckcut | 10 | 10 | 1210 | 1185 ⚠ | 1149 ⚠ |
| biped_heavy_dressed | 14 | 16 | 836 | 783 ⚠ | 788 ⚠ |
| body_male_shell_sep | 19 | 19 | 989 | 1000 ⚠ | 993 ⚠ |
| body_male_shell_joined | 25 | 23 | 975 | 993 ⚠ | 977 ⚠ |
| biped_light_legs_together | 0 | 0 | 361 | 324 ⚠ | 324 ⚠ |
| biped_light_arm_on_torso | 0 | - | 283 | 255 ⚠ | 255 ⚠ |
| biped_heavy_dense200k | 1172 | 1232 | 771 | 713 ⚠ | 727 ⚠ |
| biped_heavy_dense500k | 981 | 3934 | 1595 | 1523 ⚠ | 1525 ⚠ |
| biped_light_far8 | 0 | 0 | 361 | 322 ⚠ | 322 ⚠ |
| biped_light_far100 | 0 | 0 | 361 | 318 ⚠ | 321 ⚠ |
| body_male_far8 | 19 | 19 | 733 | 863 ⚠ | 853 ⚠ |
| body_male_far100 | 19 | 15 | 765 | 834 ⚠ | 841 ⚠ |
| hand_far8 | 1 | 0 | 6 | 52 ⚠ | 50 ⚠ |
| hand_far100 | 0 | 0 | 8 | 50 ⚠ | 52 ⚠ |
| hand_nudged | 0 | 0 | 8 | 50 ⚠ | 52 ⚠ |
| biped_light_nudged | 0 | 0 | 361 | 320 ⚠ | 320 ⚠ |
| hand_turned | 0 | 0 | 7 | 49 ⚠ | 49 ⚠ |
| hand_closed | 0 | 0 | 8 | 45 ⚠ | 45 ⚠ |
| female_legs_touch | 39 | 41 | 644 | 682 ⚠ | 681 ⚠ |
| heavy_arm_touch | 15 | 14 | 617 | 627 ⚠ | 628 ⚠ |
| head_off0p5 | 19 | 20 | 1648 | 1813 ⚠ | 1817 ⚠ |
| head_off2 | 18 | 20 | 1645 | 1816 ⚠ | 1815 ⚠ |
| head_off5 | 19 | 20 | 1642 | 1817 ⚠ | 1817 ⚠ |
| hand_off0p5 | 0 | 0 | 6 | 49 ⚠ | 52 ⚠ |
| hand_off2 | 0 | 0 | 6 | 52 ⚠ | 48 ⚠ |
| hand_off5 | 1 | 0 | 8 | 46 ⚠ | 50 ⚠ |
| female_turn7_up | 40 | 41 | 651 | 674 ⚠ | 674 ⚠ |
| female_turn7_tilt | 40 | 41 | 629 | 603 ⚠ | 602 ⚠ |
| female_turn30_up | 40 | 41 | 648 | 648 ⚠ | 648 ⚠ |
| female_turn30_tilt | 39 | 41 | 694 | 798 ⚠ | 801 ⚠ |
| male_objscale | 19 | 15 | 795 | 827 ⚠ | 857 ⚠ |
| heavy_flipped | 14 | 14 | 696 | 618 ⚠ | 617 ⚠ |
| dog_groups_other | 1 | 1 | 81 | 74 ⚠ | 74 ⚠ |
| female_groups_stale | 40 | 40 | 669 | 611 ⚠ | 613 ⚠ |

### What Bforartists printed

| case | method | message |
|---|---|---|
| biped_light_tiny | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |
| body_male_tiny | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |
| biped_heavy_dense500k | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |

### Difference from native_auto on the same case — ⚠ WITH CARE (size of a difference, not quality)

Weights: per point, 0 = the same, 1 = entirely other bones. Position: over all poses.

| case | method | weight mean | weight max | points differing > 0.1 (%) | position mean (mm) | position mean (% height) | 95th (mm) | max (mm) | max (% height) |
|---|---|---|---|---|---|---|---|---|---|
| biped_light | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light | volume_default | 0.213 | 0.58 | 73.0 | 1.01 | 0.056 | 8.04 | 57.8 | 3.20 |
| biped_light | volume_centre | 0.190 | 0.61 | 70.7 | 0.879 | 0.049 | 6.58 | 59.2 | 3.27 |
| biped_light | volume_centre_sharp2 | 0.114 | 0.58 | 31.1 | 0.387 | 0.021 | 1.65 | 53.9 | 2.98 |
| biped_heavy | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy | volume_default | 0.226 | 0.57 | 87.9 | 0.572 | 0.032 | 3.6 | 45.5 | 2.53 |
| biped_heavy | volume_centre | 0.173 | 0.72 | 73.4 | 0.507 | 0.028 | 3.12 | 43.1 | 2.40 |
| biped_heavy | volume_centre_sharp2 | 0.102 | 0.72 | 34.1 | 0.241 | 0.013 | 0.895 | 36.7 | 2.04 |
| body_male_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.96e-14 | 0.106 | 0.01 |
| body_male_realistic | volume_default | 0.197 | 0.59 | 89.4 | 0.921 | 0.055 | 7.37 | 46.8 | 2.77 |
| body_male_realistic | volume_centre | 0.179 | 0.63 | 82.8 | 0.829 | 0.049 | 6.6 | 48.7 | 2.88 |
| body_male_realistic | volume_centre_sharp2 | 0.118 | 0.78 | 39.2 | 0.334 | 0.020 | 1.63 | 41.3 | 2.44 |
| body_female_stylized | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_female_stylized | volume_default | 0.197 | 0.66 | 86.9 | 0.747 | 0.046 | 5.33 | 55.8 | 3.45 |
| body_female_stylized | volume_centre | 0.174 | 0.60 | 76.9 | 0.681 | 0.042 | 4.76 | 54 | 3.34 |
| body_female_stylized | volume_centre_sharp2 | 0.100 | 0.72 | 34.6 | 0.249 | 0.015 | 1.18 | 47.6 | 2.94 |
| hand_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_realistic | volume_default | 0.210 | 0.50 | 86.5 | 0.794 | 0.281 | 3.79 | 16.9 | 5.99 |
| hand_realistic | volume_centre | 0.167 | 0.54 | 68.8 | 0.57 | 0.202 | 3.04 | 15.5 | 5.48 |
| hand_realistic | volume_centre_sharp2 | 0.093 | 0.67 | 33.8 | 0.257 | 0.091 | 1.52 | 8.25 | 2.92 |
| foot_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| foot_realistic | volume_default | 0.193 | 0.56 | 80.8 | 1.66 | 0.932 | 8.28 | 18.8 | 10.55 |
| foot_realistic | volume_centre | 0.140 | 0.76 | 64.8 | 1.35 | 0.756 | 7.4 | 17 | 9.53 |
| foot_realistic | volume_centre_sharp2 | 0.093 | 0.77 | 30.1 | 0.608 | 0.341 | 3.55 | 19.8 | 11.13 |
| quad_dog | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| quad_dog | volume_default | 0.245 | 0.68 | 81.9 | 0.678 | 0.067 | 5.38 | 41.8 | 4.11 |
| quad_dog | volume_centre | 0.195 | 0.68 | 66.9 | 0.539 | 0.053 | 3.98 | 41.7 | 4.10 |
| quad_dog | volume_centre_sharp2 | 0.122 | 0.68 | 40.2 | 0.303 | 0.030 | 1.13 | 41.7 | 4.10 |
| wing_bird | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| wing_bird | volume_default | 0.168 | 0.75 | 56.2 | 1.35 | 0.154 | 6.52 | 84.4 | 9.65 |
| wing_bird | volume_centre | 0.151 | 0.68 | 47.6 | 1.26 | 0.144 | 5.89 | 84.4 | 9.65 |
| wing_bird | volume_centre_sharp2 | 0.140 | 0.79 | 43.2 | 1.88 | 0.215 | 9.27 | 117 | 13.34 |
| head_stylized | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_stylized | volume_default | 0.262 | 1.00 | 94.4 | 0.967 | 0.258 | 6.22 | 36.4 | 9.70 |
| head_stylized | volume_centre | 0.292 | 1.00 | 92.0 | 0.885 | 0.236 | 5.52 | 39.4 | 10.49 |
| head_stylized | volume_centre_sharp2 | 0.271 | 1.00 | 76.2 | 0.713 | 0.190 | 4.31 | 39.4 | 10.49 |
| biped_light_tiny | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | volume_default | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | volume_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | volume_centre_sharp2 | not comparable: native_auto failed | | | | | | | |
| biped_light_huge | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_huge | volume_default | 0.213 | 0.58 | 73.0 | 101 | 0.056 | 804 | 5.78e+03 | 3.20 |
| biped_light_huge | volume_centre | 0.190 | 0.61 | 70.7 | 87.9 | 0.049 | 658 | 5.92e+03 | 3.27 |
| biped_light_huge | volume_centre_sharp2 | 0.114 | 0.58 | 31.1 | 38.7 | 0.021 | 165 | 5.39e+03 | 2.98 |
| body_male_tiny | repaired_centre | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | volume_default | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | volume_centre | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | volume_centre_sharp2 | not comparable: native_auto failed | | | | | | | |
| body_male_huge | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_huge | volume_default | 0.197 | 0.59 | 89.4 | 92.1 | 0.055 | 737 | 4.68e+03 | 2.77 |
| body_male_huge | volume_centre | 0.179 | 0.63 | 82.8 | 82.9 | 0.049 | 660 | 4.87e+03 | 2.88 |
| body_male_huge | volume_centre_sharp2 | 0.118 | 0.78 | 39.2 | 33.4 | 0.020 | 163 | 4.13e+03 | 2.44 |
| body_male_eyes | repaired_centre | 0.000 | 0.00 | 0.0 | 1.9e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_eyes | volume_default | 0.194 | 0.59 | 90.4 | 0.988 | 0.058 | 8.18 | 46.8 | 2.77 |
| body_male_eyes | volume_centre | 0.175 | 0.63 | 84.3 | 0.882 | 0.052 | 7.22 | 48.7 | 2.88 |
| body_male_eyes | volume_centre_sharp2 | 0.118 | 0.78 | 45.0 | 0.318 | 0.019 | 1.57 | 41.3 | 2.44 |
| body_male_face | repaired_centre | 0.000 | 0.03 | 0.0 | 2.51e-10 | 0.000 | 0 | 2.68e-06 | 0.00 |
| body_male_face | volume_default | 0.226 | 1.00 | 85.4 | 0.577 | 0.034 | 3.43 | 46.8 | 2.77 |
| body_male_face | volume_centre | 0.233 | 1.00 | 80.7 | 0.537 | 0.032 | 3.14 | 48.7 | 2.88 |
| body_male_face | volume_centre_sharp2 | 0.180 | 1.00 | 51.3 | 0.239 | 0.014 | 0.82 | 41.3 | 2.44 |
| biped_light_loose | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_loose | volume_default | 0.232 | 1.00 | 74.2 | 1.39 | 0.077 | 8.87 | 197 | 10.90 |
| biped_light_loose | volume_centre | 0.218 | 1.00 | 72.7 | 1.34 | 0.074 | 7.86 | 197 | 10.89 |
| biped_light_loose | volume_centre_sharp2 | 0.158 | 1.00 | 40.4 | 0.797 | 0.044 | 1.68 | 197 | 10.90 |
| biped_light_floating | repaired_centre | 0.012 | 0.50 | 2.3 | 0.684 | 0.038 | 0 | 301 | 16.66 |
| biped_light_floating | volume_default | 0.219 | 0.61 | 73.9 | 1.72 | 0.095 | 8.81 | 324 | 17.90 |
| biped_light_floating | volume_centre | 0.198 | 0.60 | 71.3 | 1.59 | 0.088 | 7.28 | 327 | 18.05 |
| biped_light_floating | volume_centre_sharp2 | 0.124 | 0.57 | 33.4 | 1.1 | 0.061 | 2.12 | 328 | 18.15 |
| biped_light_holes | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_holes | volume_default | 0.210 | 0.65 | 72.3 | 0.935 | 0.052 | 7.4 | 62.5 | 3.46 |
| biped_light_holes | volume_centre | 0.187 | 0.61 | 70.0 | 0.815 | 0.045 | 6.06 | 62 | 3.42 |
| biped_light_holes | volume_centre_sharp2 | 0.116 | 0.61 | 30.8 | 0.388 | 0.021 | 1.23 | 61.5 | 3.40 |
| body_male_neckcut | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_neckcut | volume_default | 0.214 | 0.71 | 86.3 | 0.896 | 0.053 | 6.27 | 89.9 | 5.32 |
| body_male_neckcut | volume_centre | 0.203 | 0.69 | 80.5 | 0.843 | 0.050 | 5.8 | 88.7 | 5.25 |
| body_male_neckcut | volume_centre_sharp2 | 0.127 | 0.78 | 42.6 | 0.418 | 0.025 | 1.84 | 95.6 | 5.65 |
| biped_heavy_dressed | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy_dressed | volume_default | 0.246 | 0.58 | 90.7 | 0.832 | 0.046 | 6.08 | 48.4 | 2.69 |
| biped_heavy_dressed | volume_centre | 0.201 | 0.72 | 79.5 | 0.763 | 0.042 | 5.6 | 46.3 | 2.57 |
| biped_heavy_dressed | volume_centre_sharp2 | 0.110 | 0.76 | 37.5 | 0.384 | 0.021 | 1.97 | 36.7 | 2.04 |
| body_male_shell_sep | repaired_centre | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_sep | volume_default | 0.213 | 0.59 | 90.7 | 1.11 | 0.066 | 8.42 | 62.6 | 3.70 |
| body_male_shell_sep | volume_centre | 0.196 | 0.63 | 84.6 | 1 | 0.059 | 7.52 | 94.2 | 5.58 |
| body_male_shell_sep | volume_centre_sharp2 | 0.132 | 0.78 | 44.7 | 0.487 | 0.029 | 2.66 | 128 | 7.59 |
| body_male_shell_joined | repaired_centre | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_joined | volume_default | 0.268 | 1.00 | 90.7 | 1.82 | 0.108 | 11 | 236 | 13.99 |
| body_male_shell_joined | volume_centre | 0.252 | 1.00 | 84.6 | 1.71 | 0.101 | 9.76 | 236 | 13.99 |
| body_male_shell_joined | volume_centre_sharp2 | 0.197 | 1.00 | 45.4 | 1.24 | 0.074 | 4.7 | 236 | 13.99 |
| biped_light_legs_together | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_legs_together | volume_default | 0.215 | 0.65 | 73.0 | 1.3 | 0.072 | 8.92 | 168 | 9.27 |
| biped_light_legs_together | volume_centre | 0.190 | 0.61 | 70.9 | 0.923 | 0.051 | 6.71 | 121 | 6.66 |
| biped_light_legs_together | volume_centre_sharp2 | 0.115 | 0.70 | 30.5 | 0.449 | 0.025 | 1.66 | 140 | 7.72 |
| biped_light_arm_on_torso | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_arm_on_torso | volume_default | 0.211 | 0.63 | 72.8 | 1.5 | 0.083 | 9.36 | 358 | 19.77 |
| biped_light_arm_on_torso | volume_centre | 0.187 | 0.61 | 70.7 | 1.05 | 0.058 | 6.47 | 277 | 15.30 |
| biped_light_arm_on_torso | volume_centre_sharp2 | 0.110 | 0.58 | 30.8 | 0.601 | 0.033 | 1.79 | 280 | 15.46 |
| biped_heavy_dense200k | repaired_centre | 0.000 | 0.00 | 0.0 | 6.21e-07 | 0.000 | 0 | 0.00587 | 0.00 |
| biped_heavy_dense200k | volume_default | 0.212 | 0.58 | 86.2 | 0.559 | 0.031 | 3.43 | 47.2 | 2.62 |
| biped_heavy_dense200k | volume_centre | 0.162 | 0.90 | 71.6 | 0.499 | 0.028 | 3.05 | 44.8 | 2.49 |
| biped_heavy_dense200k | volume_centre_sharp2 | 0.089 | 0.99 | 29.7 | 0.231 | 0.013 | 0.843 | 38.2 | 2.12 |
| biped_heavy_dense500k | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | volume_default | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | volume_centre | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | volume_centre_sharp2 | not comparable: native_auto failed | | | | | | | |
| biped_light_far8 | repaired_centre | 0.176 | 1.00 | 40.8 | 3.12 | 0.172 | 18.5 | 127 | 7.02 |
| biped_light_far8 | volume_default | 0.258 | 0.95 | 79.4 | 3.59 | 0.198 | 22.6 | 127 | 7.02 |
| biped_light_far8 | volume_centre | 0.252 | 0.97 | 76.6 | 3.57 | 0.197 | 22.1 | 127 | 7.02 |
| biped_light_far8 | volume_centre_sharp2 | 0.236 | 1.00 | 59.9 | 3.41 | 0.188 | 22.5 | 127 | 7.02 |
| biped_light_far100 | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_far100 | volume_default | not comparable: native_auto failed | | | | | | | |
| biped_light_far100 | volume_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_far100 | volume_centre_sharp2 | not comparable: native_auto failed | | | | | | | |
| body_male_far8 | repaired_centre | 0.193 | 1.00 | 40.7 | 0.564 | 0.033 | 0.939 | 117 | 6.94 |
| body_male_far8 | volume_default | 0.267 | 1.00 | 87.8 | 1.23 | 0.073 | 8.52 | 118 | 6.96 |
| body_male_far8 | volume_centre | 0.259 | 1.00 | 86.5 | 1.16 | 0.068 | 7.72 | 117 | 6.94 |
| body_male_far8 | volume_centre_sharp2 | 0.248 | 1.00 | 60.6 | 0.806 | 0.048 | 3.92 | 117 | 6.94 |
| body_male_far100 | repaired_centre | 0.870 | 1.00 | 95.8 | 39.4 | 2.330 | 184 | 922 | 54.55 |
| body_male_far100 | volume_default | 0.869 | 1.00 | 98.1 | 38.9 | 2.302 | 179 | 922 | 54.55 |
| body_male_far100 | volume_centre | 0.878 | 1.00 | 98.8 | 38.9 | 2.304 | 180 | 922 | 54.55 |
| body_male_far100 | volume_centre_sharp2 | 0.880 | 1.00 | 97.6 | 39.4 | 2.334 | 185 | 922 | 54.55 |
| hand_far8 | repaired_centre | 0.608 | 1.00 | 86.8 | 11.4 | 4.033 | 39.1 | 61.5 | 21.76 |
| hand_far8 | volume_default | 0.568 | 1.00 | 89.9 | 11.2 | 3.946 | 39 | 61.5 | 21.74 |
| hand_far8 | volume_centre | 0.577 | 1.00 | 87.6 | 11.2 | 3.958 | 39 | 61.5 | 21.76 |
| hand_far8 | volume_centre_sharp2 | 0.615 | 1.00 | 87.8 | 11.3 | 4.014 | 39 | 61.6 | 21.80 |
| hand_far100 | repaired_centre | 0.781 | 1.00 | 91.7 | 29.3 | 10.349 | 103 | 208 | 73.71 |
| hand_far100 | volume_default | 0.772 | 1.00 | 93.3 | 29.1 | 10.304 | 103 | 208 | 73.71 |
| hand_far100 | volume_centre | 0.781 | 1.00 | 91.9 | 29.2 | 10.317 | 103 | 208 | 73.71 |
| hand_far100 | volume_centre_sharp2 | 0.792 | 1.00 | 91.7 | 29.2 | 10.342 | 103 | 208 | 73.71 |
| hand_nudged | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_nudged | volume_default | 0.210 | 0.50 | 86.5 | 0.794 | 0.281 | 3.79 | 16.9 | 5.99 |
| hand_nudged | volume_centre | 0.167 | 0.54 | 68.8 | 0.57 | 0.202 | 3.04 | 15.5 | 5.48 |
| hand_nudged | volume_centre_sharp2 | 0.093 | 0.67 | 33.8 | 0.257 | 0.091 | 1.52 | 8.25 | 2.92 |
| biped_light_nudged | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_nudged | volume_default | 0.213 | 0.58 | 73.0 | 1.01 | 0.056 | 8.04 | 57.8 | 3.20 |
| biped_light_nudged | volume_centre | 0.190 | 0.61 | 70.7 | 0.879 | 0.049 | 6.58 | 59.2 | 3.27 |
| biped_light_nudged | volume_centre_sharp2 | 0.114 | 0.58 | 31.1 | 0.387 | 0.021 | 1.65 | 53.9 | 2.98 |
| hand_turned | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_turned | volume_default | 0.208 | 0.55 | 84.5 | 0.762 | 0.270 | 3.65 | 14.7 | 5.21 |
| hand_turned | volume_centre | 0.163 | 0.61 | 65.7 | 0.536 | 0.190 | 2.95 | 14.5 | 5.12 |
| hand_turned | volume_centre_sharp2 | 0.095 | 0.75 | 32.1 | 0.244 | 0.086 | 1.47 | 9.02 | 3.19 |
| hand_closed | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_closed | volume_default | 0.258 | 0.59 | 93.3 | 2.4 | 0.850 | 12.3 | 63.4 | 22.43 |
| hand_closed | volume_centre | 0.189 | 1.00 | 73.4 | 1.26 | 0.445 | 5.52 | 103 | 36.54 |
| hand_closed | volume_centre_sharp2 | 0.108 | 1.00 | 37.8 | 0.72 | 0.255 | 2 | 108 | 38.27 |
| female_legs_touch | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_legs_touch | volume_default | 0.221 | 0.66 | 88.6 | 5.9 | 0.365 | 24.3 | 580 | 35.90 |
| female_legs_touch | volume_centre | 0.172 | 0.61 | 75.2 | 0.679 | 0.042 | 4.74 | 61.1 | 3.78 |
| female_legs_touch | volume_centre_sharp2 | 0.100 | 0.75 | 34.0 | 0.269 | 0.017 | 1.18 | 71.2 | 4.40 |
| heavy_arm_touch | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_arm_touch | volume_default | 0.240 | 0.90 | 90.0 | 5.03 | 0.280 | 28.3 | 639 | 35.49 |
| heavy_arm_touch | volume_centre | 0.180 | 0.90 | 72.7 | 2.05 | 0.114 | 7.63 | 620 | 34.42 |
| heavy_arm_touch | volume_centre_sharp2 | 0.117 | 1.00 | 37.2 | 1.36 | 0.076 | 2.1 | 691 | 38.41 |
| head_off0p5 | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_off0p5 | volume_default | 0.268 | 1.00 | 95.1 | 0.955 | 0.254 | 5.91 | 36.8 | 9.81 |
| head_off0p5 | volume_centre | 0.295 | 1.00 | 93.3 | 0.874 | 0.233 | 5.35 | 37.9 | 10.08 |
| head_off0p5 | volume_centre_sharp2 | 0.289 | 1.00 | 79.9 | 0.848 | 0.226 | 5.12 | 38.6 | 10.26 |
| head_off2 | repaired_centre | 0.276 | 1.00 | 63.0 | 0.596 | 0.159 | 4.04 | 30.8 | 8.19 |
| head_off2 | volume_default | 0.357 | 1.00 | 97.0 | 1.19 | 0.317 | 7.34 | 38.4 | 10.23 |
| head_off2 | volume_centre | 0.369 | 1.00 | 96.6 | 1.09 | 0.289 | 6.63 | 30.9 | 8.23 |
| head_off2 | volume_centre_sharp2 | 0.404 | 1.00 | 92.1 | 1.13 | 0.301 | 6.94 | 38 | 10.12 |
| head_off5 | repaired_centre | 0.542 | 1.00 | 86.4 | 1.42 | 0.377 | 7.97 | 37.2 | 9.89 |
| head_off5 | volume_default | 0.556 | 1.00 | 98.7 | 1.75 | 0.467 | 9.94 | 37.9 | 10.10 |
| head_off5 | volume_centre | 0.578 | 1.00 | 99.2 | 1.78 | 0.473 | 10 | 37 | 9.84 |
| head_off5 | volume_centre_sharp2 | 0.614 | 1.00 | 95.3 | 1.8 | 0.479 | 10.2 | 37.2 | 9.89 |
| hand_off0p5 | repaired_centre | 0.000 | 0.02 | 0.0 | 0.00143 | 0.001 | 0.000129 | 0.785 | 0.28 |
| hand_off0p5 | volume_default | 0.210 | 0.50 | 86.5 | 0.793 | 0.281 | 3.78 | 16.9 | 5.97 |
| hand_off0p5 | volume_centre | 0.167 | 0.54 | 68.8 | 0.57 | 0.202 | 3.04 | 15.5 | 5.47 |
| hand_off0p5 | volume_centre_sharp2 | 0.093 | 0.67 | 33.6 | 0.256 | 0.091 | 1.52 | 8.25 | 2.92 |
| hand_off2 | repaired_centre | 0.124 | 0.88 | 34.9 | 0.869 | 0.308 | 5.25 | 21 | 7.41 |
| hand_off2 | volume_default | 0.209 | 0.69 | 78.8 | 1.04 | 0.369 | 5.55 | 18.6 | 6.57 |
| hand_off2 | volume_centre | 0.208 | 0.85 | 78.3 | 1.04 | 0.369 | 5.49 | 20.4 | 7.23 |
| hand_off2 | volume_centre_sharp2 | 0.182 | 0.98 | 56.7 | 0.977 | 0.346 | 5.38 | 23.2 | 8.22 |
| hand_off5 | repaired_centre | 0.558 | 1.00 | 86.6 | 7.96 | 2.817 | 29.9 | 53.1 | 18.80 |
| hand_off5 | volume_default | 0.508 | 1.00 | 88.2 | 7.71 | 2.727 | 29.4 | 53.2 | 18.81 |
| hand_off5 | volume_centre | 0.517 | 1.00 | 86.6 | 7.73 | 2.735 | 29.4 | 53.1 | 18.80 |
| hand_off5 | volume_centre_sharp2 | 0.564 | 1.00 | 87.2 | 7.9 | 2.793 | 29.9 | 53.2 | 18.81 |
| female_turn7_up | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_up | volume_default | 0.197 | 0.59 | 87.1 | 0.753 | 0.047 | 5.42 | 56.8 | 3.51 |
| female_turn7_up | volume_centre | 0.174 | 0.92 | 77.2 | 0.686 | 0.042 | 4.82 | 56.3 | 3.48 |
| female_turn7_up | volume_centre_sharp2 | 0.098 | 0.98 | 34.5 | 0.245 | 0.015 | 1.12 | 44.6 | 2.76 |
| female_turn7_tilt | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_tilt | volume_default | 0.194 | 0.62 | 85.9 | 0.736 | 0.045 | 5.25 | 56.1 | 3.47 |
| female_turn7_tilt | volume_centre | 0.170 | 1.00 | 73.8 | 0.671 | 0.041 | 4.66 | 57 | 3.53 |
| female_turn7_tilt | volume_centre_sharp2 | 0.100 | 1.00 | 34.9 | 0.246 | 0.015 | 1.17 | 41.5 | 2.56 |
| female_turn30_up | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_up | volume_default | 0.196 | 0.63 | 87.4 | 0.746 | 0.046 | 5.42 | 55.7 | 3.45 |
| female_turn30_up | volume_centre | 0.171 | 1.00 | 77.1 | 0.678 | 0.042 | 4.82 | 55.2 | 3.41 |
| female_turn30_up | volume_centre_sharp2 | 0.096 | 1.00 | 34.1 | 0.229 | 0.014 | 1.06 | 46.9 | 2.90 |
| female_turn30_tilt | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_tilt | volume_default | 0.186 | 0.63 | 83.8 | 0.694 | 0.043 | 4.97 | 53.2 | 3.29 |
| female_turn30_tilt | volume_centre | 0.161 | 0.71 | 70.8 | 0.627 | 0.039 | 4.37 | 51.7 | 3.20 |
| female_turn30_tilt | volume_centre_sharp2 | 0.094 | 0.83 | 33.3 | 0.232 | 0.014 | 1.13 | 51.3 | 3.18 |
| male_objscale | repaired_centre | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.55e-14 | 0.106 | 0.01 |
| male_objscale | volume_default | 0.197 | 0.59 | 89.4 | 0.921 | 0.055 | 7.37 | 46.8 | 2.77 |
| male_objscale | volume_centre | 0.179 | 0.63 | 82.8 | 0.829 | 0.049 | 6.6 | 48.7 | 2.88 |
| male_objscale | volume_centre_sharp2 | 0.118 | 0.78 | 39.2 | 0.334 | 0.020 | 1.63 | 41.3 | 2.44 |
| heavy_flipped | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_flipped | volume_default | 0.265 | 0.79 | 88.7 | 1.58 | 0.088 | 5.99 | 128 | 7.09 |
| heavy_flipped | volume_centre | 0.215 | 0.81 | 74.6 | 1.54 | 0.085 | 5.45 | 129 | 7.17 |
| heavy_flipped | volume_centre_sharp2 | 0.158 | 0.94 | 42.0 | 1.44 | 0.080 | 2.58 | 140 | 7.75 |
| dog_groups_other | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| dog_groups_other | volume_default | 0.245 | 0.68 | 81.9 | 0.678 | 0.067 | 5.38 | 41.8 | 4.11 |
| dog_groups_other | volume_centre | 0.195 | 0.68 | 66.9 | 0.539 | 0.053 | 3.98 | 41.7 | 4.10 |
| dog_groups_other | volume_centre_sharp2 | 0.122 | 0.68 | 40.2 | 0.303 | 0.030 | 1.13 | 41.7 | 4.10 |
| female_groups_stale | repaired_centre | 0.000 | 0.00 | 0.0 | 1.31e-17 | 0.000 | 0 | 2.22e-13 | 0.00 |
| female_groups_stale | volume_default | 0.546 | 0.83 | 99.3 | 86.4 | 5.344 | 441 | 929 | 57.46 |
| female_groups_stale | volume_centre | 0.536 | 0.80 | 98.8 | 86.4 | 5.343 | 441 | 929 | 57.46 |
| female_groups_stale | volume_centre_sharp2 | 0.501 | 0.77 | 98.2 | 86.3 | 5.337 | 441 | 929 | 57.46 |
