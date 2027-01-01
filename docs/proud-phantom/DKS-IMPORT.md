# Proud Phantom guided DKS import

A signed-in Chrome session on 2 December 2026 imported the three exact release
missions into one unpublished F-4E Sinai test design. The design was archived
after the checks. Each file offered both named F-4E aircraft groups, Dodge 1 and
Springfield 1. The standalone DKS workflow imports one selected group at a time.

| File | SHA-256 | Selected for import | Displayed before import |
| --- | --- | --- | --- |
| 01-arrival.miz | `ad7edbc7845a25196dec6bc53ef70700836e07ef9adc720b04ed251e117db2ab` | Dodge 1 | Sinai, four waypoints, radio table, weather |
| 02-joint-familiarization.miz | `3ac6945130e9a1b5c32b849ff67c61b8a07748d115b89ca4da893379754e5f99` | Springfield 1 | Sinai, five waypoints, radio table, weather |
| 03-closing-flight.miz | `4704fa28f999fe165a2753c9d5107e1fd02f9851895ad42427ad8f958858718e` | Dodge 1 | Sinai, five waypoints, radio table, weather |

Each selected flight imported and displayed Cairo West in the design. Closing
Flight also showed HOMEBOUND in the waypoint list and map. The UI offered crew
and WSO fields for manual entry. Use a separate flight selection for the other
aircraft. The recorded check covers guided import into a standalone design.
DKS package import, automatic crew mapping, every radio value, replacement
mission export, and Windows DCS flight acceptance need their own observations.

## Two-night campaign · Night 2 flight plans

The two-night campaign uses a different source from the three original
sorties above. For Field Survey & Joint Recheck, the carried-forward file
is `02-joint-recheck.miz`, SHA-256
`e3d07c566bf2c86192828b9f69ec0966f66ebe2b50cbd6d882140da4488fc131`.
Keep the completed first turn and the second turn’s mission intact.

On a separate draft planning package for Turn 2, DKS listed both F-4Es but
returned empty routes while both flights inherited the empty master. Its
design check returned success with two missing recovery warnings. In each
flight’s own menu, use **Import MIZ**, select that same flight, review
**Waypoints** only, and keep the local flight data via **Use custom**.
This retains the two different ramp starts.

A signed-in v2.14.0 recheck returned both routes with MEET, SHARED VIEW,
HANDOVER and Cairo West. Both plans showed an estimated 07:41 to recovery.
The file supplies no authored waypoint arrival times. DKS flagged the
source speeds on three legs of each flight as below its cruise threshold.
Check the exercise and allow for taxi before briefing those estimates.
No live turn publication, mission replacement or simulator flight was part
of this check.
