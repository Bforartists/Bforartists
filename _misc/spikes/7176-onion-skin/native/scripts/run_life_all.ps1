$env:PYTHONDONTWRITEBYTECODE = 1
foreach ($k in 'sky','bodymech') { python D:\bfa_spikes_work\7176-native\scripts\run_life.py $k *> D:\bfa_spikes_work\7176-native\results\life_run_$k.txt }
'done' | Out-File D:\bfa_spikes_work\7176-native\results\life.done
