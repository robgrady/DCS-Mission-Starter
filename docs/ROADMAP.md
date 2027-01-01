# DCS Sortie Starter — Roadmap

*January 2027 · owner view at `/admin/roadmap`. Release details live in
CHANGELOG.md.*

**Product direction.** Help DCS groups find a mission set in a documented
place and time, check the modules they need, and take the same mission into
DCS or DKS. Keep quick flying, training, and the existing Builder available.
Use the Builder waypoint editor to enter your own route. Routed strike
templates and training rides whose syllabus supplies a route include those
waypoints. **Automatic waypoints** adds routing when the pilot enables it.

**The engineering ethic, in one line:** the mission is generated and so is the
paperwork, so the paperwork is recomputed from the mission and a disagreement
is refused — *cockpit and paper agree by construction*. Every expert gap in
the commercial corpus was a hand-copied number. We do not copy numbers.

**The boundary on Training:** *Training teaches only what the mission can
MEASURE, and only what unlocks a sortie you could not otherwise fly.
Everything else is reference, not coaching.* Two tests, in order: can Mission
Editor conditions observe it without Lua, and does it unlock a sortie
(formation → flying with a lead, AAR → range, BFM → the fight, Case III → the
boat)? Failing routes an idea to the cheap channel — a kneeboard page, a guide
section, a chart — not to the bin. A course is *done* when a real pilot flies
it end to end and the check ride grades, not when it stops being extensible.
**The F-4E pipeline is done at v1.104.1.** No second pipeline starts until
somebody finishes the first one.

## Visual mission planning roadmap

Keep Fly Now quick. Offer deeper planning from the Builder, Library and uploaded missions. These are proposed milestones, subject to simulator testing, usage and terrain coverage.

- **2.11.0 · Visual Airfields.** Select stands, reserve space, choose aircraft and available liveries, rotate statics, fill a squadron and reuse a layout. Use the same eligibility and clearance checks for uploads and Builder exports.
- **2.12.0 · Mission workspace.** Compare flights, search mission objects, measure distances and inspect supported drawings and historical overlays on 13 local charts. Edit the Builder route, undo and redo waypoint changes, select individual stores and focus the pilot's stand.
- **2.13.0 · Squadron Operations.** Configure a lead and up to five independent flights. Coordinate Client and AI aircraft on a shared clock, check arrivals, endurance and parking, and brief the group from one schedule.
- **2.14.0 · DKS Squadron Integration.** Prepare an exact mission, check the playable roster, adjust timing, rehearse group movement and compare a DKS return against the original. Test linked planning and crew pages before distribution.
- **2.15.0 · DKS Mission Intelligence.** Inspect the original file, match a campaign report, review squadron readiness and compare privately prepared DKS plans. The first report covers the 18 single-player Proud Phantom sorties.
- **2.16.0 · Visual Aircraft Placement.** Choose flight starts and parked scenery separately. Review compatible stands, orientation and exact assignments before generating or downloading a copy.
- **Next · Editing safeguards.** Support moving multiple objects and editing coalition drawings after mapping dependencies. Check slope, terrain coverage and stand conflicts for each object. Expand surveyed field geometry, date-specific corridors and borders. Keep imported logic intact.
- **Proposed · Mission authoring.** Extend station selection with a mass calculation and combined-load compatibility checks. Edit briefing sections with per-flight and host-only notes. Offer plain-language native trigger suggestions, editable zones, radio audio and completion conditions. Preview ground installations, convoys and ship formations before placing them. Flag imported logic that will be preserved but cannot be edited.
- **Planned · Historical operations.** Add date-driven airfield populations, documented squadrons, period orders of battle, liveries, combat boundaries and airspace. Attach sources and distinguish verified, reconstructed and fictional content. Extend period chart and kneeboard generation. Warn on anachronisms and protect authored campaign objectives when adapting settings.
- **Proposed · Campaign operations.** Generate a separate rehearsal variant with the same flights and weather. Carry selected results into subsequent nights, retain join-any-night starts and test shared DKS planning, editable handoff files and group distribution. Track structural validation, in-simulator acceptance and actual flight testing separately.
- **Later experiments.** Evaluate 3D placement, verified ground and road data, terrain-aware generation, reusable formation templates and local browser processing for private or offline editing. Assess installation size, terrain licensing and mobile performance before committing.

**Architecture.** Use one versioned mission model across map, timeline, validation, brief, kneeboards and export. Preserve original imported data and compare exported coordinates, IDs and timings against previews. Gate new editing features on repeatable readback tests and DCS checks.

