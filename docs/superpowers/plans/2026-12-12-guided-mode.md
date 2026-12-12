# Guided Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The no-AI app walks the person through every step (start the game, get to the place, DONE; close the game,
CLOSED; ...) while it changes the settings and measures, its window always on top; no robot.

**Architecture:** A new runner `runner/guided.py` asks the existing tour (`next_step`) what to do, like
`runner/standalone.py`, but every "start / close / get there" action becomes a prompt the window shows. Prompts and
answers pass through two small files per game (`guide.json` written by the runner, `guide-answer.json` written by the
window), handled by `engine/guide.py`. The window shows the prompt as its big line with one button, and stays topmost
while a guided run is up.

**Tech Stack:** Python 3.12 standard library (engine, runner, tests); C# WinForms (app), built by `build.bat`.

**Spec:** `docs/superpowers/specs/2026-12-12-guided-mode-design.md`

## Global Constraints

- Python standard library only in engine/, runner/, toolbox/.
- The app never closes or kills the game in guided mode; the person closes it, the app only checks it is gone.
- A setting file is changed only while the game is closed, after the existing backup.
- Saves are never touched in guided mode (no named-save swap; the person loads their own).
- Every prompt line is one plain sentence; its button's words match it (`DONE`, `CLOSED`, `Skip this place`).
- `DONE` accepted only with fresh frames from the game (meter reading younger than 3 s, fps > 0); `CLOSED` only when
  the game's program is gone (`C.game_running(exe)` false).
- Measuring in guided mode: standing still, `GUIDED_MEASURE_S = 30` seconds, no look-around.
- The Standalone download runs guided mode only; the AI-assisted download offers it as "No AI (you at the controls)".

## Review Focus

1. The person presses DONE before the game draws to the headset (still in a menu, the pretend headset off): refused,
   the line says what is missing, the prompt stays. Test in Task 2.
2. The person presses CLOSED while the game is still closing: refused until it is gone; no file changed meanwhile.
   Test in Task 2.
3. The game crashes or is closed by the person during measuring: the measure is not booked as a result; the tour asks
   to start the game again (the existing report_crash path). Test in Task 3.
4. Stop pressed while the game runs: the runner ends, the game is left running, files are put back only once the game
   is closed (Undo), and the window says so. Test in Task 4.
5. The window is closed and reopened mid-run: the prompt is still on screen (read from `guide.json`), the answer still
   reaches the runner. Test in Task 4 (window state from files only).

---

### Task 1: The prompt exchange (`engine/guide.py`)

**Files:**
- Create: `engine/guide.py`
- Modify: `engine/settings.py` (add `GUIDED_MEASURE_S = 30`, `GUIDE_POLL_S = 0.5`)
- Test: `tests/guide_test.py`

**Interfaces:**
- Produces:
  - `ask(game: str, line: str, why: str = "", buttons: list[str] = ("DONE",)) -> str` writes `<game dir>/guide.json`
    `{"id", "line", "why", "buttons", "since"}` atomically, removes any old answer, returns the new id.
  - `say(game, line, why="") -> str` the same with `buttons=[]` (an information step, e.g. measuring).
  - `answer(game: str, prompt_id: str) -> str | None` the button pressed for that prompt (from `guide-answer.json`
    `{"id", "button"}`), or None.
  - `wait(game, prompt_id, check=None, stop_check=None) -> str | None` polls every `GUIDE_POLL_S`; when an answer
    arrives, calls `check(button) -> str | None` (None = accepted, else the reason); a refusal rewrites the prompt's
    `why` with the reason, clears the answer and keeps waiting. Returns the accepted button, or None when
    `stop_check()` turns true.
  - `clear(game)` removes both files.
  - `frames_fresh(exe) -> str | None` None when the meter's live reading is younger than 3 s with fps > 0, else
    "the game is not drawing to the headset yet".
  - `closed(exe) -> str | None` None when the game's program is gone, else "the game is still running: close it first".

- [ ] **Step 1: Write the failing tests** in `tests/guide_test.py` (temp `OPTIMIZER_DIR`, `OPTIMIZER_FAKE_RUNNING`):
  `ask` then `answer` with a wrong id is None; with the right id returns the button; `wait` with a `check` that refuses
  once then accepts returns `"DONE"` and the prompt's `why` held the refusal reason in between; `wait` returns None
  when `stop_check` is true; `frames_fresh` with no live file says "not drawing", with a fresh `{"fps": 70}` file is
  None, with a 30 s old file says "not drawing"; `closed` with `OPTIMIZER_FAKE_RUNNING=1` refuses, `=0` is None.
