# Quick Bendy Bone prototype (#7292): starts ONE Bforartists window for you to try by hand.
#   .\launch_user_window.ps1 -File tentacle    (1.5 m tentacle mesh, 6 plain bones, automatic weights)
#   .\launch_user_window.ps1 -File tail        (fluffy tail, 5 bones)
#   .\launch_user_window.ps1 -File snake       (coiled snake, 14 bones)
#   .\launch_user_window.ps1 -File arms        (a mirrored pair of arms, X-mirror on: select the left arm, the right one follows)
#   .\launch_user_window.ps1 -File s12         (an S-curved 12-bone chain with a tube)   also: straight6, branch
#   .\launch_user_window.ps1 -File <path.blend>  any file of your own
# -DryRun    only prints what would start: no copy, no folder, no Bforartists.
# -SelfTestSeconds N   check the launcher without a person: the window waits N seconds after the file is ready, writes a status file
#            (logs\launcher_selftest_<file>.json), takes a screenshot (screens\launcher_<file>.png) and quits by itself. A watchdog stops
#            exactly the process this script started if it is still there N + 45 seconds after the start. Without it the window stays open.
# It copies the file to session\<stamp>.blend (the original is never opened), starts a separate Bforartists instance with its own settings folder
# (--factory-startup), loads the add-on from this folder (nothing is installed) and returns. No event simulation, no time limit, no watchdog
# (those exist only with -SelfTestSeconds). No splash screen: the settings folder gets a userpref.blend on first use, and Bforartists shows
# the splash over a file that is loaded on the command line only when no userpref.blend exists.
# It never stops or touches any other Bforartists or Blender process. Close the window yourself when you are done.
param([string]$File = "tentacle", [switch]$DryRun, [int]$SelfTestSeconds = 0)
$ErrorActionPreference = "Stop"
$Work = $PSScriptRoot
$exe = if ($env:DROP_BFA_EXE) { $env:DROP_BFA_EXE } else { "$env:BFORARTISTS" }
if (-not $DryRun -and -not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
$named = @{ tentacle = "tentacle.blend"; tail = "tail.blend"; snake = "snake.blend"; arms = "arms.blend"; s12 = "s12.blend"; straight6 = "straight6.blend"; branch = "branch.blend" }
if ($named.ContainsKey($File)) { $Src = Join-Path $Work ("blend\" + $named[$File]); $tag = $File }
else { $Src = $File; $tag = "custom" }
if (-not (Test-Path -LiteralPath $Src)) { throw "file not found: $Src" }
if (-not (Test-Path -LiteralPath (Join-Path $Work "bfa_quick_bendy\__init__.py"))) { throw "add-on folder bfa_quick_bendy missing next to this script" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"
$Blendcopy = Join-Path $Sess ("{0}_{1}.blend" -f $tag, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$UserRes = Join-Path $Work "userres_user"
$script = Join-Path $Work "tests\launch_user.py"
$Shots = Join-Path $Work "screens"
$StatusFile = Join-Path $Logs ("launcher_selftest_{0}.json" -f $tag)
$ShotFile = Join-Path $Shots ("launcher_{0}.png" -f $tag)
$a = @("--factory-startup","-p","80","60","1500","900",$Blendcopy,"--python",$script,"--",$tag,$Logs)
if ($SelfTestSeconds -gt 0) { $a += @("$SelfTestSeconds", $StatusFile, $ShotFile) }
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "settings folder: $UserRes"; return }
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes, $Shots | Out-Null
if (Test-Path $StatusFile) { Remove-Item -LiteralPath $StatusFile }
Copy-Item -LiteralPath $Src -Destination $Blendcopy
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE"
$envOld = @{}; foreach ($n in $envNames) { $envOld[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes
    $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    # first start with a fresh settings folder: write the settings once in the background so the first-run splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $tag, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $tag, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }
}
"Quick Bendy Bone prototype: started PID $($p.Id), working copy $Blendcopy. Log: $out"
if ($SelfTestSeconds -gt 0) {
    # self-test: wait for the window to quit by itself; stop exactly this PID when it does not
    if (-not $p.WaitForExit(($SelfTestSeconds + 45) * 1000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force; $p.WaitForExit(5000) | Out-Null }
    if (Test-Path $StatusFile) { "self-test status: $StatusFile"; Get-Content -LiteralPath $StatusFile -Raw } else { "self-test: NO status file written (exit code $($p.ExitCode)); see $out and $err" }
}
