#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
R=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}/review; RUN="bash $R/scripts/rvs_run.sh"
until grep -q BATCH_D_DONE $R/work/logs/batch_d.log 2>/dev/null; do sleep 20; done
$RUN sess tentacle 0 C_s_tentacle_m0 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
$RUN sess tentacle shadow C_s_tentacle_sh 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
$RUN sess tentacle 1 C_s_tentacle_m1 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
PUPPET_SHIM=$R/patch/shim $RUN sess tentacle 1 C_s_tentacle_p1 62 patched rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
echo BATCH_E_DONE
