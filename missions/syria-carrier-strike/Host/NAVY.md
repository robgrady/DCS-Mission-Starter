# Carrier integration · host notes · v0.4.0

For the fictional Syria exercise. These notes include events that crews discover in flight. See the [host test card](./QA/MULTIPLAYER.md) for verification steps.

## Clock and assignments

The mission starts at 05:40 local. Roosevelt steams at 15 kt on 270° grid. The 10 kt wind from the west gives approximately 25 kt over the deck. The ship moves about 5 NM before the first scheduled Uzi shot and 19 NM before planned marshal. Use TACAN to locate the moving ship. A fixed waypoint is a planning reference.

| Local | DCS group | Intent |
| --- | --- | --- |
| 05:40 | Roosevelt | CVN_71 on 305 MHz AM. TACAN 71X TR, ICLS 1, Link 4 on 336 MHz, ACLS activated. No automatic landing is assumed. |
| 05:40 | Plane Guard | SH-60B side 615 airborne, following the ship to starboard. A parallel route backs up the Follow task. |
| 05:45 | Overlord 1 | Hawkeye scheduled for launch. Native AWACS and EPLRS enabled. Request a picture on 255.000 AM after launch. |
| 05:49 | Arco 1 | S-3B tanker catapult start. Racetrack north of the group at 10,000 ft and 280 kt TAS. TACAN 54Y ARC, 254 MHz. |
| 05:55 | Colt 1 | Two Hornets, up to 10 minutes assigned to the tanker task, then FL300 on a 45-minute CAP orbit. Engagement is restricted to a local 12 NM game zone. |
| 06:00 | Uzi 1 | Three cold clients. Catapults 1, 2, 1 are the planned order. Follow the simulator deck director if assigned differently. |
| 06:10 | Dodge 1 | Two Hornets. FL210 orbit offshore, weapon hold. Only the mission controller should assign an attack. |

The clock values for AI deck starts are activation times. Deck traffic, tanking completion and AI turn geometry can shift arrival times. Allow a separate pass to record the observed clock times in the simulator. Keep custom scripted radio calls separate from Supercarrier tower, marshal and paddles on 305 MHz. The 264 MHz channel is the exercise's departure net.

## Models and paint

- Roosevelt has a Ticonderoga, two Burke IIa models and the stock MV Tilde supply ship. The latter stands in for Mount Baker. Names, hull-specific markings and actual escort variants are not reproduced. A neutral Cargo Ivanov represents the observer. Rezky and Elnya are stationary side by side offshore inside the Tartus circle. The neutral ships have AI invisibility, invulnerability and weapon hold. The models remain visible to the players.
- DKS returned the native E-2C identifier with the display name E-2D. Treat this asset as an E-2 stand-in. The SH-60B substitutes for an era carrier helicopter.
- The parked F-14B(U)s use the stock VF-11 AG201 and AG210 schemes. The Hornets use VFA-87, the E-2 uses VAW-125 and the helicopters use a plain Navy scheme. Arco and the handlers use default paint. These choices keep this build independent of last-cruise skin packs. The mission identity follows the game callsigns.
- Aircraft positions adapt Sortie Starter's measured [Redkite deck template data](https://www.digitalcombatsimulator.com/en/files/3309905/). The bow and forward elevators have no scripted statics. Seven aircraft and four technicians are linked to unit 101 through the static route and unit offset records.

## Evidence and test card

Earlier DKS read-only lookups accepted all occupied Hornet stations on Colt and Dodge with no reported conflicts. Computed full-fuel gross weights were 45,902 and 45,662 lb respectively. The DKS terrain lookup returned zero elevation at 56 samples along the moving tracks and two anchorages. That result cannot establish DCS water depth. The earlier Python assembly check passed 102 assertions including a minimum 13.5 m center separation for parked aircraft. This is an object placement check. Folded wings, rotors and actual taxi clearance require the simulator.

| Test | Pass condition |
| --- | --- |
| Three cold joins | Join once with the server paused and again in reverse order after unpausing. All three get unobstructed taxi paths. Confirm all pilots and any human RIOs can hear the same transmissions. |
| Deck sequence | Observe both support aircraft, both Colt jets and both Dodge jets launching. No hangar hold or launch conflict blocks Uzi. Check the starboard helo for drift. |
| Support | Receive 71X and 54Y separately. Check ARCO tanker contact, Colt orbit timing and Overlord voice timing. Check for a native answer and note any overlap with the scripted voice. |
| Recovery | Fly a normal recovery and a bolter. Confirm the ship remains underway and the landing lane and exit stay clear through all three recoveries. |
| Host instrumentation | Record takeoff times, controller events and actual radio reception in a server run. Use the first flight and the recording to qualify the remaining voice lines. |

References include the Eagle Dynamics Supercarrier Operations Guide, pp. 97–101, the [airborne TACAN Y-band editor report](https://forum.dcs.world/topic/262281-changing-activate-tacan-option-sets-channel-mode-to-x/) and the [DCS silence option](https://wiki.hoggitworld.com/view/DCS_option_silence).
