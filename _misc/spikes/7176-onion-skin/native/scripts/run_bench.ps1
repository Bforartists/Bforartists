# Usage: run_bench.ps1 <exe> <key>   (headless, fresh user resources folder)
param($Exe, $Key, $Script='n1_bench.py')
$root = 'D:\bfa_spikes_work\7176-native'
$res = Join-Path $root ("userres_" + $Key + "_" + [guid]::NewGuid().ToString('N').Substring(0,6))
New-Item -ItemType Directory -Force $res | Out-Null
$env:BLENDER_USER_RESOURCES = $res
& $Exe -b --factory-startup --python (Join-Path $root "scripts\$Script") -- $Key 2>&1 | Tee-Object -FilePath (Join-Path $root "results\log_${Script}_$Key.txt")
