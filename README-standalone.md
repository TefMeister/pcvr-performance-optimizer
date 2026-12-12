# PCVR Performance Optimizer: the Standalone version (no AI)

*Formerly "The Optimizer". This is the **Standalone** download: it needs no AI, no sign-in and spends no tokens.*

> 🔧 **0.x, being built.** Every file it changes is backed up first, and **Undo** puts it back.

It finds the best-looking settings a PC VR game can hold at your headset's frame rate. You pick the game, your headset
and the frame rate, press **Start** and walk away: the app starts the game on a **pretend headset** (the OpenXR
Simulator: nobody has to wear anything), walks its menus by itself, visits the game's heaviest places, measures every
frame, changes one setting at a time, and leaves the best settings in place. Then it closes the game by its own quit.

## Which games

The Standalone version runs games whose **game pack** is fully scripted (every menu step written down, no judgement
needed). So far: **Resident Evil Village** (REFramework's VR) and **The Darkness** (our PC port). Other packs in the list
are marked "needs the AI version": for those, take the **AI-assisted** download from the same Releases page.

## What it needs

- Windows (64-bit), and your own copy of the game with its VR mod working.
- **Python 3.12 or newer, on PATH** (from python.org; tick "Add python.exe to PATH").
- **The OpenXR Simulator** (the pretend headset): github.com/elliotttate/OpenXR-Simulator, installed by its README.
- **VR Bench** (the pretend controllers' buttons that walk the menus): comes with
  [Lanes](https://github.com/TefMeister/lanes-plugin) for now; an installer that fetches everything is being built.
- For Resident Evil Village: a save kept under a name first (`python -m engine.cli saves keep resident-evil-village
  "My place"` in the program's folder), and Steam running.

## Use

1. Unzip, right-click `install.ps1`, **Run with PowerShell**. A **PCVR Performance Optimizer** icon appears.
2. Open it, pick the game, the headset (yours is found by itself when Virtual Desktop names it) and the frame rate,
   press **Start**.
3. The result comes in the window: where it started, what it tried, what helped, before and after each place.
   **Undo** puts every file back. **Stop** closes the game by its own quit and puts your saves back.
4. **Share...** (optional, after a tour): shows you the whole report (your login, home folder, PC name and e-mail
   are taken out) and opens it as a ready-filled GitHub issue that you send yourself. It helps tune the packs.

Windows may say "Unknown Publisher" (the program is not signed): **More info**, then **Run anyway**.
The program and its folders keep the old name `TheOptimizer`, so earlier runs and their backups are still found.

## Contact

Please open a [GitHub issue](https://github.com/TefMeister/pcvr-performance-optimizer/issues).

## Licence

MIT, see `LICENSE`. A fan-made tool for personal use with games you own; no game files are included.
