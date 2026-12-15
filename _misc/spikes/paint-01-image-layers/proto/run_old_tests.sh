#!/bin/bash
# Re-run the existing spike tests (cpp/, gpu/, undo/) against the current build.
# usage: run_old_tests.sh <outdir> [extra env assignments are taken from the caller's environment]
OUTDIR=${1:-/d/bfa_wt/paint-spike/tmp/proto/old_run}
mkdir -p "$OUTDIR" /d/bfa_wt/paint-spike/tmp/gpu
EXE=/d/bfa_wt/paint-spike/bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe
T=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers
WOUT=$(cygpath -w "$OUTDIR")
run() { name=$1; shift; echo "== $name"; timeout ${TMO:-600} "$@" > "$OUTDIR/$name.log" 2>&1; echo "exit=$?" >> "$OUTDIR/$name.log"; }
run cpp_correctness   $EXE -b --factory-startup --python $T/cpp/test_correctness.py
run cpp_blend_reference $EXE -b --factory-startup --python $T/cpp/test_blend_reference.py
STROKE_OUT="$WOUT\\stroke_results.txt" run cpp_stroke $EXE --factory-startup --python $T/cpp/test_stroke.py
run gpu_t04_defects   $EXE -b --factory-startup --python $T/gpu/t04_defects.py
for t in t02_correctness t03_transform t12_midstroke; do
  run gpu_$t $EXE --factory-startup --enable-event-simulate --python $T/gpu/$t.py
done
for fl in 0 1; do
  OUTDIR="$WOUT" FLOAT=$fl MODE=walk TAG=walk_$fl run undo_walk_float$fl $EXE --factory-startup --enable-event-simulate --python $T/undo/test_layer_ops_undo.py
done
cp /d/bfa_wt/paint-spike/tmp/gpu/t0*_out.txt /d/bfa_wt/paint-spike/tmp/gpu/t12_out.txt "$OUTDIR/" 2>/dev/null
echo finished > "$OUTDIR/DONE"