## Where the product is today

**v2.17.0** adds a Footnotes of History tab for source research, clarifies Proud Phantom crew cards and improves night mode link contrast.

**v2.16.0** adds solo and squadron stand selection, live rotation, placement checks, named layouts and per-stand review for Builder and uploaded missions.

**v2.15.0** adds local SimTeam private imports, DKS audit capture and package previews. Campaign review separates direct document conflicts from planning warnings. Flight-test the terrain, timing and trigger findings before replacing any published file.

**v2.14.0** adds a guided DKS import and return comparison. A four-flight test retained the plan in DKS. Its exported file lost three gate times. Check native ETAs and radio presets before hosting.

**v2.13.0** adds independent squadron flights, a shared timeline, timing and readiness checks, and group briefing cards. DCS host, late join, AI task and multicrew checks remain open.

**v2.12.0** adds mission comparison, local terrain charts, airfield references and individual loadout station selection.

**v2.11.0** adds visual stand planning to uploaded missions and the Builder.

**v2.10.0** lets pilots add parked aircraft and Dark_S3ntry scenery independently to a copy of an existing mission.

**v2.9.5** supports optional Dark_S3ntry references for all 18 Proud Phantom 1.1.4 sorties.

**v2.8.0** corrects nine published exercises, removes contradictory starter
text and replicates verified public packs to the second production volume.

**v2.7.0** adds deployment-based deck presets, editable aircraft lists and
a web preview driven by the same parking plan as the mission download.

**v2.6.0** adds optional parked A-6E Intruders on Nimitz-class ships,
preserves the Forrestal selection and names the aircraft in the deck picker.

**v2.5.0** opens every supported carrier to Cold War training while
keeping the period-specific choices recognizable.

**v2.4.2** fixes Carrier ops so the flight starts on the selected deck.
Builder names USS Forrestal in the Cold War home-base list.

**v2.4.1** shortens development checks with feature-specific test runs
and shared test missions. Release checks continue to cover the full suite.

**v2.4.0** makes the five Dark_S3ntry templates introduced in v2.3.0
available on SortieStarter.com in Builder and Fly Now. The full Falklands
training world is an explicit Builder choice. Native DCS verification of its
radio services, F10 controls and crew joins remains pending.

**v2.2.0** adds the Aerges F-104G Starfighter to Cold War Fly Now, Builder,
and MCP generation. The User Guide covers module requirements, land and air
starts, and the ARC-552 mission presets. Native DCS flight remains an
acceptance check for the new module.

**v2.1.0** makes each Proud Phantom sortie a standalone exercise with its
own preparation, progress cues, recovery and debrief. Supported sorties offer
cloud cover edits that keep authored mission behavior. My missions reopens
the chosen sortie. Signed-in DKS import and Windows group flight are tracked
separately from browser and native file checks.

**v2.0.0** redesigns the historical Library for group flying. Proud Phantom
launches as a three-sortie F-4E collection at Cairo West. Pilots can start on
any night, share a revision-specific link, download the original, or create
a separate Builder copy from the published settings. Guided DKS import
passed on all three files. The Windows DCS group flight matrix remains open.
Direct DKS transfer remains a follow-up to the guided workflow.

**v1.129.0** adds a Balad planning starter with two unarmed DCS F-16Cs
on 28 January 2007 and a source for the 14th EFS Block 50 deployment.

**v1.128.1** downloads the dated starter and opens DKS from the Library. In
DKS, pilots choose the downloaded `.miz` in the mission import picker.

**v1.128.0** makes Historical Missions the Library's default view. Pilots
can find missions by historical context, see whether an entry is a fixed
mission or a planning starter, and follow links to its sources. The Afghan
deployments register adds further dated airfield observations. Published
collection revisions are delivered separately from the app.

**v1.127.0** adds dated GWOT deployment backgrounds for Kandahar, Balad and
Al Asad. Two source-linked readings and five unit observations extend the
Historical Library. Matching GWOT sorties can draw archival airfield squares
on the F10 map. The Kandahar entry opens an editable A-10C starter in Builder
for DKS route planning.

The Historical Library now provides 26 source-linked readings, separate
1981/2014 Nevada point charts and 27 unit/aircraft observations. Exact route boundaries, continuous unit assignments and simulator flights remain research/validation work; published dates are not clearance certificates.

**v1.126.0** opens the User Guide in the browser, with direct links to pilot
tasks and an offline PDF from the same source.

