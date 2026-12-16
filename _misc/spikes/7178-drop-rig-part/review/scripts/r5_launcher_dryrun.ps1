# R5: parser check and -DryRun of the launcher for both backends, all subjects, with and without -WithRig.
# Nothing is started; the work folder's file count is compared before and after.
param([string]$Out)
$Review = Split-Path -Parent $PSScriptRoot
$Work = Split-Path -Parent $Review
$Launcher = Join-Path $Work "launch_user_window.ps1"
$res = [ordered]@{}
$tokens = $null; $errors = $null
[System.Management.Automation.Language.Parser]::ParseFile($Launcher, [ref]$tokens, [ref]$errors) | Out-Null
$res["parser_errors"] = @($errors).Count
$res["powershell_version"] = $PSVersionTable.PSVersion.ToString()
$before = @(Get-ChildItem -Recurse -Force (Join-Path $Work "session") -ErrorAction SilentlyContinue).Count
$beforeAll = @(Get-ChildItem -Recurse -Force $Work -Exclude review | Where-Object { $_.FullName -notlike "*\review\*" }).Count
foreach ($b in "opengl", "vulkan") {
  foreach ($s in "light", "heavy", "sculpt") {
    foreach ($w in $false, $true) {
      $o = if ($w) { & $Launcher -Backend $b -Subject $s -WithRig -DryRun } else { & $Launcher -Backend $b -Subject $s -DryRun }
      $line = ($o -join " | ")
      $key = "{0}/{1}/rig={2}" -f $b, $s, $w
      $res[$key] = [ordered]@{
        has_gpu_backend = ($line -match ("--gpu-backend " + $b));
        has_factory_startup = ($line -match "--factory-startup");
        rig_arg = if ($line -match ("-- " + $s + " (\d)")) { $Matches[1] } else { "?" };
        mentions_sibling_file = ($line -match "arm_noscript")
      }
    }
  }
}
$bad = $null
try { & $Launcher -Backend metal -Subject light -DryRun | Out-Null; $bad = "accepted" } catch { $bad = "rejected" }
$res["invalid_backend"] = $bad
$after = @(Get-ChildItem -Recurse -Force (Join-Path $Work "session") -ErrorAction SilentlyContinue).Count
$afterAll = @(Get-ChildItem -Recurse -Force $Work -Exclude review | Where-Object { $_.FullName -notlike "*\review\*" }).Count
$res["session_files_before_after"] = "$before/$after"
$res["work_files_outside_review_before_after"] = "$beforeAll/$afterAll"
$res | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 $Out
"R5 parser errors $(@($errors).Count); session files $before/$after; work files $beforeAll/$afterAll; invalid backend $bad"
