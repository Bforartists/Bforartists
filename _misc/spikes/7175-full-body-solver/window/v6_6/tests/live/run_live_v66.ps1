# V66: the self-quitting live test window (event simulation). Starts ONE Bforartists with its own settings folder, waits at most 480 s, stops only that PID.
# Usage: run_live_v66.ps1 [-Style Minimized|Normal] [-X 1300] [-Y 60]
param([string]$Style = "Minimized", [int]$X = 1300, [int]$Y = 60, [string]$Tag = "run1")
$Work = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)   # v6_6_window
$Live = Join-Path $Work "tests\live"
$exe = if ($env:PUPPET_BFA_EXE) { $env:PUPPET_BFA_EXE } else { "$env:BFORARTISTS\bin\bforartists.exe" }
$ures = Join-Path $Live ("userres_" + $Tag); $tmp = Join-Path $Live ("tmp_" + $Tag); $res = Join-Path $Live ("results_" + $Tag); $scr = Join-Path $Live ("screens_" + $Tag); $sess = Join-Path $Live "session"
New-Item -ItemType Directory -Force -Path $ures, $tmp, $res, $scr, $sess | Out-Null
$blend = Join-Path $sess ("octopus_" + $Tag + ".blend"); Copy-Item -LiteralPath (Join-Path $Work "scenes\tentacle_octopus.blend") -Destination $blend -Force
$lj = Join-Path $sess ("launch_" + $Tag + ".json"); $j = Get-Content -LiteralPath (Join-Path $Work "scenes\launch_tentacle_octopus.json") -Raw -Encoding UTF8 | ConvertFrom-Json; $j.blend = $blend
[System.IO.File]::WriteAllText($lj, ($j | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false)))
$env:BLENDER_USER_RESOURCES = $ures; $env:TEMP = $tmp; $env:TMP = $tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
$env:PUPPET_TUNING = "1"; $env:PUPPET_PRIORITY = "1"   # the normal start of this window (soft limits on)
Remove-Item Env:\PUPPET_SOFT_LIMITS -ErrorAction SilentlyContinue
$userpref = Join-Path $ures "config\userpref.blend"; if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$script = Join-Path $Work "code\win_test_v66.py"
$a = @("--factory-startup","--enable-event-simulate","-p","$X","$Y","1400","850",$blend,"--python",$script,"--",$res,$scr,$tmp,$lj)
$out = Join-Path $tmp "win.out.txt"; $err = Join-Path $tmp "win.err.txt"
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -WindowStyle $Style -RedirectStandardOutput $out -RedirectStandardError $err
$p.Id | Out-File (Join-Path $tmp "win.pid"); "started PID $($p.Id) at $(Get-Date -Format o) style $Style at $X,$Y"
$ok = $p.WaitForExit(480000)
if (-not $ok) { "watchdog: still running after 480 s, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode) finished at $(Get-Date -Format o)"
