#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# lives.sh <w|p> <backend> <sets...>: one window after the other
cd "$(dirname "$0")/../$1" || exit 1
B=$2; for s in "${@:3}"; do bash liveset.sh $B $s 2>&1 | grep "^==\|FAIL\|Traceback\|REFUSED\|watchdog"; done
