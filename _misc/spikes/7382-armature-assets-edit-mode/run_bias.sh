#!/bin/bash
# The world-bias table: tests b1..b7, logs to logs/bias_<label>_*.log, result files copied to results/bias_<label>/. usage: run_bias.sh <label>
W="$RIG_WORK/7382_asset_entry"; L="$1"; mkdir -p "$W/results/bias_$L"
for t in b1_robot_clicks b2_probe b3_plot b4_roots b5_probe b6_sculpt b7_rigs; do
  a=""; [ $t = b1_robot_clicks ] && a="after"
  bash "$W/run_bfa.sh" - "$W/tests/$t.py" $a > "$W/logs/bias_${L}_$t.log" 2>&1 || echo "FAILED $t"
done
bash "$W/run_bfa.sh" - "$W/tests/rv_relaxed.py" > "$W/logs/bias_${L}_relaxed.log" 2>&1 || echo "FAILED relaxed"
cp "$W"/results/b*.json "$W/results/bias_$L/" 2>/dev/null
echo "bias $L done"
