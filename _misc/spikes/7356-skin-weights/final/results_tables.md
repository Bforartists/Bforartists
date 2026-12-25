# Bench tables

Methods: native_auto, repaired_default, repaired_centre, volume_weights, volume_weights_eps025. ❌ = the case failed, no quality number is shown. ⚠ = solved with a problem, see the first table.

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

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_heavy | ✅ | ✅ | ✅ | ✅ | ✅ |
| body_male_realistic | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| body_female_stylized | ✅ | ✅ | ✅ | ⚠ fallback used: 4 points from the nearest heated cube | ⚠ fallback used: 4 points from the nearest heated cube |
| hand_realistic | ✅ | ✅ | ✅ | ✅ | ✅ |
| foot_realistic | ✅ | ✅ | ✅ | ✅ | ✅ |
| quad_dog | ✅ | ✅ | ✅ | ⚠ fallback used: 8 points from the nearest heated cube | ⚠ fallback used: 8 points from the nearest heated cube |
| wing_bird | ✅ | ✅ | ✅ | ⚠ fallback used: 12 points from the nearest heated cube | ⚠ fallback used: 12 points from the nearest heated cube |
| head_stylized | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_light_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ✅ | ✅ |
| biped_light_huge | ✅ | ✅ | ✅ | ✅ | ✅ |
| body_male_tiny | ❌ 100 % of the points have no weight | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| body_male_huge | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| body_male_eyes | ✅ | ✅ | ✅ | ⚠ fallback used: 2 points from the nearest heated cube | ⚠ fallback used: 345 points from the nearest heated cube |
| body_male_face | ✅ | ✅ | ✅ | ⚠ fallback used: 1 points from the nearest heated cube | ⚠ fallback used: 1 points from the nearest heated cube |
| biped_light_loose | ✅ | ✅ | ✅ | ⚠ fallback used: 16 points from the nearest heated cube | ⚠ fallback used: 16 points from the nearest heated cube |
| biped_light_floating | ⚠ 16 points have no weight | ✅ | ✅ | ⚠ fallback used: 16 points from the nearest heated cube | ⚠ fallback used: 16 points from the nearest heated cube |
| biped_light_holes | ✅ | ✅ | ✅ | ⚠ fallback used: 3 points from the nearest heated cube | ⚠ fallback used: 3 points from the nearest heated cube |
| body_male_neckcut | ✅ | ✅ | ✅ | ⚠ fallback used: 15 points from the nearest heated cube | ⚠ fallback used: 15 points from the nearest heated cube |
| biped_heavy_dressed | ✅ | ✅ | ✅ | ⚠ fallback used: 8 points from the nearest heated cube | ⚠ fallback used: 8 points from the nearest heated cube |
| body_male_shell_sep | ✅ | ✅ | ✅ | ⚠ fallback used: 138 points from the nearest heated cube | ⚠ fallback used: 138 points from the nearest heated cube |
| body_male_shell_joined | ✅ | ✅ | ✅ | ⚠ fallback used: 138 points from the nearest heated cube | ⚠ fallback used: 138 points from the nearest heated cube |
| biped_light_legs_together | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_light_arm_on_torso | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_heavy_dense200k | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_heavy_dense500k | ❌ 100 % of the points have no weight | ✅ | ✅ | ✅ | ✅ |
| biped_light_far8 | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_light_far100 | ❌ 100 % of the points have no weight | ❌ not solved: 100 % of the points only tied to the nearest bone | ✅ | ✅ | ✅ |
| body_male_far8 | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| body_male_far100 | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| hand_far8 | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_far100 | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_nudged | ✅ | ✅ | ✅ | ✅ | ✅ |
| biped_light_nudged | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_turned | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_closed | ✅ | ✅ | ✅ | ✅ | ✅ |
| female_legs_touch | ✅ | ✅ | ✅ | ⚠ fallback used: 4 points from the nearest heated cube | ⚠ fallback used: 4 points from the nearest heated cube |
| heavy_arm_touch | ✅ | ✅ | ✅ | ✅ | ✅ |
| head_off0p5 | ✅ | ✅ | ✅ | ✅ | ✅ |
| head_off2 | ✅ | ✅ | ✅ | ✅ | ✅ |
| head_off5 | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_off0p5 | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_off2 | ✅ | ✅ | ✅ | ✅ | ✅ |
| hand_off5 | ✅ | ✅ | ✅ | ✅ | ✅ |
| female_turn7_up | ✅ | ✅ | ✅ | ✅ | ✅ |
| female_turn7_tilt | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| female_turn30_up | ✅ | ✅ | ✅ | ✅ | ✅ |
| female_turn30_tilt | ✅ | ✅ | ✅ | ⚠ fallback used: 3 points from the nearest heated cube | ⚠ fallback used: 3 points from the nearest heated cube |
| male_objscale | ✅ | ✅ | ✅ | ⚠ fallback used: 5 points from the nearest heated cube | ⚠ fallback used: 5 points from the nearest heated cube |
| heavy_flipped | ✅ | ✅ | ✅ | ⚠ fallback used: 2 points from the nearest heated cube | ⚠ fallback used: 2 points from the nearest heated cube |
| dog_groups_other | ✅ | ✅ | ✅ | ⚠ fallback used: 8 points from the nearest heated cube | ⚠ fallback used: 8 points from the nearest heated cube |
| female_groups_stale | ✅ | ✅ | ✅ | ⚠ fallback used: 4 points from the nearest heated cube | ⚠ fallback used: 4 points from the nearest heated cube |

### Cases not solved (❌) / solved with a problem (⚠), per situation — ✅ USE

| situation | cases | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| untouched characters | 9 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 4 ⚠ | 0 ❌ / 4 ⚠ |
| tiny or huge | 4 | 2 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 2 ⚠ |
| pieces, clothes, holes | 9 | 0 ❌ / 1 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 9 ⚠ | 0 ❌ / 9 ⚠ |
| parts touching | 5 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 1 ⚠ | 0 ❌ / 1 ⚠ |
| dense | 2 | 1 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ |
| 8 to 100 m away | 6 | 1 ❌ / 0 ⚠ | 1 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 2 ⚠ |
| a few mm to 5 m away | 8 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ |
| turned | 5 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 2 ⚠ | 0 ❌ / 2 ⚠ |
| files as artists have them | 4 | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 4 ⚠ | 0 ❌ / 4 ⚠ |
| all | 52 | 4 ❌ / 1 ⚠ | 1 ❌ / 0 ⚠ | 0 ❌ / 0 ⚠ | 0 ❌ / 24 ⚠ | 0 ❌ / 24 ⚠ |

### Points filled and fallbacks, as the method reports them — ✅ USE

filled / of which nearest bone. Only cases where a method reports either.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| body_male_realistic | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| body_female_stylized | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (4 points from the nearest heated cube) | 0 / 0 (4 points from the nearest heated cube) |
| quad_dog | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (8 points from the nearest heated cube) | 0 / 0 (8 points from the nearest heated cube) |
| wing_bird | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (12 points from the nearest heated cube) | 0 / 0 (12 points from the nearest heated cube) |
| body_male_tiny | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| body_male_huge | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| body_male_eyes | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2 points from the nearest heated cube) | 0 / 0 (345 points from the nearest heated cube) |
| body_male_face | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (1 points from the nearest heated cube) | 0 / 0 (1 points from the nearest heated cube) |
| biped_light_loose | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (16 points from the nearest heated cube) | 0 / 0 (16 points from the nearest heated cube) |
| biped_light_floating | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (16 points from the nearest heated cube) | 0 / 0 (16 points from the nearest heated cube) |
| biped_light_holes | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (3 points from the nearest heated cube) | 0 / 0 (3 points from the nearest heated cube) |
| body_male_neckcut | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (15 points from the nearest heated cube) | 0 / 0 (15 points from the nearest heated cube) |
| biped_heavy_dressed | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (8 points from the nearest heated cube) | 0 / 0 (8 points from the nearest heated cube) |
| body_male_shell_sep | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (138 points from the nearest heated cube) | 0 / 0 (138 points from the nearest heated cube) |
| body_male_shell_joined | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (138 points from the nearest heated cube) | 0 / 0 (138 points from the nearest heated cube) |
| biped_light_far100 | 0 / 0 | 666 / 666 | 0 / 0 | 0 / 0 | 0 / 0 |
| body_male_far8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| body_male_far100 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| female_legs_touch | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (4 points from the nearest heated cube) | 0 / 0 (4 points from the nearest heated cube) |
| female_turn7_tilt | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| female_turn30_tilt | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (3 points from the nearest heated cube) | 0 / 0 (3 points from the nearest heated cube) |
| male_objscale | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (5 points from the nearest heated cube) | 0 / 0 (5 points from the nearest heated cube) |
| heavy_flipped | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (2 points from the nearest heated cube) | 0 / 0 (2 points from the nearest heated cube) |
| dog_groups_other | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (8 points from the nearest heated cube) | 0 / 0 (8 points from the nearest heated cube) |
| female_groups_stale | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 (4 points from the nearest heated cube) | 0 / 0 (4 points from the nearest heated cube) |

### The same character moved, sized, turned or stored differently — ✅ USE

Share of points (%) whose weights differ by more than 0.1 from the same method on the character as it stands, and the largest difference. 0 / 0.00 is what an artist expects. `female_groups_stale` shows whether old weights leak through.

| case | compared with | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| biped_light_tiny | biped_light | ❌ | 0.0 / 0.00 | 0.0 / 0.00 | 41.7 / 0.40 | 41.7 / 0.40 |
| biped_light_huge | biped_light | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 41.7 / 0.40 | 41.7 / 0.40 |
| body_male_tiny | body_male_realistic | ❌ | 0.0 / 0.05 | 0.0 / 0.05 | 38.1 / 1.00 | 38.1 / 1.00 |
| body_male_huge | body_male_realistic | 0.0 / 0.05 | 0.0 / 0.05 | 0.0 / 0.05 | 38.1 / 1.00 | 38.1 / 1.00 |
| biped_light_far8 | biped_light | 40.8 / 1.00 | 40.8 / 1.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_far100 | biped_light | ❌ | ❌ | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| body_male_far8 | body_male_realistic | 40.6 / 1.00 | 40.6 / 1.00 | 0.0 / 0.03 | 0.0 / 0.00 | 0.0 / 0.03 |
| body_male_far100 | body_male_realistic | 95.8 / 1.00 | 95.8 / 1.00 | 0.0 / 0.20 | 0.0 / 0.06 | 0.0 / 0.06 |
| hand_far8 | hand_realistic | 86.8 / 1.00 | 86.8 / 1.00 | 0.0 / 0.01 | 0.0 / 0.01 | 0.0 / 0.01 |
| hand_far100 | hand_realistic | 91.7 / 1.00 | 91.7 / 1.00 | 0.0 / 0.01 | 0.1 / 0.11 | 0.1 / 0.11 |
| hand_nudged | hand_realistic | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| biped_light_nudged | biped_light | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_turned | hand_realistic | 0.0 / 0.01 | 0.0 / 0.01 | 0.0 / 0.01 | 4.0 / 0.23 | 4.0 / 0.23 |
| head_off0p5 | head_stylized | 15.2 / 1.00 | 15.2 / 1.00 | 15.2 / 1.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| head_off2 | head_stylized | 62.9 / 1.00 | 62.9 / 1.00 | 1.7 / 0.80 | 0.0 / 0.00 | 0.0 / 0.00 |
| head_off5 | head_stylized | 86.4 / 1.00 | 86.4 / 1.00 | 2.3 / 0.80 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_off0p5 | hand_realistic | 0.0 / 0.01 | 0.0 / 0.01 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_off2 | hand_realistic | 34.9 / 0.88 | 34.9 / 0.88 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 |
| hand_off5 | hand_realistic | 86.6 / 1.00 | 86.6 / 1.00 | 0.0 / 0.01 | 0.0 / 0.00 | 0.0 / 0.00 |
| female_turn7_up | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 2.1 / 0.37 | 1.7 / 0.37 |
| female_turn7_tilt | body_female_stylized | 0.0 / 0.23 | 0.0 / 0.23 | 0.0 / 0.23 | 2.7 / 0.51 | 2.4 / 0.51 |
| female_turn30_up | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 1.8 / 0.33 | 2.2 / 0.33 |
| female_turn30_tilt | body_female_stylized | 0.2 / 0.27 | 0.2 / 0.27 | 0.2 / 0.27 | 3.5 / 0.40 | 2.6 / 0.40 |
| male_objscale | body_male_realistic | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 38.1 / 1.00 | 38.1 / 1.00 |
| heavy_flipped | biped_heavy | 12.0 / 0.97 | 12.0 / 0.97 | 12.0 / 0.97 | 0.3 / 0.33 | 0.3 / 0.33 |
| dog_groups_other | quad_dog | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |
| female_groups_stale | body_female_stylized | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 |

## Medians per family

### Dead joints, median per character — ✅ USE

| character | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy | 5 of 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 10 of 11 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_female_stylized | 7 of 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_realistic | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| foot_realistic | 1 of 1 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| quad_dog | 2 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| wing_bird | 1 of 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_stylized | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

### Dead joints, median per situation — ✅ USE

| situation | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| tiny or huge | 2 of 4 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| pieces, clothes, holes | 9 of 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| parts touching | 5 of 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| dense | 1 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| 8 to 100 m away | 5 of 6 | 5.0 | 5.0 | 0.0 | 0.0 | 0.0 |
| a few mm to 5 m away | 8 of 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| turned | 5 of 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| files as artists have them | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

### Weight from an unrelated part, mean (%), median per character — ✅ USE

| character | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| biped_heavy | 5 of 6 | 0.50 | 0.50 | 0.50 | 0.29 | 0.29 |
| body_male_realistic | 10 of 11 | 0.24 | 0.24 | 0.24 | 0.20 | 0.20 |
| body_female_stylized | 7 of 7 | 0.31 | 0.31 | 0.31 | 0.25 | 0.25 |
| hand_realistic | 9 of 9 | 0.70 | 0.70 | 0.63 | 0.55 | 0.55 |
| foot_realistic | 1 of 1 | 1.48 | 1.48 | 1.48 | 1.13 | 1.13 |
| quad_dog | 2 of 2 | 0.03 | 0.03 | 0.03 | 0.00 | 0.00 |
| wing_bird | 1 of 1 | 0.62 | 0.62 | 0.62 | 0.41 | 0.41 |
| head_stylized | 4 of 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

### Weight from an unrelated part, mean (%), median per situation — ✅ USE

| situation | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.31 | 0.31 | 0.31 | 0.25 | 0.25 |
| tiny or huge | 2 of 4 | 0.17 | 0.17 | 0.17 | 0.24 | 0.24 |
| pieces, clothes, holes | 9 of 9 | 0.21 | 0.21 | 0.21 | 0.18 | 0.18 |
| parts touching | 5 of 5 | 0.31 | 0.31 | 0.31 | 0.25 | 0.25 |
| dense | 1 of 2 | 0.57 | 0.57 | 0.57 | 0.34 | 0.34 |
| 8 to 100 m away | 5 of 6 | 13.03 | 13.03 | 0.24 | 0.20 | 0.20 |
| a few mm to 5 m away | 8 of 8 | 0.37 | 0.37 | 0.37 | 0.32 | 0.32 |
| turned | 5 of 5 | 0.31 | 0.31 | 0.31 | 0.24 | 0.24 |
| files as artists have them | 4 of 4 | 0.27 | 0.27 | 0.27 | 0.27 | 0.27 |

### Points to repaint (%), median per character — ⚠ WITH CARE

| character | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 0.8 | 0.8 | 0.8 | 0.2 | 0.2 |
| biped_heavy | 5 of 6 | 2.0 | 2.0 | 2.0 | 1.2 | 1.2 |
| body_male_realistic | 10 of 11 | 3.4 | 3.4 | 3.4 | 4.5 | 4.5 |
| body_female_stylized | 7 of 7 | 2.2 | 2.2 | 2.2 | 2.3 | 2.3 |
| hand_realistic | 9 of 9 | 1.9 | 1.9 | 1.3 | 3.0 | 3.0 |
| foot_realistic | 1 of 1 | 4.2 | 4.2 | 4.2 | 2.4 | 2.4 |
| quad_dog | 2 of 2 | 14.1 | 14.1 | 14.1 | 10.5 | 10.5 |
| wing_bird | 0 of 1 | - | - | - | - | - |
| head_stylized | 4 of 4 | 0.1 | 0.1 | 1.5 | 0.3 | 0.3 |

### Points to repaint (%), median per situation — ⚠ WITH CARE

| situation | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| untouched characters | 8 of 9 | 2.1 | 2.1 | 2.1 | 2.4 | 2.4 |
| tiny or huge | 2 of 4 | 2.1 | 2.1 | 2.1 | 5.3 | 5.3 |
| pieces, clothes, holes | 9 of 9 | 3.0 | 3.0 | 3.0 | 4.1 | 4.0 |
| parts touching | 5 of 5 | 1.8 | 1.8 | 1.8 | 1.3 | 1.3 |
| dense | 1 of 2 | 2.0 | 2.0 | 2.0 | 1.1 | 1.1 |
| 8 to 100 m away | 5 of 6 | 35.6 | 35.6 | 1.3 | 3.0 | 3.0 |
| a few mm to 5 m away | 8 of 8 | 1.0 | 1.0 | 1.3 | 1.6 | 1.6 |
| turned | 5 of 5 | 2.2 | 2.2 | 2.2 | 2.3 | 2.3 |
| files as artists have them | 4 of 4 | 3.3 | 3.3 | 3.3 | 5.5 | 5.5 |

### All or nothing borders (%), median per character — ⚠ WITH CARE

| character | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| biped_light | 9 of 11 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 |
| biped_heavy | 5 of 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 10 of 11 | 0.0 | 0.0 | 0.0 | 1.3 | 1.3 |
| body_female_stylized | 7 of 7 | 0.1 | 0.1 | 0.1 | 0.0 | 0.0 |
| hand_realistic | 9 of 9 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| foot_realistic | 1 of 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| quad_dog | 2 of 2 | 14.3 | 14.3 | 14.3 | 11.3 | 11.3 |
| wing_bird | 1 of 1 | 14.7 | 14.7 | 14.7 | 11.0 | 10.7 |
| head_stylized | 4 of 4 | 0.1 | 0.1 | 2.2 | 0.5 | 0.5 |

### All or nothing borders (%), median per situation — ⚠ WITH CARE

| situation | cases compared | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|---|
| untouched characters | 9 of 9 | 0.1 | 0.1 | 0.1 | 0.5 | 0.5 |
| tiny or huge | 2 of 4 | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 |
| pieces, clothes, holes | 9 of 9 | 0.0 | 0.0 | 0.0 | 1.3 | 1.2 |
| parts touching | 5 of 5 | 0.1 | 0.1 | 0.1 | 0.0 | 0.0 |
| dense | 1 of 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| 8 to 100 m away | 5 of 6 | 0.0 | 0.0 | 0.0 | 1.3 | 1.3 |
| a few mm to 5 m away | 8 of 8 | 0.0 | 0.0 | 0.1 | 1.8 | 1.8 |
| turned | 5 of 5 | 0.1 | 0.1 | 0.1 | 0.0 | 0.0 |
| files as artists have them | 4 of 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Per case: may be used

### Points without weights (%) — ✅ USE

Points whose deform weights add up to less than 0.0001.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_female_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| quad_dog | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| wing_bird | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_tiny | 100.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_huge | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_tiny | 100.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_face | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_loose | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 2.3 ⚠ | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_legs_together | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_arm_on_torso | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy_dense500k | 100.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_far8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_far100 | 100.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_far100 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_nudged | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_nudged | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_turned | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_closed | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_legs_touch | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_off2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_off5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_turn7_up | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_turn7_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn30_up | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_turn30_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| dog_groups_other | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_groups_stale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |

### Dead joints — ✅ USE

Limb joints where under half of the segment follows when that joint alone turns.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 0 | 0 | 0 |
| biped_heavy | 0 | 0 | 0 | 0 | 0 |
| body_male_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 0 | 0 | 0 | 0 | 0 |
| foot_realistic | 1 | 1 | 1 | 1 | 1 |
| quad_dog | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| wing_bird | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_stylized | 0 | 0 | 0 | 0 | 0 |
| biped_light_tiny | ❌ | 0 | 0 | 0 | 0 |
| biped_light_huge | 0 | 0 | 0 | 0 | 0 |
| body_male_tiny | ❌ | 0 | 0 | 2 ⚠ | 2 ⚠ |
| body_male_huge | 0 | 0 | 0 | 2 ⚠ | 2 ⚠ |
| body_male_eyes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_face | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 0 ⚠ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 0 | 0 | 0 | 0 | 0 |
| biped_light_arm_on_torso | 0 | 0 | 0 | 0 | 0 |
| biped_heavy_dense200k | 0 | 0 | 0 | 0 | 0 |
| biped_heavy_dense500k | ❌ | 0 | 0 | 0 | 0 |
| biped_light_far8 | 3 | 3 | 0 | 0 | 0 |
| biped_light_far100 | ❌ | ❌ | 0 | 0 | 0 |
| body_male_far8 | 23 | 23 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 25 | 25 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 5 | 5 | 0 | 0 | 0 |
| hand_far100 | 4 | 4 | 0 | 0 | 0 |
| hand_nudged | 0 | 0 | 0 | 0 | 0 |
| biped_light_nudged | 0 | 0 | 0 | 0 | 0 |
| hand_turned | 0 | 0 | 0 | 0 | 0 |
| hand_closed | 0 | 0 | 0 | 0 | 0 |
| female_legs_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 0 | 0 | 0 | 0 | 0 |
| head_off0p5 | 0 | 0 | 0 | 0 | 0 |
| head_off2 | 0 | 0 | 0 | 0 | 0 |
| head_off5 | 0 | 0 | 0 | 0 | 0 |
| hand_off0p5 | 0 | 0 | 0 | 0 | 0 |
| hand_off2 | 1 | 1 | 0 | 0 | 0 |
| hand_off5 | 5 | 5 | 0 | 0 | 0 |
| female_turn7_up | 0 | 0 | 0 | 0 | 0 |
| female_turn7_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 0 | 0 | 0 | 0 | 0 |
| female_turn30_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| male_objscale | 0 | 0 | 0 | 2 ⚠ | 2 ⚠ |
| heavy_flipped | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |

### Weight from an unrelated part, mean (%) — ✅ USE

Next finger, other leg: a real leak.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| biped_heavy | 0.50 | 0.50 | 0.50 | 0.29 | 0.29 |
| body_male_realistic | 0.24 | 0.24 | 0.24 | 0.20 ⚠ | 0.20 ⚠ |
| body_female_stylized | 0.31 | 0.31 | 0.31 | 0.25 ⚠ | 0.25 ⚠ |
| hand_realistic | 0.63 | 0.63 | 0.63 | 0.55 | 0.55 |
| foot_realistic | 1.48 | 1.48 | 1.48 | 1.13 | 1.13 |
| quad_dog | 0.03 | 0.03 | 0.03 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 0.62 | 0.62 | 0.62 | 0.41 ⚠ | 0.41 ⚠ |
| head_stylized | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| biped_light_tiny | ❌ | 0.10 | 0.10 | 0.06 | 0.06 |
| biped_light_huge | 0.10 | 0.10 | 0.10 | 0.06 | 0.06 |
| body_male_tiny | ❌ | 0.24 | 0.24 | 0.42 ⚠ | 0.42 ⚠ |
| body_male_huge | 0.24 | 0.24 | 0.24 | 0.42 ⚠ | 0.42 ⚠ |
| body_male_eyes | 0.22 | 0.22 | 0.22 | 0.18 ⚠ | 0.18 ⚠ |
| body_male_face | 0.24 | 0.24 | 0.24 | 0.20 ⚠ | 0.20 ⚠ |
| biped_light_loose | 0.08 | 0.08 | 0.08 | 0.08 ⚠ | 0.08 ⚠ |
| biped_light_floating | 0.10 ⚠ | 0.10 | 0.10 | 0.09 ⚠ | 0.09 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 0.12 | 0.09 ⚠ | 0.09 ⚠ |
| body_male_neckcut | 0.35 | 0.35 | 0.35 | 0.30 ⚠ | 0.30 ⚠ |
| biped_heavy_dressed | 0.41 | 0.41 | 0.41 | 0.27 ⚠ | 0.27 ⚠ |
| body_male_shell_sep | 0.21 | 0.21 | 0.21 | 0.18 ⚠ | 0.18 ⚠ |
| body_male_shell_joined | 0.21 | 0.21 | 0.21 | 0.18 ⚠ | 0.18 ⚠ |
| biped_light_legs_together | 0.11 | 0.11 | 0.11 | 0.17 | 0.14 |
| biped_light_arm_on_torso | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| biped_heavy_dense200k | 0.57 | 0.57 | 0.57 | 0.34 | 0.34 |
| biped_heavy_dense500k | ❌ | 0.57 | 0.57 | 0.34 | 0.34 |
| biped_light_far8 | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| biped_light_far100 | ❌ | ❌ | 0.10 | 0.10 | 0.10 |
| body_male_far8 | 3.40 | 3.40 | 0.24 | 0.20 ⚠ | 0.20 ⚠ |
| body_male_far100 | 13.03 | 13.03 | 0.24 | 0.20 ⚠ | 0.20 ⚠ |
| hand_far8 | 15.50 | 15.50 | 0.63 | 0.55 | 0.55 |
| hand_far100 | 30.73 | 30.73 | 0.63 | 0.55 | 0.55 |
| hand_nudged | 0.63 | 0.63 | 0.63 | 0.55 | 0.55 |
| biped_light_nudged | 0.10 | 0.10 | 0.10 | 0.10 | 0.10 |
| hand_turned | 0.63 | 0.63 | 0.63 | 0.59 | 0.59 |
| hand_closed | 0.70 | 0.70 | 0.70 | 0.59 | 0.59 |
| female_legs_touch | 0.31 | 0.31 | 0.31 | 0.25 ⚠ | 0.25 ⚠ |
| heavy_arm_touch | 0.49 | 0.49 | 0.49 | 0.32 | 0.30 |
| head_off0p5 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| head_off2 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| head_off5 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| hand_off0p5 | 0.63 | 0.63 | 0.63 | 0.55 | 0.55 |
| hand_off2 | 0.77 | 0.77 | 0.63 | 0.55 | 0.55 |
| hand_off5 | 9.22 | 9.22 | 0.63 | 0.55 | 0.55 |
| female_turn7_up | 0.31 | 0.31 | 0.31 | 0.24 | 0.24 |
| female_turn7_tilt | 0.31 | 0.31 | 0.31 | 0.24 ⚠ | 0.24 ⚠ |
| female_turn30_up | 0.31 | 0.31 | 0.31 | 0.23 | 0.23 |
| female_turn30_tilt | 0.31 | 0.31 | 0.31 | 0.25 ⚠ | 0.25 ⚠ |
| male_objscale | 0.24 | 0.24 | 0.24 | 0.42 ⚠ | 0.42 ⚠ |
| heavy_flipped | 0.50 | 0.50 | 0.50 | 0.29 ⚠ | 0.29 ⚠ |
| dog_groups_other | 0.03 | 0.03 | 0.03 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.31 | 0.31 | 0.31 | 0.25 ⚠ | 0.25 ⚠ |

### Neighbouring fingers or toes, mean (%) — ✅ USE

