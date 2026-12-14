# Breath of the Wild (Cemu + BetterVR) - tuned by hand, 2026-12-14

Tefa's ask: "push the visuals as far as they can go, prioritize draw distance and seeing things as far as possible,
then resolution". Target first 90, then Tefa chose 72 ("weird i don't like 90 fps, i like 72"). Quest 3 through
Virtual Desktop (recommended view 2112 x 2304), RTX 5080, i5-14600K.

## Found
- The saved picture size ("5360x5760 (2x ...)") was named for an earlier headset picture size: no step matched, so
  Cemu silently ran 1x (portable/log.txt, "Activate graphic pack ... 2120x2280 (1x ...)"). F-455.
- 37 frame-meter registrations left by the app's tests in the OpenXR implicit-layer list (9 still on disk). Removed;
  backup .reg in the backups folder. F-454 (the tests must clean up).
- The bundled Enhancements pack replaces shader cb0e6e8cbec4502a_..._79_ps, which BetterVR's Graphics pack also
  replaces: not used. Its texture filtering lines alone are our pack VR Texture Filtering (16x).
- Crementif's Draw Distance stops at objects 1.5 (about 1.4x as far: the game compares distance squared x (2 - value)).
  Our copy VR Far View adds 1.75 (2x) and 1.9 (about 3x); never 2.0 or more (draws everything).
- Grass value changes density more than reach (Tefa saw no change). Bushes and flowers still pop in: no pack covers
  them; a real fix means finding the game's own foliage distance (a Fable job, parked on Tefa's word).
- Shadows flicker partly by design: BetterVR 0.9.11 reuses the left eye's cascaded shadows for the right eye. Shadow
  draw distance Ultra made it worse (same map spread wider); Very High + 300% is steadier.

## Kept (Tefa 2026-12-14: "played a lot of it and it is really good")
`python tools/botw_settings.py --res 1.75 --set "Terrain, Buildings, Landmarks And Other Objects=Max (1.9, about 3x as far, test)" --set "Grass Distance=Max (0.2, test)" --set "Trees (3D Before Flat Cards)=Max (test)"`
= VR Far View (actors 2x, objects 1.9, trees and grass Max, textures -1), 16x filtering, shadows Very High + 300%,
1.75x (3680 x 4016 per eye), FPS++ 72, Virtual Desktop 72 Hz.

## Measured (our frame meter)
| run | rate | fps | 1% low | late | game work p95 |
|---|---|---|---|---|---|
| 1.75x, far view 1, 90 Hz, 3.5 min | 90 | 87.0 (90.0 once loaded) | 59.5 | 1.7% | 12.1 ms (card 97%) |
| 1.75x, far view 2x, 72 Hz, 3 min | 72 | 71.0 (72.0 last minute) | 59.3 | 0.24% | 13.0 ms (card 80-86%) |
| kept set, 72 Hz, 74 min of play | 72 | 71.7 | 60.3 | 0.09% | 12.2 ms (median of 30 s windows 11.6) |

Room left: about 2 ms of the 13.9 ms frame at the median, less at p95: 2x picture size (1.33x the pixels) would not
hold. This is about the top for 72 on this PC.