**v1.125.1** updates Fly Now with a compact setup, a sortie summary, and a
mobile download below the controls. The User Guide opens with setup and
download steps and includes a linked topic list.

**v1.125.0** adds First Flight lesson downloads and PDF previews, a compact
Fly Now picker with local setup restoration, and independent startup for Home
and Train. The F-4E import test found route and frequency parity, with agency
labels and four stores missing from the DKS display. See
[F-4E import results](dks-validation-1.125.0.md). Windows DCS playthrough and
beginner observation remain open.

**v1.124.0** adds First Flight under Train. The first package has two T-45C
familiarization sorties at Kobuleti. The picker downloads an installed
campaign variant. Windows DCS flight testing and additional variants remain
open.

**v1.123.0** adds exact single-flight waypoints in Builder and MCP/API: lazy map
schematic, coordinate editing, reorder/undo, explicit recovery and matching native
mission/kit documents. ETAs are advisory; AGL, guided routing, per-flight routes
and executable waypoint actions remain future work.

**v1.122.0** adds exact start speed/clock, complete station fits with an explicit
fictional equipment-year override, and aircraft-scoped stores/loadouts/liveries.
Livery coverage remains partial and source-backed; station membership does not
certify every combined fit. Page startup reuses historical input snapshots,
caches unchanged browser catalog projections and preserves early navigation.

**v1.121.1** accepts both `/mcp` and `/mcp/` without redirects, preserving
SDK security and original-path diagnostics. This addresses hosts that remove
the saved URL’s trailing slash. Grok Bot subsequently loaded all six tools and
generated the submitted base recipe through the connector on October 16.

**v1.121.0** fixes the Syria/reversed-rectangle position failure, checks positions
against the same published map authoring envelope in validation and generation,
and adds bounded Admin MCP connection diagnostics. Native mission checks and
app tool loading are separately verified; DCS flight remains unverified.

### Phoenix authoring priorities

1. **Reliable base geometry (shipped):** valid Syria position and saved map
   center, shared validation and published envelope/provenance for all maps.
   This does not certify terrain detail, ground clearance or the user's exact
   Phoenix recipe without its coordinates.
2. **Exact single-flight authoring (shipped in 1.122.0):** explicit start speed in declared
   units, exact local start clock, listed per-station stores, loadout/livery
   catalogs and intentional historical overrides. Preserve the exact date and
   flag a fictional/anachronistic fit instead of quietly rewriting the year.
   Native checks cover saved speed/time and 6 AIM-54A + 2 AIM-9M readback
   on an explicitly fictional 1971 fit, plus both-radio channel checks. Broader
   livery inventories and combined-fit/simulator certification remain open.
3. **Flight composition:** independent human flight (Colt), country and flight
   name controls. Exact single-flight waypoint lists shipped in 1.123.0. Validate aircraft/country/route
   compatibility, preserve one Player across the mission, use Client for other
   human slots and read back each flight/route from the saved archive.
4. **Authored training layer:** declarative enemy groups, target drones, native
   triggers and F10 menus with bounded conditions/actions and resource links.
   No arbitrary code execution. Test saved references and menu/trigger behavior
   in DCS. Until these land, Phoenix stays on its author's pipeline.

**v1.120.1** publishes compact MCP discovery without output schemas, unions or
conditional rules, preserving canonical validation and structured results. The
remaining MCP authoring priorities are custom channel assignments verified on
both F-14 radios, independent flights/routes and the bounded training layer.
These capabilities are planned, not current recipe controls. App connector
acceptance was subsequently verified on v1.121.1; each release still needs its
own direct transport/build checks.

**v1.120.0** adds exact airborne position/altitude, mission date, native Player/Client
control and saved map framing/F10 visibility to agent/API recipes. Inline MCP
discovery schemas reduce translation requirements; app connector acceptance remains
separate from direct server verification. Dedicated Builder controls remain a future UX item.