Mean over the points of those parts.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | - | - | - | - | - |
| biped_heavy | 0.89 | 0.89 | 0.89 | 0.31 | 0.31 |
| body_male_realistic | 1.40 | 1.40 | 1.40 | 1.06 ⚠ | 1.06 ⚠ |
| body_female_stylized | 1.63 | 1.63 | 1.63 | 1.25 ⚠ | 1.25 ⚠ |
| hand_realistic | 1.12 | 1.12 | 1.12 | 0.97 | 0.97 |
| foot_realistic | 3.98 | 3.98 | 3.98 | 3.03 | 3.03 |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | - | - | - | - |
| biped_light_huge | - | - | - | - | - |
| body_male_tiny | ❌ | 1.40 | 1.40 | 1.10 ⚠ | 1.10 ⚠ |
| body_male_huge | 1.40 | 1.40 | 1.40 | 1.10 ⚠ | 1.10 ⚠ |
| body_male_eyes | 1.40 | 1.40 | 1.40 | 1.06 ⚠ | 1.06 ⚠ |
| body_male_face | 1.40 | 1.40 | 1.40 | 1.06 ⚠ | 1.06 ⚠ |
| biped_light_loose | - | - | - | - ⚠ | - ⚠ |
| biped_light_floating | - ⚠ | - | - | - ⚠ | - ⚠ |
| biped_light_holes | - | - | - | - ⚠ | - ⚠ |
| body_male_neckcut | 1.40 | 1.40 | 1.40 | 1.07 ⚠ | 1.07 ⚠ |
| biped_heavy_dressed | 0.89 | 0.89 | 0.89 | 0.22 ⚠ | 0.22 ⚠ |
| body_male_shell_sep | 1.40 | 1.40 | 1.40 | 1.05 ⚠ | 1.05 ⚠ |
| body_male_shell_joined | 1.40 | 1.40 | 1.40 | 1.05 ⚠ | 1.05 ⚠ |
| biped_light_legs_together | - | - | - | - | - |
| biped_light_arm_on_torso | - | - | - | - | - |
| biped_heavy_dense200k | 0.95 | 0.95 | 0.95 | 0.40 | 0.40 |
| biped_heavy_dense500k | ❌ | 0.95 | 0.95 | 0.40 | 0.40 |
| biped_light_far8 | - | - | - | - | - |
| biped_light_far100 | ❌ | ❌ | - | - | - |
| body_male_far8 | 10.12 | 10.12 | 1.40 | 1.06 ⚠ | 1.06 ⚠ |
| body_male_far100 | 19.56 | 19.56 | 1.40 | 1.06 ⚠ | 1.06 ⚠ |
| hand_far8 | 23.64 | 23.64 | 1.12 | 0.97 | 0.97 |
| hand_far100 | 37.63 | 37.63 | 1.12 | 0.97 | 0.97 |
| hand_nudged | 1.12 | 1.12 | 1.12 | 0.97 | 0.97 |
| biped_light_nudged | - | - | - | - | - |
| hand_turned | 1.12 | 1.12 | 1.12 | 1.05 | 1.05 |
| hand_closed | 1.24 | 1.24 | 1.24 | 1.06 | 1.05 |
| female_legs_touch | 1.68 | 1.68 | 1.68 | 1.23 ⚠ | 1.23 ⚠ |
| heavy_arm_touch | 0.89 | 0.89 | 0.89 | 0.27 | 0.27 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 1.12 | 1.12 | 1.12 | 0.97 | 0.97 |
| hand_off2 | 1.38 | 1.38 | 1.12 | 0.97 | 0.97 |
| hand_off5 | 15.67 | 15.67 | 1.12 | 0.97 | 0.97 |
| female_turn7_up | 1.63 | 1.63 | 1.63 | 1.21 | 1.21 |
| female_turn7_tilt | 1.63 | 1.63 | 1.63 | 1.18 ⚠ | 1.18 ⚠ |
| female_turn30_up | 1.63 | 1.63 | 1.63 | 1.17 | 1.17 |
| female_turn30_tilt | 1.63 | 1.63 | 1.63 | 1.21 ⚠ | 1.21 ⚠ |
| male_objscale | 1.40 | 1.40 | 1.40 | 1.10 ⚠ | 1.10 ⚠ |
| heavy_flipped | 0.89 | 0.89 | 0.89 | 0.31 ⚠ | 0.31 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 1.63 | 1.63 | 1.63 | 1.25 ⚠ | 1.25 ⚠ |

### The other leg, mean (%) — ✅ USE

Mean over the points of the legs.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.26 | 0.26 | 0.26 | 0.25 | 0.25 |
| biped_heavy | 0.29 | 0.29 | 0.29 | 0.40 | 0.40 |
| body_male_realistic | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_female_stylized | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_realistic | - | - | - | - | - |
| foot_realistic | - | - | - | - | - |
| quad_dog | 0.05 | 0.05 | 0.05 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 0.11 | 0.11 | 0.11 | 0.06 ⚠ | 0.06 ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 0.26 | 0.26 | 0.15 | 0.15 |
| biped_light_huge | 0.26 | 0.26 | 0.26 | 0.15 | 0.15 |
| body_male_tiny | ❌ | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_huge | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_eyes | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_face | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_loose | 0.26 | 0.26 | 0.26 | 0.25 ⚠ | 0.25 ⚠ |
| biped_light_floating | 0.26 ⚠ | 0.26 | 0.26 | 0.24 ⚠ | 0.24 ⚠ |
| biped_light_holes | 0.30 | 0.30 | 0.30 | 0.22 ⚠ | 0.22 ⚠ |
| body_male_neckcut | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_heavy_dressed | 0.33 | 0.33 | 0.33 | 0.49 ⚠ | 0.49 ⚠ |
| body_male_shell_sep | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_shell_joined | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_legs_together | 0.29 | 0.29 | 0.29 | 0.42 | 0.35 |
| biped_light_arm_on_torso | 0.26 | 0.26 | 0.26 | 0.25 | 0.25 |
| biped_heavy_dense200k | 0.35 | 0.35 | 0.35 | 0.41 | 0.41 |
| biped_heavy_dense500k | ❌ | 0.35 | 0.35 | 0.41 | 0.41 |
| biped_light_far8 | 0.27 | 0.27 | 0.26 | 0.25 | 0.25 |
| biped_light_far100 | ❌ | ❌ | 0.26 | 0.25 | 0.25 |
| body_male_far8 | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_far100 | 0.23 | 0.23 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| hand_far8 | - | - | - | - | - |
| hand_far100 | - | - | - | - | - |
| hand_nudged | - | - | - | - | - |
| biped_light_nudged | 0.26 | 0.26 | 0.26 | 0.25 | 0.25 |
| hand_turned | - | - | - | - | - |
| hand_closed | - | - | - | - | - |
| female_legs_touch | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| heavy_arm_touch | 0.29 | 0.29 | 0.29 | 0.40 | 0.40 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | - | - | - | - | - |
| hand_off2 | - | - | - | - | - |
| hand_off5 | - | - | - | - | - |
| female_turn7_up | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| female_turn7_tilt | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| female_turn30_up | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| female_turn30_tilt | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| male_objscale | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| heavy_flipped | 0.29 | 0.29 | 0.29 | 0.40 ⚠ | 0.40 ⚠ |
| dog_groups_other | 0.05 | 0.05 | 0.05 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |

## Per case: use with care

† = not valid on this case (flat wing: joint zones too small).

### Points to repaint (%) — ⚠ WITH CARE

No weight, over 10 % from an unrelated part or a wrong segment of the same limb, or on an all or nothing border. A lower bound: it knows nothing of beauty. Fixed limits, chosen, not tuned.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.8 | 0.8 | 0.8 | 0.2 | 0.2 |
| biped_heavy | 2.0 | 2.0 | 2.0 | 1.2 | 1.2 |
| body_male_realistic | 3.4 | 3.4 | 3.4 | 4.5 ⚠ | 4.5 ⚠ |
| body_female_stylized | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |
| hand_realistic | 1.3 | 1.3 | 1.3 | 3.0 | 3.0 |
| foot_realistic | 4.2 | 4.2 | 4.2 | 2.4 | 2.4 |
| quad_dog | 14.1 | 14.1 | 14.1 | 10.5 ⚠ | 10.5 ⚠ |
| wing_bird | 32.7 † | 32.7 † | 32.7 † | 30.6 † ⚠ | 30.4 † ⚠ |
| head_stylized | 1.4 | 1.4 | 1.4 | 0.3 | 0.3 |
| biped_light_tiny | ❌ | 0.8 | 0.8 | 2.0 | 2.0 |
| biped_light_huge | 0.8 | 0.8 | 0.8 | 2.0 | 2.0 |
| body_male_tiny | ❌ | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| body_male_huge | 3.4 | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| body_male_eyes | 3.1 | 3.1 | 3.1 | 4.1 ⚠ | 4.1 ⚠ |
| body_male_face | 3.8 | 3.8 | 3.8 | 5.7 ⚠ | 5.8 ⚠ |
| biped_light_loose | 0.6 | 0.6 | 0.6 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_floating | 3.1 ⚠ | 0.7 | 0.7 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_holes | 1.1 | 1.1 | 1.1 | 0.2 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 4.9 | 4.9 | 4.9 | 6.6 ⚠ | 6.6 ⚠ |
| biped_heavy_dressed | 1.7 | 1.7 | 1.7 | 1.1 ⚠ | 1.1 ⚠ |
| body_male_shell_sep | 3.0 | 3.0 | 3.0 | 4.1 ⚠ | 4.0 ⚠ |
| body_male_shell_joined | 3.0 | 3.0 | 3.0 | 4.1 ⚠ | 4.0 ⚠ |
| biped_light_legs_together | 0.8 | 0.8 | 0.8 | 0.5 | 0.3 |
| biped_light_arm_on_torso | 1.4 | 1.4 | 1.4 | 0.2 | 0.2 |
| biped_heavy_dense200k | 2.0 | 2.0 | 2.0 | 1.1 | 1.1 |
| biped_heavy_dense500k | ❌ | 2.0 | 2.0 | 1.1 | 1.1 |
| biped_light_far8 | 7.4 | 7.4 | 0.8 | 0.2 | 0.2 |
| biped_light_far100 | ❌ | ❌ | 0.8 | 0.2 | 0.2 |
| body_male_far8 | 21.9 | 21.9 | 3.4 | 4.5 ⚠ | 4.5 ⚠ |
| body_male_far100 | 35.6 | 35.6 | 3.4 | 4.5 ⚠ | 4.5 ⚠ |
| hand_far8 | 39.4 | 39.4 | 1.3 | 3.0 | 3.0 |
| hand_far100 | 56.1 | 56.1 | 1.3 | 3.0 | 3.0 |
| hand_nudged | 1.3 | 1.3 | 1.3 | 3.0 | 3.0 |
| biped_light_nudged | 0.8 | 0.8 | 0.8 | 0.2 | 0.2 |
| hand_turned | 1.3 | 1.3 | 1.3 | 3.2 | 3.2 |
| hand_closed | 1.9 | 1.9 | 1.9 | 3.2 | 3.2 |
| female_legs_touch | 2.1 | 2.1 | 2.1 | 2.3 ⚠ | 2.3 ⚠ |
| heavy_arm_touch | 1.8 | 1.8 | 1.8 | 1.3 | 1.3 |
| head_off0p5 | 0.1 | 0.1 | 0.1 | 0.3 | 0.3 |
| head_off2 | 0.0 | 0.0 | 1.6 | 0.3 | 0.3 |
| head_off5 | 0.0 | 0.0 | 1.6 | 0.3 | 0.3 |
| hand_off0p5 | 1.3 | 1.3 | 1.3 | 3.0 | 3.0 |
| hand_off2 | 18.7 | 18.7 | 1.3 | 3.0 | 3.0 |
| hand_off5 | 33.6 | 33.6 | 1.3 | 3.0 | 3.0 |
| female_turn7_up | 2.2 | 2.2 | 2.2 | 2.3 | 2.3 |
| female_turn7_tilt | 2.2 | 2.2 | 2.2 | 2.2 ⚠ | 2.3 ⚠ |
| female_turn30_up | 2.2 | 2.2 | 2.2 | 2.2 | 2.2 |
| female_turn30_tilt | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |
| male_objscale | 3.4 | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| heavy_flipped | 3.2 | 3.2 | 3.2 | 1.2 ⚠ | 1.2 ⚠ |
| dog_groups_other | 14.1 | 14.1 | 14.1 | 10.5 ⚠ | 10.5 ⚠ |
| female_groups_stale | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |

### ... of which leaks and wrong segment (%) — ⚠ WITH CARE

Without the border points.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| biped_heavy | 2.0 | 2.0 | 2.0 | 1.2 | 1.2 |
| body_male_realistic | 3.4 | 3.4 | 3.4 | 4.2 ⚠ | 4.2 ⚠ |
| body_female_stylized | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |
| hand_realistic | 1.3 | 1.3 | 1.3 | 1.1 | 1.1 |
| foot_realistic | 4.2 | 4.2 | 4.2 | 2.4 | 2.4 |
| quad_dog | 0.2 | 0.2 | 0.2 | 0.0 ⚠ | 0.0 ⚠ |
| wing_bird | 22.4 † | 22.4 † | 22.4 † | 22.1 † ⚠ | 22.1 † ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_tiny | ❌ | 0.2 | 0.2 | 2.0 | 2.0 |
| biped_light_huge | 0.2 | 0.2 | 0.2 | 2.0 | 2.0 |
| body_male_tiny | ❌ | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| body_male_huge | 3.4 | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| body_male_eyes | 3.1 | 3.1 | 3.1 | 3.8 ⚠ | 3.8 ⚠ |
| body_male_face | 3.4 | 3.4 | 3.4 | 4.2 ⚠ | 4.2 ⚠ |
| biped_light_loose | 0.1 | 0.1 | 0.1 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_floating | 2.5 ⚠ | 0.1 | 0.1 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_holes | 0.2 | 0.2 | 0.2 | 0.2 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 4.9 | 4.9 | 4.9 | 6.2 ⚠ | 6.2 ⚠ |
| biped_heavy_dressed | 1.7 | 1.7 | 1.7 | 1.1 ⚠ | 1.1 ⚠ |
| body_male_shell_sep | 3.0 | 3.0 | 3.0 | 3.7 ⚠ | 3.7 ⚠ |
| body_male_shell_joined | 3.0 | 3.0 | 3.0 | 3.7 ⚠ | 3.7 ⚠ |
| biped_light_legs_together | 0.2 | 0.2 | 0.2 | 0.5 | 0.3 |
| biped_light_arm_on_torso | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| biped_heavy_dense200k | 2.0 | 2.0 | 2.0 | 1.1 | 1.1 |
| biped_heavy_dense500k | ❌ | 2.0 | 2.0 | 1.1 | 1.1 |
| biped_light_far8 | 7.4 | 7.4 | 0.2 | 0.2 | 0.2 |
| biped_light_far100 | ❌ | ❌ | 0.2 | 0.2 | 0.2 |
| body_male_far8 | 21.9 | 21.9 | 3.4 | 4.2 ⚠ | 4.2 ⚠ |
| body_male_far100 | 35.6 | 35.6 | 3.4 | 4.2 ⚠ | 4.2 ⚠ |
| hand_far8 | 39.4 | 39.4 | 1.3 | 1.1 | 1.1 |
| hand_far100 | 56.1 | 56.1 | 1.3 | 1.1 | 1.1 |
| hand_nudged | 1.3 | 1.3 | 1.3 | 1.1 | 1.1 |
| biped_light_nudged | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| hand_turned | 1.3 | 1.3 | 1.3 | 1.1 | 1.1 |
| hand_closed | 1.9 | 1.9 | 1.9 | 1.3 | 1.3 |
| female_legs_touch | 2.1 | 2.1 | 2.1 | 2.3 ⚠ | 2.3 ⚠ |
| heavy_arm_touch | 1.8 | 1.8 | 1.8 | 1.3 | 1.3 |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_off0p5 | 1.3 | 1.3 | 1.3 | 1.1 | 1.1 |
| hand_off2 | 18.7 | 18.7 | 1.3 | 1.1 | 1.1 |
| hand_off5 | 33.6 | 33.6 | 1.3 | 1.1 | 1.1 |
| female_turn7_up | 2.2 | 2.2 | 2.2 | 2.3 | 2.3 |
| female_turn7_tilt | 2.2 | 2.2 | 2.2 | 2.2 ⚠ | 2.3 ⚠ |
| female_turn30_up | 2.2 | 2.2 | 2.2 | 2.2 | 2.2 |
| female_turn30_tilt | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |
| male_objscale | 3.4 | 3.4 | 3.4 | 8.6 ⚠ | 8.6 ⚠ |
| heavy_flipped | 3.2 | 3.2 | 3.2 | 1.2 ⚠ | 1.2 ⚠ |
| dog_groups_other | 0.2 | 0.2 | 0.2 | 0.0 ⚠ | 0.0 ⚠ |
| female_groups_stale | 2.2 | 2.2 | 2.2 | 2.4 ⚠ | 2.4 ⚠ |

### ... of which on an all or nothing border (%) — ⚠ WITH CARE

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.6 | 0.6 | 0.6 | 0.0 | 0.0 |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| body_female_stylized | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| quad_dog | 13.9 | 13.9 | 13.9 | 10.5 ⚠ | 10.5 ⚠ |
| wing_bird | 10.3 | 10.3 | 10.3 | 8.7 ⚠ | 8.4 ⚠ |
| head_stylized | 1.4 | 1.4 | 1.4 | 0.3 | 0.3 |
| biped_light_tiny | ❌ | 0.6 | 0.6 | 0.0 | 0.0 |
| biped_light_huge | 0.6 | 0.6 | 0.6 | 0.0 | 0.0 |
| body_male_tiny | ❌ | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| body_male_face | 0.4 | 0.4 | 0.4 | 1.5 ⚠ | 1.6 ⚠ |
| biped_light_loose | 0.5 | 0.5 | 0.5 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 0.6 ⚠ | 0.6 | 0.6 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 0.9 | 0.9 | 0.9 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 0.4 ⚠ | 0.4 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| biped_light_legs_together | 0.6 | 0.6 | 0.6 | 0.0 | 0.0 |
| biped_light_arm_on_torso | 1.2 | 1.2 | 1.2 | 0.0 | 0.0 |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_far8 | 0.0 | 0.0 | 0.6 | 0.0 | 0.0 |
| biped_light_far100 | ❌ | ❌ | 0.6 | 0.0 | 0.0 |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 0.3 ⚠ | 0.3 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| hand_far100 | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| hand_nudged | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| biped_light_nudged | 0.6 | 0.6 | 0.6 | 0.0 | 0.0 |
| hand_turned | 0.0 | 0.0 | 0.0 | 2.2 | 2.2 |
| hand_closed | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| female_legs_touch | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off0p5 | 0.1 | 0.1 | 0.1 | 0.3 | 0.3 |
| head_off2 | 0.0 | 0.0 | 1.6 | 0.3 | 0.3 |
| head_off5 | 0.0 | 0.0 | 1.6 | 0.3 | 0.3 |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| hand_off2 | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| hand_off5 | 0.0 | 0.0 | 0.0 | 1.9 | 1.9 |
| female_turn7_up | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_turn7_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| female_turn30_up | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| female_turn30_tilt | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| dog_groups_other | 13.9 | 13.9 | 13.9 | 10.5 ⚠ | 10.5 ⚠ |
| female_groups_stale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |

### All or nothing borders (%) — ⚠ WITH CARE

Of the edges where the leading bone segment changes, the share across which more than 0.9 of the weight changes hands. 100 = no blend at all. Catches no blend, not a blend that is only too narrow.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 |
| biped_heavy | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| body_male_realistic | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 1.3 ⚠ |
| body_female_stylized | 0.1 | 0.1 | 0.1 | 0.0 ⚠ | 0.0 ⚠ |
| hand_realistic | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| quad_dog | 14.3 | 14.3 | 14.3 | 11.3 ⚠ | 11.3 ⚠ |
| wing_bird | 14.7 | 14.7 | 14.7 | 11.0 ⚠ | 10.7 ⚠ |
| head_stylized | 2.0 | 2.0 | 2.0 | 0.5 | 0.5 |
| biped_light_tiny | ❌ | 1.0 | 1.0 | 0.0 | 0.0 |
| biped_light_huge | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 |
| body_male_tiny | ❌ | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_huge | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_eyes | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 1.3 ⚠ |
| body_male_face | 0.7 | 0.7 | 0.7 | 4.2 ⚠ | 4.7 ⚠ |
| biped_light_loose | 1.0 | 1.0 | 1.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_floating | 1.0 ⚠ | 1.0 | 1.0 | 0.0 ⚠ | 0.0 ⚠ |
| biped_light_holes | 1.6 | 1.6 | 1.6 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_neckcut | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 1.3 ⚠ |
| biped_heavy_dressed | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| body_male_shell_sep | 0.0 | 0.0 | 0.0 | 1.4 ⚠ | 1.2 ⚠ |
| body_male_shell_joined | 0.0 | 0.0 | 0.0 | 1.4 ⚠ | 1.2 ⚠ |
| biped_light_legs_together | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 |
| biped_light_arm_on_torso | 1.9 | 1.9 | 1.9 | 0.0 | 0.0 |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_far8 | 0.0 | 0.0 | 1.0 | 0.0 | 0.0 |
| biped_light_far100 | ❌ | ❌ | 1.0 | 0.0 | 0.0 |
| body_male_far8 | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 1.3 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 0.0 | 1.3 ⚠ | 1.3 ⚠ |
| hand_far8 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| hand_far100 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| hand_nudged | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| biped_light_nudged | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 |
| hand_turned | 0.0 | 0.0 | 0.0 | 3.5 | 3.5 |
| hand_closed | 0.0 | 0.0 | 0.0 | 3.0 | 3.0 |
| female_legs_touch | 0.1 | 0.1 | 0.1 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_arm_touch | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off0p5 | 0.2 | 0.2 | 0.2 | 0.5 | 0.5 |
| head_off2 | 0.0 | 0.0 | 2.3 | 0.5 | 0.5 |
| head_off5 | 0.0 | 0.0 | 2.3 | 0.5 | 0.5 |
| hand_off0p5 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| hand_off2 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| hand_off5 | 0.0 | 0.0 | 0.0 | 3.1 | 3.1 |
| female_turn7_up | 0.1 | 0.1 | 0.1 | 0.0 | 0.0 |
| female_turn7_tilt | 0.1 | 0.1 | 0.1 | 0.1 ⚠ | 0.1 ⚠ |
| female_turn30_up | 0.1 | 0.1 | 0.1 | 0.0 | 0.0 |
| female_turn30_tilt | 0.1 | 0.1 | 0.1 | 0.0 ⚠ | 0.0 ⚠ |
| male_objscale | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| heavy_flipped | 0.0 | 0.0 | 0.0 | 0.0 ⚠ | 0.0 ⚠ |
| dog_groups_other | 14.3 | 14.3 | 14.3 | 11.3 ⚠ | 11.3 ⚠ |
| female_groups_stale | 0.1 | 0.1 | 0.1 | 0.0 ⚠ | 0.0 ⚠ |

### All or nothing borders, limit 0.7 instead of 0.9 (%) — ⚠ WITH CARE

Shows how much the limit matters.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 28.6 | 28.6 | 28.6 | 8.9 | 8.9 |
| biped_heavy | 6.9 | 6.9 | 6.9 | 4.5 | 4.7 |
| body_male_realistic | 7.5 | 7.5 | 7.5 | 7.0 ⚠ | 7.0 ⚠ |
| body_female_stylized | 0.1 | 0.1 | 0.1 | 2.3 ⚠ | 2.3 ⚠ |
| hand_realistic | 19.2 | 19.2 | 19.2 | 19.3 | 19.3 |
| foot_realistic | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| quad_dog | 42.2 | 42.2 | 42.2 | 28.5 ⚠ | 28.5 ⚠ |
| wing_bird | 33.8 | 33.8 | 33.8 | 26.3 ⚠ | 26.3 ⚠ |
| head_stylized | 6.1 | 6.1 | 6.1 | 3.9 | 3.9 |
| biped_light_tiny | ❌ | 28.6 | 28.6 | 1.9 | 1.9 |
| biped_light_huge | 28.6 | 28.6 | 28.6 | 1.9 | 1.9 |
| body_male_tiny | ❌ | 7.5 | 7.5 | 1.4 ⚠ | 1.4 ⚠ |
| body_male_huge | 7.5 | 7.5 | 7.5 | 1.4 ⚠ | 1.4 ⚠ |
| body_male_eyes | 7.5 | 7.5 | 7.5 | 7.0 ⚠ | 7.0 ⚠ |
| body_male_face | 8.1 | 8.1 | 8.1 | 9.5 ⚠ | 9.9 ⚠ |
| biped_light_loose | 28.6 | 28.6 | 28.6 | 8.7 ⚠ | 8.7 ⚠ |
| biped_light_floating | 28.6 ⚠ | 28.6 | 28.6 | 9.9 ⚠ | 9.9 ⚠ |
| biped_light_holes | 23.4 | 23.4 | 23.4 | 9.7 ⚠ | 9.7 ⚠ |
| body_male_neckcut | 8.3 | 8.3 | 8.3 | 8.3 ⚠ | 8.2 ⚠ |
| biped_heavy_dressed | 5.0 | 5.0 | 5.0 | 5.9 ⚠ | 5.9 ⚠ |
| body_male_shell_sep | 6.2 | 6.2 | 6.2 | 6.7 ⚠ | 7.3 ⚠ |
| body_male_shell_joined | 6.9 | 6.9 | 6.9 | 6.7 ⚠ | 7.3 ⚠ |
| biped_light_legs_together | 28.6 | 28.6 | 28.6 | 8.8 | 8.8 |
| biped_light_arm_on_torso | 25.7 | 25.7 | 25.7 | 7.1 | 7.1 |
| biped_heavy_dense200k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_heavy_dense500k | ❌ | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_far8 | 12.9 | 12.9 | 28.6 | 8.9 | 8.9 |
| biped_light_far100 | ❌ | ❌ | 28.6 | 8.9 | 8.9 |
| body_male_far8 | 0.0 | 0.0 | 7.5 | 7.0 ⚠ | 7.0 ⚠ |
| body_male_far100 | 0.0 | 0.0 | 7.5 | 7.0 ⚠ | 7.0 ⚠ |
| hand_far8 | 0.0 | 0.0 | 19.2 | 19.3 | 19.3 |
| hand_far100 | 0.0 | 0.0 | 19.2 | 19.4 | 19.4 |
| hand_nudged | 19.2 | 19.2 | 19.2 | 19.3 | 19.3 |
| biped_light_nudged | 28.6 | 28.6 | 28.6 | 8.9 | 8.9 |
| hand_turned | 19.2 | 19.2 | 19.2 | 18.8 | 18.8 |
| hand_closed | 19.4 | 19.4 | 19.4 | 16.3 | 16.3 |
| female_legs_touch | 0.7 | 0.7 | 0.7 | 3.2 ⚠ | 3.2 ⚠ |
| heavy_arm_touch | 5.7 | 5.7 | 5.7 | 3.5 | 4.1 |
| head_off0p5 | 1.9 | 1.9 | 1.9 | 3.9 | 3.9 |
| head_off2 | 0.1 | 0.1 | 6.5 | 3.9 | 3.9 |
| head_off5 | 0.0 | 0.0 | 6.4 | 3.9 | 3.9 |
| hand_off0p5 | 19.2 | 19.2 | 19.2 | 19.3 | 19.3 |
| hand_off2 | 1.5 | 1.5 | 19.2 | 19.3 | 19.3 |
| hand_off5 | 0.0 | 0.0 | 19.2 | 19.3 | 19.3 |
| female_turn7_up | 0.1 | 0.1 | 0.1 | 2.3 | 2.3 |
| female_turn7_tilt | 0.1 | 0.1 | 0.1 | 4.3 ⚠ | 4.3 ⚠ |
| female_turn30_up | 0.1 | 0.1 | 0.1 | 2.7 | 2.7 |
| female_turn30_tilt | 0.1 | 0.1 | 0.1 | 2.8 ⚠ | 2.8 ⚠ |
| male_objscale | 7.5 | 7.5 | 7.5 | 1.4 ⚠ | 1.4 ⚠ |
| heavy_flipped | 6.1 | 6.1 | 6.1 | 4.5 ⚠ | 4.7 ⚠ |
| dog_groups_other | 42.2 | 42.2 | 42.2 | 28.5 ⚠ | 28.5 ⚠ |
| female_groups_stale | 0.1 | 0.1 | 0.1 | 2.3 ⚠ | 2.3 ⚠ |

### Places to repaint — ⚠ WITH CARE

