# make_zip.ps1 -- makes the release zip from dist\ (run build.bat first).
# Drops Python's cache folders (running the tests from dist\ leaves them, and they hold the full path of the PC they
# were made on), then refuses to zip if any file still holds a home-folder path or a login.
#   powershell -ExecutionPolicy Bypass -File tools\make_zip.ps1 <version> [<out folder>] [-Variant AI|Standalone] (Standalone: standalone.txt beside the app, no AI parts shown)
param([Parameter(Mandatory = $true)][string]$Version, [string]$OutDir, [ValidateSet("AI", "Standalone")][string]$Variant = "AI")  # 0.1.18: two downloads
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

$name = if ($Variant -eq "Standalone") { "PCVRPerformanceOptimizer-Standalone-$Version.zip" } else { "PCVRPerformanceOptimizer-AI-assisted-$Version.zip" }
$zip = Join-Path $OutDir $name
$marker = Join-Path $dist "standalone.txt"
if ($Variant -eq "Standalone") {
    "This copy of PCVR Performance Optimizer runs tours with no AI (runner\standalone.py). The AI-assisted download has both." | Set-Content -Encoding ascii $marker
} elseif (Test-Path $marker) { Remove-Item $marker -Force }
if (Test-Path $zip) { Remove-Item $zip -Confirm:$false }
# forward slashes inside the zip (Compress-Archive on Windows PowerShell writes backslashes; some unzip tools warn)
$pyzip = "import os,sys,zipfile`nd,z=sys.argv[1],sys.argv[2]`nwith zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:`n for b,_,fs in os.walk(d):`n  for n in sorted(fs):`n   full=os.path.join(b,n); f.write(full, os.path.relpath(full,d).replace(os.sep,'/'))"
& python -I -c $pyzip $dist $zip
if ($LASTEXITCODE -ne 0) { Write-Output "ZIP FAILED"; exit 1 }
if (Test-Path $marker) { Remove-Item $marker -Force }      # dist itself stays the AI-assisted app
Write-Output "ZIP OK: $zip ($((Get-Item $zip).Length) bytes, $((Get-ChildItem $dist -Recurse -File).Count) files)"
