#!/bin/bash
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
rt v3 best_touch arp__best_asbone touch &
rt v3 best_pinned arp__best_asbone pinned &
# live_lengths A/B (v4.1 only) on the best map: touch and pinned
export PUPPET_LIVE_LENGTHS=1
rt v41 bestLL_touch arp__best_read touch &
rt v41 bestLL_pinned arp__best_read pinned &
wait; echo batch4 done
