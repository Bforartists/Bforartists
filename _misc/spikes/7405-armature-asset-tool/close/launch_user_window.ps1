# SPDX-License-Identifier: GPL-2.0-or-later
# Armature Asset tool prototype (#7405): starts ONE Bforartists window to try by hand, with the changed interface script swapped in for that window only.
#   powershell -NoProfile -ExecutionPolicy Bypass -File <this file> -Backend opengl|vulkan -Subject <subject>
# body: a 3D body, nothing else. flat: a flat character. skinned: the body skinned to a hand-made one-bone armature. rig: a built rig to adjust again.
# own: a three-bone arm of one's own for the guided steps (starts in Make Armature Asset). real: a painted cutout character (read-only input, copied).
# c001 to c159: one of the test characters of the 3D drop sweep (local\subjects), opened with the tool active and the shelf showing.
# -DryRun    only prints what would start: no copy, no folder, no Bforartists.
# -SelfCheck the window takes a screenshot and quits by itself; a watchdog stops exactly that PID after 90 s.
# It works on a copy under local\session (originals are never opened), starts a separate Bforartists instance with its own settings folder (--factory-startup), enables
# the add-on from this folder (nothing is installed) and returns. It never stops or touches any other Bforartists or Blender process.
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [ValidatePattern('^(body|flat|skinned|rig|own|real|c\d{3})$')][string]$Subject = "body", [switch]$DryRun, [switch]$SelfCheck)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
if (-not $DryRun -and -not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
$char = $Subject -match '^c\d{3}$'
$srcName = @{ body = "body3d.blend"; flat = "simple\flat_image.blend"; skinned = "body3d.blend"; rig = "body3d.blend"; own = "body3d.blend" }[$Subject]
# real: a painted cutout character (read-only input); the whole folder is copied, its pictures sit beside the blend
$real = @{ real = "puppet_woman" }[$Subject]
$RealDir = if ($real) { Join-Path (Split-Path $Work -Parent) ("shared_input\cc0_cutouts\characters\" + $real) } else { $null }
$Src = if ($real) { Join-Path $RealDir ($real + ".blend") } elseif ($char) { Join-Path $Work ("local\subjects\" + $Subject + ".blend") } else { Join-Path $Work ("blend\" + $srcName) }
if (-not (Test-Path -LiteralPath $Src)) { throw "subject file not found: $Src" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "local\session"
$Blendcopy = Join-Path $Sess ("{0}_{1}_{2}.blend" -f $Subject, $Backend, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "local\logs"
$UserRes = Join-Path $Work ("userres_user_" + $Backend)
$script = Join-Path $Work $(if ($char) { "tests\launch_char.py" } else { "tests\launch_user.py" })
$a = @("--factory-startup","--gpu-backend",$Backend,"-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$Subject,$Logs)
if ($SelfCheck) { $a += "selfquit" }
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes, (Join-Path $Work "local\screens") | Out-Null
if ($real) {
    $copyDir = Join-Path $Sess ("{0}_{1}_{2}" -f $Subject, $Backend, $stamp)
    Copy-Item -LiteralPath $RealDir -Destination $copyDir -Recurse
    Move-Item -LiteralPath (Join-Path $copyDir ($real + ".blend")) -Destination (Join-Path $copyDir ($Subject + ".blend"))
    $Blendcopy = Join-Path $copyDir ($Subject + ".blend")
    $argLine = ($a | ForEach-Object { if ($_ -like "*.blend") { $Blendcopy } else { $_ } } | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
} else { Copy-Item -LiteralPath $Src -Destination $Blendcopy }
# a self-check is a test window: one at a time, window.lock holds its PID
$lock = Join-Path $Work "window.lock"
if ($SelfCheck -and (Test-Path $lock)) { $old = [int](Get-Content $lock); if (Get-Process -Id $old -ErrorAction SilentlyContinue) { "REFUSED: window $old is still open"; exit 1 }; Remove-Item $lock }
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE"
$envOld = @{}; foreach ($n in $envNames) { $envOld[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes
    $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    # first start with a fresh settings folder: write the settings once in the background so the first-run splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}_{2}.out.txt" -f $Subject, $Backend, $stamp); $err = Join-Path $Logs ("user_{0}_{1}_{2}.err.txt" -f $Subject, $Backend, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}_{1}.txt" -f $Subject, $Backend))
"Armature Asset tool prototype: started PID $($p.Id), backend $Backend, working copy $Blendcopy. Log: $out"
if ($SelfCheck) {
    $null = $p.Handle; "$($p.Id)" | Set-Content $lock
    if (-not $p.WaitForExit(90000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $p.WaitForExit() }
    "exit code: $($p.ExitCode)"
    Remove-Item $lock
    "self-check finished"
}
