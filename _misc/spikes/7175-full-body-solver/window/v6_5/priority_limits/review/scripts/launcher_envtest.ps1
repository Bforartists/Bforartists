# RK1: tests the -Priority environment handling of the patched launcher WITHOUT starting anything: Start-Process is shadowed by a function (functions win over cmdlets) that records the environment the
# window would get; PUPPET_BFA_EXE points at python.exe so the first-run settings call does nothing. Writes only under the scratch copy.
param([string]$Launcher, [string]$EnvTestOut)
$global:EnvTestOut = $EnvTestOut
$py = (Get-Command python).Source
function Start-Process { param($FilePath, $ArgumentList, [switch]$PassThru, $RedirectStandardOutput, $RedirectStandardError)
    Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" -or $_.Name -eq "BLENDER_USER_RESOURCES" } | Sort-Object Name | ForEach-Object { "child " + $_.Name + "=" + $_.Value } | Out-File -Append -Encoding ascii ($global:EnvTestOut + ".child.txt")
    return [pscustomobject]@{ Id = 0 } }
$env:PUPPET_BFA_EXE = $py; $env:PUPPET_CHEST_HOLD_W = "0.5"; $env:PUPPET_PRI_ITERS = "99"; $env:PUPPET_GRACEFUL = "1"
"before: " + ((Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | Sort-Object Name | ForEach-Object { $_.Name + "=" + $_.Value }) -join " ") | Out-File -Encoding ascii $global:EnvTestOut
. $Launcher -Rig plain -Priority | Out-File -Append -Encoding ascii $global:EnvTestOut
"after:  " + ((Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | Sort-Object Name | ForEach-Object { $_.Name + "=" + $_.Value }) -join " ") | Out-File -Append -Encoding ascii $global:EnvTestOut
Remove-Item Env:\PUPPET_BFA_EXE, Env:\PUPPET_CHEST_HOLD_W, Env:\PUPPET_PRI_ITERS, Env:\PUPPET_GRACEFUL
. $Launcher -Rig plain | Out-File -Append -Encoding ascii $global:EnvTestOut
"after plain start: " + ((Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | Sort-Object Name | ForEach-Object { $_.Name + "=" + $_.Value }) -join " ") | Out-File -Append -Encoding ascii $global:EnvTestOut