Separate areas made of the points to repaint.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 3 | 3 | 3 | 1 | 1 |
| biped_heavy | 9 | 9 | 9 | 9 | 9 |
| body_male_realistic | 15 | 15 | 15 | 19 ⚠ | 19 ⚠ |
| body_female_stylized | 15 | 15 | 15 | 14 ⚠ | 14 ⚠ |
| hand_realistic | 3 | 3 | 3 | 7 | 7 |
| foot_realistic | 2 | 2 | 2 | 5 | 5 |
| quad_dog | 17 | 17 | 17 | 8 ⚠ | 8 ⚠ |
| wing_bird | 15 † | 15 † | 15 † | 15 † ⚠ | 15 † ⚠ |
| head_stylized | 26 | 26 | 26 | 5 | 5 |
| biped_light_tiny | ❌ | 3 | 3 | 5 | 5 |
| biped_light_huge | 3 | 3 | 3 | 5 | 5 |
| body_male_tiny | ❌ | 15 | 15 | 22 ⚠ | 22 ⚠ |
| body_male_huge | 15 | 15 | 15 | 22 ⚠ | 22 ⚠ |
| body_male_eyes | 15 | 15 | 15 | 19 ⚠ | 19 ⚠ |
| body_male_face | 32 | 32 | 32 | 33 ⚠ | 34 ⚠ |
| biped_light_loose | 3 | 3 | 3 | 1 ⚠ | 1 ⚠ |
| biped_light_floating | 5 ⚠ | 3 | 3 | 1 ⚠ | 1 ⚠ |
| biped_light_holes | 4 | 4 | 4 | 1 ⚠ | 1 ⚠ |
| body_male_neckcut | 15 | 15 | 15 | 23 ⚠ | 23 ⚠ |
| biped_heavy_dressed | 10 | 10 | 10 | 10 ⚠ | 10 ⚠ |
| body_male_shell_sep | 15 | 15 | 15 | 21 ⚠ | 21 ⚠ |
| body_male_shell_joined | 15 | 15 | 15 | 21 ⚠ | 21 ⚠ |
| biped_light_legs_together | 3 | 3 | 3 | 3 | 2 |
| biped_light_arm_on_torso | 5 | 5 | 5 | 1 | 1 |
| biped_heavy_dense200k | 9 | 9 | 9 | 13 | 13 |
| biped_heavy_dense500k | ❌ | 9 | 9 | 11 | 11 |
| biped_light_far8 | 9 | 9 | 3 | 1 | 1 |
| biped_light_far100 | ❌ | ❌ | 3 | 1 | 1 |
| body_male_far8 | 20 | 20 | 15 | 19 ⚠ | 19 ⚠ |
| body_male_far100 | 5 | 5 | 15 | 19 ⚠ | 19 ⚠ |
| hand_far8 | 2 | 2 | 3 | 7 | 7 |
| hand_far100 | 3 | 3 | 3 | 7 | 7 |
| hand_nudged | 3 | 3 | 3 | 7 | 7 |
| biped_light_nudged | 3 | 3 | 3 | 1 | 1 |
| hand_turned | 3 | 3 | 3 | 6 | 6 |
| hand_closed | 2 | 2 | 2 | 6 | 6 |
| female_legs_touch | 16 | 16 | 16 | 14 ⚠ | 14 ⚠ |
| heavy_arm_touch | 9 | 9 | 9 | 11 | 11 |
| head_off0p5 | 3 | 3 | 3 | 5 | 5 |
| head_off2 | 0 | 0 | 27 | 5 | 5 |
| head_off5 | 0 | 0 | 27 | 5 | 5 |
| hand_off0p5 | 3 | 3 | 3 | 7 | 7 |
| hand_off2 | 10 | 10 | 3 | 7 | 7 |
| hand_off5 | 4 | 4 | 3 | 7 | 7 |
| female_turn7_up | 15 | 15 | 15 | 14 | 14 |
| female_turn7_tilt | 15 | 15 | 15 | 13 ⚠ | 13 ⚠ |
| female_turn30_up | 15 | 15 | 15 | 15 | 15 |
| female_turn30_tilt | 15 | 15 | 15 | 14 ⚠ | 14 ⚠ |
| male_objscale | 15 | 15 | 15 | 22 ⚠ | 22 ⚠ |
| heavy_flipped | 10 | 10 | 10 | 9 ⚠ | 9 ⚠ |
| dog_groups_other | 17 | 17 | 17 | 8 ⚠ | 8 ⚠ |
| female_groups_stale | 15 | 15 | 15 | 14 ⚠ | 14 ⚠ |

### Weakest joint — ⚠ WITH CARE

Share of the segment that follows its own joint; 1 is best.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.84 | 0.84 | 0.84 | 0.84 | 0.84 |
| biped_heavy | 0.86 | 0.86 | 0.86 | 0.84 | 0.84 |
| body_male_realistic | 0.73 | 0.73 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| body_female_stylized | 0.70 | 0.70 | 0.70 | 0.61 ⚠ | 0.61 ⚠ |
| hand_realistic | 0.81 | 0.81 | 0.81 | 0.70 | 0.70 |
| foot_realistic | 0.33 | 0.33 | 0.33 | 0.33 | 0.33 |
| quad_dog | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| wing_bird | 0.67 | 0.67 | 0.67 | 0.67 ⚠ | 0.67 ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 0.84 | 0.84 | 0.84 | 0.84 |
| biped_light_huge | 0.84 | 0.84 | 0.84 | 0.84 | 0.84 |
| body_male_tiny | ❌ | 0.73 | 0.73 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_huge | 0.73 | 0.73 | 0.73 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_eyes | 0.73 | 0.73 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| body_male_face | 0.73 | 0.73 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| biped_light_loose | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| biped_light_floating | 0.84 ⚠ | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| biped_light_holes | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| body_male_neckcut | 0.73 | 0.73 | 0.73 | 0.73 ⚠ | 0.73 ⚠ |
| biped_heavy_dressed | 0.86 | 0.86 | 0.86 | 0.84 ⚠ | 0.84 ⚠ |
| body_male_shell_sep | 0.73 | 0.73 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| body_male_shell_joined | 0.73 | 0.73 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| biped_light_legs_together | 0.84 | 0.84 | 0.84 | 0.84 | 0.84 |
| biped_light_arm_on_torso | 0.84 | 0.84 | 0.84 | 0.84 | 0.84 |
| biped_heavy_dense200k | 0.85 | 0.85 | 0.85 | 0.83 | 0.83 |
| biped_heavy_dense500k | ❌ | 0.85 | 0.85 | 0.83 | 0.83 |
| biped_light_far8 | 0.00 | 0.00 | 0.84 | 0.84 | 0.84 |
| biped_light_far100 | ❌ | ❌ | 0.84 | 0.84 | 0.84 |
| body_male_far8 | 0.00 | 0.00 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| body_male_far100 | 0.00 | 0.00 | 0.73 | 0.54 ⚠ | 0.54 ⚠ |
| hand_far8 | 0.00 | 0.00 | 0.81 | 0.70 | 0.70 |
| hand_far100 | 0.00 | 0.00 | 0.81 | 0.70 | 0.70 |
| hand_nudged | 0.81 | 0.81 | 0.81 | 0.70 | 0.70 |
| biped_light_nudged | 0.84 | 0.84 | 0.84 | 0.84 | 0.84 |
| hand_turned | 0.81 | 0.81 | 0.81 | 0.70 | 0.70 |
| hand_closed | 0.81 | 0.81 | 0.81 | 0.65 | 0.65 |
| female_legs_touch | 0.69 | 0.69 | 0.69 | 0.61 ⚠ | 0.61 ⚠ |
| heavy_arm_touch | 0.86 | 0.86 | 0.86 | 0.84 | 0.84 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 0.81 | 0.81 | 0.81 | 0.70 | 0.70 |
| hand_off2 | 0.39 | 0.39 | 0.81 | 0.70 | 0.70 |
| hand_off5 | 0.00 | 0.00 | 0.81 | 0.70 | 0.70 |
| female_turn7_up | 0.70 | 0.70 | 0.70 | 0.61 | 0.61 |
| female_turn7_tilt | 0.70 | 0.70 | 0.70 | 0.61 ⚠ | 0.61 ⚠ |
| female_turn30_up | 0.70 | 0.70 | 0.70 | 0.61 | 0.61 |
| female_turn30_tilt | 0.70 | 0.70 | 0.70 | 0.61 ⚠ | 0.61 ⚠ |
| male_objscale | 0.73 | 0.73 | 0.73 | 0.00 ⚠ | 0.00 ⚠ |
| heavy_flipped | 0.64 | 0.64 | 0.64 | 0.84 ⚠ | 0.84 ⚠ |
| dog_groups_other | 0.84 | 0.84 | 0.84 | 0.84 ⚠ | 0.84 ⚠ |
| female_groups_stale | 0.70 | 0.70 | 0.70 | 0.61 ⚠ | 0.61 ⚠ |

### Weight from the wrong segment of the same limb, mean (%) — ⚠ WITH CARE

Forearm weight on the upper arm.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.12 | 0.12 | 0.12 | 0.11 | 0.11 |
| biped_heavy | 0.01 | 0.01 | 0.01 | 0.08 | 0.08 |
| body_male_realistic | 1.63 | 1.63 | 1.63 | 4.03 ⚠ | 4.03 ⚠ |
| body_female_stylized | 0.66 | 0.66 | 0.66 | 1.30 ⚠ | 1.32 ⚠ |
| hand_realistic | 0.06 | 0.06 | 0.06 | 0.07 | 0.07 |
| foot_realistic | 0.03 | 0.03 | 0.03 | 0.18 | 0.18 |
| quad_dog | 0.66 | 0.66 | 0.66 | 0.13 ⚠ | 0.13 ⚠ |
| wing_bird | 12.61 † | 12.61 † | 12.61 † | 10.68 † ⚠ | 10.69 † ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 0.12 | 0.12 | 1.03 | 1.03 |
| biped_light_huge | 0.12 | 0.12 | 0.12 | 1.03 | 1.03 |
| body_male_tiny | ❌ | 1.63 | 1.63 | 12.72 ⚠ | 12.72 ⚠ |
| body_male_huge | 1.62 | 1.62 | 1.62 | 12.72 ⚠ | 12.72 ⚠ |
| body_male_eyes | 1.63 | 1.63 | 1.63 | 4.03 ⚠ | 4.03 ⚠ |
| body_male_face | 1.63 | 1.63 | 1.63 | 4.03 ⚠ | 4.03 ⚠ |
| biped_light_loose | 0.12 | 0.12 | 0.12 | 0.13 ⚠ | 0.13 ⚠ |
| biped_light_floating | 0.12 ⚠ | 0.12 | 0.12 | 0.11 ⚠ | 0.11 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 0.12 | 0.11 ⚠ | 0.11 ⚠ |
| body_male_neckcut | 1.63 | 1.63 | 1.63 | 3.35 ⚠ | 3.35 ⚠ |
| biped_heavy_dressed | 0.03 | 0.03 | 0.03 | 0.26 ⚠ | 0.26 ⚠ |
| body_male_shell_sep | 1.63 | 1.63 | 1.63 | 4.05 ⚠ | 4.05 ⚠ |
| body_male_shell_joined | 1.63 | 1.63 | 1.63 | 4.05 ⚠ | 4.05 ⚠ |
| biped_light_legs_together | 0.12 | 0.12 | 0.12 | 0.11 | 0.11 |
| biped_light_arm_on_torso | 0.12 | 0.12 | 0.12 | 0.11 | 0.11 |
| biped_heavy_dense200k | 0.01 | 0.01 | 0.01 | 0.09 | 0.09 |
| biped_heavy_dense500k | ❌ | 0.01 | 0.01 | 0.09 | 0.09 |
| biped_light_far8 | 6.05 | 6.05 | 0.12 | 0.11 | 0.11 |
| biped_light_far100 | ❌ | ❌ | 0.12 | 0.11 | 0.11 |
| body_male_far8 | 9.54 | 9.54 | 1.63 | 4.03 ⚠ | 4.03 ⚠ |
| body_male_far100 | 22.56 | 22.56 | 1.63 | 4.03 ⚠ | 4.03 ⚠ |
| hand_far8 | 13.58 | 13.58 | 0.06 | 0.07 | 0.07 |
| hand_far100 | 15.29 | 15.29 | 0.06 | 0.07 | 0.07 |
| hand_nudged | 0.06 | 0.06 | 0.06 | 0.07 | 0.07 |
| biped_light_nudged | 0.12 | 0.12 | 0.12 | 0.11 | 0.11 |
| hand_turned | 0.06 | 0.06 | 0.06 | 0.07 | 0.07 |
| hand_closed | 0.06 | 0.06 | 0.06 | 0.08 | 0.08 |
| female_legs_touch | 0.64 | 0.64 | 0.64 | 1.26 ⚠ | 1.27 ⚠ |
| heavy_arm_touch | 0.01 | 0.01 | 0.01 | 0.07 | 0.07 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 0.07 | 0.07 | 0.06 | 0.07 | 0.07 |
| hand_off2 | 5.96 | 5.96 | 0.06 | 0.07 | 0.07 |
| hand_off5 | 12.85 | 12.85 | 0.06 | 0.07 | 0.07 |
| female_turn7_up | 0.66 | 0.66 | 0.66 | 1.26 | 1.27 |
| female_turn7_tilt | 0.66 | 0.66 | 0.66 | 1.27 ⚠ | 1.28 ⚠ |
| female_turn30_up | 0.66 | 0.66 | 0.66 | 1.24 | 1.25 |
| female_turn30_tilt | 0.66 | 0.66 | 0.66 | 1.26 ⚠ | 1.26 ⚠ |
| male_objscale | 1.63 | 1.63 | 1.63 | 12.72 ⚠ | 12.72 ⚠ |
| heavy_flipped | 0.66 | 0.66 | 0.66 | 0.08 ⚠ | 0.08 ⚠ |
| dog_groups_other | 0.66 | 0.66 | 0.66 | 0.13 ⚠ | 0.13 ⚠ |
| female_groups_stale | 0.66 | 0.66 | 0.66 | 1.30 ⚠ | 1.32 ⚠ |

### Worst stretched edge, 30 degree limb turns (times) — ⚠ WITH CARE

Finds hard edges; blind to dead joints.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 1.44 | 1.44 | 1.44 | 1.28 | 1.28 |
| biped_heavy | 1.43 | 1.43 | 1.43 | 1.84 | 1.84 |
| body_male_realistic | 1.52 | 1.52 | 1.52 | 3.17 ⚠ | 3.17 ⚠ |
| body_female_stylized | 1.67 | 1.67 | 1.67 | 4.68 ⚠ | 4.68 ⚠ |
| hand_realistic | 1.61 | 1.61 | 1.61 | 2.72 | 2.72 |
| foot_realistic | 1.37 | 1.37 | 1.37 | 1.59 | 1.59 |
| quad_dog | 1.45 | 1.45 | 1.45 | 1.42 ⚠ | 1.42 ⚠ |
| wing_bird | 1.46 | 1.46 | 1.46 | 1.44 ⚠ | 1.44 ⚠ |
| head_stylized | 1.24 | 1.24 | 1.24 | 2.67 | 2.67 |
| biped_light_tiny | ❌ | 1.44 | 1.44 | 1.27 | 1.27 |
| biped_light_huge | 1.44 | 1.44 | 1.44 | 1.27 | 1.27 |
| body_male_tiny | ❌ | 1.52 | 1.52 | 3.20 ⚠ | 3.20 ⚠ |
| body_male_huge | 1.52 | 1.52 | 1.52 | 3.20 ⚠ | 3.20 ⚠ |
| body_male_eyes | 1.52 | 1.52 | 1.52 | 3.17 ⚠ | 3.17 ⚠ |
| body_male_face | 1.52 | 1.52 | 1.52 | 1.99 ⚠ | 1.99 ⚠ |
| biped_light_loose | 1.44 | 1.44 | 1.44 | 1.28 ⚠ | 1.28 ⚠ |
| biped_light_floating | 1.44 ⚠ | 1.44 | 1.44 | 1.28 ⚠ | 1.28 ⚠ |
| biped_light_holes | 1.44 | 1.44 | 1.44 | 1.28 ⚠ | 1.28 ⚠ |
| body_male_neckcut | 1.52 | 1.52 | 1.52 | 2.10 ⚠ | 2.10 ⚠ |
| biped_heavy_dressed | 1.43 | 1.43 | 1.43 | 2.03 ⚠ | 2.03 ⚠ |
| body_male_shell_sep | 1.52 | 1.52 | 1.52 | 5.92 ⚠ | 5.92 ⚠ |
| body_male_shell_joined | 1.54 | 1.54 | 1.54 | 5.92 ⚠ | 5.92 ⚠ |
| biped_light_legs_together | 1.44 | 1.44 | 1.44 | 1.28 | 1.28 |
| biped_light_arm_on_torso | 1.44 | 1.44 | 1.44 | 1.93 | 1.33 |
| biped_heavy_dense200k | 1.54 | 1.54 | 1.54 | 4.57 | 4.57 |
| biped_heavy_dense500k | ❌ | 1.54 | 1.54 | 7.12 | 7.12 |
| biped_light_far8 | 1.42 | 1.42 | 1.44 | 1.28 | 1.28 |
| biped_light_far100 | ❌ | ❌ | 1.44 | 1.28 | 1.28 |
| body_male_far8 | 1.64 | 1.64 | 1.52 | 3.16 ⚠ | 3.16 ⚠ |
| body_male_far100 | 2.03 | 2.03 | 1.52 | 3.16 ⚠ | 3.16 ⚠ |
| hand_far8 | 1.51 | 1.51 | 1.61 | 2.72 | 2.72 |
| hand_far100 | 1.84 | 1.84 | 1.61 | 2.72 | 2.72 |
| hand_nudged | 1.61 | 1.61 | 1.61 | 2.72 | 2.72 |
| biped_light_nudged | 1.44 | 1.44 | 1.44 | 1.28 | 1.28 |
| hand_turned | 1.61 | 1.61 | 1.61 | 2.18 | 2.18 |
| hand_closed | 1.61 | 1.61 | 1.61 | 2.66 | 2.66 |
| female_legs_touch | 1.70 | 1.70 | 1.70 | 4.41 ⚠ | 4.41 ⚠ |
| heavy_arm_touch | 1.42 | 1.42 | 1.42 | 6.03 | 6.94 |
| head_off0p5 | 1.32 | 1.32 | 1.32 | 2.67 | 2.67 |
| head_off2 | 1.32 | 1.32 | 1.24 | 2.67 | 2.67 |
| head_off5 | 1.23 | 1.23 | 1.24 | 2.67 | 2.67 |
| hand_off0p5 | 1.61 | 1.61 | 1.61 | 2.72 | 2.72 |
| hand_off2 | 1.62 | 1.62 | 1.61 | 2.72 | 2.72 |
| hand_off5 | 1.87 | 1.87 | 1.61 | 2.72 | 2.72 |
| female_turn7_up | 1.67 | 1.67 | 1.67 | 4.85 | 4.85 |
| female_turn7_tilt | 1.67 | 1.67 | 1.67 | 4.68 ⚠ | 4.68 ⚠ |
| female_turn30_up | 1.67 | 1.67 | 1.67 | 5.19 | 5.19 |
| female_turn30_tilt | 1.67 | 1.67 | 1.67 | 4.58 ⚠ | 4.58 ⚠ |
| male_objscale | 1.52 | 1.52 | 1.52 | 3.20 ⚠ | 3.20 ⚠ |
| heavy_flipped | 1.74 | 1.74 | 1.74 | 1.84 ⚠ | 1.84 ⚠ |
| dog_groups_other | 1.45 | 1.45 | 1.45 | 1.42 ⚠ | 1.42 ⚠ |
| female_groups_stale | 1.67 | 1.67 | 1.67 | 4.68 ⚠ | 4.68 ⚠ |

### Edge stretch over all poses, worst edge (times) — ⚠ WITH CARE

One edge decides it.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 2.20 | 2.20 | 2.20 | 1.96 | 1.96 |
| biped_heavy | 2.99 | 2.99 | 2.99 | 3.87 | 3.87 |
| body_male_realistic | 2.71 | 2.71 | 2.71 | 17.25 ⚠ | 17.25 ⚠ |
| body_female_stylized | 3.18 | 3.18 | 3.18 | 6.65 ⚠ | 6.65 ⚠ |
| hand_realistic | 2.89 | 2.89 | 2.89 | 4.32 | 4.32 |
| foot_realistic | 2.63 | 2.63 | 2.63 | 2.39 | 2.39 |
| quad_dog | 2.74 | 2.74 | 2.74 | 2.87 ⚠ | 2.87 ⚠ |
| wing_bird | 2.59 | 2.59 | 2.59 | 2.27 ⚠ | 2.27 ⚠ |
| head_stylized | 11.95 | 11.95 | 11.95 | 18.14 | 18.43 |
| biped_light_tiny | ❌ | 2.20 | 2.20 | 1.91 | 1.91 |
| biped_light_huge | 2.20 | 2.20 | 2.20 | 1.91 | 1.91 |
| body_male_tiny | ❌ | 2.71 | 2.71 | 17.29 ⚠ | 17.29 ⚠ |
| body_male_huge | 2.71 | 2.71 | 2.71 | 17.29 ⚠ | 17.29 ⚠ |
| body_male_eyes | 2.71 | 2.71 | 2.71 | 17.28 ⚠ | 17.25 ⚠ |
| body_male_face | 2.71 | 2.71 | 2.71 | 7.13 ⚠ | 7.13 ⚠ |
| biped_light_loose | 2.20 | 2.20 | 2.20 | 2.01 ⚠ | 2.01 ⚠ |
| biped_light_floating | 2.20 ⚠ | 2.20 | 2.20 | 1.98 ⚠ | 1.98 ⚠ |
| biped_light_holes | 2.17 | 2.17 | 2.17 | 2.06 ⚠ | 2.06 ⚠ |
| body_male_neckcut | 2.71 | 2.71 | 2.71 | 5.36 ⚠ | 5.36 ⚠ |
| biped_heavy_dressed | 3.03 | 3.03 | 3.03 | 4.09 ⚠ | 4.09 ⚠ |
| body_male_shell_sep | 2.71 | 2.71 | 2.71 | 23.83 ⚠ | 23.83 ⚠ |
| body_male_shell_joined | 2.71 | 2.71 | 2.71 | 23.83 ⚠ | 23.83 ⚠ |
| biped_light_legs_together | 2.26 | 2.26 | 2.26 | 2.12 | 2.13 |
| biped_light_arm_on_torso | 2.23 | 2.23 | 2.23 | 3.41 | 2.69 |
| biped_heavy_dense200k | 2.94 | 2.94 | 2.94 | 9.46 | 9.46 |
| biped_heavy_dense500k | ❌ | 2.93 | 2.93 | 13.26 | 13.25 |
| biped_light_far8 | 2.20 | 2.20 | 2.20 | 1.96 | 1.96 |
| biped_light_far100 | ❌ | ❌ | 2.20 | 1.96 | 1.96 |
| body_male_far8 | 3.42 | 3.42 | 2.71 | 17.24 ⚠ | 17.23 ⚠ |
| body_male_far100 | 6.94 | 6.94 | 2.71 | 17.20 ⚠ | 17.20 ⚠ |
| hand_far8 | 3.31 | 3.31 | 2.89 | 4.32 | 4.32 |
| hand_far100 | 3.42 | 3.42 | 2.90 | 4.32 | 4.32 |
| hand_nudged | 2.89 | 2.89 | 2.89 | 4.32 | 4.32 |
| biped_light_nudged | 2.20 | 2.20 | 2.20 | 1.96 | 1.96 |
| hand_turned | 2.89 | 2.89 | 2.89 | 3.68 | 3.68 |
| hand_closed | 2.89 | 2.89 | 2.89 | 4.25 | 4.25 |
| female_legs_touch | 3.55 | 3.55 | 3.55 | 6.34 ⚠ | 6.34 ⚠ |
| heavy_arm_touch | 2.99 | 2.99 | 2.99 | 14.73 | 17.05 |
| head_off0p5 | 8.19 | 8.19 | 8.19 | 18.14 | 18.43 |
| head_off2 | 4.56 | 4.56 | 12.23 | 18.14 | 18.43 |
| head_off5 | 3.44 | 3.44 | 12.23 | 18.14 | 18.43 |
| hand_off0p5 | 2.89 | 2.89 | 2.89 | 4.32 | 4.32 |
| hand_off2 | 2.56 | 2.56 | 2.89 | 4.32 | 4.32 |
| hand_off5 | 2.80 | 2.80 | 2.89 | 4.32 | 4.32 |
| female_turn7_up | 3.18 | 3.18 | 3.18 | 6.88 | 6.88 |
| female_turn7_tilt | 3.18 | 3.18 | 3.18 | 7.25 ⚠ | 7.27 ⚠ |
| female_turn30_up | 3.18 | 3.18 | 3.18 | 6.53 | 6.53 |
| female_turn30_tilt | 3.18 | 3.18 | 3.18 | 5.23 ⚠ | 5.23 ⚠ |
| male_objscale | 2.71 | 2.71 | 2.71 | 17.29 ⚠ | 17.29 ⚠ |
| heavy_flipped | 2.99 | 2.99 | 2.99 | 3.87 ⚠ | 3.87 ⚠ |
| dog_groups_other | 2.74 | 2.74 | 2.74 | 2.87 ⚠ | 2.87 ⚠ |
| female_groups_stale | 3.18 | 3.18 | 3.18 | 6.65 ⚠ | 6.65 ⚠ |

### Segment volume change at single joint bends, mean (%) — ⚠ WITH CARE

Smaller keeps more volume. Weights without blend score well here.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 4.5 | 4.5 | 4.5 | 4.8 | 4.8 |
| biped_heavy | 5.7 | 5.7 | 5.7 | 5.3 | 5.3 |
| body_male_realistic | 8.0 | 8.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| body_female_stylized | 6.6 | 6.6 | 6.6 | 5.2 ⚠ | 5.2 ⚠ |
| hand_realistic | 10.4 | 10.4 | 10.4 | 10.6 | 10.6 |
| foot_realistic | 6.2 | 6.2 | 6.2 | 5.1 | 5.1 |
| quad_dog | 5.7 | 5.7 | 5.7 | 5.2 ⚠ | 5.2 ⚠ |
| wing_bird | 9.4 | 9.4 | 9.4 | 6.3 ⚠ | 6.3 ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 4.5 | 4.5 | 5.7 | 5.7 |
| biped_light_huge | 4.5 | 4.5 | 4.5 | 5.7 | 5.7 |
| body_male_tiny | ❌ | 8.0 | 8.0 | 8.2 ⚠ | 8.2 ⚠ |
| body_male_huge | 8.0 | 8.0 | 8.0 | 8.2 ⚠ | 8.2 ⚠ |
| body_male_eyes | 8.0 | 8.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| body_male_face | 8.0 | 8.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| biped_light_loose | 4.5 | 4.5 | 4.5 | 4.8 ⚠ | 4.8 ⚠ |
| biped_light_floating | 4.5 ⚠ | 4.5 | 4.5 | 4.8 ⚠ | 4.8 ⚠ |
| biped_light_holes | 9.5 | 9.5 | 9.5 | 9.7 ⚠ | 9.7 ⚠ |
| body_male_neckcut | 8.0 | 8.0 | 8.0 | 8.0 ⚠ | 8.0 ⚠ |
| biped_heavy_dressed | 5.7 | 5.7 | 5.7 | 5.6 ⚠ | 5.6 ⚠ |
| body_male_shell_sep | 8.0 | 8.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| body_male_shell_joined | 8.0 | 8.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| biped_light_legs_together | 4.4 | 4.4 | 4.4 | 4.6 | 4.7 |
| biped_light_arm_on_torso | 3.5 | 3.5 | 3.5 | 5.0 | 3.7 |
| biped_heavy_dense200k | 4.4 | 4.4 | 4.4 | 4.0 | 4.0 |
| biped_heavy_dense500k | ❌ | 4.5 | 4.5 | 4.0 | 4.0 |
| biped_light_far8 | 8.6 | 8.6 | 4.5 | 4.8 | 4.8 |
| biped_light_far100 | ❌ | ❌ | 4.5 | 4.8 | 4.8 |
| body_male_far8 | 32.2 | 32.2 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| body_male_far100 | 32.0 | 32.0 | 8.0 | 7.7 ⚠ | 7.7 ⚠ |
| hand_far8 | 49.4 | 49.4 | 10.4 | 10.6 | 10.6 |
| hand_far100 | 47.7 | 47.7 | 10.4 | 10.6 | 10.6 |
| hand_nudged | 10.3 | 10.3 | 10.3 | 10.5 | 10.5 |
| biped_light_nudged | 4.5 | 4.5 | 4.5 | 4.8 | 4.8 |
| hand_turned | 10.4 | 10.4 | 10.4 | 10.3 | 10.3 |
| hand_closed | 10.3 | 10.3 | 10.3 | 10.5 | 10.5 |
| female_legs_touch | 6.1 | 6.1 | 6.1 | 5.0 ⚠ | 5.0 ⚠ |
| heavy_arm_touch | 5.7 | 5.7 | 5.7 | 5.8 | 5.6 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 10.4 | 10.4 | 10.4 | 10.6 | 10.6 |
| hand_off2 | 21.4 | 21.4 | 10.4 | 10.6 | 10.6 |
| hand_off5 | 50.4 | 50.4 | 10.4 | 10.6 | 10.6 |
| female_turn7_up | 6.6 | 6.6 | 6.6 | 5.3 | 5.2 |
| female_turn7_tilt | 6.6 | 6.6 | 6.6 | 5.3 ⚠ | 5.3 ⚠ |
| female_turn30_up | 6.6 | 6.6 | 6.6 | 5.3 | 5.3 |
| female_turn30_tilt | 6.6 | 6.6 | 6.6 | 5.3 ⚠ | 5.3 ⚠ |
| male_objscale | 8.0 | 8.0 | 8.0 | 8.2 ⚠ | 8.2 ⚠ |
| heavy_flipped | 8.1 | 8.1 | 8.1 | 5.3 ⚠ | 5.3 ⚠ |
| dog_groups_other | 5.7 | 5.7 | 5.7 | 5.2 ⚠ | 5.2 ⚠ |
| female_groups_stale | 6.6 | 6.6 | 6.6 | 5.2 ⚠ | 5.2 ⚠ |

