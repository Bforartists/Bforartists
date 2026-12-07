#!/bin/bash
P=D:/bfa_spikes_work/7171-measure/per_rig/mixamo
L="D:/LIBRARY/RIGS/Mixamo"
r() { tag=$1; f=$2; shift 2; ./bf.sh $tag $P/code/run_m.py $tag "$f" --extra-auto "$@" | grep -E "^exit|DONE|Error|Traceback"; }
r archer_f1 "$L/Archer_Rumba Dancing.fbx" --guess
r archer_f40 "$L/Archer_Rumba Dancing.fbx" --guess --frame=40
r archer_noanim "$L/Archer_Rumba Dancing.fbx" --guess --noanim
r ch29bd_f1 "$L/CH29_nonPBR_Breakdance Ready.fbx" --guess
r ch29bd_f30 "$L/CH29_nonPBR_Breakdance Ready.fbx" --guess --frame=30
r ch29_f1 "$L/Ch29_nonPBR.fbx" --guess
r run_f1 "$L/F_Running To Turn.fbx" --guess
r run_f35 "$L/F_Running To Turn.fbx" --guess --frame=35
r run_noanim "$L/F_Running To Turn.fbx" --guess --noanim
r lola_f1 "$L/Lola B Styperek.fbx" --guess
r rumba_f1 "$L/Rumba Dancing.fbx" --guess
r rumba_f30 "$L/Rumba Dancing.fbx" --guess --frame=30
r rumba_noanim "$L/Rumba Dancing.fbx" --guess --noanim
