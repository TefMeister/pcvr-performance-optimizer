# downloads_test.ps1 -- the two downloads (OPT-050; F-396, F-397): the Standalone zip carries standalone.txt, its own
# README and none of the AI-only files; the AI-assisted zip carries neither the marker nor the Standalone README; the
# installer, pointed at a scratch folder, keeps the marker for a Standalone install and takes it away when the
# AI-assisted one is installed over it. Run build.bat first. Exit 0 = pass.
#   powershell -ExecutionPolicy Bypass -File tests\downloads_test.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$fails = 0
function Check($ok, $what) { if ($ok) { Write-Output "  ok    $what" } else { Write-Output "FAIL: $what"; $script:fails++ } }
$t = Join-Path ([IO.Path]::GetTempPath()) ("pcvr-downloads-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force $t | Out-Null
foreach ($v in "AI", "Standalone") { & powershell -ExecutionPolicy Bypass -File "$root\tools\make_zip.ps1" "9.9.9" $t -Variant $v | Out-Null }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$sa = Join-Path $t "sa"; $ai = Join-Path $t "ai"
[IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $t "PCVRPerformanceOptimizer-Standalone-9.9.9.zip"), $sa)
[IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $t "PCVRPerformanceOptimizer-AI-assisted-9.9.9.zip"), $ai)
Check ((Test-Path "$sa\standalone.txt") -and -not (Test-Path "$ai\standalone.txt")) "only the Standalone zip carries the marker"
Check ((Get-Content "$sa\README.md" -TotalCount 1) -match "Standalone") "the Standalone zip has its own README"
Check (-not (Test-Path "$sa\AGENTS.md") -and -not (Test-Path "$sa\job") -and -not (Test-Path "$sa\runner\agents.json") -and -not (Test-Path "$sa\toolbox\learn.py")) "the Standalone zip leaves the AI-only files out"
Check ((Test-Path "$sa\runner\standalone.py") -and (Test-Path "$sa\runner\run.py")) "it keeps the no-AI runner and Stop / Undo"
Check ((Test-Path "$ai\AGENTS.md") -and -not (Test-Path "$ai\README-standalone.md")) "the AI-assisted zip: AGENTS.md, no Standalone README"
Check (-not (Test-Path "$root\dist\standalone.txt")) "the app folder itself never gets the marker"
$env:OPTIMIZER_INSTALL_TO = Join-Path $t "installed"
& powershell -ExecutionPolicy Bypass -File "$sa\install.ps1" -From $sa | Out-Null
Check (Test-Path "$env:OPTIMIZER_INSTALL_TO\standalone.txt") "installing the Standalone download keeps it Standalone (F-396)"
& powershell -ExecutionPolicy Bypass -File "$ai\install.ps1" -From $ai | Out-Null
Check (-not (Test-Path "$env:OPTIMIZER_INSTALL_TO\standalone.txt")) "installing the AI-assisted one over it takes the marker away"
Remove-Item Env:OPTIMIZER_INSTALL_TO
Remove-Item -Recurse -Force $t
if ($fails) { Write-Output "downloads_test: $fails FAILED"; exit 1 } else { Write-Output "downloads_test: all passed"; exit 0 }