### Segment volume change, worst segment (%) — ⚠ WITH CARE

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 14 | 14 | 14 | 14 | 14 |
| biped_heavy | 23 | 23 | 23 | 21 | 21 |
| body_male_realistic | 39 | 39 | 39 | 33 ⚠ | 33 ⚠ |
| body_female_stylized | 31 | 31 | 31 | 29 ⚠ | 29 ⚠ |
| hand_realistic | 34 | 34 | 34 | 39 | 39 |
| foot_realistic | 19 | 19 | 19 | 18 | 18 |
| quad_dog | 29 | 29 | 29 | 30 ⚠ | 30 ⚠ |
| wing_bird | 36 | 36 | 36 | 25 ⚠ | 25 ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 14 | 14 | 17 | 17 |
| biped_light_huge | 14 | 14 | 14 | 17 | 17 |
| body_male_tiny | ❌ | 39 | 39 | 33 ⚠ | 33 ⚠ |
| body_male_huge | 39 | 39 | 39 | 33 ⚠ | 33 ⚠ |
| body_male_eyes | 39 | 39 | 39 | 33 ⚠ | 33 ⚠ |
| body_male_face | 39 | 39 | 39 | 33 ⚠ | 33 ⚠ |
| biped_light_loose | 14 | 14 | 14 | 14 ⚠ | 14 ⚠ |
| biped_light_floating | 14 ⚠ | 14 | 14 | 13 ⚠ | 13 ⚠ |
| biped_light_holes | 29 | 29 | 29 | 32 ⚠ | 32 ⚠ |
| body_male_neckcut | 39 | 39 | 39 | 35 ⚠ | 35 ⚠ |
| biped_heavy_dressed | 23 | 23 | 23 | 21 ⚠ | 21 ⚠ |
| body_male_shell_sep | 39 | 39 | 39 | 34 ⚠ | 34 ⚠ |
| body_male_shell_joined | 39 | 39 | 39 | 34 ⚠ | 34 ⚠ |
| biped_light_legs_together | 14 | 14 | 14 | 14 | 14 |
| biped_light_arm_on_torso | 14 | 14 | 14 | 19 | 11 |
| biped_heavy_dense200k | 18 | 18 | 18 | 14 | 14 |
| biped_heavy_dense500k | ❌ | 18 | 18 | 14 | 14 |
| biped_light_far8 | 49 | 49 | 14 | 14 | 14 |
| biped_light_far100 | ❌ | ❌ | 14 | 14 | 14 |
| body_male_far8 | 89 | 89 | 39 | 33 ⚠ | 33 ⚠ |
| body_male_far100 | 94 | 94 | 39 | 33 ⚠ | 33 ⚠ |
| hand_far8 | 96 | 96 | 34 | 39 | 39 |
| hand_far100 | 97 | 97 | 34 | 39 | 39 |
| hand_nudged | 34 | 34 | 34 | 39 | 39 |
| biped_light_nudged | 14 | 14 | 14 | 14 | 14 |
| hand_turned | 34 | 34 | 34 | 37 | 37 |
| hand_closed | 35 | 35 | 35 | 38 | 38 |
| female_legs_touch | 25 | 25 | 25 | 29 ⚠ | 29 ⚠ |
| heavy_arm_touch | 23 | 23 | 23 | 25 | 23 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 34 | 34 | 34 | 39 | 39 |
| hand_off2 | 57 | 57 | 34 | 39 | 39 |
| hand_off5 | 97 | 97 | 34 | 39 | 39 |
| female_turn7_up | 31 | 31 | 31 | 30 | 30 |
| female_turn7_tilt | 31 | 31 | 31 | 30 ⚠ | 30 ⚠ |
| female_turn30_up | 31 | 31 | 31 | 30 | 30 |
| female_turn30_tilt | 31 | 31 | 31 | 28 ⚠ | 28 ⚠ |
| male_objscale | 39 | 39 | 39 | 33 ⚠ | 33 ⚠ |
| heavy_flipped | 34 | 34 | 34 | 21 ⚠ | 21 ⚠ |
| dog_groups_other | 29 | 29 | 29 | 30 ⚠ | 30 ⚠ |
| female_groups_stale | 31 | 31 | 31 | 29 ⚠ | 29 ⚠ |

### Change in self intersections, all poses — ⚠ WITH CARE

Also counts normal contact. Up to 40,000 faces.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 64 | 64 | 64 | 47 | 47 |
| biped_heavy | 316 | 316 | 316 | 352 | 352 |
| body_male_realistic | 821 | 822 | 822 | 780 ⚠ | 780 ⚠ |
| body_female_stylized | 1859 | 1859 | 1859 | 1963 ⚠ | 1944 ⚠ |
| hand_realistic | 302 | 302 | 302 | 294 | 294 |
| foot_realistic | 0 | 0 | 0 | 11 | 11 |
| quad_dog | 119 | 119 | 119 | 136 ⚠ | 136 ⚠ |
| wing_bird | 119 | 119 | 119 | 111 ⚠ | 114 ⚠ |
| head_stylized | -56 | -56 | -56 | -19 | -21 |
| biped_light_tiny | ❌ | 64 | 64 | 4 | 4 |
| biped_light_huge | 64 | 64 | 64 | 4 | 4 |
| body_male_tiny | ❌ | 822 | 822 | 623 ⚠ | 623 ⚠ |
| body_male_huge | 822 | 822 | 822 | 623 ⚠ | 623 ⚠ |
| body_male_eyes | 912 | 913 | 913 | 836 ⚠ | 817 ⚠ |
| body_male_face | 683 | 683 | 683 | 632 ⚠ | 632 ⚠ |
| biped_light_loose | 55 | 55 | 55 | 36 ⚠ | 36 ⚠ |
| biped_light_floating | 92 ⚠ | 64 | 64 | 47 ⚠ | 47 ⚠ |
| biped_light_holes | 36 | 36 | 36 | 31 ⚠ | 31 ⚠ |
| body_male_neckcut | 613 | 613 | 613 | 558 ⚠ | 558 ⚠ |
| biped_heavy_dressed | 1143 | 1143 | 1143 | 802 ⚠ | 800 ⚠ |
| body_male_shell_sep | 1238 | 1239 | 1239 | 1313 ⚠ | 1510 ⚠ |
| body_male_shell_joined | 2944 | 2945 | 2945 | 1313 ⚠ | 1510 ⚠ |
| biped_light_legs_together | 36 | 36 | 36 | 27 | 27 |
| biped_light_arm_on_torso | 46 | 46 | 46 | 22 | 22 |
| biped_heavy_dense200k | - | - | - | - | - |
| biped_heavy_dense500k | ❌ | - | - | - | - |
| biped_light_far8 | 33 | 33 | 63 | 47 | 47 |
| biped_light_far100 | ❌ | ❌ | 62 | 44 | 44 |
| body_male_far8 | 862 | 864 | 901 | 857 ⚠ | 857 ⚠ |
| body_male_far100 | 892 | 892 | 899 | 854 ⚠ | 854 ⚠ |
| hand_far8 | 242 | 242 | 302 | 294 | 294 |
| hand_far100 | 334 | 334 | 302 | 294 | 294 |
| hand_nudged | 302 | 302 | 302 | 294 | 294 |
| biped_light_nudged | 64 | 64 | 64 | 47 | 47 |
| hand_turned | 302 | 302 | 302 | 309 | 309 |
| hand_closed | 279 | 279 | 279 | 287 | 287 |
| female_legs_touch | 2284 | 2284 | 2284 | 2364 ⚠ | 2344 ⚠ |
| heavy_arm_touch | 374 | 374 | 374 | 913 | 730 |
| head_off0p5 | -41 | -41 | -41 | -22 | -22 |
| head_off2 | -70 | -70 | -59 | -24 | -24 |
| head_off5 | -88 | -88 | -57 | -22 | -22 |
| hand_off0p5 | 302 | 302 | 302 | 294 | 294 |
| hand_off2 | 233 | 233 | 302 | 294 | 294 |
| hand_off5 | 219 | 219 | 302 | 294 | 294 |
| female_turn7_up | 1867 | 1867 | 1867 | 1967 | 1966 |
| female_turn7_tilt | 1885 | 1885 | 1885 | 1989 ⚠ | 1974 ⚠ |
| female_turn30_up | 1873 | 1873 | 1873 | 1947 | 1898 |
| female_turn30_tilt | 1875 | 1875 | 1875 | 1949 ⚠ | 1965 ⚠ |
| male_objscale | 821 | 822 | 822 | 623 ⚠ | 623 ⚠ |
| heavy_flipped | 247 | 247 | 247 | 361 ⚠ | 361 ⚠ |
| dog_groups_other | 119 | 119 | 119 | 136 ⚠ | 136 ⚠ |
| female_groups_stale | 1859 | 1859 | 1859 | 1963 ⚠ | 1944 ⚠ |

### Roughness, 99th percentile — ⚠ WITH CARE

Distance from the average of the neighbours; noise raises it.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.429 | 0.429 | 0.429 | 0.342 | 0.342 |
| biped_heavy | 0.250 | 0.250 | 0.250 | 0.253 | 0.253 |
| body_male_realistic | 0.201 | 0.201 | 0.201 | 0.219 ⚠ | 0.219 ⚠ |
| body_female_stylized | 0.146 | 0.146 | 0.146 | 0.178 ⚠ | 0.177 ⚠ |
| hand_realistic | 0.224 | 0.224 | 0.224 | 0.289 | 0.289 |
| foot_realistic | 0.133 | 0.133 | 0.133 | 0.148 | 0.148 |
| quad_dog | 0.484 | 0.484 | 0.484 | 0.480 ⚠ | 0.480 ⚠ |
| wing_bird | 0.461 | 0.461 | 0.461 | 0.455 ⚠ | 0.455 ⚠ |
| head_stylized | 0.401 | 0.401 | 0.401 | 0.385 | 0.388 |
| biped_light_tiny | ❌ | 0.429 | 0.429 | 0.285 | 0.285 |
| biped_light_huge | 0.429 | 0.429 | 0.429 | 0.285 | 0.285 |
| body_male_tiny | ❌ | 0.201 | 0.201 | 0.164 ⚠ | 0.164 ⚠ |
| body_male_huge | 0.201 | 0.201 | 0.201 | 0.164 ⚠ | 0.164 ⚠ |
| body_male_eyes | 0.198 | 0.198 | 0.198 | 0.212 ⚠ | 0.212 ⚠ |
| body_male_face | 0.325 | 0.325 | 0.325 | 0.422 ⚠ | 0.425 ⚠ |
| biped_light_loose | 0.424 | 0.424 | 0.424 | 0.335 ⚠ | 0.335 ⚠ |
| biped_light_floating | 0.429 ⚠ | 0.429 | 0.429 | 0.339 ⚠ | 0.339 ⚠ |
| biped_light_holes | 0.427 | 0.427 | 0.427 | 0.367 ⚠ | 0.367 ⚠ |
| body_male_neckcut | 0.212 | 0.212 | 0.212 | 0.233 ⚠ | 0.233 ⚠ |
| biped_heavy_dressed | 0.219 | 0.219 | 0.219 | 0.225 ⚠ | 0.225 ⚠ |
| body_male_shell_sep | 0.198 | 0.198 | 0.198 | 0.232 ⚠ | 0.238 ⚠ |
| body_male_shell_joined | 0.198 | 0.198 | 0.198 | 0.232 ⚠ | 0.238 ⚠ |
| biped_light_legs_together | 0.429 | 0.429 | 0.429 | 0.342 | 0.342 |
| biped_light_arm_on_torso | 0.458 | 0.458 | 0.458 | 0.375 | 0.371 |
| biped_heavy_dense200k | 0.013 | 0.013 | 0.013 | 0.039 | 0.039 |
| biped_heavy_dense500k | ❌ | 0.005 | 0.005 | 0.031 | 0.031 |
| biped_light_far8 | 0.379 | 0.379 | 0.429 | 0.342 | 0.342 |
| biped_light_far100 | ❌ | ❌ | 0.429 | 0.342 | 0.342 |
| body_male_far8 | 0.069 | 0.069 | 0.201 | 0.219 ⚠ | 0.219 ⚠ |
| body_male_far100 | 0.009 | 0.009 | 0.202 | 0.218 ⚠ | 0.218 ⚠ |
| hand_far8 | 0.077 | 0.077 | 0.224 | 0.289 | 0.289 |
| hand_far100 | 0.039 | 0.039 | 0.224 | 0.289 | 0.289 |
| hand_nudged | 0.224 | 0.224 | 0.224 | 0.289 | 0.289 |
| biped_light_nudged | 0.429 | 0.429 | 0.429 | 0.342 | 0.342 |
| hand_turned | 0.224 | 0.224 | 0.224 | 0.276 | 0.276 |
| hand_closed | 0.233 | 0.233 | 0.233 | 0.291 | 0.291 |
| female_legs_touch | 0.156 | 0.156 | 0.156 | 0.188 ⚠ | 0.185 ⚠ |
| heavy_arm_touch | 0.255 | 0.255 | 0.255 | 0.267 | 0.256 |
| head_off0p5 | 0.310 | 0.310 | 0.310 | 0.385 | 0.388 |
| head_off2 | 0.220 | 0.220 | 0.401 | 0.385 | 0.388 |
| head_off5 | 0.116 | 0.116 | 0.401 | 0.385 | 0.388 |
| hand_off0p5 | 0.224 | 0.224 | 0.224 | 0.289 | 0.289 |
| hand_off2 | 0.229 | 0.229 | 0.224 | 0.289 | 0.289 |
| hand_off5 | 0.080 | 0.080 | 0.224 | 0.289 | 0.289 |
| female_turn7_up | 0.146 | 0.146 | 0.146 | 0.171 | 0.170 |
| female_turn7_tilt | 0.146 | 0.146 | 0.146 | 0.191 ⚠ | 0.189 ⚠ |
| female_turn30_up | 0.146 | 0.146 | 0.146 | 0.181 | 0.182 |
| female_turn30_tilt | 0.145 | 0.145 | 0.145 | 0.183 ⚠ | 0.183 ⚠ |
| male_objscale | 0.201 | 0.201 | 0.201 | 0.164 ⚠ | 0.164 ⚠ |
| heavy_flipped | 0.244 | 0.244 | 0.244 | 0.253 ⚠ | 0.253 ⚠ |
| dog_groups_other | 0.484 | 0.484 | 0.484 | 0.480 ⚠ | 0.480 ⚠ |
| female_groups_stale | 0.146 | 0.146 | 0.146 | 0.178 ⚠ | 0.177 ⚠ |

### Left and right differ — ⚠ WITH CARE

0 is a perfect mirror; - = mesh or skeleton not symmetric.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_heavy | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| body_male_realistic | 0.004 | 0.004 | 0.004 | 0.003 ⚠ | 0.003 ⚠ |
| body_female_stylized | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| hand_realistic | - | - | - | - | - |
| foot_realistic | - | - | - | - | - |
| quad_dog | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| wing_bird | 0.017 | 0.017 | 0.017 | 0.001 ⚠ | 0.001 ⚠ |
| head_stylized | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_light_tiny | ❌ | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_light_huge | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| body_male_tiny | ❌ | 0.004 | 0.004 | 0.002 ⚠ | 0.002 ⚠ |
| body_male_huge | 0.004 | 0.004 | 0.004 | 0.002 ⚠ | 0.002 ⚠ |
| body_male_eyes | 0.004 | 0.004 | 0.004 | 0.002 ⚠ | 0.003 ⚠ |
| body_male_face | 0.013 | 0.013 | 0.013 | 0.018 ⚠ | 0.018 ⚠ |
| biped_light_loose | 0.017 | 0.017 | 0.017 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_floating | 0.000 ⚠ | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| biped_light_holes | 0.012 | 0.012 | 0.012 | 0.009 ⚠ | 0.009 ⚠ |
| body_male_neckcut | 0.005 | 0.005 | 0.005 | 0.005 ⚠ | 0.005 ⚠ |
| biped_heavy_dressed | 0.001 | 0.001 | 0.001 | 0.000 ⚠ | 0.000 ⚠ |
| body_male_shell_sep | 0.005 | 0.005 | 0.005 | 0.004 ⚠ | 0.005 ⚠ |
| body_male_shell_joined | 0.010 | 0.010 | 0.010 | 0.004 ⚠ | 0.005 ⚠ |
| biped_light_legs_together | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_light_arm_on_torso | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_heavy_dense200k | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_heavy_dense500k | ❌ | 0.000 | 0.000 | 0.000 | 0.000 |
| biped_light_far8 | 0.116 | 0.116 | 0.000 | 0.000 | 0.000 |
| biped_light_far100 | ❌ | ❌ | 0.000 | 0.000 | 0.000 |
| body_male_far8 | 0.163 | 0.163 | 0.004 | 0.003 ⚠ | 0.003 ⚠ |
| body_male_far100 | 0.209 | 0.209 | 0.004 | 0.003 ⚠ | 0.003 ⚠ |
| hand_far8 | - | - | - | - | - |
| hand_far100 | - | - | - | - | - |
| hand_nudged | - | - | - | - | - |
| biped_light_nudged | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hand_turned | - | - | - | - | - |
| hand_closed | - | - | - | - | - |
| female_legs_touch | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| heavy_arm_touch | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| head_off0p5 | 0.019 | 0.019 | 0.019 | 0.000 | 0.000 |
| head_off2 | 0.101 | 0.101 | 0.000 | 0.000 | 0.000 |
| head_off5 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| hand_off0p5 | - | - | - | - | - |
| hand_off2 | - | - | - | - | - |
| hand_off5 | - | - | - | - | - |
| female_turn7_up | 0.000 | 0.000 | 0.000 | 0.011 | 0.010 |
| female_turn7_tilt | 0.000 | 0.000 | 0.000 | 0.011 ⚠ | 0.011 ⚠ |
| female_turn30_up | 0.000 | 0.000 | 0.000 | 0.010 | 0.010 |
| female_turn30_tilt | 0.000 | 0.000 | 0.000 | 0.009 ⚠ | 0.010 ⚠ |
| male_objscale | 0.004 | 0.004 | 0.004 | 0.002 ⚠ | 0.002 ⚠ |
| heavy_flipped | 0.070 | 0.070 | 0.070 | 0.001 ⚠ | 0.001 ⚠ |
| dog_groups_other | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |
| female_groups_stale | 0.000 | 0.000 | 0.000 | 0.000 ⚠ | 0.000 ⚠ |

### Time of the method (s) — ⚠ WITH CARE

Wall clock. The machine was shared: compare only the dense cases.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.010 | 0.033 | 0.053 | 6.414 | 6.456 |
| biped_heavy | 0.271 | 0.356 | 0.664 | 22.336 | 22.566 |
| body_male_realistic | 1.680 | 1.256 | 2.417 | 37.294 ⚠ | 37.141 ⚠ |
| body_female_stylized | 1.182 | 1.048 | 2.378 | 23.897 ⚠ | 23.779 ⚠ |
| hand_realistic | 0.030 | 0.112 | 0.025 | 1.437 | 1.263 |
| foot_realistic | 0.089 | 0.049 | 0.149 | 0.478 | 0.492 |
| quad_dog | 0.024 | 0.043 | 0.026 | 1.636 ⚠ | 1.645 ⚠ |
| wing_bird | 0.014 | 0.024 | 0.058 | 9.872 ⚠ | 10.343 ⚠ |
| head_stylized | 0.345 | 0.472 | 1.231 | 115.196 | 116.183 |
| biped_light_tiny | 0.009 | 0.047 | 0.037 | 11.126 | 11.574 |
| biped_light_huge | 0.012 | 0.066 | 0.037 | 12.348 | 12.490 |
| body_male_tiny | 0.114 | 1.165 | 0.922 | 82.684 ⚠ | 83.696 ⚠ |
| body_male_huge | 0.777 | 2.540 | 1.559 | 90.731 ⚠ | 89.703 ⚠ |
| body_male_eyes | 0.808 | 1.669 | 0.888 | 33.774 ⚠ | 34.110 ⚠ |
| body_male_face | 1.662 | 4.715 | 3.369 | 71.025 ⚠ | 70.102 ⚠ |
| biped_light_loose | 0.013 | 0.038 | 0.046 | 14.614 ⚠ | 14.709 ⚠ |
| biped_light_floating | 0.022 ⚠ | 0.098 | 0.045 | 5.059 ⚠ | 5.202 ⚠ |
| biped_light_holes | 0.013 | 0.049 | 0.040 | 5.379 ⚠ | 5.429 ⚠ |
| body_male_neckcut | 0.498 | 0.460 | 0.788 | 48.540 ⚠ | 48.116 ⚠ |
| biped_heavy_dressed | 0.234 | 0.393 | 0.468 | 25.151 ⚠ | 25.156 ⚠ |
| body_male_shell_sep | 0.553 | 1.917 | 1.232 | 51.781 ⚠ | 50.801 ⚠ |
| body_male_shell_joined | 0.962 | 1.920 | 1.154 | 51.847 ⚠ | 50.995 ⚠ |
| biped_light_legs_together | 0.011 | 0.039 | 0.019 | 5.261 | 5.241 |
| biped_light_arm_on_torso | 0.012 | 0.036 | 0.018 | 5.093 | 5.470 |
| biped_heavy_dense200k | 31.092 | 45.309 | 25.887 | 24.143 | 24.047 |
| biped_heavy_dense500k | 7.446 | 120.563 | 133.148 | 33.719 | 33.684 |
| biped_light_far8 | 0.014 | 0.087 | 0.024 | 5.201 | 5.113 |
| biped_light_far100 | 0.014 | 0.414 | 0.019 | 5.037 | 5.016 |
| body_male_far8 | 0.951 | 0.820 | 1.181 | 31.196 ⚠ | 31.039 ⚠ |
| body_male_far100 | 0.858 | 1.068 | 1.202 | 34.337 ⚠ | 33.774 ⚠ |
| hand_far8 | 0.022 | 0.252 | 0.027 | 1.097 | 1.101 |
| hand_far100 | 0.028 | 0.052 | 0.025 | 1.103 | 1.096 |
| hand_nudged | 0.022 | 0.029 | 0.027 | 1.120 | 1.119 |
| biped_light_nudged | 0.031 | 0.019 | 0.020 | 4.501 | 4.651 |
| hand_turned | 0.020 | 0.053 | 0.025 | 1.152 | 1.152 |
| hand_closed | 0.036 | 0.167 | 0.038 | 1.015 | 0.973 |
| female_legs_touch | 1.026 | 1.115 | 1.060 | 21.081 ⚠ | 20.719 ⚠ |
| heavy_arm_touch | 0.486 | 0.296 | 0.658 | 28.161 | 27.964 |
| head_off0p5 | 0.359 | 0.818 | 0.348 | 97.228 | 99.197 |
| head_off2 | 0.246 | 0.790 | 0.337 | 98.499 | 100.321 |
| head_off5 | 0.190 | 0.493 | 0.241 | 100.844 | 102.901 |
| hand_off0p5 | 0.015 | 0.054 | 0.023 | 1.208 | 1.108 |
| hand_off2 | 0.021 | 0.071 | 0.023 | 1.119 | 1.086 |
| hand_off5 | 0.019 | 0.064 | 0.026 | 1.096 | 1.153 |
| female_turn7_up | 0.796 | 1.361 | 1.046 | 18.804 | 19.600 |
| female_turn7_tilt | 1.190 | 1.795 | 1.109 | 18.416 ⚠ | 18.776 ⚠ |
| female_turn30_up | 0.933 | 1.188 | 0.719 | 17.734 | 18.530 |
| female_turn30_tilt | 0.657 | 1.318 | 0.646 | 20.506 ⚠ | 22.135 ⚠ |
| male_objscale | 0.635 | 1.491 | 1.239 | 76.064 ⚠ | 76.725 ⚠ |
| heavy_flipped | 0.229 | 0.391 | 0.384 | 19.685 ⚠ | 18.763 ⚠ |
| dog_groups_other | 0.013 | 0.063 | 0.025 | 1.620 ⚠ | 1.640 ⚠ |
| female_groups_stale | 0.768 | 2.262 | 1.023 | 18.627 ⚠ | 18.875 ⚠ |

## Per case: information only

### Weight from a joined part beyond the joint zone, mean (%) — ⛔ DO NOT DECIDE ON THIS

Wide hips and shoulders. Often on purpose.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.54 | 0.54 | 0.54 | 0.16 | 0.16 |
| biped_heavy | 0.42 | 0.42 | 0.42 | 0.34 | 0.34 |
| body_male_realistic | 0.45 | 0.45 | 0.45 | 0.84 ⚠ | 0.84 ⚠ |
| body_female_stylized | 0.21 | 0.21 | 0.21 | 0.24 ⚠ | 0.24 ⚠ |
| hand_realistic | 3.26 | 3.26 | 3.26 | 4.40 | 4.40 |
| foot_realistic | 3.94 | 3.94 | 3.94 | 5.29 | 5.29 |
| quad_dog | 0.22 | 0.22 | 0.22 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 0.70 | 0.70 | 0.70 | 0.81 ⚠ | 0.81 ⚠ |
| head_stylized | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| biped_light_tiny | ❌ | 0.54 | 0.54 | 0.86 | 0.86 |
| biped_light_huge | 0.54 | 0.54 | 0.54 | 0.86 | 0.86 |
| body_male_tiny | ❌ | 0.45 | 0.45 | 1.12 ⚠ | 1.12 ⚠ |
| body_male_huge | 0.45 | 0.45 | 0.45 | 1.12 ⚠ | 1.12 ⚠ |
| body_male_eyes | 0.41 | 0.41 | 0.41 | 0.85 ⚠ | 0.84 ⚠ |
| body_male_face | 0.40 | 0.40 | 0.40 | 0.43 ⚠ | 0.43 ⚠ |
| biped_light_loose | 0.44 | 0.44 | 0.44 | 0.15 ⚠ | 0.15 ⚠ |
| biped_light_floating | 0.54 ⚠ | 0.67 | 0.67 | 0.21 ⚠ | 0.21 ⚠ |
| biped_light_holes | 0.60 | 0.60 | 0.60 | 0.16 ⚠ | 0.16 ⚠ |
| body_male_neckcut | 0.58 | 0.58 | 0.58 | 0.63 ⚠ | 0.63 ⚠ |
| biped_heavy_dressed | 0.38 | 0.38 | 0.38 | 0.29 ⚠ | 0.29 ⚠ |
| body_male_shell_sep | 0.41 | 0.41 | 0.41 | 0.89 ⚠ | 0.90 ⚠ |
| body_male_shell_joined | 0.41 | 0.41 | 0.41 | 0.89 ⚠ | 0.90 ⚠ |
| biped_light_legs_together | 0.54 | 0.54 | 0.54 | 0.16 | 0.16 |
| biped_light_arm_on_torso | 0.62 | 0.62 | 0.62 | 0.42 | 0.23 |
| biped_heavy_dense200k | 0.45 | 0.45 | 0.45 | 0.37 | 0.37 |
| biped_heavy_dense500k | ❌ | 0.45 | 0.45 | 0.38 | 0.38 |
| biped_light_far8 | 5.36 | 5.36 | 0.54 | 0.16 | 0.16 |
| biped_light_far100 | ❌ | ❌ | 0.54 | 0.16 | 0.16 |
| body_male_far8 | 4.32 | 4.32 | 0.45 | 0.84 ⚠ | 0.84 ⚠ |
| body_male_far100 | 40.78 | 40.78 | 0.45 | 0.84 ⚠ | 0.84 ⚠ |
| hand_far8 | 23.96 | 23.96 | 3.25 | 4.40 | 4.40 |
| hand_far100 | 31.52 | 31.52 | 3.25 | 4.40 | 4.40 |
| hand_nudged | 3.26 | 3.26 | 3.26 | 4.40 | 4.40 |
| biped_light_nudged | 0.54 | 0.54 | 0.54 | 0.16 | 0.16 |
| hand_turned | 3.25 | 3.25 | 3.25 | 4.31 | 4.31 |
| hand_closed | 3.28 | 3.28 | 3.28 | 4.40 | 4.40 |
| female_legs_touch | 0.20 | 0.20 | 0.20 | 0.24 ⚠ | 0.24 ⚠ |
| heavy_arm_touch | 0.51 | 0.51 | 0.51 | 0.83 | 0.70 |
| head_off0p5 | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| head_off2 | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| head_off5 | 0.02 | 0.02 | 0.01 | 0.02 | 0.02 |
| hand_off0p5 | 3.27 | 3.27 | 3.25 | 4.40 | 4.40 |
| hand_off2 | 5.59 | 5.59 | 3.25 | 4.40 | 4.40 |
| hand_off5 | 21.70 | 21.70 | 3.25 | 4.40 | 4.40 |
| female_turn7_up | 0.21 | 0.21 | 0.21 | 0.24 | 0.24 |
| female_turn7_tilt | 0.21 | 0.21 | 0.21 | 0.22 ⚠ | 0.22 ⚠ |
| female_turn30_up | 0.21 | 0.21 | 0.21 | 0.24 | 0.23 |
| female_turn30_tilt | 0.21 | 0.21 | 0.21 | 0.24 ⚠ | 0.24 ⚠ |
| male_objscale | 0.45 | 0.45 | 0.45 | 1.12 ⚠ | 1.12 ⚠ |
| heavy_flipped | 2.97 | 2.97 | 2.97 | 0.34 ⚠ | 0.34 ⚠ |
| dog_groups_other | 0.22 | 0.22 | 0.22 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.21 | 0.21 | 0.21 | 0.24 ⚠ | 0.24 ⚠ |