**v1.119.0** adds MCP build activity to Admin Analytics and fixes custom-domain
MCP Host acceptance while retaining the Fly hostname; app tool loading remains under investigation. Tracking begins with this
release; older MCP builds are unknown. v1.118.1 corrected Library
collection-row typography and action sizing.
v1.118.0 added visible mission renaming and dedicated map/aircraft filters to
the personal pages added in v1.117.0, with search, sorting and
explicit, revocable sharing of chosen missions or an unlisted personal page.
v1.116.0 added selection saving before generation. Saved selections
are separate from original generated mission and Kit archives introduced in v1.115.0. Guest use remains available. Shared
Authentic sign-in, cloud training progress and Discord posting remain future
integration. The product has four doors (Fly now · Library · Train · Builder), thirteen
maps, the existing Flightline visual design, the published pack format and
F-4E training pipeline. Builder supports veteran AI wingmen within the
player flight, including a solo four-ship; the static New in DCS promotion
rail is removed. A public Streamable HTTP MCP endpoint now exposes catalog
discovery, recipe validation and native mission-kit downloads, with a public
agent integration guide and discovery index. Library separates missions from
collections, checks fixed requirements and selectable variants, and keeps
search close to a shorter catalog with accessible controls. The release includes the airfield guide and reliability
boundaries for recipe validation, Mission Kits, generation capacity, artifact
serialization and pack publication. The comm-plan layout and three recovered
generators are included. The 17 audited behavioral Library mismatches and
preset inconsistency are corrected; three exercises explicitly require human
instruction. See [correction evidence](library-validation-1.108.0.md). DCS flight
validation and the separate historical boundary/date findings remain open.
The earlier parking and livery corrections include all 1,397 Iraq stand
directions and bounded Cold War U.S. Phantom static skins.
Every delivered change now receives a semantic version increment, including
development branches. **Architecture migration completed in v1.108.2:** Builder
phases, document facts, API routers/services and browser controllers have explicit
owners; release producers share one registry and public pack publication uses
immutable revisions and one Fly catalog owner. Public contracts were preserved,
so semantic versioning classifies that refactor as a patch. See
[completion and evidence](architecture-2.0.md). Historical content research and
DCS flight verification remain separate from source refactoring. The current
release adds selection readiness to all generation doors and emitted flight
counts to Mission Kits. Routed integration ZIPs now serialize actual coordinates
and native navigation fields. A five-mission validation pack is generated;
DCS flights remain unrun. A bounded native F-14B(U)/Caucasus DKS import was
observed. See [import results](dks-validation-1.112.0.md).

Pack uploads and review saves now report server-storage failures explicitly;
failed review saves retain the author's draft fields. The production catalog
volume was expanded to 3 GB after reaching capacity, preserving installed
packs, revisions and backups. Revision retention and capacity planning remain
operational responsibilities.

## The bets

Four themes carry the next two quarters. Everything in Now/Next hangs off one
of them; an item that hangs off none is a candidate for *Later* or for no.

1. **Truth.** The thing no commercial campaign has: a file that cannot
   disagree with its brief. Comm plan shipped. Remaining gaps are in the
   cockpit, where only a sortie can look.
2. **The pipeline, finished before it is widened.** One aircraft flown to
   graduation beats three shipped. Growth is by reuse (BFM cards, AAR lanes,
   Case III are airframe-agnostic), not by new syllabi.
3. **The squadron's desk is someone else's product.** Digital Kneeboard
   Simulator shipped, in Aug–Oct 2026, a roster, courses with gradesheets,
   a currency board, ATO posting, LSO grading and Tacview debriefs — most
   of what the Dash-One PRD described. **Dash-One is paused** (October
   2026) pending a decision on what, if anything, it does that DKS does
   not. Sortie Starter's job is unchanged: be the mission engine whose file
   cannot disagree with its brief, and hand that file to whichever desk
   the squadron uses. Progress currently stays browser-local; optional personal
   mission storage is reopened for consideration in F13/F15 below.
4. **The Doc folder and the campaign.** What every commercial campaign ships
   and we do not yet: a printed brief, a kneeboard PDF, an in-flight guide
   per map, and chained sorties with the clock and fuel carried — all derived
   from the recipe so they cannot drift.

## ▶ Now

- **Verify 1.108.0 in DCS.** Fly the corrected moving convoy, native JTAC,
  A-6 strike/recovery and TARPS sorties end to end. Code/archive checks and
  production health are separate from simulator flight verification. The
  v1.113.0 pack (`scripts/build_validation_pack.py`) supplies deterministic
  missions, native expected facts, checkpoint instructions and results.csv.
  Record DCS/module versions and logs/tracks/imagery; all four flight cases
  remain NOT RUN. *Bet 1.*
- **Close the F-14B(U) front-seat question in the cockpit.** The file, the
  card and both radios agree; Heatblur's own missions program the jet the
  same way. Discriminator: fly the same mission in the plain F-14B. The ME
  now shows channel names, which is the second way to check. Rob's sortie,
  not code. *Bet 1.*
- **Historical truth before expansion.** Dated corrections and adaptation
  disclosures shipped in v1.108.3 ([correction ledger](historical-content-1.108.3.md)).
  Research the remaining exact geometry, operational validity, capture/opening
  dates and unit rosters; a successful build is not historical proof. *Bet 1.*
