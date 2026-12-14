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

# 2026-12-14: the game's own Graphics settings, the reader, three no-AI runs (pretend headset)

Build PC, Village with the Visceral mod as installed (b239), OpenXR Simulator 1.7.1. Optimizer 0.1.26 (built during
the session). All numbers from the frame meter, 30 s standing still per reading `[measured 2026-12-14]`.

## What the game really uses (the reader, `packs/resident-evil-village/optimizer_live.lua`)

The game's Graphics menu matched config.ini for every setting (Tefa's screenshots, 19:22). The running game differs in
two: anti-aliasing (menu FXAA + TAA, the game NONE) and volumetric lighting (menu High, TransparentBufferQuality NONE):
REFramework's VR forces both off (`VR_ForceAntiAliasing`, `VR_ForceVolumetrics`; its VR.cpp sets TAA / FXAA_TAA to NONE
and the transparent buffer to NONE every frame). Reflections and contact shadows read CUSTOM in the running game for
the menu's On. The game also reports FilmGrainEnable and ChromaticAberration true with the menu's Film Noise off (not
looked at yet: are they drawn?). First reading kept: `village-live-2026-12-14-first.json`. `[measured, n=1]`

In play: a player object exists behind the main menu too (the first in-play check read the main menu's load question
as play); in play now also needs no menu screen drawn in the last second. Screens seen: GUIMainMenu, GUIDialog (the load
question), GUIPCExit (always there in the menu), GUISceneLoading + FadeInOutBlack (loading and the chapter card),
GUICaption / GUITutorial (in play). `[measured, n=1]`

## The runs (no AI, target 72)

| when | headset | place | start | end | changes kept |
| --- | --- | --- | --- | --- | --- |
| 19:33 | Quest 3 (2064 x 2208) | Tefa's spot (light) | 81.7 a second, slowest 1% 62.9, card 64% | the same | none: processor-limited by the old rule |
| 19:47 | Dream Air (3840 x 3552) | Tefa's spot | 63.0, slowest 1% 53.8, card 97% | 83.8, slowest 1% 65.0 | shadows Max -> Low (+3.2 in three steps), picture 100% -> 80% (+12.1), mesh Max -> Low (+5.0) |
| 20:29 | Dream Air | the latest save (Claude driving as the user) | 65.0, slowest 1% 57.9, card 97% | 90.0, slowest 1% 82.4, card 91% | shadows Max -> High (+1.9; Mid gave nothing and went back), picture 100% -> 80% (+23.1: 90% gave 80.5 / 69.5) |

The 20:29 run went past the target (90 for 72): at 90% picture size every frame was on time but the slowest 1% read
69.5 against the 69.8 then asked, and at 90 the card's 91% read as "no room". Fixed in 0.1.26 (95% of the target for
the slowest 1%; a run 15% over the target with its slowest frames at the target has room). With that rule the 20:29
run would have stopped at 90% picture size. `[verified-numerically, the two readings in tests/seen_test.py]`

The Dream Air's picture size is by far the biggest lever in Village; shadows and mesh quality are worth 2-5 a second
each, the rest untried (never reached). The 19:47 run lowered shadows and mesh to Low under the old 97% rule while the
processor was already the limit: with 95% it would likely have stopped earlier. `[inferred-static]`

Menu presses on the pretend headset often need a second press (Tefa's keys and VR Bench's buttons alike, F-453).
