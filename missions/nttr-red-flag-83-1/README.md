# Nellis · Lancer and Ford 1.4.0

**[Download the mission](./NTTR-Red-Flag-83-1-Lancer-Ford-1.4.0.miz)** · [Lancer in-flight guide, 9 pages](./Lancer-In-Flight-Guide.pdf) · [Lancer kneeboard, 7 pages](./Lancer-Kneeboards.pdf) · [Listen to Eagle on Ground and Tower](./previews/Eagle-Ground-and-Tower.mp3)

**Choose your flight on the Nevada Test and Training Range.** Lancer is the original F-4E solo exercise. Ford adds four optional F-14B(U) aircraft for multiplayer. Both flights start cold at Nellis, share the route to Belted Peak and return via PLAZA ONE.

| Slot | Start | Loadout per aircraft |
| --- | --- | --- |
| Lancer lead and AI wingman | F01 and F03 | Four AGM-65Bs |
| Ford 1-1 | F55 | Four GBU-12s and LANTIRN |
| Ford 1-2 | F56 | Four GBU-12s and LANTIRN |
| Ford 1-3 | F57 | Four GBU-12s and LANTIRN |
| Ford 1-4 | F58 | Four GBU-12s and LANTIRN |

Use **Download raw file** on GitHub to save the `.miz`. The aircraft, route, scripts, recordings and seven Lancer cockpit pages are packaged in the mission. No extra hooks are required.

## Join Ford in multiplayer

Host the mission in DCS World. On the blue coalition slot screen choose **Ford 1-1** through **Ford 1-4**. Each is a separate Client aircraft in one flight. Ford crews need [Heatblur’s F-14B(U) Upgrade with the base Tomcat, or the Ultimate Edition](https://www.digitalcombatsimulator.com/en/news/2026-07-24/). Ford is a modern guest flight in a fictional 1983 exercise.

- **Radios** — Both banks carry Flight 1 (305.000), Ground 3 (275.800), Tower 4 (327.000), Approach 6 (279.700), Overlord 8 (251.475) and ATIS 11 (270.100 MHz AM).
- **Sequencing** — Give Eagle and Lancer priority. Coordinate separate departure, range and recovery times. The recorded clearances, F10 menu and timed cockpit cards belong to Lancer. Native ATC can be silent during Lancer’s departure and recovery. Lancer starts the scripted CAP and aggressor sequence.
- **Range** — Ford shares the four practice targets. The bombs use code 1711. Confirm the pod setting in the cockpit and coordinate one pass at a time. Texaco is a boom tanker and cannot refuel Ford.
- **Boundary** — Stay outside the Groom Lake Container at all altitudes. Ford receives a group text warning within 3 NM. Entry by either flight fails the mission for everyone. Leave via North Exit and East Return before turning south. Return to F55–F58.

## Fly Lancer in single-player

Open the mission in DCS with the Heatblur F-4E Phantom II. You fly lead with an AI wingman. Eagle departs just ahead of you. Use the Lancer guide and kneeboard linked above.

With ground power connected, select COMM CMD green, T/R+G ADF and turn up the volume. Use **F10 → Other → Lancer ATC** for the scripted calls.

| When | Preset · MHz AM | What to do |
| --- | --- | --- |
| Before start | 11 · 270.100 | Listen to one full ATIS Alpha report. |
| Delivery | 2 · 289.400 | Request departure. Let the readback finish. |
| Ground | 3 · 275.800 | Request start-up. Once running, request taxi **once**. Stay parked through Eagle’s exchange until Lancer gets its own clearance and finishes the readback. |
| Tower | 4 · 327.000 | Switch after Lancer’s taxi readback. Follow Eagle via Foxtrot and Echo. Stop at the 21R hold line for at least three seconds. Wait for both Eagles to depart, then report ready and wait for Lancer’s own clearance. |
| Airborne | 1 · 305.000 | Start the route clock at liftoff. Follow cards 02 and 03 through the range. |
| Recovery | 6 · 279.700 | Recheck Alpha first. Check in near NUGET or PLAZA. Follow card 04 for the visual, Tower and Ground handoffs. |

Eagle’s Tower call depends on AI movement. Eagle’s clearance applies only to Eagle. See the [full flight instructions](../../scripts/simteam_atc/README.md#fly-lancer) for holds, missed approaches and taxi back.

## Previous cleanup in 1.3.1

Removed an empty editor trigger and two superseded recovery clips. All seven working triggers, both Groom Lake calls and the current recovery sequence remain in place. The flight guide, kneeboard and radio presets are unchanged.

## Reference files

- [Kneeboard PNGs](./kneeboards/) and [all 30 OGGs with departure and recovery cue lists](./audio/) for review or editing.
- [Full radio listening cut](./previews/Lancer-Full-radio-sequence.mp3) and [individual previews](./previews/). The mission selects calls according to events, position and pilot requests.
- [DKS warning review](./DKS-review.md), [file checksums](./SHA256SUMS) and [SimTeam ATC source and tests](../../scripts/simteam_atc/).

SimTeam ATC 1.3.0 · Dash-One Media · Chart data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). For flight simulation only.
