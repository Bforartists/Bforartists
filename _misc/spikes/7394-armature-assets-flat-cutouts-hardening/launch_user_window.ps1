# Rigging Kit prototype, flat rigs (#7394): starts ONE Bforartists window for you to try by hand, with the changed interface script swapped in for that window only.
#   .\launch_user_window.ps1 -Backend opengl|vulkan -Subject front|mesh|clothes|side|quadruped|onemesh|picture|onepiece|parents|wash|tilted|body3d|real1|real2|real3|real4
# -DryRun    only prints what would start: no copy, no folder, no Bforartists.
# -SelfCheck the window takes a screenshot and quits by itself; a watchdog stops exactly that PID after 60 s.
# It copies the blend to session\<subject>_<stamp>.blend (the originals are never opened), starts a separate Bforartists instance with its own settings folder
# (--factory-startup), enables the add-on from this folder (nothing is installed) and returns. It never stops or touches any other Bforartists or Blender process.
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [ValidateSet("front","mesh","clothes","side","quadruped","onemesh","picture","onepiece","parents","wash","tilted","body3d","real1","real2","real3","real4")][string]$Subject = "front", [switch]$DryRun, [switch]$SelfCheck)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
if (-not $DryRun -and -not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
$srcName = @{ front = "simple\flat_image.blend"; mesh = "simple\flat_mesh.blend"; clothes = "new\front_clothes.blend"; side = "new\side_walk.blend"; quadruped = "new\quadruped.blend"; onemesh = "new\one_mesh.blend"; picture = "new\one_picture.blend"; onepiece = "simple\flat_image_onepiece.blend"; parents = "hard\plane_empties.blend"; wash = "new\watercolour.blend"; tilted = "new\tilted_parented.blend"; body3d = "body3d.blend" }[$Subject]
# real1..4: real cutout characters (read-only input); the whole folder is copied, their pictures sit beside the blend
$real = @{ real1 = "real01"; real2 = "real02"; real3 = "real03"; real4 = "real10" }[$Subject]
$RealDir = if ($real) { Join-Path (Split-Path $Work -Parent) ("shared_input\cc0_cutouts\characters\" + $real) } else { $null }
$Src = if ($real) { Join-Path $RealDir ($real + ".blend") } else { Join-Path $Work ("blend\" + $srcName) }
if (-not (Test-Path -LiteralPath $Src)) { throw "subject file not found: $Src" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"
$Blendcopy = Join-Path $Sess ("{0}_{1}_{2}.blend" -f $Subject, $Backend, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work ("userres_user_" + $Backend)
$script = Join-Path $Work "tests\launch_user.py"
$a = @("--factory-startup","--gpu-backend",$Backend,"-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$Subject,$Logs)
if ($SelfCheck) { $a += "selfquit" }
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
if ($real) {
    $copyDir = Join-Path $Sess ("{0}_{1}_{2}" -f $Subject, $Backend, $stamp)
    Copy-Item -LiteralPath $RealDir -Destination $copyDir -Recurse
    Move-Item -LiteralPath (Join-Path $copyDir ($real + ".blend")) -Destination (Join-Path $copyDir ($Subject + ".blend"))
    $Blendcopy = Join-Path $copyDir ($Subject + ".blend")
    $argLine = ($a | ForEach-Object { if ($_ -like "*.blend") { $Blendcopy } else { $_ } } | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
} else { Copy-Item -LiteralPath $Src -Destination $Blendcopy }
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
"Rigging Kit prototype (flat rigs): started PID $($p.Id), backend $Backend, working copy $Blendcopy. Log: $out"
if ($SelfCheck) {
    if (-not $p.WaitForExit(60000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self-check finished"
}
