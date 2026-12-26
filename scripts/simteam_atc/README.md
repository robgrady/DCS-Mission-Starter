# SimTeam ATC · Nellis 1.8.0

**Fly [Lancer and Ford 1.8.0](../../missions/nttr-red-flag-83-1/NTTR-Red-Flag-83-1-Lancer-Ford-1.8.0.miz).** The mission extends SimTeam ATC 1.5.0 with shared ATIS and timed weather. The archive includes departure and recovery scripts, all 51 recordings, seven Lancer cockpit pages and nine Ford pages. No extra hooks or scripts are needed to fly.

## Check ATIS before recovery

Recheck **CH 11 · 270.100 AM** after leaving the range. Tune **CH 6 · 279.700 AM** for PLAZA ONE. Lancer and Ford report the current letter when you select **1 Check in**. A call in progress finishes with its original letter.

| Report | When | Visual report |
| --- | --- | --- |
| Alpha · 1600Z | Launch and early returns | Visibility ten statute miles or more. Report when visual by 10 NM. |
| Bravo · 1620Z | After a range visit | Visibility target eight statute miles in haze. Report when visual by 4.5 NM. |

Either airborne flight can arm the change. If the first aircraft reaches the range before 1620Z, the station changes at 1620Z. If it arrives at or after 1620Z, the station changes one minute later and still reports the 1620Z observation. The weather script requests terrain-wide haze. Both reports use calm wind, altimeter 29.92 and runway 21R. The active report repeats for late arrivals. Restarting the mission restores Alpha.

## Fly Ford

**One to four Tomcats share one Ford ATC menu.** Any occupied F-14B(U) Client slot can lead the radio sequence. Start cold at Nellis F55–F58. Use the [Ford radio script](../../missions/nttr-red-flag-83-1/Ford-radio.md) for the frequencies and F10 commands. Use the [Ford in-flight guide](../../missions/nttr-red-flag-83-1/Ford-In-Flight-Guide.pdf) and start Ford’s clock at its own liftoff.

1. Check the reference aircraft shown at spawn or under **F10 → Other → Ford ATC → Radio settings and status**. That aircraft’s engine event, position and movement drive departure. Have one crew make the requests for the flight. A late join does not transfer the lead.
2. Listen to the current report on 11, request FLEX on 2, then request start-up and taxi on 3. Coordinate spacing with Lancer. Ford’s taxi request does not launch Eagle. At Echo, hold short of 21R for three seconds before calling Tower on 4. Only a clearance addressed to **Ford One** applies to Ford.
3. Follow the shared route. Entry into the Groom Lake Container by **any** Phantom or Tomcat fails the mission for everyone. Exit north, then east, before turning south.
4. Recheck ATIS on 11. The first occupied Ford aircraft inbound within 6 NM of NUGET or PLAZA becomes the recovery reference. Check **Radio settings and status** again. Call Approach on 6 for PLAZA ONE. Report visual only when you see Nellis, then final on 4, gear down and aligned at 3–10 NM. Monitor Tower through rollout. Contact Ground on 3 once clear on the right. Stop at a Ford stand for five seconds for signoff.

## Shared runway and radio calls

- **Tune before requesting.** The AM transmissions can be heard by other crews tuned to that frequency. Menus and progress belong to each group. If another flight has the frequency, wait for a break and request again. A mistuned request can advance. Retune and select **Say again** for the last valid exchange.
- **Hold or go around immediately when directed.** During another transmission the text warning may precede the voice. If held, request again when clear. On a go-around, leave final before reporting a new final. A replay does not extend a clearance.
- **Check the reference after a disconnect.** A replacement aircraft cannot inherit a clearance. Recheck the departure menu on the ramp or rejoin at an inbound gate for recovery.
- **Native ATC affects the whole field.** The scripted controllers mute Nellis while in use. **Return to native ATC** ends the current phase only and is blocked while another flight still uses scripted ATC. Coordinate the switch with the other crew.

