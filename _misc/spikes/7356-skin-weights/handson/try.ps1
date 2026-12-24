# Weights Test (issue #7356): start Bforartists in its own window with the test tab.
# Uses a private settings folder, so your own settings are never read or changed. Saves nothing.
#   .\try.ps1                    clean biped
#   .\try.ps1 -Case hand_closed  another test character
#   .\try.ps1 -List              the test characters
#   .\try.ps1 -File me.blend     your own file
# Needs $env:BFORARTISTS (the executable, or -Exe) and, for the test characters, $env:SKIN_RIGS.
param(
    [string]$Case = "biped_light",
    [switch]$List,
    [string]$File = "",
    [string]$Exe = $env:BFORARTISTS,
    [string]$Drive = ""          # used by the window test only
)

$here = $PSScriptRoot
$cases = Get-Content -Raw -Encoding UTF8 (Join-Path $here "test_cases.json") | ConvertFrom-Json
if ($List) {
    $cases | ForEach-Object { "{0,-26} {1}" -f $_.case, $_.label }
    return
}
if (-not $File -and -not ($cases | Where-Object { $_.case -eq $Case })) {
    Write-Error "Unknown case '$Case'. Run .\try.ps1 -List"
    return
}

if (-not $Exe -or -not (Test-Path $Exe)) {
    Write-Error "Set `$env:BFORARTISTS to bforartists.exe, or pass -Exe <path>"
    return
}
# Settings and temporary files stay out of the source tree.
$work = if ($env:SKIN_WORK) { $env:SKIN_WORK } else { Join-Path $env:TEMP "skin_weights_7356" }
foreach ($d in "userres", "tmp") { New-Item -ItemType Directory -Force (Join-Path $work $d) | Out-Null }

$old = @{}
foreach ($n in "BLENDER_USER_RESOURCES", "TEMP", "TMP", "PYTHONDONTWRITEBYTECODE", "WTEST_CASE", "WTEST_FILE", "WTEST_DRIVE") {
    $old[$n] = [Environment]::GetEnvironmentVariable($n)
}
try {
    $env:BLENDER_USER_RESOURCES = Join-Path $work "userres"
    $env:TEMP = Join-Path $work "tmp"
    $env:TMP = $env:TEMP
    $env:PYTHONDONTWRITEBYTECODE = "1"
    $env:WTEST_CASE = $Case
    $env:WTEST_FILE = $File
    $env:WTEST_DRIVE = $Drive

    $arguments = @("--factory-startup", "--disable-autoexec")
    if ($File) { $arguments += "`"$((Resolve-Path $File).Path)`"" }
    if ($Drive) { $arguments += @("--window-geometry", "60", "60", "1500", "950", "--no-window-focus", "--enable-event-simulate") }
    $arguments += @("--python", "`"$(Join-Path $here 'launch.py')`"")

    $log = Join-Path $work "tmp\window_log.txt"
    if ($Drive) {
        $p = Start-Process -FilePath $Exe -ArgumentList $arguments -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    } else {
        $p = Start-Process -FilePath $Exe -ArgumentList $arguments -PassThru
    }
    "Started Bforartists, process id $($p.Id). A console window belongs to it: errors show there."
}
finally {
    foreach ($n in $old.Keys) { [Environment]::SetEnvironmentVariable($n, $old[$n]) }
}
