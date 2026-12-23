#!/bin/bash
# #7179 closing round: stages code and tests into a work folder and runs them headless (Git Bash).
# It must never open a window, enable scripts stored in a file, or write into the rig files.
#
#   RIG_TESTFILES  folder holding rigs/<engine>__<subject>.blend (required)
#   BFORARTISTS    the Bforartists executable (required)
#   BLENDER        a plain Blender executable for the comparisons (required)
#   RIG_WORK       scratch folder, default <this folder>/tmp/work
# usage: run_all.sh [stage kit keys review guess guessreview combo decisions]   (no argument: all, in that order)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${RIG_TESTFILES:?set RIG_TESTFILES}" "${BFORARTISTS:?set BFORARTISTS}" "${BLENDER:?set BLENDER}"
win() { command -v cygpath >/dev/null 2>&1 && cygpath -m "$1" || echo "$1"; }
WORK="$(mkdir -p "${RIG_WORK:-$HERE/tmp/work}" && cd "${RIG_WORK:-$HERE/tmp/work}" && pwd)"
W="$(win "$WORK")"
RIGS="$(win "$RIG_TESTFILES")/rigs"
mkdir -p "$WORK/temp" "$WORK/userres_bfa" "$WORK/userres_bl" "$WORK/logs"
export TEMP="$W/temp" TMP="$W/temp" PYTHONDONTWRITEBYTECODE=1
export MSYS2_ARG_CONV_EXCL=""

