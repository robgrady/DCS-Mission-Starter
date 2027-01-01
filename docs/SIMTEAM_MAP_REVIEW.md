# SimTeam map review · Sortie Starter 2.12

## What a pilot needs to see first

At the airfield, find the human flight, the available stands and the direction
the aircraft face. On the route, identify departure, recovery, distance and
time. At mission scale, see which flights share the airspace and when to expect
them. Preserve the original archive and show where estimates begin.

## Findings and decisions

| Review | What failed in 2.11 | 2.12 change | Follow-up |
|---|---|---|---|
| USAF test pilot | At Kutaisi the player was an unnamed diamond. At Nellis on a phone the scale covered a planned aircraft. | Identify the pilot stand, focus the flight or plan, cluster empty stands, and keep the scale and controls clear of the plot. | Check crowded shelters, human spawns and wing clearance in DCS. |
| DCS terrain specialist | A nominal runway heading is insufficient to locate a threshold. Nellis has parallel runways and grid bearings differ from runway numbers. | Use both projected endpoints where the designators and airport centre match. Keep modern geometry optional. | Replace modern references with surveyed, edition-specific simulator geometry when available. |
| Route and workspace programmer | Unlabeled dots gave no context. A map click could move a point. The route view omitted home and recovery. | Load local charts on demand, pan by default, require a marker drag or explicit move, and support undo and redo. Preview the generated or uploaded mission on the same chart. | Add dependency-aware object editing, terrain clearance checks and multi-flight authoring. |

## Reference layers and accuracy

- Stand coordinates, stand dimensions and runway names come from the vendored
  terrain definitions. Direction may be surveyed, estimated or set by hand.
  Stand boxes model limits. A drawn aircraft is a symbol, with minimum size for
  readability. Confirm actual pavement and collision margins in DCS.
- [OurAirports](https://ourairports.com/data/) supplies public-domain modern
  runway endpoints. Accept an open runway only when both designators match a
  simulator pair, its projected midpoint is within 1,650 m of the field and its
  length is between 450 and 6,500 m. This yielded references at 244 airfields.
  Width is approximate on screen. Never infer a taxi route from nearby stands.
- [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) supplies
  public-domain land, lakes, rivers, place names and shaded relief. Regenerate
  the 13 local charts with scripts/build_reference_maps.py. The geographic
  extracts are modern and generalized. The Marianas chart covers the island
  chain. A chart edge is unrelated to the simulator's terrain detail boundary.
- Street map is optional. The browser requests visible modern tiles directly
  from [OpenStreetMap](https://www.openstreetmap.org/copyright). Keep attribution
  visible, avoid prefetching and preserve the local chart on network failure.
- Historical geometry is a separate reference layer with a date and source
  where available. Only show compatible records. Display recorded drawings
  separately so a pilot can tell which lines are saved in the mission.
- Elapsed time in the route editor begins at the first authored point. The
  workspace reads the mission clock, saved times and activation state. Mark
  estimates clearly and never invent an arrival for an unknown activation.

## Acceptance checks

1. At desktop and phone widths in both themes, find a flight, reserve a free
   stand, fill a squadron and inspect the saved layout. Keep the scale outside
   the plot and verify a list alternative for dense marks.
2. Read, pan, measure and select without changing a route. Move a point,
   undo it, redo it and compare coordinates with an exported archive.
3. Open a generated preview and an existing archive. Check map orientation,
   flight visibility, history attribution and drawings. Verify saved and
   estimated times remain distinct. Check both paper and night modes.
4. Before declaring simulator acceptance, load the result in the applicable
   DCS terrain and verify player and client starts, runway and taxi clearance,
   route timing and scripted activation with pilots. Browser tests alone
   cannot verify those behaviors.
