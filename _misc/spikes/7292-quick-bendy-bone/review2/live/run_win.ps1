# Review 2 of #7292: starts ONE self-quitting test window (own process, simulated events, private settings in review2\userres_win),
# waits at most 220 s, then stops ONLY the PID it started. Appends one line per run to review2\logs\window_runs.log.
# Usage: .\run_win.ps1 -Tag tryme_builder -Addon builder|patched [-Blend tentacle]
param([string]$Tag, [string]$Addon = "builder", [string]$Blend = "tentacle", [string]$Script = "tryme_driver.py")
$R2 = Split-Path -Parent $PSScriptRoot
$Work = Split-Path -Parent $R2
$exe = "$env:BFORARTISTS"
$addonDir = if ($Addon -eq "patched") { Join-Path $R2 "code_patched" } else { $Work }
$env:BLENDER_USER_RESOURCES = Join-Path $R2 "userres_win"
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $R2 "session"), (Join-Path $R2 "logs"), (Join-Path $R2 "tmp"), (Join-Path $R2 "screens"), (Join-Path $R2 "results") | Out-Null
$env:TEMP = Join-Path $R2 "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$userpref = Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"
if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $R2 ("session\" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath (Join-Path $Work ("blend\" + $Blend + ".blend")) -Destination $copy
$out = Join-Path $R2 "logs\win_$Tag.out.txt"; $err = Join-Path $R2 "logs\win_$Tag.err.txt"
$a = @("--factory-startup","--enable-event-simulate","-p","60","60","1300","800", $copy, "--python", (Join-Path $PSScriptRoot $Script), "--", $Tag, $addonDir)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o): addon=$Addon blend=$Blend"
$killed = $false
$crash = Join-Path $R2 ("tmp\" + [System.IO.Path]::GetFileNameWithoutExtension($copy) + ".crash.txt")
$t0 = Get-Date
while (-not $p.WaitForExit(2000)) {
    if ((Test-Path $crash) -and ((Get-Date) - (Get-Item $crash).LastWriteTime).TotalSeconds -gt 5) { "crash file written, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
    if (((Get-Date) - $t0).TotalSeconds -gt 220) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
}
$line = "{0} pid={1} tag={2} addon={3} blend={4} exit={5} crashfile={6} watchdog={7}" -f $stamp, $p.Id, $Tag, $Addon, $Blend, $p.ExitCode, (Test-Path $crash), $killed
Add-Content -Path (Join-Path $R2 "logs\window_runs.log") -Value $line
$line
