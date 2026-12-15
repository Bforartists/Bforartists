# run_puppet_drag.ps1 - review of round 2, point 3: ONE Puppet Pose window with REAL simulated events (a drag on a tip joint), on a copy of the Puppet Pose code
# (review\puppet_copy\code, copied unchanged from wp_d_puppet\v6_5p_window\code) and a working copy of the rigged file. Same start as the Puppet launcher's generic form with
# -Map auto -Priority, plus --enable-event-simulate and the driver live\pdrag.py. Own settings folder; waits at most -Limit seconds, then stops ONLY the PID it started.
# Usage: .\run_puppet_drag.ps1 -Blend <rigged.blend> -Armature "<name>" -Tag teddy [-Joint auto]
param([string]$Blend, [string]$Armature, [string]$Tag = "drag", [string]$Joint = "auto", [int]$Limit = 200)
$ErrorActionPreference = "Stop"
$R = Split-Path -Parent $PSScriptRoot                         # review folder
$P = Join-Path $R "puppet_copy"
$exe = "$env:BFORARTISTS"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $P "session"; $Tmp = Join-Path $P "tmp"; $Logs = Join-Path $P "logs"; $UserRes = Join-Path $P "userres"
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
$copy = Join-Path $Sess ("{0}_{1}.blend" -f $Tag, $stamp)
Copy-Item -LiteralPath $Blend -Destination $copy
$lj = Join-Path $Sess ("launch_{0}_{1}.json" -f $Tag, $stamp)
$cfg = @{ blend = $copy; map = "auto"; armature = $Armature; label = "Quick Rig: $Tag"; notes = ""; fk_start = $false; default_pins = $false }
[System.IO.File]::WriteAllText($lj, ($cfg | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false)))
Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" } | ForEach-Object { Remove-Item ("Env:\" + $_.Name) }
$env:PUPPET_TUNING = "1"; $env:PUPPET_PRIORITY = "1"                  # as the Puppet launcher's -Priority (the hand-over's launch_puppet.ps1 uses -Priority)
$env:BLENDER_USER_RESOURCES = $UserRes; $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
$env:PD_CODE = Join-Path $P "code"; $env:PD_OUT = Join-Path $R "screens"; $env:PD_TAG = $Tag; $env:PD_JOINT = $Joint
if (-not (Test-Path (Join-Path $UserRes "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$a = @("--factory-startup", "--enable-event-simulate", "-p", "80", "60", "1500", "900", $copy, "--python", (Join-Path $P "code\launch_user.py"), "--python", (Join-Path $PSScriptRoot "pdrag.py"), "--", "custom", $Tmp, $Logs, $lj)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
$out = Join-Path $Logs "pdrag_$Tag.out.txt"; $err = Join-Path $Logs "pdrag_$Tag.err.txt"
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id)"
$killed = $false; $t0 = Get-Date
while (-not $p.WaitForExit(2000)) { if (((Get-Date) - $t0).TotalSeconds -gt $Limit) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break } }
$line = "{0} pid={1} puppet drag tag={2} exit={3} watchdog={4} seconds={5}" -f $stamp, $p.Id, $Tag, $p.ExitCode, $killed, [int]((Get-Date) - $t0).TotalSeconds
Add-Content -Path (Join-Path $R "logs\window_runs.log") -Value $line
$line
