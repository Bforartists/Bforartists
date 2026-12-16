# Drop-a-part research prototype (#7178): starts ONE Bforartists window for you to try by hand.
#   .\launch_user_window.ps1 -Backend opengl -Subject light
#   .\launch_user_window.ps1 -Backend vulkan -Subject heavy -WithRig
#   .\launch_user_window.ps1 -Subject sculpt          (the two arm sculpt meshes; "Follow limb axis" is switched on)
# -WithRig   also adds the arm rig's armature with a socket bone (spine_3, bfa_rig_socket = limb_root) at the left shoulder (light/heavy only).
# -DryRun    only prints what would start: no copy, no folder, no Bforartists.
# What it does: copies the blend to session\<stamp>.blend (the originals are never opened), starts a separate Bforartists
# instance with its own settings folder (--factory-startup), loads the module with --python, and returns. No watchdog;
# it never stops or touches any other Bforartists or Blender process. Close the window yourself when you are done.
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [ValidateSet("light","heavy","sculpt")][string]$Subject = "light", [switch]$WithRig, [switch]$DryRun)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
if (-not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
$srcName = @{ light = "mesh__biped_light.blend"; heavy = "mesh__biped_heavy.blend"; sculpt = "Arm-Sculpt-CC0.blend" }[$Subject]
$Src = Join-Path $Work ("blend\" + $srcName)
if (-not (Test-Path -LiteralPath $Src)) { throw "subject file not found: $Src" }
if (-not (Test-Path -LiteralPath (Join-Path $Work "assets\rig_parts.blend"))) { throw "assets\rig_parts.blend missing: run run_all.sh first" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"
$Blendcopy = Join-Path $Sess ("{0}_{1}_{2}.blend" -f $Subject, $Backend, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work ("userres_user_" + $Backend)
$script = Join-Path $Work "code\launch_user.py"
$rig = if ($WithRig) { "1" } else { "0" }
$a = @("--factory-startup","--gpu-backend",$Backend,"-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$Subject,$rig,$Logs)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
Copy-Item -LiteralPath $Src -Destination $Blendcopy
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
"Drop-a-part prototype: started PID $($p.Id), backend $Backend, working copy $Blendcopy. Log: $out"
