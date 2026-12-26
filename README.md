# PCVR Performance Optimizer

*Formerly "The Optimizer" (renamed 2026-12-12, 0.1.16: the old name was too broad). Its folders on your PC keep the
old name, `TheOptimizer`, so earlier runs and their backups are still found.*

> 🔧 **0.1.26, being built.** Run so far in real games: Silent Hill 2 (the remake, in UEVR) with the pretend headset
> and once with a real one, The Darkness (our port), and Resident Evil Village with the AI and with no AI, on the
> pretend headset as a Quest 3 and as a Pimax Dream Air. Every version stays 0.x for now. Every file it changes is
> backed up first, and **Undo** puts them back.

PCVR Performance Optimizer: an app that finds the best-looking settings a PC VR game can hold at your headset's frame rate (72, 80,
90, 100, 120 or 144 frames a second, picked in the window). You pick the game; an AI agent launches it, visits its heaviest spots, measures and tunes, then leaves the best settings in place.
Built and tested with Claude Code; other AI agents that can use MCP tools should work but are untested.

## What it does

You open the window, pick a game and press **Start**. Then you can walk away. Behind the window an AI agent:

1. checks that everything is in place (the game, its VR files, the frame meter, the pretend headset, the game's
   connector);
2. launches the game and goes through every spot it can reach (save slots, levels), looks around at each and measures;
3. ranks the spots: the worst one the **graphics card** is struggling with is where it tunes. Spots where the
   **processor** is the limit are listed apart, because lowering the picture would not help there;
4. tunes there, one change per test: a setting that shows least for what it costs goes down first, a setting that
   shows most goes up when there is room;
5. proves the result on every spot, writes each setting to where the game keeps it, closes the game with the game's
   own quit, and puts every save back as it was;
6. shows you the result: the spots ranked, the settings and what each costs in looks, and anything it could not fix.

The AI may use **only** PCVR Performance Optimizer's own tools and the game's connector, nothing else on your PC. Every rule that
protects your PC is inside those tools: they refuse what is not allowed.

## What it needs