- **Formation departures (AI runway line-up).** DCS 2.9.34 added the
  advanced waypoint action, 2.9.30 the group option; pydcs has neither and
  does not need to. The feature is built end to end — a *Formation
  departures* knob beside Pattern traffic, two-ship sections that carry
  the action, the brief sentence, 17/17 mutations — behind one gate: the
  Lua encoding has to come from a Mission-Editor-saved `.miz`, not a
  guess. **Rob: save the same 2-ship AI group twice, option on and off,
  and send both files.** One dict later the knob appears. Note ED's own
  campaign authors removed the feature in the same patch that shipped the
  option; it stays off by default. *Bet 1.*

## ◇ Next

- **A squadron's ladder inside its pack.** The comm table is per mission and
  per browser; a `comms` block in a course pack makes it per squadron, so
  every mission in the pack is on the SOP without anyone typing. *Bet 3.*
- **Extend the DKS import validation.** The F-14B(U) and F-4E imports
  retained route and radio frequencies. Verify agency and loadout correction,
  kneeboard export size, cartridge behavior where supported and cockpit loading.
  Observe one pilot fly the original F-4E lesson and review a chosen replay.
  [F-14B(U) results](dks-validation-1.112.0.md) ·
  [F-4E results](dks-validation-1.125.0.md). *Bet 3.*
- **Cockpit-parameter verification.** The readback gate is built and off on
  the F-14 and Hornet until `list_cockpit_params()` output arrives for each;
  then `cockpit.py` gains two lines and the channel-2 problem is caught by
  the mission itself. *Bet 1.*
- **Bet 1 needs eyes.** The say/do reader must read kneeboard images, not
  only text — 60 of 97 corpus missions brief "refer to the PDF". *Bet 1.*
- **The Doc folder**, then **campaign export** (`.cmp`, chained sorties,
  score-keyed alternates — no Lua, the platform does it). *Bet 4.*
- **F-4E FRS units** — instrument recovery (TACAN penetration, ILS to
  minimums) and radar work with Jester — then a **UPT school on a free
  trainer** so the pipeline is universal (TF-51D is in every install). *Bet 2.*
- **Keep the gate fast.** Focused development checks and bounded parallel
  release tests now ship. Track runtime and peak memory as coverage grows;
  preserve semantic mission checks and the full release gate.
- **Fuel on the card** — a per-airframe burn table turns each ETA into a
  planned fuel state; JOKER and BINGO become computed numbers. Data before
  code. **Timing on the other routed cards** (White Knights, Case III).
- **AI loadouts, phase 3** — Iron Hand strikers and escorted bombers still
  carry the air-to-air table. **Verified liveries** — blocked on one
  command against a real DCS install for broad coverage. Version 1.108.1 now
  supplies bounded Cold War USA F-4 static choices with exact-model provenance;
  other eras/nations still need verified choices and rendered checks.
  **Verified magnetic variation** —
  until a per-theater table exists, TRUE and labelled is the honest answer.

## ◈ Later (demand-gated — the analytics tab decides)

- Quick Flight completion (Pattern Work, The Boat) · callsign polish ·
  "bandit fit" toggle · mixed-type flights · the heritage layer of Flightline.
  Library curation, moving convoys, multiplayer, helicopters/CSAR and maritime
  strike have more specific candidate scopes in F01, F07, F14, F19 and F20.

## Feature candidates — for consideration, 2 October 2026

These are **proposals for owner review**, not delivery commitments or additions
to the active Now queue. They combine the product, DCS and architecture views.
The [Library validation audit](library-validation-2026-10-02.md) found behavior
mismatches in 17 entries despite 334 successful builds. Release 1.108.0
corrects those contracts and disclosures. Simulator verification and historical
corrections continue before new missions and social features. Existing roadmap items are refined below,
rather than counted as newly invented capabilities.

**Priority and sizing:** P1 = consider first; P2 = consider after the mission
foundation passes; P3 = discovery or demand-gated. S/M/L are relative scope
estimates, not calendar promises. Reach and development capacity are not yet
measured, so a numerical RICE ranking would imply precision we do not have.
Evidence is identified as an audit finding, an owner request or a hypothesis.
Assign an owner and estimate delivery only when a candidate is selected.

**Foundation before expansion:** repair the shared effective recipe/browser
state behavior, task-specific payloads and missing actors identified by the
audit. Add explicit generated-artifact contracts for each card and a small DCS
flight-validation matrix. Successful generation, structural validation and
flight testing are separate statuses. Content revisions and their test evidence
must remain identifiable after generator updates.

