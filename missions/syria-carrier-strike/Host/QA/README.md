# Syria Carrier Strike 0.2.1 · Host verification

**Host only. The tests and their output reveal scenario events.** Give pilots the mission and Crew materials.

## Verify the package

From the mission directory, run the following with Python 3.9 or newer and LuaJIT 2.1 on PATH. Use the complete release directory and a trusted checkout.

```sh
python3 Host/QA/verify.py
```

The runner refuses an unexpected archive digest before executing mission Lua. It copies the controller and mission table into a temporary directory, then exercises the controller with a simulated clock, events, menus and aircraft. No DCS installation or network access is needed.

**Local result** — Eight package checks and 39 simulated scenarios passed. The [run log](./results.txt) lists each case and the archive and controller hashes.

| Check | Observed locally |
| --- | --- |
| Mission | 23 September 2005, Syria, 05:40 local. Three cold F-14BU clients in Uzi 1 on CVN-71. No Player slot. Deck headings, aircraft IDs and both radio banks checked. |
| Companion files | The controller, 35 OGGs, three cartridges and eight cockpit pages match the archive byte for byte. Five briefing copies match their corresponding pages. |
| Controller | Startup loads once. All 42 cue IDs reached across separate runs. The 37 voiced cue durations match their recordings rounded up to the millisecond. Five cues use text only. |
| Shared progress | Late join, missing lead, simultaneous requests, full disconnect and rejoin, duplicate events, abort and restart exercised. No same-frequency overlap in the tested scenarios. |
| Recovery | A bolter, divert or cold respawn cannot count as a trap. The welcome requires all three aircraft settled on deck. |

## Flight acceptance card

**Pending on a player host and a dedicated server.** Repeat these checks on each host type. Record the mission hash, server and client builds, Syria, F-14B(U) and Supercarrier versions, slot order, local mission times and crew observations. Use three pilots and add a human RIO for the multicrew check.

| Step | Expected result | Hosted | Dedicated |
| --- | --- | --- | --- |
| Join 101 through 103 cold. Join and leave a RIO seat. | One Uzi menu per flight. Each jet has its own cartridge, eight cards and matching presets. The pilot keeps the slot and progress. | ☐ | ☐ |
| Launch in sequence. Have two pilots select the same departure call together. Reconnect one. | One response. Menu state agrees across crews. No parked aircraft receives departure credit. | ☐ | ☐ |
| Check PUSH before and at 06:10 local. Compare a tuned receiver and a mistuned one with captions off. | Early selection holds. At the gate the flight can proceed. Check voice clarity under engine noise and Guard reception. | ☐ | ☐ |
| Check the shared event timeline. Replay a call, then disconnect and rejoin. | One event sequence, no duplicate replies. Compare the host trace with each pilot’s heard calls. | ☐ | ☐ |
| Split on return. Check the recovery overlay twice, 30 seconds apart. Fly a bolter and then three staggered traps. | Overlay updates with the ship. One welcome after the third settled recovery. | ☐ | ☐ |
| Restart and select ALAMO on a separate run. Confirm, leave and rejoin. | Fresh state on restart. One confirmation. Delayed replies stop and the return menu survives reconnection. | ☐ | ☐ |

Save a track and time-stamped log excerpts with any mismatch. Remove player and connection details before sharing. Live radio reception, client replication, AI movement, terrain and deck behavior remain unverified.
