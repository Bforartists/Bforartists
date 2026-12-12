# Arm rig with no script in the file (#7179): starts ONE window for you to try by hand.
#   .\launch_user_window.ps1                 Bforartists with the arm rig and the generic rig operators (buttons in the sidebar, tab Rig)
#   .\launch_user_window.ps1 -Plain          plain Blender 5.4 daily with the same file and NO operators module: the buttons are absent,
#                                            the IK/FK slider and the parent dropdown still work from the Bone > Custom Properties panel
#   .\launch_user_window.ps1 -File zero      the variant without the three-space parent switch and without drivers (3 influences by hand)
#   .\launch_user_window.ps1 -DryRun         prints what would start, writes and starts nothing
# It copies the .blend to a working copy in session\ (the original is never opened), uses its own settings folder, starts with
# --factory-startup and script auto-run OFF (-Y), restores the caller's environment, has no watchdog and never touches another process.
param([ValidateSet("arm","zero")][string]$File = "arm", [switch]$Plain, [switch]$DryRun)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$bfaExe = if ($env:RIG7179_BFA_EXE) { $env:RIG7179_BFA_EXE } else { "$env:BFORARTISTS" }
$blExe = if ($env:RIG7179_BLENDER_EXE) { $env:RIG7179_BLENDER_EXE } else { "$env:BLENDER" }
$exe = if ($Plain) { $blExe } else { $bfaExe }
if (-not (Test-Path $exe)) { throw "program not found: $exe" }
$srcName = if ($File -eq "zero") { "arm_noscript_zero.blend" } else { "arm_noscript.blend" }
$Src = Join-Path $Work ("blend\" + $srcName)
if (-not (Test-Path -LiteralPath $Src)) { throw "rig file not found: $Src" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Tag = if ($Plain) { "plain" } else { "bfa" }
$Sess = Join-Path $Work "session"; $Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$resName = if ($Plain) { "userres_user_plain" } else { "userres_user" }
$UserRes = Join-Path $Work $resName
$Blendcopy = Join-Path $Sess ("{0}_{1}_{2}.blend" -f $File, $Tag, $stamp)
$script = Join-Path $Work "code\launch_user.py"
$mode = if ($Plain) { "plain" } else { "ops" }
$a = @("-Y","--factory-startup","-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$mode)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }   # nothing is written in a dry run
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
    $out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $Tag, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $Tag, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}.txt" -f $Tag))
"Started PID $($p.Id) ($Tag), working copy $Blendcopy. Close the window yourself when you are done."