## Fly Lancer

**Two Moody Phantoms, four Mavericks each.** Eagle, a two-ship F-15C CAP, departs just ahead of Lancer. Two armed F-5Es can threaten the flight over the northern range. Remain on Flight and watch for the air picture on screen. Lancer still has four trucks to find. Two has no automatic attack task. No air kills are required.

The stock MY68-328 Euro One livery represents the 68th Lightning Lancers. The Phantoms have separate board numbers 010 and 011. This is an authored training scenario. The markings do not establish historical participation on this date or guarantee that painted tail numbers change.

Use the F-4E Phantom II on Nevada. This sortie has a cold Player lead and a High AI wingman. The simulated date is 1 January 1983. Mission times, voices, identifiers and clearances are authored for the exercise. The 81-2 kneeboard and 1981 in-flight guide informed the layout. The numbers on the new pages follow this mission, including Tower on 327.000.

1. Obtain ground power and select COMM CMD green, T/R+G ADF, volume up. Tune CH 11, 270.100 AM and listen for one full Alpha report. The initial cockpit prompt plays once. Alpha loops.
2. Tune CH 2, 289.400. Use **F10 > Other > Lancer ATC > 1 Request departure**. Let the simulated flight lead, Delivery and readback finish.
3. Tune CH 3, 275.800. Select **2 Request start-up**. After approval, start with external air. A lead engine event enables the taxi exchange. If it never arrives, **Confirm engines running** appears 100 seconds after start approval. Use that only once both engines are running.
4. Stay on **Ground CH 3, 275.800** and select **3 Request taxi** once. Remain parked. Eagle One, two F-15Cs at F24 and F22, calls first. Wait for Ground to address Lancer and for your complete readback. Follow both jets via Foxtrot and Echo. The two Hueys have a separate early advisory.
5. Monitor **Tower CH 4, 327.000** immediately after Lancer’s taxi readback. Listen for Eagle as it approaches 21R. Stop at the painted hold line on Echo for at least three seconds. Wait for both Eagles to depart. Select **4 Ready for takeoff** and hold for Lancer’s own clearance and readback. If held, check the runway and request again. Start the route clock at liftoff and switch to Flight CH 1, 305.000.
6. At East Gate check Two and FENCE IN. Expect the F-5Es from west of Belted Peak once Eagle is on station. Keep practice turns north of the Container. Leave via North Exit. Fly East Return before turning south.
7. On return, recheck ATIS on 11 and open **F10 > Other > Lancer ATC** inbound within 6 NM of NUGET or PLAZA. Tune CH 6, 279.700 AM. Check in for PLAZA ONE. The recording assumes two Phantoms at 15,000 feet and uses the current letter. Follow card 04 through R-018. Report the field in sight only when visual. Under Bravo the option stays available to 4.5 NM.
8. After the visual clearance, switch to CH 4, 327.000. Use the runway itself to align with 21R. WP 12 identifies the field. At 3–10 NM, confirm the gear is down before selecting **3 Report final - gear down**. This command is a pilot declaration. The simulation does not read the gear indication or report the wingman’s gear. Wait for landing clearance. For an occupied runway go around, leave final, then report on a new final.
9. Stay on Tower through touchdown. Once the 21R rollout is established, the controller calls the right exit. Clear the hold line on the ramp side. Do not cross the parallel runway. Stay slow and tune Ground CH 3, 275.800. Select **4 Contact Ground**. Taxi via Foxtrot to Fox Row. Park lead at F01 with F03 reserved for Two. Remain stopped for five seconds with COMM powered and listen through the farewell. This is a scripted courtesy exchange.
10. If 03 is active, visual is lost or the exercise cannot continue, coordinate a switch to **Return to native ATC** when available. Native Nellis calls use Enfield 1-1. The voices use Lancer. This package does not direct the AI wingman on the ground.