### Weight from the wrong part as one number, mean (%) — ⛔ DO NOT DECIDE ON THIS

Mostly measures how wide a blend is.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.65 | 0.65 | 0.65 | 0.26 | 0.26 |
| biped_heavy | 0.92 | 0.92 | 0.92 | 0.63 | 0.63 |
| body_male_realistic | 0.69 | 0.69 | 0.69 | 1.04 ⚠ | 1.04 ⚠ |
| body_female_stylized | 0.51 | 0.51 | 0.51 | 0.49 ⚠ | 0.49 ⚠ |
| hand_realistic | 3.88 | 3.88 | 3.88 | 4.95 | 4.95 |
| foot_realistic | 5.42 | 5.42 | 5.42 | 6.42 | 6.42 |
| quad_dog | 0.26 | 0.26 | 0.26 | 0.00 ⚠ | 0.00 ⚠ |
| wing_bird | 1.32 | 1.32 | 1.32 | 1.23 ⚠ | 1.23 ⚠ |
| head_stylized | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| biped_light_tiny | ❌ | 0.65 | 0.65 | 0.92 | 0.92 |
| biped_light_huge | 0.65 | 0.65 | 0.65 | 0.91 | 0.91 |
| body_male_tiny | ❌ | 0.69 | 0.69 | 1.54 ⚠ | 1.54 ⚠ |
| body_male_huge | 0.69 | 0.69 | 0.69 | 1.54 ⚠ | 1.54 ⚠ |
| body_male_eyes | 0.63 | 0.63 | 0.63 | 1.03 ⚠ | 1.02 ⚠ |
| body_male_face | 0.64 | 0.64 | 0.64 | 0.63 ⚠ | 0.63 ⚠ |
| biped_light_loose | 0.52 | 0.52 | 0.52 | 0.23 ⚠ | 0.23 ⚠ |
| biped_light_floating | 0.65 ⚠ | 0.77 | 0.77 | 0.30 ⚠ | 0.30 ⚠ |
| biped_light_holes | 0.72 | 0.72 | 0.72 | 0.25 ⚠ | 0.25 ⚠ |
| body_male_neckcut | 0.93 | 0.93 | 0.93 | 0.93 ⚠ | 0.93 ⚠ |
| biped_heavy_dressed | 0.80 | 0.80 | 0.80 | 0.56 ⚠ | 0.56 ⚠ |
| body_male_shell_sep | 0.62 | 0.62 | 0.62 | 1.07 ⚠ | 1.07 ⚠ |
| body_male_shell_joined | 0.62 | 0.62 | 0.62 | 1.07 ⚠ | 1.07 ⚠ |
| biped_light_legs_together | 0.66 | 0.66 | 0.66 | 0.33 | 0.30 |
| biped_light_arm_on_torso | 0.72 | 0.72 | 0.72 | 0.52 | 0.33 |
| biped_heavy_dense200k | 1.02 | 1.02 | 1.02 | 0.72 | 0.72 |
| biped_heavy_dense500k | ❌ | 1.02 | 1.02 | 0.72 | 0.72 |
| biped_light_far8 | 5.46 | 5.46 | 0.65 | 0.26 | 0.26 |
| biped_light_far100 | ❌ | ❌ | 0.65 | 0.26 | 0.26 |
| body_male_far8 | 7.72 | 7.72 | 0.69 | 1.04 ⚠ | 1.04 ⚠ |
| body_male_far100 | 53.81 | 53.81 | 0.69 | 1.04 ⚠ | 1.04 ⚠ |
| hand_far8 | 39.46 | 39.46 | 3.88 | 4.95 | 4.95 |
| hand_far100 | 62.25 | 62.25 | 3.88 | 4.95 | 4.95 |
| hand_nudged | 3.88 | 3.88 | 3.88 | 4.95 | 4.95 |
| biped_light_nudged | 0.65 | 0.65 | 0.65 | 0.26 | 0.26 |
| hand_turned | 3.88 | 3.88 | 3.88 | 4.90 | 4.90 |
| hand_closed | 3.97 | 3.97 | 3.97 | 4.99 | 4.99 |
| female_legs_touch | 0.51 | 0.51 | 0.51 | 0.49 ⚠ | 0.49 ⚠ |
| heavy_arm_touch | 1.00 | 1.00 | 1.00 | 1.15 | 1.00 |
| head_off0p5 | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| head_off2 | 0.01 | 0.01 | 0.01 | 0.02 | 0.02 |
| head_off5 | 0.02 | 0.02 | 0.01 | 0.02 | 0.02 |
| hand_off0p5 | 3.89 | 3.89 | 3.88 | 4.95 | 4.95 |
| hand_off2 | 6.36 | 6.36 | 3.88 | 4.95 | 4.95 |
| hand_off5 | 30.92 | 30.92 | 3.88 | 4.95 | 4.95 |
| female_turn7_up | 0.51 | 0.51 | 0.51 | 0.49 | 0.49 |
| female_turn7_tilt | 0.51 | 0.51 | 0.51 | 0.46 ⚠ | 0.46 ⚠ |
| female_turn30_up | 0.51 | 0.51 | 0.51 | 0.47 | 0.47 |
| female_turn30_tilt | 0.51 | 0.51 | 0.51 | 0.49 ⚠ | 0.49 ⚠ |
| male_objscale | 0.69 | 0.69 | 0.69 | 1.54 ⚠ | 1.54 ⚠ |
| heavy_flipped | 3.47 | 3.47 | 3.47 | 0.63 ⚠ | 0.63 ⚠ |
| dog_groups_other | 0.26 | 0.26 | 0.26 | 0.00 ⚠ | 0.00 ⚠ |
| female_groups_stale | 0.51 | 0.51 | 0.51 | 0.49 ⚠ | 0.49 ⚠ |

### Weight from the wrong part, worst point (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 25 | 25 | 25 | 23 | 23 |
| biped_heavy | 98 | 98 | 98 | 100 | 100 |
| body_male_realistic | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| body_female_stylized | 97 | 97 | 97 | 98 ⚠ | 98 ⚠ |
| hand_realistic | 90 | 90 | 90 | 96 | 96 |
| foot_realistic | 100 | 100 | 100 | 100 | 100 |
| quad_dog | 14 | 14 | 14 | 0 ⚠ | 0 ⚠ |
| wing_bird | 100 | 100 | 100 | 100 ⚠ | 100 ⚠ |
| head_stylized | 3 | 3 | 3 | 4 | 4 |
| biped_light_tiny | ❌ | 25 | 25 | 19 | 19 |
| biped_light_huge | 25 | 25 | 25 | 19 | 19 |
| body_male_tiny | ❌ | 92 | 92 | 93 ⚠ | 93 ⚠ |
| body_male_huge | 92 | 92 | 92 | 93 ⚠ | 93 ⚠ |
| body_male_eyes | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| body_male_face | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| biped_light_loose | 25 | 25 | 25 | 24 ⚠ | 24 ⚠ |
| biped_light_floating | 25 ⚠ | 25 | 25 | 23 ⚠ | 23 ⚠ |
| biped_light_holes | 47 | 47 | 47 | 19 ⚠ | 19 ⚠ |
| body_male_neckcut | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| biped_heavy_dressed | 98 | 98 | 98 | 100 ⚠ | 100 ⚠ |
| body_male_shell_sep | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| body_male_shell_joined | 92 | 92 | 92 | 97 ⚠ | 97 ⚠ |
| biped_light_legs_together | 26 | 26 | 26 | 24 | 24 |
| biped_light_arm_on_torso | 25 | 25 | 25 | 52 | 23 |
| biped_heavy_dense200k | 100 | 100 | 100 | 100 | 100 |
| biped_heavy_dense500k | ❌ | 100 | 100 | 100 | 100 |
| biped_light_far8 | 48 | 48 | 25 | 23 | 23 |
| biped_light_far100 | ❌ | ❌ | 25 | 23 | 23 |
| body_male_far8 | 100 | 100 | 92 | 97 ⚠ | 97 ⚠ |
| body_male_far100 | 100 | 100 | 92 | 98 ⚠ | 98 ⚠ |
| hand_far8 | 81 | 81 | 90 | 96 | 96 |
| hand_far100 | 100 | 100 | 90 | 96 | 96 |
| hand_nudged | 90 | 90 | 90 | 96 | 96 |
| biped_light_nudged | 25 | 25 | 25 | 23 | 23 |
| hand_turned | 90 | 90 | 90 | 100 | 100 |
| hand_closed | 92 | 92 | 92 | 100 | 100 |
| female_legs_touch | 96 | 96 | 96 | 98 ⚠ | 98 ⚠ |
| heavy_arm_touch | 98 | 98 | 98 | 97 | 97 |
| head_off0p5 | 3 | 3 | 3 | 4 | 4 |
| head_off2 | 3 | 3 | 3 | 4 | 4 |
| head_off5 | 3 | 3 | 3 | 4 | 4 |
| hand_off0p5 | 90 | 90 | 90 | 96 | 96 |
| hand_off2 | 92 | 92 | 90 | 96 | 96 |
| hand_off5 | 95 | 95 | 90 | 96 | 96 |
| female_turn7_up | 97 | 97 | 97 | 98 | 98 |
| female_turn7_tilt | 97 | 97 | 97 | 99 ⚠ | 99 ⚠ |
| female_turn30_up | 97 | 97 | 97 | 99 | 99 |
| female_turn30_tilt | 97 | 97 | 97 | 99 ⚠ | 99 ⚠ |
| male_objscale | 92 | 92 | 92 | 93 ⚠ | 93 ⚠ |
| heavy_flipped | 98 | 98 | 98 | 100 ⚠ | 100 ⚠ |
| dog_groups_other | 14 | 14 | 14 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 97 | 97 | 97 | 98 ⚠ | 98 ⚠ |

### Points with over 10 % wrong weight (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| biped_heavy | 2.8 | 2.8 | 2.8 | 1.6 | 1.6 |
| body_male_realistic | 1.6 | 1.6 | 1.6 | 1.4 ⚠ | 1.4 ⚠ |
| body_female_stylized | 1.4 | 1.4 | 1.4 | 1.0 ⚠ | 1.0 ⚠ |
| hand_realistic | 10.5 | 10.5 | 10.5 | 13.2 | 13.2 |
| foot_realistic | 12.2 | 12.2 | 12.2 | 9.8 | 9.8 |
| quad_dog | 0.3 | 0.3 | 0.3 | 0.0 ⚠ | 0.0 ⚠ |
| wing_bird | 2.3 | 2.3 | 2.3 | 2.3 ⚠ | 2.3 ⚠ |
| head_stylized | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| biped_light_tiny | ❌ | 0.2 | 0.2 | 0.8 | 0.8 |
| biped_light_huge | 0.2 | 0.2 | 0.2 | 0.8 | 0.8 |
| body_male_tiny | ❌ | 1.6 | 1.6 | 3.2 ⚠ | 3.2 ⚠ |
| body_male_huge | 1.6 | 1.6 | 1.6 | 3.2 ⚠ | 3.2 ⚠ |
| body_male_eyes | 1.4 | 1.4 | 1.4 | 1.3 ⚠ | 1.3 ⚠ |
| body_male_face | 1.6 | 1.6 | 1.6 | 1.4 ⚠ | 1.4 ⚠ |
| biped_light_loose | 0.1 | 0.1 | 0.1 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_floating | 0.2 ⚠ | 1.3 | 1.3 | 0.1 ⚠ | 0.1 ⚠ |
| biped_light_holes | 0.2 | 0.2 | 0.2 | 0.2 ⚠ | 0.2 ⚠ |
| body_male_neckcut | 2.3 | 2.3 | 2.3 | 2.1 ⚠ | 2.1 ⚠ |
| biped_heavy_dressed | 2.5 | 2.5 | 2.5 | 1.7 ⚠ | 1.7 ⚠ |
| body_male_shell_sep | 1.4 | 1.4 | 1.4 | 2.4 ⚠ | 2.4 ⚠ |
| body_male_shell_joined | 1.4 | 1.4 | 1.4 | 2.4 ⚠ | 2.4 ⚠ |
| biped_light_legs_together | 0.2 | 0.2 | 0.2 | 0.5 | 0.3 |
| biped_light_arm_on_torso | 0.5 | 0.5 | 0.5 | 0.8 | 0.5 |
| biped_heavy_dense200k | 2.9 | 2.9 | 2.9 | 1.6 | 1.6 |
| biped_heavy_dense500k | ❌ | 2.9 | 2.9 | 1.6 | 1.6 |
| biped_light_far8 | 19.5 | 19.5 | 0.2 | 0.2 | 0.2 |
| biped_light_far100 | ❌ | ❌ | 0.2 | 0.2 | 0.2 |
| body_male_far8 | 12.0 | 12.0 | 1.6 | 1.4 ⚠ | 1.4 ⚠ |
| body_male_far100 | 74.0 | 74.0 | 1.6 | 1.4 ⚠ | 1.4 ⚠ |
| hand_far8 | 81.3 | 81.3 | 10.5 | 13.2 | 13.2 |
| hand_far100 | 90.4 | 90.4 | 10.5 | 13.2 | 13.2 |
| hand_nudged | 10.5 | 10.5 | 10.5 | 13.2 | 13.2 |
| biped_light_nudged | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| hand_turned | 10.5 | 10.5 | 10.5 | 13.0 | 13.0 |
| hand_closed | 11.0 | 11.0 | 11.0 | 13.5 | 13.5 |
| female_legs_touch | 1.4 | 1.4 | 1.4 | 1.0 ⚠ | 1.0 ⚠ |
| heavy_arm_touch | 2.9 | 2.9 | 2.9 | 3.1 | 2.7 |
| head_off0p5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| head_off5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hand_off0p5 | 10.5 | 10.5 | 10.5 | 13.2 | 13.2 |
| hand_off2 | 19.5 | 19.5 | 10.5 | 13.2 | 13.2 |
| hand_off5 | 78.2 | 78.2 | 10.5 | 13.2 | 13.2 |
| female_turn7_up | 1.4 | 1.4 | 1.4 | 1.0 | 1.0 |
| female_turn7_tilt | 1.4 | 1.4 | 1.4 | 0.9 ⚠ | 0.9 ⚠ |
| female_turn30_up | 1.4 | 1.4 | 1.4 | 0.9 | 0.9 |
| female_turn30_tilt | 1.4 | 1.4 | 1.4 | 1.0 ⚠ | 1.0 ⚠ |
| male_objscale | 1.6 | 1.6 | 1.6 | 3.2 ⚠ | 3.2 ⚠ |
| heavy_flipped | 10.3 | 10.3 | 10.3 | 1.6 ⚠ | 1.6 ⚠ |
| dog_groups_other | 0.3 | 0.3 | 0.3 | 0.0 ⚠ | 0.0 ⚠ |
| female_groups_stale | 1.4 | 1.4 | 1.4 | 1.0 ⚠ | 1.0 ⚠ |

### Torso weight on the arms, mean (%) — ⛔ DO NOT DECIDE ON THIS

A joined pair: blend width.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| biped_heavy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| body_male_realistic | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| body_female_stylized | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.12 ⚠ |
| hand_realistic | - | - | - | - | - |
| foot_realistic | - | - | - | - | - |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 0.00 | 0.00 | 0.29 | 0.29 |
| biped_light_huge | 0.00 | 0.00 | 0.00 | 0.29 | 0.29 |
| body_male_tiny | ❌ | 0.86 | 0.86 | 0.93 ⚠ | 0.93 ⚠ |
| body_male_huge | 0.86 | 0.86 | 0.86 | 0.93 ⚠ | 0.93 ⚠ |
| body_male_eyes | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| body_male_face | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| biped_light_loose | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_floating | 0.00 ⚠ | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| biped_light_holes | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_neckcut | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| biped_heavy_dressed | 0.00 | 0.00 | 0.00 | 0.00 ⚠ | 0.00 ⚠ |
| body_male_shell_sep | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| body_male_shell_joined | 0.86 | 0.86 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| biped_light_legs_together | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| biped_light_arm_on_torso | 0.00 | 0.00 | 0.00 | 1.34 | 0.13 |
| biped_heavy_dense200k | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| biped_heavy_dense500k | ❌ | 0.00 | 0.00 | 0.00 | 0.00 |
| biped_light_far8 | 0.42 | 0.42 | 0.00 | 0.00 | 0.00 |
| biped_light_far100 | ❌ | ❌ | 0.00 | 0.00 | 0.00 |
| body_male_far8 | 0.92 | 0.92 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| body_male_far100 | 49.97 | 49.97 | 0.86 | 0.87 ⚠ | 0.87 ⚠ |
| hand_far8 | - | - | - | - | - |
| hand_far100 | - | - | - | - | - |
| hand_nudged | - | - | - | - | - |
| biped_light_nudged | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| hand_turned | - | - | - | - | - |
| hand_closed | - | - | - | - | - |
| female_legs_touch | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.12 ⚠ |
| heavy_arm_touch | 0.00 | 0.00 | 0.00 | 0.72 | 0.30 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | - | - | - | - | - |
| hand_off2 | - | - | - | - | - |
| hand_off5 | - | - | - | - | - |
| female_turn7_up | 0.11 | 0.11 | 0.11 | 0.12 | 0.12 |
| female_turn7_tilt | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.12 ⚠ |
| female_turn30_up | 0.11 | 0.11 | 0.11 | 0.12 | 0.12 |
| female_turn30_tilt | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.12 ⚠ |
| male_objscale | 0.86 | 0.86 | 0.86 | 0.93 ⚠ | 0.93 ⚠ |
| heavy_flipped | 6.15 | 6.15 | 6.15 | 0.00 ⚠ | 0.00 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.12 ⚠ |

### Arm weight on the torso, mean (%) — ⛔ DO NOT DECIDE ON THIS

A joined pair: blend width.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.30 | 0.30 | 0.30 | 0.13 | 0.13 |
| biped_heavy | 0.90 | 0.90 | 0.90 | 0.16 | 0.16 |
| body_male_realistic | 0.62 | 0.62 | 0.62 | 0.50 ⚠ | 0.50 ⚠ |
| body_female_stylized | 0.51 | 0.51 | 0.51 | 0.31 ⚠ | 0.31 ⚠ |
| hand_realistic | - | - | - | - | - |
| foot_realistic | - | - | - | - | - |
| quad_dog | - | - | - | - ⚠ | - ⚠ |
| wing_bird | - | - | - | - ⚠ | - ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 0.30 | 0.30 | 0.00 | 0.00 |
| biped_light_huge | 0.30 | 0.30 | 0.30 | 0.00 | 0.00 |
| body_male_tiny | ❌ | 0.62 | 0.62 | 0.42 ⚠ | 0.42 ⚠ |
| body_male_huge | 0.62 | 0.62 | 0.62 | 0.42 ⚠ | 0.42 ⚠ |
| body_male_eyes | 0.62 | 0.62 | 0.62 | 0.50 ⚠ | 0.50 ⚠ |
| body_male_face | 0.74 | 0.74 | 0.74 | 0.60 ⚠ | 0.60 ⚠ |
| biped_light_loose | 0.21 | 0.21 | 0.21 | 0.09 ⚠ | 0.09 ⚠ |
| biped_light_floating | 0.30 ⚠ | 0.84 | 0.84 | 0.10 ⚠ | 0.10 ⚠ |
| biped_light_holes | 0.53 | 0.53 | 0.53 | 0.12 ⚠ | 0.12 ⚠ |
| body_male_neckcut | 0.62 | 0.62 | 0.62 | 0.52 ⚠ | 0.52 ⚠ |
| biped_heavy_dressed | 0.98 | 0.98 | 0.98 | 0.38 ⚠ | 0.38 ⚠ |
| body_male_shell_sep | 0.31 | 0.31 | 0.31 | 0.47 ⚠ | 0.47 ⚠ |
| body_male_shell_joined | 0.31 | 0.31 | 0.31 | 0.47 ⚠ | 0.47 ⚠ |
| biped_light_legs_together | 0.30 | 0.30 | 0.30 | 0.13 | 0.13 |
| biped_light_arm_on_torso | 0.96 | 0.96 | 0.96 | 0.50 | 0.34 |
| biped_heavy_dense200k | 0.97 | 0.97 | 0.97 | 0.22 | 0.22 |
| biped_heavy_dense500k | ❌ | 0.98 | 0.98 | 0.22 | 0.22 |
| biped_light_far8 | 0.54 | 0.54 | 0.30 | 0.13 | 0.13 |
| biped_light_far100 | ❌ | ❌ | 0.30 | 0.13 | 0.13 |
| body_male_far8 | 0.67 | 0.67 | 0.62 | 0.50 ⚠ | 0.50 ⚠ |
| body_male_far100 | 0.00 | 0.00 | 0.61 | 0.50 ⚠ | 0.50 ⚠ |
| hand_far8 | - | - | - | - | - |
| hand_far100 | - | - | - | - | - |
| hand_nudged | - | - | - | - | - |
| biped_light_nudged | 0.30 | 0.30 | 0.30 | 0.13 | 0.13 |
| hand_turned | - | - | - | - | - |
| hand_closed | - | - | - | - | - |
| female_legs_touch | 0.51 | 0.51 | 0.51 | 0.31 ⚠ | 0.31 ⚠ |
| heavy_arm_touch | 1.46 | 1.46 | 1.46 | 3.99 | 3.06 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | - | - | - | - | - |
| hand_off2 | - | - | - | - | - |
| hand_off5 | - | - | - | - | - |
| female_turn7_up | 0.51 | 0.51 | 0.51 | 0.32 | 0.32 |
| female_turn7_tilt | 0.51 | 0.51 | 0.51 | 0.32 ⚠ | 0.32 ⚠ |
| female_turn30_up | 0.51 | 0.51 | 0.51 | 0.31 | 0.31 |
| female_turn30_tilt | 0.51 | 0.51 | 0.51 | 0.36 ⚠ | 0.36 ⚠ |
| male_objscale | 0.62 | 0.62 | 0.62 | 0.42 ⚠ | 0.42 ⚠ |
| heavy_flipped | 0.45 | 0.45 | 0.45 | 0.16 ⚠ | 0.16 ⚠ |
| dog_groups_other | - | - | - | - ⚠ | - ⚠ |
| female_groups_stale | 0.51 | 0.51 | 0.51 | 0.31 ⚠ | 0.31 ⚠ |

### Limb follows its bone, middle limb — ⛔ DO NOT DECIDE ON THIS

Turns only the first bone of a limb.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.977 | 0.977 | 0.977 | 0.962 | 0.962 |
| biped_heavy | 0.980 | 0.980 | 0.980 | 0.977 | 0.977 |
| body_male_realistic | 0.980 | 0.980 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| body_female_stylized | 0.956 | 0.956 | 0.956 | 0.947 ⚠ | 0.947 ⚠ |
| hand_realistic | 0.950 | 0.950 | 0.950 | 0.940 | 0.940 |
| foot_realistic | 0.889 | 0.889 | 0.889 | 0.827 | 0.827 |
| quad_dog | 0.975 | 0.975 | 0.975 | 0.975 ⚠ | 0.975 ⚠ |
| wing_bird | 0.960 | 0.960 | 0.960 | 0.960 ⚠ | 0.960 ⚠ |
| head_stylized | 0.970 | 0.970 | 0.970 | 0.953 | 0.953 |
| biped_light_tiny | ❌ | 0.977 | 0.977 | 0.938 | 0.938 |
| biped_light_huge | 0.977 | 0.977 | 0.977 | 0.938 | 0.938 |
| body_male_tiny | ❌ | 0.980 | 0.980 | 0.953 ⚠ | 0.953 ⚠ |
| body_male_huge | 0.980 | 0.980 | 0.980 | 0.953 ⚠ | 0.953 ⚠ |
| body_male_eyes | 0.980 | 0.980 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| body_male_face | 0.980 | 0.980 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| biped_light_loose | 0.977 | 0.977 | 0.977 | 0.969 ⚠ | 0.969 ⚠ |
| biped_light_floating | 0.977 ⚠ | 0.977 | 0.977 | 0.962 ⚠ | 0.962 ⚠ |
| biped_light_holes | 0.976 | 0.976 | 0.976 | 0.969 ⚠ | 0.969 ⚠ |
| body_male_neckcut | 0.974 | 0.974 | 0.974 | 0.962 ⚠ | 0.962 ⚠ |
| biped_heavy_dressed | 0.980 | 0.980 | 0.980 | 0.968 ⚠ | 0.968 ⚠ |
| body_male_shell_sep | 0.980 | 0.980 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| body_male_shell_joined | 0.980 | 0.980 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| biped_light_legs_together | 0.977 | 0.977 | 0.977 | 0.962 | 0.962 |
| biped_light_arm_on_torso | 0.977 | 0.977 | 0.977 | 0.962 | 0.962 |
| biped_heavy_dense200k | 0.976 | 0.976 | 0.976 | 0.971 | 0.971 |
| biped_heavy_dense500k | ❌ | 0.975 | 0.975 | 0.971 | 0.971 |
| biped_light_far8 | 1.000 | 1.000 | 0.977 | 0.962 | 0.962 |
| biped_light_far100 | ❌ | ❌ | 0.977 | 0.962 | 0.962 |
| body_male_far8 | 0.628 | 0.628 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| body_male_far100 | 0.425 | 0.425 | 0.980 | 0.974 ⚠ | 0.974 ⚠ |
| hand_far8 | 0.598 | 0.598 | 0.950 | 0.940 | 0.940 |
| hand_far100 | 0.654 | 0.654 | 0.950 | 0.940 | 0.940 |
| hand_nudged | 0.950 | 0.950 | 0.950 | 0.940 | 0.940 |
| biped_light_nudged | 0.977 | 0.977 | 0.977 | 0.962 | 0.962 |
| hand_turned | 0.950 | 0.950 | 0.950 | 0.940 | 0.940 |
| hand_closed | 0.950 | 0.950 | 0.950 | 0.940 | 0.940 |
| female_legs_touch | 0.965 | 0.965 | 0.965 | 0.956 ⚠ | 0.956 ⚠ |
| heavy_arm_touch | 0.980 | 0.980 | 0.980 | 0.977 | 0.977 |
| head_off0p5 | 0.982 | 0.982 | 0.982 | 0.953 | 0.953 |
| head_off2 | 0.982 | 0.982 | 0.970 | 0.953 | 0.953 |
| head_off5 | 0.981 | 0.981 | 0.970 | 0.953 | 0.953 |
| hand_off0p5 | 0.950 | 0.950 | 0.950 | 0.940 | 0.940 |
| hand_off2 | 0.922 | 0.922 | 0.950 | 0.940 | 0.940 |
| hand_off5 | 0.563 | 0.563 | 0.950 | 0.940 | 0.940 |
| female_turn7_up | 0.956 | 0.956 | 0.956 | 0.956 | 0.956 |
| female_turn7_tilt | 0.956 | 0.956 | 0.956 | 0.956 ⚠ | 0.956 ⚠ |
| female_turn30_up | 0.956 | 0.956 | 0.956 | 0.956 | 0.956 |
| female_turn30_tilt | 0.956 | 0.956 | 0.956 | 0.956 ⚠ | 0.956 ⚠ |
| male_objscale | 0.980 | 0.980 | 0.980 | 0.953 ⚠ | 0.953 ⚠ |
| heavy_flipped | 0.980 | 0.980 | 0.980 | 0.967 ⚠ | 0.967 ⚠ |
| dog_groups_other | 0.975 | 0.975 | 0.975 | 0.975 ⚠ | 0.975 ⚠ |
| female_groups_stale | 0.956 | 0.956 | 0.956 | 0.947 ⚠ | 0.947 ⚠ |