- [ ] **Step 2:** `python tests/guide_test.py` fails (no module).
- [ ] **Step 3:** Implement `engine/guide.py` (atomic writes as `tour.save` does: a tmp file then `os.replace`, retried
  on PermissionError).
- [ ] **Step 4:** `python tests/guide_test.py` prints `guide_test: all passed`.
- [ ] **Step 5:** Commit `engine/guide.py engine/settings.py tests/guide_test.py`.

### Task 2: The guided runner (`runner/guided.py`) and a still measure

**Files:**
- Create: `runner/guided.py`
- Modify: `toolbox/tools.py` (`look_and_measure(self, still=False)`: with `still`, `during` sleeps
  `C.GUIDED_MEASURE_S` and returns it instead of the look-around; the tool's schema gains `still: boolean`)
- Modify: `engine/tour.py` (add `skipped(game)`: like `crashed` past its retries: status `unreachable`, leave with
  "skipped by the person")
- Test: `tests/guided_test.py`

**Interfaces:**
- Consumes: Task 1's `ask / say / wait / clear / frames_fresh / closed`; `tools.Box`, `tools.call`.
- Produces: `class Guided(pack_name, target=None, profile=None, headset=False)` with `run() -> int` (0 = done);
  `runner/guided.py <pack> [--target N] [--headset-profile P] [--headset]`; writes `agent/run.json`
  `{"pid", "kind": "guided"}` like standalone.py does.

The step mapping (the tour's `next_step` → what the person is asked):

| next_step `do` | guided action |
|---|---|
| `reach` | game running and `restart` set → prompt "Close the game. Press CLOSED when it is closed." (`CLOSED`, check `closed`). Game not running → prompt "Start the game and go to <place label>. Press DONE when you are standing there." (buttons `DONE`, `Skip this place`; check `frames_fresh`); a pack with no named places says "where you want it tuned". `Skip this place` → `T.skipped`. Then `spot_arrived`. No `spot_reach`, no save swap. |
| `settle_wait` | `say("Stand still and don't touch anything: letting the frame rate settle.")`, then the tool |
| `look_and_measure` | `say("Stand still and don't touch anything: measuring, 30 s.")`, then `look_and_measure(still=True)`; refused because the game stopped → `report_crash` (the tour asks to start it again) |
| `set` | `setting_set`; refused with "quit_game first" → the CLOSED prompt, then `setting_set` again |
| `godmode`, `connector_cost` | skipped, logged ("needs a connector: not in guided mode") |
| `apply_all` | game running → the CLOSED prompt; then `apply_all` |
| `finish` | `result`; `say("All done: the result is in the window. The game is yours again.")`; exit 0 (never quits the game) |
| `stop` | `stop`, `result`, exit 1 |

The first prompt's `why` line says how many starts to expect: `1 + places x settings that need a restart` (from the
pack: `len(SP.active)` and knobs with `restart`), e.g. "about 3 game starts for this game".

- [ ] **Step 1: Write the failing test** `tests/guided_test.py`: `dry_run.prepare(t)`; start `runner/guided.py pretend
  --target 72` as a subprocess; a "person" loop in the test reads `guide.json` and acts: on "Start the game" it first
  answers DONE with no frames (expects the `why` to say "not drawing" and the prompt to stay), then starts the pretend
  game (`tools.Box("pretend").launch_game()` after the runner's preflight) and answers DONE; on "Close the game" it
  answers CLOSED while the game still runs (expects a refusal), then closes it with `G.quit_game` and answers CLOSED.
  Assertions: exit 0, `tour.json` phase `done`, `result.txt` has "WHERE IT STARTED", every save unchanged (sha), no
  `taskkill` in the toolbox log, the runner itself never called `quit_game` or `launch_game` (toolbox log), the last
  prompt says "All done".
- [ ] **Step 2:** It fails (no runner).
- [ ] **Step 3:** Implement `look_and_measure(still=...)`, `T.skipped`, then `runner/guided.py` per the table.
- [ ] **Step 4:** `python tests/guided_test.py` passes; `python tests/tour_test.py`, `tests/toolbox_test.py`,
  `tests/standalone_test.py` still pass.
- [ ] **Step 5:** Commit.

### Task 3: Crash and skip paths

**Files:**
- Modify: `runner/guided.py`
- Test: `tests/guided_test.py` (two more runs in the same file)

- [ ] **Step 1: Write the failing tests:** (a) the person closes the pretend game during the measuring prompt: the run
  goes on, the next prompt is "Start the game ..." again, and the measure is not booked (the spot's `measures` count
  unchanged); (b) the person presses `Skip this place` at the first place: that spot is `unreachable` with "skipped by
  the person", the run still ends `done` (pretend pack has two spots; if it has one, the run ends with "no place left
  to measure" and exit 1, asserted instead).
- [ ] **Step 2:** They fail.
- [ ] **Step 3:** Implement whatever the table's report_crash / skipped rows left out.
- [ ] **Step 4:** All of `tests/guided_test.py` passes.
- [ ] **Step 5:** Commit.

### Task 4: The window: prompt panel, buttons, always on top, Stop

**Files:**
- Modify: `app/Optimizer.cs`
- Modify: `runner/run.py` (`stop(pack)`: when `agent/run.json` says `kind: guided`, end the runner, clear the guide
  files, never quit the game; files are put back now if the game is closed, else print "close the game, then press
  Undo to put every file back")
- Modify: `tests/app_test.ps1`

**Interfaces:**
- Consumes: `guide.json` / `guide-answer.json` (Task 1), `runner/guided.py` (Task 2).
- Produces (window state file for tests, `WriteTestState`): `guide_line`, `guide_buttons` (list), `topmost`,
  `guide_hwnds` (button handles).

- [ ] **Step 1: Write the failing checks** in `app_test.ps1`: with a hand-written `guide.json`
  (`{"id":"t1","line":"Start the game and go to the church.","why":"","buttons":["DONE","Skip this place"]}`) and a
  live pid in `agent/run.json`, the window state shows that line, two guide buttons, `topmost: true`; clicking DONE
  (PostMessage BM_CLICK, as the other app tests do) writes `guide-answer.json` `{"id":"t1","button":"DONE"}`; with no
  guide file, `topmost: false`. Standalone window: the run choice reads "You at the controls (no AI)".
- [ ] **Step 2:** `powershell -File tests/app_test.ps1` fails on those checks.
- [ ] **Step 3:** Implement in `Optimizer.cs`:
  - `RefreshNow`: when `guide.json` exists and the runner pid is alive: `where` = the line (large), `last` = the why,
    up to two `SkinButton`s with the prompt's buttons; `TopMost = true`. Otherwise the buttons hide and `TopMost = false`.
  - A guide button click writes `guide-answer.json` (tmp + move).
  - `StartRun` with no AI starts `runner\guided.py` (both downloads); the status line says "follow the line at the top".
  - The agent list's no-AI entry reads "No AI (you at the controls)"; in Standalone the fixed line reads "You at the
    controls (no AI)".
  - The window never takes focus to come on top (TopMost only, no Activate).
- [ ] **Step 4:** `build.bat` builds; `app_test.ps1` passes.
- [ ] **Step 5:** Commit.

### Task 5: Pack checks, docs, release

**Files:**
- Modify: `engine/pack.py` (`rows()`: `standalone` true for every complete pack, since guided mode needs no route;
  `needs_ai` empty), `runner/standalone.py` stays for `--showcase` and tests but the window no longer starts it
- Modify: `README.md`, `README-standalone.md` (a "How a run goes" section: the steps as the person sees them),
  `CHANGELOG.md`, `app/Optimizer.cs` version, `AGENTS.md` (one line: guided mode is for people, not agents)
- Test: `tests/pack_test.py`, `tests/downloads_test.ps1`

- [ ] **Step 1:** Update `pack_test.py`: Silent Hill 2 and Fallout packs now list as runnable without AI.
- [ ] **Step 2:** It fails.
- [ ] **Step 3:** Implement; write the docs.
- [ ] **Step 4:** Every Python test, `app_test.ps1` and `downloads_test.ps1` pass.
- [ ] **Step 5:** Commit; release 0.1.21 with both downloads (the session's release helper); board row OPT-070
  "guided mode" with the release.

### Task 6: Real runs (Done means)

- [ ] **Step 1:** A guided tour of Village on the Build PC with the pretend headset, Claude in the person's part
  (starting the game from Steam, loading with the keyboard, pressing DONE and CLOSED in the window). Result written.
- [ ] **Step 2:** A Workshop job as a stranger: the Standalone 0.1.21 download, guided mode, Steam allowed, recording
  DURING (the app's window with the game) and AFTER; the clips moved to the editing folder.
