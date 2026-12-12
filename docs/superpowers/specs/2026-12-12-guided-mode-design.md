# Guided mode: the person at the controls, the app walks them through every step (2026-12-12)

*This replaces the first version of this file (screen-checked routes plus an "already in a level" button), which Tefa
turned down the same evening.*

## Why

The no-AI (Standalone) app got a VR game into play by replaying a recorded route on a blind clock. On the Workshop PC
Village took 3½ minutes to start, the presses went into nothing, and the tour could not run (FAULTS F-417). Tefa,
2026-12-12: *"only user at the controls, no robot or o-matic. optimizer must stay on top all the time, user then
follows instructions like - start game and get into level, then press button "DONE" and app goes through the
settings, then asks the user to close the game - when closed press "CLOSED" and so on, walk the user through every
step. it is the most reliable way to do this"*.

## Goals

- The person does everything in the game: starting it, menus, loading, walking to the place, closing it.
- The app does everything else: reads and changes the setting files (with the game closed, after a backup), measures
  every frame with the frame meter, decides what to try next, and writes the result.
- At every moment the app says, in one plain sentence, what to do now, with one button for "done".
- The app's window stays on top of everything the whole time.

## Non-goals

- No robot presses, no recorded routes, no o-matic tools in the Standalone app (the robot route replay and its
  pack steps leave the Standalone app).
- The AI-assisted download keeps its AI-driven tour as it is (an AI agent, not a recorded route).

## Anti-goals

- The app closing or killing the game itself. The person closes it; the app only checks that it is closed.
- A file changed while the game is running.
- A step that waits without saying what it waits for.

## Approaches

Only one fits what was asked: the app as a step-by-step guide. Recorded routes (blind or screen-checked) and a taught
route were considered and turned down by Tefa: they depend on timing or on a robot, and the person at the controls is
the most reliable driver.

## The walk-through

The window, always on top, shows a big **step line**, a short **why** line under it, one **main button** whose words
match the step, and **Stop** (puts every file back). The steps:

1. **Pick** the game, the headset and the frame rate; press **Start**. The app checks the game, the frame meter and
   the pretend headset are installed, backs up every setting file, and records the settings as they are.
2. **"Start the game and get into the level. Press DONE when you are standing in it."** For a pack with named places
   the step names the place ("Village: the church, at the typewriter"); otherwise "where you want it tuned".
   **DONE** is only accepted when the frame meter sees fresh frames from the game; otherwise the line says what is
   missing ("the game is not drawing to the headset yet").
3. **"Stand still and don't touch anything: measuring, 30 s."** A countdown. (Standing still makes two measures of
   the same place comparable.)
4. The app decides the next setting to try.
   - A setting that changes **while the game runs**: changed live, back to step 3.
   - A setting that needs a **restart**: **"Close the game. Press CLOSED when it is closed."** **CLOSED** is only
     accepted when the game's program has really gone. The app changes the file, then step 2 again ("start the game
     and go back to the same place").
5. Repeat until the target holds or nothing more helps (the tour's existing logic, unchanged).
6. **"All done."** The result in the window: where it started, what it tried, what helped, before and after. The last
   step leaves the game in the person's hands (open or closed, as they like).

## My calls (Tefa can overrule)

- **Places:** a pack's named places are offered in order, each with a **Skip this place** button; a game with no
  named places is tuned at one place, wherever the person stands.
- **Measuring:** standing still for 30 s, facing the same way each time ("face the same way as before").
- **Headset:** works with the pretend headset or a real one (the person is at the controls either way); the pretend
  headset stays the default.
- **Restarts are said up front:** at Start the window says roughly how many times the game will need starting
  ("about 3 starts for this game"), from the pack (places x settings that need a restart).
- **Always on top:** the window keeps itself on top (Windows' topmost flag), and the step line is large enough to read
  over a full-screen game's corner.

## Constraints

- Python standard library only in the engine; the window stays C# WinForms.
- Tefa's rules hold: files changed only with the game closed and after a backup; the game is never killed; saves
  never touched (no named-save swap is needed any more: the person loads their own save); music muted; no screen
  effects; both eyes every frame.

## Left to the builder

- The exact words of every step line (plain, short, the window's style).
- How the window keeps on top without stealing the game's keyboard focus.
- Which existing tour code is reused (the tour's state machine already has the phases; guided mode replaces only the
  "reach the place" and "restart" actions with prompts).

## Done means

- A full guided tour of Village on the Build PC, with Claude playing the person's part by hand-presses (no route),
  result written.
- The same on the Workshop PC as a stranger, Standalone download, Steam allowed, recording DURING and AFTER.
- Tests for the step machine (every step, DONE refused without frames, CLOSED refused while the game runs, Stop puts
  files back), released as the next 0.1.x with both downloads.
