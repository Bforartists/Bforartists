# T4: dry runs (nothing is started or written) and the PowerShell parser check
$Work = Split-Path -Parent $PSScriptRoot
$res = [ordered]@{}
$tokens = $null; $errors = $null
[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Work "launch_user_window.ps1"), [ref]$tokens, [ref]$errors) | Out-Null
$res["parser_errors"] = $errors.Count
$before = (Get-ChildItem -Recurse $Work | Measure-Object).Count
foreach ($b in "opengl","vulkan") { foreach ($s in "light","heavy","sculpt") {
    $o = & (Join-Path $Work "launch_user_window.ps1") -Backend $b -Subject $s -DryRun
    $res["$b/$s"] = (($o -join " ") -replace [regex]::Escape($Work), "<work>" -replace [regex]::Escape($env:BFORARTISTS), "<bforartists>")
    Write-Output ("DRYRUN {0} {1}: {2}" -f $b, $s, ($o -join " | "))
} }
$o = & (Join-Path $Work "launch_user_window.ps1") -Backend vulkan -Subject light -WithRig -DryRun
Write-Output ("DRYRUN vulkan light -WithRig: " + ($o -join " | "))
$after = (Get-ChildItem -Recurse $Work | Measure-Object).Count
$res["files_before"] = $before; $res["files_after"] = $after
Write-Output ("T4: parser errors {0}, files before/after dry runs {1}/{2}" -f $errors.Count, $before, $after)
$res | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $Work "results\t4_launcher_dryrun.json")
