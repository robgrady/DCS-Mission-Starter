# Syria Carrier Strike 0.6.1 · Uzi 101 flight test

**First run — Solo, Mixed, automatic audio.** I allow 90 minutes. This host card contains spoilers. For an independent first flight I give the pilot only the [crew packet](../Crew/README.md) and record where they need help.

**Run record** — Date _____  DCS build _____  Heatblur F-14B(U) build _____  Syria / Supercarrier _____<br>
File and hash prefix _____  Host type / build _____  Pilot / RIO slots _____  Easy Communication _____

## A · Fly the complete sortie

Use `Syria-Carrier-Strike-0.6.1-Solo.miz` in single player. Keep the downloaded file unchanged. Times are local estimates for the fictional 23 September 2005 exercise. The mission clock and events drive the calls.

| Check | What I do | What I expect |
| --- | --- | --- |
| ☐ Load | I open the file in Mission Editor without saving, then start it from Missions. | Editor loads without a callsign error. I start cold as Uzi 101 on Roosevelt with AI 102 and 103. |
| ☐ 05:40 | I open **F10 → Other → Uzi 1**, choose **Scenario → Mixed** and leave captions on. | Current instructions and Radio settings work. I see eight cards, 13 fixes and four UZI101 entries matching card 05. I hold stores on a mismatch. |
| ☐ Deck | I monitor Tower 01 and flight 09. I compare what I see with the plane guard, Boss, Arco and Colt calls. | Optional calls depend on actual aircraft activity. I check for premature reports, clipped words and overlap with native Tower. |
| ☐ 06:00 | I follow the deck crew. I use native wingman commands on 09, 277.800 AM. | AI taxi and launch without blocking me. I verify both join visually. Only 101 gets a scripted departure contact. Hold each preset until “switch.” Expect 03 → 04 → 05 near PUSH. |
| ☐ WP 01 | I hold at PUSH until 06:10. After handoff to the airborne E-2, I send a native AWACS picture request on 05, 255.000 AM. | I log the live reply separately. I expect on-time warnings near 06:08 and 06:09. “Greyhounds away” requires a cruiser shot. |
| ☐ WP 03–06 | I cross eastbound within 4 NM of WP 03 and follow the fixes. | With Kartal airborne, 212A follows about two minutes later and 212B about 75 seconds after that. I distinguish this friendly group from later contacts. |
| ☐ WP 07–08 | I fly one pass, note release and first verified impact separately, then turn west. | Overlord asks for results. Four credited objects yield BUNKER HILL. Impact starts the 90-second clock for Guard. Stay on 05 and monitor Guard. Check for a continuous open mic. A dry pass instead produces 321 with no second pass. |
| ☐ Return | I monitor 05 and observe the aircraft and site activity. | 402 and 408 depend on the southern group's movement. Hill firing produces SAM LAUNCH, then 413B around five seconds later and 413C around twelve seconds after launch. I mark absent events N/A. |
| ☐ WP 11–13 | I follow 04 → 03 → 16 toward FENCE OUT. I use 305.000 AM for native carrier calls and 71X for the moving ship. | Colt's coffee callback requires his earlier remark and continued presence. I note whether chatter obscures Marshal, Tower or paddles. |
| ☐ Aboard | I clear the landing area, remain seated for at least six seconds and wait for the debrief. | Four credited objectives and a verified solo trap give **60/100** and cue 601. AI recovery does not hold up my score. Replay debrief must leave the score unchanged. I compare the message and DCS results. |

## B · Short radio and abort retest

1. I restart Solo with **Use tuned radio** selected before launch. I verify old scores and abort prompts are gone. I switch to Departure 02 on the airborne prompt. I should have about 12 seconds before the first contact.
2. At the Strike prompt I deliberately select **Check in → 04** instead of 03. The prompt should remain open without Strike's reply. I wait over 40 seconds for the reminder, then tune 03 and confirm 03. The menu records my choice. Only my receiver can demonstrate whether the audio reached me.
3. I let one **ALAMO** request expire after 20 seconds. I request again and confirm within 20 seconds. I delay my turn east of the coast and check **Current instructions**. Once westbound I tune and confirm **04 → 03 → 16**. A current line may finish. I expect no further strike sequence or congratulatory call.
4. I return late to the moving ship using 71X. A safe abort recovery earns **40/100** and cue 607. If silent, I log the frequency and caption first, then try **Use automatic audio → Replay debrief**.

## C · Follow-up runs

| Configuration | Observation to record |
| --- | --- |
| Duo, player host, 101 and 102 plus AI 103 | Compare each pilot and RIO's audio. One person handles shared commands. Eight verified credits and both human jets aboard should yield 80 and cue 609. |
| Three clients, dedicated server | Join a wingman late. Check shared progress without opening replay. Test a bolter on the last jet. No score until its fresh trap. Twelve credits give 100 and cue 602. An empty slot stays empty. |
| Separate loss and reconnect runs | A cold rejoin cannot satisfy a missing trap. Losing a launched human jet blocks credit even if a replacement flies. Check cue 608 after survivors recover. |
| Air only / Coast only | Compare an unconfirmed release with a dry pass. Expect 320 / 321 and 605 / 606 respectively after a safe return. Neither should invent an impact or Guard call. A verified impact with zero credits is a separate outcome, GOLIAD and 604. |

**Evidence boundary.** The controller rehearsals use simulated inputs. Log Guard, Overlord and the conditional reply separately. Mission Editor loading, native AI, cockpit audio, carrier handling, hosted and dedicated flights, and independent human playtests are all pending.

**Record each deviation** — Step _____  Local time _____  Cue / frequency _____  Seat _____  Expected _____  Heard / seen _____  Pass / fail / N/A _____  Evidence path _____

Save the host and affected client logs before restarting. Search the host's `Saved Games\DCS\Logs\dcs.log` for `UZI |`, `cue`, `verified trap` and `result`. A cue entry confirms dispatch only. Attach a recording when possible and redact personal details before sharing.

Dash-One Media · Fictional exercise for simulation only