### Limb follows its bone, worst limb — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.911 | 0.911 | 0.911 | 0.924 | 0.924 |
| biped_heavy | 0.944 | 0.944 | 0.944 | 0.935 | 0.935 |
| body_male_realistic | 0.881 | 0.881 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| body_female_stylized | 0.825 | 0.825 | 0.825 | 0.753 ⚠ | 0.753 ⚠ |
| hand_realistic | 0.888 | 0.888 | 0.888 | 0.832 | 0.832 |
| foot_realistic | 0.791 | 0.791 | 0.791 | 0.651 | 0.651 |
| quad_dog | 0.960 | 0.960 | 0.960 | 0.960 ⚠ | 0.960 ⚠ |
| wing_bird | 0.844 | 0.844 | 0.844 | 0.931 ⚠ | 0.931 ⚠ |
| head_stylized | 0.970 | 0.970 | 0.970 | 0.953 | 0.953 |
| biped_light_tiny | ❌ | 0.911 | 0.911 | 0.899 | 0.899 |
| biped_light_huge | 0.911 | 0.911 | 0.911 | 0.899 | 0.899 |
| body_male_tiny | ❌ | 0.881 | 0.881 | 0.799 ⚠ | 0.799 ⚠ |
| body_male_huge | 0.881 | 0.881 | 0.881 | 0.799 ⚠ | 0.799 ⚠ |
| body_male_eyes | 0.881 | 0.881 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| body_male_face | 0.881 | 0.881 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| biped_light_loose | 0.967 | 0.967 | 0.967 | 0.899 ⚠ | 0.899 ⚠ |
| biped_light_floating | 0.911 ⚠ | 0.911 | 0.911 | 0.911 ⚠ | 0.911 ⚠ |
| biped_light_holes | 0.911 | 0.911 | 0.911 | 0.924 ⚠ | 0.924 ⚠ |
| body_male_neckcut | 0.820 | 0.820 | 0.820 | 0.800 ⚠ | 0.800 ⚠ |
| biped_heavy_dressed | 0.944 | 0.944 | 0.944 | 0.935 ⚠ | 0.935 ⚠ |
| body_male_shell_sep | 0.881 | 0.881 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| body_male_shell_joined | 0.881 | 0.881 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| biped_light_legs_together | 0.911 | 0.911 | 0.911 | 0.924 | 0.924 |
| biped_light_arm_on_torso | 0.911 | 0.911 | 0.911 | 0.911 | 0.911 |
| biped_heavy_dense200k | 0.942 | 0.942 | 0.942 | 0.928 | 0.928 |
| biped_heavy_dense500k | ❌ | 0.941 | 0.941 | 0.928 | 0.928 |
| biped_light_far8 | 0.911 | 0.911 | 0.911 | 0.924 | 0.924 |
| biped_light_far100 | ❌ | ❌ | 0.911 | 0.924 | 0.924 |
| body_male_far8 | 0.000 | 0.000 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| body_male_far100 | 0.000 | 0.000 | 0.881 | 0.843 ⚠ | 0.843 ⚠ |
| hand_far8 | 0.544 | 0.544 | 0.888 | 0.832 | 0.832 |
| hand_far100 | 0.544 | 0.544 | 0.888 | 0.832 | 0.832 |
| hand_nudged | 0.888 | 0.888 | 0.888 | 0.832 | 0.832 |
| biped_light_nudged | 0.911 | 0.911 | 0.911 | 0.924 | 0.924 |
| hand_turned | 0.888 | 0.888 | 0.888 | 0.832 | 0.832 |
| hand_closed | 0.888 | 0.888 | 0.888 | 0.804 | 0.804 |
| female_legs_touch | 0.818 | 0.818 | 0.818 | 0.753 ⚠ | 0.753 ⚠ |
| heavy_arm_touch | 0.944 | 0.944 | 0.944 | 0.935 | 0.935 |
| head_off0p5 | 0.982 | 0.982 | 0.982 | 0.953 | 0.953 |
| head_off2 | 0.982 | 0.982 | 0.970 | 0.953 | 0.953 |
| head_off5 | 0.981 | 0.981 | 0.970 | 0.953 | 0.953 |
| hand_off0p5 | 0.888 | 0.888 | 0.888 | 0.832 | 0.832 |
| hand_off2 | 0.841 | 0.841 | 0.888 | 0.832 | 0.832 |
| hand_off5 | 0.542 | 0.542 | 0.888 | 0.832 | 0.832 |
| female_turn7_up | 0.825 | 0.825 | 0.825 | 0.747 | 0.747 |
| female_turn7_tilt | 0.825 | 0.825 | 0.825 | 0.747 ⚠ | 0.747 ⚠ |
| female_turn30_up | 0.825 | 0.825 | 0.825 | 0.747 | 0.747 |
| female_turn30_tilt | 0.825 | 0.825 | 0.825 | 0.753 ⚠ | 0.753 ⚠ |
| male_objscale | 0.881 | 0.881 | 0.881 | 0.799 ⚠ | 0.799 ⚠ |
| heavy_flipped | 0.468 | 0.468 | 0.468 | 0.935 ⚠ | 0.935 ⚠ |
| dog_groups_other | 0.960 | 0.960 | 0.960 | 0.960 ⚠ | 0.960 ⚠ |
| female_groups_stale | 0.825 | 0.825 | 0.825 | 0.753 ⚠ | 0.753 ⚠ |

### Rest of the body stays, worst limb — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| biped_heavy | 0.999 | 0.999 | 0.999 | 1.000 | 1.000 |
| body_male_realistic | 0.997 | 0.997 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| body_female_stylized | 0.999 | 0.999 | 0.999 | 1.000 ⚠ | 1.000 ⚠ |
| hand_realistic | 0.889 | 0.889 | 0.889 | 0.667 | 0.667 |
| foot_realistic | 0.935 | 0.935 | 0.935 | 0.860 | 0.860 |
| quad_dog | 0.994 | 0.994 | 0.994 | 1.000 ⚠ | 1.000 ⚠ |
| wing_bird | 0.998 | 0.998 | 0.998 | 1.000 ⚠ | 1.000 ⚠ |
| head_stylized | - | - | - | - | - |
| biped_light_tiny | ❌ | 1.000 | 1.000 | 1.000 | 1.000 |
| biped_light_huge | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| body_male_tiny | ❌ | 0.997 | 0.997 | 0.989 ⚠ | 0.989 ⚠ |
| body_male_huge | 0.997 | 0.997 | 0.997 | 0.989 ⚠ | 0.989 ⚠ |
| body_male_eyes | 0.997 | 0.997 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| body_male_face | 0.997 | 0.997 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| biped_light_loose | 1.000 | 1.000 | 1.000 | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_floating | 1.000 ⚠ | 0.985 | 0.985 | 1.000 ⚠ | 1.000 ⚠ |
| biped_light_holes | 1.000 | 1.000 | 1.000 | 1.000 ⚠ | 1.000 ⚠ |
| body_male_neckcut | 0.995 | 0.995 | 0.995 | 0.997 ⚠ | 0.997 ⚠ |
| biped_heavy_dressed | 0.999 | 0.999 | 0.999 | 1.000 ⚠ | 1.000 ⚠ |
| body_male_shell_sep | 0.997 | 0.997 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| body_male_shell_joined | 0.997 | 0.997 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| biped_light_legs_together | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| biped_light_arm_on_torso | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 |
| biped_heavy_dense200k | 0.999 | 0.999 | 0.999 | 0.999 | 0.999 |
| biped_heavy_dense500k | ❌ | 0.999 | 0.999 | 0.999 | 0.999 |
| biped_light_far8 | 0.935 | 0.935 | 1.000 | 1.000 | 1.000 |
| biped_light_far100 | ❌ | ❌ | 1.000 | 1.000 | 1.000 |
| body_male_far8 | 0.960 | 0.960 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| body_male_far100 | 0.360 | 0.360 | 0.997 | 0.998 ⚠ | 0.998 ⚠ |
| hand_far8 | 0.000 | 0.000 | 0.889 | 0.667 | 0.667 |
| hand_far100 | 0.000 | 0.000 | 0.889 | 0.667 | 0.667 |
| hand_nudged | 0.889 | 0.889 | 0.889 | 0.667 | 0.667 |
| biped_light_nudged | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| hand_turned | 0.889 | 0.889 | 0.889 | 0.711 | 0.711 |
| hand_closed | 0.889 | 0.889 | 0.889 | 0.689 | 0.689 |
| female_legs_touch | 0.999 | 0.999 | 0.999 | 0.999 ⚠ | 0.999 ⚠ |
| heavy_arm_touch | 0.997 | 0.997 | 0.997 | 0.987 | 0.990 |
| head_off0p5 | - | - | - | - | - |
| head_off2 | - | - | - | - | - |
| head_off5 | - | - | - | - | - |
| hand_off0p5 | 0.889 | 0.889 | 0.889 | 0.667 | 0.667 |
| hand_off2 | 0.889 | 0.889 | 0.889 | 0.667 | 0.667 |
| hand_off5 | 0.022 | 0.022 | 0.889 | 0.667 | 0.667 |
| female_turn7_up | 0.999 | 0.999 | 0.999 | 0.999 | 0.999 |
| female_turn7_tilt | 0.999 | 0.999 | 0.999 | 0.999 ⚠ | 0.999 ⚠ |
| female_turn30_up | 0.999 | 0.999 | 0.999 | 1.000 | 1.000 |
| female_turn30_tilt | 0.999 | 0.999 | 0.999 | 1.000 ⚠ | 1.000 ⚠ |
| male_objscale | 0.997 | 0.997 | 0.997 | 0.989 ⚠ | 0.989 ⚠ |
| heavy_flipped | 0.964 | 0.964 | 0.964 | 1.000 ⚠ | 1.000 ⚠ |
| dog_groups_other | 0.994 | 0.994 | 0.994 | 1.000 ⚠ | 1.000 ⚠ |
| female_groups_stale | 0.999 | 0.999 | 0.999 | 1.000 ⚠ | 1.000 ⚠ |

### Edge stretch over all poses, 99th percentile (times) — ⛔ DO NOT DECIDE ON THIS

Misses hard edges on few edges.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 1.11 | 1.11 | 1.11 | 1.11 | 1.11 |
| biped_heavy | 1.15 | 1.15 | 1.15 | 1.14 | 1.14 |
| body_male_realistic | 1.09 | 1.09 | 1.09 | 1.09 ⚠ | 1.09 ⚠ |
| body_female_stylized | 1.11 | 1.11 | 1.11 | 1.10 ⚠ | 1.10 ⚠ |
| hand_realistic | 1.38 | 1.38 | 1.38 | 1.37 | 1.37 |
| foot_realistic | 1.27 | 1.27 | 1.27 | 1.29 | 1.29 |
| quad_dog | 1.13 | 1.13 | 1.13 | 1.13 ⚠ | 1.13 ⚠ |
| wing_bird | 1.11 | 1.11 | 1.11 | 1.07 ⚠ | 1.07 ⚠ |
| head_stylized | 1.40 | 1.40 | 1.40 | 1.47 | 1.42 |
| biped_light_tiny | ❌ | 1.11 | 1.11 | 1.11 | 1.11 |
| biped_light_huge | 1.11 | 1.11 | 1.11 | 1.11 | 1.11 |
| body_male_tiny | ❌ | 1.09 | 1.09 | 1.10 ⚠ | 1.10 ⚠ |
| body_male_huge | 1.09 | 1.09 | 1.09 | 1.10 ⚠ | 1.10 ⚠ |
| body_male_eyes | 1.08 | 1.08 | 1.08 | 1.08 ⚠ | 1.08 ⚠ |
| body_male_face | 1.09 | 1.09 | 1.09 | 1.08 ⚠ | 1.08 ⚠ |
| biped_light_loose | 1.07 | 1.07 | 1.07 | 1.07 ⚠ | 1.07 ⚠ |
| biped_light_floating | 1.11 ⚠ | 1.11 | 1.11 | 1.12 ⚠ | 1.12 ⚠ |
| biped_light_holes | 1.09 | 1.09 | 1.09 | 1.09 ⚠ | 1.09 ⚠ |
| body_male_neckcut | 1.12 | 1.12 | 1.12 | 1.11 ⚠ | 1.11 ⚠ |
| biped_heavy_dressed | 1.15 | 1.15 | 1.15 | 1.16 ⚠ | 1.16 ⚠ |
| body_male_shell_sep | 1.10 | 1.10 | 1.10 | 1.11 ⚠ | 1.12 ⚠ |
| body_male_shell_joined | 1.08 | 1.08 | 1.08 | 1.11 ⚠ | 1.12 ⚠ |
| biped_light_legs_together | 1.11 | 1.11 | 1.11 | 1.12 | 1.12 |
| biped_light_arm_on_torso | 1.12 | 1.12 | 1.12 | 1.13 | 1.11 |
| biped_heavy_dense200k | 1.16 | 1.16 | 1.16 | 1.14 | 1.14 |
| biped_heavy_dense500k | ❌ | 1.16 | 1.16 | 1.14 | 1.14 |
| biped_light_far8 | 1.21 | 1.21 | 1.11 | 1.11 | 1.11 |
| biped_light_far100 | ❌ | ❌ | 1.11 | 1.11 | 1.11 |
| body_male_far8 | 1.13 | 1.13 | 1.09 | 1.09 ⚠ | 1.09 ⚠ |
| body_male_far100 | 1.59 | 1.59 | 1.09 | 1.09 ⚠ | 1.09 ⚠ |
| hand_far8 | 1.71 | 1.71 | 1.38 | 1.37 | 1.37 |
| hand_far100 | 1.68 | 1.68 | 1.38 | 1.37 | 1.37 |
| hand_nudged | 1.38 | 1.38 | 1.38 | 1.37 | 1.37 |
| biped_light_nudged | 1.11 | 1.11 | 1.11 | 1.11 | 1.11 |
| hand_turned | 1.38 | 1.38 | 1.38 | 1.37 | 1.37 |
| hand_closed | 1.38 | 1.38 | 1.38 | 1.37 | 1.37 |
| female_legs_touch | 1.11 | 1.11 | 1.11 | 1.10 ⚠ | 1.10 ⚠ |
| heavy_arm_touch | 1.14 | 1.14 | 1.14 | 1.20 | 1.17 |
| head_off0p5 | 1.41 | 1.41 | 1.41 | 1.47 | 1.42 |
| head_off2 | 1.38 | 1.38 | 1.40 | 1.47 | 1.42 |
| head_off5 | 1.30 | 1.30 | 1.39 | 1.47 | 1.42 |
| hand_off0p5 | 1.38 | 1.38 | 1.38 | 1.37 | 1.37 |
| hand_off2 | 1.40 | 1.40 | 1.38 | 1.37 | 1.37 |
| hand_off5 | 1.78 | 1.78 | 1.38 | 1.37 | 1.37 |
| female_turn7_up | 1.11 | 1.11 | 1.11 | 1.10 | 1.10 |
| female_turn7_tilt | 1.11 | 1.11 | 1.11 | 1.10 ⚠ | 1.10 ⚠ |
| female_turn30_up | 1.11 | 1.11 | 1.11 | 1.10 | 1.10 |
| female_turn30_tilt | 1.11 | 1.11 | 1.11 | 1.10 ⚠ | 1.10 ⚠ |
| male_objscale | 1.09 | 1.09 | 1.09 | 1.10 ⚠ | 1.10 ⚠ |
| heavy_flipped | 1.17 | 1.17 | 1.17 | 1.14 ⚠ | 1.14 ⚠ |
| dog_groups_other | 1.13 | 1.13 | 1.13 | 1.13 ⚠ | 1.13 ⚠ |
| female_groups_stale | 1.11 | 1.11 | 1.11 | 1.10 ⚠ | 1.10 ⚠ |

### Edges stretched over 1.5 times (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.10 | 0.10 | 0.10 | 0.05 | 0.05 |
| biped_heavy | 0.14 | 0.14 | 0.14 | 0.15 | 0.15 |
| body_male_realistic | 0.09 | 0.09 | 0.09 | 0.10 ⚠ | 0.10 ⚠ |
| body_female_stylized | 0.11 | 0.11 | 0.11 | 0.11 ⚠ | 0.11 ⚠ |
| hand_realistic | 0.49 | 0.49 | 0.49 | 0.52 | 0.52 |
| foot_realistic | 0.41 | 0.41 | 0.41 | 0.43 | 0.43 |
| quad_dog | 0.13 | 0.13 | 0.13 | 0.15 ⚠ | 0.15 ⚠ |
| wing_bird | 0.13 | 0.13 | 0.13 | 0.05 ⚠ | 0.05 ⚠ |
| head_stylized | 0.74 | 0.74 | 0.74 | 0.94 | 0.79 |
| biped_light_tiny | ❌ | 0.10 | 0.10 | 0.04 | 0.04 |
| biped_light_huge | 0.10 | 0.10 | 0.10 | 0.04 | 0.04 |
| body_male_tiny | ❌ | 0.09 | 0.09 | 0.09 ⚠ | 0.09 ⚠ |
| body_male_huge | 0.09 | 0.09 | 0.09 | 0.09 ⚠ | 0.09 ⚠ |
| body_male_eyes | 0.08 | 0.08 | 0.08 | 0.09 ⚠ | 0.10 ⚠ |
| body_male_face | 0.09 | 0.09 | 0.09 | 0.09 ⚠ | 0.09 ⚠ |
| biped_light_loose | 0.08 | 0.08 | 0.08 | 0.04 ⚠ | 0.04 ⚠ |
| biped_light_floating | 0.09 ⚠ | 0.09 | 0.09 | 0.04 ⚠ | 0.04 ⚠ |
| biped_light_holes | 0.08 | 0.08 | 0.08 | 0.06 ⚠ | 0.06 ⚠ |
| body_male_neckcut | 0.11 | 0.11 | 0.11 | 0.11 ⚠ | 0.11 ⚠ |
| biped_heavy_dressed | 0.16 | 0.16 | 0.16 | 0.17 ⚠ | 0.17 ⚠ |
| body_male_shell_sep | 0.08 | 0.08 | 0.08 | 0.14 ⚠ | 0.16 ⚠ |
| body_male_shell_joined | 0.08 | 0.08 | 0.08 | 0.14 ⚠ | 0.16 ⚠ |
| biped_light_legs_together | 0.11 | 0.11 | 0.11 | 0.05 | 0.06 |
| biped_light_arm_on_torso | 0.11 | 0.11 | 0.11 | 0.13 | 0.08 |
| biped_heavy_dense200k | 0.14 | 0.14 | 0.14 | 0.22 | 0.22 |
| biped_heavy_dense500k | ❌ | 0.14 | 0.14 | 0.22 | 0.22 |
| biped_light_far8 | 0.22 | 0.22 | 0.10 | 0.05 | 0.05 |
| biped_light_far100 | ❌ | ❌ | 0.10 | 0.05 | 0.05 |
| body_male_far8 | 0.14 | 0.14 | 0.09 | 0.10 ⚠ | 0.10 ⚠ |
| body_male_far100 | 1.25 | 1.25 | 0.09 | 0.10 ⚠ | 0.10 ⚠ |
| hand_far8 | 2.23 | 2.23 | 0.49 | 0.52 | 0.52 |
| hand_far100 | 1.74 | 1.74 | 0.49 | 0.52 | 0.52 |
| hand_nudged | 0.49 | 0.49 | 0.49 | 0.52 | 0.52 |
| biped_light_nudged | 0.10 | 0.10 | 0.10 | 0.05 | 0.05 |
| hand_turned | 0.49 | 0.49 | 0.49 | 0.54 | 0.54 |
| hand_closed | 0.52 | 0.52 | 0.52 | 0.55 | 0.55 |
| female_legs_touch | 0.10 | 0.10 | 0.10 | 0.11 ⚠ | 0.11 ⚠ |
| heavy_arm_touch | 0.13 | 0.13 | 0.13 | 0.38 | 0.28 |
| head_off0p5 | 0.79 | 0.79 | 0.79 | 0.94 | 0.79 |
| head_off2 | 0.64 | 0.64 | 0.73 | 0.94 | 0.79 |
| head_off5 | 0.35 | 0.35 | 0.73 | 0.94 | 0.79 |
| hand_off0p5 | 0.49 | 0.49 | 0.49 | 0.52 | 0.52 |
| hand_off2 | 0.57 | 0.57 | 0.49 | 0.52 | 0.52 |
| hand_off5 | 2.59 | 2.59 | 0.49 | 0.52 | 0.52 |
| female_turn7_up | 0.11 | 0.11 | 0.11 | 0.11 | 0.11 |
| female_turn7_tilt | 0.11 | 0.11 | 0.11 | 0.12 ⚠ | 0.11 ⚠ |
| female_turn30_up | 0.11 | 0.11 | 0.11 | 0.11 | 0.11 |
| female_turn30_tilt | 0.11 | 0.11 | 0.11 | 0.11 ⚠ | 0.11 ⚠ |
| male_objscale | 0.09 | 0.09 | 0.09 | 0.09 ⚠ | 0.09 ⚠ |
| heavy_flipped | 0.16 | 0.16 | 0.16 | 0.15 ⚠ | 0.15 ⚠ |
| dog_groups_other | 0.13 | 0.13 | 0.13 | 0.15 ⚠ | 0.15 ⚠ |
| female_groups_stale | 0.11 | 0.11 | 0.11 | 0.11 ⚠ | 0.11 ⚠ |

### Edges squashed under half (%) — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.14 | 0.14 | 0.14 | 0.06 | 0.06 |
| biped_heavy | 0.13 | 0.13 | 0.13 | 0.13 | 0.13 |
| body_male_realistic | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_female_stylized | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| hand_realistic | 0.57 | 0.57 | 0.57 | 0.45 | 0.45 |
| foot_realistic | 0.30 | 0.30 | 0.30 | 0.11 | 0.11 |
| quad_dog | 0.03 | 0.03 | 0.03 | 0.05 ⚠ | 0.05 ⚠ |
| wing_bird | 0.15 | 0.15 | 0.15 | 0.13 ⚠ | 0.13 ⚠ |
| head_stylized | 0.19 | 0.19 | 0.19 | 0.16 | 0.16 |
| biped_light_tiny | ❌ | 0.14 | 0.14 | 0.06 | 0.06 |
| biped_light_huge | 0.14 | 0.14 | 0.14 | 0.06 | 0.06 |
| body_male_tiny | ❌ | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_huge | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_eyes | 0.06 | 0.06 | 0.06 | 0.06 ⚠ | 0.06 ⚠ |
| body_male_face | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| biped_light_loose | 0.11 | 0.11 | 0.11 | 0.07 ⚠ | 0.07 ⚠ |
| biped_light_floating | 0.14 ⚠ | 0.14 | 0.14 | 0.06 ⚠ | 0.06 ⚠ |
| biped_light_holes | 0.12 | 0.12 | 0.12 | 0.06 ⚠ | 0.06 ⚠ |
| body_male_neckcut | 0.09 | 0.09 | 0.09 | 0.09 ⚠ | 0.09 ⚠ |
| biped_heavy_dressed | 0.12 | 0.12 | 0.12 | 0.13 ⚠ | 0.13 ⚠ |
| body_male_shell_sep | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| body_male_shell_joined | 0.06 | 0.06 | 0.06 | 0.08 ⚠ | 0.08 ⚠ |
| biped_light_legs_together | 0.13 | 0.13 | 0.13 | 0.06 | 0.06 |
| biped_light_arm_on_torso | 0.08 | 0.08 | 0.08 | 0.02 | 0.02 |
| biped_heavy_dense200k | 0.12 | 0.12 | 0.12 | 0.13 | 0.13 |
| biped_heavy_dense500k | ❌ | 0.12 | 0.12 | 0.13 | 0.13 |
| biped_light_far8 | 0.10 | 0.10 | 0.14 | 0.06 | 0.06 |
| biped_light_far100 | ❌ | ❌ | 0.14 | 0.06 | 0.06 |
| body_male_far8 | 0.15 | 0.15 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| body_male_far100 | 0.18 | 0.18 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| hand_far8 | 4.05 | 4.05 | 0.57 | 0.45 | 0.45 |
| hand_far100 | 6.22 | 6.22 | 0.57 | 0.45 | 0.45 |
| hand_nudged | 0.57 | 0.57 | 0.57 | 0.45 | 0.45 |
| biped_light_nudged | 0.14 | 0.14 | 0.14 | 0.06 | 0.06 |
| hand_turned | 0.57 | 0.57 | 0.57 | 0.43 | 0.43 |
| hand_closed | 0.60 | 0.60 | 0.60 | 0.43 | 0.43 |
| female_legs_touch | 0.07 | 0.07 | 0.07 | 0.07 ⚠ | 0.07 ⚠ |
| heavy_arm_touch | 0.13 | 0.13 | 0.13 | 0.13 | 0.12 |
| head_off0p5 | 0.18 | 0.18 | 0.18 | 0.16 | 0.16 |
| head_off2 | 0.15 | 0.15 | 0.19 | 0.16 | 0.16 |
| head_off5 | 0.13 | 0.13 | 0.19 | 0.16 | 0.16 |
| hand_off0p5 | 0.57 | 0.57 | 0.57 | 0.45 | 0.45 |
| hand_off2 | 0.33 | 0.33 | 0.57 | 0.45 | 0.45 |
| hand_off5 | 3.43 | 3.43 | 0.57 | 0.45 | 0.45 |
| female_turn7_up | 0.07 | 0.07 | 0.07 | 0.08 | 0.08 |
| female_turn7_tilt | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| female_turn30_up | 0.07 | 0.07 | 0.07 | 0.08 | 0.08 |
| female_turn30_tilt | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |
| male_objscale | 0.06 | 0.06 | 0.06 | 0.07 ⚠ | 0.07 ⚠ |
| heavy_flipped | 0.12 | 0.12 | 0.12 | 0.14 ⚠ | 0.14 ⚠ |
| dog_groups_other | 0.03 | 0.03 | 0.03 | 0.05 ⚠ | 0.05 ⚠ |
| female_groups_stale | 0.07 | 0.07 | 0.07 | 0.08 ⚠ | 0.08 ⚠ |

### Weight change along the surface, mean — ⛔ DO NOT DECIDE ON THIS

