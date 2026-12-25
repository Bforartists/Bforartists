#!/bin/bash
# the try-out start lines, each as a self-check (one window after the other, each quits by itself)
cd "$(dirname "$0")/../.."; W="$(pwd -W)"
for s in real1 real2 real3 real4 front quadruped body3d onepiece; do for b in opengl vulkan; do
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/launch_user_window.ps1" -Backend $b -Subject $s -SelfCheck < /dev/null > fix/logs/self_${s}_$b.log 2>&1
  f=$(ls -t logs/user_${s}_${b}_*.out.txt | head -1)
  echo "$s $b ready=$(grep -c 'KIT READY' $f) traceback=$(cat $f ${f%.out.txt}.err.txt | grep -c Traceback) watchdog=$(grep -c watchdog fix/logs/self_${s}_$b.log)"
done; done
echo SELF DONE
