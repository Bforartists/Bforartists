# Review R7: parser check of the launcher, then its dry runs (nothing is started, nothing is written by the launcher).
$f = Join-Path (Split-Path $PSScriptRoot -Parent | Split-Path -Parent) "launch_user_window.ps1"
$tokens = $null; $errs = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$tokens, [ref]$errs)
"PARSE errors: $($errs.Count) tokens: $($tokens.Count)"
$errs | ForEach-Object { "PARSE ERROR: " + $_.Message }
$sess = Join-Path (Split-Path $f -Parent) "session"
"session folder exists before: $(Test-Path $sess)"
foreach ($a in @(@("-DryRun"), @("-DryRun","-Plain"), @("-DryRun","-File","zero"), @("-DryRun","-Plain","-File","zero"))) {
  "--- launcher " + ($a -join " ")
  & powershell -NoProfile -ExecutionPolicy Bypass -File $f @a
  "exit $LASTEXITCODE"
}
"session folder exists after: $(Test-Path $sess)"
