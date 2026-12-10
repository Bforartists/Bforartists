#!/bin/bash
D=$PUPPET_WORK/window/v6_1/review/reg/scripts
for c in v61 patch; do for k in plain rigify; do bash $D/hl.sh $c $k; done; done
echo ALLDONE