**Consider first — confidence and preparation**

- **F01 · A Library that explains what each entry supplies.** P1 / M.
  Separate missions, coached lessons, self-directed exercises, reference setups
  and multi-ride tracks. Add historical classification and expose what is
  scripted, what requires another human, and what is measured. Build on existing
  filters and tracks. **Evidence:** audit and owner request. **Depends on:**
  content contracts. **Accept when:** each card and its generated brief agree
  about mode, actors and assessment; users can distinguish a lesson from a
  reference setup before downloading.
- **F02 · Complete mission readiness and compatibility.** P1 / M.
  First slice shipped in v1.113.0: all generation doors check effective
  selections and show known terrain/player/ship requirements, declared
  ownership, human/AI aircraft and parking/survey limits. Generated manifests
  report actual flight counts. All DCS flights remain explicitly unverified.
  Remaining: complete AI/mod dependency data and validated crew-seat metadata;
  store simulator validation with exact content/DCS/module revisions.
  Show required terrain, aircraft/mods and ship modules, player/crew seats,
  essential equipment and validation status before Generate. Extend the existing
  owned-module selection into a check of the complete mission, including AI and
  carrier dependencies. **Evidence:** audit. **Depends on:** versioned manifests
  and effective recipes. **Accept when:** known incompatible combinations give
  an actionable explanation, and every validation badge names its content and
  DCS/module revision rather than asserting an unrestricted pass.
- **F03 · Preview the generated mission before downloading.** P1 / M.
  Provide a compact theater preview with home/deck, targets, support aircraft,
  threat rings, applicable historical airspace and any authored route. Let the
  pilot verify the intended setup. **Evidence:** audit; usability hypothesis.
  **Depends on:** a read-only summary derived from the emitted artifact.
  **Accept when:** the preview and download use the same build ID, with no
  independently recomputed targets or invented route.
- **F04 · Historical date and authenticity controls.** P1 / L.
  Select a supported scenario date and distinguish reconstruction, historical
  adaptation and fictional exercise. Apply date ranges to overlays, factions,
  airbase host/operators, deployments, aircraft and stores. Show sources and
  approximate geometry clearly. **Evidence:** historian audit and owner request.
  **Depends on:** curated temporal data and DCS substitutions. **Accept when:**
  the 1973/1980/1982 scenarios emit matching dates and later boundaries/weapons
  cannot silently enter historically strict configurations.
- **F05 · Parking and departure readiness.** P1 / M.
  Show stand capacity, aircraft-size compatibility, reserved player/AI parking
  and parked-aircraft orientation. Identify which values are surveyed and which
  are fallbacks. Add a reusable survey/import workflow for missing map data.
  **Evidence:** owner requests and existing parking work. **Depends on:**
  versioned airport surveys and allocation checks. **Accept when:** supported
  stands have evidence for location and heading, oversized or conflicting
  assignments are detected, and sampled populated ramps depart successfully
  in DCS. This extends existing heading support.
- **F06 · Task-specific weapons and delivery presets.** P1 / M.
  Offer a small set of usable fits for the selected job: SEAD, precision strike,
  unguided delivery, recon or clean training. Add fuze/delivery settings where
  their encoding is verified, and print the same settings on the stores card.
  **Evidence:** audit and prior weapon-settings investigation. **Depends on:**
  aircraft capability data and Mission-Editor-saved reference files.
  **Accept when:** each preset contains the required weapon/pod and supported
  settings; the aircraft, preview and kneeboard agree. Keep choices focused
  instead of adding a full pylon editor.

**Consider after the foundation — better sorties and return use**

- **F07 · Complete, replayable scenario objectives.** P2 / L.
  Start with controlled intercept, moving convoy overwatch, troops in contact
  and escorted strike. Supply the actual actors, routes and events; state
  completion criteria and intentional limits on reset/replay. **Evidence:**
  audit. **Depends on:** repaired payloads and actor/task contracts. **Accept
  when:** one representative mission in each family is flown through its
  advertised objective and recovery in DCS. This expands the existing moving
  convoy idea after repairing the current cards.
- **F08 · Duration, fuel and recovery planning.** P2 / L.
  Extend the existing Fuel on the card/Timing items with estimated sortie length,
  tanker plan, computed JOKER/BINGO and suitable divert/recovery options.
  **Evidence:** existing roadmap; product hypothesis. **Depends on:** measured
  per-airframe burn assumptions, route/time data and compatible landing fields.
  **Accept when:** the briefing exposes assumptions and fuel reserves, and
  representative profiles validate the estimates. Do not imply that an estimate
  is a live aircraft fuel measurement.
