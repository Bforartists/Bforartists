# Quick Bendy Bone (#7292), round 2: starts ONE self-quitting test window (own process, simulated events, private settings in userres_live),
# waits at most 200 s, then stops ONLY the PID it started. Appends one line to logs\window_runs.log.
# Usage: .\run_live.ps1 [-Tag full] [-Blend tentacle]        (the window works on a copy in session\; the original is never opened)
param([string]$Tag = "full", [string]$Blend = "tentacle", [int]$WinW = 1300, [int]$WinH = 800)
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
$env:BLENDER_USER_RESOURCES = Join-Path $Work "userres_live"
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $Work "session"), (Join-Path $Work "logs"), (Join-Path $Work "tmp"), (Join-Path $Work "screens") | Out-Null
$env:TEMP = Join-Path $Work "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$userpref = Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"
if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $Work ("session\live_" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath (Join-Path $Work ("blend\" + $Blend + ".blend")) -Destination $copy
$out = Join-Path $Work "logs\win_$Tag.out.txt"; $err = Join-Path $Work "logs\win_$Tag.err.txt"
$a = @("--factory-startup","--enable-event-simulate","-p","60","60","$WinW","$WinH", $copy, "--python", (Join-Path $Work "tests\live_$Tag.py"), "--", $Tag)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o)"
$killed = $false
$crash = Join-Path $Work ("tmp\" + [System.IO.Path]::GetFileNameWithoutExtension($copy) + ".crash.txt")
$t0 = Get-Date
while (-not $p.WaitForExit(2000)) {
    # a crashed process can hang in the crash handler after writing its crash file: stop it 5 s later
    if ((Test-Path $crash) -and ((Get-Date) - (Get-Item $crash).LastWriteTime).TotalSeconds -gt 5) { "crash file written, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
    if (((Get-Date) - $t0).TotalSeconds -gt 200) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
}
$code = $p.ExitCode
$line = "{0} pid={1} tag={2} blend={3} exit={4} crashfile={5} watchdog={6}" -f $stamp, $p.Id, $Tag, $Blend, $code, (Test-Path $crash), $killed
Add-Content -Path (Join-Path $Work "logs\window_runs.log") -Value $line
$line
