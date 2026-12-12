# Fallout: Tale of Two Wastelands VR: why no tour yet (2026-12-12)

The pack (`packs/fallout-ttw-vr`, 0.1.7) is written and read correctly against the Build PC (the game, Mod Organizer,
the profile `TTW VR - MCP`, its one save, all six HD packs on). No tour was run, for two reasons found while writing it:

1. **Fallout: New Vegas is a 32-bit program** (`FalloutNV.exe`, PE32, i386). The Optimizer's frame meter is a 64-bit
   OpenXR layer only (a 64-bit layer listed for a 32-bit game once stopped a game from starting, so `meter on` refuses
   a 32-bit program). Preflight therefore refuses this pack. Board row `OPT-035`: a 32-bit build of the meter,
   registered for 32-bit games only.
2. **On the pretend headset TTWVR shows its menus but no 3D world** (the project's notes, 2026-11-11: the OpenXR
   Simulator's head reading is valid; the cause was not found). So a tour of this game needs the real headset worn,
   not the pretend one.

## What the app can and cannot do for this game today

- Can: find the game and Mod Organizer, read every HD pack's on/off state in its own profile, switch one off and back
  on with a backup and undo (`mo2_mod`, tested), plan the survey (each pack off for one test at the two worst spots,
  never left off, never applied), and write the result's "keep / a smaller version / without it" lines (tested on
  made-up numbers).
- Cannot yet: measure a frame (32-bit), see the world on the pretend headset, quit the game by anything proven (the
  window close is untried; fnv-mcp's own quit is the console's qqq), or run god mode (the connector would have to
  make the console call).
- Idea: fnv-mcp's `fnv_profile frame` gives the game's own frame rate and where each frame's time goes; a measure
  that comes from the connector instead of the meter would let a survey run before the 32-bit meter exists. Not built.
