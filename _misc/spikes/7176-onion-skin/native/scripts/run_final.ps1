# Full rerun: benchmarks, interleaved comparison, bone lines, lifetime cases. Writes to ..\results
$exe = 'D:\bfa_spikes_work\7176-native\bfa_build_windows_Lite_x64_vc17_Release\bin\bforartists.exe'
$root = 'D:\bfa_spikes_work\7176-native'
$env:PYTHONDONTWRITEBYTECODE = 1
foreach ($k in 'S','M','L','sky','cartoon','bodymech','rain') {
  foreach ($s in 'n1_bench.py','n3_compare.py') { powershell -NoProfile -File "$root\scripts\run_bench.ps1" -Exe $exe -Key $k -Script $s *> $null }
}
foreach ($k in 'S','sky','bodymech','rain') { powershell -NoProfile -File "$root\scripts\run_bench.ps1" -Exe $exe -Key $k -Script n4_bones.py *> $null }
foreach ($k in 'sky','bodymech') { python "$root\scripts\run_life.py" $k *> "$root\results\life_run_$k.txt" }
'done' | Out-File "$root\results\final.done"
