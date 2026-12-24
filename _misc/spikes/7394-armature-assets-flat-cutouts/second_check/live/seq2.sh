#!/bin/bash
cd "$(dirname "$0")"; R=$RIG_WORK/7394_flat_cutouts
until grep -q seqdone seq.log; do sleep 3; done
export BFA_RIG_BASE=$R
bash lr.sh opengl ui face e_ui100 1.0,430; bash lr.sh opengl ui face e_ui125 1.25,430
bash lr.sh opengl ui face e_ui125s 1.25,250
bash lr.sh opengl quad quadruped q_quad
bash lr.sh vulkan spine face c_spine
bash lr.sh opengl spine backdrop k_backdrop
bash lr.sh opengl perf px_4096 p_4096; bash lr.sh vulkan perf px_4096 p_4096
export BFA_RIG_BASE=$R/second_check/code_patched
bash lr.sh opengl ui face P_e_ui100 1.0,430; bash lr.sh opengl ui face P_e_ui125 1.25,430; bash lr.sh opengl ui face P_e_ui125s 1.25,250
bash lr.sh vulkan spine face P_c_spine; bash lr.sh opengl shoulder pivot_in P_b_shoulder; bash lr.sh opengl spine backdrop P_k_backdrop; bash lr.sh opengl path lanky P_a_lanky; bash lr.sh opengl path h_doll P_a_doll
export BFA_RIG_BASE=$R
for b in opengl vulkan; do powershell.exe -NoProfile -ExecutionPolicy Bypass -File run_live.ps1 -Backend $b -Script live_h.py -Tag h_off | grep -E "watchdog|exit"; grep -E "CHECK|RESULT|Trace|Error" logs/win_h_off_$b.out.txt logs/win_h_off_$b.err.txt| cut -c1-300; done
echo seq2done
