#!/bin/bash
cd "$RIG_WORK/7382_asset_entry"
for s in ${SUBJECTS:-start wzarm wzleg wzhindleg wztail wzwing wzneck wzinsect robot bones}; do for b in opengl vulkan; do
  powershell -NoProfile -ExecutionPolicy Bypass -File launch_user_window.ps1 -Backend $b -Subject $s -SelfCheck > "logs/selfcheck_${s}_${b}.txt" 2>&1
done; done
echo done > logs/selfcheck_done.txt