Cannot tell a hard edge from a soft one.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.059 | 0.059 | 0.059 | 0.055 | 0.055 |
| biped_heavy | 0.218 | 0.218 | 0.218 | 0.221 | 0.221 |
| body_male_realistic | 0.088 | 0.088 | 0.088 | 0.091 ⚠ | 0.091 ⚠ |
| body_female_stylized | 0.099 | 0.099 | 0.099 | 0.107 ⚠ | 0.107 ⚠ |
| hand_realistic | 0.045 | 0.045 | 0.045 | 0.046 | 0.046 |
| foot_realistic | 0.020 | 0.020 | 0.020 | 0.020 | 0.020 |
| quad_dog | 0.058 | 0.058 | 0.058 | 0.056 ⚠ | 0.056 ⚠ |
| wing_bird | 0.043 | 0.043 | 0.043 | 0.043 ⚠ | 0.043 ⚠ |
| head_stylized | 0.103 | 0.103 | 0.103 | 0.102 | 0.100 |
| biped_light_tiny | ❌ | 0.059 | 0.059 | 0.046 | 0.046 |
| biped_light_huge | 0.059 | 0.059 | 0.059 | 0.046 | 0.046 |
| body_male_tiny | ❌ | 0.088 | 0.088 | 0.078 ⚠ | 0.078 ⚠ |
| body_male_huge | 0.088 | 0.088 | 0.088 | 0.078 ⚠ | 0.078 ⚠ |
| body_male_eyes | 0.080 | 0.080 | 0.080 | 0.084 ⚠ | 0.087 ⚠ |
| body_male_face | 0.308 | 0.308 | 0.308 | 0.355 ⚠ | 0.358 ⚠ |
| biped_light_loose | 0.047 | 0.047 | 0.047 | 0.045 ⚠ | 0.045 ⚠ |
| biped_light_floating | 0.059 ⚠ | 0.058 | 0.058 | 0.055 ⚠ | 0.055 ⚠ |
| biped_light_holes | 0.057 | 0.057 | 0.057 | 0.054 ⚠ | 0.054 ⚠ |
| body_male_neckcut | 0.111 | 0.111 | 0.111 | 0.112 ⚠ | 0.112 ⚠ |
| biped_heavy_dressed | 0.171 | 0.171 | 0.171 | 0.172 ⚠ | 0.172 ⚠ |
| body_male_shell_sep | 0.086 | 0.086 | 0.086 | 0.093 ⚠ | 0.093 ⚠ |
| body_male_shell_joined | 0.080 | 0.080 | 0.080 | 0.093 ⚠ | 0.093 ⚠ |
| biped_light_legs_together | 0.059 | 0.059 | 0.059 | 0.055 | 0.055 |
| biped_light_arm_on_torso | 0.060 | 0.060 | 0.060 | 0.056 | 0.055 |
| biped_heavy_dense200k | 0.211 | 0.211 | 0.211 | 0.256 | 0.256 |
| biped_heavy_dense500k | ❌ | 0.211 | 0.211 | 0.267 | 0.267 |
| biped_light_far8 | 0.045 | 0.045 | 0.059 | 0.055 | 0.055 |
| biped_light_far100 | ❌ | ❌ | 0.059 | 0.055 | 0.055 |
| body_male_far8 | 0.051 | 0.051 | 0.088 | 0.091 ⚠ | 0.091 ⚠ |
| body_male_far100 | 0.011 | 0.011 | 0.088 | 0.091 ⚠ | 0.091 ⚠ |
| hand_far8 | 0.015 | 0.015 | 0.045 | 0.046 | 0.046 |
| hand_far100 | 0.011 | 0.011 | 0.045 | 0.046 | 0.046 |
| hand_nudged | 0.045 | 0.045 | 0.045 | 0.046 | 0.046 |
| biped_light_nudged | 0.059 | 0.059 | 0.059 | 0.055 | 0.055 |
| hand_turned | 0.045 | 0.045 | 0.045 | 0.046 | 0.046 |
| hand_closed | 0.045 | 0.045 | 0.045 | 0.047 | 0.047 |
| female_legs_touch | 0.098 | 0.098 | 0.098 | 0.107 ⚠ | 0.106 ⚠ |
| heavy_arm_touch | 0.220 | 0.220 | 0.220 | 0.225 | 0.224 |
| head_off0p5 | 0.097 | 0.097 | 0.097 | 0.102 | 0.100 |
| head_off2 | 0.070 | 0.070 | 0.102 | 0.102 | 0.100 |
| head_off5 | 0.047 | 0.047 | 0.101 | 0.102 | 0.100 |
| hand_off0p5 | 0.045 | 0.045 | 0.045 | 0.046 | 0.046 |
| hand_off2 | 0.045 | 0.045 | 0.045 | 0.046 | 0.046 |
| hand_off5 | 0.017 | 0.017 | 0.045 | 0.046 | 0.046 |
| female_turn7_up | 0.099 | 0.099 | 0.099 | 0.106 | 0.106 |
| female_turn7_tilt | 0.099 | 0.099 | 0.099 | 0.108 ⚠ | 0.108 ⚠ |
| female_turn30_up | 0.099 | 0.099 | 0.099 | 0.107 | 0.108 |
| female_turn30_tilt | 0.098 | 0.098 | 0.098 | 0.105 ⚠ | 0.106 ⚠ |
| male_objscale | 0.088 | 0.088 | 0.088 | 0.078 ⚠ | 0.078 ⚠ |
| heavy_flipped | 0.215 | 0.215 | 0.215 | 0.222 ⚠ | 0.221 ⚠ |
| dog_groups_other | 0.058 | 0.058 | 0.058 | 0.056 ⚠ | 0.056 ⚠ |
| female_groups_stale | 0.099 | 0.099 | 0.099 | 0.107 ⚠ | 0.107 ⚠ |

### Weight change along the surface, 99th percentile — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0.367 | 0.367 | 0.367 | 0.282 | 0.282 |
| biped_heavy | 2.164 | 2.164 | 2.164 | 2.098 | 2.098 |
| body_male_realistic | 1.052 | 1.052 | 1.052 | 1.086 ⚠ | 1.086 ⚠ |
| body_female_stylized | 0.987 | 0.987 | 0.987 | 1.201 ⚠ | 1.206 ⚠ |
| hand_realistic | 0.256 | 0.256 | 0.256 | 0.255 | 0.255 |
| foot_realistic | 0.198 | 0.198 | 0.198 | 0.241 | 0.241 |
| quad_dog | 0.305 | 0.305 | 0.305 | 0.248 ⚠ | 0.248 ⚠ |
| wing_bird | 0.380 | 0.380 | 0.380 | 0.326 ⚠ | 0.326 ⚠ |
| head_stylized | 0.546 | 0.546 | 0.546 | 0.505 | 0.505 |
| biped_light_tiny | ❌ | 0.367 | 0.367 | 0.212 | 0.212 |
| biped_light_huge | 0.367 | 0.367 | 0.367 | 0.212 | 0.212 |
| body_male_tiny | ❌ | 1.052 | 1.052 | 0.919 ⚠ | 0.919 ⚠ |
| body_male_huge | 1.052 | 1.052 | 1.052 | 0.919 ⚠ | 0.919 ⚠ |
| body_male_eyes | 1.033 | 1.033 | 1.033 | 1.060 ⚠ | 1.075 ⚠ |
| body_male_face | 2.480 | 2.480 | 2.480 | 3.375 ⚠ | 3.455 ⚠ |
| biped_light_loose | 0.363 | 0.363 | 0.363 | 0.267 ⚠ | 0.267 ⚠ |
| biped_light_floating | 0.367 ⚠ | 0.365 | 0.365 | 0.277 ⚠ | 0.277 ⚠ |
| biped_light_holes | 0.365 | 0.365 | 0.365 | 0.283 ⚠ | 0.283 ⚠ |
| body_male_neckcut | 1.206 | 1.206 | 1.206 | 1.221 ⚠ | 1.224 ⚠ |
| biped_heavy_dressed | 1.934 | 1.934 | 1.934 | 1.942 ⚠ | 1.942 ⚠ |
| body_male_shell_sep | 1.030 | 1.030 | 1.030 | 1.061 ⚠ | 1.061 ⚠ |
| body_male_shell_joined | 1.030 | 1.030 | 1.030 | 1.061 ⚠ | 1.061 ⚠ |
| biped_light_legs_together | 0.367 | 0.367 | 0.367 | 0.282 | 0.282 |
| biped_light_arm_on_torso | 0.375 | 0.375 | 0.375 | 0.302 | 0.302 |
| biped_heavy_dense200k | 2.113 | 2.113 | 2.113 | 2.455 | 2.457 |
| biped_heavy_dense500k | ❌ | 2.106 | 2.106 | 2.576 | 2.576 |
| biped_light_far8 | 0.257 | 0.257 | 0.367 | 0.282 | 0.282 |
| biped_light_far100 | ❌ | ❌ | 0.367 | 0.282 | 0.282 |
| body_male_far8 | 0.251 | 0.251 | 1.052 | 1.086 ⚠ | 1.086 ⚠ |
| body_male_far100 | 0.150 | 0.150 | 1.051 | 1.086 ⚠ | 1.086 ⚠ |
| hand_far8 | 0.049 | 0.049 | 0.256 | 0.255 | 0.255 |
| hand_far100 | 0.057 | 0.057 | 0.256 | 0.255 | 0.255 |
| hand_nudged | 0.256 | 0.256 | 0.256 | 0.255 | 0.255 |
| biped_light_nudged | 0.367 | 0.367 | 0.367 | 0.282 | 0.282 |
| hand_turned | 0.256 | 0.256 | 0.256 | 0.263 | 0.263 |
| hand_closed | 0.257 | 0.257 | 0.257 | 0.252 | 0.252 |
| female_legs_touch | 1.031 | 1.031 | 1.031 | 1.200 ⚠ | 1.201 ⚠ |
| heavy_arm_touch | 2.164 | 2.164 | 2.164 | 2.361 | 2.358 |
| head_off0p5 | 0.444 | 0.444 | 0.444 | 0.505 | 0.505 |
| head_off2 | 0.235 | 0.235 | 0.535 | 0.505 | 0.505 |
| head_off5 | 0.196 | 0.196 | 0.540 | 0.505 | 0.505 |
| hand_off0p5 | 0.256 | 0.256 | 0.256 | 0.255 | 0.255 |
| hand_off2 | 0.194 | 0.194 | 0.256 | 0.255 | 0.255 |
| hand_off5 | 0.054 | 0.054 | 0.256 | 0.255 | 0.255 |
| female_turn7_up | 0.987 | 0.987 | 0.987 | 1.196 | 1.194 |
| female_turn7_tilt | 0.987 | 0.987 | 0.987 | 1.287 ⚠ | 1.284 ⚠ |
| female_turn30_up | 0.987 | 0.987 | 0.987 | 1.222 | 1.253 |
| female_turn30_tilt | 0.987 | 0.987 | 0.987 | 1.213 ⚠ | 1.222 ⚠ |
| male_objscale | 1.052 | 1.052 | 1.052 | 0.919 ⚠ | 0.919 ⚠ |
| heavy_flipped | 2.164 | 2.164 | 2.164 | 2.098 ⚠ | 2.098 ⚠ |
| dog_groups_other | 0.305 | 0.305 | 0.305 | 0.248 ⚠ | 0.248 ⚠ |
| female_groups_stale | 0.987 | 0.987 | 0.987 | 1.201 ⚠ | 1.206 ⚠ |

### Bones per point, average — ⛔ DO NOT DECIDE ON THIS

Counted above 0.001.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 2.24 | 2.24 | 2.24 | 2.34 | 2.34 |
| biped_heavy | 2.21 | 2.21 | 2.21 | 2.33 | 2.33 |
| body_male_realistic | 2.59 | 2.59 | 2.59 | 3.05 ⚠ | 3.05 ⚠ |
| body_female_stylized | 2.30 | 2.30 | 2.30 | 2.85 ⚠ | 2.85 ⚠ |
| hand_realistic | 2.32 | 2.32 | 2.32 | 2.71 | 2.71 |
| foot_realistic | 1.90 | 1.90 | 1.90 | 2.37 | 2.38 |
| quad_dog | 2.47 | 2.47 | 2.47 | 2.63 ⚠ | 2.63 ⚠ |
| wing_bird | 2.31 | 2.31 | 2.31 | 2.50 ⚠ | 2.50 ⚠ |
| head_stylized | 4.46 | 4.46 | 4.46 | 3.80 | 3.79 |
| biped_light_tiny | ❌ | 2.24 | 2.24 | 2.89 | 2.89 |
| biped_light_huge | 2.24 | 2.24 | 2.24 | 2.89 | 2.89 |
| body_male_tiny | ❌ | 2.59 | 2.59 | 3.27 ⚠ | 3.27 ⚠ |
| body_male_huge | 2.59 | 2.59 | 2.59 | 3.27 ⚠ | 3.27 ⚠ |
| body_male_eyes | 2.54 | 2.54 | 2.54 | 3.14 ⚠ | 3.14 ⚠ |
| body_male_face | 3.18 | 3.18 | 3.18 | 3.03 ⚠ | 3.03 ⚠ |
| biped_light_loose | 2.20 | 2.20 | 2.20 | 2.43 ⚠ | 2.42 ⚠ |
| biped_light_floating | 2.24 ⚠ | 2.31 | 2.31 | 2.38 ⚠ | 2.38 ⚠ |
| biped_light_holes | 2.20 | 2.20 | 2.20 | 2.30 ⚠ | 2.30 ⚠ |
| body_male_neckcut | 2.41 | 2.41 | 2.41 | 2.73 ⚠ | 2.73 ⚠ |
| biped_heavy_dressed | 2.28 | 2.28 | 2.28 | 2.52 ⚠ | 2.52 ⚠ |
| body_male_shell_sep | 2.72 | 2.72 | 2.72 | 3.15 ⚠ | 3.15 ⚠ |
| body_male_shell_joined | 2.76 | 2.76 | 2.76 | 3.15 ⚠ | 3.15 ⚠ |
| biped_light_legs_together | 2.24 | 2.24 | 2.24 | 2.34 | 2.34 |
| biped_light_arm_on_torso | 2.23 | 2.23 | 2.23 | 2.35 | 2.33 |
| biped_heavy_dense200k | 2.22 | 2.22 | 2.22 | 2.34 | 2.34 |
| biped_heavy_dense500k | ❌ | 2.22 | 2.22 | 2.35 | 2.34 |
| biped_light_far8 | 2.98 | 2.98 | 2.24 | 2.34 | 2.34 |
| biped_light_far100 | ❌ | ❌ | 2.24 | 2.34 | 2.34 |
| body_male_far8 | 3.53 | 3.53 | 2.59 | 3.05 ⚠ | 3.05 ⚠ |
| body_male_far100 | 6.95 | 6.95 | 2.59 | 3.05 ⚠ | 3.05 ⚠ |
| hand_far8 | 7.34 | 7.34 | 2.32 | 2.71 | 2.71 |
| hand_far100 | 5.82 | 5.82 | 2.32 | 2.71 | 2.71 |
| hand_nudged | 2.32 | 2.32 | 2.32 | 2.71 | 2.71 |
| biped_light_nudged | 2.24 | 2.24 | 2.24 | 2.34 | 2.34 |
| hand_turned | 2.32 | 2.32 | 2.32 | 2.68 | 2.68 |
| hand_closed | 2.33 | 2.33 | 2.33 | 2.69 | 2.69 |
| female_legs_touch | 2.30 | 2.30 | 2.30 | 2.83 ⚠ | 2.83 ⚠ |
| heavy_arm_touch | 2.22 | 2.22 | 2.22 | 2.34 | 2.34 |
| head_off0p5 | 4.76 | 4.76 | 4.76 | 3.80 | 3.79 |
| head_off2 | 6.10 | 6.10 | 4.42 | 3.80 | 3.79 |
| head_off5 | 7.23 | 7.23 | 4.42 | 3.80 | 3.79 |
| hand_off0p5 | 2.32 | 2.32 | 2.32 | 2.71 | 2.71 |
| hand_off2 | 2.98 | 2.98 | 2.32 | 2.71 | 2.71 |
| hand_off5 | 7.27 | 7.27 | 2.32 | 2.71 | 2.71 |
| female_turn7_up | 2.30 | 2.30 | 2.30 | 2.83 | 2.83 |
| female_turn7_tilt | 2.30 | 2.30 | 2.30 | 2.82 ⚠ | 2.81 ⚠ |
| female_turn30_up | 2.30 | 2.30 | 2.30 | 2.84 | 2.83 |
| female_turn30_tilt | 2.30 | 2.30 | 2.30 | 2.81 ⚠ | 2.81 ⚠ |
| male_objscale | 2.59 | 2.59 | 2.59 | 3.27 ⚠ | 3.27 ⚠ |
| heavy_flipped | 2.49 | 2.49 | 2.49 | 2.33 ⚠ | 2.33 ⚠ |
| dog_groups_other | 2.47 | 2.47 | 2.47 | 2.63 ⚠ | 2.63 ⚠ |
| female_groups_stale | 2.30 | 2.30 | 2.30 | 2.85 ⚠ | 2.85 ⚠ |

### Bones per point, maximum — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 6 | 6 | 6 | 4 | 4 |
| biped_heavy | 7 | 7 | 7 | 4 | 4 |
| body_male_realistic | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_female_stylized | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| hand_realistic | 7 | 7 | 7 | 4 | 4 |
| foot_realistic | 5 | 5 | 5 | 4 | 4 |
| quad_dog | 8 | 8 | 8 | 4 ⚠ | 4 ⚠ |
| wing_bird | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| head_stylized | 13 | 13 | 13 | 4 | 4 |
| biped_light_tiny | ❌ | 6 | 6 | 4 | 4 |
| biped_light_huge | 6 | 6 | 6 | 4 | 4 |
| body_male_tiny | ❌ | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_huge | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_eyes | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_face | 16 | 16 | 16 | 4 ⚠ | 4 ⚠ |
| biped_light_loose | 6 | 6 | 6 | 4 ⚠ | 4 ⚠ |
| biped_light_floating | 6 ⚠ | 6 | 6 | 4 ⚠ | 4 ⚠ |
| biped_light_holes | 6 | 6 | 6 | 4 ⚠ | 4 ⚠ |
| body_male_neckcut | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| biped_heavy_dressed | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_shell_sep | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_shell_joined | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| biped_light_legs_together | 6 | 6 | 6 | 4 | 4 |
| biped_light_arm_on_torso | 6 | 6 | 6 | 4 | 4 |
| biped_heavy_dense200k | 7 | 7 | 7 | 4 | 4 |
| biped_heavy_dense500k | ❌ | 7 | 7 | 4 | 4 |
| biped_light_far8 | 7 | 7 | 6 | 4 | 4 |
| biped_light_far100 | ❌ | ❌ | 6 | 4 | 4 |
| body_male_far8 | 9 | 9 | 7 | 4 ⚠ | 4 ⚠ |
| body_male_far100 | 12 | 12 | 7 | 4 ⚠ | 4 ⚠ |
| hand_far8 | 9 | 9 | 7 | 4 | 4 |
| hand_far100 | 6 | 6 | 7 | 4 | 4 |
| hand_nudged | 7 | 7 | 7 | 4 | 4 |
| biped_light_nudged | 6 | 6 | 6 | 4 | 4 |
| hand_turned | 7 | 7 | 7 | 4 | 4 |
| hand_closed | 7 | 7 | 7 | 4 | 4 |
| female_legs_touch | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| heavy_arm_touch | 7 | 7 | 7 | 4 | 4 |
| head_off0p5 | 14 | 14 | 14 | 4 | 4 |
| head_off2 | 14 | 14 | 12 | 4 | 4 |
| head_off5 | 19 | 19 | 12 | 4 | 4 |
| hand_off0p5 | 7 | 7 | 7 | 4 | 4 |
| hand_off2 | 7 | 7 | 7 | 4 | 4 |
| hand_off5 | 10 | 10 | 7 | 4 | 4 |
| female_turn7_up | 7 | 7 | 7 | 4 | 4 |
| female_turn7_tilt | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| female_turn30_up | 7 | 7 | 7 | 4 | 4 |
| female_turn30_tilt | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| male_objscale | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| heavy_flipped | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |
| dog_groups_other | 8 | 8 | 8 | 4 ⚠ | 4 ⚠ |
| female_groups_stale | 7 | 7 | 7 | 4 ⚠ | 4 ⚠ |

### Points whose weights do not add up to 1 — ⛔ DO NOT DECIDE ON THIS

Blender evens this out while posing.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 305 | 305 | 305 | 0 | 0 |
| biped_heavy | 2288 | 2288 | 2288 | 0 | 0 |
| body_male_realistic | 7225 | 7225 | 7225 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 7681 | 7681 | 7681 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 584 | 584 | 584 | 0 | 0 |
| foot_realistic | 629 | 629 | 629 | 0 | 0 |
| quad_dog | 356 | 356 | 356 | 0 ⚠ | 0 ⚠ |
| wing_bird | 333 | 333 | 333 | 0 ⚠ | 0 ⚠ |
| head_stylized | 3915 | 3915 | 3915 | 0 | 0 |
| biped_light_tiny | ❌ | 305 | 305 | 0 | 0 |
| biped_light_huge | 305 | 305 | 305 | 0 | 0 |
| body_male_tiny | ❌ | 7227 | 7227 | 0 ⚠ | 0 ⚠ |
| body_male_huge | 7224 | 7224 | 7224 | 0 ⚠ | 0 ⚠ |
| body_male_eyes | 7225 | 7225 | 7225 | 0 ⚠ | 0 ⚠ |
| body_male_face | 7224 | 7224 | 7224 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 305 | 305 | 305 | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 305 ⚠ | 305 | 305 | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 285 | 285 | 285 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 4105 | 4105 | 4105 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 3310 | 3310 | 3310 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 8488 | 8488 | 8488 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 8194 | 8194 | 8194 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 305 | 305 | 305 | 0 | 0 |
| biped_light_arm_on_torso | 305 | 305 | 305 | 0 | 0 |
| biped_heavy_dense200k | 103955 | 103917 | 103917 | 0 | 0 |
| biped_heavy_dense500k | ❌ | 255666 | 255666 | 0 | 0 |
| biped_light_far8 | 510 | 510 | 305 | 0 | 0 |
| biped_light_far100 | ❌ | ❌ | 305 | 0 | 0 |
| body_male_far8 | 9075 | 9075 | 7224 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 10577 | 10577 | 7224 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 485 | 485 | 582 | 0 | 0 |
| hand_far100 | 147 | 147 | 582 | 0 | 0 |
| hand_nudged | 584 | 584 | 584 | 0 | 0 |
| biped_light_nudged | 305 | 305 | 305 | 0 | 0 |
| hand_turned | 582 | 582 | 582 | 0 | 0 |
| hand_closed | 575 | 575 | 575 | 0 | 0 |
| female_legs_touch | 7657 | 7657 | 7657 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 2214 | 2214 | 2214 | 0 | 0 |
| head_off0p5 | 4070 | 4070 | 4070 | 0 | 0 |
| head_off2 | 4114 | 4114 | 3900 | 0 | 0 |
| head_off5 | 4114 | 4114 | 3898 | 0 | 0 |
| hand_off0p5 | 582 | 582 | 582 | 0 | 0 |
| hand_off2 | 710 | 710 | 582 | 0 | 0 |
| hand_off5 | 773 | 773 | 582 | 0 | 0 |
| female_turn7_up | 7681 | 7681 | 7681 | 0 | 0 |
| female_turn7_tilt | 7677 | 7677 | 7677 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 7681 | 7681 | 7681 | 0 | 0 |
| female_turn30_tilt | 7672 | 7672 | 7672 | 0 ⚠ | 0 ⚠ |
| male_objscale | 7225 | 7225 | 7225 | 0 ⚠ | 0 ⚠ |
| heavy_flipped | 2488 | 2488 | 2488 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 356 | 356 | 356 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 7681 | 7681 | 7681 | 0 ⚠ | 0 ⚠ |

### Negative weights — ⛔ DO NOT DECIDE ON THIS

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 0 | 0 | 0 |
| biped_heavy | 0 | 0 | 0 | 0 | 0 |
| body_male_realistic | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_female_stylized | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_realistic | 0 | 0 | 0 | 0 | 0 |
| foot_realistic | 0 | 0 | 0 | 0 | 0 |
| quad_dog | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| wing_bird | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| head_stylized | 0 | 0 | 0 | 0 | 0 |
| biped_light_tiny | ❌ | 0 | 0 | 0 | 0 |
| biped_light_huge | 0 | 0 | 0 | 0 | 0 |
| body_male_tiny | ❌ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_huge | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_eyes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_face | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_loose | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_floating | 0 ⚠ | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_holes | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_neckcut | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_heavy_dressed | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_sep | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_shell_joined | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| biped_light_legs_together | 0 | 0 | 0 | 0 | 0 |
| biped_light_arm_on_torso | 0 | 0 | 0 | 0 | 0 |
| biped_heavy_dense200k | 0 | 0 | 0 | 0 | 0 |
| biped_heavy_dense500k | ❌ | 0 | 0 | 0 | 0 |
| biped_light_far8 | 0 | 0 | 0 | 0 | 0 |
| biped_light_far100 | ❌ | ❌ | 0 | 0 | 0 |
| body_male_far8 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| body_male_far100 | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| hand_far8 | 0 | 0 | 0 | 0 | 0 |
| hand_far100 | 0 | 0 | 0 | 0 | 0 |
| hand_nudged | 0 | 0 | 0 | 0 | 0 |
| biped_light_nudged | 0 | 0 | 0 | 0 | 0 |
| hand_turned | 0 | 0 | 0 | 0 | 0 |
| hand_closed | 0 | 0 | 0 | 0 | 0 |
| female_legs_touch | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_arm_touch | 0 | 0 | 0 | 0 | 0 |
| head_off0p5 | 0 | 0 | 0 | 0 | 0 |
| head_off2 | 0 | 0 | 0 | 0 | 0 |
| head_off5 | 0 | 0 | 0 | 0 | 0 |
| hand_off0p5 | 0 | 0 | 0 | 0 | 0 |
| hand_off2 | 0 | 0 | 0 | 0 | 0 |
| hand_off5 | 0 | 0 | 0 | 0 | 0 |
| female_turn7_up | 0 | 0 | 0 | 0 | 0 |
| female_turn7_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_turn30_up | 0 | 0 | 0 | 0 | 0 |
| female_turn30_tilt | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| male_objscale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| heavy_flipped | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| dog_groups_other | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |
| female_groups_stale | 0 | 0 | 0 | 0 ⚠ | 0 ⚠ |

### Peak extra memory of the method (MB) — ⛔ DO NOT DECIDE ON THIS

Only the dense cases show it; 0 or - = too small to see.

| case | native_auto | repaired_default | repaired_centre | volume_weights | volume_weights_eps025 |
|---|---|---|---|---|---|
| biped_light | 0 | 0 | 0 | 291 | 291 |
| biped_heavy | 14 | 14 | 14 | 723 | 725 |
| body_male_realistic | 19 | 19 | 13 | 850 ⚠ | 841 ⚠ |
| body_female_stylized | 38 | 41 | 41 | 649 ⚠ | 661 ⚠ |
| hand_realistic | 0 | 0 | - | 49 | 48 |
| foot_realistic | 0 | 0 | 0 | 21 | 20 |
| quad_dog | 1 | 1 | 1 | 122 ⚠ | 121 ⚠ |
| wing_bird | 1 | 1 | 1 | 464 ⚠ | 489 ⚠ |
| head_stylized | 19 | 20 | 19 | 1602 | 1596 |
| biped_light_tiny | 0 | 0 | 1 | 530 | 527 |
| biped_light_huge | 0 | 0 | 0 | 530 | 530 |
| body_male_tiny | 0 | 19 | 19 | 1664 ⚠ | 1645 ⚠ |
| body_male_huge | 19 | 19 | 19 | 1668 ⚠ | 1658 ⚠ |
| body_male_eyes | 19 | 19 | 19 | 825 ⚠ | 860 ⚠ |
| body_male_face | 19 | 15 | 17 | 878 ⚠ | 845 ⚠ |
| biped_light_loose | 0 | - | 0 | 696 ⚠ | 694 ⚠ |
| biped_light_floating | 0 ⚠ | 1 | 0 | 322 ⚠ | 323 ⚠ |
| biped_light_holes | 0 | 0 | 0 | 305 ⚠ | 307 ⚠ |
| body_male_neckcut | 10 | 4 | 10 | 1121 ⚠ | 1135 ⚠ |
| biped_heavy_dressed | 14 | 16 | 16 | 842 ⚠ | 843 ⚠ |
| body_male_shell_sep | 19 | 17 | 19 | 940 ⚠ | 899 ⚠ |
| body_male_shell_joined | 25 | 26 | 23 | 942 ⚠ | 986 ⚠ |
| biped_light_legs_together | 0 | 1 | 0 | 320 | 320 |
| biped_light_arm_on_torso | 0 | 0 | - | 284 | 295 |
| biped_heavy_dense200k | 1172 | 1200 | 1232 | 889 | 889 |
| biped_heavy_dense500k | 981 | 3938 | 3934 | 1866 | 1865 |
| biped_light_far8 | 0 | 1 | 0 | 291 | 291 |
| biped_light_far100 | 0 | 1 | 0 | 291 | 291 |
| body_male_far8 | 19 | 19 | 19 | 904 ⚠ | 848 ⚠ |
| body_male_far100 | 19 | 19 | 15 | 863 ⚠ | 864 ⚠ |
| hand_far8 | 1 | 0 | 0 | 49 | 49 |
| hand_far100 | 0 | 0 | 0 | 49 | 49 |
| hand_nudged | 0 | 0 | 0 | 49 | 49 |
| biped_light_nudged | 0 | 0 | 0 | 291 | 291 |
| hand_turned | 0 | 0 | 0 | 48 | 52 |
| hand_closed | 0 | 0 | 0 | 46 | 46 |
| female_legs_touch | 39 | 41 | 41 | 669 ⚠ | 624 ⚠ |
| heavy_arm_touch | 15 | 14 | 14 | 630 | 627 |
| head_off0p5 | 19 | 20 | 20 | 1605 | 1598 |
| head_off2 | 18 | 19 | 20 | 1603 | 1605 |
| head_off5 | 19 | 19 | 20 | 1600 | 1597 |
| hand_off0p5 | 0 | 0 | 0 | 49 | 49 |
| hand_off2 | 0 | 0 | 0 | 48 | 49 |
| hand_off5 | 1 | 0 | 0 | 49 | 49 |
| female_turn7_up | 40 | 41 | 41 | 660 | 666 |
| female_turn7_tilt | 40 | 41 | 41 | 669 ⚠ | 705 ⚠ |
| female_turn30_up | 40 | 40 | 41 | 689 | 688 |
| female_turn30_tilt | 39 | 41 | 41 | 786 ⚠ | 775 ⚠ |
| male_objscale | 19 | 19 | 15 | 1650 ⚠ | 1641 ⚠ |
| heavy_flipped | 14 | 14 | 14 | 723 ⚠ | 725 ⚠ |
| dog_groups_other | 1 | 1 | 1 | 122 ⚠ | 122 ⚠ |
| female_groups_stale | 40 | 40 | 40 | 654 ⚠ | 664 ⚠ |

