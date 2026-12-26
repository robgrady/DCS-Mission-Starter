# Syria Carrier Strike · DKS revision 42 · v0.2.1

**Use the [verified GitHub mission](../Syria-Carrier-Strike-0.2.1.miz) to fly.** A fresh download from the editor changed aircraft headings and some radio presets during verification.

## Editor review

The existing Syria design advanced from revision 2 to 42. It retained 51 groups, 67 units, one mission-start trigger and 14 zones. The 52 resources include 35 sounds, the flight director, three cartridges, eight cockpit cards and five briefing images.

DKS reported zero problems and zero warnings. The trigger graph had no missing objects, loops or unscanned scripts. The editor also displayed 37 informational notes.

| Notes | What to check |
| --- | --- |
| 35 sounds marked unused | Keep all 35. The Lua controller selects the recordings. The local harness exercised the recorded paths. |
| One frequency shared by seven groups | The editor identified 251.000 AM. Listen for AI traffic and conflicts during a live flight. |
| Plane Guard Follow task at waypoint zero | Verify the helicopter follows Roosevelt and stays clear of the deck. The mission also includes a parallel route. |

## Export comparison

The revision 42 download preserved every sound, page, cartridge, briefing entry and script. Only the mission table differed. DKS Export Repair 1.0.0 read the saved values from the same revision, checked 14 radio banks and restored ten aircraft headings with their corresponding psi values and four Radio tables on Colt and Dodge.

After repair, the contents of all 64 ZIP entries matched the release byte for byte. The ZIP containers can have different timestamps and hashes. The release SHA-256 is `55c23acdc2a14fb7ce2b57e226b5c5fe066a050ba3c2e7a6fec536a34dca7b3a`.

For future edits, save first and export before making another edit. Keep the original export, compare it with the corresponding saved revision and check the resulting copy before flying. Repeat the [simulator acceptance checks](./QA/README.md) after changes.
