#!/bin/bash
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
rm -f $H/logs/*_done.txt
"$H/run_all_tag.sh" auto '{}'
"$H/run_all_tag.sh" limbs '{"shape":"LIMBS"}'
"$H/run_all_tag.sh" blob '{"shape":"BLOB"}'
echo all > $H/logs/three_done.txt
