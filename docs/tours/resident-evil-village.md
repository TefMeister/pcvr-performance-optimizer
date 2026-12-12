# Resident Evil Village: the first tours, with the AI and with no AI (2026-12-12, pretend headset)

Resident Evil Village (Steam) with REFramework's VR and our Visceral mod as installed on the Build PC, the OpenXR
Simulator set to a **Meta Quest 3** (its full 2064 x 2208 per eye; the meter saw it ask for exactly that), target 72.
One spot: the named save "Village - Church" (the typewriter house, the LEMI in hand), kept from the first Load Game
slot under Auto Save. Pictures: the tour folders' `snapshots` (title, main menu, the load list with the named save
picked, in play, measuring).

## The tests

| when | how | what happened |
| --- | --- | --- |
| 14:03 | **AI** (Claude Code, 0.1.17 + the standalone round) | VR Bench's presses walked title -> main menu -> Load Game -> the named save -> Yes -> chapter card; in play 2 min 20 s after the start; measured; nothing to change; applied; quit by the game's own window; result; shelved. 3.5 min. |
| 14:07 | **no AI** (runner/standalone.py) | the same, by fixed rules: in play at 14:09, measured, done at 14:10. Same verdict. |
| 14:10 | no AI, **Stop** pressed while measuring | found that an old copy of the app (made before the Stop hook for no-AI runs) did not stop the runner; the runner then spun on quit/apply while the game was closing. Both fixed (a closing game is waited for; a refused quit stops the runner). |
| 14:23 | no AI, Stop at the main menu | found **F-395**: Stop ends the runner's whole process tree, and the game, started straight by the runner, was ended with it (a forced close). |
| 14:26 | no AI, Stop at the main menu | after the first fix: the window asked to close was the pretend headset's preview (its title had become "[Screenshot saved ...] OpenXR Simulator"), which ends the program at once. |
| 14:28 | no AI, Stop at the main menu | **right**: "Resident Evil Village" asked to close, the process left 13 s later (its normal shutdown), every save proven back, the lock given back. |

Every run: the saves were copied away first and put back after, proven by hash (the system save, which the game
rewrites at every quit, got its own contents back with the time of now, for Steam Cloud). The one-game lock was free
after each run; no game was left running.

## What it found

| run | average | slowest 1% | late | card |
| --- | --- | --- | --- | --- |
| AI | 76.2 | 56.6 | 0.04% | 64% |
| no AI | 73.8 | 52.8 | 0.27% | 65% |

At a Quest 3's full picture the typewriter house averages above 72, but its slowest frames fall to 53-57 with the
graphics card only two-thirds busy: the **processor** is the limit, so no picture setting can fix it (the result says
so, short by 3.8 ms). REFramework's picture size stayed at 100%. The two runs agree within the usual run-to-run spread.

## What the app could and could not do

- Could: everything above, with no AI too, and snapshots at each key point.
- Could not yet: tune anything here (processor-bound, and the pack has only the picture size); measure more than one
  place (one named save: keep more, e.g. the castle, the village square in daylight, a fight); see a cutscene or a
  death (none came).
- Ideas: more named saves for Village; a processor-side lever for REFramework if one exists (none in its VR config).
