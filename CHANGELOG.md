# Changelog

## 0.1.26, 2026-12-14: Village's own Graphics settings, the game checked, you pick the spot, the end window

Tefa's first two runs of the day on Resident Evil Village (pretend headset, as a Quest 3 and as a Pimax Dream Air).
- **The game's own settings** (OPT-079): Variable Rate Shading, Shadow Quality, Contact Shadows, Ambient Occlusion,
  Screen Space Reflections, Subsurface Scattering, Mesh Quality and Texture Filter Quality, written to config.ini with
  the game closed, beside the headset picture size. Anti-aliasing and Volumetric Lighting are left alone: the VR mod
  switches both off while the game runs, whatever the menu says (measured with the reader below).
- **What the game really uses** (Tefa: "sometimes when files are changed, in game settings still show what was there
  before"): a small reader goes into the game for the run (REFramework, `packs/resident-evil-village/optimizer_live.lua`)
  and comes out at the end. After every start each changed setting is checked against the game's own value; one the
  game did not take is put back and never tuned again (`engine/seen.py`).
- **DONE only in play** (F-420): the same reader tells play from the title screen, the main menu, a dialog and loading.
- **You pick the spot** (Tefa: "player has to decide where to tune the game and can do it in the intro of the game if
  they want to holding Rose"): guided runs never send you to a named place; a spot left over by a cut-off run is struck
  (it made one run measure the same spot twice).
- **Keeps going until it holds** (OPT-080): a setting dropped after one lowering that seemed to buy nothing gets one
  more try before the run gives up (never one the stepping guard refused). Shadows and mesh quality count as lightening
  the processor too.
- **CLOSED means closed** (Tefa: "make sure the game has actually stopped and the icon has dissapeared from the task
  bar"): the game's program, anything else from its folder, and still gone two seconds later.
- **The pretend headset's keys stay in its own window** (Tefa: "i'm clipping through everything"): W A S D typed into
  the game no longer walk the pretend head through walls.
- **The end window** (Tefa: "a clear and simple window that pops up in the end"): ALL DONE!, the frame rate at the start
  and the end, every setting changed (from -> to), the biggest contributors and the small gains.
- **No overshooting the target** (Tefa: "it did tune it to 90 fps, not the target 72"): a run held every frame at 90%
  picture size but its slowest 1% read 69.5 against the 69.8 asked, so it went on to 80% and sat at 90 a second. The
  slowest 1% now has to reach 95% of the target (was 97%), and a run well over the target with its slowest frames at
  the target or above counts as having room even with a busy card (the pretend headset lets a game run on past the
  target, so a busy card there is not a full one).
- The step says "Keep playing" when the game is already running (F-424); the bottom line follows the run's end (F-451);
  after Stop the window no longer thinks a run is going.

## 0.1.25, 2026-12-12: the held hands no longer take the keyboard away

- With the pretend hands held forward, Resident Evil Village showed gamepad prompts and Enter did not always register
  (Tefa: "pressing enter didn't register for a few times again, and instead of a keyboard prompt to continue, i get a
  gamepad one", F-423): a 2 mm wobble kept the controllers "in use". The hands are now held perfectly still; Tefa
  checked it in his run: "worked every time and the hands were pointing correctly without shaking left and right".

## 0.1.24, 2026-12-12: no more black window popping up

- During a guided run with the pretend hands, a black window popped up every second (Tefa: "blck window keeppoppng
  up", F-422): the hands keeper was started with no console, so each of its "is the game still running?" checks opened
  one. It now starts hidden, and the check never opens a window. Test: `tests/hands_test.py`.

## 0.1.23, 2026-12-12: Frozen / crashed, Find game..., hands held forward (Tefa's first own guided run)

- **Frozen / crashed** (OPT-073, Tefa: "a button that says frozen/crashed, so it knows that the data is void and has to
  be measured again from the start of the game"): shown at every guided step; press it twice. The run's readings are
  thrown away, you close the game (Task Manager if it will not close), every file goes back as it was, and the run
  starts over from the first game start. More than three in one run: it stops (the game is not steady enough).
- **Find game...** (OPT-071, Tefa: "must either locate installed games automatically or optionally have a button guide
  the app to the install folder"): games are now also found in GOG Galaxy's and the Epic launcher's lists, besides every
  Steam library; the button beside the Game list takes a game's folder you pick (or the folder above it) and keeps it.
- **The pretend hands held forward** (OPT-072, Tefa: "hands must be pointing forwards like player is holding the gun
  ... without them pointing down. like you did with the evp app"): after "Start the game (pretend headset)", both
  pretend hands are held in the EVP app's gun hold and follow the pretend head; let go when the game closes. Only in
  guided mode (robot runs press menu buttons through the same file). Seen in Resident Evil Village at the church.
- Tests: `tests/find_game_test.py`, `tests/hands_test.py`; guided and window tests cover Frozen / crashed.

## 0.1.22, 2026-12-12: guided mode, from its first real run (OPT-070)

- **Start the game (pretend headset)**: on a "Start the game" step, a button starts the game with the pretend headset
  named for that start only (the design's one launch helper, pressed by you); everything else stays yours.
- When the run changed nothing, it no longer asks you to close the game at the end ("nothing to write").
- First real guided run: Resident Evil Village, the church, Quest 3 at 72 on the pretend headset: 78 a second, the
  slowest frames limited by the processor, so no setting was changed; 2½ minutes, 1 game start.
- Tests: `tests/apply_test.py`; the guided test presses the start button.

## 0.1.21, 2026-12-12: guided mode, you at the controls (OPT-070)

- No AI now means **you at the controls** (Tefa: "only user at the controls, no robot or o-matic"). The window stays on
  top and walks you through every step in one line with one button: start the game and go to the place, **DONE**
  (counted once the game draws to the headset); stand still while it measures (30 s); close the game, **CLOSED**
  (counted once it has gone); **Skip this place**. It never starts, closes or drives the game, never touches a save.
- A game with no named places is tuned wherever you stand.
- The first step says roughly how many game starts the run needs.
- Stop in a guided run leaves your game running; with the game closed, Undo puts every file back.
- Every game with a pack runs without AI now (the robot's menu scripts are no longer needed).
- Tests: `tests/guide_test.py`, `tests/guided_test.py`, guided checks in `tests/app_test.ps1`; the window test now
  needs a freshly built program.

## 0.1.20, 2026-12-12: before / during / after videos (OPT-056)

- A video panel: the frame rate, the slowest frame, late frames, the target, the headset, the picture size the game
  asks for, and every setting (the ones the app changes and, read only, the game's main graphics settings) as they
  are now; rewritten twice a second (`python -m engine.cli overlay <pack>`).
- `runner/showcase_obs.py`: records the pretend headset's picture of the game, the panel and (with `--with-app`) the
  app's window into one 1920 x 1080 video with OBS, in its own OBS profile; never the screen. It refuses an OBS that
  is already open and puts OBS's last-used profile and scenes back when done.
- `runner/standalone.py <pack> --showcase <seconds>`: the game to its first place and a slow look around, then its own
  quit; no setting changed, no tour (the "before" and "after" videos).
- Resident Evil Village's pack lists its main graphics settings for the panel (read only).
- Tests: `tests/overlay_test.py`.

## 0.1.19, 2026-12-12: the Standalone download fixed (a stranger's install; FAULTS F-396, F-397, F-398)

- The installer copies the Standalone marker, so the installed Standalone version opens with no AI (it opened as the
  AI version); installing the AI-assisted download over it takes the marker away again.
- The Standalone zip has its own README (no AI needed, which games, what it does need) and leaves the AI-only files
  out (AGENTS.md, the jobs, the agents list, the learn toolbox).
- The Standalone window: a plain "Runs with no AI" line instead of an AI list with one choice, no Learn hint; the
  headset words plainer ("no particular headset"; "your Meta Quest 3 (Virtual Desktop streamed to it ...)").
- Releases are marked Latest from now on (still 0.x, being built), so the Releases page shows which one to take.
- Tests: `tests/downloads_test.ps1` (both zips, both installs, in a scratch folder).

## 0.1.18 (being built), 2026-12-12: two downloads, AI-assisted and Standalone; Village tested both ways (OPT-038, OPT-050)

- **Standalone (no AI)** (Tefa: "make it into a standalone app ... that doesn't require AI to operate at all"; "there
  must be an option to download both AI assisted and standalone versions of the app"): `runner/standalone.py` walks a
  pack's way into play by fixed rules and drives the same toolbox, with the same safety rules, stopping safely at
  anything it does not know. It runs packs whose way in is fully scripted: Resident Evil Village and The Darkness so
  far; Silent Hill 2 and Fallout still need the AI, and the window says why.
- **Two downloads:** `PCVRPerformanceOptimizer-AI-assisted-<v>.zip` (everything; its AI list now has "No AI
  (standalone)" too) and `PCVRPerformanceOptimizer-Standalone-<v>.zip` (the same app that only runs with no AI: no AI
  list, no Learn; games that need the AI are marked).
- **Snapshots at the key points** (Tefa: "take snapshots of important key points"): the pretend headset's picture,
  half size as PNG, in play at each spot, before each measure and at menu steps a pack marks; in the tour card.
- Pack steps: `loop` (steps again until the game's log says something), `snapshot`, `"optional": true` checks.
  Village and The Darkness were rewritten to be fully scripted.
- **Village tested** on the pretend headset as a Quest 3: a whole tour with the AI and a whole tour with no AI (the
  same verdict: the processor is the limit at the typewriter house), and Stop pressed three times mid-run.
  `docs/tours/resident-evil-village.md`.
- Fixed from those Stop tests (FAULTS F-395): Stop ended the runner's whole process tree and a game started straight
  by the runner went with it; games now start through a short-lived go-between, so Stop can only close a game by its
  own quit. The pretend headset's preview window (its title changes after a snapshot) is never taken for the game's.
  A game already closing is waited for; the standalone runner stops cleanly when a quit is refused; the tour's file is
  written again when Windows holds it a moment.
- Tests: `tests/standalone_test.py` (the whole job with no AI against the pretend game), the window test checks both
  downloads.

## 0.1.17 (being built), 2026-12-12: the Share button and the ways the picture is made (OPT-031, OPT-034)

- **Share...** (Tefa: "help improve the optimizer by sharing the logs with the developer"): opt-in. It shows the exact
  report first (the result, the costs table, the headset, the PC's parts; the login, home folder, PC name and e-mail
  addresses taken out), then opens a ready-filled GitHub issue that the person sends themselves. Nothing is sent from
  the app. `tools/collect_reports.py` (the Keeper round) puts each report on Gold Digger's `optimizer-shared` shelf for
  its game, thanks the sender and closes it.
- **The ways the picture is made** (Tefa: "different renderer options or methods the picture is drawn ... try steam vr
  or openxr"): a `method` setting (one way among several, each a set of file settings, such as a VR mod's rendering
  methods) and a `launch_choice` (a value for the start only). Before tuning, every way is tried once at the tuning
  spot and the fastest one the stepping guard passes is kept; ways that add eye lag or jitter are never tried. A run
  in the real headset compares the OpenXR runtimes on the same connection (the active one and SteamVR); the runtime is
  only given to the game's start, never changed on the PC, and the result says which was fastest. The result lists
  every way with its numbers.
- New: the PC's parts in plain words (`engine/pcinfo.py`). Tests: `tests/share_test.py`, `tests/methods_test.py`.

## 0.1.16 (being built), 2026-12-12: a new name: PCVR Performance Optimizer (formerly The Optimizer)

- Tefa: "we need a more fitting name for what this app does, The Optimizer is too broad"; picked: "PCVR Performance
  Optimizer". The window, the download (`PCVRPerformanceOptimizer-<version>.zip`), the desktop icon (the installer
  takes the old "The Optimizer" icon away), the GitHub page (github.com/TefMeister/pcvr-performance-optimizer; the old
  address redirects), the README, AGENTS.md and the jobs say the new name.
- Kept on purpose: the program (`TheOptimizer.exe`) and its folders (`%LOCALAPPDATA%\Programs\TheOptimizer`,
  `%LOCALAPPDATA%\TheOptimizer`), so earlier runs, their backups and Undo keep working.

## 0.1.15 (being built), 2026-12-12: a headset from public specs: the Pimax Dream Air

- Tefa: "is it possible to somehow simulate a different headset just based on public info about the headset specs?
  especially for pimax dream air". A profile from Pimax's own pages: 3840 x 3552 per eye, 72 / 90 Hz, 102 degrees wide,
  eye tracking, DisplayPort. The pretend headset does not know it, so it is given the full picture and a plain
  102-degree view; the profile, the preflight and the result say it is from public specs, not measured, and that real
  use (below the full panel, eye-tracked foveated rendering) is lighter: a pretend tour is the heavy case.
- Profiles may now carry pretend-headset settings of their own (`sim`), for headsets the simulator has no profile for.

## 0.1.14 (being built), 2026-12-12: from a stranger's look at 0.1.12 (the Workshop PC; FAULTS F-390, F-391, F-392)

- Learn: a grey hint in its box ("a game with no pack: its name"), tips on the box and the button, the empty-name hint
  in a box of its own (the bottom line keeps what it said), and before a learn run a question that says it makes a
  pack for a game with none and runs on your own AI account.
- No game found: the line above the result says so plainly, the empty Game list is greyed, the bottom line is plural
  with several packs, and long lines end in "..." where the window does, with the whole text in a tip (the rules line
  too).
- The rules read in plain words (no SH2-019, r.ScreenPercentage, DK_ switch names).
- AGENTS.md: the dry run is in the source, not the zip; a run's options (--target, --headset-profile, --headset);
  Learn's --agent and --project. The desktop icon no longer says "at 72 frames a second". README's "Use" step 3 reads
  as a sentence again.

## 0.1.13 (being built), 2026-12-12: headset profiles (OPT-037)

- Tefa: "can the app also detect the connected headset and also there be a choice of a button/dropdown list to select
  different headsets". A **Headset** dropdown: Meta Quest 3 and Meta Quest 2 (numbers from Meta's own pages), the one
  found on this PC picked first (Virtual Desktop's settings name the device it last streamed to; the OpenXR runtime is
  said beside it), or "any headset".
- The Target list offers only the picked headset's rates (Quest 3 and Quest 2: 72, 90, 120); the runner refuses any
  other.
- On the pretend headset the OpenXR Simulator is set to the picked headset for the run (its shape, its full picture
  per eye, the target rate) and its own settings are put back after, exactly, on every quit and stop.
- The frame meter asks the runtime once per session for the headset's name and the per-eye picture it wants; the
  result says what the run really saw (with Virtual Desktop the picture follows its streaming quality) and warns when
  it is not the headset picked. Not yet seen in a real game run.
- Tests: `tests/headsets_test.py`; the window test checks the picker.

## 0.1.12 (being built), 2026-12-12: other AI agents can use it, and learn to (the feature round, part 9: OPT-011)

- **AGENTS.md**, written for an AI: what the app is, the two MCP servers it gets and nothing else, the toolbox's tools
  and what each refuses, the job's steps, how to learn a new game, how to practise.
- Every toolbox tool's description now says when to use it, what it refuses and what to do next, so an agent can work
  from `tools/list` alone.
- `tests/dry_run.py --prepare` sets up the pretend game and prints exactly what ANY agent needs (the one MCP server,
  its environment, the prompt); `--check <folder>` judges the run afterwards. `--agent <name>` still does it all.
- `runner/agents.json`: **codex** (OpenAI Codex CLI) from its own docs: `codex exec` from stdin, read-only sandbox, its
  shell tool and web search off, the servers as `-c mcp_servers...` with an allow-list; never run yet. **gemini-cli**
  from its docs: its settings file is written (only our servers, the connector's tools allow-listed), but the runner
  will not start it until its own shell and file tools can be switched off. Both say untested; README points at
  AGENTS.md.
- **The result tells the story** (OPT-036, Tefa: "log the beginning fps and graphics settings and then after the run
  has ended, what it found and what made the improvements, if at all"): WHERE IT STARTED (every setting, every place's
  frame rate, slowest 1%, late frames and card load at the first visit), WHAT IT TRIED, AND WHAT HELPED (each change
  with its numbers before and after, kept or put back and why), BEFORE AND AFTER for each place, and how many places
  ended better.
- Fixed from the whole-job check: after the stepping guard refused a change, `look_and_measure` reported the new
  verdict beside the older measure's numbers (the AI rightly stopped); it now reports each measure's own numbers.
- Fixed from The Darkness tour: the final lap no longer restarts the game for the place it already stands at.
- The first whole tour of a second game: The Darkness on the pretend headset (`docs/tours/the-darkness.md`).

## 0.1.11 (being built), 2026-12-12: each game's rules in the window (the feature round, part 8: OPT-010)

- The picked game's rules (its floors: "DLSS never below Balanced", "view distance never lowered", "no screen effects
  in VR") are shown on a line of their own under the pickers, all of them in its tip; the result lists them too, as
  kept. The Silent Hill 2 pack got its rules written in.
- From the second The Darkness tour: the game's log floods (about 1,200 lines a second), so the AI could not see the
  level jump through the connector's last lines. New toolbox tool `wait_log` reads the game's own log files since the
  launch; The Darkness pack's route now goes X, look for the jump, else A (the save notice), as the project's own
  level-jump tool does. The start fix of 0.1.10 was seen working (the game started; the Game Bridge's quit closed it).

## 0.1.10 (being built), 2026-12-12: every tour shelved for Gold Digger (the feature round, part 7: OPT-009)

- Every tour, finished or stopped, leaves a **tour card** (`<The Optimizer's folder>\<game>\tours\<when>`): the whole
  tour, the result, the spots, the spot markers, and `costs.tsv`, one line per change with the frame rate, slowest 1%
  and pacing before and after and the ms a frame it cost or saved (the survey's packs too): the table that lets what
  each setting costs be learned across games.
- With Lanes on the PC, Gold Digger gets the card on its own shelf, `optimizer`, under the game's Lanes project
  (`gd.py add`); without it the card stays and the result says where. Once per tour; the pretend game never.
- Fixed (FAULTS F-383, the first The Darkness tour): a start script (.ps1) was started detached, and PowerShell with no
  console does nothing: three starts, no game. Scripts now start without a window. A stop with no game running also
  switches VR Bench off again and gives its one-game lock back.
- Tests: `tests/shelve_test.py`.

## 0.1.9 (being built), 2026-12-12: the stepping guard (the feature round, part 6: OPT-008)

- A setting a pack marks `adds_eye_lag` or `adds_jitter` (alternate-eye rendering and the like) is never a lever: the
  tour never touches it, faster or not, and the result says why.
- Every measure now has a pacing number (`uneven_pct`: how often a frame took a very different time from the one
  before; the same average frame rate can hide stepped motion). A change that raises it by 3 points or more is refused
  and put back at once, even when it was faster, and never tried again.
- When Lanes' BeG0nE is on the PC, its Camera Jitter verdict for the game's newest session is quoted in the result.
- Tests: `tests/guard_test.py`.

## 0.1.8 (being built), 2026-12-12: "learn this game" (the feature round, part 5: OPT-007)

- Type a new game's name in the window and press **Learn**: an AI drafts its game pack by itself from the game's notes
  (a notes folder, or Lanes' board, dossier and KNOWN.md files for the game), its own folders (Steam, AppData,
  Documents\My Games: listed, small text files read) and, when named, a live connector's look-only tools
  (`runner/connectors.json`). Nothing is launched or changed; it writes one draft (`<The Optimizer's folder>\drafts`).
- Every field of the draft must say where it came from (a note, a folder, the connector, or a guess); every guess goes
  on the draft's list of lines for a person to check by itself. The draft shows in the Game list as
  "(draft: N lines to check)"; a tour of it says so in its preflight. `job/learn.md` is the learning job, for any AI.
- Preflight also says when a finished pack still has lines not yet seen working (its `unchecked` list).
- Tests: `tests/learn_test.py` (24 checks: the read-only rules, the guess marks, the server and the runner).

## 0.1.7 (being built), 2026-12-12: three new game packs (the feature round, part 4: OPT-004, OPT-005, OPT-006)

- **The Darkness** (our PC port): levels opened by the developer menu's own jump at the start (five places, never the
  three that sit black), VR Bench's pretend buttons past the title, the Game Bridge's own quit (the window close as a
  fallback), the drawing size (`draw_resolution_scale_x/y`, 1 x 1 to 3 x 3) as the one lever: lower where busy, higher
  where there is room.
- **Resident Evil Village** (REFramework's VR): named saves only (a library you keep with `engine.cli saves keep`; each
  swapped in where Load Game's first slot loads it, every save copied away first and put back proven by hash, given
  the time of now so Steam Cloud keeps your own), VR Bench's buttons through the menus, the window close as its own
  quit, REFramework's headset picture size as the lever. DLSS off and no eye lag are rules, never levers.
- **Fallout: Tale of Two Wastelands VR**: report only. Each HD pack (NMC textures, both flora overhauls, the water,
  our far-view LOD) is turned off for one test at the two worst spots and put back; the result says what it costs
  where. Never removes a mod; only the `TTW VR - MCP` profile. Waits for a 32-bit frame meter and the real headset.
- New in the toolbox for them: spots by a level given at the start, by a connector call the AI makes word for word,
  and by named save; `vr_press` (VR Bench's buttons); quits through the Game Bridge or the game's own window; crash
  logs that are a new file each run; a headset-only start script and environment; a Mod Organizer mod switch
  (`mo2_mod`); the report-only survey phase. Every pack carries its game's `rules` and what is still `unchecked`.
- Tests: `tests/reach_test.py` (33 checks) and the three packs in `tests/pack_test.py`.

## 0.1.6 (being built), 2026-12-12: setting kinds for our own-engine ports (the feature round, part 3: OPT-003)

- Three new kinds of setting, so one pack style covers The Darkness, Condemned 2, Prototype and Hard Reset:
  `toml` (a key in a TOML file, such as ReXGlue's `draw_resolution_scale_x`; comments and quotes kept), `env_script`
  (a switch in a start script's environment, `$env:NAME = "value"` in a .ps1 or `set NAME=value` in a .bat; a missing
  one is added just before the line that starts the game), and `bridge_value` (a value read and changed live through
  our MCP Game Bridge's pipe, `live: game_bridge`).
- `toml` and `env_script` may set several keys with one step (`keys` and steps such as "2,3").
- A live value's lasting home may be another kind of setting (`keep: {kind, file, key}`): a Game Bridge value kept as
  a start-script switch is read from there while the game is closed, and written there by apply.
- Tests: `tests/kinds_test.py` (36 checks, with a pretend Game Bridge pipe answering in the bridge's own protocol).

## 0.1.5 (being built), 2026-12-12: the refresh-rate target (the feature round, part 2: OPT-002)

- **Target** in the window: 72, 80, 90, 100, 120 or 144 frames a second (Tefa: "there has to be option for the refresh
  rate up to 144"). The tour holds the picked rate instead of a fixed 72; the AI's prompt, the toolbox (its server
  line), preflight, the progress line ("holding 90 a second"), every verdict and the result say it. The window
  remembers the last pick per game. Any other number is refused in plain words.
- The result says when the headset ran slower than the target (it cannot show more frames than its own rate).
- README: the target, why Windows may say "Unknown Publisher", and how to take The Optimizer off (FAULTS F-382).
- Faults about The Optimizer now go on its own board (`the-optimizer`, feature IDs OPT-...; part 1, OPT-001).
- Tests: `tests/target_test.py` (21 checks); the window test checks the picker.

## 0.1.4 (being built), 2026-12-12: from the stranger re-test of 0.1.3 (the Workshop PC)

- The "no game" line is short enough to be shown whole (0.1.3's was cut off before it said where to look).
- README, "What it needs": says at the top that a tour cannot run outside our PCs yet (the only pack needs our
  unreleased Silent Hill 2 VR launcher); the VR mod, its connector and Steam listed; the real headset only if you want
  to wear it; Claude Code installed and signed in; what Lanes is (not needed); where `packs` is; the frame meter needs
  nothing from you.

## 0.1.3 (being built), 2026-12-12: fixes from the first stranger install (the Workshop PC, a fresh user)

- `install.ps1` started by "Run with PowerShell" waits for Enter at the end, so its last line (installed, or why not)
  can be read; a Python that is installed but not on PATH gets its own hint.
- The window names the packs whose game was not found ("there is a pack for Silent Hill 2, but that game was not found
  here") instead of "no game here has a pack yet".
- Greyed-out buttons look greyed out (Start and Stop kept their green and red when off).
- The headset box says what it does: "I'll wear the headset (the whole run)" (it said "for the final lap").
- README: Python on PATH, the pretend headset (OpenXR Simulator) listed as needed, "Where it looks" for the game and
  its VR mod, and which files are only in the source, not the zip.
- The release zip stores its folders with forward slashes (some unzip tools warned about backslashes).

## 0.1.2 (being built), 2026-12-11: fixes from the first real-headset tour of Silent Hill 2 (FAULTS.md F-037, F-038, F-045, F-046)

- A lowering that does not move the frame rate, the slowest frames or the late frames (by 0.5 a second, or 1 point of
  late frames) is taken back at once and that setting is not lowered again: the headset picture at 90% was kept though
  it changed the slowest frames from 66.1 to 66.2 only.
- A run with "I'll wear the headset" says "the real headset" in its result (preflight's choice reaches the tour, and
  `launch_game` puts it right).
- `report_crash` books a stop with no crash sign (no crash line in the log, no crash reporter up) as a stop: the spot is
  tried again (up to 3 stops) instead of being dropped for good after two.
- `launch_game` closes a crash reporter left up from an earlier crash first (a polite close, then ended: Unreal's
  reporter ignores the polite one): two starts after a crash sat 3 minutes while it was up. What else blocked those
  starts is not known yet.
- `install.ps1` builds first when the source is newer than the last build, and stops before copying anything while
  The Optimizer's window is open (it never closes it: a run may be going).
- The window says 0.1.2 (it still said 0.1.0); its test reads the number from the app instead of a fixed one.
- `tools/make_zip.ps1` makes the release zip: it drops Python's cache files (they hold the full path of the PC that
  made them) and refuses to zip if a home-folder path or login is left. The 0.1.0 zip had such cache files; it was
  swapped for a clean copy on 2026-12-12.

## 0.1.1 (being built), 2026-11-21: fixes from the first look inside Silent Hill 2

- The frame meter no longer locks its own frame file while the game runs: the toolbox measures exactly then, and every
  measure would have failed. The reader also waits a moment and tries again if an older meter holds the file.
- A new `wait` tool (at most 30 s a call): the AI had no way to pause while the game loads.
- "Steady" before measuring now means the frame rate stopped moving, not "no missed frames" (on a 90 Hz pretend headset a
  game at 65 a second misses for good, so every settle ran its full minute).
- A pack can name the only connector tools the AI may use (`allow_tools`); Silent Hill 2's names six.
- The job file says the pack's own way into play (such as a menu's Continue) is the one allowed use of the connector for
  loading.
- The Lanes session that holds a game can start a run on it itself (`OPTIMIZER_RUN_BY_LANES_SESSION`).
- Silent Hill 2's pack: the way into play checked live and rewritten so each step can be done and checked through the
  connector (no VR trigger: the connector cannot pull one, and Enter passes the prompt); the crash sign is UEVR's
  exception-handler line (the old one is also written in starts that do not crash); the console's `god` does nothing in
  this game, so it stays without god mode.
- Silent Hill 2's save swapper puts the chosen slot over every other slot, not only the newest: Continue follows the slot
  last used, so on the first run every spot loaded the same prison armory.
- Silent Hill 2's way into play also checks for the character after each Enter: with the real headset the Enter presses
  chose CONTINUE on the main menu before the AI saw the menu.
- The frame meter counts the calls it sees (waits, frames handed in, sessions) in its live file, keeps a frame from the
  waits when no hand-in is seen, and keeps writing while any session is open. With them it found why Silent Hill 2's
  headset runs sometimes measured nothing: another OpenXR layer on the PC (Window View) took the frame calls past it
  after the first frame (1 wait, 0 frames; 12 of 12 starts clean with that layer off, 8 start crashes in 19 with it on).
- The window no longer counts a spot not yet visited as done. The first run is written down in
  `docs/first-run-silent-hill-2-2026-11-21.md`.

## 0.1.0 (being built), 2026-11-21

- The tuning engine moved over from Lanes' Tune-o-matiC, without the part that changed settings while playing (Tefa:
  "please remove for now").
- Start values are read from the running game first, then the game's own settings file; a setting is changed live
  only when it is marked safe live; undo never sends anything to a running game.
- Game packs, and the first one: Silent Hill 2 (the remake, in UEVR).
- The tour: every spot visited, looked around at and measured; the worst spot the graphics card limits is where it
  tunes; a final lap proves the result on every spot; the settings are written where the game keeps them.
- The toolbox (an MCP server), the job file, and the runner: tested with Claude Code against a pretend game.
- The window.
- Not yet run in a real game.
