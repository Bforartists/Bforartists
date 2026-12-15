# SPDX-License-Identifier: GPL-3.0-or-later
# Starts ONE hands-on window for the Mantis audit (own process, private settings folder, Mantis loaded from this folder only, --offline-mode).
#   .\launch_user_window.ps1 -Mode graph  -Backend opengl|vulkan [-Core bfa|blender]   the arm graph in a node editor, executed once
#   .\launch_user_window.ps1 -Mode bridge -Backend opengl|vulkan                        the kit with the graph builder on the light biped (Bforartists only)
# -DryRun prints what would start. -SelfCheck makes the window screenshot and quit by itself (a watchdog stops exactly that PID after 60 s).
# It never touches another Bforartists or Blender process. Close the window yourself when you are done.
param([ValidateSet("graph","bridge")][string]$Mode = "graph", [ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [ValidateSet("bfa","blender")][string]$Core = "bfa", [switch]$DryRun, [switch]$SelfCheck)
$ErrorActionPreference = "Stop"
if ($Mode -eq "bridge" -and $Core -eq "blender") { throw "the kit's panels need Bforartists: use -Core bfa" }
$Work = $PSScriptRoot
$exe = if ($Core -eq "bfa") { "$env:BFORARTISTS" } else { "$env:BLENDER" }
$UserRes = Join-Path $Work ("userres_user_" + $Core + "_" + $Backend); $Tmp = Join-Path $Work "tmp"; $Sess = Join-Path $Work "session"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$blend = ""
if ($Mode -eq "bridge") { $blend = Join-Path $Sess ("light_{0}_{1}.blend" -f $Backend, $stamp) }
$a = @("--factory-startup","--offline-mode","--gpu-backend",$Backend,"-p","80","60","1500","900")
if ($blend -ne "") { $a += $blend }
$a += @("--python", (Join-Path $Work "live\launch_user.py"), "--", $Mode)
if ($SelfCheck) { $a += "selfquit" }
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $UserRes, (Join-Path $Work "logs") | Out-Null
if ($Mode -eq "bridge") { Copy-Item -LiteralPath (Join-Path $Work "blend\src\mesh__biped_light.blend") -Destination $blend }
$names = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","MANTIS_WORK","MANTIS_REPO"
$old = @{}; foreach ($n in $names) { $old[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes; $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    $env:MANTIS_WORK = ($Work -replace "\\","/"); $env:MANTIS_REPO = ((Join-Path $Work "mantis_patched") -replace "\\","/")
    $out = Join-Path $Work ("logs\user_{0}_{1}_{2}.out.txt" -f $Mode, $Backend, $stamp); $err = $out -replace "out.txt","err.txt"
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally { foreach ($n in $names) { [System.Environment]::SetEnvironmentVariable($n, $old[$n], "Process") } }
"started PID $($p.Id), mode $Mode, backend $Backend. Log: $out"
if ($SelfCheck) { if (-not $p.WaitForExit(60000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }; "self-check finished" }
