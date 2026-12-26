#!/bin/bash
# every live scenario on one backend, ONE window after the other
W="$RIG_WORK/7394b_flat_hardening"; b=$1
while read s f t; do echo "== $s $f"; bash $W/tests/live_run.sh $b $s $f $t < /dev/null; done <<L
front simple/flat_image.blend fi
front simple/flat_mesh.blend fm
side new/side_walk.blend sw
side hard/side_view.blend sv
parents hard/plane_empties.blend pa
refuse simple/flat_image.blend rb
refuse new/one_picture.blend rp
ask simple/flat_image_onepiece.blend ak
drag simple/flat_image.blend dr
multi simple/flat_image.blend mu
perf perf/px_512.blend p512
perf perf/px_1024.blend p1024
perf perf/px_2048.blend p2048
L
