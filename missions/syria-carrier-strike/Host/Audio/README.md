# Syria Carrier Strike · Host radio guide · v0.2.1

**Spoilers for the host.** Send the [68-second launch and check-in preview](../../Crew/Uzi-Launch-and-Check-in.mp3) to the crew. It ends with cue 212 and leaves the conditional encounters out. Every recording the mission uses is already inside the .miz.

[Offline radio player](Syria-Radio.html) · [Short preview](Syria-Preview.mp3) · [Complete listening cut](Syria-Complete.mp3) · [Author sequence](Uzi-Author-Audition.mp3) · [Cue data](cues.json) · [35 OGG recordings](ogg/)

Download the HTML file and open it in a browser. Search by speaker, number or frequency and expand a transcript. Both full cuts play the 35 recordings once. The author sequence starts in the order of the crew preview. The shorter gaps in the listening cuts do not indicate mission timing.

## Run the radio checks

1. Join all three Uzi slots before unpausing. Listen on 305.000 AM. Lead makes the live calls, then selects the corresponding response through **F10 → Other → Uzi 1**. One selection serves the flight.
2. Follow the handoffs through Departure, Strike, Red Crown and Overlord. The 06:08 warning and the cruiser launch call transmit on three nets. A listener on any one of those nets can hear the call. The controller displays one caption for the flight.
3. Check the countdown on 255.000 AM at 06:09. Listen for the launcher call only once the cruiser fires. The mission queues speech and leaves at least 0.55 seconds after each recording. Urgent traffic goes to the front of the queue.
4. Keep a receiver monitoring Guard at 243.000 AM. Cue 400 is audio only and cannot be repeated. Other voiced cues support the flight caption toggle. The five text-only cues display even with captions off.
5. Test the follow-ups under load. Cue 405 is scheduled five seconds after 404 finishes. Cue 406 waits another 0.55 seconds after 405 and requires Colt. Cue 411A waits five seconds after 411 and also requires Colt. Replaying a call does not repeat its follow-ups.
6. Recover all three player jets. Expect the welcome call after the last jet has remained aboard for six seconds. Verify reception, relative levels against the carrier voices, caption timing and multicrew delivery in DCS.

## Read the cue sheet

The table follows the scripted events. Slot order, queue traffic, pilot actions and conditional branches change what crews hear. Times are local. The 37 voiced cues use 35 mono 44.1 kHz Vorbis files because 216 and 411 reuse 213. Five rows have only on-screen text. Their four-second controller timing is a scheduling value. The controller displays those messages for five seconds.

### Launch and departure

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 100 | Button 1 · 305 | 05:56 local, launch announcement | **Air Boss** Ninety-nine Rough Rider, Boss. Launch on time. Good hunting. | [4.541 s](ogg/S100.ogg) |
| 103 | Button 1 · 305 | From 05:41:30 when the plane guard is on station | **Plane guard** Tower, six-one-five, plane guard on station. | [3.172 s](ogg/S103.ogg) |
| 105_101 | Button 2 · 264 | Depart 101 selected with that jet airborne | **Departure** One-zero-one, Departure, radar contact. | [3.068 s](ogg/S105_101.ogg) |
| 105_102 | Button 2 · 264 | Depart 102 selected with that jet airborne | **Departure** One-zero-two, Departure, radar contact. | [3.080 s](ogg/S105_102.ogg) |
| 105_103 | Button 2 · 264 | Depart 103 selected with that jet airborne | **Departure** One-zero-three, Departure, radar contact. | [3.068 s](ogg/S105_103.ogg) |
| 110 | Button 2 · 264 | Flight joined selected with a reference jet airborne | **Departure** One-zero-one, Departure, switch Strike, button three. | [3.771 s](ogg/S110.ogg) |
| 111 | 254 | Colt joins Arco in flight after 05:58:20 | **Colt 1-1** Arco, Colt one-one, flight of two, port observation. | [3.487 s](ogg/S111.ogg) |
| 112 | 254 | After 111 ends + 0.55 s, if Arco remains present | **Arco** Colt one-one, Arco, cleared in. | [2.661 s](ogg/S112.ogg) |

