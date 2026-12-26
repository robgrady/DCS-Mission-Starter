# DKS review · Nellis Red Flag 83-1

**Keep the audio.** DKS revision 351 reported zero problems, one warning and 32 notes. The exported mission retains all seven working triggers and all 32 recordings. This review left the DKS design and exported mission unchanged.

## What the editor flagged

| Finding | Evidence | Action |
| --- | --- | --- |
| “New trigger” drops on export | This editor entry has no event, conditions or actions. The other seven triggers have actions and match the exported names. | It is safe to delete just the empty placeholder in the editor. The export already omits it. |
| 32 sounds listed as unused | Lua chooses the sound files at runtime. Local tests traced 30 distinct files into playback calls. All 32 files decoded. | Avoid bulk deletion. Keep the 30 active files. Two legacy files are identified below. |

### Recordings traced in the exported scripts

| Playback path | Count | Files |
| --- | ---: | --- |
| Radio, ATIS and departure | 10 | `NellisAlpha.ogg`, all seven `ATC_*` files, `EagleGround.ogg` and `EagleTower.ogg` |
| Radio, recovery | 7 | All seven `REC_*` files, including the go-around |
| Group audio | 13 | `LancerRamp.ogg`, `Lancer01.ogg` through `Lancer10.ogg`, `Lancer13.ogg` and `Lancer14.ogg` |
| Legacy recovery | 2 | `Lancer11.ogg` and `Lancer12.ogg` are superseded by the recovery controller. They remain in this copy to preserve the export. |

Some calls are alternatives. A normal flight will not play every clip. The 17 radio files use `radioTransmission` and require the correct tuning. The 13 group files use `outSoundForGroup`.

## Additional checks

- DKS reported no missing trigger objects or loops. Both scripts parsed. DKS showed only one side of flags 4810, 4830, 4833 and 4834. The Lua tests observed both reads and writes for each.
- The script checker asked for 11 runtime lookups to be reviewed. They cover group and unit names, zones and flag numbers. The export contains the player group, lead and named route zones. Eagle and Tiger are created at runtime. DKS also flagged `coalition.getCountryCoalition` as absent from its partial API list. The script checks for the [DCS function](https://wiki.hoggit.us/view/DCS_func_getCountryCoalition) before calling it.
- The ATC bundle rebuilt from the [source kit](../../scripts/simteam_atc/) matched the embedded file byte for byte. The route script matched both the editable trigger and the runtime action. Every observed audio path resolved to an embedded file.
- 123 local checks passed using the exported data and simulated DCS calls. They covered departure (42), air traffic and threats (34), recovery (32), radio (10), mission structure (3) and boundary checks (2).
- The seven PNGs in [kneeboards](./kneeboards/) are extracted from the mission. The [printable kneeboard](./Lancer-Kneeboards.pdf) follows the same order.

## Still to check in DCS

Verify cockpit reception of Alpha, Eagle’s Ground exchange before Lancer, and Eagle’s Tower call as the AI reaches 21R. Confirm the hold-short and clearance sequence with actual AI traffic. On return, check Approach, Tower and Ground through parking. Local tests exercise call selection and timing logic. Headset playback, terrain reception and AI taxi paths need an in-simulator flight.
