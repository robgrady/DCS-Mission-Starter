# Syria Carrier Strike · host guide · v0.2.1

**Host material contains spoilers.** Send the [crew packet](../Uzi-Crew-0.2.1.zip) before the flight. Prepare the [verified host mission](../Syria-Carrier-Strike-0.2.1.miz) with the three Uzi Client slots. If the repository is public, the host directory is also public.

## Before unpausing

- Check the briefing and cockpit pages on all three aircraft. Confirm the correct default cartridge for each side number. Keep the prepared cartridges with the mission.
- Brief one person to operate the Uzi 1 group menu. The script cannot enforce the lead-seat convention. Keep captions enabled for the first run.
- Agree on the 06:10 local push before starting. A late catapult launch leaves less time for check-in. Use the ship’s TACAN for the recovery. Its position changes throughout the flight.
- Review the [deck sequence](./NAVY.md) and [flight-test card](./QA/README.md). Check plane guard, support launches and landing lane clearance in the simulator.

## How audio works

One native mission-start trigger runs [Uzi.lua](./Uzi.lua). It handles the clock, aircraft events, position and F10 requests. The fourteen editor zones serve as references. Moving one alone will not update the controller, cards, route or cartridges. Supercarrier handles its own Tower, Marshal and Paddles calls.

Use the [offline player](./Audio/Syria-Radio.html) to audition a call or the [complete listening cut](./Audio/Syria-Complete.mp3) for the whole cast. The listening cut includes mutually exclusive branches and shortens pauses. The [radio guide](./Audio/README.md) records the actual cue conditions and lists all 42 messages. Thirty-five remastered files serve 37 voiced cues. Five messages remain text only pending in-simulator timing.

The remaster preserves the cast. Each dry take was processed through the shared radio chain, with small changes for cockpit, helicopter and distant Guard voices. The controller measures each file through its squelch tail. The two five-second dialogue pauses now begin at the end of the preceding audio. These timing changes require the updated controller as well as the sound files.

## What changed in this edition

Version 0.2.1 carries forward the remaster from 0.2.0. The first cockpit card, its briefing copy and the printed packet use callsigns and slot numbers. The operational settings and assignments are unchanged. The [editor export review](./DKS-export.md) describes the difference between the saved design and the downloaded file.

The mission is an exercise. Stock aircraft and paint stand in for period hardware. Host checks cover archive and scripted behavior. Test live clients, human RIO joins, carrier traffic and cockpit audio before scheduling a group event.
