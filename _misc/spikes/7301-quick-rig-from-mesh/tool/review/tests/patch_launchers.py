"""patch_launchers.py - review patch of the two PowerShell launchers in the patched copy (plain python, run once)."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'launch_user_window.ps1'); s = open(p, encoding='utf-8', newline='').read()
old = '$Stage1 = Split-Path -Parent $Work\n'
new = '''# Review patch: the meshes and the Quick Bendy Bone add-on are found by walking up from this folder (the launcher also works from a copy of the folder)
function Find-Up([string]$from, [string]$rel) { $d = $from; while ($d) { if (Test-Path -LiteralPath (Join-Path $d $rel)) { return $d }; $d = Split-Path -Parent $d }; return $null }
$Stage1 = Find-Up $Work "meshes\\out"
if (-not $Stage1) { throw "folder meshes\\out not found above $Work" }
'''
assert old in s; s = s.replace(old, new)
old = '$BendyDir = Join-Path $Work "code_ref"            # contains bfa_quick_bendy\\ (a copy of the sister prototype)\n'
new = '''# Review patch: the CURRENT Quick Bendy Bone add-on of the sister prototype (7292_bendy\\bfa_quick_bendy, the reviewed one), not the older copy in code_ref\\
$BendyRoot = Find-Up $Work "7292_bendy\\bfa_quick_bendy"
if (-not $BendyRoot) { throw "7292_bendy\\bfa_quick_bendy not found above $Work" }
$BendyDir = Join-Path $BendyRoot "7292_bendy"     # contains bfa_quick_bendy\\
'''
assert old in s, 'bendy'; s = s.replace(old, new)
open(p, 'w', encoding='utf-8', newline='').write(s)
p = os.path.join(D, 'launch_puppet.ps1'); s = open(p, encoding='utf-8', newline='').read()
old = 'param([ValidateSet("", "duck", "tree", "teddy", "octopus", "tentacle")][string]$Rig = "", [string]$Blend = "", [string]$Armature = "", [switch]$DryRun)'
new = '''#   Review patch: -SelfTestSeconds N is passed to the Puppet Pose launcher (its own test flag: the window takes a screenshot and quits after N seconds).
param([ValidateSet("", "duck", "tree", "teddy", "octopus", "tentacle")][string]$Rig = "", [string]$Blend = "", [string]$Armature = "", [switch]$DryRun, [double]$SelfTestSeconds = 0)'''
assert old in s; s = s.replace(old, new)
old = 'if ($DryRun) { $p2["DryRun"] = $true }'
new = 'if ($DryRun) { $p2["DryRun"] = $true }\nif ($SelfTestSeconds -gt 0) { $p2["SelfTestSeconds"] = $SelfTestSeconds }'
assert old in s; s = s.replace(old, new)
open(p, 'w', encoding='utf-8', newline='').write(s)
print('patched')
