# Review of #7292: starts ONE self-quitting test window (own process, simulated events, private settings in review\),
# waits at most 240 s, then stops ONLY the PID it started. Appends one line per run to review\logs\window_runs.log.
# Usage: .\run_win.ps1 -Scenario "qb:EDIT:CONVERT" -Tag qb_edit_orig [-Reps 3] [-Prog bfa|plain] [-Blend s12] [-Addon orig|patched] [-Script builder_live_t9.py] [-NoFile]
param([string]$Scenario, [string]$Tag, [int]$Reps = 3, [string]$Prog = "bfa", [string]$Blend = "s12", [string]$Addon = "orig", [string]$Script = "win_driver.py", [switch]$NoFile)
$Rev = Split-Path -Parent $PSScriptRoot
$Work = Split-Path -Parent $Rev
$exe = if ($Prog -eq "plain") { "$env:BLENDER" } else { "$env:BFORARTISTS" }
$addonDir = if ($Addon -eq "patched") { Join-Path $Rev "code_patched\bfa_quick_bendy" } else { Join-Path $Work "bfa_quick_bendy" }
$env:BLENDER_USER_RESOURCES = Join-Path $Rev ("userres_win_" + $Prog)
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES, (Join-Path $Rev "session"), (Join-Path $Rev "logs"), (Join-Path $Rev "tmp") | Out-Null
$env:TEMP = Join-Path $Rev "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $Rev ("session\" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath (Join-Path $Work ("blend\" + $Blend + ".blend")) -Destination $copy
$out = Join-Path $Rev "logs\win_$Tag.out.txt"; $err = Join-Path $Rev "logs\win_$Tag.err.txt"
$fileArg = if ($NoFile) { @() } else { @($copy) }
$a = @("--factory-startup","--enable-event-simulate","-p","60","60","1300","800") + $fileArg + @("--python", (Join-Path $PSScriptRoot $Script), "--", $Scenario, "$Reps", $Tag, $addonDir)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
$p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o): $Prog $Scenario reps=$Reps addon=$Addon"
$killed = $false
$crash = if ($NoFile) { Join-Path $Rev "tmp\blender.crash.txt" } else { Join-Path $Rev ("tmp\" + [System.IO.Path]::GetFileNameWithoutExtension($copy) + ".crash.txt") }
# wait at most 240 s; a crashed process can hang in the crash handler after writing its crash file: then stop it 5 s later
$t0 = Get-Date
while (-not $p.WaitForExit(2000)) {
    $age = ((Get-Date) - $t0).TotalSeconds
    if ((Test-Path $crash) -and ((Get-Date) - (Get-Item $crash).LastWriteTime).TotalSeconds -gt 5) { "crash file written, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
    if ($age -gt 240) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $killed = $true; break }
}
$code = $p.ExitCode
$crashed = Test-Path $crash
$line = "{0} pid={1} prog={2} scenario={3} reps={4} addon={5} exit={6} crashfile={7} watchdog={8} tag={9}" -f $stamp, $p.Id, $Prog, $Scenario, $Reps, $Addon, $code, $crashed, $killed, $Tag
Add-Content -Path (Join-Path $Rev "logs\window_runs.log") -Value $line
$line