### Check-in and push

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 202 | Button 3 · 271 | Strike outbound selected | **Strike** Uzi one-one, Strike, radar contact. Switch Red Crown, button four. | [4.657 s](ogg/S202.ogg) |
| 204 | Button 4 · 268 | Red Crown outbound selected | **Red Crown** Uzi one-one, Red Crown, sweet and sweet. Switch Overlord, button five. | [4.908 s](ogg/S204.ogg) |
| 206 | Button 5 · 255 | Overlord check-in selected | **Overlord** Uzi one-one, Overlord, radar contact. Mother’s steaming west. Picture clean. | [5.187 s](ogg/S206.ogg) |
| 101 | Buttons 3, 4 and 5 · 271 / 268 / 255 | 06:08 local, launch warning | **Red Crown** All stations, Red Crown. Greyhound, Greyhound, Greyhound. Launch in one minute, starboard side. | [6.085 s](ogg/S101.ogg) |
| 102 | Buttons 3, 4 and 5 · 271 / 268 / 255 | First cruiser launch after tasking | **Red Crown** Red Crown, Greyhounds away. | [2.282 s](ogg/S102.ogg) |
| 206A | Button 5 · 255 | 06:09 local, countdown | **Overlord** Uzi one-one, Overlord, push in one minute. | [3.280 s](ogg/S206A.ogg) |
| 208 | Button 5 · 255 | Five seconds after Push is selected at or after 06:10 | **Overlord** Uzi one-one, Overlord, lowdown empty. | [3.064 s](ogg/S208.ogg) |
| 212 | Button 5 · 255 | Feet dry selected at LEXINGTON | **Overlord** Overlord. | [1.057 s](ogg/S212.ogg) |

### En route

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 212A | Button 5 · 255 | Two minutes after crossing east at WP 3 if Kartal is airborne before impact | **Overlord** Uzi one-one, Overlord. Unknown group to your north. Stand by. | Text only |
| 212B | Button 5 · 255 | 75 s after 212A, before impact and without an abort | **Overlord** Uzi one-one, Overlord. Group north is friendly. Turkish F-16s. | Text only |
| 213 | Button 5 · 255 | Within 5 NM of WP 4 before impact | **Overlord** Overlord, picture clean. | [1.971 s](ogg/S213.ogg) |
| 214 | Button 5 · 255 | Colt reaches its CAP station at altitude | **Colt 1-1** Overlord, Colt one-one, on station. | [2.601 s](ogg/S214.ogg) |
| 215 | Button 5 · 255 | After 214 ends + 0.55 s | **Overlord** Colt one-one, Overlord. | [2.027 s](ogg/S215.ogg) |
| 216 | Button 5 · 255 | Within 5 NM of WP 5 before impact | **Overlord** Overlord, picture clean. | [1.971 s](ogg/S213.ogg) |

### Target reports

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 302 | Button 5 · 255 | IP inbound selected | **Overlord** Uzi one-one, Overlord, picture clean. Lowdown empty. | [3.966 s](ogg/S302.ogg) |
| 309 | Button 5 · 255 | Twenty seconds after the Miller time call or detected final release, while awaiting results | **Overlord** Uzi one-one, Overlord, what luck? | [2.605 s](ogg/S309.ogg) |
| 311 | Button 5 · 255 | Lead reports YORKTOWN, BUNKER HILL or GOLIAD | **Overlord** Overlord copies. Picture clean. | [2.410 s](ogg/S311.ogg) |

