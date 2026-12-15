# Quick Rig from Mesh (#7301) R7: starts ONE self-quitting test window (own process, simulated events, private settings), waits at most 240 s,
# then stops ONLY the PID it started. Appends one line per run to logs\window_runs.log.
# Usage: .\run_win.ps1 -Scenario explore|duck|tree -Tag name [-Mesh duck_rubber] [-Prog bfa|plain]
param([string]$Scenario = "explore", [string]$Tag = "w", [string]$Mesh = "duck_rubber", [string]$Prog = "bfa", [int]$Limit = 240)
$Work = Split-Path -Parent $PSScriptRoot
$Stage1 = Split-Path -Parent $Work
$exe = if ($Prog -eq "plain") { "$env:BLENDER" } else { "$env:BFORARTISTS" }
$env:BLENDER_USER_RESOURCES = Join-Path $Work ("userres_win_" + $Prog)
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $Work "session"), (Join-Path $Work "logs"), (Join-Path $Work "tmp"), (Join-Path $Work "screens"), (Join-Path $Work "results") | Out-Null
$env:TEMP = Join-Path $Work "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $Work ("session\" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath (Join-Path $Stage1 ("meshes\out\" + $Mesh + ".blend")) -Destination $copy
$out = Join-Path $Work "logs\win_$Tag.out.txt"; $err = Join-Path $Work "logs\win_$Tag.err.txt"
# first start with a fresh settings folder: write the settings once in the background so the first-run splash does not cover the window
if (-not (Test-Path (Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$a = @("--factory-startup", "--enable-event-simulate", "-p", "60", "60", "1300", "800", $copy, "--python", (Join-Path $PSScriptRoot "win_driver_qr.py"), "--", $Scenario, $Tag, $Work, (Join-Path $Work "code_ref"))
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o): $Prog $Scenario mesh=$Mesh"
$killed = $false
$crash = Join-Path $Work ("tmp\" + [System.IO.Path]::GetFileNameWithoutExtension($copy) + ".crash.txt")
$t0 = Get-Date
while (-not $p.WaitForExit(2000)) {
    $age = ((Get-Date) - $t0).TotalSeconds
    if ((Test-Path $crash) -and ((Get-Date) - (Get-Item $crash).LastWriteTime).TotalSeconds -gt 5) { "crash file written, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
    if ($age -gt $Limit) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
}
$code = $p.ExitCode
$line = "{0} pid={1} prog={2} scenario={3} mesh={4} exit={5} crashfile={6} watchdog={7} tag={8}" -f $stamp, $p.Id, $Prog, $Scenario, $Mesh, $code, (Test-Path $crash), $killed, $Tag
Add-Content -Path (Join-Path $Work "logs\window_runs.log") -Value $line
$line
