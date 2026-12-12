#!/bin/bash
cd "$RIG_WORK/7288_adjust_mode"
for s in stand light apose sculpt two flow robot alien bones rigged; do for b in opengl vulkan; do
  powershell -NoProfile -ExecutionPolicy Bypass -File launch_user_window.ps1 -Backend $b -Subject $s -SelfCheck > "logs/selfcheck_${s}_${b}.txt" 2>&1
done; done
echo done > logs/selfcheck_done.txt
