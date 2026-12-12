#!/bin/bash
cd $PUPPET_WORK/window/v6_4/tests/p63
bash run_final63.sh
export DH=$PUPPET_WORK/window/v6_4/tests/p63/dh63.py PUPPET_TUNING=1 PUPPET_GRACEFUL=1; K=$PUPPET_WORK/window/v6_4/code
P=thighOut_free,thighOut_pin,kneeKick_pin,elbowUp_pin,headBack_pin,handFar_pin
for rg in plain rigify; do
  (PUPPET_GRACE_HOLD=0 PUPPET_GRACE_SHARE=0 bash dh63.sh zoneonly2 $K $rg pull pulls=$P > /dev/null 2>&1 &)
  (PUPPET_GRACE_HOLD=0 PUPPET_GRACE_SHARE=1 bash dh63.sh zshare2 $K $rg pull pulls=$P > /dev/null 2>&1 &)
  (PUPPET_GRACE_HOLD=3 PUPPET_GRACE_SHARE=1 bash dh63.sh zhold2 $K $rg pull pulls=$P > /dev/null 2>&1 &)
done
sleep 5; wait
echo done > ../logs/ALLDONE_EXP