> ⚠️ **Right now a tour runs only on our own PCs.** Each game pack is written for a VR setup of ours (our Silent Hill 2
> VR launcher, our The Darkness port, our Resident Evil Village mod setup, Tefa's Fallout modlist), none released yet
> (see "Where it looks" below). You can install the app and look around; a tour needs a game whose pack finds it.

- **Windows** (64-bit) and your own copy of the game. The frame meter only measures 64-bit games; nothing to set up
  for it.
- **The game's VR mod and its live connector, working on their own first**, and Steam running. For Silent Hill 2:
  our Silent Hill 2 VR launcher (it brings UEVR with it) and [UEVR-MCP](https://github.com/elliotttate/uevr-mcp).
- **A PC VR headset over OpenXR, but only if you want to wear it.** A tour normally runs on the pretend headset
  below, with nobody wearing anything; tick the headset box to use your real one for the whole run.
- **Python 3.12 or newer, on PATH** (when installing it from python.org, tick "Add python.exe to PATH"; nothing else
  to install for it: PCVR Performance Optimizer uses only what comes with Python).
- **The pretend headset**, [OpenXR Simulator](https://github.com/elliotttate/OpenXR-Simulator), for runs with nobody in
  the headset (the normal case). Install it by its own README. (If you use
  [Lanes](https://github.com/TefMeister/lanes-plugin), our collection of flat-to-VR modding tools for Claude Code, it
  installs this for you; Lanes is not needed for PCVR Performance Optimizer.)
- **An AI agent that can use MCP tools.** Tested only with [Claude Code](https://claude.com/claude-code), which must be
  installed on this PC and signed in before you press Start. ⚠️ The AI's run uses **your own AI account**, and a full tour costs tokens like any long job. See **Which AI can run it** below.
- **A game pack** for the game: one folder in `packs` (in the installed app, `%LOCALAPPDATA%\Programs\TheOptimizer\packs`)
  saying how to launch it, how to quit it, where its settings live and how to reach its spots. There are four:
  **Silent Hill 2** (the remake, in UEVR), **The Darkness** (our PC port of the Xbox 360 game), **Resident Evil
  Village** (REFramework's VR) and **Fallout: Tale of Two Wastelands** (TTWVR, report only: see below). Each pack lists
  its game's rules (floors the tour never goes under) and every line that is still a guess.

### Where it looks

A game shows in the list only when its pack finds the game on this PC. It looks by itself in every Steam library,
in GOG Galaxy's and the Epic Games launcher's lists of installed games, and in each pack's own places below. A game
installed anywhere else (another drive, a copy of its own): press **Find game...** beside the Game list, pick the game,
then its folder (the one with the game's program in it, or the folder above it); the app keeps that folder.

The Silent Hill 2 pack looks for:

- the game in one of your Steam libraries, in its usual folder `SILENT HILL 2`;
- the Silent Hill 2 VR launcher `SH2VR.exe` in `%LOCALAPPDATA%\Programs\SH2VR` (its `pack.json` also names two `D:\`
  folders: those are our own build folders, and you can ignore them). That launcher comes from our
  [Silent Hill 2 VR project](https://github.com/TefMeister/silent-hill-2-remake-vr); it is not released yet, so for
  now this pack mostly shows how a pack is made.

The Darkness pack looks for our port's builds (`C:\NonSteam\the-darkness\build-home-xr-b*`, the newest one), the
Village pack for the game in your Steam libraries (REFramework's VR files beside it) and for **named saves** you keep
first for an AI run (`python -m engine.cli saves keep resident-evil-village "<a name>"`: the AI starts only from named
saves, never a slot number; with no AI you load your own save), the Fallout pack for Mod Organizer in `C:\Modlists\TTW VR`.

**Fallout is report only:** it measures what each HD pack (textures, flora, water, the far view) costs at the worst
places, by turning it off for one test and back on, and the result says keep, a smaller version, or without it. It
never removes a mod and touches only its own profile. Two limits today: the game is 32-bit and the frame meter is
64-bit only, and on the pretend headset TTWVR shows no 3D world, so this pack waits for a 32-bit meter and a run in the
real headset.

When the list is empty, the line at the bottom of the window names the packs whose game was not found.

## Get it

**Two downloads, pick one:**
- **AI-assisted** (`PCVRPerformanceOptimizer-AI-assisted-<version>.zip`): an AI agent (Claude Code) drives the game and
  tours it while you walk away, handles surprises, and can learn a new game's pack. It can also run with no AI.
- **Standalone** (`PCVRPerformanceOptimizer-Standalone-<version>.zip`): no AI at all. **You stay at the controls**: the
  window stays on top and walks you through every step (start the game and go to the place, then DONE; close the game,
  then CLOSED), while it measures and changes the settings. Every game with a pack. Nothing to sign in to, no tokens
  spent. [README-standalone.md](README-standalone.md) shows how a run goes.

Download the zip from [Releases](https://github.com/TefMeister/pcvr-performance-optimizer/releases), unzip it, right-click
`install.ps1` and choose **Run with PowerShell** (the window waits for Enter at the end, so you can read what it did). It checks Python, copies the app to your programs folder, fetches the
two menu helpers it uses (from [Lanes](https://github.com/TefMeister/lanes-plugin), unless Lanes is already on your PC)
and puts a **PCVR Performance Optimizer** icon on the desktop. No administrator rights are needed. Or build it yourself from
this repository (the source; the files below are not in the download zip):
`build.bat` (only the C# compiler that ships with Windows), `meter\build.bat` (Visual Studio Build Tools), then
`install.ps1`.

## Use

There are two ways to run it. Both measure the same way, change the same settings and end with the same result; the
difference is who drives the game.

### With an AI (Claude Code): press Start and walk away

1. Make sure the game's VR mod and its live connector are installed and work (for Silent Hill 2: the VR mod's own
   launcher and [UEVR-MCP](https://github.com/elliotttate/uevr-mcp)), that Steam is running, and that Claude Code is
   installed and signed in.
2. Open **PCVR Performance Optimizer** and pick:
   - **Game**: the game to tune;
   - **AI**: Claude Code;
   - **Target**: your headset's refresh rate (72, 80, 90, 100, 120 or 144 frames a second; the window remembers it per
     game);
   - **Headset**: the one found on your PC comes first (Quest 3, Quest 2, the Pimax Dream Air from its public specs);
     the pretend headset is set to it for the run. Tick **I'll wear the headset (the whole run)** to use your real one.
3. Press **Start** and walk away. The AI starts the game, goes through its places, measures, changes one setting at a
   time and closes the game by its own quit. The middle line says what it is doing. **Stop** ends it at any time.
4. At the end a small window pops up (see **The result** below).

A game with no pack: type its name beside **Learn** and press it. The AI reads the game's notes and folders and drafts
a pack, marking every line it had to guess; the draft shows in the Game list. Check the marked lines (the pack's
`unchecked` list) before trusting a run of it. From the command line:
`python runner/run.py --learn "<game>" [--notes <folder>] [--connector uevr|reframework|game-bridge|fnv]`.

### With no AI: you at the controls

Nothing to sign in to and no tokens spent. The **Standalone** download has only this way; the AI-assisted download
has it too (pick **No AI (you at the controls)** in the AI list).

1. Open **PCVR Performance Optimizer**, pick the **Game**, **No AI**, the **Target** and the **Headset** (as above),
   and press **Start**. The window stays on top. Its top line is the one step to do now; the line under it says about
   how many times you will start the game.
2. **"Start the game and go where you want it tuned."** Press **Start the game (pretend headset)** (or start it your
   own way), load your save, and go to the place you want tuned: anywhere you like, the heavier the better (a big view,
   a busy room). Press **DONE**. DONE counts only once you are really playing: not on the title screen, a menu, a
   dialog or a loading screen.
3. **"Stand still and don't touch anything: measuring, 30 s."** Face the same way each time you come back.
4. **"Close the game. Press CLOSED when it is closed."** Close the game the usual way. CLOSED counts only once the game
   has really gone (its icon off the taskbar, nothing of it left running). The app changes one setting in the game's
   own settings file while the game is closed, and you start again from step 2, at the same place.
5. **"Keep playing: go back to where you tuned it."** Some steps need no restart: just press DONE again there.
6. At the end the small window pops up. **Stop** ends a run at any point and leaves your game running; with the game
   closed, **Undo** puts every file back.

The app never presses anything in your game and never touches your saves.

### What it changes, and how it checks

It lowers what you will notice least first (Resident Evil Village: shadows, mesh quality, texture filtering and the
like before the headset picture size), and only goes further when that is not enough. It keeps going until the frame
rate holds; a setting that seemed not to help gets one more try before it gives up. When the picture size goes down,
the game's sharpening stays on. Where the game has a small reader for it (Resident Evil Village, through REFramework),
it checks after every start that the game really uses each changed setting: a file can say one thing while the game
uses another (Village's VR mod switches anti-aliasing and volumetric lighting off whatever the menu says), and a
setting the game did not take is put back and left alone. The reader goes into the game for the run and comes out at
the end.

### The result

A small window: **ALL DONE!**, the frame rate at the start and at the end, every setting it changed (from what to
what), and the gains in two groups, **biggest contributors** and **small gains**. The whole story (each change and its
numbers, the game's rules, what was measured with) is in the main window and in `result.txt` in the game's folder under
`%LOCALAPPDATA%\TheOptimizer`. Every run also leaves a **tour card** there (`tours`; with
[Lanes](https://github.com/TefMeister/lanes-plugin) its Gold Digger shelves it, so costs are learned across games).
**Undo** puts every file it changed back as it was.

**Share... (optional):** after a run, it shows you the whole report (your login, home folder, PC name and e-mail
addresses are taken out) and opens it as a ready-filled GitHub issue: you send it yourself. It helps tune the packs.

## Windows says "Unknown Publisher"

PCVR Performance Optimizer's program is not signed (signing costs money every year), so Windows may show a blue "Windows protected
your PC" box or "Unknown Publisher" the first time. Click **More info**, then **Run anyway**: it is the program from
this page, and its source is all here to read.

## Taking it off

1. Close the window. Press **Undo** first if you want the game's settings files put back as they were.
2. Take the frame meter's OpenXR layer out: open a command window in the program folder
   (`%LOCALAPPDATA%\Programs\TheOptimizer`) and run `python -m engine.cli meter off` (it stops measuring every game
   and removes the layer's entry under `HKEY_CURRENT_USER\Software\Khronos\OpenXR\1\ApiLayers\Implicit`).
3. Delete that program folder and the **PCVR Performance Optimizer** icon on the desktop.
4. Delete `%LOCALAPPDATA%\TheOptimizer`: what runs left (results, logs, the backups of the game's settings files),
   the frame meter's recordings and its installed copy.

Nothing else is changed on your PC: no service, no startup entry, no administrator rights.

## Which AI can run it

**Claude Code** is the one set up in the window and the only one tested. Any other AI agent can do the job if it can
(1) use MCP servers (the plug-in standard many AI tools now support), (2) work through the job on its own from one
prompt, and (3) be locked to those servers' tools only: no shell, no writing files, no web.

**[AGENTS.md](AGENTS.md) is written for the AI itself:** what the app is, the toolbox's tools and their safety rules,
the job's steps, and how to practise with a pretend game (`tests/dry_run.py --prepare`) with no game and no headset.
`runner/agents.json` also has entries for OpenAI's Codex CLI and Google's Gemini CLI, written from their own docs and
marked untested (Gemini is not started yet: its docs did not show how to switch its own tools off). If you try one,
please open an issue to say how it went.

## Where it has been used

- **Resident Evil Village** (REFramework's VR), 2026-12-12, pretend headset set to a Quest 3: a whole tour with the AI
  and one with no AI, the same verdict (the processor is the limit at the typewriter house), and Stop tested mid-run.
  2026-12-14, no AI, pretend headset as a Pimax Dream Air (3840 x 3552 per eye), target 72, the game's own settings
  added: two runs at two places, each from about 63-65 to 84-90 frames a second; the headset picture size (100% to 80%)
  was by far the biggest gain, shadows and mesh quality small ones. Notes: `docs/tours/resident-evil-village.md`.
- **Silent Hill 2** (the remake, in UEVR): the first real runs, with the pretend headset and then a real one. Two town
  spots went from about 67 to an average of 72 frames a second after four changes; the processor turned out to be the
  ceiling there.
- **The Darkness** (our PC port of the Xbox 360 game), 2026-12-12, pretend headset, on a test copy of the port: five
  places, all short of 72 on their slowest frames at the drawing size 2 x 3; at 2 x 2 four of five got better (the
  otherworld 74 to 89 a second), and what is left is the processor. Notes: `docs/tours/the-darkness.md`.
- **The Legend of Zelda: Breath of the Wild** ([BetterVR](https://github.com/Crementif/BotW-BetterVR), Cemu): the test
  that started PCVR Performance Optimizer, done by hand the same day it was built, with the same method. The picture was measured at
  several sizes on the pretend headset, and the advice was 1.5x instead of 2x: Tefa found it made a big difference in
  the headset. There is no Breath of the Wild game pack yet, so the app cannot run that game on its own.

## How it is built

The source, in this repository (the download zip carries the finished app, not `app/`, the build files or `tests/`):

| Part | What it is |
| --- | --- |
| `app/` | the window (C#) |
| `job/job.md` | the whole job in plain steps, the AI's only instructions |
| `toolbox/` | an MCP server: one tool per step, and every safety rule inside the tools |
| `engine/` | the measuring and tuning (one change per test, the verdicts, the ranking, the tour) |
| `packs/` | one folder per game: how to launch, play, quit and tune it |
| `meter/` | the frame meter: an OpenXR layer that only writes each frame's times down |
| `runner/` | starts the AI with only the toolbox and the game's connector (`agents.json` says how, per AI) |

Tests: `python tests/<name>_test.py` for each part, `tests\app_test.ps1` for the window, and `tests/dry_run.py`, a
whole run by Claude Code against a pretend game (it spends a few tokens).

## Virus scanners may flag this download

We asked about 74 virus scanners about this download (version v0.1.26, asked 2026-12-26). Most find nothing, and neither does Windows' own scanner. These flag it as possibly not safe:

- `PCVRPerformanceOptimizer-AI-assisted-0.1.26.zip`: Bkav: W32.Malware.F0828313; Kingsoft: malware.kb.c.954; Malwarebytes: MachineLearning/Anomalous.100%
- `PCVRPerformanceOptimizer-Standalone-0.1.26.zip`: Bkav: W32.Malware.F0828313; Kingsoft: malware.kb.c.954; Malwarebytes: MachineLearning/Anomalous.100%

Every label above is a general one, a guess from the file's shape, not the name of one particular known virus. Small, new programs without a paid maker's certificate get such labels, and so do tools that reach into a running game. We do not pay for a certificate, so this will likely stay.

What you can do:

- Read the source in this repository; the download is built from it.
- Ask the scanners yourself: look the file's fingerprint (SHA-256) up at virustotal.com.
- A newer version is a new file and can get other answers than the ones above.
- If your own virus scanner stops it, do not switch the scanner off for us. Open an issue here instead.

Fingerprint of `PCVRPerformanceOptimizer-AI-assisted-0.1.26.zip`: `40711c4bbc8662ac85cb6f80219eb909a1d49ce09e202a38f918c8e2537d0c90`
Fingerprint of `PCVRPerformanceOptimizer-Standalone-0.1.26.zip`: `68cbbe81c0655d7cb61acbcc827bf863486c0e09df18718291730ae90c1eb429`

## Credits

- [OpenXR Simulator](https://github.com/elliotttate/OpenXR-Simulator) by elliotttate, from webhead2oo9's
  [original](https://github.com/webhead2oo9/OpenXR-Simulator): the pretend headset used when nobody wears one.
- [UEVR](https://github.com/praydog/UEVR) by praydog and its contributors, and
  [UEVR-MCP](https://github.com/elliotttate/uevr-mcp) by elliotttate: the connector a UEVR game is tuned through.
- The OpenXR headers in `meter/third_party/openxr` are the Khronos Group's (their licence is beside them).

If you should be credited here and are not, please open an issue.

## Contact

Please open a [GitHub issue](https://github.com/TefMeister/pcvr-performance-optimizer/issues).

## Licence

MIT, see `LICENSE`. A fan-made tool for personal use with games you own; no game files are included.
