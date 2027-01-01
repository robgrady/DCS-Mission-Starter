(() => {
  const dialog = document.getElementById('layers');
  const el = id => document.getElementById('layer-' + id);
  const file = el('file'), preview = el('preview'), save = el('save');
  const parking = el('park'), scenery = el('scenery'), options = el('options');
  let meta, link, pending, visual;
  const drafts = new Map();
  const layoutKey = () => [el('field').value,el('era').value,el('country').value].join('/');
  const settings = () => ({
    parking:parking.checked, scenery:scenery.checked, estimate:el('estimate').checked,
    era:el('era').value, field:Number(el('field').value), country:el('country').value,
    density:el('density').value
  });
  const va = id => document.getElementById('va-'+id);
  va('upload').onclick = () => window.visualAirfields.openUpload(file.files[0],settings(),visual,p=>{
    visual=p;
    drafts.set(layoutKey(),p);
    el('estimate').checked=p.estimate;
    update();
  });
  va('auto').onclick = () => {drafts.delete(layoutKey());visual=null;update();};
  const say = text => { el('status').textContent = text; };

  function resetCopy() {
    if (link) URL.revokeObjectURL(link);
    link = null;
    save.hidden = true;
    save.removeAttribute('href');
    say('');
  }

  function update() {
    resetCopy();
    const field = meta.fields.find(f => f.id === Number(el('field').value));
    el('controls').hidden = !parking.checked;
    el('park-note').textContent = !el('country').options.length ?
      'Assign a country to blue or red in Mission Editor to add aircraft.' : field ? 'Uses the selected coalition’s aircraft mix and skips occupied stands.' :
      'No fixed-wing stands available on this terrain.';
    if (field) el('survey').textContent = field.surveyed + ' of ' + field.total + ' stands have surveyed headings.';
    va('auto').hidden = !visual;
    window.visualAirfields.manifest(va('upload-list'),parking.checked&&visual);
    va('upload-summary').textContent = visual ? window.visualAirfields.title(visual) : 'Choose stands and aircraft.';
    el('density').disabled = el('estimate').disabled = !!visual;
    const unavailable = !visual && parking.checked && !field?.surveyed && !el('estimate').checked;
    preview.disabled = unavailable || !(parking.checked || scenery.checked);
    if (unavailable) say('Open Visual Airfields to set headings manually, or allow estimates.');
    else if (preview.disabled) say('Select a layer to preview additions.');
    preview.hidden = false;
  }

  function populate(data) {
    drafts.clear();visual=null;
    meta = data;
    el('title').textContent = [data.terrain, data.year].filter(Boolean).join(' · ');
    el('field').replaceChildren(...data.fields.map(f => new Option(f.name, f.id, false, f.id === data.field)));
    el('country').replaceChildren(...Object.entries(data.countries).map(([id, name]) =>
      new Option((id.startsWith('blue-') ? 'Blue' : 'Red') + ' · ' + name, id, false, id === data.country)));
    el('era').value = data.era;
    el('estimate').checked = false;
    el('density').value = 'normal';
    parking.disabled = !data.fields.length || !el('country').options.length;
    parking.checked = !parking.disabled && !!data.fields.find(f => f.id === Number(el('field').value))?.surveyed;
    scenery.checked = false;
    scenery.disabled = !data.edition;
    el('template').textContent = !data.edition ? 'No verified template available for this terrain.' :
      data.edition + ' · ' + data.drawings.toLocaleString() + ' map drawings' +
      (data.statics ? ' and up to ' + data.statics + ' ground objects.' : ' only. No physical objects in this template.') +
      ' Excludes scripts and flights.';
    options.hidden = false;
    update();
  }

  async function send(inspect) {
    resetCopy();
    el('retry').hidden = true;
    const mission = file.files[0];
    if (inspect) {
      options.hidden = preview.hidden = true;
      if (!mission) return;
      if (!/\.miz$/i.test(mission.name) || mission.size > 32*1024*1024)
        return say('Choose a .miz file up to 32 MiB.');
    }
    const headers = {'Content-Type':'application/octet-stream'};
    let body=mission;
    if (!inspect && visual && parking.checked) {
      const prefix=new TextEncoder().encode(JSON.stringify({...settings(), visual}));
      headers['X-Plan-Bytes']=String(prefix.length);
      body=new Blob([prefix,mission]);
    } else if (!inspect) headers['X-Mission-Layers']=JSON.stringify(settings());
    const request = pending = new AbortController();
    options.disabled = file.disabled = preview.disabled = true;
    say(inspect ? 'Checking mission and terrain…' : 'Checking clearances and preparing a copy…');
    try {
      const response = await fetch('/api/mission-layers', {method:'POST', body, headers, signal:request.signal});
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw Error(error.detail || 'Upload failed. Please try again.');
      }
      if (inspect) return populate(await response.json());
      const result = response.headers.get('X-Mission-Report');
      if (!result) return say('Nothing new to add. The selected layers may already be present, or no eligible stands are free.');
      const r = JSON.parse(result);
      const blob = await response.blob();
      if (pending !== request) return;
      const lines = [];
      if (parking.checked) lines.push(r.parked + ' parked aircraft (' + r.estimated + ' estimated headings).');
      if (scenery.checked) lines.push(r.drawings + ' drawings and ' + r.statics + ' ground objects. ' +
          r.skipped + ' skipped due to duplicates, clearance or country availability.');
      say(lines.join(' ') + ' Review the copy in the Mission Editor before flying.');
      save.href = link = URL.createObjectURL(blob);
      save.download = mission.name.replace(/\.miz$/i, '-enhanced.miz');
      save.hidden = false;
      preview.hidden = true;
      save.focus();
    } catch (e) {
      if (pending === request) {
        say(e.message);
        el('retry').hidden = !inspect;
      }
    } finally {
      if (pending === request) {
        pending = null;
        options.disabled = file.disabled = false;
        if (!inspect) preview.disabled = false;
      }
    }
  }

  document.querySelectorAll('.open-layers').forEach(b => b.onclick = () => dialog.showModal());
  el('close').onclick = () => dialog.close();
  dialog.onclose = () => {
    pending?.abort();
    pending = meta = visual = null;drafts.clear();
    resetCopy();
    file.value = '';
    options.hidden = preview.hidden = el('retry').hidden = true;
    file.disabled = options.disabled = false;
  };
  file.onchange = el('retry').onclick = () => send(true);
  options.onchange = event => {
    if (['layer-field','layer-country','layer-era'].includes(event.target.id)){
      visual=drafts.get(layoutKey())||null;
      el('estimate').checked=!!visual?.estimate;
    }
    update();
  };
  preview.onclick = () => send(false);
})();