Tune first. The script transmits AM audio without reading the aircraft receiver. A mistuned request can advance. Use **Say again** to replay the last valid exchange and **Radio settings and status** to recover the next step. Native fallback ends only the current phase. Missing a clearance records an incomplete check or gives a warning. Entry into the Groom Lake boundary still fails the mission.

## How Eagle joins the exercise

Open **Triggers → RAMP + CAP** in DKS for the embedded **LancerGround.lua**. Its last section creates the F-15Cs and F-5Es during play. Eagle’s Ground and Tower exchanges use the same AM transmitter and channels as Lancer. Tune before the calls. Neither group can replay Eagle’s exchange.

* Lancer’s first valid taxi request creates the hot F-15Cs. After both jets register at the expected stands, Eagle calls Ground. Lancer’s exchange waits for the end of that readback and for each jet to move at least 65 m or become airborne. Check visually before moving.
* After Lancer’s readback, allow six seconds to retune. The Tower exchange requires both F-15Cs on the ground, the lead approaching the 21R end on the ramp side, and a clear runway. On another AI route the call may be skipped. DCS chooses the taxi path and runway. The script does not force AI movement or detect receiver tuning.
* The FLEX reminder and Eagle’s calls wait for each other. Eagle’s departure never advances Lancer’s checklist. The optional profile uses the pair’s mission names, a runway-relative approach area, and flag 4834. For other fields adapt these values or omit the preceding calls.
* Tower checks both departures and runway occupancy. After a hold, call again. A blocked stand or failed launch cancels the fighter event and keeps range training available. The controller requests cleanup after 150 seconds waiting at parking or 300 seconds waiting for both departures at the hold. Native ATC bypasses this sequencing.
* The same two jets climb via FLEX and East Gate to cover the range. The F-5s can wait up to 90 seconds after Lancer reaches the gate. If cover is unavailable or Lancer gets too close to the target before the intercept, continue range training. The same Groom Lake boundary applies to both flights. Limits on AI pursuit keep the training area separate from recovery. Already launched weapons may remain in flight.
* The F-5s use an existing Red coalition country (68) for DCS assignment. This is a simulation choice. Eagle uses the internal AI callsign Uzi 2. Four parked F-5s are separate from the airborne pair.

## Listen and compare

[Ford departure and recovery](../../missions/nttr-red-flag-83-1/previews/Ford-Departure-and-Recovery.mp3) · [Ford holds and go-around](../../missions/nttr-red-flag-83-1/previews/Ford-Holds-and-Go-Around.mp3) · [Lancer sequence](../../missions/nttr-red-flag-83-1/previews/Lancer-Full-radio-sequence.mp3) · [Eagle on Ground and Tower](../../missions/nttr-red-flag-83-1/previews/Eagle-Ground-and-Tower.mp3)

Ford has 13 original ElevenLabs exchanges and three Bravo variants. Dale voices Ford One. The returning controllers are Chris on Clearance, Shaun on Ground, Scott on Tower and Eric on Approach. Hayden voices Lancer One and Drew voices Eagle One. The listening cuts shorten waits. The mission uses separate requests, aircraft positions and traffic checks to select calls.

### Voice references

