# Flat rigs study: opens ONE Bforartists window on a copy of a test character, with the trial add-on from this folder (nothing is installed).
#   .\try.ps1 -Character image        (image | mesh | gp, each also _bent and _onepiece; image_margin, image_across, image_gap, gp_onearm)
#   .\try.ps1 -Character gp -Today    (the add-on as it was before the study)
#   .\try.ps1 -Character mesh -Backend vulkan
param(
    [ValidateSet("image","image_bent","image_onepiece","image_margin","image_across","image_gap","mesh","mesh_bent","mesh_onepiece","gp","gp_bent","gp_onearm","gp_onepiece")][string]$Character = "image",
    [ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [switch]$Today, [switch]$SelfCheck)
$ErrorActionPreference = "Stop"
$W = $PSScriptRoot
$exe = "$env:BFORARTISTS"
$src = Join-Path $W "blend\flat_$Character.blend"
if (-not (Test-Path -LiteralPath $src)) { throw "not found: $src" }
$sess = Join-Path $W "session"; $tmp = Join-Path $W "tmp"; $logs = Join-Path $W "logs"; $res = Join-Path $W "userres_user_$Backend"
New-Item -ItemType Directory -Force -Path $sess, $tmp, $logs, $res | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$copy = Join-Path $sess "flat_${Character}_$stamp.blend"
Copy-Item -LiteralPath $src -Destination $copy
$mode = if ($Today) { "today" } else { "trial" }
$a = @("--factory-startup", "--gpu-backend", $Backend, "-p", "80", "60", "1500", "900", "`"$copy`"", "--python", "`"$(Join-Path $W 'tests\launch_user.py')`"", "--", "`"$logs`"", $mode)
if ($SelfCheck) { $a += "selfquit" }
$old = @{}; foreach ($n in "BLENDER_USER_RESOURCES", "TEMP", "TMP") { $old[$n] = [Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $res; $env:TEMP = $tmp; $env:TMP = $tmp
    if (-not (Test-Path (Join-Path $res "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $logs "user_${Character}_$stamp.out.txt"; $err = Join-Path $logs "user_${Character}_$stamp.err.txt"
    $p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $old.Keys) { [Environment]::SetEnvironmentVariable($n, $old[$n], "Process") }
}
"started PID $($p.Id), $mode add-on, working copy $copy. Log: $out"
if ($SelfCheck) {
    if (-not $p.WaitForExit(90000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self-check finished"
}
