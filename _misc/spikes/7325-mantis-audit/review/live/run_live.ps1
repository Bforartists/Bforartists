# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: starts ONE live test window (own process, simulated events, private settings and temp inside the review folder,
# --offline-mode, Mantis from the audit folder's patched copy), waits at most 200 s, then stops exactly that PID if it is still there.
# Usage: run_live.ps1 -Backend opengl|vulkan -Script rl_bridge.py -Tag r1 [-Extra a,b]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script = "rl_bridge.py", [string]$Tag = "r1", [string[]]$Extra = @(),
      [string]$Blend = "")
$Extra = @($Extra | ForEach-Object { $_ -split "," } | Where-Object { $_ -ne "" })
$Live = $PSScriptRoot
$Review = Split-Path $Live -Parent
$Audit = Split-Path $Review -Parent
$exe = "$env:BFORARTISTS"
$env:BLENDER_USER_RESOURCES = Join-Path $Review ("userres_live_" + $Backend)
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $Review "tmp"), (Join-Path $Review "logs") | Out-Null
$env:TEMP = Join-Path $Review "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$env:REVIEW_DIR = ($Review -replace "\\","/"); $env:MANTIS_REPO = ((Join-Path $Audit "mantis_patched") -replace "\\","/")
$out = Join-Path $Review "logs\win_${Tag}_$Backend.out.txt"; $err = Join-Path $Review "logs\win_${Tag}_$Backend.err.txt"
$a = @("--factory-startup","--enable-event-simulate","--offline-mode","--gpu-backend",$Backend,"-p","60","60","1300","800")
if ($Blend -eq "light") {
    # a fresh copy of the light biped for every window, inside the review folder (the source file is never opened for writing)
    $Blend = Join-Path $Review ("blend\session_${Tag}_$Backend.blend")
    Copy-Item -LiteralPath (Join-Path $Audit "blend\src\mesh__biped_light.blend") -Destination $Blend -Force
}
if ($Blend -ne "") { $a += $Blend }
$a += @("--python", (Join-Path $Live $Script), "--", $Backend, $Tag) + $Extra
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o)"
if (-not $p.WaitForExit(200000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode)"
