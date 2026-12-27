# Syria Carrier Strike 0.4.0 · DKS handoff

**Use the [flight build](../Syria-Carrier-Strike-0.4.0.miz) in DCS.** Keep DKS for planning and editing. A fresh Save .miz from the current editor still needs reconciliation.

The existing private mission was updated in place from revision 42 to 116. DKS reported 51 groups, 67 units, one startup trigger and 14 zones. Its mission check returned zero findings. The trigger graph reported no missing objects, loops or unscanned scripts. One start trigger loads Uzi.lua, which schedules the transmissions and sets the score. The editor may list sound files as unused because it cannot infer the Lua file references. Keep them.

## Export readback

| Check | Result |
| --- | --- |
| Package | 69 archive entries and 66 identical files. All 57 mission resources matched byte for byte, including the controller, 40 recordings, eight cockpit pages, five briefing pictures and three DTCs. |
| Briefing and timing | The parsed dictionary, route, start time, flight director label and E-2 silence setting match. |
| Score | All 13 choices match. DKS serialized the flag number as text and added an empty zone field. The conditions otherwise agree. |
| Deck and radios | The exporter rewrote ten heading and psi pairs, some just by one full turn. It changed all three Uzi headings from 270° to about 73° and omitted four Hornet AI Radio tables. The two Tomcat preset banks per aircraft survived. |
| Editor compatibility | South's two aircraft still use numeric callsigns in the editor. The flight build uses structured Enfield31 and Enfield32 callsigns, retaining board numbers 851 and 852. |
| Sound lookup | DKS exported the five new OGG files without their additional mapResource entries. The flight build includes the five entries. |

The author restored saved headings and preset tables, corrected the two callsigns and five resource keys, and normalized score field types and formatting on a copy. All 69 entries then matched. With the release ZIP settings, that copy also matched the [published checksum](../SHA256SUMS).

For a subsequent edit, first save and export a fresh copy. Compare it against the edited design, preserve intentional changes, and recheck the fields above. The local heading/radio repair alone does not cover callsigns and audio lookup. The exact-build test suite deliberately rejects modified copies. Run the [pilot test card](QA/MULTIPLAYER.md) in DCS before declaring a flight-tested release.
