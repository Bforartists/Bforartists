# Starts ONE Bforartists window for the drag test, records its PID, waits at most 570 s, stops only that PID.
# The script itself also quits after 500 s. Never uses --enable-autoexec. Does not touch any other process.
# Usage: launch_window.ps1 -Tag name -Part main|heavy -Blend <rig file> -Map <rig map json> -Work <your work folder> [-Preset full]
param([string]$Tag = "run1", [string]$Part = "main", [string]$Preset = "",
      [string]$Blend = "$env:PUPPET_RIGS\rigify__biped_light.blend",
      [string]$Work = "$env:PUPPET_WORK/puppet-round/v2",
      [string]$Map = "",
      [string]$Results = "",
      [string]$Screens = "")
$Code = Join-Path $Work "code"
if ($Map -eq "") { $Map = Join-Path $Code "maps\rigify__biped_light.json" }
if ($Results -eq "") { $Results = Join-Path $Work "results" }
if ($Screens -eq "") { $Screens = Join-Path $Work "screens" }
$env:BLENDER_USER_RESOURCES = Join-Path $Work "userres_win_$Tag"
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = Join-Path $Work "tmp"; $env:TMP = $env:TEMP
$exe = "$env:BFORARTISTS\bin\bforartists.exe"
$out = Join-Path $Work "tmp\win_$Tag.out.txt"; $err = Join-Path $Work "tmp\win_$Tag.err.txt"
$script = Join-Path $Code "drag_run.py"
$a = @("--factory-startup","--enable-event-simulate","-p","100","100","1280","800","-t","1",$Blend,"--python",$script,"--",$Map,$Results,$Screens,(Join-Path $Work "tmp"),$Part)
if ($Preset -ne "") { $a += $Preset }
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
$p.Id | Out-File (Join-Path $Work "tmp\win_$Tag.pid")
"started PID $($p.Id) at $(Get-Date -Format o)"
$ok = $p.WaitForExit(570000)
if (-not $ok) { "watchdog: still running after 570 s, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode) finished at $(Get-Date -Format o)"
