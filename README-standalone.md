# PCVR Performance Optimizer: the Standalone version (no AI)

*Formerly "The Optimizer". This is the **Standalone** download: it needs no AI, no sign-in and spends no tokens.*

> 🔧 **0.x, being built.** Every file it changes is backed up first, and **Undo** puts it back.

It finds the best-looking settings a PC VR game can hold at your headset's frame rate. **You stay at the controls**:
the app's window stays on top and tells you each step in one line, with one button. You start the game and go where
you want it tuned, then press **DONE**. The app measures every frame while you stand still, changes one setting, and
when a setting needs the game started again it asks you to close the game and press **CLOSED**. It never presses
anything in your game and never touches your saves. At the end it leaves the best settings in place and a small window
shows what it changed.

## How a run goes

1. Pick the game, **No AI**, your headset and the frame rate (your headset's refresh rate); press **Start**. The line
   under the step says about how many times you will start the game.
2. **"Start the game and go where you want it tuned. Press DONE when you are standing there."** Press **Start the game
   (pretend headset)** (or start it your own way), load your save and go anywhere you like: the heavier the place, the
   better the result holds elsewhere. DONE only counts once you are really playing (not on the title screen, a menu, a
   dialog or a loading screen). **Skip this place** leaves it out.
3. **"Stand still and don't touch anything: measuring, 30 s."** Face the same way each time you come back.
4. **"Close the game. Press CLOSED when it is closed."** CLOSED only counts once the game has really gone (its icon off
   the taskbar). The app changes one setting in the game's own settings file, then step 2 again, at the same place.
5. **"Keep playing: go back to where you tuned it."** A step with no restart: press DONE again there.
6. **ALL DONE!** A small window shows the frame rate at the start and the end, every setting changed (from what to
   what), and the gains as **biggest contributors** and **small gains**. The whole story is in the main window.
   **Stop** ends the run at any point and leaves your game running; with the game closed, **Undo** puts every file back.

It lowers what you will notice least first and keeps going until the frame rate holds. Where the game has a small
reader for it (Resident Evil Village), it checks after every start that the game really uses each changed setting, and
puts back one the game ignored.

## Which games

Every game in the list: each has a **game pack** that says which settings to try, where they live and the game's own
rules. You drive the game, so no menu script is needed.

## What it needs

- Windows (64-bit), and your own copy of the game with its VR mod working.
- **Python 3.12 or newer, on PATH** (from python.org; tick "Add python.exe to PATH").
- **The OpenXR Simulator** (the pretend headset, the default): github.com/elliotttate/OpenXR-Simulator, version 1.7.1
  or newer, installed by its README. An older copy can freeze a game after its first picture. With "I'll wear the
  headset" ticked, your real headset is used instead.
- Steam running, for games bought on Steam.

It finds your games by itself in every Steam library and in GOG Galaxy's and Epic's lists. A game it does not list:
press **Find game...** beside the Game list, pick the game, then the folder it is installed in.

## Install

1. Unzip, right-click `install.ps1`, **Run with PowerShell**. A **PCVR Performance Optimizer** icon appears.
2. **Share...** (optional, after a run): shows you the whole report (your login, home folder, PC name and e-mail are
   taken out) and opens it as a ready-filled GitHub issue that you send yourself. It helps tune the packs.

Windows may say "Unknown Publisher" (the program is not signed): **More info**, then **Run anyway**.
The program and its folders keep the old name `TheOptimizer`, so earlier runs and their backups are still found.

## Recording a before / during / after video (optional)

Three videos, each with a panel showing the frame rate (from the frame meter), the slowest frame, the headset and the
game's graphics settings as they are at that moment. Only windows are recorded (the pretend headset's picture of the
game, the panel, and in the "during" video this app's window), never the screen, so nothing else of your PC is in
them. Needs **OBS Studio 30 or newer** (obsproject.com), closed before you start, and `python -m pip install
obsws-python`. Files go to your Videos folder, `PCVR Performance Optimizer`. Commands are typed in the program's folder.

1. **Before:** start the game on the pretend headset and go to the place, then
   `python runner/showcase_obs.py start "BEFORE - the game as it is" --pack <game> --headset quest3 --target 72`;
   look around for a minute or two; `python runner/showcase_obs.py stop`.
2. **During:** press **Start** in the app, and once the game shows:
   `python runner/showcase_obs.py start "DURING - the optimizer at work" --pack <game> --headset quest3 --target 72 --with-app`;
   `stop` when the result is in the window.
3. **After:** the same as 1 with `"AFTER - the optimizer's settings"`.
4. `python runner/showcase_obs.py done` closes OBS and puts its own profile and scenes back as they were.

## Contact

Please open a [GitHub issue](https://github.com/TefMeister/pcvr-performance-optimizer/issues).

## Licence

MIT, see `LICENSE`. A fan-made tool for personal use with games you own; no game files are included.