### What Bforartists printed

| case | method | message |
|---|---|---|
| biped_light | volume_weights | changed: envelope radii |
| biped_light | volume_weights_eps025 | changed: envelope radii |
| biped_heavy | volume_weights | changed: envelope radii |
| biped_heavy | volume_weights_eps025 | changed: envelope radii |
| body_male_realistic | volume_weights | changed: envelope radii |
| body_male_realistic | volume_weights_eps025 | changed: envelope radii |
| body_female_stylized | volume_weights | changed: envelope radii |
| body_female_stylized | volume_weights_eps025 | changed: envelope radii |
| hand_realistic | volume_weights | changed: envelope radii |
| hand_realistic | volume_weights_eps025 | changed: envelope radii |
| foot_realistic | volume_weights | changed: envelope radii |
| foot_realistic | volume_weights_eps025 | changed: envelope radii |
| quad_dog | volume_weights | changed: envelope radii |
| quad_dog | volume_weights_eps025 | changed: envelope radii |
| wing_bird | volume_weights | changed: envelope radii |
| wing_bird | volume_weights_eps025 | changed: envelope radii |
| head_stylized | volume_weights | changed: envelope radii |
| head_stylized | volume_weights_eps025 | changed: envelope radii |
| biped_light_tiny | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |
| body_male_tiny | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |
| body_male_eyes | volume_weights | changed: envelope radii |
| body_male_eyes | volume_weights_eps025 | changed: envelope radii |
| body_male_face | volume_weights | changed: envelope radii |
| body_male_face | volume_weights_eps025 | changed: envelope radii |
| biped_light_loose | volume_weights | changed: envelope radii |
| biped_light_loose | volume_weights_eps025 | changed: envelope radii |
| biped_light_floating | volume_weights | changed: envelope radii |
| biped_light_floating | volume_weights_eps025 | changed: envelope radii |
| biped_light_holes | volume_weights | changed: envelope radii |
| biped_light_holes | volume_weights_eps025 | changed: envelope radii |
| body_male_neckcut | volume_weights | changed: envelope radii |
| body_male_neckcut | volume_weights_eps025 | changed: envelope radii |
| biped_heavy_dressed | volume_weights | changed: envelope radii |
| biped_heavy_dressed | volume_weights_eps025 | changed: envelope radii |
| body_male_shell_sep | volume_weights | changed: envelope radii |
| body_male_shell_sep | volume_weights_eps025 | changed: envelope radii |
| body_male_shell_joined | volume_weights | changed: envelope radii |
| body_male_shell_joined | volume_weights_eps025 | changed: envelope radii |
| biped_light_legs_together | volume_weights | changed: envelope radii |
| biped_light_legs_together | volume_weights_eps025 | changed: envelope radii |
| biped_light_arm_on_torso | volume_weights | changed: envelope radii |
| biped_light_arm_on_torso | volume_weights_eps025 | changed: envelope radii |
| biped_heavy_dense200k | volume_weights | changed: envelope radii |
| biped_heavy_dense200k | volume_weights_eps025 | changed: envelope radii |
| biped_heavy_dense500k | native_auto | Warning: Bone Heat Weighting: failed to find solution for one or more bones |
| biped_heavy_dense500k | volume_weights | changed: envelope radii |
| biped_heavy_dense500k | volume_weights_eps025 | changed: envelope radii |
| biped_light_far8 | volume_weights | changed: envelope radii |
| biped_light_far8 | volume_weights_eps025 | changed: envelope radii |
| biped_light_far100 | volume_weights | changed: envelope radii |
| biped_light_far100 | volume_weights_eps025 | changed: envelope radii |
| body_male_far8 | volume_weights | changed: envelope radii |
| body_male_far8 | volume_weights_eps025 | changed: envelope radii |
| body_male_far100 | volume_weights | changed: envelope radii |
| body_male_far100 | volume_weights_eps025 | changed: envelope radii |
| hand_far8 | volume_weights | changed: envelope radii |
| hand_far8 | volume_weights_eps025 | changed: envelope radii |
| hand_far100 | volume_weights | changed: envelope radii |
| hand_far100 | volume_weights_eps025 | changed: envelope radii |
| hand_nudged | volume_weights | changed: envelope radii |
| hand_nudged | volume_weights_eps025 | changed: envelope radii |
| biped_light_nudged | volume_weights | changed: envelope radii |
| biped_light_nudged | volume_weights_eps025 | changed: envelope radii |
| hand_turned | volume_weights | changed: envelope radii |
| hand_turned | volume_weights_eps025 | changed: envelope radii |
| hand_closed | volume_weights | changed: envelope radii |
| hand_closed | volume_weights_eps025 | changed: envelope radii |
| female_legs_touch | volume_weights | changed: envelope radii |
| female_legs_touch | volume_weights_eps025 | changed: envelope radii |
| heavy_arm_touch | volume_weights | changed: envelope radii |
| heavy_arm_touch | volume_weights_eps025 | changed: envelope radii |
| head_off0p5 | volume_weights | changed: envelope radii |
| head_off0p5 | volume_weights_eps025 | changed: envelope radii |
| head_off2 | volume_weights | changed: envelope radii |
| head_off2 | volume_weights_eps025 | changed: envelope radii |
| head_off5 | volume_weights | changed: envelope radii |
| head_off5 | volume_weights_eps025 | changed: envelope radii |
| hand_off0p5 | volume_weights | changed: envelope radii |
| hand_off0p5 | volume_weights_eps025 | changed: envelope radii |
| hand_off2 | volume_weights | changed: envelope radii |
| hand_off2 | volume_weights_eps025 | changed: envelope radii |
| hand_off5 | volume_weights | changed: envelope radii |
| hand_off5 | volume_weights_eps025 | changed: envelope radii |
| female_turn7_up | volume_weights | changed: envelope radii |
| female_turn7_up | volume_weights_eps025 | changed: envelope radii |
| female_turn7_tilt | volume_weights | changed: envelope radii |
| female_turn7_tilt | volume_weights_eps025 | changed: envelope radii |
| female_turn30_up | volume_weights | changed: envelope radii |
| female_turn30_up | volume_weights_eps025 | changed: envelope radii |
| female_turn30_tilt | volume_weights | changed: envelope radii |
| female_turn30_tilt | volume_weights_eps025 | changed: envelope radii |
| heavy_flipped | volume_weights | changed: envelope radii |
| heavy_flipped | volume_weights_eps025 | changed: envelope radii |
| dog_groups_other | volume_weights | changed: envelope radii |
| dog_groups_other | volume_weights_eps025 | changed: envelope radii |
| female_groups_stale | volume_weights | changed: envelope radii |
| female_groups_stale | volume_weights_eps025 | changed: envelope radii |

### Difference from native_auto on the same case — ⚠ WITH CARE (size of a difference, not quality)

Weights: per point, 0 = the same, 1 = entirely other bones. Position: over all poses.

| case | method | weight mean | weight max | points differing > 0.1 (%) | position mean (mm) | position mean (% height) | 95th (mm) | max (mm) | max (% height) |
|---|---|---|---|---|---|---|---|---|---|
| biped_light | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light | volume_weights | 0.102 | 0.54 | 27.6 | 0.344 | 0.019 | 1.71 | 45.7 | 2.53 |
| biped_light | volume_weights_eps025 | 0.102 | 0.54 | 27.6 | 0.344 | 0.019 | 1.71 | 45.7 | 2.53 |
| biped_heavy | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy | volume_weights | 0.069 | 0.45 | 25.0 | 0.19 | 0.011 | 0.522 | 32.4 | 1.80 |
| biped_heavy | volume_weights_eps025 | 0.069 | 0.45 | 25.0 | 0.19 | 0.011 | 0.521 | 32.4 | 1.80 |
| body_male_realistic | repaired_default | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.96e-14 | 0.106 | 0.01 |
| body_male_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.96e-14 | 0.106 | 0.01 |
| body_male_realistic | volume_weights | 0.087 | 0.65 | 30.1 | 0.265 | 0.016 | 1.22 | 55.5 | 3.28 |
| body_male_realistic | volume_weights_eps025 | 0.087 | 0.65 | 30.1 | 0.265 | 0.016 | 1.22 | 55.5 | 3.28 |
| body_female_stylized | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_female_stylized | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_female_stylized | volume_weights | 0.085 | 0.75 | 28.9 | 0.265 | 0.016 | 1.11 | 56.4 | 3.49 |
| body_female_stylized | volume_weights_eps025 | 0.084 | 0.75 | 28.6 | 0.265 | 0.016 | 1.11 | 56.4 | 3.49 |
| hand_realistic | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_realistic | volume_weights | 0.076 | 0.60 | 27.1 | 0.25 | 0.089 | 1.46 | 9.57 | 3.39 |
| hand_realistic | volume_weights_eps025 | 0.076 | 0.60 | 27.1 | 0.25 | 0.089 | 1.46 | 9.58 | 3.39 |
| foot_realistic | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| foot_realistic | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| foot_realistic | volume_weights | 0.076 | 0.54 | 26.5 | 0.455 | 0.256 | 2.26 | 18.4 | 10.32 |
| foot_realistic | volume_weights_eps025 | 0.076 | 0.54 | 26.5 | 0.455 | 0.256 | 2.26 | 18.4 | 10.32 |
| quad_dog | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| quad_dog | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| quad_dog | volume_weights | 0.097 | 0.68 | 35.9 | 0.292 | 0.029 | 1.39 | 29.5 | 2.90 |
| quad_dog | volume_weights_eps025 | 0.097 | 0.68 | 35.9 | 0.292 | 0.029 | 1.39 | 29.5 | 2.90 |
| wing_bird | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| wing_bird | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| wing_bird | volume_weights | 0.114 | 0.67 | 34.4 | 1.26 | 0.144 | 5.77 | 84.4 | 9.65 |
| wing_bird | volume_weights_eps025 | 0.113 | 0.67 | 34.3 | 1.24 | 0.142 | 5.58 | 84.4 | 9.65 |
| head_stylized | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_stylized | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_stylized | volume_weights | 0.304 | 0.86 | 87.3 | 0.785 | 0.209 | 4.99 | 33.3 | 8.85 |
| head_stylized | volume_weights_eps025 | 0.302 | 0.86 | 86.7 | 0.756 | 0.201 | 4.86 | 32 | 8.52 |
| biped_light_tiny | repaired_default | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | volume_weights | not comparable: native_auto failed | | | | | | | |
| biped_light_tiny | volume_weights_eps025 | not comparable: native_auto failed | | | | | | | |
| biped_light_huge | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_huge | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_huge | volume_weights | 0.163 | 0.60 | 60.2 | 63.4 | 0.035 | 352 | 6.17e+03 | 3.41 |
| biped_light_huge | volume_weights_eps025 | 0.163 | 0.60 | 60.2 | 63.4 | 0.035 | 352 | 6.17e+03 | 3.41 |
| body_male_tiny | repaired_default | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | repaired_centre | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | volume_weights | not comparable: native_auto failed | | | | | | | |
| body_male_tiny | volume_weights_eps025 | not comparable: native_auto failed | | | | | | | |
| body_male_huge | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_huge | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_huge | volume_weights | 0.199 | 1.00 | 54.5 | 41.9 | 0.025 | 224 | 5.68e+03 | 3.36 |
| body_male_huge | volume_weights_eps025 | 0.199 | 1.00 | 54.5 | 41.9 | 0.025 | 224 | 5.68e+03 | 3.36 |
| body_male_eyes | repaired_default | 0.000 | 0.00 | 0.0 | 1.9e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_eyes | repaired_centre | 0.000 | 0.00 | 0.0 | 1.9e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_eyes | volume_weights | 0.088 | 0.65 | 28.3 | 0.268 | 0.016 | 1.43 | 55.5 | 3.28 |
| body_male_eyes | volume_weights_eps025 | 0.088 | 0.65 | 32.3 | 0.266 | 0.016 | 1.34 | 55.5 | 3.28 |
| body_male_face | repaired_default | 0.000 | 0.03 | 0.0 | 2.51e-10 | 0.000 | 0 | 2.68e-06 | 0.00 |
| body_male_face | repaired_centre | 0.000 | 0.03 | 0.0 | 2.51e-10 | 0.000 | 0 | 2.68e-06 | 0.00 |
| body_male_face | volume_weights | 0.184 | 1.00 | 51.7 | 0.22 | 0.013 | 0.568 | 55.5 | 3.28 |
| body_male_face | volume_weights_eps025 | 0.185 | 1.00 | 51.7 | 0.22 | 0.013 | 0.568 | 55.5 | 3.28 |
| biped_light_loose | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_loose | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_loose | volume_weights | 0.142 | 1.00 | 35.9 | 0.717 | 0.040 | 1.49 | 197 | 10.90 |
| biped_light_loose | volume_weights_eps025 | 0.142 | 1.00 | 35.9 | 0.716 | 0.040 | 1.49 | 197 | 10.90 |
| biped_light_floating | repaired_default | 0.012 | 0.50 | 2.3 | 0.684 | 0.038 | 0 | 301 | 16.66 |
| biped_light_floating | repaired_centre | 0.012 | 0.50 | 2.3 | 0.684 | 0.038 | 0 | 301 | 16.66 |
| biped_light_floating | volume_weights | 0.111 | 0.54 | 29.3 | 1.05 | 0.058 | 2.22 | 326 | 18.04 |
| biped_light_floating | volume_weights_eps025 | 0.111 | 0.54 | 29.3 | 1.05 | 0.058 | 2.22 | 326 | 18.04 |
| biped_light_holes | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_holes | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_holes | volume_weights | 0.104 | 0.71 | 26.8 | 0.332 | 0.018 | 1.35 | 47.7 | 2.64 |
| biped_light_holes | volume_weights_eps025 | 0.104 | 0.71 | 26.8 | 0.332 | 0.018 | 1.35 | 47.7 | 2.64 |
| body_male_neckcut | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_neckcut | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| body_male_neckcut | volume_weights | 0.100 | 0.64 | 35.8 | 0.356 | 0.021 | 1.38 | 55.1 | 3.26 |
| body_male_neckcut | volume_weights_eps025 | 0.100 | 0.64 | 35.8 | 0.356 | 0.021 | 1.38 | 55.1 | 3.26 |
| biped_heavy_dressed | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy_dressed | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_heavy_dressed | volume_weights | 0.080 | 0.61 | 29.7 | 0.317 | 0.018 | 1.36 | 33.7 | 1.87 |
| biped_heavy_dressed | volume_weights_eps025 | 0.080 | 0.61 | 29.7 | 0.317 | 0.018 | 1.36 | 33.7 | 1.87 |
| body_male_shell_sep | repaired_default | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_sep | repaired_centre | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_sep | volume_weights | 0.098 | 0.85 | 35.6 | 0.407 | 0.024 | 1.95 | 97.8 | 5.79 |
| body_male_shell_sep | volume_weights_eps025 | 0.099 | 0.96 | 35.6 | 0.415 | 0.025 | 1.96 | 102 | 6.06 |
| body_male_shell_joined | repaired_default | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_joined | repaired_centre | 0.000 | 0.00 | 0.0 | 1.87e-05 | 0.000 | 1.39e-14 | 0.106 | 0.01 |
| body_male_shell_joined | volume_weights | 0.165 | 1.00 | 38.4 | 1.14 | 0.067 | 3.49 | 236 | 13.99 |
| body_male_shell_joined | volume_weights_eps025 | 0.166 | 1.00 | 38.4 | 1.15 | 0.068 | 3.51 | 236 | 13.99 |
| biped_light_legs_together | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_legs_together | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_legs_together | volume_weights | 0.103 | 0.54 | 29.1 | 0.362 | 0.020 | 1.79 | 44.4 | 2.45 |
| biped_light_legs_together | volume_weights_eps025 | 0.103 | 0.54 | 29.1 | 0.355 | 0.020 | 1.75 | 44.4 | 2.45 |
| biped_light_arm_on_torso | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_arm_on_torso | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_arm_on_torso | volume_weights | 0.103 | 0.66 | 27.9 | 0.396 | 0.022 | 1.61 | 110 | 6.10 |
| biped_light_arm_on_torso | volume_weights_eps025 | 0.102 | 0.54 | 27.9 | 0.35 | 0.019 | 1.49 | 45.7 | 2.53 |
| biped_heavy_dense200k | repaired_default | 0.000 | 0.00 | 0.0 | 6.21e-07 | 0.000 | 0 | 0.00587 | 0.00 |
| biped_heavy_dense200k | repaired_centre | 0.000 | 0.00 | 0.0 | 6.21e-07 | 0.000 | 0 | 0.00587 | 0.00 |
| biped_heavy_dense200k | volume_weights | 0.049 | 0.58 | 14.2 | 0.177 | 0.010 | 0.412 | 39.4 | 2.19 |
| biped_heavy_dense200k | volume_weights_eps025 | 0.049 | 0.58 | 14.2 | 0.177 | 0.010 | 0.413 | 39.4 | 2.19 |
| biped_heavy_dense500k | repaired_default | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | volume_weights | not comparable: native_auto failed | | | | | | | |
| biped_heavy_dense500k | volume_weights_eps025 | not comparable: native_auto failed | | | | | | | |
| biped_light_far8 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_far8 | repaired_centre | 0.176 | 1.00 | 40.8 | 3.12 | 0.172 | 18.5 | 127 | 7.02 |
| biped_light_far8 | volume_weights | 0.223 | 1.00 | 56.3 | 3.35 | 0.185 | 19.9 | 127 | 7.02 |
| biped_light_far8 | volume_weights_eps025 | 0.223 | 1.00 | 56.3 | 3.35 | 0.185 | 19.9 | 127 | 7.02 |
| biped_light_far100 | repaired_default | not comparable: native_auto and repaired_default failed | | | | | | | |
| biped_light_far100 | repaired_centre | not comparable: native_auto failed | | | | | | | |
| biped_light_far100 | volume_weights | not comparable: native_auto failed | | | | | | | |
| biped_light_far100 | volume_weights_eps025 | not comparable: native_auto failed | | | | | | | |
| body_male_far8 | repaired_default | 0.000 | 0.00 | 0.0 | 4.39e-05 | 0.000 | 8.29e-07 | 0.0972 | 0.01 |
| body_male_far8 | repaired_centre | 0.193 | 1.00 | 40.7 | 0.564 | 0.033 | 0.939 | 117 | 6.94 |
| body_male_far8 | volume_weights | 0.224 | 1.00 | 53.9 | 0.761 | 0.045 | 2.89 | 117 | 6.94 |
| body_male_far8 | volume_weights_eps025 | 0.224 | 1.00 | 53.9 | 0.761 | 0.045 | 2.88 | 117 | 6.94 |
| body_male_far100 | repaired_default | 0.000 | 0.00 | 0.0 | 0.00097 | 0.000 | 0.00342 | 0.00957 | 0.00 |
| body_male_far100 | repaired_centre | 0.870 | 1.00 | 95.8 | 39.4 | 2.330 | 184 | 922 | 54.55 |
| body_male_far100 | volume_weights | 0.888 | 1.00 | 97.7 | 39.3 | 2.324 | 184 | 922 | 54.55 |
| body_male_far100 | volume_weights_eps025 | 0.888 | 1.00 | 97.7 | 39.3 | 2.324 | 184 | 922 | 54.55 |
| hand_far8 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_far8 | repaired_centre | 0.608 | 1.00 | 86.8 | 11.4 | 4.033 | 39.1 | 61.5 | 21.76 |
| hand_far8 | volume_weights | 0.600 | 1.00 | 86.2 | 11.3 | 4.010 | 38.8 | 61.6 | 21.80 |
| hand_far8 | volume_weights_eps025 | 0.600 | 1.00 | 86.2 | 11.3 | 4.010 | 38.8 | 61.6 | 21.80 |
| hand_far100 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_far100 | repaired_centre | 0.781 | 1.00 | 91.7 | 29.3 | 10.349 | 103 | 208 | 73.71 |
| hand_far100 | volume_weights | 0.784 | 1.00 | 91.7 | 29.3 | 10.353 | 103 | 208 | 73.71 |
| hand_far100 | volume_weights_eps025 | 0.784 | 1.00 | 91.7 | 29.3 | 10.353 | 103 | 208 | 73.71 |
| hand_nudged | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_nudged | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_nudged | volume_weights | 0.076 | 0.60 | 27.1 | 0.25 | 0.089 | 1.46 | 9.57 | 3.39 |
| hand_nudged | volume_weights_eps025 | 0.076 | 0.60 | 27.1 | 0.25 | 0.089 | 1.46 | 9.58 | 3.39 |
| biped_light_nudged | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_nudged | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| biped_light_nudged | volume_weights | 0.102 | 0.54 | 27.6 | 0.344 | 0.019 | 1.71 | 45.7 | 2.53 |
| biped_light_nudged | volume_weights_eps025 | 0.102 | 0.54 | 27.6 | 0.344 | 0.019 | 1.71 | 45.7 | 2.53 |
| hand_turned | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_turned | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_turned | volume_weights | 0.077 | 0.64 | 29.6 | 0.245 | 0.087 | 1.42 | 8.33 | 2.95 |
| hand_turned | volume_weights_eps025 | 0.077 | 0.64 | 29.7 | 0.245 | 0.087 | 1.42 | 8.33 | 2.95 |
| hand_closed | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_closed | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_closed | volume_weights | 0.080 | 0.60 | 30.2 | 0.261 | 0.092 | 1.56 | 9.96 | 3.52 |
| hand_closed | volume_weights_eps025 | 0.080 | 0.60 | 30.2 | 0.261 | 0.092 | 1.56 | 9.96 | 3.52 |
| female_legs_touch | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_legs_touch | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_legs_touch | volume_weights | 0.084 | 0.75 | 28.5 | 0.262 | 0.016 | 1.1 | 57.6 | 3.56 |
| female_legs_touch | volume_weights_eps025 | 0.084 | 0.75 | 28.1 | 0.262 | 0.016 | 1.09 | 57.6 | 3.56 |
| heavy_arm_touch | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_arm_touch | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_arm_touch | volume_weights | 0.076 | 0.93 | 27.6 | 0.471 | 0.026 | 0.836 | 552 | 30.65 |
| heavy_arm_touch | volume_weights_eps025 | 0.074 | 0.92 | 27.5 | 0.357 | 0.020 | 0.729 | 546 | 30.32 |
| head_off0p5 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_off0p5 | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_off0p5 | volume_weights | 0.309 | 0.91 | 88.4 | 0.923 | 0.246 | 5.7 | 36 | 9.58 |
| head_off0p5 | volume_weights_eps025 | 0.308 | 0.91 | 87.7 | 0.896 | 0.238 | 5.6 | 36 | 9.58 |
| head_off2 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_off2 | repaired_centre | 0.276 | 1.00 | 63.0 | 0.596 | 0.159 | 4.04 | 30.8 | 8.19 |
| head_off2 | volume_weights | 0.407 | 0.99 | 94.8 | 1.18 | 0.314 | 7.17 | 35.9 | 9.56 |
| head_off2 | volume_weights_eps025 | 0.406 | 0.99 | 94.6 | 1.17 | 0.312 | 7.14 | 35.9 | 9.56 |
| head_off5 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| head_off5 | repaired_centre | 0.542 | 1.00 | 86.4 | 1.42 | 0.377 | 7.97 | 37.2 | 9.89 |
| head_off5 | volume_weights | 0.598 | 1.00 | 96.8 | 1.81 | 0.483 | 10.2 | 38.3 | 10.19 |
| head_off5 | volume_weights_eps025 | 0.598 | 1.00 | 96.8 | 1.83 | 0.488 | 10.3 | 38.3 | 10.19 |
| hand_off0p5 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_off0p5 | repaired_centre | 0.000 | 0.02 | 0.0 | 0.00143 | 0.001 | 0.000129 | 0.785 | 0.28 |
| hand_off0p5 | volume_weights | 0.076 | 0.60 | 27.0 | 0.25 | 0.088 | 1.46 | 9.57 | 3.39 |
| hand_off0p5 | volume_weights_eps025 | 0.076 | 0.60 | 27.0 | 0.25 | 0.088 | 1.46 | 9.58 | 3.39 |
| hand_off2 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_off2 | repaired_centre | 0.124 | 0.88 | 34.9 | 0.869 | 0.308 | 5.25 | 21 | 7.41 |
| hand_off2 | volume_weights | 0.164 | 0.99 | 51.0 | 0.961 | 0.340 | 5.33 | 23.3 | 8.23 |
| hand_off2 | volume_weights_eps025 | 0.164 | 0.99 | 51.0 | 0.961 | 0.340 | 5.33 | 23.3 | 8.23 |
| hand_off5 | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| hand_off5 | repaired_centre | 0.558 | 1.00 | 86.6 | 7.96 | 2.817 | 29.9 | 53.1 | 18.80 |
| hand_off5 | volume_weights | 0.548 | 1.00 | 85.3 | 7.87 | 2.786 | 29.8 | 53.2 | 18.81 |
| hand_off5 | volume_weights_eps025 | 0.548 | 1.00 | 85.3 | 7.87 | 2.786 | 29.8 | 53.2 | 18.81 |
| female_turn7_up | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_up | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_up | volume_weights | 0.083 | 0.82 | 27.6 | 0.265 | 0.016 | 1.07 | 59.6 | 3.68 |
| female_turn7_up | volume_weights_eps025 | 0.083 | 0.82 | 28.2 | 0.264 | 0.016 | 1.06 | 59.6 | 3.68 |
| female_turn7_tilt | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_tilt | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn7_tilt | volume_weights | 0.085 | 0.79 | 29.3 | 0.264 | 0.016 | 1.08 | 58.1 | 3.59 |
| female_turn7_tilt | volume_weights_eps025 | 0.085 | 0.79 | 29.4 | 0.264 | 0.016 | 1.08 | 58.1 | 3.59 |
| female_turn30_up | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_up | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_up | volume_weights | 0.084 | 0.74 | 28.1 | 0.264 | 0.016 | 1.11 | 55.7 | 3.45 |
| female_turn30_up | volume_weights_eps025 | 0.085 | 0.74 | 29.4 | 0.265 | 0.016 | 1.12 | 55.7 | 3.45 |
| female_turn30_tilt | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_tilt | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| female_turn30_tilt | volume_weights | 0.083 | 0.84 | 28.2 | 0.268 | 0.017 | 1.07 | 57.5 | 3.56 |
| female_turn30_tilt | volume_weights_eps025 | 0.083 | 0.84 | 29.3 | 0.268 | 0.017 | 1.06 | 57.5 | 3.56 |
| male_objscale | repaired_default | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.55e-14 | 0.106 | 0.01 |
| male_objscale | repaired_centre | 0.000 | 0.00 | 0.0 | 2.1e-05 | 0.000 | 1.55e-14 | 0.106 | 0.01 |
| male_objscale | volume_weights | 0.199 | 1.00 | 54.5 | 0.419 | 0.025 | 2.24 | 56.8 | 3.36 |
| male_objscale | volume_weights_eps025 | 0.199 | 1.00 | 54.5 | 0.419 | 0.025 | 2.24 | 56.8 | 3.36 |
| heavy_flipped | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_flipped | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| heavy_flipped | volume_weights | 0.130 | 0.95 | 33.7 | 1.37 | 0.076 | 1.66 | 140 | 7.75 |
| heavy_flipped | volume_weights_eps025 | 0.130 | 0.95 | 33.7 | 1.37 | 0.076 | 1.66 | 140 | 7.75 |
| dog_groups_other | repaired_default | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| dog_groups_other | repaired_centre | 0.000 | 0.00 | 0.0 | 0 | 0.000 | 0 | 0 | 0.00 |
| dog_groups_other | volume_weights | 0.097 | 0.68 | 35.9 | 0.292 | 0.029 | 1.39 | 29.5 | 2.90 |
| dog_groups_other | volume_weights_eps025 | 0.097 | 0.68 | 35.9 | 0.292 | 0.029 | 1.39 | 29.5 | 2.90 |
| female_groups_stale | repaired_default | 0.000 | 0.00 | 0.0 | 1.31e-17 | 0.000 | 0 | 2.22e-13 | 0.00 |
| female_groups_stale | repaired_centre | 0.000 | 0.00 | 0.0 | 1.31e-17 | 0.000 | 0 | 2.22e-13 | 0.00 |
| female_groups_stale | volume_weights | 0.085 | 0.75 | 28.9 | 0.265 | 0.016 | 1.11 | 56.4 | 3.49 |
| female_groups_stale | volume_weights_eps025 | 0.084 | 0.75 | 28.6 | 0.265 | 0.016 | 1.11 | 56.4 | 3.49 |
