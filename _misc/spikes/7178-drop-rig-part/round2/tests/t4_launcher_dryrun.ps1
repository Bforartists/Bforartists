# T4: dry runs (nothing is started or written) and the PowerShell parser check
$Work = Split-Path -Parent $PSScriptRoot
$res = [ordered]@{}
$tokens = $null; $errors = $null
[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Work "launch_user_window.ps1"), [ref]$tokens, [ref]$errors) | Out-Null
$res["parser_errors"] = $errors.Count
$before = (Get-ChildItem -Recurse $Work | Measure-Object).Count
foreach ($b in "opengl","vulkan") { foreach ($s in "light","heavy","apose","sculpt") {
    $o = & (Join-Path $Work "launch_user_window.ps1") -Backend $b -Subject $s -DryRun
    $res["$b/$s"] = (($o -join " ") -replace [regex]::Escape($Work), "<work>" -replace [regex]::Escape($env:BFORARTISTS), "<bforartists>")
    Write-Output ("DRYRUN {0} {1}: ok" -f $b, $s)
} }
foreach ($b in "opengl","vulkan") {
    $o = & (Join-Path $Work "launch_user_window.ps1") -Backend $b -Subject light -WithRig -DryRun
    $res["$b/light/WithRig"] = (($o -join " ") -replace [regex]::Escape($Work), "<work>" -replace [regex]::Escape($env:BFORARTISTS), "<bforartists>")
    Write-Output ("DRYRUN {0} light -WithRig: ok" -f $b)
}
$bad = $false
try { & (Join-Path $Work "launch_user_window.ps1") -Subject sculpt -WithRig -DryRun | Out-Null } catch { $bad = $true }
$res["withrig_with_sculpt_refused"] = $bad
$after = (Get-ChildItem -Recurse $Work | Measure-Object).Count
$res["files_before"] = $before; $res["files_after"] = $after
Write-Output ("T4: parser errors {0}, files before/after dry runs {1}/{2}, -WithRig with sculpt refused: {3}" -f $errors.Count, $before, $after, $bad)
New-Item -ItemType Directory -Force -Path (Join-Path $Work "results") | Out-Null
$res | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $Work "results\t4_launcher_dryrun.json")
