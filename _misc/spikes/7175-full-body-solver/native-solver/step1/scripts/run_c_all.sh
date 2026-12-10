#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
cd "${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}"
for k in steps plain rigify; do PUPPET_NATIVE_TIE_EPS=1e-12 bash scripts/run_session.sh $k shadow shadowtie_$k default scales=1.0,0.6,1.4 rounds=2; done
echo ALLDONE
