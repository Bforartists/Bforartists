#!/bin/bash
# the builder's tests on a copy of the builder's final code (repro), and the before-study add-on (repro_base)
P=$RIG_WORK/flat_rigs_study/review
r() { n=$1; d=$2; s=$3; shift 3; bash $P/run_bfa.sh - $P/$d/$s "$@" > $P/logs/$n.log 2>&1; echo "$n exit $?"; }
r make repro tools/make_flat_characters.py
cp $P/repro/blend/*.blend $P/repro/blend/*.json $P/repro_base/blend/
r c_finder repro tests/c_finder.py
r c_alpha repro tests/c_alpha.py
r c_attach repro tests/c_attach.py
EXEP=plain r plain repro tests/plain_check.py
r d_hose repro tests/d_hose.py
r b_today repro_base tests/b_today.py flat_image flat_image_bent flat_image_onepiece flat_image_margin flat_mesh flat_mesh_bent flat_mesh_onepiece flat_gp flat_gp_bent flat_gp_onearm flat_gp_onepiece
