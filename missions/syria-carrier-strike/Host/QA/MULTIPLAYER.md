# Syria Carrier Strike 0.4.0 • Uzi host test card

**Offline regression passed. Hosted and dedicated flights are pending.** Use the mission matching `PIN.sha256` in this folder. This is a fictional co-op exercise set on 23 September 2005. The three blue F-14B(U) clients on USS Theodore Roosevelt use the Syria terrain and Supercarrier. Check the module versions and server settings when testing on DCS. No DCS client, host or server build was available for this offline run.

## Read the rehearsal results

`results.txt` contains the Lua checks. `traces.json` captures the controller's playback requests, displayed messages, flag changes and simulated actions. `tracks.json` samples the first occupied Uzi aircraft. The normal run interpolates the stored waypoints and moving deck. Branch fixtures jump between positions to isolate events. A playback request cannot establish what a human in either seat hears.

| Case | Simulated setup | Observed outcome |
| --- | --- | --- |
| normal | 101, 102 and 103 launch in sequence. No F10 input. All twelve assigned effects are supplied. | 42 cue IDs dispatched once each, including the five added lines. All three recover. 100 points. |
| delayed | All three still on deck past 06:10, then airborne outside the rendezvous. | Missed-window guidance. No outbound countdown on deck. Continuation near WP 01. Safe return earns 40. |
| late | Empty server past 06:10. Two jets join and catch up beyond WP 01. | No old launch dialogue. Two recover. 40 points. |
| abort | Confirm ALAMO at 06:02:30 after all three launch. | Inbound calls retained. No countdown, PUSH or congratulations. Three aboard. 40 points. |
| miss | Three fly past the planned objective without releasing. | No invented impact. Recovery with 40 points. |
| partial | Three unique assigned objects. Repeated hit, kill and death events. | Exactly 15 objective points, credited after safe recovery for 55 total. |
| solo | One occupied Uzi client. Support removed. | No dependency on spare aircraft. One pilot aboard for 40 points. |
| bolter | Third jet airborne four seconds after an apparent trap. | No score until a fresh landing is verified for six seconds. 40 points. |
| reconnect | Disconnect two seconds into landing verification, rejoin cold. | No score on the ramp. A fresh launch and trap completes recovery for 40. |
| loss | Third aircraft crashes. Replace the crew, launch and recover again. | Loss remains on record. Team recovery incomplete. Zero points. |

The suite also tests stale confirmations, overlapping requests, delayed callbacks, a missing carrier, a wingman joining first, all twelve scoring increments and unrelated damage. In these tests an aircraft represents one participant. The harness cannot determine individual RIO seat reception or real DCS server behavior.

## Repeat on a player host and on a dedicated server

Record the archive hash, DCS and module builds, host type, pilot and RIO seats, mission clock and evidence for each run. Use the same archive on both hosts. Record independent observations from each seat. Preserve the affected section of the client and host logs with personal details and addresses removed.

| Check | Action and expected observation | Player host | Dedicated |
| --- | --- | --- | --- |
| Load | Load the mission and occupy all three cold deck positions. Verify deck orientation, no unwanted add-ons, the correct cartridge for each side number and all eight cockpit sheets. | Pending | Pending |
| Radios | Confirm E-2 airborne status in Radio settings. Request a native picture on 05, 255.000 AM. Compare with a second pilot on another frequency. Both should receive the scripted group calls. Record live AWACS replies separately. | Pending | Pending |
| Multicrew | Fill all pilot seats and one or more RIO seats. Have two crew members request ALAMO together. Wait over 20 seconds. Expired confirmation must have no effect. Request again and confirm once. | Pending | Pending |
| Timing | Hold the flight on deck through 06:10, launch late and join at WP 01. Expect missed-window guidance and no replay of the old countdown. Compare `Current instructions` before and after joining. | Pending | Pending |
| Join | Launch a wingman first. Add another pilot and RIO later. Disconnect and rejoin. Confirm shared progress, no rerun of the opening and no duplicated check-in. | Pending | Pending |
| Recovery | Fly a bolter after the others trap. Confirm scoring waits for a stable final trap. Compare the in-mission outcome to the DCS results screen and report any discrepancy. | Pending | Pending |
| Restart | Restart after an abort or loss. Check that no old reports, pending commands, credits or position cues carry over. | Pending | Pending |

An independent pilot should also try the flight with the crew materials alone. Record where they need help. This acceptance gate remains open.
