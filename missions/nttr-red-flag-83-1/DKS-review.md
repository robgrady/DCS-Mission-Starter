# Nellis Red Flag 83-1 · Lancer and Ford 1.4.0

**DKS revision 361 reported zero problems, zero warnings and zero flight clashes.** One F-4E Player slot and its AI wingman remain in place. Ford adds four F-14B(U) Client slots. All seven triggers are present. The editor still lists 30 audio notes. Keep all 30 files.

## Multiplayer checks

- The four cold starts are F55, F56, F57 and F58, parking IDs 113, 114, 112 and 111. Their centers are at least 66 m apart. DKS retained all four IDs and coordinates in the export.
- The editor reports stand headings near 130–131 degrees. Its exported `heading` and `psi` fields follow the first route leg, about 358 degrees for heading. This package preserves the actual DKS export. Confirm the physical orientation on the ramp in DCS.
- DKS validated the four GBU-12s on labeled stations 3–6 and the LANTIRN pod on 8B. Those correspond to mission pylon indices 4–7 and 9. All 16 bombs have code 1711. The pod setting needs a cockpit check.
- The GROOM 01 trigger checks Ford independently, even when Lancer is absent. A text warning names the Ford aircraft. Flag 4808 still drives the shared mission failure. The Lancer radio and controller remain separate.
- Both aircraft types follow the same route. Stagger departures and recoveries. DKS’s nominal timings assume no human delay and do not provide runway separation.
- The export changed the mission table and Blue briefing dictionary. All 45 supporting entries, including the ATC controller, audio and kneeboards, match the previous release.

## Cleanup carried forward from 1.3.1

Revision 355 removed the empty editor trigger and the obsolete Lancer11 and Lancer12 clips. Route indices 13 and 14 remain the Lancer boundary calls. The seven recovery clips are unchanged.

## Why the sound notes remain

DKS does not recognize the Lua playback calls as uses of those files. The tests recorded the paths passed to the simulated DCS audio functions across the following scenarios.

| Playback path | Count | Files |
| --- | ---: | --- |
| ATIS and departure radio | 10 | `NellisAlpha.ogg`, seven `ATC_*` files, `EagleGround.ogg` and `EagleTower.ogg` |
| Recovery radio | 7 | Seven `REC_*` files, including the go-around |
| Group audio | 13 | `LancerRamp.ogg`, `Lancer01.ogg` through `Lancer10.ogg`, `Lancer13.ogg` and `Lancer14.ogg` |

The 17 radio clips require correct tuning. The 13 group clips play for Lancer. Some calls depend on a hold, a go-around or a boundary violation. A routine flight will play only a subset.

## Verification

- DKS reported no missing trigger objects, loops, unscanned scripts or flight clashes.
- The editable and compiled route actions match the [route source](../../scripts/simteam_atc/src/LancerRoute.lua). The controller rebuilt from the [source kit](../../scripts/simteam_atc/) matches the embedded file.
- **131 local checks passed** across departure (42), air exercise (34), recovery (32), radio (11), mission structure (3), Lancer boundaries (2) and Ford clients (7). The [Ford checks](../../scripts/simteam_atc/tests/ford_test.lua) cover the four client definitions, payloads, radios, route and each slot’s join, warning, reset and violation sequence.
- All 30 OGG files decoded. Every playback path resolved to an embedded file. The standalone audio and kneeboard images match their exported counterparts.

## Remaining cockpit checks

Host a DCS multiplayer session and verify all four client selections, simultaneous ramp starts, RIO joins and taxi clearance. Check the pod setting and one Ford boundary warning before flying the full sortie.

In DCS, verify reception of Alpha, Eagle’s Ground call before Lancer, and Eagle’s Tower call as the AI approaches 21R. Check the hold-short sequence and the Approach, Tower and Ground handoffs through parking. The local checks simulate DCS calls. They cannot establish headset reception or actual AI taxi paths.
