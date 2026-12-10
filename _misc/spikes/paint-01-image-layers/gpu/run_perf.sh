#!/bin/bash
cd /d/bfa_wt/paint-spike
EXE=./bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe
S=src/_misc/spikes/paint-01-image-layers/gpu/t11_redraw_perf.py
T11_OUT=t11_4k.txt T11_CONFIGS="4096:0:5,4096:0:10,4096:0:30,4096:1:5,4096:1:10,4096:1:30" timeout 1500 $EXE --factory-startup --enable-event-simulate --python $S > tmp/gpu/perf4k.log 2>&1
T11_OUT=t11_8k.txt T11_CONFIGS="8192:0:5,8192:0:10,8192:0:30,8192:1:5,8192:1:10" timeout 2400 $EXE --factory-startup --enable-event-simulate --python $S > tmp/gpu/perf8k.log 2>&1
echo done > tmp/gpu/perf_done.txt
