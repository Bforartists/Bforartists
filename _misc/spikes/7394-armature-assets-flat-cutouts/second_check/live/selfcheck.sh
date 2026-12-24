#!/bin/bash
R=$RIG_WORK/7394_flat_cutouts/review
until grep -q seq2done $R/live/seq2.log; do sleep 3; done
for s in front mesh clothes side quadruped onemesh onepiece picture parents wash tilted body3d; do for b in opengl vulkan; do echo "== $s $b"
timeout 100 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w $R/sc/launch_user_window.ps1)" -Backend $b -Subject $s -SelfCheck < /dev/null 2>&1 | grep -E "watchdog|finished|rror"; done; done
echo scdone
