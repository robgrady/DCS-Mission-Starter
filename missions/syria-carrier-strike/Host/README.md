# Host notes · Syria Carrier Strike 0.4.0

**Contains surprises and test outcomes.** Send the crew the .miz and Uzi-Crew-0.4.0.zip. Keep the host materials out of the preflight briefing.

## Fly a first pass

Host the unchanged mission. Have one player launch first and the others join at WP 01. Listen for the correct aircraft numbers and one departure handoff. Overlord's recorded calls should be audible to Uzi independently of tuning. Check the E-2's status in Radio settings and send a separate AWACS request on 05. The mission enables Overlord's own communications on 255.000 AM. The DCS engine determines the live reply.

Try the second pass with a delayed departure or use ALAMO. Compare the [test card](QA/MULTIPLAYER.md) with the debrief and save the DCS log. Check voice balance, deck operation, radio menus in both seats, AI behavior and actual native scores in both player-hosted and dedicated sessions. These tests still need pilots.

## What changed

- The verified 0.3.0 mission supplies the three aircraft, radios, callsigns, air wing, route and cartridges. The local build retained these fields. The earlier 0.2.1 editor export was excluded. If editing in DKS, compare a fresh export to this build before using it. Check deck headings, both radios, goals, script, sounds, DTC and cockpit cards.
- Proud Phantom's playback queue uses measured clip lengths, short gaps, expiring replies and priority. The Fulda and Sentry Sabre reviews informed the crew workflow. Let flight events advance the story, make current instructions easy to retrieve and reserve the explicit decision for a flight-wide abort.
- The deck cues expire. The planned 06:10 push requires airborne progress. A late crew gets rejoin guidance instead of stale countdowns. Inbound and outbound progress follow the first occupied airborne slot in Uzi order. Keep the flight together. The question after release waits for impact evidence or an appropriate fallback. The automatic report reflects the observation at that time. A later confirmed outcome can still change final credit.
- Select ALAMO then Confirm ALAMO within 20 seconds. The flight stays on deck or recovers. Current speech may finish. Pending outbound calls, follow-ups and new strike actions stop. The controller withdraws its own active tasking where possible. It cannot recall weapons already in flight. Inbound guidance remains available.
- All launched aircraft must recover. A landing event and six continuous seconds of crewed deck presence near Roosevelt qualify each aircraft. An unused slot is exempt. A bolter, a cold rejoin or a lost launched jet cannot substitute for a trap.
- The score is zero until the team is aboard. Allow 40 recovery points plus five per unique credited stand, up to 100. A confirmed abort caps the team at 40. The controller checks a recent release by the attributed Uzi aircraft. Without a kill attribution, it requires a matching Uzi bomb hit and the same object's death within 20 seconds. It rejects known third-party kills and duplicate events. A reported code word alone cannot assign points.
- Flag 7110 records abort, 7112 records observed objects, 7220 records participating flight recovery and 7221 holds the final score. Thirteen mutually exclusive native score levels cover 40 through 100. Flag 7109 still denotes all three recovered.

## Listen and rehearse

[Hear the five new Overlord calls](Audio/Overlord-040.mp3) · [Cue list](Audio/cues.json) · [Radio guide and player](Audio/README.md)

The separate Preflight Studio author project was used for rehearsal. If you have that project, follow these steps. Choose **Full flight · Three crews**, then **Director → Scene**. The five added Overlord calls are marked **New**. Choose **From here** for context. The full rehearsal uses the planned timeline. The other cases compress selected segments and simulate events to isolate each branch. Studio plays traces from the exported controller. It cannot reproduce DCS radio propagation, AI decisions or deck physics.

## Evidence

- [66 offline checks](QA/results.txt) and [ten rehearsals](QA/Studio-validation.json). The full rehearsal dispatched 42 cues with 40 different recordings. The shared clip serves 213, 216 and 411. Conditional calls vary with the flight.
- [Chrome run](QA/Chrome.txt) · [Edited mission readback](QA/export.txt) · [Crew and mission readback](QA/documents.txt).
- With Python 3.9+ and LuaJIT on PATH, run `python3 Host/QA/verify.py` from the release folder. It verifies the expected mission and test file hashes before running the two local suites in a temporary directory. It compares the event logs and tracks to all ten saved runs. It refuses a changed mission. No simulator installation is needed for these offline checks.

[Deck sequence](NAVY.md) · [DKS export notes](DKS-export.md)

Dash-One Media · Flight-test build
