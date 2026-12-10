S=$PUPPET_WORK/kit/v5_3; cd $S/scripts
for k in plain rigify; do
 PUPPET_TUNING=1 bash rr.sh ab_${k}_A $k v53 $S/scripts/rv53r.py $S/out/abl tasks tag=A &
 PUPPET_TUNING=1 PUPPET_EXPAND=0 bash rr.sh ab_${k}_B $k v53 $S/scripts/rv53r.py $S/out/abl tasks tag=B &
 PUPPET_TUNING=1 PUPPET_LAM_MIN=0.01 bash rr.sh ab_${k}_C $k v53 $S/scripts/rv53r.py $S/out/abl tasks tag=C &
 PUPPET_TUNING=1 PUPPET_LAM_MIN=0.01 PUPPET_EXPAND=0 bash rr.sh ab_${k}_D $k v53 $S/scripts/rv53r.py $S/out/abl tasks tag=D &
done
wait
for k in plain rigify; do python agg.py $S/out/abl/r_${k}_v53_*.json; done
