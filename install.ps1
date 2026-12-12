# install.ps1 -- installs PCVR Performance Optimizer for this Windows user: copies the app to %LOCALAPPDATA%\Programs\TheOptimizer,
# fetches the menu helpers (Menu-o-matiC, State-o-matiC) when Lanes is not on this PC, builds the frame meter when it is
# not built yet and Visual Studio Build Tools are here, and puts an icon on the desktop. No administrator rights needed.
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-From <folder with the built app>]
param([string]$From = "")
$ErrorActionPreference = "Stop"
# 0.1.3 (Workshop stranger test 2026-12-12): "Run with PowerShell" closed the window the moment the script ended, so
# a newcomer never read "Installed to ..." or why it failed. Started from Explorer, it now waits for Enter at the end.
function Finish([int]$code) {
    try {
        $parent = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
        if ((Get-Process -Id $parent -ErrorAction SilentlyContinue).Name -eq "explorer") { Read-Host "Press Enter to close" | Out-Null }
    } catch { }
    exit $code
}
# the helpers come from one fixed Lanes release, so an install never changes under you
$HelpersTag = "v0.121.0"
$HelperFiles = @("menu_o_matic.py", "mom_expect.py", "mom_known.py", "mom_record.py", "mom_route.py", "mom_run.py",
                 "mom_state.py", "mom_steps.py", "mom_window.py", "move_o_matic.py", "state_o_matic.py", "README.md")

