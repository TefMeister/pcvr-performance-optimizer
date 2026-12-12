# Screen-checked routes, and "start from where I am" (2026-12-12)

## Why

The no-AI (Standalone) app gets a VR game into play by replaying a recorded route: wait, press, wait, press. The
waits are blind ("28 seconds, then press"), so on a slower PC the presses land early and the route goes wrong; a
stranger then gets a tour that never starts. Tefa, 2026-12-12: *"can we really utilize the o-matic tools in here and
let you drive the game, record every path for it and then the app even without AI can easily drive menus because the
game is the same, all the user has to do is save at a certain save spot and that's it"*, and before that *"user drives
the game, starts everything and then, when openxr sim and game are loaded into a level, presses start on the
optimizer"*. He picked both: **screen-checked routes, plus an "I'm already in a level" button.**

## Goals

- A route step can wait until the pretend headset's picture shows a known screen, then press; however slow the PC.
- Routes are recorded once per game by Claude with the o-matic tools and shipped in the game's pack; the app replays
  them with no AI.
- A route that gets lost stops within its time limit and says where ("never saw the main menu"), with a picture.
- A person can skip the route entirely: load into a level themselves, press one button, and the app tunes from there.

## Non-goals

- No AI in either part (the AI-assisted download keeps its own way).
- No new games in this round: Resident Evil Village gets its route re-recorded as the first; The Darkness after.
- The real headset is not driven by the route (the pretend headset only, as now).

## Anti-goals (a failure even if it works)

- A blind long wait left in a shipped route.
- A route that presses on when the screen is wrong.
- Any of the person's own saves changed, or a game killed instead of closed by its own quit.

## Approaches considered

- **A, picked: screen-checked routes.** Each screen the route passes is recorded once as a checkpoint (a small grey
  fingerprint of part of the picture). The app waits until the screen matches, then presses. Works at any speed.
- **B, rejected: keep blind waits, make them longer.** Quick to do, slow to run and still breaks on a slow enough PC.
- **C, picked beside A: "Start from where I am".** The person loads into a level; the app measures and tunes there.
  The fallback for a game with no route, or when a route breaks.

## How it works

### 1. The checkpoint

- Taken from the pretend headset's own screenshot (the same picture `snapshot` already reads), left eye.
- A checkpoint is: a region given as fractions of the picture (so a different headset's picture size does not
  matter), and a fingerprint of that region: a small grid of average grey levels, the same method and tolerances as
  Menu-o-matiC's checkpoints (mean difference up to 12 of 255, no single cell off by more than 64).
- Stored in the pack: `packs/<game>/checkpoints/<name>.json`, plus the half-size picture it came from (for the person
  and for re-recording).
- **My call:** a different headset profile shows a menu at a slightly different place (another field of view). The
  matcher also tries the region shifted by a few percent each way. If a profile still fails, a second fingerprint is
  recorded for that profile in the same checkpoint (a checkpoint may hold several).

### 2. The route steps

- New step `{"do": "until_screen", "checkpoint": "main menu", "timeout": 120}`: look every 2 seconds; pass on a
  match; on timeout stop the run with "lost: never saw <name>", keep the picture, close the game by its own quit,
  put the saves back.
- New step `{"do": "press_until", "press": {...}, "checkpoint": "<next screen>", "tries": 3}`: press, wait for the
  next screen; if it does not come, press again (a press that a busy game dropped).
- `wait` stays only for short settles after a press (a few seconds at most). The pack check (`pack check` and
  `standalone --check`) refuses a Standalone pack with a wait longer than 10 seconds.
- Getting into play ends on a checkpoint of the named save's first view (the save always loads at the same place).

### 3. Recording a route (Claude, once per game)

- `python -m engine.cli route record <pack>` starts the game on the pretend headset and opens a recording.
- Claude drives with VR Bench presses; at each screen `route mark <name> [--region x,y,w,h]` saves a checkpoint from
  the current picture and appends an `until_screen` step; each press is appended as it is made.
- `route test <pack>` replays the whole route from a closed game, three times in a row, and reports how long each
  checkpoint took. A route is shipped only after it passes three times.
- What was learned goes into the game's KNOWN.md in ai-game-control-profiles, as the o-matic rules ask.

### 4. "Start from where I am"

- In the window, beside Start: **"I'm already in a level"** (a second button), and a small **"Start the game on the
  pretend headset"** button that only launches the game with the pretend headset named, nothing else.
- Pressing "I'm already in a level": the app checks the game is running and the frame meter sees fresh frames from
  the pretend headset; if not, it says which is missing. Then it measures **here** as the one place ("where you are"),
  tries the settings, and leaves the best.
- **My call (option A from the talk):** a setting that needs a restart: the app closes the game by its own quit and
  says "start the game again, go back to the same place, then press Continue", and waits for Continue. Settings that
  change while the game runs are changed live.
- At the end the game is left running (the person started it).
- The result says it was measured at one place chosen by the person.
- **My call:** both buttons are in both downloads (the AI-assisted window too), so nobody is stuck on a broken route.

## Constraints

- Python standard library only in the app (the screenshot is the simulator's BMP, read as the snapshot code does).
- Standalone zip: the checkpoints ship in the pack folder; nothing AI-only is added.
- Tefa's rules hold: the game is closed by its own quit, never killed; the person's saves are swapped and put back
  as now; music muted; no screen effects; both eyes every frame.

## Left to the builder

- The fingerprint grid size and the shift search range (start with Menu-o-matiC's numbers).
- The look interval (2 s proposed) and per-step time limits.
- Window wording for the two new buttons and the Continue prompt (plain words, the window's style).

## Done means

- Village's route re-recorded with checkpoints, passing `route test` three times on the Build PC.
- A Standalone tour on Village reaches play and finishes with the route only; then the same run with every wait
  doubled in length still passes (simulating a slow PC: the route must not depend on timing).
- "I'm already in a level" run once on Village by Claude (loading in with VR Bench, then pressing the button), result
  written, game left running.
- Tests for the matcher (drawn pictures: match, no match, shifted, other size), the two new steps, the pack check, and
  the button's checks; released as the next 0.1.x with both downloads.
