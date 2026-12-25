#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# live sets, one window after the other. usage: liveset.sh <opengl|vulkan> <sets...>
cd "$(dirname "$0")" || exit 1
B=$1; shift
for s in "$@"; do
  case $s in
    t|r|j|n|e) a=(-Script live_$s.py -Blend 'blend\body3d.blend') ;;
    fl) a=(-Script live_fl.py -Blend 'blend\simple\flat_image.blend') ;;
    hdr) a=(-Script live_hdr.py -Blend 'blend\body3d.blend' -Extra 1.0) ;;
    rv*) a=(-Script $s.py -Blend 'blend\body3d.blend') ;;
  esac
  rm -f "logs/live_${s}_$B.log"
  powershell -NoProfile -ExecutionPolicy Bypass -File "$(pwd -W)/run_live.ps1" -Backend $B -Tag $s "${a[@]}"
  echo "== $s $B pass $(grep -c 'CHECK PASS' logs/live_${s}_$B.log) fail $(grep -c 'CHECK FAIL' logs/live_${s}_$B.log)"
  grep -a 'CHECK FAIL\|Traceback' "logs/live_${s}_$B.log" | cut -c1-300 | head -8
done
