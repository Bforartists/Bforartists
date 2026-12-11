# Motion View research prototype: starts ONE Bforartists window for you to try by hand.
#   .\launch_motion_view.ps1 -Scene walk        the plain biped with a walk cycle, a bouncing ball and an animated camera (default)
#   .\launch_motion_view.ps1 -Scene tentacle    the tentacle wall scene (12 connected bones)
#   .\launch_motion_view.ps1 -Scene rigify      the Rigify biped with a keyed arm swing
#   .\launch_motion_view.ps1 -Blend <file.blend>    any other file (a copy is made; ghosts and paths work on the active armature)
#   -Handles gizmo|tool   gizmo (default): the path handles work with any tool. tool: only with the Motion Path tool (set as the active tool)
#   -Bforartists <folder>   the Bforartists build folder (it holds bin\bforartists.exe); default: $env:BFORARTISTS
#   -DryRun   only prints what would start (no copy, no folder, no Bforartists)
# v3: also writes logs\events_<time>.jsonl (one JSON line per press, gesture, refusal, setting change, path change, error) for the next diagnosis.
# v2: nothing is pinned; the hips (walk) are selected so one path with tangent handles shows. Select the Ball in Object Mode for its curve handles.
# What it does: copies the scene to a fresh working copy in session\ (the originals are never opened), starts a separate Bforartists instance
# with its own settings folder (--factory-startup), loads the add-on code from code\ with --python, and returns. No time limit, no watchdog; it
# never stops or touches any other Bforartists or Blender process. Close the window yourself when you are done.
# The Bforartists to use: the -Bforartists parameter (build folder), else $env:BFORARTISTS. One of the two is required.
param([ValidateSet("walk","tentacle","rigify","")][string]$Scene = "", [string]$Blend = "", [ValidateSet("gizmo","tool")][string]$Handles = "gizmo", [string]$Bforartists = "", [switch]$DryRun)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$root = if ($Bforartists) { $Bforartists } else { $env:BFORARTISTS }
if (-not $root) { throw "Bforartists build folder not given (use -Bforartists <folder> or set `$env:BFORARTISTS)" }
$exe = Join-Path $root "bin\bforartists.exe"
if (-not (Test-Path $exe)) { throw "Bforartists not found: $exe (use -Bforartists <folder> or set `$env:BFORARTISTS)" }
if ($Scene -ne "" -and $Blend -ne "") { throw "use either -Scene or -Blend, not both" }
if ($Scene -eq "" -and $Blend -eq "") { $Scene = "walk" }
if ($Scene -ne "") {
    $Kind = $Scene
    $Src = switch ($Scene) { "walk" { Join-Path $Work "scenes\biped_walk.blend" } "tentacle" { Join-Path $Work "scenes\tentacle_wall.blend" } "rigify" { Join-Path $Work "scenes\rigify_arm_swing.blend" } }
    $Tag = $Scene
} else {
    if (-not (Test-Path -LiteralPath $Blend)) { throw "blend file not found: $Blend" }
    $Kind = "custom"; $Src = (Resolve-Path -LiteralPath $Blend).Path
    $Tag = "custom_" + ([System.IO.Path]::GetFileNameWithoutExtension($Src) -replace '[^A-Za-z0-9_-]', '_')
}
if (-not (Test-Path -LiteralPath $Src)) { throw "scene file not found: $Src" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"; $Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work "userres_motionview"                                  # own settings folder
$Blendcopy = Join-Path $Sess ("{0}_{1}.blend" -f $Tag, $stamp)
$script = Join-Path $Work "code\launch_motion_view_user.py"
$a = @("--factory-startup","-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$Kind,$Logs,$Handles)
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
Copy-Item -LiteralPath $Src -Destination $Blendcopy
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE"
$envOld = @{}; foreach ($n in $envNames) { $envOld[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes
    $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    # first start with a fresh settings folder: write the settings once in the background so the first-run "Quick Setup" splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $Tag, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $Tag, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}.txt" -f $Tag))
"Motion View research prototype: started PID $($p.Id), working copy $Blendcopy"
