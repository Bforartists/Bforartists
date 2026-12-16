#!/bin/bash
# builds blend/arm_noscript.blend (and the _zero copy)
cd $RIG_WORK/7179_arm_noscript/
W=$RIG_WORK/7179_arm_noscript
SRC=$RIG_TESTFILES/rigs/rigify__biped_light.blend
./run_bfa.sh bfa $SRC $W/code/build_rig.py --spec ../specs/arm_torso.json --switch driver --patch patches/hand_spaces.json --out $W/blend/arm_noscript.blend "$@" || exit 1
./run_bfa.sh bfa $SRC $W/code/build_rig.py --spec ../specs/arm_torso.json --switch zero --out $W/blend/arm_noscript_zero.blend "$@" || exit 1
# for T5 (hops before the parent switch): the same rig without the three-space patch
./run_bfa.sh bfa $SRC $W/code/build_rig.py --spec ../specs/arm_torso.json --switch driver --out $W/blend/arm_noscript_nospaces.blend "$@" || exit 1
# F5 experiment (optional): the twist constraints read the Euler angle in the order XZY. Not part of the delivered file.
./run_bfa.sh bfa $SRC $W/code/build_rig.py --spec ../specs/arm_torso.json --switch driver --patch patches/hand_spaces.json --patch patches/twist_XZY.json --out $W/blend/f5/twist_XZY.blend "$@" || exit 1
# the unchanged builder on the same spec, for the F9 before/after (sanity build)
./run_bfa.sh bfa $SRC $W/code/build_rig_unchanged.py --spec ../specs/arm_torso.json --switch driver --out $W/blend/sanity_unchanged.blend "$@" || exit 1
