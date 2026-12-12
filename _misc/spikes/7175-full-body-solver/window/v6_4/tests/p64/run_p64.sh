#!/bin/bash
# V64: the whole p64 set. Raw output: tests/out/p64_*, tests/out/rv64_*; logs in tests/logs; a copy of both is in tests/p64/raw
cd $PUPPET_WORK/window/v6_4/tests; T=$PUPPET_WORK/window/v6_4/tests/p64; P=$PUPPET_WORK/window/v6_4/tests/p61
unset PUPPET_RMB PUPPET_CODE
P64_KIND=steps bash run60.sh p64_ctx_steps ../scenes/biped_steps.blend $T/t_ctx.py              # item 1: event path, menu draw, every entry x Auto key on/off, real undo, round trip
P64_KIND=tentacle bash run60.sh p64_ctx_tentacle ../scenes/tentacle_wall.blend $T/t_ctx.py
bash run60.sh p64_panel ../scenes/biped_steps.blend $T/t_panel_km.py                             # panel row, registered classes, real tool keymap
# setting = Pie (env PUPPET_RMB=pie) reproduces v6.3: the v6.1 pie script and the v6.3 pie entry script; the v6.3 code (PUPPET_CODE) is the baseline in the same harness
for k in plain rigify tentacle; do R=rigs/plain_A.blend; [ $k = rigify ] && R=rigs/rigify__biped_light.blend; [ $k = tentacle ] && R=../scenes/tentacle_wall.blend
  PUPPET_RMB=pie P61_KIND=$k bash run60.sh p64_pie_$k $R $P/t2_pie.py
  PUPPET_CODE=$PUPPET_WORK/window/v6_3/code P61_KIND=$k bash run60.sh p64_base63_pie_$k $R $P/t2_pie.py
done
PUPPET_RMB=pie bash run60.sh p64_pie63 ../scenes/biped_steps.blend p63/pie63.py
PUPPET_CODE=$PUPPET_WORK/window/v6_3/code bash run60.sh p64_base63_pie63 ../scenes/biped_steps.blend p63/pie63.py
cd ..; bash run_hl.sh plain rv64_final_plain & bash run_hl.sh rigify rv64_final_rigify & wait      # compare with tests/out/rv63p_final_*
bash tests/p64/run_native.sh rv64_native_plain 1                                                   # item 2: tests_headless.py with the C++ solver (shim boot script)
