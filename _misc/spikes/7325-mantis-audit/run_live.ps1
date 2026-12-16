# SPDX-License-Identifier: GPL-3.0-or-later
# Starts ONE test window of this work folder (own process, simulated events, private settings, Mantis loaded from the private folder),
# waits at most 180 s, stops only that PID. Usage: run_live.ps1 -Backend opengl|vulkan -Script live_graph.py -Tag g1 [-Blend <file>] [-Core bfa|blender] [-Unpatched]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script = "live_graph.py", [string]$Tag = "g1", [string]$Blend = "", [string[]]$Extra = @(), [ValidateSet("bfa","blender")][string]$Core = "bfa", [int]$WinW = 1300, [int]$WinH = 800)
$Extra = @($Extra | ForEach-Object { $_ -split "," } | Where-Object { $_ -ne "" })
$Work = $PSScriptRoot
$exe = if ($Core -eq "bfa") { "$env:BFORARTISTS" } else { "$env:BLENDER" }
$env:BLENDER_USER_RESOURCES = Join-Path $Work ("userres_live\" + $Core + "_" + $Backend)
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = Join-Path $Work "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$env:MANTIS_WORK = ($Work -replace "\\","/"); $env:MANTIS_REPO = (Join-Path $Work "mantis_patched") -replace "\\","/"
$out = Join-Path $Work "logs\win_${Tag}_${Core}_$Backend.out.txt"; $err = Join-Path $Work "logs\win_${Tag}_${Core}_$Backend.err.txt"
$a = @("--factory-startup","--enable-event-simulate","--offline-mode","--gpu-backend",$Backend,"-p","60","60","$WinW","$WinH")
if ($Blend -ne "") { $a += $Blend }
$a += @("--python", (Join-Path $Work "live\$Script"), "--", $Backend, $Tag) + $Extra
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o)"
if (-not $p.WaitForExit(180000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode)"
