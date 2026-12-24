# Bad methods against native_auto

Cases where the bad method is **worse / equal / better**. Only cases both ran and the reference solved. A case the bad method failed is counted apart.

## ring_heat

47 cases compared; **0 marked ❌** (no quality numbers); 47 left to compare by measure.

| measure | mark | worse | equal | better | median bad | median native_auto | better on |
|---|---|---|---|---|---|---|---|
| points without weight (%) | USE | 0 | 46 | 1 | 0 | 0 | biped_light_floating |
| dead joints | USE | 1 | 39 | 7 | 0 | 0 | biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off2 … |
| unrelated part weight (share) | USE | 27 | 14 | 6 | 0.003906 | 0.003065 | wing_bird, body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off5 |
| neighbour finger or toe (share) | USE | 26 | 0 | 5 | 0.01873 | 0.01402 | body_male_far8, body_male_far100, hand_far8, hand_far100, hand_off5 |
| other leg (share) | USE | 6 | 23 | 4 | 0 | 0.000515 | quad_dog, wing_bird, body_male_far100, dog_groups_other |
| points to repaint (%) | CARE | 25 | 5 | 16 | 2.983 | 2.2 | biped_light, quad_dog, head_stylized, biped_light_huge, biped_light_floating, biped_light_holes … |
| all or nothing borders (%) | CARE | 0 | 41 | 6 | 0 | 0 | quad_dog, wing_bird, head_stylized, biped_light_holes, biped_light_arm_on_torso, dog_groups_other |
| weakest joint | CARE | 14 | 20 | 9 | 0.75 | 0.7333 | body_male_neckcut, biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100 … |
| wrong segment (share) | CARE | 24 | 8 | 10 | 0.006275 | 0.006563 | quad_dog, biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100 … |
| worst stretched edge, limb turns | CARE | 27 | 7 | 13 | 1.625 | 1.519 | biped_light, quad_dog, biped_light_huge, biped_light_loose, biped_light_floating, biped_light_holes … |
| volume change, mean (%) | CARE | 30 | 4 | 9 | 9.067 | 8.026 | wing_bird, biped_light_far8, body_male_far8, body_male_far100, hand_far8, hand_far100 … |
| roughness, 99th percentile | CARE | 11 | 13 | 23 | 0.2301 | 0.2243 | biped_light, biped_heavy, body_male_realistic, quad_dog, biped_light_huge, body_male_huge … |

## ring_off

9 cases compared; **0 marked ❌** (no quality numbers); 9 left to compare by measure.

| measure | mark | worse | equal | better | median bad | median native_auto | better on |
|---|---|---|---|---|---|---|---|
| points without weight (%) | USE | 0 | 9 | 0 | 0 | 0 |  |
| dead joints | USE | 1 | 8 | 0 | 0 | 0 |  |
| unrelated part weight (share) | USE | 7 | 2 | 0 | 0.008651 | 0.004935 |  |
| neighbour finger or toe (share) | USE | 7 | 0 | 0 | 0.04394 | 0.0124 |  |
| other leg (share) | USE | 3 | 2 | 0 | 0.00408 | 0.002644 |  |
| points to repaint (%) | CARE | 7 | 1 | 1 | 3.988 | 1.836 | biped_light |
| all or nothing borders (%) | CARE | 0 | 9 | 0 | 0 | 0 |  |
| weakest joint | CARE | 4 | 4 | 1 | 0.7368 | 0.807 | foot_realistic |
| wrong segment (share) | CARE | 7 | 2 | 0 | 0.004285 | 0.0006497 |  |
| worst stretched edge, limb turns | CARE | 6 | 1 | 2 | 1.772 | 1.519 | biped_light, hand_turned |
| volume change, mean (%) | CARE | 8 | 1 | 0 | 10.69 | 6.227 |  |
| roughness, 99th percentile | CARE | 4 | 1 | 4 | 0.2444 | 0.2243 | biped_light, body_male_realistic, biped_light_legs_together, heavy_arm_touch |

## ring_patched

9 cases compared; **0 marked ❌** (no quality numbers); 9 left to compare by measure.

| measure | mark | worse | equal | better | median bad | median native_auto | better on |
|---|---|---|---|---|---|---|---|
| points without weight (%) | USE | 0 | 9 | 0 | 0 | 0 |  |
| dead joints | USE | 1 | 8 | 0 | 0 | 0 |  |
| unrelated part weight (share) | USE | 6 | 2 | 1 | 0.008454 | 0.006227 | wing_bird |
| neighbour finger or toe (share) | USE | 6 | 0 | 0 | 0.04764 | 0.01321 |  |
| other leg (share) | USE | 1 | 2 | 2 | 0.0005653 | 0.000515 | quad_dog, wing_bird |
| points to repaint (%) | CARE | 6 | 0 | 2 | 3.221 | 2.027 | biped_light, quad_dog |
| all or nothing borders (%) | CARE | 0 | 7 | 2 | 0 | 0 | quad_dog, wing_bird |
| weakest joint | CARE | 4 | 5 | 0 | 0.7193 | 0.807 |  |
| wrong segment (share) | CARE | 6 | 1 | 1 | 0.005814 | 0.0009047 | quad_dog |
| worst stretched edge, limb turns | CARE | 5 | 2 | 2 | 1.572 | 1.519 | biped_light, quad_dog |
| volume change, mean (%) | CARE | 5 | 3 | 1 | 9.067 | 8.026 | wing_bird |
| roughness, 99th percentile | CARE | 3 | 2 | 4 | 0.2359 | 0.2243 | biped_light, body_male_realistic, quad_dog, wing_bird |
