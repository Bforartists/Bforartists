#!/bin/bash
# The whole headless set on the final code: the earlier rounds' tests (run_all.sh, run_regress_new.sh), this round's (the t tests, w0, s2, s3 on/off twice, registration, e0, f1, f2).
# parts.blend is put back afterwards: run_all.sh rebuilds it with a normal save.
W="$RIG_WORK/7382_asset_entry"; cd "$W"; T="$W/tests"
mkdir -p tmp
cp bfa_rigging/parts.blend tmp/parts_keep.blend
bash run_all.sh > logs/round_run_all.txt 2>&1
bash run_regress_new.sh > logs/round_regress_new.txt 2>&1
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name"; }
{
for t in t1_contract_refit t2_measure t3_parts t4_partedit t6_dropped_copy t7_costs t9_default_shape t8_fixround; do run $t - "$T/$t.py"; done
run w0 - "$T/w0_headless.py"
run s2 - "$T/s2_register.py"; run s3 - "$T/s3_addon.py"; run s3swap - "$T/s3_addon.py" swap
run treg - "$W/bfa_rigging/tests/test_register.py"
run e0_light - "$T/e0_editmode.py" light; run e0_female - "$T/e0_editmode.py" female
run f1_limb - "$T/f1_limb.py"; run f2_squeeze - "$T/f2_squeeze.py"
} > logs/round_new.txt 2>&1
cp tmp/parts_keep.blend bfa_rigging/parts.blend
rm -f bfa_rigging/parts.blend1
echo "round headless done"
