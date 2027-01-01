# DCS Sortie Starter

Choose a documented historical mission for your DCS group, open it in Digital
Kneeboard Simulator (DKS) for planning, or use **Edit in Builder** to customize
a copy. **Proud Phantom** opens the historical group Library with three F-4E
sorties set in Egypt in 1980. Each sortie can be flown independently.

**Footnotes of History** opens the [live research archive](https://robgrady.github.io/footnotes-of-history/)
inside Sortie Starter. Search by place or subject and follow a find to its original document.

**Visual Aircraft Placement** offers two starting points. Use **Flight → Choose
start stands** for pilots and wingmen. Use **Airfields → Place parked aircraft**
or **Upload a .miz** to place scenery. [Plan an airfield](docs/USER_GUIDE.md#plan-an-airfield).

Open **Library → Campaign review** to inspect all 18 original single-player
Proud Phantom sorties or check a local SimTeam audit. The operator workflow
is in [DKS Mission Intelligence](docs/MCP.md#dks-mission-intelligence-2150).

Fly Now, Train, and Builder remain available for quick flying, lessons,
and custom missions. Use the **Builder waypoint editor** to enter your own
route. Routed strike templates and training rides whose syllabus provides a
route include those waypoints. For other generated sorties, choose
**Automatic waypoints** when you want the mission to include routing.

Developed by **Authentic Media LLC** — free community tool, provided as-is with no
warranty. Not affiliated with Eagle Dynamics or Heatblur.

## Terrain templates

Set `SORTIE_TERRAIN_DIR` to a private directory containing the original Dark_S3ntry
files listed in `missiongen/terrain_bases.py`. Start the app on 127.0.0.1.
Only registered names and SHA-256 editions are accepted. Keep these files
outside the source tree and deployment context. With the directory unset,
the installation serves only standard maps. Fly also requires
`SORTIE_HOSTED_TEMPLATES=1`. Install the verified files on **each**
machine’s persistent volume in the directory configured in `fly.toml`,
readable by appuser. Check `/api/health` on each machine for all five
`terrain_bases` entries after deployment. Only the catalog owner serves
`/api/options`, while every machine may generate missions. For local integration
tests set `SORTIE_TEST_TERRAIN_DIR` to that directory and run
`python3 -m pytest tests/test_terrain_bases.py`.

## Features

- **11 theaters:** Caucasus, The Channel, Persian Gulf, Nevada (NTTR), Normandy, Syria,
  Sinai, Marianas, Germany, Kola, Falklands — each with historian-checked airbase presets.
- **3 eras:** WWII (1944), Cold War (1965–1985), Modern (2000s+). Era is the master filter
  for maps, aircraft, statics, SAMs and support — no anachronisms.
- **Full aircraft roster:** every flyable DCS module (period-filtered), straight from the
  pydcs unit database.
- **Airfield dressing:** static aircraft on real parking stands, ground equipment and
  infrastructure — runways/taxiways always kept clear.
  - **Ramp themes** — curated, era- and base-correct mixes (USAF, Red Flag exercise for
    both Modern and Cold War, Navy/Marine, VVS, RAF/Luftwaffe…).
  - **Ramp Composer** — pick exact aircraft and counts by role (89-type catalog, coalition
    separated), pre-populated from the chosen theme; stand-aware placement.
  - **Exact facing** — a measured parking-heading data pack (9 of 11 maps surveyed) makes
    lightweight **static** aircraft face their real painted lines; an optional AI-parked mode
    exists for the two unsurveyed maps.
- **Threats:** doctrinal SAM sites (SA-2/3/6/10/11, Hawk, Patriot) + SHORAD, plus a
  **Threat Dial** — intensity (extra area SAM belt + airborne enemy CAP, seeded) and
  era-gated system tiers (Light → Heavy).
- **Carrier strike groups:** real CSG compositions, measured deck formations, deck states,
  CAP/AEW, Angel plane-guard, carrier-as-home-base (coastal maps).
- **Support & briefing:** tanker + AWACS with TACAN/freq, ambient traffic, FARPs, strike
  targets, practice range, comms card on the **25 kHz radio raster**, in-jet kneeboards,
  nav reference points, F10 map-graphics layers.
- **Crew Ops (F-14) template packs** using the Heatblur Jester/Iceman PROXY flag API.
- **Mission Library:** historical sorties, collections and DKS planning
  starters, with dated context, source links and DCS adaptations. Use
  **All missions** to see the full catalog and **Historical sources** for
  archive readings. Scenario templates open from Library into Builder.
- **Section-navigation UI:** one focused screen at a time with a progress rail, completion
  checkmarks, a live preview, and share links (recipe+seed → same starter, always
  regenerable; a share link *is* the mission).

## Deploying / hosting (IMPORTANT — read before re-generating anything)

This package is a **complete, runnable application** — do NOT rebuild it from
scratch. Run it as-is: `pip install -r requirements.txt`, then
`PYTHONPATH=vendor uvicorn server.app:app` (the included `.replit` already does
this). The frontend is served by the server at `/` from `frontend/index.html`.

If a hosting agent re-skins or regenerates the UI anyway, these product
requirements are **non-negotiable** and must be preserved exactly:

1. **Start with historical missions.** Home links to Library, with Fly Now, Train and Builder available from the navigation.
2. **ALL scenario templates live in the Mission Library** (card gallery with
   role/era/difficulty filters, pick → preview → Generate or Open-in-Builder).
   **There is NO Scenario/Template step inside the builder wizard** — do not add
   one back. Template data comes from `/api/options` → `templates` (each entry's
   `library` block carries role/premise/threat card metadata).
3. The **builder keeps every existing step and option** (era, map, basing,
   airfields/ramp composer, threats, support, carrier, F10 graphics, review) —
   nothing simplified or removed.
4. Generation is **on-demand** via `POST /api/generate` (recipe JSON); missions
   are never pre-baked. Share links regenerate via `/api/dl?r=<code>`.
5. Display the backend version from `/api/options` (`version`) in the UI so
   deployments are verifiable against the CHANGELOG.

## Quick start (macOS)

Double-click **`run_mac.command`** in Finder. First run sets up the environment
(needs internet, ~1 minute); the wizard opens at http://127.0.0.1:8000.
If macOS blocks the script the first time, right-click it → **Open** → **Open**.
pydcs ships vendored in `vendor/dcs`, so no special installs are needed.

## Quick start (any OS, manual)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=vendor uvicorn server.app:app
# open http://127.0.0.1:8000
```

Generate samples from the CLI without the server:

```bash
python scripts/generate_sample.py   # writes to samples/
```

Drop the generated `.miz` into `Saved Games/DCS/Missions/` and fly, or open it in the
Mission Editor and keep building.

## Parking-heading survey tooling (optional, advanced)

`static` aircraft face their exact painted lines wherever a map has been surveyed. To
survey a new map you don't have Python for: request a pre-built survey `.miz`, fly it once
in DCS (it logs every spot's heading to `dcs.log`), and the maintainer bakes it in via
`scripts/import_survey.py`. See CHANGELOG for the workflow.

## Architecture

```
missiongen/            generation engine (pure python, no web deps)
  recipe.py            wizard inputs; recipe+seed = reproducible starter
  builder.py           orchestrator
  dressing.py          static aircraft / GSE / infrastructure + Ramp Composer (dress_mix)
  airdefense.py        SAM sites + SHORAD (functional groups)
  threats.py           Threat Dial (intensity + era-gated tiers), enemy CAP
  kits.py              doctrinal SAM site layouts (incl. SA-10 S-300)
  support_air.py       tanker / AWACS
  naval.py / deck.py   carrier strike group + measured deck formations
  comms.py             freq (25 kHz raster) & TACAN allocator
  graphics.py          F10 map-drawing layers
  backseat.py/crewops  F-14 Crew Ops template packs (Heatblur PROXY flags)
  data/*.json          era/map/theme/catalog/parking-heading data packs (the product)
server/app.py          FastAPI: /api/options, /api/generate, /api/health, /guide, /api/guide (PDF), /api/roadmap
frontend/index.html    single-file section-navigation wizard
scripts/               CLI generation, PDF guide, screenshots, parking survey tools
```

Design principles: unknown unit types **fail loudly** (`/api/health` validates the data
packs), recipes are saved instead of artifacts, and the **data packs are the product** —
the code is plumbing. Semantic versioning from v1.0.0 (`missiongen.__version__`,
[CHANGELOG.md](CHANGELOG.md)).

## Roadmap

Ships with the app: [docs/ROADMAP.md](docs/ROADMAP.md), served at `/api/roadmap` and
linked from the web UI. Next: livery picker, mission-import → template, Crew Ops II, and a
v2.0 Live Mission Scripting pillar.

## Credits

Built by Rob Grady / Authentic Media LLC. Flight testing and feedback:
**Tricker** — many of the fixes in the changelog started as his squawks from
the cockpit.

## Contributing

The **data packs are the product**, and most of them are community-extendable
without touching engine code: parking-heading & scenery surveys, coastline
outlines, per-map/era **theater alignment** (who owns which base) and **nation
rosters**, historical-airspace overlays, ramp themes, and scenario templates.
The survey tooling under `scripts/` lets you export exact data from your own DCS
install for a map that isn't fully covered yet. See
**[CONTRIBUTING.md](CONTRIBUTING.md)** for the workflow, the determinism/testing
expectations, and where each data pack lives. In-game validation reports (with a
screenshot and the recipe/seed) are just as valuable as code.

## Development checks

Run the quick checks while editing, then check the feature you touched.
Release preflight always runs the full suite when pytest is installed.

| When | Command | Local time goal |
| --- | --- | --- |
| During edits | `python3 scripts/test.py` or `python3 scripts/test.py --quick` | Under 15 seconds |
| One feature | `python3 scripts/test.py --targeted templates` | Under a minute |
| Before release | `python3 scripts/test.py --full` | Under three minutes |

Use `python3 scripts/test.py --list-targets` to find an area.
Combine areas with `--targeted maps parking`. Overlapping files run once.
Quick checks include real archive generation, recipe handling and parking.
The runner uses temporary stores for test data. Add `--profile` to see the
20 slowest steps. Actual times depend on the machine and optional dependencies.

Install `pytest-xdist` for parallel runs. By default quick runs use one
worker, targeted runs use up to four and full runs use up to seven.
Set `--workers 2` or `TEST_WORKERS=2` to override the count. Without xdist,
checks run serially. Full runs keep each file together to reuse expensive
mission builds. The standalone templates check distributes independent
combinations across workers.

Extra pytest options such as `-k carrier` narrow a local run. The release
script requires pytest and clears inherited pytest filters for preflight.
Set `TEST_REPORT` to an XML file path outside the checkout to save timings
and results during preflight. See [the agent handbook](docs/AGENT_HANDBOOK.md)
for development dependencies.

## License

- **This project's own code** (everything outside `vendor/`) — **MIT**, see
  [LICENSE](LICENSE). © Authentic Media LLC.
- **`vendor/dcs/` is [pydcs](https://github.com/pydcs/dcs)** — vendored
  **unmodified** under **LGPL-3.0** (`vendor/dcs/COPYING.LESSER` + `COPYING`;
  provenance in `vendor/dcs/PYDCS_PROVENANCE.md`). Runtime behaviour tweaks are
  monkey-patched in `missiongen/_determinism.py`, never edited into pydcs source,
  so the library stays separable and replaceable per LGPL.
- Full attribution for pydcs, Redkite's deck templates, fonts and DCS data
  references is in **[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)**.

## About

Developed by **Authentic Media LLC**. Free community tool — provided **as-is, with
no warranty and no liability of any kind**, including for third-party modified or
redistributed copies. **Unofficial** — not affiliated with or endorsed by Eagle
Dynamics or Heatblur; DCS World and its modules are their respective owners'
property.
