# Bad methods against native_auto

Cases where the bad method is **worse / equal / better**. Only cases both ran and the reference solved. A case the bad method failed is counted apart.

## volume_weights

48 cases compared; **0 marked ❌** (no quality numbers); 48 left to compare by measure.

| measure | mark | worse | equal | better | median bad | median native_auto | better on |
|---|---|---|---|---|---|---|---|
| points without weight (%) | USE | 0 | 47 | 1 | 0 | 0 | biped_light_floating |
| dead joints | USE | 2 | 39 | 7 | 0 | 0 | biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off2 … |
| unrelated part weight (share) | USE | 3 | 20 | 25 | 0.002406 | 0.003065 | biped_heavy, body_female_stylized, hand_realistic, foot_realistic, wing_bird, body_male_neckcut … |
| neighbour finger or toe (share) | USE | 0 | 0 | 32 | 0.01059 | 0.01402 | biped_heavy, body_male_realistic, body_female_stylized, hand_realistic, foot_realistic, body_male_huge … |
| other leg (share) | USE | 6 | 22 | 6 | 0 | 0.000515 | quad_dog, wing_bird, biped_light_huge, biped_light_holes, body_male_far100, dog_groups_other |
| points to repaint (%) | CARE | 14 | 12 | 21 | 2.384 | 2.2 | biped_light, biped_heavy, foot_realistic, quad_dog, head_stylized, biped_light_floating … |
| all or nothing borders (%) | CARE | 17 | 25 | 6 | 0.2986 | 0 | quad_dog, wing_bird, head_stylized, biped_light_holes, biped_light_arm_on_torso, dog_groups_other |
| weakest joint | CARE | 23 | 13 | 8 | 0.7018 | 0.7333 | biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off2 … |
| wrong segment (share) | CARE | 21 | 12 | 10 | 0.001304 | 0.006563 | quad_dog, biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100 … |
| worst stretched edge, limb turns | CARE | 37 | 3 | 8 | 2.693 | 1.519 | biped_light, biped_light_huge, biped_light_loose, biped_light_floating, biped_light_holes, biped_light_legs_together … |
| volume change, mean (%) | CARE | 2 | 16 | 26 | 5.739 | 8.025 | biped_heavy, body_male_realistic, body_female_stylized, foot_realistic, quad_dog, wing_bird … |
| roughness, 99th percentile | CARE | 30 | 6 | 12 | 0.2871 | 0.2223 | biped_light, head_stylized, biped_light_huge, body_male_huge, biped_light_loose, biped_light_floating … |

## volume_weights_eps025

48 cases compared; **0 marked ❌** (no quality numbers); 48 left to compare by measure.

| measure | mark | worse | equal | better | median bad | median native_auto | better on |
|---|---|---|---|---|---|---|---|
| points without weight (%) | USE | 0 | 47 | 1 | 0 | 0 | biped_light_floating |
| dead joints | USE | 2 | 39 | 7 | 0 | 0 | biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off2 … |
| unrelated part weight (share) | USE | 2 | 21 | 25 | 0.002406 | 0.003065 | biped_heavy, body_female_stylized, hand_realistic, foot_realistic, wing_bird, body_male_neckcut … |
| neighbour finger or toe (share) | USE | 0 | 0 | 32 | 0.01058 | 0.01402 | biped_heavy, body_male_realistic, body_female_stylized, hand_realistic, foot_realistic, body_male_huge … |
| other leg (share) | USE | 6 | 22 | 6 | 0 | 0.000515 | quad_dog, wing_bird, biped_light_huge, biped_light_holes, body_male_far100, dog_groups_other |
| points to repaint (%) | CARE | 14 | 12 | 21 | 2.4 | 2.2 | biped_light, biped_heavy, foot_realistic, quad_dog, head_stylized, biped_light_floating … |
| all or nothing borders (%) | CARE | 17 | 25 | 6 | 0.2997 | 0 | quad_dog, wing_bird, head_stylized, biped_light_holes, biped_light_arm_on_torso, dog_groups_other |
| weakest joint | CARE | 23 | 13 | 8 | 0.7018 | 0.7333 | biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off2 … |
| wrong segment (share) | CARE | 21 | 12 | 10 | 0.001304 | 0.006563 | quad_dog, biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100 … |
| worst stretched edge, limb turns | CARE | 36 | 3 | 9 | 2.695 | 1.519 | biped_light, biped_light_huge, biped_light_loose, biped_light_floating, biped_light_holes, biped_light_legs_together … |
| volume change, mean (%) | CARE | 1 | 17 | 26 | 5.646 | 8.025 | biped_heavy, body_male_realistic, body_female_stylized, foot_realistic, quad_dog, wing_bird … |
| roughness, 99th percentile | CARE | 29 | 7 | 12 | 0.2871 | 0.2223 | biped_light, head_stylized, biped_light_huge, body_male_huge, biped_light_loose, biped_light_floating … |
