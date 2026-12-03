# Sortie Starter 2.0 group flight acceptance

Use the staged **Proud Phantom** collection, the DCS Sinai map, and the
Heatblur F-4E. Run all three night files independently. The baseline is a
private player-hosted DCS session with two pilots. Verify the optional rear
seats by adding human weapons systems officers (WSOs).

## Use the exact release files

1. Record the Sortie Starter build, collection version, sortie name and
   `.miz` SHA-256. In Windows PowerShell, use `Get-FileHash` on the mission file.
2. From the sortie page, compare **Download original .miz** with the file
   from **Download .miz & open DKS**. The hashes should match. Record the
   version or hash alongside the brief before distributing it to the group.
3. From a link shared by the lead, choose Night 2. Read its brief and check
   which flight and seat you will use. Save Night 3 to My missions, then
   confirm that **View in Library** reopens Night 3.
4. Open **Edit mission settings**, choose **Overcast** and download the copy.
   Verify that only clouds change. Check that the same crews, route, brief,
   kneeboard and progress cues are available. Return to the sortie and
   confirm the original download still matches the published hash.

## Check the guided import

Create a DKS design in a test wing with the intended members. From its menu,
choose **Mission → Import MIZ…** and select the original file. Compare the
aircraft type, Sinai theater, start, route and radios with the brief. Confirm
that the two aircraft can be identified. Choose **Organize → Convert to
Package**, then **Add Flight → From Miz** and import the other flight from
the same file. Confirm that both flights appear in one package and that the
wing’s pilots and WSOs can be assigned to the intended seats. Record any
fields that need manual entry.
See the [DKS Designs manual](https://www.digitalkneeboardsimulator.com/manual/designs).

If a map or flight fails to import, record the browser, DKS account or test
wing role, exact filename, expected behavior and what appeared. Keep the
original mission available for the native DCS test.

## Fly each night in DCS multiplayer

Record the Windows DCS build, aircraft and terrain builds, host type, file hash
and the owners of each seat. Start each `.miz` through **Multiplayer → New
Server**. Use the same file for each crew arrangement.

| People | Aircraft 1 | Aircraft 2 |
| --- | --- | --- |
| 2 | Human pilot and JESTER | Human pilot and JESTER |
| 3 | Human pilot and WSO | Human pilot and JESTER |
| 3 | Human pilot and JESTER | Human pilot and WSO |
| 4 | Human pilot and WSO | Human pilot and WSO |

For each arrangement, check that both aircraft can spawn and move independently,
the selected rear occupants see the right aircraft, and the brief and embedded
kneeboard cues agree. Run both jets through the expected scenario and recovery.
Record whether both players received the expected cues and reached the stated
end condition. Restart and confirm both groups and the initial cues reset.

Have one returning or new pilot join a later night at session start using only
the sortie page and brief. Dedicated-server behavior and joining or changing
seats in an active sortie require their own observations.

## Record the evidence

Use separate entries for archive readback, the signed-in DKS import and Windows
DCS multiplayer. For each entry record the artifact identity, crew arrangement,
test steps, expected result, observed result and evidence location. Leave any
session without direct observations pending. Heatblur documents the pilot, WSO
and JESTER roles in the [F-4E module listing](https://www.digitalcombatsimulator.com/en/shop/modules/phantom/).
