# RV65 (finding 8): the launcher, without ever starting Bforartists.
# Part 1: -DryRun of the DELIVERED launcher for -Native 0 / 1 / shadow x (plain, rigify, both scene launch files); each case in a child powershell that prints the
#         environment before and after; files under v6_5_window counted before/after (review\ and tests\ excluded).
# Part 2: -Native 0 command line vs the v6.3 launcher's (same case, folder name and time stamp normalised).
# Part 3: the REAL (non-dry) path of a COPY of the launcher in review\launch_copy (so every write lands under review\), with PUPPET_BFA_EXE = whoami.exe, a harmless
#         program that rejects the arguments and exits: proves the environment is restored after Start-Process and shows what env the child would get. No Bforartists starts.
param([string]$Out = "$env:PUPPET_WORK/window/v6_5\review\out\launcher_test.txt")
$W = "$env:PUPPET_WORK/window/v6_5"; $W3 = "$env:PUPPET_WORK/window/v6_4"
$L = Join-Path $W "launch_user_window.ps1"; $sc = Join-Path $W "scenes"
function Snap($d) { (Get-ChildItem -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notlike "*\review\*" -and $_.FullName -notlike "*\tests\*" } | Measure-Object).Count }
$names = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","PUPPET_W5_SELFTEST","PUPPET_CHEST_HOLD_W","PUPPET_TUNING","PUPPET_GRACEFUL","PUPPET_NATIVE","PUPPET_NATIVE_DIR","PUPPET_NATIVE_LOG","PUPPET_NATIVE_CODE","PUPPET_SHIM","PUPPET_NATIVE_BUDGET","PUPPET_RMB","PUPPET_BFA_EXE"
$cases = @(@("-Rig","plain"), @("-Rig","rigify"), @("-Launch",(Join-Path $sc "launch_biped_steps.json")), @("-Launch",(Join-Path $sc "launch_tentacle_wall.json")))
$lines = @(); $res = @()
function Child($launcher, $c, $extra, $setexe) {
  $exeLine = if ($setexe) { "`$env:PUPPET_BFA_EXE = '$setexe'" } else { "" }
  $child = @"
`$names = '$($names -join "','")'
`$env:PUPPET_RMB = 'sentinel_rmb'; `$env:PUPPET_NATIVE = 'sentinel_native'; `$env:TEMP = '<sentinel temp folder>'
$exeLine
function Dump { (`$names | ForEach-Object { `$_ + '=' + [Environment]::GetEnvironmentVariable(`$_, 'Process') }) -join ' | ' }
'ENV_BEFORE ' + (Dump)
`$o = & '$launcher' $($c[0]) '$($c[1])' $extra
`$o | ForEach-Object { 'OUT ' + `$_ }
'ENV_AFTER  ' + (Dump)
"@
  return (& powershell -NoProfile -NonInteractive -Command $child 2>&1 | ForEach-Object { "$_" })
}
foreach ($nat in "0","1","shadow") { foreach ($c in $cases) {
  $n0 = Snap $W; $r = Child $L $c "-Native $nat -DryRun" $null; $n1 = Snap $W
  $b = ($r | Where-Object { $_ -like "ENV_BEFORE*" }) -replace "^ENV_BEFORE ", ""; $a = ($r | Where-Object { $_ -like "ENV_AFTER*" }) -replace "^ENV_AFTER  ", ""
  $cmd = ($r | Where-Object { $_ -like "OUT DRY RUN*" }) -join ""
  $boot = $cmd -match "native_boot\.py"; $bootFirst = $cmd.IndexOf("native_boot.py") -ge 0 -and $cmd.IndexOf("native_boot.py") -lt $cmd.IndexOf("launch_user.py")
  $lines += "=== DRYRUN -Native $nat $($c -join ' ')"; $lines += $r; $lines += "  files before/after $n0/$n1, env identical $($a -eq $b), boot script $boot, boot before window script $bootFirst"
  $res += [pscustomobject]@{native = $nat; case = ($c[1] | Split-Path -Leaf); printed = [bool]$cmd; written = ($n0 -ne $n1); envsame = ($a -eq $b); boot = $boot; boot_first = $bootFirst}
} }
# Part 2: -Native 0 vs v6.4 (normalise folder and time stamp)
$lines += ""; $lines += "=== PART 2: -Native 0 command vs v6.4 launcher"
foreach ($c in $cases) {
  $c3 = @($c[0], ($c[1] -replace "v6_5_window", "v6_4_window"))
  $r4 = (Child $L $c "-Native 0 -DryRun" $null | Where-Object { $_ -like "OUT DRY RUN*" }) -join ""
  $r3 = (Child (Join-Path $W3 "launch_user_window.ps1") $c3 "-DryRun" $null | Where-Object { $_ -like "OUT DRY RUN*" }) -join ""
  $n4 = ($r4 -replace "v6_5_window", "VX") -replace "_\d{8}_\d{6}", "_STAMP"; $n3 = ($r3 -replace "v6_4_window", "VX") -replace "_\d{8}_\d{6}", "_STAMP"
  $lines += "  $($c -join ' '): identical after normalising = $($n4 -eq $n3)"; if ($n4 -ne $n3) { $lines += "    v6.5: $n4"; $lines += "    v6.4: $n3" }
  $res += [pscustomobject]@{native = "0 vs v6.4"; case = ($c[1] | Split-Path -Leaf); printed = [bool]$r4; written = $false; envsame = ($n4 -eq $n3); boot = $false; boot_first = $false}
}
# Part 3: real path of a copy, harmless exe
$Copy = "$env:PUPPET_WORK/window/v6_5\review\launch_copy"; New-Item -ItemType Directory -Force -Path $Copy | Out-Null
Copy-Item -LiteralPath $L -Destination (Join-Path $Copy "launch_user_window.ps1") -Force
$who = "$env:SystemRoot\System32\whoami.exe"
$lines += ""; $lines += "=== PART 3: real path of a copy with PUPPET_BFA_EXE = whoami.exe (no Bforartists)"
foreach ($nat in "0","1","shadow") {
  $r = Child (Join-Path $Copy "launch_user_window.ps1") @("-Rig","plain") "-Native $nat" $who
  $b = ($r | Where-Object { $_ -like "ENV_BEFORE*" }) -replace "^ENV_BEFORE ", ""; $a = ($r | Where-Object { $_ -like "ENV_AFTER*" }) -replace "^ENV_AFTER  ", ""
  $lines += "--- -Native $nat"; $lines += $r; $lines += "  env identical after the start: $($a -eq $b)"
  $res += [pscustomobject]@{native = "$nat real(copy)"; case = "plain"; printed = $true; written = $true; envsame = ($a -eq $b); boot = $false; boot_first = $false}
}
$lines += ""; $lines += "SUMMARY"; $lines += ($res | Format-Table -AutoSize | Out-String -Width 200)
$lines | Out-File -FilePath $Out -Encoding utf8
$res | Format-Table -AutoSize | Out-String -Width 200
