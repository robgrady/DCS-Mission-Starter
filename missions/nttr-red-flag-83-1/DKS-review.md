# Nellis Red Flag 83-1 · Lancer and Ford 1.6.0

**DKS revision 398 reported zero problems, zero warnings and zero flight clashes.** One F-4E Player slot and its AI wingman remain in place. Ford adds four F-14B(U) Client slots. All seven triggers are present. The editor still lists 43 audio notes. Keep all 43 files.

## Multiplayer checks

- The four cold starts are F55, F56, F57 and F58, parking IDs 113, 114, 112 and 111. Their centers are at least 66 m apart. DKS retained all four IDs and coordinates in the export.
- The editor reports stand headings near 130–131 degrees. Its exported `heading` and `psi` fields follow the first route leg, about 358 degrees for heading. This package preserves the actual DKS export. Confirm the physical orientation on the ramp in DCS.
- DKS accepted all eight occupied stations on the F-14B(U) without conflicts. The exported load on each client includes two AIM-9Ms at 1A and 8A and one AIM-7M at 1B (indices 1, 10 and 2). Each jet retains four GBU-12s on labeled stations 3–6 and the LANTIRN pod on 8B. Those correspond to mission pylon indices 4–7 and 9. All 16 bombs have code 1711. The pod setting needs a cockpit check.
- The GROOM 01 trigger checks Ford independently, even when Lancer is absent. A text warning names the Ford aircraft. Flag 4808 still drives the shared mission failure. Ford and Lancer have separate menus and exchange sequences. They share the Nellis runway and radio frequencies.
- Both aircraft types follow the same route. Stagger departures and recoveries. DKS’s nominal timings assume no human delay and do not provide runway separation.
- Compared with 1.5.0, the only changes to the parsed mission table are the 12 additional missile stores. The Blue task describes the self-defense role. The seven triggers, routes, radios, controller and 43 recordings are unchanged.
- Nine new cards are in `KNEEBOARD/F-14BU/IMAGES/`. The seven original Lancer images moved from the common folder to `KNEEBOARD/F-4E-45MC/IMAGES/` without any changes to their contents. At 144 dpi, guide pages 3–11 and the nine-page Ford PDF matched the exported Ford images pixel for pixel. The guide index, return links and five Heatblur reference links are present.

## Cleanup carried forward from 1.3.1

Revision 355 removed the empty editor trigger and the obsolete Lancer11 and Lancer12 clips. Route indices 13 and 14 remain the Lancer boundary calls. The seven Lancer recovery clips are unchanged.

## Why the sound notes remain

DKS does not recognize the Lua playback calls as uses of those files. The tests recorded the paths passed to the simulated DCS audio functions across the following scenarios.

| Playback path | Count | Files |
| --- | ---: | --- |
| ATIS and departure radio | 10 | `NellisAlpha.ogg`, seven `ATC_*` files, `EagleGround.ogg` and `EagleTower.ogg` |
| Lancer recovery radio | 7 | Seven `REC_*` files, including the go-around |
| Ford radio | 13 | Six departure and seven arrival exchanges, including traffic holds and the go-around. See the [cue sheet](./Ford-radio.md). |
| Group audio | 13 | `LancerRamp.ogg`, `Lancer01.ogg` through `Lancer10.ogg`, `Lancer13.ogg` and `Lancer14.ogg` |

The 30 radio clips require correct tuning. The 13 group clips play for Lancer. Some calls depend on a hold, a go-around or a boundary violation. A routine flight will play only a subset.

## Verification

- DKS reported no missing trigger objects, loops, unscanned scripts or flight clashes.
- The editable and compiled route actions match the [route source](../../scripts/simteam_atc/src/LancerRoute.lua). The controller rebuilt from the [source kit](../../scripts/simteam_atc/) matches the embedded file.
- **147 local checks passed** across departure (42), air exercise (34), recovery (32), radio (11), mission structure (3), Lancer boundaries (2), Ford clients (7) and Ford ATC (16). The [Ford checks](../../scripts/simteam_atc/tests/ford_test.lua) cover the four client definitions, payloads, radios, route and each slot’s join, warning, reset and violation sequence.
- All 43 OGG files decoded. Every playback path resolved to an embedded file. The standalone audio and kneeboard images match their exported counterparts.
- The [Ford ATC tests](../../scripts/simteam_atc/tests/ford_atc_test.lua) exercised each client alone, all four together, a late join, reference loss and rejoin, a split flight, concurrent requests, a stale menu action, departure expiry and competing finals. Both preset banks in all four aircraft matched the simulated transmissions.
- Each Ford recording is mono 44.1 kHz Vorbis. Playback durations in the profile round up to the next hundredth of a second. No additional mission trigger is needed.

## Remaining cockpit checks

Host a DCS multiplayer session and verify all four client selections, simultaneous ramp starts, RIO joins and taxi clearance. Check the correct kneeboard set in each aircraft and both Tomcat seats. Confirm the missile and bomb indications, pod code, a simulated delivery and one Ford boundary warning. Verify the flight reference in Ford ATC status, then listen from an aircraft on the same frequency. Try a missed call and Say again. Test parking at F55–F58, one session with a human RIO and a second run on a dedicated server.

In DCS, verify reception of Alpha, Eagle’s Ground call before Lancer, and Eagle’s Tower call as the AI approaches 21R. Check the hold-short sequence and the Approach, Tower and Ground handoffs through parking. The local checks simulate DCS calls. They cannot establish headset reception or actual AI taxi paths.