- [Nellis Control Tower, 2019](https://www.dvidshub.net/video/671025/nellis-control-tower) at 00:07–00:11 informed the short taxi instruction.
- [Nellis Tower, 2026](https://www.dvidshub.net/video/1031738/nellis-afb-air-traffic-control-video-story) at 00:02–00:10 informed the grouped takeoff clearance and quick response.
- [Whiteman AFB, Exercise Agile Tiger, 2022](https://www.dvidshub.net/video/840375/whiteman-air-force-base-air-traffic-control-tower-b-roll) at 00:28–00:36 informed the spacing between instructions.

These are performance references from later years. The mission contains original speech only.

[Bravo report and both recoveries](../../missions/nttr-red-flag-83-1/previews/Nellis-Bravo-Preview.mp3) · [Offline radio player](../../missions/nttr-red-flag-83-1/previews/Nellis-Radio.html) · [Ford transcripts](../../missions/nttr-red-flag-83-1/Ford-radio.md)

Calls are original ElevenLabs performances informed by published transcripts. Later USAF and civilian examples illustrate phrase structure. Exact 1983 speech, taxiway names and the Fox Row signoff remain unverified.

## Adapt the framework

**The 1.8.0 archive is the source for this mission.** Read `l10n/DEFAULT/LancerGround.lua` and the route script in the mission’s first trigger from that file. The source kit below builds the earlier framework example. Running its assembler over this release would discard the Bravo switch and restore old timings.

1. Copy src/Nellis.lua into another profile. Supply the editor unit name, numeric group ID, airbase name and fallback ID, one unused six-flag range and a transmitter position above terrain. DCS Vec3 uses x and z on the map and y for altitude. Units are metres. The runway reference is its center. Course is the runway axis in radians from +x toward +z. A hold is a circle or list of circles with x, z and radius. Survey the actual painted line in the simulator.
2. Provide one mono OGG exchange per phase in delivery, startup, taxi and takeoff order. Each includes the request, controller and readback. Set each filename, AM frequency in MHz, preset label, duration rounded up in seconds and optional caption. Set captions=true for transcripts. A busy exchange and a traffic advisory are optional. Change the UHF presets in the aircraft, ATIS, mission text and flight cards together. Preset labels do not program a radio.
3. Build with Python 3 using the commands below. The default includes the Nellis-specific ATIS, cockpit cue, statics, two Hueys and the FLEX movement flag. For another field omit the scene or provide your own via --scene. The optional traffic exchange has a Nellis timing window of 39–53 seconds. Remove it from unrelated profiles.
4. Embed the generated script with one MISSION START / DO SCRIPT FILE action. The 1.8.0 mission includes [51 OGGs](../../missions/nttr-red-flag-83-1/audio/) under `l10n/DEFAULT` including 16 `Ford_*` and eight `REC_*` exchanges. Check the exported ZIP even if the editor labels a dynamically referenced sound unused. Keep one copy of `LancerRoute.lua` in the existing GROOM 01 trigger. Leave route slots 11 and 12 empty and retain guard calls at 13 and 14.
5. For a second group, use [NellisFord.lua](./src/NellisFord.lua) as the example. Match the field name and runway across both profiles. Assign unique group IDs, menu names, client unit names and flag ranges. Include every valid parking position for signoff. Set `--ford-calls` to supply another calls table. The default is `src/FordCalls.lua`.

Run from `scripts/simteam_atc`. The first command assembles the original framework example. The second illustrates a standalone departure using your own field profile.

```sh
python3 src/assemble.py --recovery-profile src/NellisRecovery.lua --ford-profile src/NellisFord.lua --air-exercise src/NellisAir.lua
python3 src/assemble.py --profile myfield.lua --no-scene --out myfield-atc.lua
```

### Controller behavior

- `--recovery-profile` adds Lancer’s arrival. Use `--recovery-calls` to supply another table. `--ford-profile` adds Ford departure and recovery along with [SimTeamField.lua](./src/SimTeamField.lua). Omitting both switches builds a departure-only controller.
- Define join gates, inbound direction, radial and visual reporting points, one active runway, final tolerances, exit side and parking limits. The two Approach calls use an airborne relay near the flight to simulate long-range coverage. Tower and Ground transmit from the airfield.
- The shared controller reserves 21R when a Tower clearance exchange begins. If the aircraft stays at the hold, its takeoff clearance expires 120 seconds after the exchange. Landing clearance expires after 300 seconds if the aircraft is still airborne. The script also checks for ground traffic on the runway and for departing Eagles. It cannot predict uncoordinated arrivals, direct AI taxi or stop an aircraft.
- Each departing group releases control of field radio silence ten seconds after liftoff or 2 NM out. Recovery acquires it at the inbound gates. Nellis returns to its prior radio state only when the last active controller releases it.

## Verify the 1.8.0 mission

Run from `scripts/simteam_atc` with Python 3.9 or newer and LuaJIT on PATH.

```sh
python3 tests/verify_nellis.py
```

The runner verifies the release SHA-256 before reading the scripts and mission table from the archive into a temporary directory. It checks the 51 published audio files, measures Vorbis durations, compares 16 images and exercises the controller against simulated DCS APIs.

| Local check | Coverage |
| --- | --- |
| Archive and aircraft | Startup triggers, parking headings, Ford client slots, Lancer Player and AI, stores and preset banks |
| Flight flow | Departure, recovery, air exercise, route, boundary, radio contention and shared runway |
| 34 ATIS scenarios | Early return, range entry by each aircraft, late arrival, simultaneous requests, disconnects, restart, missing weather functions and broadcast failure |

To run just the framework departure fixtures, use the following commands.

```sh
cd tests
luajit departure_test.lua
luajit departure_test.lua ../src/SimTeamATC.lua -
```

## Flag reference

Ford uses **4840–4845** for departure and **4850–4857** for recovery. Each flag has the same meaning as the Lancer flag 30 numbers lower. The FLEX cue and Eagle sequence follow Lancer only.

| Lancer departure flag | Meaning in the Nellis example |
| --- | --- |
| 4810 | First taxi movement, also arms the existing FLEX cue |
| 4811 | Start exchange complete |
| 4812 | Taxi exchange complete |
| 4813 | Takeoff exchange complete, cleared if occupancy cancels it at the hold |
| 4814 | Hold recognized |
| 4815 | Airborne review, 1 complete or 2 missed or late |

| Lancer recovery flag | Meaning |
| --- | --- |
| 4820 | Active |
| 4821 | Approach check-in complete |
| 4822 | Visual handoff complete |
| 4823 | Landing clearance active until rollout or cancellation |
| 4824 | 21R rollout recognized |
| 4825 | Taxi-in exchange complete |
| 4826 | Fox Row courtesy exchange complete |
| 4827 | Go-around count |

| Traffic flag | Meaning |
| --- | --- |
| 4830 | Eagle status. 0 waiting, 1 both registered at their stands, 2 clear of stands, 3 airborne, 4 finished or unavailable |
| 4831 | ATC requests cleanup |
| 4832 | Lancer taxi request or native handoff releases Eagle |
| 4833 | Air exercise module installed |
| 4834 | Eagle transmitting. Defer the cockpit FLEX reminder until this clears. |

Omit `--air-exercise` for the plain departure and recovery package. The preceding flight is specific to this mission. Review parking IDs, country assignments, trigger zones and player name before adapting it.

## Cockpit acceptance pending

Live client and dedicated-server builds remain untested. On both a player host and a dedicated server, record the DCS and module versions and confirm which seats appear. Try each Ford slot alone, then all four with a human RIO and late arrivals. Verify one menu per flight, a reference change after disconnect, a busy channel, competing runway requests, a go-around and parking at F55–F58. Check that a tuned pilot hears both callsigns and native Nellis remains muted until the last scripted group finishes.

Leave one pilot monitoring CH 11 during the change. Verify a single loop, agreement between cockpits on haze, the current letter on both Approach calls and the visual menu at 6 NM under Bravo. Restart and check Alpha on an early return.

For acceptance in DCS, verify the cold ramp, power and receiver, ATIS loop, a mistuned replay, both engine starts, Two following on taxi, the painted Echo stop point, an occupied-runway retry, the tower handoff, the range calls, Approach on CH 6, visual report, 21R final and go-around, automatic exit, ground handoff, stop at F01, native fallback and all seven pages. Check radio levels under engine noise. Record the DCS build and observed results before calling it flight-tested.

Dash-One Media • Simulation use only
