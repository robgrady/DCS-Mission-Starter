/* A terrain foundation is independent from the authored exercise or drill. */
function createTerrainBases({state, options, quick, read, apply, changed, refreshQuick}) {
  const byId = id => document.getElementById(id);
  const current = map => options()?.terrain_bases?.[map];
  const training = () => !!state.terrainBase && state.terrainBase === current(state.map)?.training;
  const initial = (map, era) => era === 'modern' ? current(map)?.id || null : null;
  let prior = null;

  function draw(selectId, map, era, selected, allowTraining) {
    const select = byId(selectId);
    const base = current(map);
    byId(selectId + '_wrap').hidden = !base && !selected;
    if (!base && !selected) return;
    const choices = [new Option('Standard map', '')];
    if (base) {
      choices.push(new Option('Airspace + Blue nav points', base.id),
        new Option('Airspace only', base.id + '-chart'),
        new Option('Blue nav points only', base.id + '-nav'));
      if (allowTraining && base.training && era === 'modern')
        choices.push(new Option('Falklands Peacetime Training · scripted', base.training));
    }
    const missing = selected && !choices.some(o => o.value === selected);
    if (missing) choices.push(new Option('Saved template unavailable', selected));
    select.replaceChildren(...choices);
    select.value = selected || '';
    const info = byId(selectId + '_info');
    if (missing) {
      info.textContent = 'Restore the original template on this server or choose Standard map.';
      return;
    }
    const credit = 'Map template by ' + base.author + ' · ' + base.edition;
    const text = !selected ? 'Use only Sortie Starter graphics.' :
      selected === base.training ? 'Air start near Mount Pleasant. Includes ATIS, two tankers, Second Creek Range and Lua scripts.' :
      era !== 'modern' ? 'Modern reference data. Keep Standard map for period charts.' :
      map === 'falklands' ? 'Reference map only. Choose scripted training in Builder for live services.' :
      'Reference points leave your assigned flight plan intact.';
    info.textContent = credit + ' · ' + text;
  }

  function sync() {
    draw('terrain_base', state.map, state.era, state.terrainBase, true);
    const locked = training();
    byId('training_world').hidden = !locked;
    byId('training_support').hidden = !locked;
    for (const id of ['home', 'coalition', 'start', 'time_of_day', 'weather', 'density'])
      byId(id).disabled = locked;
    for (const id of ['tog_pattern', 'tog_carrier', 'sup_air', 'sup_tgt']) byId(id).inert = locked;
    for (const id of ['bb_historical_airspace', 'bb_navpoints']) byId(id).disabled = locked;
    document.body.classList.toggle('training-world', locked);
  }

  function restore(recipe) {
    state.terrainBase = recipe.terrain_base || null;
    prior = null;
    sync();
  }

  function choose(value) {
    const base = current(state.map);
    const r = read();
    if (base?.training && value === base.training) {
      const comms = Object.fromEntries(Object.entries(r.comms || {})
        .filter(([key]) => ['flight_common', 'tactical'].includes(key)));
      apply({...r, ...base.settings, terrain_base:value, corridors:[], comms, player_slot:null,
        start_position:null, start_speed:null, start_altitude:null, map_view:null});
      prior = r;
    } else if (training()) {
      const flight = {aircraft:r.aircraft, slots:r.slots, veteran_wingmen:r.veteran_wingmen,
        callsign:r.callsign, player_arm:r.player_arm, player_load:r.player_load, seed:r.seed};
      apply({...(prior || {map:r.map, era:r.era, mission_kind:'open'}), ...flight, terrain_base:value});
    } else {
      state.terrainBase = value;
    }
    changed();
  }

  function switchContext(map, era) {
    if (state.map === map && state.era === era) return;
    if (training()) choose(null);
    state.terrainBase = initial(map, era);
    prior = null;
  }

  byId('terrain_base').onchange = event => choose(event.target.value || null);
  byId('qf_base').onchange = event => {
    quick.terrainBase = event.target.value || null;
    refreshQuick();
  };
  function quickSelection(era) {
    const key = quick.map + '/' + era;
    if (quick.baseContext !== key) {
      quick.baseContext = key;
      quick.terrainBase = initial(quick.map, era);
    }
    draw('qf_base', quick.map, era, quick.terrainBase, false);
  }
  return {restore, switchContext, sync, training, quickSelection};
}
