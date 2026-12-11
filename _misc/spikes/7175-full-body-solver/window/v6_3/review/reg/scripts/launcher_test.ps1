# launcher_test.ps1 -Work <v6_3_window dir (or a patched dir with launch_user_window.ps1)> -Out <log file>
# every case runs in a CHILD powershell -NoProfile that prints the env before and after and runs the launcher with -DryRun ONLY.
param([string]$Work = "$env:PUPPET_WORK/window/v6_3", [string]$Out = "$env:PUPPET_WORK/window/v6_3\review\reg\logs\launcher_dryrun.txt")
$L = Join-Path $Work "launch_user_window.ps1"
$sc = Join-Path $Work "scenes"
function Snap($d) { (Get-ChildItem -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notlike "*\review\*" -and $_.FullName -notlike "*\tests\*" } | Measure-Object).Count }
$cases = @(
 @("-Launch", (Join-Path $sc "launch_tentacle_wall.json")),
 @("-Launch", (Join-Path $sc "launch_biped_steps.json")),
 @("-Rig", "plain"), @("-Rig", "rigify"))
$res = @(); $lines = @()
foreach ($g in @($false, $true)) { foreach ($c in $cases) {
  $extra = if ($g) { "-Graceful" } else { "" }
  $n0 = Snap $Work; $s0 = Test-Path (Join-Path $Work "session"); $t0 = Test-Path (Join-Path $Work "tmp"); $l0 = Test-Path (Join-Path $Work "logs")
  $child = @"
`$names = 'BLENDER_USER_RESOURCES','TEMP','TMP','PYTHONDONTWRITEBYTECODE','PUPPET_W5_SELFTEST','PUPPET_CHEST_HOLD_W','PUPPET_TUNING','PUPPET_GRACEFUL'
foreach (`$n in 'PUPPET_CHEST_HOLD_W','PUPPET_TUNING','PUPPET_GRACEFUL') { [Environment]::SetEnvironmentVariable(`$n, `$null, 'Process') }
`$env:PUPPET_W5_SELFTEST = 'sentinel'   # a sentinel: restored? removed?
function Dump { (`$names | ForEach-Object { `$_ + '=' + [Environment]::GetEnvironmentVariable(`$_, 'Process') }) -join ' | ' }
'ENV_BEFORE ' + (Dump)
`$o = & '$L' $($c[0]) '$($c[1])' $extra -DryRun
`$o | ForEach-Object { 'OUT ' + `$_ }
'ENV_AFTER  ' + (Dump)
"@
  $r = & powershell -NoProfile -NonInteractive -Command $child 2>&1 | ForEach-Object { "$_" }
  $n1 = Snap $Work; $s1 = Test-Path (Join-Path $Work "session"); $t1 = Test-Path (Join-Path $Work "tmp"); $l1 = Test-Path (Join-Path $Work "logs")
  $b = ($r | Where-Object { $_ -like "ENV_BEFORE*" }) -replace "^ENV_BEFORE ", ""; $a = ($r | Where-Object { $_ -like "ENV_AFTER*" }) -replace "^ENV_AFTER  ", ""
  $lines += "=== CASE $($c -join ' ') $extra"; $lines += $r
  $lines += "  files before/after: $n0 / $n1; session $s0->$s1, tmp $t0->$t1, logs $l0->$l1; env identical: $($a -eq $b)"
  # paths in the printed command
  $cmd = ($r | Where-Object { $_ -like "OUT DRY RUN*" }) -join ""
  $paths = [regex]::Matches($cmd, '[A-Za-z]:\\[^"]+?\.(?:exe|blend|py|json)') | ForEach-Object { $_.Value }
  foreach ($p in $paths) { $lines += "  path exists=$(Test-Path -LiteralPath $p)  $p" }
  if ($c[0] -eq "-Launch") { $j = Get-Content -LiteralPath $c[1] -Raw | ConvertFrom-Json; $bl = Join-Path (Split-Path $c[1]) $j.blend; $lines += "  launch blend exists=$(Test-Path $bl) $bl"; if ($j.map -ne 'auto') { $lines += "  launch map exists=$(Test-Path $j.map) $($j.map)" } }
  $res += [pscustomobject]@{case = "$($c -join ' ') $extra"; printed = [bool]$cmd; written = ($n0 -ne $n1 -or $s0 -ne $s1 -or $t0 -ne $t1 -or $l0 -ne $l1); envsame = ($a -eq $b)}
} }
$lines += ""; $lines += "SUMMARY"; $lines += ($res | Format-Table -AutoSize | Out-String)
$lines | Out-File -FilePath $Out -Encoding utf8
$res | Format-Table -AutoSize