stage() {
  mkdir -p "$WORK"/keys/{code,blend,tests,results,tmp,specs} "$WORK"/keys_review/{scripts,results} \
           "$WORK"/keys_review/bench/{code,tests,blend,results,tmp} "$WORK"/guess/{results,logs,tmp/orig_ops} "$WORK"/guess_review/{tests,results} "$WORK"/combo
  cp -r "$HERE"/tests/kit_build/{build_rig.py,recipes,patches} "$WORK/keys/code/"
  cp "$HERE/tests/kit_build/specs/arm_torso.json" "$WORK/keys/specs/"
  cp "$HERE/code/bfa_rig_ops.py" "$WORK/keys/code/"
  cp "$HERE/code/bfa_rig_ops.py" "$WORK/keys_review/bench/code/"
  cp "$HERE"/tests/keys/*.py "$WORK/keys/tests/"
  cp "$HERE"/tests/keys/*.py "$WORK/keys_review/bench/tests/"
  cp "$HERE"/tests/keys_review/*.py "$WORK/keys_review/scripts/"
  cp "$HERE"/code/*.py "$HERE"/tests/guess/*.py "$WORK/guess/"
  cp "$HERE/tests/guess_review/ops_before.py" "$WORK/guess/tmp/orig_ops/bfa_rig_ops_orig.py"
  cp "$HERE"/tests/guess_review/*.py "$WORK/guess_review/tests/"
  cp "$HERE"/tests/combo/*.py "$WORK/combo/"
}
# bfa|bl <blend or -> <script> [args]
run() {
  local exe="$BFORARTISTS" res="$W/userres_bfa" file="$2" script="$3"
  [ "$1" = bl ] && { exe="$BLENDER"; res="$W/userres_bl"; }
  shift 3
  [ "$file" = "-" ] && file=""
  BLENDER_USER_RESOURCES="$res" "$exe" -b -Y --factory-startup ${file:+"$file"} --python-exit-code 1 --python "$script" -- "$@" 2>&1
}
log() { echo "== $*"; }

kit() {
  log "sanity: two-bone IK moves"; run bfa - "$W/guess/sanity_ik.py" | grep -E "SANITY|Error"
  log "build the kit arm"
  run bfa "$RIGS/rigify__biped_light.blend" "$W/keys/code/build_rig.py" --spec ../specs/arm_torso.json --switch driver \
      --patch patches/hand_spaces.json --out "$W/keys/blend/arm_noscript.blend" > "$WORK/logs/build.log"; echo "build exit $?"
  cp "$WORK/keys/blend/arm_noscript.blend" "$WORK/keys_review/bench/blend/"
}
keys() {
  for t in t0_probe t0_pin t1_ikfk t2_parent t3_cases t5_extra; do
    run bfa - "$W/keys/tests/$t.py" > "$WORK/logs/keys_$t.log"; echo "$t exit $?"
  done
  for n in ikfk_anim parent_anim; do for p in bfa bl; do
    q=$p; [ $p = bl ] && q=blender
    run $p "$W/keys/blend/$n.blend" "$W/keys/tests/t4_dump.py" "$W/keys/tmp/${n}_$q.json" | grep DUMPED
  done; done
  (cd "$WORK/keys" && python -I tests/t4_compare.py)
}
review() {
  for t in r1_curves r2_scene r3_more; do
    run bfa - "$W/keys_review/scripts/$t.py" patched > "$WORK/logs/rev_$t.log"; echo "$t exit $?"
  done
}
one_guess() {
  local n=$1
  run bfa "$RIGS/$n.blend" "$W/guess/run_guess.py" "$W/guess/results/guess_$n.json" > "$WORK/logs/guess_$n.log"; local a=$?
  run bfa "$RIGS/$n.blend" "$W/guess/test_snap.py" "$W/guess/results/guess_$n.json" "$W/guess/results/snap_$n.json" > "$WORK/logs/snap_$n.log"; echo "$n guess $a snap $?"
}
guess() {
  local L="" e s n
  for e in rigify arp cloudrig rigcreator mixamo; do for s in biped_light biped_heavy body_male_realistic leg_pair leg_digitigrade quad_dog hand_realistic; do
    [ -f "$RIGS/${e}__$s.blend" ] && L="$L ${e}__$s"; done; done
  echo $L | tr ' ' '\n' | xargs -P 3 -I{} bash -c 'one_guess {}'
  for n in $L; do case $n in rigify*) run bfa "$RIGS/$n.blend" "$W/guess/test_snap.py" "$W/guess/results/guess_$n.json" "$W/guess/results/nostretch_$n.json" nostretch > "$WORK/logs/nostretch_$n.log"; echo "nostretch $n $?";; esac; done
  for e in rigify arp cloudrig mixamo; do n=${e}__biped_light
    run bfa "$RIGS/$n.blend" "$W/guess/test_scramble.py" "$W/guess/results/guess_$n.json" "$W/guess/results/scramble_$n.json" | grep -E "SCRAMBLE|Error" | sed "s/^/$n /"; done
  for n in mixamo__biped_light rigcreator__leg_pair rigcreator__biped_light arp__quad_dog rigify__biped_light rigify__quad_dog; do
    run bfa "$RIGS/$n.blend" "$W/guess/test_panel.py" "$W/guess/results/panel_$n.txt" | grep -E "PANEL|Error" | sed "s/^/$n /"; done
  run bfa "$W/keys/blend/arm_noscript.blend" "$W/guess/test_kit_regress.py" "$W/guess/results/kit_regress.json" | grep -E "^KIT|Error"
  python -I "$W/guess/truth.py" > "$WORK/logs/truth.log" && python -I "$W/guess/agg.py" > "$WORK/logs/agg.log" && head -6 "$WORK/logs/agg.log"
}
one_t1() { run bfa "$RIGS/$1.blend" "$W/guess_review/tests/t1_snap.py" "p1_$1.json" > "$WORK/logs/t1_$1.log"; echo "t1 $1 $?"; }
guessreview() {
  export RV_CODE="$W/guess"
  local L="arp__biped_light cloudrig__biped_light rigify__biped_light" s e n
  for s in body_female_stylized biped_tail quad_horse quad_dog wing_bird wing_dragon leg_single foot_realistic leg_digitigrade; do
    for e in rigify arp cloudrig mixamo; do [ -f "$RIGS/${e}__$s.blend" ] && L="$L ${e}__$s"; done; done
  echo $L | tr ' ' '\n' | xargs -P 3 -I{} bash -c 'one_t1 {}'
  run bfa - "$W/guess_review/tests/t2_hand.py" t2_patched.json > "$WORK/logs/t2.log"; echo "t2 $?"
  for e in rigify arp cloudrig mixamo; do n=${e}__biped_light
    run bfa "$RIGS/$n.blend" "$W/guess_review/tests/t3_safe.py" t3p_$e.json > "$WORK/logs/t3_$e.log"; echo "t3 $e $?"
    run bfa "$RIGS/$n.blend" "$W/guess_review/tests/t7_mutants.py" > "$WORK/logs/t7_$e.log"; grep "T7 TOTAL" "$WORK/logs/t7_$e.log"
    run bfa "$RIGS/$n.blend" "$W/guess_review/tests/t9_left.py" > "$WORK/logs/t9_$e.log"; echo "t9 $e $?"
  done
  run bfa - "$W/guess_review/tests/t5_kit.py" "$W/keys/blend/arm_noscript.blend" > "$WORK/logs/t5.log"; echo "t5 $?"
  # 7179-merge: the reviewer's kit test calls the snap functions; this repeats it with what the buttons pass
  sed 's/want = go(v); ops.do_snap_ik_to_fk(bpy.context, d, part); a =/want = go(v); ops.do_snap_ik_to_fk(bpy.context, d, part, **({"visible": True} if tag == "after" else {})); a =/' \
      "$WORK/guess_review/tests/t5_kit.py" > "$WORK/guess_review/tests/t5_button.py"
  run bfa - "$W/guess_review/tests/t5_button.py" "$W/keys/blend/arm_noscript.blend" | grep "T5 after pressed with switch at 0.5"
  run bfa "$RIGS/rigify__biped_light.blend" "$W/guess_review/tests/t6_panel.py" > "$WORK/logs/t6.log"; echo "t6 $?"
}
one_combo() {
  local n=$1 f; mkdir -p "$WORK/combo/$n"
  run bfa "$RIGS/$n.blend" "$W/combo/t_combo.py" "$W/guess" "$W/combo/$n.json" "$W/combo/$n" > "$WORK/logs/combo_$n.log"; echo "combo $n $?"
  for f in "$WORK/combo/$n"/*.blend; do
    [ -f "$f" ] || continue
    local b="$(basename "$f" .blend)"
    for p in bfa bl; do run $p "$(win "$f")" "$W/combo/t_plain.py" "$W/combo/${n}__${b}_$p.json" | grep PLAIN | sed "s/^/$n $b $p /"; done
    rm -f "$f" "$f.session.json"
  done
}
combo() {
  echo rigify__biped_light arp__biped_light cloudrig__biped_light mixamo__biped_light rigify__biped_heavy arp__biped_heavy cloudrig__biped_heavy mixamo__biped_heavy \
    | tr ' ' '\n' | xargs -P 3 -I{} bash -c 'one_combo {}'
}
decisions() {
  local n
  run bfa "$W/keys/blend/arm_noscript.blend" "$W/combo/t_decisions.py" "$W/guess" "$W/combo/dec_kit.json" > "$WORK/logs/dec_kit.log"; echo "dec kit $?"
  for n in rigify__biped_light arp__biped_light cloudrig__biped_light mixamo__biped_light; do
    run bfa "$RIGS/$n.blend" "$W/combo/t_decisions.py" "$W/guess" "$W/combo/dec_$n.json" > "$WORK/logs/dec_$n.log"; echo "dec $n $?"; done
}

export -f run win one_guess one_t1 one_combo
export WORK W RIGS BFORARTISTS BLENDER
stage
for s in "${@:-kit keys review guess guessreview combo decisions}"; do for t in $s; do log "$t"; $t; done; done