# F-045 (2026-11-21): run from the source folder, a change made since the last build.bat was not installed; build first
$build = Join-Path $PSScriptRoot "build.bat"
$built = Join-Path $PSScriptRoot "dist\TheOptimizer.exe"
if ($From -eq "" -and (Test-Path $build) -and (Test-Path (Join-Path $PSScriptRoot "app"))) {
    $stamp = if (Test-Path $built) { (Get-Item $built).LastWriteTime } else { [datetime]::MinValue }
    $newer = Get-ChildItem -Recurse -File (Join-Path $PSScriptRoot "app"), (Join-Path $PSScriptRoot "engine"), (Join-Path $PSScriptRoot "toolbox"), (Join-Path $PSScriptRoot "runner"), (Join-Path $PSScriptRoot "job"), (Join-Path $PSScriptRoot "packs") -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "__pycache__" -and $_.LastWriteTime -gt $stamp } | Select-Object -First 1
    if ($newer) {
        Write-Output "The source is newer than the last build ($($newer.Name)): building first."
        & cmd /c "`"$build`""
        if ($LASTEXITCODE -ne 0) { Write-Output "The build failed: nothing was installed."; Finish 1 }
    }
}
if ($From -eq "") { $From = if (Test-Path (Join-Path $PSScriptRoot "dist\TheOptimizer.exe")) { Join-Path $PSScriptRoot "dist" } else { $PSScriptRoot } }
if (-not (Test-Path (Join-Path $From "TheOptimizer.exe"))) { Write-Output "TheOptimizer.exe is not in $From (run build.bat first)"; Finish 1 }

# 1. Python 3.12 or newer (PCVR Performance Optimizer needs nothing else installed for it)
$py = (Get-Command python -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch "WindowsApps" } | Select-Object -First 1)
if (-not $py) {
    $hint = if (Get-Command py -ErrorAction SilentlyContinue) { " Python is installed but not on PATH: run its installer again, choose Modify, and tick 'Add Python to environment variables'." } else { "" }
    Write-Output "Python was not found on PATH. Install Python 3.12 or newer from python.org and tick 'Add python.exe to PATH', then run this again.$hint"; Finish 1
}
$ver = & $py.Source -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ([version]$ver -lt [version]"3.12") { Write-Output "Python $ver is too old: PCVR Performance Optimizer needs 3.12 or newer."; Finish 1 }

# 2. the app
$to = Join-Path $env:LOCALAPPDATA "Programs\TheOptimizer"
if ($env:OPTIMIZER_INSTALL_TO) { $to = $env:OPTIMIZER_INSTALL_TO }      # tests only: a scratch folder, no icon, no downloads
# F-045: its window open holds TheOptimizer.exe ("file in use" halfway through the copy); say so before copying anything.
# It is never closed from here: a tour may be running in it.
$open = Get-Process TheOptimizer -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($to, [StringComparison]::OrdinalIgnoreCase) }
if ($open) { Write-Output "PCVR Performance Optimizer's window is open: close it (Stop first if a run is going), then run this again. Nothing was changed."; Finish 1 }
New-Item -ItemType Directory -Force $to | Out-Null
foreach ($f in "TheOptimizer.exe", "optimizer.ico", "README.md", "LICENSE", "AGENTS.md") {
    if (Test-Path (Join-Path $From $f)) { Copy-Item (Join-Path $From $f) (Join-Path $to $f) -Force }
}
# F-396 (Workshop 2026-12-12): the Standalone download's marker goes with it, and an AI-assisted install over a
# Standalone one takes it away again (else the window stays in no-AI mode)
$marker = Join-Path $to "standalone.txt"
if (Test-Path (Join-Path $From "standalone.txt")) { Copy-Item (Join-Path $From "standalone.txt") $marker -Force; Write-Output "Installed as the Standalone version (no AI)." }
elseif (Test-Path $marker) { Remove-Item $marker -Force; Write-Output "Installed as the AI-assisted version (the Standalone marker was taken away)." }
foreach ($d in "engine", "toolbox", "runner", "job", "packs", "meter") {
    if (Test-Path (Join-Path $From $d)) {
        Remove-Item -Recurse -Force (Join-Path $to $d) -ErrorAction SilentlyContinue
        Copy-Item -Recurse (Join-Path $From $d) (Join-Path $to $d)
    }
}

if ($env:OPTIMIZER_INSTALL_TO) { Write-Output "Installed to $to (test: no helpers, no meter build, no icon)."; Finish 0 }

# 3. the menu helpers, when Lanes is not here (Lanes carries its own copy, and PCVR Performance Optimizer uses that one)
$lanes = Get-ChildItem (Join-Path $env:USERPROFILE ".claude\plugins\cache\lanes-plugin\lanes\*\tools\menu-o-matic") -Directory -ErrorAction SilentlyContinue
if ($lanes) {
    Write-Output "The menu helpers: Lanes is here, its own copy is used."
} else {
    $helpers = Join-Path $env:LOCALAPPDATA "TheOptimizer\helpers"
    New-Item -ItemType Directory -Force $helpers | Out-Null
    foreach ($f in $HelperFiles) {
        $url = "https://raw.githubusercontent.com/TefMeister/lanes-plugin/$HelpersTag/plugins/lanes/tools/menu-o-matic/$f"
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile (Join-Path $helpers $f)
    }
    Write-Output "The menu helpers fetched from Lanes $HelpersTag into $helpers"
}

# 4. the frame meter: built here when it is not built yet (it needs Visual Studio Build Tools)
$meterDll = Join-Path $to "meter\dist\lanes_tune_meter.dll"
if (-not (Test-Path $meterDll)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    if ((Test-Path $vswhere) -and (Test-Path (Join-Path $to "meter\build.bat"))) {
        & cmd /c "`"$(Join-Path $to 'meter\build.bat')`""
    } else {
        Write-Output "The frame meter is not built: install Visual Studio Build Tools (C++), then run meter\build.bat in $to"
    }
}

# 5. the desktop icon (0.1.16: the app's new name; the old "The Optimizer" icon is taken away)
$old = Join-Path ([Environment]::GetFolderPath("Desktop")) "The Optimizer.lnk"
if (Test-Path $old) { Remove-Item $old -Force; Write-Output "The old 'The Optimizer' desktop icon was replaced by the new name." }
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "PCVR Performance Optimizer.lnk"))
$lnk.TargetPath = Join-Path $to "TheOptimizer.exe"
$lnk.WorkingDirectory = $to
$lnk.IconLocation = (Join-Path $to "optimizer.ico") + ",0"
$lnk.Description = "Finds the best-looking settings a PC VR game can hold at your headset's frame rate"
$lnk.Save()
Write-Output "Installed to $to, icon on the desktop."
Finish 0
