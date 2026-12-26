# SimTeam ATC 1.3.0

The [Lancer and Ford 1.4.0 mission](../../missions/nttr-red-flag-83-1/) uses the SimTeam ATC 1.3.0 controller inside DCS. The exported mission already includes the departure and recovery controllers, radio recordings and seven cockpit pages. The source kit is for mission authors. No Saved Games hooks or extra scripts are needed to fly.

Ford 1-1 through Ford 1-4 are additional F-14B(U) Client aircraft. Ford shares the Groom Lake restriction but has no Lancer ATC menu. See the [multiplayer flight notes](../../missions/nttr-red-flag-83-1/README.md#join-ford-in-multiplayer).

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
7. On return, check Alpha and open **F10 > Other > Lancer ATC** inbound within 6 NM of NUGET or PLAZA. Tune CH 6, 279.700 AM. Check in for PLAZA ONE. The recording assumes two Phantoms at 15,000 feet with Alpha. Follow card 04 through R-018. Only report the field in sight when visual near CRAPS.
8. After the visual clearance, switch to CH 4, 327.000. Use the runway itself to align with 21R. WP 12 identifies the field. At 3–10 NM, confirm the gear is down before selecting **3 Report final - gear down**. This command is a pilot declaration. The simulation does not read the gear indication or report the wingman’s gear. Wait for landing clearance. For an occupied runway go around, leave final, then report on a new final.
9. Stay on Tower through touchdown. Once the 21R rollout is established, the controller calls the right exit. Clear the hold line on the ramp side. Do not cross the parallel runway. Stay slow and tune Ground CH 3, 275.800. Select **4 Contact Ground**. Taxi via Foxtrot to Fox Row. Park lead at F01 with F03 reserved for Two. Remain stopped for five seconds with COMM powered and listen through the farewell. This is a scripted courtesy exchange.
10. If 03 is active, visual is lost or the exercise cannot continue, use **Return to native ATC**. Native Nellis calls use Enfield 1-1. The voices use Lancer. This package does not direct the AI wingman on the ground.

Tune first. The script transmits AM audio without reading the aircraft receiver. A mistuned request can advance. Use **Say again** to replay the last valid exchange and **Radio settings and status** to recover the next step. Native fallback ends only the current phase. Missing a clearance records an incomplete check or gives a warning. Entry into the Groom Lake boundary still fails the mission.

## How Eagle joins the exercise

Open **Triggers → RAMP + CAP** in DKS for the embedded **LancerGround.lua**. Its last section creates the F-15Cs and F-5Es during play. Eagle’s Ground and Tower exchanges use the same AM transmitter and channels as Lancer. Tune before the calls. **Say again** repeats only the current Lancer exchange.

* The first valid taxi request creates the hot F-15Cs. After both jets register at the expected stands, Eagle calls Ground. Lancer’s exchange waits for the end of that readback and for each jet to move at least 65 m or become airborne. Check visually before moving.
* After Lancer’s readback, allow six seconds to retune. The Tower exchange requires both F-15Cs on the ground, the lead approaching the 21R end on the ramp side, and a clear runway. On another AI route the call may be skipped. DCS chooses the taxi path and runway. The script does not force AI movement or detect receiver tuning.
* The FLEX reminder and Eagle’s calls wait for each other. Eagle’s departure never advances Lancer’s checklist. The optional profile uses the pair’s mission names, a runway-relative approach area, and flag 4834. For other fields adapt these values or omit the preceding calls.
* Tower checks both departures and runway occupancy. After a hold, call again. A blocked stand or failed launch cancels the fighter event and keeps range training available. The controller requests cleanup after 150 seconds waiting at parking or 300 seconds waiting for both departures at the hold. Native ATC bypasses this sequencing.
* The same two jets climb via FLEX and East Gate to cover the range. The F-5s can wait up to 90 seconds after Lancer reaches the gate. If cover is unavailable or Lancer gets too close to the target before the intercept, continue range training. Entry into the Groom Lake Container by either Phantom still fails the mission. Limits on AI pursuit keep the training area separate from recovery. Already launched weapons may remain in flight.
* The F-5s use an existing Red coalition country (68) for DCS assignment. This is a simulation choice. Eagle uses the internal AI callsign Uzi 2. Four parked F-5s are separate from the airborne pair.

## Listen and compare

Open **Lancer - Who is on the radio.html** for a 54-second comparison. Drew voices Eagle One, Hayden voices Lancer One, Shaun works Ground and Scott works Tower. Select any line. The flight’s internal DCS identifier is Uzi 2, and the authored voice callsign is Eagle One.

The previews shorten waits between transmissions. The hold, interruption, go-around and Guard calls have separate previews. All existing recordings including the prerecorded Alpha loop remain unchanged. The two new original ElevenLabs exchanges use the same radio processing as the prior release.

### Voice references

- [Nellis Control Tower, 2019](https://www.dvidshub.net/video/671025/nellis-control-tower) at 00:07–00:11 informed the short taxi instruction.
- [Nellis Tower, 2026](https://www.dvidshub.net/video/1031738/nellis-afb-air-traffic-control-video-story) at 00:02–00:10 informed the grouped takeoff clearance and quick response.
- [Whiteman AFB, Exercise Agile Tiger, 2022](https://www.dvidshub.net/video/840375/whiteman-air-force-base-air-traffic-control-tower-b-roll) at 00:28–00:36 informed the spacing between instructions.

These are performance references from later years. The mission contains original speech only.

Open the companion Nellis radio log for time-stamped exchanges, synchronized audio, links and excerpts. Calls are original ElevenLabs performances informed by published transcripts. Later USAF and civilian examples illustrate phrase structure. Exact 1983 speech, taxiway names and the Fox Row signoff remain unverified. Short dry sidetone clicks distinguish Lancer from received calls, which have a softer burst of squelch. The ATIS loop and pre-power prompt have no switch effects.

## Adapt the framework

1. Copy src/Nellis.lua into another profile. Supply the editor unit name, numeric group ID, airbase name and fallback ID, one unused six-flag range and a transmitter position above terrain. DCS Vec3 uses x and z on the map and y for altitude. Units are metres. The runway reference is its center. Course is the runway axis in radians from +x toward +z. A hold is a circle or list of circles with x, z and radius. Survey the actual painted line in the simulator.
2. Provide one mono OGG exchange per phase in delivery, startup, taxi and takeoff order. Each includes the request, controller and readback. Set each filename, AM frequency in MHz, preset label, duration rounded up in seconds and optional caption. Set captions=true for transcripts. A busy exchange and a traffic advisory are optional. Change the UHF presets in the aircraft, ATIS, mission text and flight cards together. Preset labels do not program a radio.
3. Build with Python 3 using the commands below. The default includes the Nellis-specific ATIS, cockpit cue, statics, two Hueys and the FLEX movement flag. For another field omit the scene or provide your own via --scene. The optional traffic exchange has a Nellis timing window of 39–53 seconds. Remove it from unrelated profiles.
4. Embed the generated Lua file using one MISSION START / DO SCRIPT FILE. Include the OGG files under l10n/DEFAULT in the mission. The audio folder holds the 30 active files, including an immediate Tower interruption when a conflict appears during an existing clearance. Check the exported ZIP even if the editor labels a dynamically referenced sound unused. For the supplied mission the separate LancerRoute.lua is embedded in the existing GROOM 01 trigger. Do not install a second copy. In Lancer 1.3.1, route slots 11 and 12 are intentionally empty. Keep guard calls 13 and 14 at their original indices. The seven `REC_*` clips handle recovery.
5. Test only one controlling group per airfield. F10 menus are group-scoped. Radio transmissions are audible to tuned listeners. The departure engine restores the previous field-wide radio state after ten seconds airborne or 2 NM out. Recovery acquires it separately at the inbound gates and restores it at completion, cancellation, diversion, loss of lead or a detected fault. The script checks ground units inside the runway rectangle. It cannot predict arrivals, direct AI taxi or stop a pilot physically. Keep other departures deconflicted. This profile controls Lancer only. Ford pilots coordinate separately.

```sh
python3 src/assemble.py --recovery-profile src/NellisRecovery.lua --air-exercise src/NellisAir.lua
python3 src/assemble.py --profile myfield.lua --no-scene --out myfield-atc.lua
```

The custom arrival needs SimTeamRecovery.lua, a calls table such as RecoveryCalls.lua and an arrival profile. Use --recovery-profile and optionally --recovery-calls. Without --recovery-profile the assembler builds departure only. Define join gates, inbound direction, the radial and sight points, one active runway, final tolerances, the ramp side and parking radius for each exercise. The two Approach calls use a local airborne transmitter to simulate long-range coverage in terrain. Tower and Ground transmit from the airfield. The controller uses fixed phrases for this exercise.

## Test the default example

```sh
python3 src/assemble.py --recovery-profile src/NellisRecovery.lua --air-exercise src/NellisAir.lua
cd tests
luajit departure_test.lua
luajit departure_test.lua ../src/SimTeamATC.lua -
luajit departure_test.lua ../src/LancerGround.lua --bundle
luajit recovery_test.lua ../src/LancerGround.lua
luajit air_test.lua ../src/LancerGround.lua
# With the mission table extracted from the trusted .miz
luajit radio_test.lua /path/to/mission ../src/LancerRoute.lua
luajit ford_test.lua /path/to/mission
```

| Flag | Meaning in the Nellis example |
| --- | --- |
| 4810 | First taxi movement, also arms the existing FLEX cue |
| 4811 | Start exchange complete |
| 4812 | Taxi exchange complete |
| 4813 | Takeoff exchange complete, cleared if occupancy cancels it at the hold |
| 4814 | Hold recognized |
| 4815 | Airborne review, 1 complete or 2 missed or late |

| Recovery flag | Meaning |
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

Omit --air-exercise for the plain departure and recovery package. The preceding flight is specific to this mission. Review parking IDs, country assignments, trigger zones and player name before adapting it.

The tests simulate mission APIs in LuaJIT. For acceptance in DCS, verify the cold ramp, power and receiver, ATIS loop, a mistuned replay, both engine starts, Two following on taxi, the painted Echo stop point, an occupied-runway retry, the tower handoff, the range calls, Approach on CH 6, visual report, 21R final and go-around, automatic exit, ground handoff, stop at F01, native fallback and all seven pages. Check radio levels under engine noise. Record the DCS build and observed results before calling it flight-tested.

Dash-One Media • Simulation use only
