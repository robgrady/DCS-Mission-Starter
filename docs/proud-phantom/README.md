# Proud Phantom 1980 group series

Three original, independently playable DCS multiplayer sorties. Each uses two
Heatblur F‑4E Phantom II aircraft at Cairo West on DCS Sinai. Two pilots fly
separate jets. A human WSO can take either rear seat while JESTER covers empty
rear seats. Start with any mission or fly them in the listed order.

| Night | Scenario date | Start | Group objective |
| --- | --- | --- | --- |
| 1. Arrival and orientation | 1980-07-10 | Cold parking, 08:30 | Split checkpoint calls, then compare the names each crew saw. |
| 2. Joint familiarization | 1980-08-20 | Warm parking, 13:20 | Hand the return briefing to Springfield and cross-check the plan. |
| 3. Closing flight | 1980-10-03 | Warm parking, 17:00 | Ask the other crew to observe one coordination detail, then agree on one briefing change. |

Each download is a complete exercise. Brief the crew task, follow the named
checkpoints in order, and recover together. Find **HOME APRON** on the DCS
F10 map and stop both aircraft in the marked area. Each aircraft receives its
own stop cue. A shared completion cue follows the second stop. Crews handle
the handoff and debrief themselves. The mission records checkpoint passage
and both stops. If a checkpoint cue is missing, revisit the missed marker.
For a fresh attempt, restart the mission to clear all progress. All flights
are unarmed.

The 1980 deployment history supports the place, aircraft type and July–October
window. The middle date is representative. The missions, parking locations,
routes, weather, markings, equipment fit, and communications were authored for
DCS. Sources and their use travel with the guide and the briefs.

## Build and inspect

From the pinned source checkout with the repository requirements installed:

```sh
PYTHONPATH=.:vendor python scripts/build_proud_phantom_groups.py
PYTHONPATH=.:vendor python scripts/build_proud_phantom_groups.py --check-only
```

The first command writes `content/releases/proud_phantom_groups-1.1.0.sspack`.
Use `--out path/to/file.sspack` for another destination. The pack contains the
three native missions, their printable briefs and kneeboards, and a group guide.
The 1.1.0 collection updates the printable briefs, guide, and editing metadata.
The original .miz files and their embedded kneeboards retain the 1.0.0 bytes
used for the DKS import test.

Each sortie offers an in-exercise weather setting. A weather copy retains the
original aircraft, route, progress rules, briefing, and embedded kneeboard.
The optional Builder seed can still initialize a separate sandbox for deeper
customization. Install the .sspack through Library administration on the app
that serves the catalog.

## Evidence and remaining tests

The build installs the exact archive in a disposable pack store and queries its
served files. It reads native Lua tables and verifies dates, clock, start and
recovery fields, aircraft, unique parking, radio presets, clean pylons, route
order, checkpoint dependencies, shared completion and embedded kneeboard bytes.

Signed-in guided DKS import passed for the three original mission files. Both
named flights were offered for each, and a selected flight imported per mission.
The group guide explains how to add the remaining flight to a DKS package
with **Add Flight → From Miz**. Whole-package planning, crew assignment,
and import of weather copies need their own observations. See the
[import record](DKS-IMPORT.md) and [DKS Designs manual](https://www.digitalkneeboardsimulator.com/manual/designs).

Windows DCS remains an acceptance test. Use the exact release archive and
record its hash, the host topology, and DCS, Sinai and F‑4E versions. For each
mission, check a two-pilot start, a human WSO in the first aircraft, a human WSO
in the second aircraft, and both human WSOs together.
Check empty-seat JESTER, both aircraft’s cues, shared completion and restart.
Use a later session with a different roster to verify independent access.
Confirm which flights, route, map and radios DKS imports and which crew fields
the lead must fill. The guide describes manual import and separate DCS hosting.

Historical references: [USAF chronology](https://www.dafhistory.af.mil/Portals/16/documents/Studies/AFD-090611-104.pdf#page=129),
[Air Mobility Command history](https://www.amc.af.mil/Portals/12/documents/AFD-230814-001.pdf#page=34)
and [GAO report ID-82-15](https://www.gao.gov/assets/id-82-15.pdf#page=43).
