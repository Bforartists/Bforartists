# One review window: own process, PID recorded, watchdog 540 s (under 10 min), stops only that PID. No autoexec.
$RV = "<work>\v2\review"
$env:BLENDER_USER_RESOURCES = Join-Path $RV "tmp\userres_window"
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = Join-Path $RV "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$exe = "<bforartists>\bin\bforartists.exe"
$a = @("--factory-startup", "--enable-event-simulate", "-p", "100", "100", "1280", "800", "-t", "1", (Join-Path $RV "blend\rig.blend"), "--python", (Join-Path $RV "scripts\w_clock.py"))
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput (Join-Path $RV "out\w_clock.log") -RedirectStandardError (Join-Path $RV "out\w_clock.err")
$p.Id | Out-File (Join-Path $RV "out\w_clock.pid")
"started PID $($p.Id) $(Get-Date -Format o)"
if (-not $p.WaitForExit(540000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit $($p.ExitCode) $(Get-Date -Format o)"
