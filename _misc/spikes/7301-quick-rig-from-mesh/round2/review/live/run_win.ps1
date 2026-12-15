# run_win.ps1 - review of round 2: ONE self-quitting test window with REAL simulated events (own process, --factory-startup --enable-event-simulate, private settings
# folder in the review folder), waits at most -Limit seconds, then stops ONLY the PID it started. One line per run in logs\window_runs.log. Derived from the builder's live\run_win_r2.ps1.
# Usage: .\run_win.ps1 -Scenario pieces|recog|tryme|explore2 -Tag name -Mesh lamp_desk [-Code code_patched] [-Limit 300]
param([string]$Scenario = "pieces", [string]$Tag = "w", [string]$Mesh = "lamp_desk", [string]$Code = "code_patched", [int]$Limit = 300)
$R = Split-Path -Parent $PSScriptRoot                      # review folder
$QR = "$env:RIG_WORK\wp_l_quickrig"
$exe = "$env:BFORARTISTS"
$env:BLENDER_USER_RESOURCES = Join-Path $R "userres_win"
$env:TEMP = Join-Path $R "rr\tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
New-Item -ItemType Directory -Force -Path (Join-Path $R "session"), (Join-Path $R "logs"), (Join-Path $R "results"), (Join-Path $R "screens"), $env:BLENDER_USER_RESOURCES | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$src = $null
foreach ($d in @("meshes\out", "methods\review\heldout\out", "7301_quick_rig\review\newshapes\out", "7301_round2\newshapes2\out", "7301_round2\review\heldout3\out")) { $f = Join-Path $QR ($d + "\" + $Mesh + ".blend"); if (Test-Path $f) { $src = $f; break } }
if (-not $src) { throw "mesh not found: $Mesh" }
$copy = Join-Path $R ("session\" + $Tag + "_" + $stamp + ".blend")
Copy-Item -LiteralPath $src -Destination $copy
$out = Join-Path $R "logs\win_$Tag.out.txt"; $err = Join-Path $R "logs\win_$Tag.err.txt"
if (-not (Test-Path (Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$a = @("--factory-startup", "--enable-event-simulate", "-p", "60", "60", "1300", "800", $copy, "--python", (Join-Path $PSScriptRoot "win_review.py"), "--", $Scenario, $Tag, $R, (Join-Path $R $Code), (Join-Path $R "rr\code_ref"))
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
