# app_test.ps1 -- PCVR Performance Optimizer's window: it builds; with --test-dir it lists the pretend game from a test packs folder;
# a run left going (progress.json in phase "visiting") is found when the window opens again, shown, and Stop is on
# (Review Focus 2); Stop is pressed by a posted message only (never the real mouse); and no real file changes (checksums
# before and after). Exit 0 = pass.
#   powershell -ExecutionPolicy Bypass -File tests\app_test.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$fails = 0
function Check($ok, $what) {
    if ($ok) { Write-Output "  ok    $what" } else { Write-Output "FAIL: $what"; $script:fails++ }
}
function Sums($dirs) {
    $out = @{}
    foreach ($d in $dirs) {
        if (Test-Path $d) {
            Get-ChildItem $d -Recurse -File | Where-Object { $_.FullName -notmatch '__pycache__' } |
                ForEach-Object { $out[$_.FullName] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
        }
    }
    return $out
}
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class Post {
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
"@

# it builds (a fresh program, not an old one left from an earlier build: 2026-12-12 a locked file failed the build
# and the old program passed this check)
$built0 = Get-Date
& cmd /c "`"$root\build.bat`"" | Out-Null
$exe = Join-Path $root "dist\TheOptimizer.exe"
Check ((Test-Path $exe) -and (Get-Item $exe).LastWriteTime -ge $built0.AddSeconds(-2)) "the window builds with Windows' own compiler (a fresh program)"

# a test folder: the pretend pack, the pretend game's program, a run left going
$t = Join-Path ([IO.Path]::GetTempPath()) ("optimizer-app-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force "$t\packs", "$t\home", "$t\optimizer\pretend" | Out-Null
Copy-Item -Recurse "$root\tests\packs\pretend" "$t\packs\pretend"
New-Item -ItemType File "$t\home\pretend_game.exe" | Out-Null
'{"game": "pretend", "label": "The pretend game", "phase": "visiting", "round": 0, "at": "slot1", "at_label": "save slot 1 (not named yet)", "step": "look", "target": 90, "spots_total": 3, "spots_done": 1, "doing": "measuring", "last": "", "when": "2026-11-21 20:00:00"}' |
    Set-Content -Encoding UTF8 "$t\optimizer\pretend\progress.json"
$real = @("$root\packs", "$root\job", "$root\engine", "$root\toolbox", "$root\runner", "$env:LOCALAPPDATA\TheOptimizer")
$before = Sums $real

$env:OPTIMIZER_PACKS_DIR = "$t\packs"
$env:OPTIMIZER_PRETEND_HOME = "$t\home"
$env:OPTIMIZER_PRETEND_SAVES = "$t\saves"
$env:OPTIMIZER_RUNNING_FILE = "$t\running"
$env:OPTIMIZER_UEVR_BASE = "http://127.0.0.1:9"
'{"DeviceName": "Meta Quest 2", "LastConnectDate": "2026-12-12T00:00:00Z"}' | Set-Content -Encoding UTF8 "$t\vd.json"
$env:OPTIMIZER_VD_SETTINGS = "$t\vd.json"
New-Item -ItemType Directory -Force "$t\saves" | Out-Null
$p = Start-Process -FilePath $exe -ArgumentList @("--test-dir", "`"$t`"") -PassThru
$stateFile = "$t\window-state.json"
for ($i = 0; $i -lt 60 -and -not (Test-Path $stateFile); $i++) { Start-Sleep -Milliseconds 250 }
Start-Sleep -Milliseconds 800
$s = Get-Content $stateFile -Raw | ConvertFrom-Json
Check ($s.games -contains "pretend") "the game list holds the pretend game from the test packs folder"
$ver = ([regex]::Match((Get-Content (Join-Path $root "app\Optimizer.cs") -Raw), 'Version = "([^"]+)"')).Groups[1].Value
Check ($s.title -eq "PCVR Performance Optimizer $ver") "the title says the version ($ver, read from the app's source)"
Check ($s.selected -eq "pretend" -and $s.stop_enabled -and -not $s.start_enabled) "reopen_finds_running_run: the run left going is shown, Stop is on, Start is off"
Check ($s.progress -match "save slot 1" -and $s.progress -match "2 of 3") "reopen_finds_running_run: it shows where the run is"
Check ($s.headset -eq "quest2" -and $s.found -match "Quest 2") "the headset found on the PC (Virtual Desktop names a Quest 2) is picked first (OPT-037)"
Check (($s.headsets -join ",") -eq ",quest3,quest2,pimax-dream-air") "the Headset list: any headset, Quest 3, Quest 2, Pimax Dream Air (OPT-037)"
Check (($s.targets -join ",") -eq "72,90,120") "the Target picker offers only the Quest 2's rates (OPT-002, OPT-037)"
Check ($s.progress -match "holding 90 a second") "a run going says the target it holds (OPT-002)"
Check (-not $s.share_enabled) "Share is greyed while there is no result to share (OPT-031)"
Check ($s.rules -match "Pretend shadows never below 0" -and $s.rules -match "No screen effects") "the picked game's rules are shown (OPT-010)"

# Stop, pressed by a posted message (BM_CLICK), never the real mouse
[Post]::PostMessage([IntPtr][long]$s.stop_hwnd, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
for ($i = 0; $i -lt 120; $i++) {
    Start-Sleep -Milliseconds 250
    $s = Get-Content $stateFile -Raw | ConvertFrom-Json
    if ($s.last_action -match "stopped") { break }
}
Check ($s.last_action -match "stopped") "Stop runs the toolbox's own stop (quit by the game's own quit, saves put back)"

[Post]::PostMessage([IntPtr][long]$s.main_hwnd, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
if (-not $p.WaitForExit(10000)) { Check $false "the window closes on a close message"; }
else { Check $true "the window closes on a close message" }

# the Standalone download (OPT-050): a copy of the app with standalone.txt beside it: only "No AI", Learn hidden
$sa = Join-Path $t "standalone-app"
Copy-Item -Recurse (Join-Path $root "dist") $sa
"standalone" | Set-Content -Encoding ascii (Join-Path $sa "standalone.txt")
$t2 = Join-Path $t "sa-run"; New-Item -ItemType Directory -Force $t2 | Out-Null
$p2 = Start-Process -FilePath (Join-Path $sa "TheOptimizer.exe") -ArgumentList @("--test-dir", "`"$t2`"") -PassThru
for ($i = 0; $i -lt 60 -and -not (Test-Path "$t2\window-state.json"); $i++) { Start-Sleep -Milliseconds 250 }
Start-Sleep -Milliseconds 1500
$s2 = Get-Content "$t2\window-state.json" -Raw | ConvertFrom-Json
Check ($s2.standalone -and $s2.agents -eq 1) "the Standalone download: its window offers only No AI (OPT-050)"
Check ($s2.games -contains "pretend") "the Standalone download lists a game whose pack runs with no AI"
[Post]::PostMessage([IntPtr][long]$s2.main_hwnd, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
$p2.WaitForExit(10000) | Out-Null
Check ($s.agents -eq 3) "the AI-assisted window offers Claude Code, No AI and other agents (OPT-050)"
Check ($s2.run_choice -eq "You at the controls (no AI)") "the Standalone window says the person is at the controls (OPT-070)"
Check ($s.no_ai_choice -eq "No AI (you at the controls)") "the AI-assisted window's no-AI choice says the person is at the controls (OPT-070)"

# guided mode (OPT-070): a guided run going, its step in guide.json: the step line, its buttons, the window on top;
# a button press is written as the answer; no step: not on top
$t3 = Join-Path $t "guided"; New-Item -ItemType Directory -Force "$t3\optimizer\pretend\agent" | Out-Null
'{"id": "t1", "line": "Start the game and go to Village - Church, at the typewriter. Press DONE when you are standing there.", "why": "about 3 game starts for this game", "buttons": ["DONE", "Skip this place"], "since": 0}' |
    Set-Content -Encoding UTF8 "$t3\optimizer\pretend\guide.json"
('{"pid": ' + $PID + ', "agent": "guided", "kind": "guided"}') | Set-Content -Encoding UTF8 "$t3\optimizer\pretend\agent\run.json"
$p3 = Start-Process -FilePath $exe -ArgumentList @("--test-dir", "`"$t3`"") -PassThru
for ($i = 0; $i -lt 60 -and -not (Test-Path "$t3\window-state.json"); $i++) { Start-Sleep -Milliseconds 250 }
Start-Sleep -Milliseconds 1500
$s3 = Get-Content "$t3\window-state.json" -Raw | ConvertFrom-Json
Check ($s3.guide_line -eq "Start the game and go to Village - Church, at the typewriter. Press DONE when you are standing there.") "guided: the step line is shown big"
Check ($s3.guide_line_right -le $s3.guide_button_left -and $s3.guide_line_bottom -le $s3.why_top) "guided: a long step line wraps beside the buttons, never under them or over its why line"
Check ($s3.guide_line_top -ge $s3.rules_bottom -and $s3.why_bottom -le $s3.result_top) "guided: the step line starts below the rules line, the why line ends above the result box"
Check ((($s3.guide_buttons) -join ",") -eq "DONE,Skip this place") "guided: the step's buttons are shown with its words"
Check ($s3.topmost) "guided: the window stays on top while a guided run is going"
Check ($s3.start_game_visible) "guided: on a 'Start the game' step, a button starts the game on the pretend headset"
[Post]::PostMessage([IntPtr][long]$s3.guide_hwnds[0], 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
$ans = $null
for ($i = 0; $i -lt 40 -and -not $ans; $i++) {
    Start-Sleep -Milliseconds 250
    if (Test-Path "$t3\optimizer\pretend\guide-answer.json") { $ans = Get-Content "$t3\optimizer\pretend\guide-answer.json" -Raw | ConvertFrom-Json }
}
Check ($ans -and $ans.id -eq "t1" -and $ans.button -eq "DONE") "guided: pressing DONE writes the answer for that step"
Check ($s3.find_game_visible -and $s3.find_game_right -lt $s3.agents_left - 8) "a Find game... button sits beside the Game list, clear of the AI box (OPT-071)"
# OPT-073: Frozen / crashed at every step, two presses (the first only arms it)
Check ($s3.frozen_visible) "guided: a Frozen / crashed button shows at every step (OPT-073)"
$fz = "$t3\optimizer\pretend\guide-frozen.json"
[Post]::PostMessage([IntPtr][long]$s3.frozen_hwnd, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
Start-Sleep -Milliseconds 1500
$s3 = Get-Content (Join-Path $t3 "window-state.json") -Raw | ConvertFrom-Json
Check (-not (Test-Path $fz) -and $s3.frozen_text -eq "Sure? Press again") "guided: the first Frozen / crashed press only asks 'Sure? Press again'"
[Post]::PostMessage([IntPtr][long]$s3.frozen_hwnd, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
$fzat = $null
for ($i = 0; $i -lt 20 -and -not $fzat; $i++) { Start-Sleep -Milliseconds 250; if (Test-Path $fz) { try { $fzat = (Get-Content $fz -Raw | ConvertFrom-Json).at } catch { } } }
Check ($fzat -and [math]::Abs($fzat - [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) -lt 60) "guided: the second press writes the Frozen / crashed press with its time for the runner"
Remove-Item "$t3\optimizer\pretend\guide.json"
Start-Sleep -Milliseconds 2000
$s3 = Get-Content "$t3\window-state.json" -Raw | ConvertFrom-Json
Check (-not $s3.topmost -and @($s3.guide_buttons).Count -eq 0 -and -not $s3.start_game_visible -and -not $s3.frozen_visible) "guided: no step showing: the buttons go and the window is not on top"
[Post]::PostMessage([IntPtr][long]$s3.main_hwnd, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
$p3.WaitForExit(10000) | Out-Null

$after = Sums $real
$same = ($before.Count -eq $after.Count) -and -not ($before.Keys | Where-Object { $before[$_] -ne $after[$_] })
Check $same "no real file changed (checksums before and after)"
Remove-Item -Recurse -Force $t -ErrorAction SilentlyContinue
if ($fails) { Write-Output "app_test: $fails FAILED"; exit 1 } else { Write-Output "app_test: all passed"; exit 0 }
