/* Builder flight stores. The catalog lists DCS station numbers, not attachment
   coordinates. A numbered board avoids implying a physical layout or symmetry. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const arm = $('player_arm'), weight = $('player_load'), description = $('player_arm_desc');
  if (!arm || !weight || !description) return;

  description.insertAdjacentHTML('afterend', `
    <div id="station_tools">
      <button type="button" id="station_open" aria-haspopup="dialog">Edit stations</button>
      <button type="button" id="station_auto" hidden>Use automatic loadout</button>
      <span id="station_summary" role="status"></span>
    </div>`);
  const dialog = document.createElement('dialog');
  dialog.id = 'station_editor';
  dialog.setAttribute('aria-labelledby','station_title');
  dialog.innerHTML = `
    <div class="station-head">
      <h2 id="station_title">Flight loadout</h2>
      <span id="station_context"></span>
    </div>
    <div class="station-body">
      <p id="station_message" role="status"></p>
      <div id="station_work" hidden>
        <div class="station-start">
          <div><label for="station_preset">Start from a loadout</label>
            <select id="station_preset"></select></div>
          <button type="button" id="station_clean">Empty all</button>
        </div>
        <p>Each aircraft in your flight gets these stores. Unassigned stations stay empty.</p>
        <div id="station_board"></div>
        <p id="station_note" role="status"></p>
        <p class="station-caption">DCS station numbers in order. Listed stores are checked individually. Verify clearance, weight and module compatibility in the Mission Editor.</p>
      </div>
    </div>
    <div class="station-actions">
      <strong id="station_count" aria-live="polite"></strong>
      <button type="button" id="station_cancel">Cancel</button>
      <button type="button" id="station_apply" disabled>Apply loadout</button>
    </div>`;
  document.body.appendChild(dialog);

  let request, owner, draft;
  function context() {
    const settings = S.engineSettings || {}, template = OPT.templates[S.template];
    const map = OPT.maps[S.map], aircraft = $('aircraft').value;
    const date = settings.mission_date || template?.historical_context?.[S.era]?.[S.map]?.date
      || map?.lineups?.[settings.lineup]?.scenario_date || map?.presets?.[S.era]?.historical_context?.date;
    const fixed = settings.formation || settings.cq_ride || template?.fixed_stores ||
      ['backseat_izlid','backseat_intercept','rio_fleet_defense'].includes(S.template) ||
      (settings.player_fit && settings.player_fit !== 'auto');
    return {aircraft, era:S.era, date, kind:S.kind || 'open', fixed};
  }
  function reset() {
    if (!S.engineSettings) return;
    delete S.engineSettings.player_stores;
    delete S.engineSettings.allow_anachronistic_stores;
    owner = null;
  }
  function sync() {
    const {aircraft, era, date, fixed} = context();
    // An incoming shared recipe supplies its own stores object. Only discard
    // the previous flight's object when the user changes aircraft or date.
    const fit = S.engineSettings?.player_stores;
    const key = JSON.stringify([aircraft,era,date]);
    if (fit != null && owner?.fit === fit && owner.key !== key) reset();
    const active = S.engineSettings?.player_stores != null;
    owner = active ? {fit,key} : null;
    const count = active ? Object.keys(fit).length : 0;
    weight.disabled = active || !arm.checked;
    weight.parentElement.hidden = active;
    description.hidden = active || !!fixed;
    $('station_auto').hidden = !active;
    $('station_open').disabled = !arm.checked || !aircraft || !date || !!fixed;
    $('station_summary').textContent = fixed ? 'This exercise sets the loadout.'
      : !arm.checked ? 'Enable armament to edit stations.'
      : !aircraft || !date ? 'Choose a map, era and aircraft first.'
      : active ? (count ? 'Custom · '+count+(count === 1 ? ' station loaded' : ' stations loaded') : 'Clean · all stations empty')
        + (S.engineSettings.allow_anachronistic_stores ? ' · fictional override' : '') : '';
  }
  arm.addEventListener('change', () => {
    if (!arm.checked) reset();
    sum();
  });
  $('station_auto').onclick = () => { reset(); sum(); weight.focus(); };

  async function catalog(kind, current, signal) {
    const params = new URLSearchParams({kind, aircraft:current.aircraft, era:current.era,
      on:current.date, limit:'50'});
    const rows = [];
    let offset = 0;
    do {
      params.set('offset',offset);
      const response = await fetch('/api/authoring-catalog?'+params, {signal});
      if (!response.ok) throw Error('catalog');
      const page = await response.json();
      rows.push(...page.items);
      if (!page.has_more) break;
      if (!(page.next_offset > offset && page.next_offset < page.total)) throw Error('pagination');
      offset = page.next_offset;
    } while (true);
    return rows;
  }

  function board(current, stores, presets) {
    const available = new Map();
    for (const store of stores) {
      for (const n of store.stations) {
        const id = String(n);
        if (!available.has(id)) available.set(id, []);
        if (store.historical_status !== 'outside_recorded_window') available.get(id).push(store);
      }
    }
    const preset = $('station_preset');
    preset.replaceChildren(new Option('Custom', ''));
    dialog.querySelector('label[for=station_preset]').textContent = kindDef(current.kind).label+' loadout';
    const choices = presets.filter(row => row.recipe.mission_kind === current.kind);
    for (const row of choices) {
      const level = row.recipe.player_load;
      const count = Object.keys(row.player_stores).length;
      const label = level[0].toUpperCase()+level.slice(1)+' · '+count+(count === 1 ? ' station' : ' stations');
      const option = new Option(label, level);
      option.title = row.label;
      preset.add(option);
    }
    const saved = S.engineSettings?.player_stores;
    const initial = choices.find(row => row.recipe.player_load === weight.value);
    if (saved == null && !initial) throw Error('missing preset');
    preset.value = saved == null ? weight.value : '';
    draft = {...(saved ?? initial.player_stores)};
    // Retain incompatible imported stations until the pilot explicitly clears
    // one or replaces the entire fit. Cancel leaves the original untouched.
    for (const id of Object.keys(draft)) if (!available.has(id)) available.set(id, []);
    const tiles = [];
    const grid = $('station_board');
    grid.replaceChildren();
    for (const id of [...available.keys()].sort((a,b) => Number(a)-Number(b))) {
      const rows = available.get(id);
      const tile = document.createElement('div');
      const label = document.createElement('label');
      const select = document.createElement('select');
      select.id = 'station_store_'+id;
      label.htmlFor = select.id;
      label.textContent = 'Station '+id;
      select.add(new Option('Empty',''));
      const seen = new Set(), duplicate = new Set();
      for (const row of rows) {
        if (seen.has(row.label)) duplicate.add(row.label);
        seen.add(row.label);
      }
      for (const row of rows) {
        const name = row.label + (duplicate.has(row.label) ? ' · '+row.clsid : '');
        select.add(new Option(name + (row.historical_status === 'unknown' ? '\u00a0†' : ''), row.clsid));
      }
      if (draft[id] && !rows.some(row => row.clsid === draft[id])) {
        const missing = new Option('Unavailable · '+draft[id], draft[id]);
        missing.disabled = true;
        select.add(missing);
      }
      select.onchange = () => {
        if (select.value) draft[id] = select.value;
        else delete draft[id];
        preset.value = '';
        refresh();
      };
      // Wrap long names at phone widths. Keep a native picker over the
      // whole field for keyboard, touch and assistive technology.
      const field = document.createElement('div');
      const caption = document.createElement('span');
      field.className = 'station-choice';
      caption.setAttribute('aria-hidden','true');
      field.append(select,caption);
      tile.append(label,field);
      grid.appendChild(tile);
      tiles.push({id, rows, tile, select, caption});
    }
    function refresh() {
      const invalid = [];
      for (const {id, rows, tile, select, caption} of tiles) {
        const value = draft[id] || '';
        const error = value && !rows.some(row => row.clsid === value);
        if (error) invalid.push(id);
        select.value = value;
        caption.textContent = select.selectedOptions[0]?.textContent || 'Unavailable';
        select.disabled = !rows.length && !value;
        select.setAttribute('aria-invalid',String(!!error));
        tile.className = error ? 'unavailable' : value ? 'loaded' : '';
      }
      $('station_count').textContent = Object.keys(draft).length+' / '+tiles.length+' loaded';
      $('station_apply').disabled = !!invalid.length;
      $('station_note').textContent = invalid.length
        ? 'Clear or replace unavailable stores on station '+invalid.join(', ')+'.'
        : 'Stores outside recorded service dates are excluded. † Service dates unknown.';
    }
    preset.onchange = () => {
      const row = choices.find(item => item.recipe.player_load === preset.value);
      if (row) { draft = {...row.player_stores}; refresh(); }
    };
    $('station_clean').onclick = () => { draft = {}; preset.value = ''; refresh(); };
    refresh();
  }
  $('station_open').onclick = async () => {
    const current = context();
    const controller = new AbortController();
    request?.abort();
    request = controller;
    $('station_context').textContent = acLabel(current.aircraft)+' · '+current.date;
    $('station_work').hidden = true;
    $('station_message').textContent = 'Loading compatible stores…';
    $('station_count').textContent = '';
    $('station_apply').disabled = true;
    dialog.showModal();
    dialog.querySelector('.station-body').scrollTop = 0;
    try {
      const [stores, presets] = await Promise.all(['stores','loadouts'].map(
        kind => catalog(kind,current,controller.signal)));
      if (controller.signal.aborted || request !== controller || !dialog.open) return;
      if (!stores.length) {
        $('station_message').textContent = 'No station data is available for this aircraft.';
        return;
      }
      board(current,stores,presets);
      $('station_message').textContent = '';
      $('station_work').hidden = false;
      $('station_apply').onclick = () => {
        if (JSON.stringify(current) !== JSON.stringify(context()) || !arm.checked) {
          dialog.close();
          return;
        }
        S.engineSettings ||= {};
        S.engineSettings.player_stores = {...draft};
        delete S.engineSettings.allow_anachronistic_stores;
        dialog.close();
        sum();
      };
    } catch (error) {
      if (controller.signal.aborted || request !== controller) return;
      controller.abort();
      $('station_message').textContent = 'Could not load the station catalog. Cancel and reopen to retry. Your loadout is unchanged.';
    }
  };
  $('station_cancel').onclick = () => dialog.close();
  dialog.onclose = () => { if (!dialog.open) request?.abort(); };
  globalThis.stationEditor = {sync};
})();
