# W5: starts ONE separate Bforartists window for an AUTOMATED test run (simulated events), records its PID, waits at most 570 s, stops only that PID.
# Not for the animator (that is launch_user_window.ps1). Own BLENDER_USER_RESOURCES, --factory-startup, never --enable-autoexec.
# Usage: launch_test_window.ps1 -Rig plain|rigify [-Only s1,s2] [-Tag name]
param([ValidateSet("plain","rigify")][string]$Rig = "plain", [string]$Only = "", [string]$Tag = "", [string]$TestScript = "win_test.py")  # V54: -TestScript win_test_v54.py for the v5.4 window test
$Work = $PSScriptRoot   # R54: from the script location
if ($Tag -eq "") { $Tag = $Rig }
$exe = "$env:BFORARTISTS\bin\bforartists.exe"
if ($Rig -eq "plain") { $Blend = "$env:PUPPET_WORK/plain-chains/blends\A.blend" } else { $Blend = "$env:PUPPET_RIGS\rigify__biped_light.blend" }
$env:BLENDER_USER_RESOURCES = Join-Path $Work "userres_win_$Tag"
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = Join-Path $Work "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$out = Join-Path $Work "tmp\win_$Tag.out.txt"; $err = Join-Path $Work "tmp\win_$Tag.err.txt"
$script = Join-Path $Work ("code\" + $TestScript)
$a = @("--factory-startup","--enable-event-simulate","-p","100","100","1400","850",$Blend,"--python",$script,"--",$Rig,(Join-Path $Work "results"),(Join-Path $Work "screens"),(Join-Path $Work "tmp"))
if ($Only -ne "") { $a += $Only }
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
$p.Id | Out-File (Join-Path $Work "tmp\win_$Tag.pid")
"started PID $($p.Id) at $(Get-Date -Format o)"
$ok = $p.WaitForExit(570000)
if (-not $ok) { "watchdog: still running after 570 s, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode) finished at $(Get-Date -Format o)"
