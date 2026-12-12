# make_zip.ps1 -- makes a release zip from dist\ (run build.bat first).
# Drops Python's cache folders (running the tests from dist\ leaves them, and they hold the full path of the PC they
# were made on), then refuses to zip if any file still holds a home-folder path or a login.
#   powershell -ExecutionPolicy Bypass -File tools\make_zip.ps1 <version> [<out folder>] [-Variant AI|Standalone]
# Two downloads (0.1.18, OPT-050; F-397 0.1.19): each is built in a copy of dist, so dist itself never changes.
#   AI:         the whole app (README.md; README-standalone.md left out).
#   Standalone: the same app with standalone.txt beside it (its window runs tours with no AI), README-standalone.md as
#               its README.md, and without the AI-only files (AGENTS.md, job\, runner\agents.json,
#               runner\connectors.json, toolbox\learn.py).
param([Parameter(Mandatory = $true)][string]$Version, [string]$OutDir, [ValidateSet("AI", "Standalone")][string]$Variant = "AI")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
if (-not (Test-Path $dist)) { Write-Output "no dist folder: run build.bat first"; exit 1 }
if (-not $OutDir) { $OutDir = Split-Path -Parent $root }

Get-ChildItem $dist -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force -Confirm:$false
Get-ChildItem $dist -Recurse -File -Include *.pyc | Remove-Item -Force -Confirm:$false

$patterns = @('[A-Za-z]:[\\/]+Users[\\/]+', '/home/', [regex]::Escape($env:USERNAME))
$hits = Get-ChildItem $dist -Recurse -File | Select-String -Pattern $patterns
if ($hits) {
    Write-Output "REFUSED: these files hold a home-folder path or the login:"
    $hits | ForEach-Object { "  " + $_.Path.Substring($dist.Length + 1) + ":" + $_.LineNumber }
    exit 1
}

$stage = Join-Path ([IO.Path]::GetTempPath()) ("pcvr-zip-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
Copy-Item -Recurse $dist $stage
Remove-Item -Force (Join-Path $stage "standalone.txt") -ErrorAction SilentlyContinue
if ($Variant -eq "Standalone") {
    $name = "PCVRPerformanceOptimizer-Standalone-$Version.zip"
    "This copy of PCVR Performance Optimizer runs tours with no AI (runner\standalone.py). The AI-assisted download has both." |
        Set-Content -Encoding ascii (Join-Path $stage "standalone.txt")
    Move-Item -Force (Join-Path $stage "README-standalone.md") (Join-Path $stage "README.md")
    foreach ($x in "AGENTS.md", "job", "runner\agents.json", "runner\connectors.json", "toolbox\learn.py") {
        $p = Join-Path $stage $x
        if (Test-Path $p) { Remove-Item -Recurse -Force $p }
    }
} else {
    $name = "PCVRPerformanceOptimizer-AI-assisted-$Version.zip"
    Remove-Item -Force (Join-Path $stage "README-standalone.md") -ErrorAction SilentlyContinue
}
$zip = Join-Path $OutDir $name
if (Test-Path $zip) { Remove-Item $zip -Confirm:$false }
# forward slashes inside the zip (Compress-Archive on Windows PowerShell writes backslashes; some unzip tools warn)
$pyzip = "import os,sys,zipfile`nd,z=sys.argv[1],sys.argv[2]`nwith zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:`n for b,_,fs in os.walk(d):`n  for n in sorted(fs):`n   full=os.path.join(b,n); f.write(full, os.path.relpath(full,d).replace(os.sep,'/'))"
& python -I -c $pyzip $stage $zip
$code = $LASTEXITCODE
$count = (Get-ChildItem $stage -Recurse -File).Count
Remove-Item -Recurse -Force $stage
if ($code -ne 0) { Write-Output "ZIP FAILED"; exit 1 }
Write-Output "ZIP OK: $zip ($((Get-Item $zip).Length) bytes, $count files)"
