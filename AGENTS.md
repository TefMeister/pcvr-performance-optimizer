# AGENTS.md: PCVR Performance Optimizer, for an AI agent

You are an AI agent and someone wants you to run PCVR Performance Optimizer, or to learn how. This page is written for you. The
README is written for the person.


**Guided mode is for people, not agents.** The window's "No AI (you at the controls)" runs `runner/guided.py`, which
walks a person through the steps; an agent drives the toolbox as described below.

## What PCVR Performance Optimizer is

A Windows app that finds the best-looking settings a PC VR game can hold at the headset's frame rate (72, 80, 90,
100, 120 or 144 frames a second, picked by the person). An AI agent does the touring: it launches the game, visits its
heaviest spots, measures every frame there, tunes one setting at a time at the worst spot the graphics card limits,
proves the result on every spot, writes the settings where the game keeps them, and closes the game by its own quit.
The person reads the result.

**You never get a shell, file access or the web for this.** You get two MCP servers (stdio) and nothing else:

1. **PCVR Performance Optimizer's toolbox** (`toolbox/server.py --pack <game>`): one tool per step of the job.
2. **The game's live connector** (UEVR-MCP, the RE Engine MCP, our MCP Game Bridge, fnv-mcp ...), limited to the few
   tools the game pack names (find a menu, press a key, read the log, check the player).

Every rule that protects the person's PC lives inside the toolbox's tools, not in your judgement: a tool refuses what
is not allowed, and its refusal's `say` tells you why. Never try to get around a refusal.

## The job

Your whole instruction is `job/job.md`. In short:

1. `progress`, then `preflight`; not ok: `stop` with its `say`, then `result`, end.
2. `spots_find`; no spot: stop.
3. The loop: `next_step`, do exactly what its `do` says, `next_step` again:
   `reach` (spot_reach, launch_game, walk the pack's `to_play` steps, spot_arrived), `settle_wait`,
   `look_and_measure`, `set` (setting_set), `apply_all`, `finish`, `stop`.
4. When something goes wrong: `report_crash`, `report_death`, three failed launches = stop, anything the job has no
   answer for = stop. Never guess.

## The toolbox's tools

`tools/list` gives each tool with a description written to be enough on its own. The safety rules, in one place:

| tool | refuses when |
| --- | --- |
| `launch_game` | no passing preflight in the last hour; the VR files are missing; a modding session holds the game; the game already runs |
| `spot_reach` | a save swap or a level set for the start, while the game runs (quit first); a connector-call spot while it does not run |
| `setting_set` | a step the setting does not have; a setting not safe to change live while the game runs (quit first) |
| `quit_game` | never refuses to try; it never kills: a game that will not close is reported and needs the person |
| `apply_all` | the game is running |
| `vr_press` | the pack does not use VR Bench's buttons; the game is not running; a button that does not exist |
| `godmode` | the pack has none; already on at this spot |

Settings that put the two eyes at different moments or make motion stepped are never tuned, and a change that makes
the frames uneven is put back even when it was faster (the stepping guard). Report-only settings (Fallout's HD packs)
are measured, never changed. You do not have to remember these: the tools keep them.

## Practise with no game and no headset

`tests/dry_run.py` runs the whole job against a pretend game (a small Python program that answers like a game and
writes made-up frame recordings; it is in the source repository, not the download zip). Nothing real is launched or changed; everything lives in a temp folder.

- The dry run lives in the source repository (github.com/TefMeister/pcvr-performance-optimizer), not in the download zip: clone or
  download the source to practise.
- `python tests/dry_run.py --prepare` sets the pretend world up and prints exactly what to give any agent: one MCP
  server line (JSON, the common `mcpServers` shape), its environment, and the prompt (`job/job.md` plus one line).
  Run your agent with that, then `python tests/dry_run.py --check "<the folder it printed>"`.
- `python tests/dry_run.py --agent claude-code` (or another entry of `runner/agents.json`) does all three by itself.

It passes when: the result is written, the pretend game was closed by its own quit, every save is back as it was,
and the work went through the toolbox.

## A run's options

`python runner/run.py <game> [--agent <name>] [--target 72|80|90|100|120|144] [--headset-profile quest3|quest2]
[--headset]`: the target is the frame rate to hold (the person picks it; the toolbox knows it, you never change it);
the headset profile is the headset the run is tuned for (its picture size and rates; on the pretend headset the
simulator is set to it for the run); `--headset` means the person wears the real headset. The window passes all three.

## Learning a new game

`python runner/run.py --learn "<game>" [--agent <name>] [--notes <folder>] [--project <Lanes project>]
[--connector <name>]` gives you a different, read-only
toolbox (`learn_*` tools) and `job/learn.md`: read the game's notes and folders, then write ONE draft pack with
`learn_draft`, saying for every field where it came from. Every guess is marked for a person to check.

## Which agents are set up

`runner/agents.json`:

- **claude-code**: tested. `--tools ""` takes every built-in tool away; `--strict-mcp-config` and `--allowedTools` leave
  only the two servers.
- **codex** (OpenAI Codex CLI): written from its own docs, **never run yet**. `codex exec` with the prompt on stdin,
  `--sandbox read-only`, `--ignore-user-config`, its shell tool and web search switched off, the MCP servers given with
  `-c mcp_servers.<id>...` and `enabled_tools` as the allow-list. Two things its docs did not confirm are in its note.
- **gemini-cli**: written from its docs, **not started by the runner yet**: the docs show how to give it only our
  servers and tools, not how to switch its own shell and file tools off with nobody there.

To add another agent: an entry in the same shape (`program`, `cmd` with `{program}`, `{mcp_config}`, `{allow}`, or the
format placeholders `{mcp_c}` / `{servers}`, `mcp_format`, `prompt_via`, `docs`, `tested: false`), from that agent's
own public docs. It must be able to: (1) use MCP servers over stdio, (2) run on its own from one prompt, (3) be locked
to those servers' tools only. Say "untested" until it has really run a dry run, and please open an issue saying how it
went.

## Where things are

| path | what |
| --- | --- |
| `job/job.md`, `job/learn.md` | the two jobs, your only instructions |
| `toolbox/` | the MCP servers (`server.py`), the tools (`tools.py`, `learn.py`), the hands on the game (`game.py`) |
| `engine/` | measuring, deciding, the tour's step machine, apply, result, undo |
| `packs/<game>/pack.json` | one per game: launch, way into play, quit, settings, spots, rules, what is still a guess |
| `runner/` | starts an agent with only the two servers (`run.py`, `agents.json`, `connectors.json`) |
| `tests/` | every part's tests; `dry_run.py` for agents |
