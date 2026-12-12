# The Darkness: the first tours (2026-12-12, pretend headset)

Our PC port of The Darkness (ReXGlue recompilation with our VR code), port b086, on the OpenXR Simulator (it runs at
90 a second, picture 1280 x 720 per eye), target 72. Run on a TEST copy of the build (`build-test-b086`, the same
program and settings as the installed `build-home-xr-b086`), so nothing a pretend-headset tour decides reaches the build
Tefa plays. AI: Claude Code, only the toolbox and the Game Bridge's look-only tools.

## Three tries

1. **0.1.7, 11:33: no game.** Three starts, nothing ran. Cause: the toolbox started the port's PowerShell start script
   DETACHED, and PowerShell with no console at all does nothing and exits 0. Fixed in 0.1.10 (scripts start without a
   window; FAULTS F-383). The same try showed a stop with no game left VR Bench on and the one-game lock held: fixed.
2. **0.1.10, 11:51: no level.** The game started, START and the doorway (X) reached it (`quest pad` lines in its log),
   but the level jump never showed: the AI read the bridge's last 8-80 log lines, and the port writes about 1,200
   lines a second, so the jump line was never in view; and nobody pressed A on the save notice before the main menu.
   Fixed in 0.1.11: `wait_log` reads the game's own log files since the launch, and the route goes X, look for the
   jump, else A, as the project's `dk_place.py` does. The Game Bridge's quit closed the game cleanly.
3. **0.1.11, 12:00 to 12:29: a whole tour.** Five places, one change, a final lap, apply, quit, result, shelved.

## What it found (the third tour)

At today's drawing size (2 x 3, 2560 x 2160):

| place | first visit | at 2 x 2 (final lap) |
| --- | --- | --- |
| Chinatown, subway stairs | 76.8 a second, slowest 1% 43.6, 3.9% late, card 92% | 80.2, 47.4, 1.3% late, card 76% |
| Pier 19 | 75.9, 46.9, 1.4% late, card 93% | 78.8, 50.6, 0.6% late, card 77% |
| The otherworld (Cannon) | 73.7, 55.8, 0.1% late, card 97% | 89.4, 63.9, 0% late, card 86% |
| The cemetery yard | 89.7 (the simulator's cap), 62.9, card 88% | 89.8, 62.2, card 69% |
| The mansion | 60.6, 34.7, 22% late, card 89% | 64.7, 36.3, 19% late, card 73% |

- Tefa's "in busy areas the darkness runs less than 72 fps" holds on the pretend headset too: every place failed 72
  at 2 x 3 on its slowest frames.
- **2 x 2 helped everywhere the card was the limit** (the otherworld most: 74 to 89), and then the card had room:
  what is left is the **processor** (the port: its slowest frames, not its average). No picture setting fixes that;
  the result says so for every place, the mansion worst (short by 13.7 ms on its slowest frames).
- The setting stayed at 2 x 2 in the test copy only; the installed build is still 2 x 3. **Whether to carry 2 x 2 to
  the installed build is Tefa's call** (it costs sharpness; the real headset at Virtual Desktop's Ultra is heavier than
  the simulator's 1280 x 720 picture, so the card part may be bigger there).

## What the app could and could not do

- Could: start a port from its own start script with a level given at the start, drive its VR-only menus with VR
  Bench's buttons, watch its flooding log for the jump and the level's start, measure five places, tune at the worst,
  run the final lap, write the setting into a TOML file (backed up), close the game by its own quit, give the lock
  back, write the result and shelve the tour card for Gold Digger.
- Could not, or not well:
  - The 90% line between "the card is the limit" and "the processor is the limit" is too strict for this port: the
    mansion and the cemetery failed with the card at 88-89% and were booked as processor-limited before any change.
    The first change still helped them. A softer line (85%), or judging by what a change does, is worth trying.
  - The final lap restarted the game for the place it was already at (fixed after the tour: a place the running game
    stands at counts as reached).
  - The Virtual Desktop streaming quality is not recorded: on the pretend headset Virtual Desktop is not used. For a
    headset run, its OpenXR log says the picture size it asks for (`Recommended resolution: 2112x2304`); the preset's
    name (Ultra ...) is not written anywhere the toolbox can read. To do with the first headset tour.
  - BeG0nE's line in the result was an older session's ("no-movement"): its Camera Jitter report needs smooth head
    turns, and the look-around turns in steps.
  - The connector's own cost was not measured (as in every pack so far).
- Ideas: a 1.5 x 2 or 2 x 2.5 step between 2 x 2 and 2 x 3 (sharper than 2 x 2 where the card has room); the
  processor side of the port is the board's work, not a setting.
