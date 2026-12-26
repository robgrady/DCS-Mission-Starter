# Nellis Red Flag 83-1 · DKS revision 464 · v1.8.0

**Fly the [verified mission](./NTTR-Red-Flag-83-1-Lancer-Ford-1.8.0.miz).** It includes the saved aircraft headings, radio banks, Lancer and Ford cockpit pages and both ATIS reports.

## What the editor saved

The existing Nevada mission advanced from revision 399 to 464. Its aircraft, group assignments, start time, original weather, three zones and seven triggers remain in place. The update changes audio, kneeboards, the ATC controller, inline route timing, the Blue task and the ramp, fence-out and NUGET messages. The editor shows launch weather. The controller changes visibility and the repeating ATIS during flight.

The DKS checker returned **zero problems and zero warnings**. Trigger analysis found no missing objects, loops or unscanned scripts.

**Keep the 51 audio files.** The editor labels them as unreferenced because the mission selects the sounds through Lua. Those notes are expected. The script uses 36 radio exchanges, two looping ATIS reports and 13 Lancer group cues. A normal flight plays only the applicable calls. See the [audio catalogue](./audio/), [Ford transcript](./Ford-radio.md) and [Lancer transcript](./Lancer-radio.md).

## What Save .miz changed

| Check | Revision 464 result |
| --- | --- |
| Controller, route cue timing and briefing | Saved changes present in the export. |
| Embedded media | All 51 OGG recordings and 16 cockpit pages matched the release byte for byte. |
| Aircraft headings | The exporter changed heading and psi on eight aircraft. |
| Presets | The export omitted the Radio table on Lancer 1-1-2, the F-4E wingman. The saved editor record retained both banks. |
| Repaired copy | DKS Export Repair 1.0.0 restored the saved values and checked 12 banks. The contents of all 80 archive entries matched the release byte for byte. ZIP metadata can differ. |

When editing again, keep the original download and compare it with the same saved revision before flying. Check aircraft headings and presets, especially channel 11 at 270.100 AM and channel 6 at 279.700 AM. Any intervening DKS edit can invalidate that comparison.

## Verification

The [local verifier](../../scripts/simteam_atc/tests/verify_nellis.py) passed 178 simulated checks, including 34 for the shared ATIS change, and compared the individual images and recordings with the archive. All 16 pages matched the corresponding flight guide and kneeboard PDF renders. See [SHA256SUMS](./SHA256SUMS) for the published files.

Live DCS cockpit and dedicated-server tests are still open. Verify cold starts, the Player and four Client slots, WSO and RIO joins, reception with engines running, the haze transition, late entry, taxi and runway spacing, and the field-in-sight window under each report. Restart the mission to repeat the early-return Alpha check.