### Conditional calls · Spoilers

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 400 | 243 | 90 s after the first recorded impact, Guard only | **Syrian controller** Aircraft over Tabqa, you are in Syrian airspace, leave immediately. | [4.569 s](ogg/S400.ogg) · Guard only |
| 402 | Button 5 · 255 | South flight reaches the ROCK contact gate northbound | **Overlord** Uzi one-one, Overlord. Pop-up group south of ROCK, tracking north. Declare via flight menu. | Text only |
| 404 | Button 5 · 255 | Lead selects Declare group while the contact is active | **Overlord** Uzi one-one, Overlord, pop-up group hostile, two contacts, Floggers. | [5.203 s](ogg/S404.ogg) |
| 405 | Button 5 · 255 | After 404 ends + 5 s if the exercise continues | **Overlord** Colt one-one, Overlord, remain on station. | [3.108 s](ogg/S405.ogg) |
| 406 | Button 5 · 255 | After 405 ends + 0.55 s, if Colt remains present | **Colt 1-1** Colt one-one, on station. We’ll just watch, then. | [3.399 s](ogg/S406.ogg) |
| 408 | Button 5 · 255 | Declared group reaches the inner contact gate | **Overlord** Uzi one-one, Overlord. Threat group south of ROCK, hostile. | Text only |
| 411 | Button 5 · 255 | Both declared South aircraft are gone after contact | **Overlord** Overlord, picture clean. | [1.971 s](ogg/S213.ogg) |
| 411A | Button 5 · 255 | After 411 ends + 5 s, if Colt remains present | **Colt 1-1** Colt one-one. Nice of the Tomcats to leave us nothing. | [3.966 s](ogg/S411A.ogg) |
| 401 | Button 5 · 255 | Coast radar remains present 30 s after activation | **Overlord** Uzi one-one, Overlord, heads up. S-A two active, Latakia. | [4.852 s](ogg/S401.ogg) |
| 413A | Button 5 · 255 | First qualifying missile launch by Dodge after Coast activation | **Dodge 1-1** Dodge one-one, Magnum. | [1.975 s](ogg/S413A.ogg) |
| 412 | Button 5 · 255 | Uzi enters the monitored area with the Coast radar still present | **Overlord** Uzi one-one, Overlord, trespass S-A two, Latakia. | [4.481 s](ogg/S412.ogg) |
| 413B | Button 5 · 255 | Five seconds after the first Hill launch | **Overlord** Uzi one-one, Overlord, pop-up threat. SA-6 active north of your track. | Text only |
| 413C | Button 5 · 255 | Hill switches off after firing | **Overlord** Uzi one-one, Overlord, S-A six is off the air. Continue outbound, Rough Rider’s expecting you. | [6.672 s](ogg/S413C.ogg) |

### Recovery

| Cue | Net · MHz AM | Trigger | Speaker and line | Audio |
| --- | --- | --- | --- | --- |
| 501 | Button 5 · 255 | Feet wet selected at PLYMOUTH | **Overlord** Uzi one-one, Overlord, switch Red Crown, button four. | [3.922 s](ogg/S501.ogg) |
| 503 | Button 4 · 268 | Red Crown inbound selected | **Red Crown** Uzi one-one, Red Crown, sweet and sweet. Switch Strike, button three. | [4.932 s](ogg/S503.ogg) |
| 505 | Button 3 · 271 | Strike inbound selected | **Strike** Uzi one-one, Strike, radar contact. Switch Marshal, button sixteen. | [4.613 s](ogg/S505.ogg) |
| 512 | Button 1 · 305 | All three player jets aboard for at least six seconds | **Air Boss** Uzi, Boss. Nice work. Welcome home. | [3.679 s](ogg/S512.ogg) |

## Radio sound and verification

SimTeam and Dash-One Media prepared these scripted voices with ElevenLabs. They are fictional performances for this exercise. The project applies filtering, compression, key clicks, hiss and a squelch tail to the voice after recording. The jet and helicopter profiles differ slightly. The Guard call uses a narrower frequency band. No external receiver software or sound installation is required.

The cue table and [machine-readable cue sheet](cues.json) use the mission controller’s words, frequencies, priorities and scheduled durations. Each linked OGG matches the file inside the mission. The player embeds only this release’s recordings. The audio check covers offline decoding and timing. Network reception, perceived loudness and event timing still need a cockpit check.
