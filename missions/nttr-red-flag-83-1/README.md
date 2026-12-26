# Nellis · Lancer flight 1.3.1

**[Download the mission](./NTTR-Red-Flag-83-1-Lancer-1.3.1.miz)** · [In-flight guide, 9 pages](./Lancer-In-Flight-Guide.pdf) · [Kneeboard, 7 pages](./Lancer-Kneeboards.pdf) · [Listen to Eagle on Ground and Tower](./previews/Eagle-Ground-and-Tower.mp3)

Lead two Moody F-4Es from a cold start at Nellis to a Maverick exercise at Belted Peak. Eagle departs ahead of you to cover the range. Stay clear of the Groom Lake Container and return via PLAZA ONE.

This fictional Red Flag 83-1 sortie is for **single-player DCS World** with the **Heatblur F-4E Phantom II** and **Nevada Test and Training Range**. You fly lead with an AI wingman. Each Phantom carries four AGM-65Bs. The date, radio calls and clearances are part of the simulation.

## Fly the mission

Download the `.miz` using **Download raw file** on GitHub. Open it in DCS under **Mission**. The audio, cockpit pages and scripts are inside. No hooks or separate audio installation are required.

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

## What changed in 1.3.1

Removed an empty editor trigger and two superseded recovery clips. All seven working triggers, both Groom Lake calls and the current recovery sequence remain in place. The flight guide, kneeboard and radio presets are unchanged.

## Reference files

- [Kneeboard PNGs](./kneeboards/) and [all 30 OGGs with departure and recovery cue lists](./audio/) for review or editing.
- [Full radio listening cut](./previews/Lancer-Full-radio-sequence.mp3) and [individual previews](./previews/). The mission selects calls according to events, position and pilot requests.
- [DKS warning review](./DKS-review.md), [file checksums](./SHA256SUMS) and [SimTeam ATC source and tests](../../scripts/simteam_atc/).

SimTeam ATC 1.3.0 · Dash-One Media · Chart data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). For flight simulation only.
