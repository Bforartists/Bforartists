# Review: starts ONE test window (own process, --factory-startup --enable-event-simulate, private settings and temp inside review\), waits, stops only that PID.
# Usage: live.ps1 -Backend opengl|vulkan -Script r_x.py -Tag x [-Blend name.blend] [-Extra a,b] [-Base]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script, [string]$Tag, [string]$Blend = "", [string]$Extra = "", [switch]$Base, [switch]$Patched, [int]$TimeoutS = 200)
$R = Split-Path $PSScriptRoot -Parent
$Wk = Join-Path $R "work"
$exe = "$env:BFORARTISTS"
$ur = Join-Path $R ("userres\live_" + $Backend)
New-Item -ItemType Directory -Force -Path $ur, (Join-Path $R "tmp"), (Join-Path $Wk "logs") | Out-Null
$env:BLENDER_USER_RESOURCES = $ur
$env:TEMP = Join-Path $R "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
if (-not (Test-Path (Join-Path $ur "config\userpref.blend"))) {
    # settings written once in the background (as the hands-on launcher does) so the start splash does not take the first click
    & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null
}
if ($Base) { $env:RV_BASE = "1" } else { Remove-Item Env:RV_BASE -ErrorAction SilentlyContinue }
if ($Patched) { $env:RV_PATCHED = "1" } else { Remove-Item Env:RV_PATCHED -ErrorAction SilentlyContinue }
$a = @("--factory-startup", "--enable-event-simulate", "--gpu-backend", $Backend, "-p", "60", "60", "1300", "800")
if ($Blend -ne "") {
    # the test opens a copy of the subject file (the originals are never opened)
    $copy = Join-Path $R ("tmp\" + $Tag + "_" + $Backend + "_" + $Blend)
    Copy-Item -LiteralPath (Join-Path $Wk ("blend\" + $Blend)) -Destination $copy -Force
    $a += $copy
}
$a += @("--python", (Join-Path $Wk "tests\$Script"), "--", $Backend, $Tag)
if ($Extra -ne "") { $a += ($Extra -split ",") }
$out = Join-Path $Wk "logs\win_${Tag}_$Backend.out.txt"; $err = Join-Path $Wk "logs\win_${Tag}_$Backend.err.txt"
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id)"
if (-not $p.WaitForExit($TimeoutS * 1000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
Remove-Item Env:RV_BASE -ErrorAction SilentlyContinue; Remove-Item Env:RV_PATCHED -ErrorAction SilentlyContinue
"exit code: $($p.ExitCode)"
Get-Content (Join-Path $Wk ("logs\live_" + $Tag + "_" + $Backend + ".log")) -ErrorAction SilentlyContinue | Select-Object -Last 60
Get-Content $out -ErrorAction SilentlyContinue | Where-Object { $_ -match "BFA_RIG|Traceback|Error|rror:" } | Select-Object -Last 15
