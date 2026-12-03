# Proud Phantom 1980 group series

Three original, independently playable DCS multiplayer sorties. Each uses two
Heatblur F‑4E Phantom II aircraft at Cairo West on DCS Sinai. Two pilots fly
separate jets. A human WSO can take either rear seat while JESTER covers empty
rear seats. Start with any mission or fly them in the listed order.

| Night | Scenario date | Start | Group objective |
| --- | --- | --- | --- |
| 1. Arrival and orientation | 1980-07-10 | Cold parking, 08:30 | Agree checkpoint calls and compare map naming after recovery. |
| 2. Joint familiarization | 1980-08-20 | Warm parking, 13:20 | Exchange the briefing lead and cross-check the return plan. |
| 3. Closing flight | 1980-10-03 | Warm parking, 17:00 | Close with a two-jet flight and compare one observation per crew. |

Both aircraft follow the named checkpoints in order. Each records a low-speed
stop in the marked home apron. A shared completion cue appears after both.
Landing technique belongs to the crew debrief. Restart the mission to reset
its checkpoints. All flights are unarmed.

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

The first command writes `content/releases/proud_phantom_groups-1.0.0.sspack`.
Use `--out path/to/file.sspack` for another destination. The pack contains the
three native missions, three PDFs, their separately downloadable PNG
kneeboards, and a group guide. The pack manifest holds each sortie’s validated
Builder seed. That seed is a starting point for a new mission. The original
.miz carries the original group layout, progress cues, briefing and kneeboard.
Editable copies keep the two human aircraft in separate native Client groups
for unarmed cold or warm airfield starts.
The pack belongs in the content store and can be installed through Library
administration independently of the application deployment.

## Evidence and remaining tests

The build installs the exact archive in a disposable pack store and queries its
served files. It reads native Lua tables and verifies dates, clock, start and
recovery fields, aircraft, unique parking, radio presets, clean pylons, route
order, checkpoint dependencies, shared completion and embedded kneeboard bytes.

Signed-in guided DKS import passed for the three original mission files. Both
named flights were offered for each and a selected flight imported per mission.
Enter WSO identities manually. The embedded guide predates this check.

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
