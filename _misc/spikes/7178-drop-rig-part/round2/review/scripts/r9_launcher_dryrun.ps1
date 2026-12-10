# R9: launcher parser check and -DryRun for both backends, all subjects, with and without -WithRig. Starts nothing.
$ErrorActionPreference = "Continue"
$RV = Split-Path -Parent $PSScriptRoot
$Work = Split-Path -Parent $RV
$ps1 = Join-Path $Work "launch_user_window.ps1"
$tokens = $null; $errs = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($ps1, [ref]$tokens, [ref]$errs)
$before = (Get-ChildItem -Recurse -File $Work | Where-Object { $_.FullName -notlike "$RV*" }).Count
$rows = @()
foreach ($b in "opengl","vulkan") {
  foreach ($s in "light","heavy","apose","sculpt") {
    foreach ($r in $false,$true) {
      try {
        if ($r) { $o = & $ps1 -Backend $b -Subject $s -WithRig -DryRun 2>&1 } else { $o = & $ps1 -Backend $b -Subject $s -DryRun 2>&1 }
        $txt = ($o | Out-String)
        $rows += [pscustomobject]@{backend=$b; subject=$s; withrig=$r; ok=$true; has_backend=($txt -match "--gpu-backend $b"); has_subject=($txt -match "-- $s"); rig_flag=($txt -match " $s 1 "); uses_torso=($txt -match "torso_socket"); out=($txt.Trim() -replace [regex]::Escape($Work), "<work>")}
      } catch {
        $rows += [pscustomobject]@{backend=$b; subject=$s; withrig=$r; ok=$false; out=($_.Exception.Message -replace [regex]::Escape($Work), "<work>")}
      }
    }
  }
}
$bad = $null
try { $bad = & $ps1 -Backend metal -Subject light -DryRun 2>&1 | Out-String } catch { $bad = "refused: " + $_.Exception.Message.Substring(0, [Math]::Min(120, $_.Exception.Message.Length)) }
$after = (Get-ChildItem -Recurse -File $Work | Where-Object { $_.FullName -notlike "$RV*" }).Count
$res = [pscustomobject]@{parser_errors=$errs.Count; files_before=$before; files_after=$after; runs=$rows; bad_backend=$bad}
$res | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 (Join-Path $RV "results\r9_launcher.json")
"parser errors: $($errs.Count); files before/after: $before/$after"
$rows | ForEach-Object { "{0} {1} rig={2} ok={3} backend={4} subject={5} rigflag={6} torso={7}" -f $_.backend, $_.subject, $_.withrig, $_.ok, $_.has_backend, $_.has_subject, $_.rig_flag, $_.uses_torso }
"bad backend: $bad"
