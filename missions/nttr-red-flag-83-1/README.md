# Nellis · Lancer and Ford 1.5.0

**[Download the mission](./NTTR-Red-Flag-83-1-Lancer-Ford-1.5.0.miz)** · [Lancer in-flight guide, 9 pages](./Lancer-In-Flight-Guide.pdf) · [Lancer kneeboard, 7 pages](./Lancer-Kneeboards.pdf) · [Listen to Eagle on Ground and Tower](./previews/Eagle-Ground-and-Tower.mp3)

**Choose your flight on the Nevada Test and Training Range.** Lancer is the original F-4E solo exercise. Ford adds four optional F-14B(U) aircraft for multiplayer. Both flights start cold at Nellis, share the route to Belted Peak and return via PLAZA ONE. Each flight has its own recorded ATC calls and F10 menu.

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

**One Ford crew makes the calls for the whole flight.** Open **F10 → Other → Ford ATC → Radio settings and status**. The script tracks the aircraft shown as **Reference**. Any of the four slots can lead. Check the reference again on recovery. Keep the other crews on the same frequency and listen for **Ford One**.

[Ford radio script](./Ford-radio.md) · [Listen to Ford from departure through parking](./previews/Ford-Departure-and-Recovery.mp3) · [Hear the hold and go-around calls](./previews/Ford-Holds-and-Go-Around.mp3)

### Ford radio card

Both Tomcat radios have these presets. **Tune first, then select the numbered request under Ford ATC.** Let the recorded pilot, controller and readback finish. The script can advance even if your radio is mistuned.

| When | Preset · MHz AM | Ford action |
| --- | --- | --- |
| Power on | 11 · 270.100 | Listen to a full ATIS Alpha report. |
| Clearance | 2 · 289.400 | **1 Request departure** for FLEX. Cross FLEX at or below 4,000 ft MSL. |
| Start | 3 · 275.800 | **2 Request start-up**. Wait for approval. If prompted, use **Confirm engines running** only after both engines are running. |
| Taxi | 3 · 275.800 | **3 Request taxi**. Give Eagle and Lancer priority. After Ford’s readback, taxi via Foxtrot and Echo. Hold short of 21R. |
| Takeoff | 4 · 327.000 | Stop at the Echo hold line for at least three seconds. Select **4 Ready for takeoff**. Wait for Ford’s own clearance and readback. If held, stay short and request again when clear. |
| Range | 1 · 305.000 | Coordinate passes at Belted Peak. Overlord is on 8 · 251.475. |
| Inbound | 6 · 279.700 | Recheck Alpha on 11. Tune Approach on 6. Ford ATC returns within 6 NM of NUGET or PLAZA inbound. Select **1 Check in** for PLAZA ONE. |
| Visual | 6 · 279.700 | Maintain 15,000 ft MSL through LSV R-018. Near CRAPS, select **2 Report field in sight** only when visual. Wait for the Tower handoff. |
| Final | 4 · 327.000 | Aligned with 21R at 3–10 NM, verify gear down and select **3 Report final - gear down**. Wait for landing clearance. If waved off, leave final and report on a new final. |
| Rollout | 4 · 327.000 | Stay on Tower for the exit call. Turn right when able and clear the hold line. Do not cross the parallel runway. |
| Parking | 3 · 275.800 | At taxi speed and clear, select **4 Contact Ground**. Return via Foxtrot to F55–F58. Stop for five seconds and stay on Ground for signoff. |

**Missed a call?** Retune and use **Say again** for the last valid exchange. If the frequency is busy, wait for a break and repeat the request. **Return to native ATC** is unavailable while another flight is using scripted ATC at Nellis.

### Shared range

- **Sequence** — Space departures and recoveries with the other crews. Lancer triggers Eagle and the aggressors. The guide, cockpit pages and route clock are for Lancer.
- **Targets** — Share the four trucks. Confirm code 1711 on the pod and coordinate one pass at a time. Texaco is a boom tanker and cannot refuel Ford.
- **Boundary** — Stay outside the Groom Lake Container at all altitudes. Ford receives a group text warning within 3 NM. Entry by either flight fails the mission for everyone. Leave via North Exit and East Return before turning south.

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

## Flight-test status

In-simulator checks remain open for multiplayer and RIO joins, radio reception under engine noise, shared taxi and runway timing, and Ford’s return to the ramp. See the [verification notes](./DKS-review.md).

## Reference files

- [Ford calls and transcripts](../../scripts/simteam_atc/src/FordCalls.lua) · [Ford ATC profile](../../scripts/simteam_atc/src/NellisFord.lua)
- [Kneeboard PNGs](./kneeboards/) and [all 43 OGG recordings](./audio/) for review or editing.
- [Lancer radio listening cut](./previews/Lancer-Full-radio-sequence.mp3) and [individual previews](./previews/). The mission selects calls according to events, position and pilot requests.
- [DKS warning review](./DKS-review.md), [file checksums](./SHA256SUMS) and [SimTeam ATC source and tests](../../scripts/simteam_atc/).

SimTeam ATC 1.5.0 · Dash-One Media · Chart data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). For flight simulation only.
