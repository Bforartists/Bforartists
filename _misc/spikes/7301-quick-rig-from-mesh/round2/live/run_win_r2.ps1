# run_win_r2.ps1 - round 2 live test: starts ONE self-quitting test window (own process, --factory-startup --enable-event-simulate, private settings
# folder in the review folder), waits at most -Limit seconds, then stops ONLY the PID it started. One line per run in logs\window_runs.log.
# Usage: .\run_win_rv.ps1 -Scenario explore|tryme -Tag name [-Mesh duck_rubber] [-Code handover] [-Limit 300]
param([string]$Scenario = "explore", [string]$Tag = "w", [string]$Mesh = "duck_rubber", [string]$Code = "handover", [int]$Limit = 300)
$R = Split-Path -Parent $PSScriptRoot
$QR = Split-Path -Parent $R                                # wp_l_quickrig (the work folder is a sub-folder of it)
$exe = "$env:BFORARTISTS"
$env:BLENDER_USER_RESOURCES = Join-Path $R "userres_win"
$env:TEMP = Join-Path $R "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $R ("session\" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath (Join-Path $QR ("meshes\out\" + $Mesh + ".blend")) -Destination $copy
$out = Join-Path $R "logs\win_$Tag.out.txt"; $err = Join-Path $R "logs\win_$Tag.err.txt"
if (-not (Test-Path (Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$a = @("--factory-startup", "--enable-event-simulate", "-p", "60", "60", "1300", "800", $copy, "--python", (Join-Path $PSScriptRoot "win_driver_r2.py"), "--", $Scenario, $Tag, $R, (Join-Path $R $Code), (Join-Path $R "code_ref"))
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id): $Scenario $Mesh $Code"
$killed = $false; $t0 = Get-Date
while (-not $p.WaitForExit(2000)) {
    if (((Get-Date) - $t0).TotalSeconds -gt $Limit) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
}
$line = "{0} pid={1} scenario={2} mesh={3} code={4} exit={5} watchdog={6} tag={7} seconds={8}" -f $stamp, $p.Id, $Scenario, $Mesh, $Code, $p.ExitCode, $killed, $Tag, [int]((Get-Date) - $t0).TotalSeconds
Add-Content -Path (Join-Path $R "logs\window_runs.log") -Value $line
$line
