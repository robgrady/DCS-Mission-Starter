# Nellis Red Flag 83-1 · Lancer 1.3.1

**DKS revision 355 reported zero problems and zero warnings.** The 30 remaining notes label the sound files as unused. Keep all 30. Tests of the exported Lua recorded a playback call for every file.

## Changes since revision 351

| Item | Result |
| --- | --- |
| Empty “New trigger” | Deleted in DKS. The previous export already omitted it. All seven working triggers retained their editor IDs. |
| Lancer11.ogg and Lancer12.ogg | Removed from DKS, the exported mission and the standalone audio folder. The seven recovery recordings are unchanged. |
| GROOM 01 route script | Removed the two paths, obsolete timing values and an unused caption. IDs 13 and 14 still control the warning and violation calls. |
| Remaining files | All 46 other archive entries match 1.3.0 byte for byte, including the ATC controller, all seven kneeboard images and all 30 active recordings. |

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
- **124 local checks passed** across departure (42), air exercise (34), recovery (32), radio (11), mission structure (3) and boundaries (2). A new radio check fails when a numbered clip is declared but never exercised.
- All 30 OGG files decoded. Every playback path resolved to an embedded file. The standalone audio and kneeboard images match their exported counterparts.

## Remaining cockpit checks

In DCS, verify reception of Alpha, Eagle’s Ground call before Lancer, and Eagle’s Tower call as the AI approaches 21R. Check the hold-short sequence and the Approach, Tower and Ground handoffs through parking. The local checks simulate DCS calls. They cannot establish headset reception or actual AI taxi paths.