- **F09 · Missions that fit the pilot's available session.** P2 / M.
  Offer short, standard and extended sessions with suitable ramp/air/deck starts,
  transit distances and preparation requirements. Pair these with a small set
  of supported skill presets. **Evidence:** usability hypothesis. **Depends on:**
  F01/F08. **Accept when:** sampled sorties fit the advertised time band and
  difficulty changes observable settings, without changing the central lesson.
- **F10 · Save and compare mission remixes.** P2 / M.
  Extend existing seeds and recipe sharing with named variants: change weather,
  time, threats or start position and see what changed. Offer repeatable training
  setups and fresh combat variants. **Evidence:** replay-value hypothesis.
  **Depends on:** normalized, versioned recipes and F03. **Accept when:** a
  same-seed comparison preserves unchanged settings and identifies content/engine
  updates that prevent an exact rebuild.
- **F11 · One complete flight pack.** P2 / M.
  Refine the existing Doc folder item into one download containing the mission,
  brief, readable kneeboard, communications, stores, map and a short installation
  note. Include accessibility/VR legibility review of the pages. **Evidence:**
  existing roadmap and product hypothesis. **Depends on:** one artifact manifest.
  **Accept when:** filenames/build IDs agree, every required document is included,
  and the pack can be installed from its instructions without using the Builder.
- **F12 · Honest debrief and training progress.** P2 / M.
  Extend existing gradesheets and local progress with a sortie review showing
  measured results, manual instructor items and next practice suggestions.
  Support explicit self-report and export; prototype result import only for a
  verified DCS output format. **Evidence:** existing training mechanics; return-use
  hypothesis. **Depends on:** assessment contracts and F13. **Accept when:**
  an unobserved action never becomes a scored pass, manual completion is labeled,
  and exported progress round-trips correctly.
- **F13 · My Missions on this device.** P2 / M.
  Named cloud recipe selections are implemented in v1.116.0 alongside Library
  references. Extend these into local/offline favorites,
  collections, notes and revision history, with JSON import/export. Separate
  saved recipes from downloaded mission files and identify when regeneration
  would change the content. **Evidence:** owner request to save missions.
  **Depends on:** recipe versioning and storage migration. **Accept when:** users
  can save multiple missions, reload and export them, with clear behavior if
  browser storage is unavailable. Later cloud storage can use the same model.
- **F14 · A cooperative flight package for friends.** P2 / L.
  Offer validated two/four-aircraft packages and supported multicrew roles, with
  task allocation, a common comm plan and per-flight briefing. Distinguish crew
  seats in one aircraft from separate client aircraft. **Evidence:** DCS/product
  hypothesis and seat-count audit. **Depends on:** F02/F06/F11 and a multiplayer
  smoke test. **Accept when:** advertised roles can join the same mission and
  fly the objective; module/crew restrictions are explicit before Generate.

**Explore later — social use and broader mission families**

- **F15 · Optional Discord sign-in and cloud My Missions.** P3 / L.
  First capability implemented in v1.115.0: optional Discord identity, private
  original `.miz` and matching Kit archives, saved recipes/release provenance,
  naming, export, deletion and owner-volume storage. Production consent and
  cross-device checks still require a real Discord user. Shared Authentic
  identity and cloud training progress remain follow-up work. v1.116.0 adds
  named recipe selections and published Library mission/collection references. Guest generation and local progress remain available.
- **F16 · Share a mission on Discord.** P3 / M.
  v1.117.0 implements copyable, revocable mission/page links and read-only
  visitor downloads. Automatic Discord posting remains future work.
  Extend existing recipe links with a share card showing map, aircraft, era,
  player roles, prerequisites and a preview. Provide a stable landing page from
  which others can inspect and regenerate/download the referenced revision.
  **Evidence:** owner request. **Depends on:** F02/F03/F10 and stable sharing
  identifiers; private cloud sharing also depends on F15. **Accept when:** the
  recipient gets the described setup and private drafts stay private. Begin
  with a user-copied link/card; any bot posting would be a separately scoped,
  explicitly authorized integration.
- **F17 · Pack authoring and content review tools.** P3 / L.
  Extend existing admin pack uploads with a manifest editor, lint report,
  description-versus-actor checks, review status and revision comparison. Include
  author, license, historical sources and requirements. **Evidence:** Library
  audit and existing pack architecture. **Depends on:** F01/F02 contracts and
  content versioning. **Accept when:** a pack can be staged, reviewed and rolled
  back without a code deploy; source generation and installed bytes receive
  separate validation evidence.
