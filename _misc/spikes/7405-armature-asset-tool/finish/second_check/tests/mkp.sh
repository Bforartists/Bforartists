#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# p = the work copy with the patched add-on (everything else as in w)
cd "$(dirname "$0")/.." || exit 1
rm -rf p/bfa_rigging; mkdir -p p/results; cp -r code_patched/bfa_rigging p/
for d in tests blend intree_research intree_join_base sweeptests; do rm -rf "p/$d"; cp -r w/$d p/; done
cp w/*.sh w/*.ps1 p/; cp w/results/same_base.json p/results/