- **F18 · Short linked operations.** P3 / L.
  Refine existing campaign export into a small, authored sequence: suppression,
  strike and recovery, with documented success/failure branches and briefing
  continuity. Validate the selected campaign format and carried state before
  promising persistence. **Evidence:** existing roadmap; retention hypothesis.
  **Depends on:** F07/F08/F11 and a DCS campaign-format spike. **Accept when:**
  a complete sequence is flown and transitions obey its stated conditions.
- **F19 · Helicopter transport and rescue starters.** P3 / L.
  Expand existing helicopter/FARP and CSAR ideas with an initial transport or
  pickup/return mission. Add surveyed helicopter-compatible starts, usable
  landing areas and role-specific briefs. **Evidence:** existing backlog;
  demand hypothesis. **Depends on:** helicopter placement and a verified pickup
  completion condition. **Accept when:** the chosen module can complete the
  stated task; any cargo interaction, external script or mod is explicitly
  declared and tested before inclusion.
- **F20 · Maritime interdiction and naval strike.** P3 / L.
  Expand the existing anti-ship idea into one validated moving ship/convoy
  scenario, suitable weapons, target identification/ROE and a recovery plan.
  **Evidence:** existing backlog and owner interest in carriers. **Depends on:**
  F06/F07, ship routing and verified attack behavior. **Accept when:** targets
  follow the authored route and the supported aircraft can complete the attack
  under the briefed conditions. Evaluate map water and terrain constraints
  explicitly, including Germany, before advertising carrier-based variants.

## Candidate architecture and decision gates

**Incremental architecture:** keep recipe resolution, content contracts,
historical data, mission composition, artifact inspection and delivery as
separate responsibilities. Introduce versioned schemas at their boundaries.
Refactor `builder.py` around selected features rather than doing a broad rewrite
before a user-visible improvement. Add DCS/PyDCS behavior through focused
adapters supported by Mission-Editor-saved fixtures and cockpit tests.

**Dependency order:** shared effective recipe and artifact contracts →
F01/F02/F06 → F03/F04/F05 → complete scenario families. Saved-recipe versioning
supports F10/F13, then F15/F16. Fuel data supports F08, which supports session
planning and linked operations. This is a sequence of prerequisites, not a
calendar or a requirement to finish every candidate.

**Delivery and hosting:** keep job execution and artifact storage behind
interfaces so local storage and future cloud saves can evolve independently.
Before selecting Render or Fly.io, benchmark peak generation memory, queue time,
download reliability and persistence/recovery. A provider change requires that
evidence; this feature list does not assume migration is necessary.

**Select a first slice:** fix the audited missions and preset flow, then choose
F01/F02 plus one of F03 or F13 based on pilot feedback. Collect a baseline for
generation/download success, incompatible downloads, time to a usable sortie,
repeat generation and mission-related reports. Treat download success as a
delivery measure; it cannot establish that a DCS sortie worked. Review expansion
only after representative pilots complete the repaired missions.

**DCS reference:** use the [official DCS User Manual](https://www.digitalcombatsimulator.com/en/downloads/documentation/dcs-user_manual_en/)
for mission/campaign concepts, then verify exact file encodings and behavior
against the supported DCS build. Documentation and a successful PyDCS build do
not substitute for flight validation.

## Decided — and not re-opening without a reason

- **No waypoint editor.** Where a mission needs a plan, the mission brings it.
- **No Lua in the library.** Trigger-only, so every mission is inspectable
  and portable. Revisit only as an opt-in for the campaign engine.
- **No guessed encodings.** A Mission Editor feature enters the generator
  only after a file the Editor saved has been read; until then the knob
  does not exist (see `lineup.py`).
- **Optional accounts, guest generation.** The owner authorized Discord
  profiles and private saved missions; v1.115.0 implements the first milestone.
  Generation and local training progress remain available without accounts.
  Shared identity and cloud training progress remain future work. Squadron rosters and
  operational administration remain the squadron desk's responsibility.
- **Channels are fixed.** Frequencies are what SOPs differ on; the ladder's
  shape is what makes it learnable.
- **This page is the owner's.** The public reads the changelog.

---

*Rule of the page: this roadmap is updated in the same commit as any release
that ships one of its items, and the version line above is checked by the
release script. A stale roadmap is a bug — file it.*
