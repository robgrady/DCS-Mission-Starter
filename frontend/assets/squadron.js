/* Squadron Operations. Keep the working roster separate from the Builder until
   a successful rehearsal, including edits to the lead's optional settings. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const tools = $('squadron-tools');
  if (!tools) return;
  const clone = obj => JSON.parse(JSON.stringify(obj));
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const roles = {escort:'Escort', cover:'Cover', strike:'Strike', sead:'SEAD',
    training:'Training', tanker:'Tanker', awacs:'AWACS'};
  const support = f => ['tanker','awacs'].includes(f.role);
  const seconds = t => [Math.floor(t / 3600) % 24, Math.floor(t / 60) % 60, t % 60]
    .map(n => String(n).padStart(2,'0')).join(':') + (t >= 86400 ? ' +1' : '');
  const clock = t => t == null ? '—' : seconds(Math.round(t));
  const crew = (n,c) => [c && c + ' client' + (c === 1 ? '' : 's'), n > c && (n-c) + ' AI']
    .filter(Boolean).join(' · ');
  // Share links arrive before server validation. Bound the rendered controls
  // and keep a malformed saved roster from blocking the rest of the Builder.
  function usable(sq) {
    return Array.isArray(sq?.flights) && sq.flights.length >= 1 && sq.flights.length <= 5 &&
      sq.flights.every(f => f && typeof f.aircraft==='string' && Object.hasOwn(roles,f.role) &&
        Number.isInteger(f.slots) && f.slots >= 1 && f.slots <= 4 &&
        Number.isInteger(f.clients) && f.clients >= 0 && f.clients <= f.slots &&
        (f.route!=='custom' || (Array.isArray(f.waypoints) && f.waypoints.length<=32)));
  }
  const count = (sq,r) => (sq.flights.length + 1) + ' flights · ' +
    crew(sq.flights.reduce((n,f)=>n+f.slots,r.slots),
         sq.flights.reduce((n,f)=>n+f.clients,r.slots-(r.veteran_wingmen || 0))) +
    (sq.tot ? ' · TOT ' + sq.tot : ' · ' + sq.session_minutes + ' min');
  tools.innerHTML = `
    <button type="button" id="sq-open" aria-haspopup="dialog">Squadron Operations</button>
    <span id="sq-summary" role="status"></span>
    <button type="button" id="sq-workspace" hidden>Map &amp; timeline</button>
    <button type="button" id="sq-clear" hidden>Keep lead only</button>`;
  function sync(state) {
    window.flightStands.sync(state);
    const sq = state.engineSettings?.squadron;
    $('sq-clear').hidden = $('sq-workspace').hidden = !sq;
    $('sq-open').textContent = sq ? 'Edit squadron' : 'Squadron Operations';
    if (sq && !usable(sq)) {
      $('sq-summary').textContent='Incomplete squadron. Keep lead only to start a new roster.';
      $('sq-workspace').hidden=true;
      return;
    }
    $('sq-summary').textContent = sq ?
      count(sq,{slots:+$('slots').value,veteran_wingmen:+$('veteran_wingmen').value}) +
        (state.engineSettings.start_time ? ' · Start ' + state.engineSettings.start_time : '') :
      'Add independent flights and set a shared time on target.';
  }

  const dlg = document.createElement('dialog');
  dlg.id = 'sq-editor';
  dlg.setAttribute('aria-labelledby','sq-title');
  dlg.innerHTML = `
    <header><h2 id="sq-title">Squadron Operations</h2><span id="sq-context"></span></header>
    <div id="sq-scroll">
      <p id="sq-message" role="status"></p>
      <button id="sq-retry" type="button" hidden>Retry catalog</button>
      <form id="sq-form" hidden>
        <section id="sq-session"></section>
        <div class="sq-layout">
          <div id="sq-roster" role="group" aria-label="Select a flight"></div>
          <div id="sq-flight"></div>
        </div>
      </form>
      <div id="sq-result" hidden tabindex="-1"></div>
    </div>
    <footer>
      <span id="sq-total"></span>
      <button type="button" id="sq-cancel">Cancel</button>
      <button type="button" id="sq-preview">Check timing</button>
      <button type="button" id="sq-apply">Apply flights</button>
    </footer>`;
  document.body.append(dlg);
  const form = $('sq-form'), result = $('sq-result'), message = $('sq-message');
  let base, draft, catalog, active, generation = 0, revision, checked, options;
  const savedRoutes = new WeakMap();
  const current = () => draft.flights[active-1];
  const lead = () => ({
    callsign:catalog.lead_callsign, aircraft:base.aircraft, role:'lead', slots:base.slots,
    clients:base.slots-(base.veteran_wingmen || 0), home_airbase:base.home_airbase==='CARRIER'?'CARRIER':catalog.home, start:base.start,
    livery:draft.lead_livery, parking:draft.lead_parking, delay:draft.lead_delay,
    endurance:draft.lead_endurance, target:draft.lead_target
  });
  const aircraft = role => catalog.support[role] || catalog.aircraft;
  const flightName = f => acDisplay(f.aircraft, aircraft(f.role).find(a=>a.key===f.aircraft)?.label || f.aircraft);
  const fieldChoices = () => catalog.airfields.map(a => [a.name,a.name]);
  const roleChoices = () => Object.entries(roles).filter(([key]) => !!aircraft(key).length);
  const unusedCall = cs => !draft.flights.some(f => f.callsign === cs)
    && !catalog.lead_callsign.toLowerCase().startsWith(cs.toLowerCase());
  const callsign = () => catalog.callsigns.find(unusedCall);
  function add(copy = false) {
    if (draft.flights.length >= 5 || !callsign()) return;
    let frequency = 252;
    while (draft.flights.some(f=>f.frequency===frequency) || frequency===base.comms?.flight_common) frequency++;
    const same = catalog.aircraft.find(a => a.key === base.aircraft);
    const flight = copy ? clone(current()) : {
      role:'escort', slots:2, clients:2, aircraft:(same || catalog.aircraft[0]).key,
      home_airbase:catalog.airfields.find(a => a.name===catalog.home)?.name || catalog.airfields[0]?.name, start:base.start==='air'?'air':'warm',
      livery:null, loadout:'standard', route:'lead',
      waypoints:null, route_recovery:'home', offset:0, target:null, endurance:null,
      start_altitude:5000, start_speed:180
    };
    // A copy must not claim another flight's parking spots or air spawn.
    Object.assign(flight, {callsign:callsign(), frequency, parking:[], start_position:null,
      delay: Math.min(43200, (copy ? flight.delay : draft.flights.length*120) + 120)});
    active = draft.flights.push(flight);
  }
  // The catalog and timing preview use the same generator slot. Serialize
  // requests from this editor so rapid edits cannot reject one another.
  let generatorIdle = Promise.resolve();
  function queueBuild(build) {
    const task = generatorIdle.then(build);
    generatorIdle = task.catch(()=>{});
    return task;
  }
  async function request(body) {
    const res = await fetch('/api/squadron-catalog', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify({recipe:base,...body})});
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.error || 'Could not load the squadron catalog.');
    return data;
  }
  function busy(on) {
    for (const id of ['sq-apply','sq-preview']) $(id).disabled = on;
  }
  function status(text, error=false) {
    message.textContent = text;
    message.classList.toggle('sq-error',error);
    if (text) $('sq-scroll').scrollTop = 0;
  }
  async function open() {
    const token = ++generation;
    base = clone(recipe());
    draft = base.squadron || {session_minutes:120, tot:null, lead_delay:0, lead_target:null,
      lead_parking:base.start_parking||[], lead_livery:null, lead_endurance:null, flights:[]};
    delete base.squadron;
    delete base.start_parking;
    active = 1; revision = 0; checked = null; options = new Map();
    $('sq-context').textContent = base.map + ' · ' + base.era;
    $('sq-total').textContent = '';
    $('sq-retry').hidden = form.hidden = result.hidden = true;
    form.inert = false;
    dlg.showModal();
    busy(true);
    if (draft.flights?.length!==0 && !usable(draft)) {
      status('Incomplete squadron. Cancel and select Keep lead only to start a new roster.',true);
      return;
    }
    status('Loading flights and airfields…');
    try {
      const data = await queueBuild(()=>token===generation ? request({}) : null);
      if (token !== generation) return;
      if (!data.aircraft.length) throw new Error('No available aircraft in this era. Change the era in the Builder.');
      catalog = data;
      if (!draft.flights.length) add();
      status('');
      session(); render(); form.hidden = false; busy(false);
    } catch (e) {
      if (token !== generation) return;
      status(e.message,true); $('sq-retry').hidden = false;
    }
  }
  function changed() {
    revision++; checked = null;
    status(''); result.hidden = true;
  }
  // Markup helpers. Keys, extra attributes and actions are code constants.
  const button = (id,title,attrs='') => `<button type="button" id="sq-${id}" ${attrs}>${esc(title)}</button>`;
  const field = (id,title,control) => `<div><label for="sq-${id}">${esc(title)}</label>${control}</div>`;
  const input = (id,title,value,attrs='required',type='number') =>
    field(id,title,`<input id="sq-${id}" type="${type}" value="${esc(value)}" ${attrs}>`);
  function select(id,title,value,items,attrs='') {
    const choices = Array.isArray(items) ? items : Object.entries(items);
    if (value!=null && !choices.some(([key])=>String(key)===String(value))) {
      choices.push([value,String(value)+' · unavailable']);
    }
    const opts = choices.map(([key,text]) => `<option value="${esc(key)}" ${String(key)===String(value??'')?'selected':''}>${esc(text)}</option>`).join('');
    return field(id,title,`<select id="sq-${id}" ${attrs}>${opts}</select>`);
  }
  function session() {
    $('sq-session').innerHTML = `
      ${input('start_time','Start · local',base.start_time,'step="1"','time')}
      ${input('tot','Shared TOT · local',draft.tot,'step="1"','time')}
      ${input('session_minutes','Session (min)',draft.session_minutes,'min="15" max="720" required')}
      <div class="sq-reset">
        ${button('auto-start','Auto start',base.start_time?'':'disabled')}
        ${button('no-tot','No TOT',draft.tot?'':'disabled')}
      </div>
      ${catalog.parking_hint ? '<p class="sq-conflict">'+esc(catalog.parking_hint)+'</p>' : ''}
      <p>Auto start uses the Builder’s time of day. Set a shared time on target to work back from each flight’s target waypoint. Without TOT, use start delays. Local and support flights always use delay.</p>
      ${base.timing_coach || base.timing_package || (base.timing_anchor && base.timing_anchor!=='takeoff') ?
        '<p class="sq-conflict">For a shared TOT or lead delay, choose the takeoff anchor and switch off the timing coach and AI timing package in the Builder first.</p>':''}`;
  }
  function roster() {
    const full = draft.flights.length >= 5 || !callsign();
    $('sq-total').textContent = count(draft,base);
    $('sq-roster').innerHTML = [lead(),...draft.flights].map((f,i) => `
      <button type="button" aria-pressed="${active===i}" data-flight="${i}">
        <span>${i ? roles[f.role] : 'Lead'} · ${esc(f.callsign)}</span>
        ${esc(flightName(f))}<small>${esc(crew(f.slots,f.clients))}</small>
      </button>`).join('')+button('add',full?'Roster full':'+ Add flight',full?'disabled':'');
  }
  // Match Builder's primary route editor. Convert only on actual input so
  // displaying a copied route cannot round its native metres or m/s.
  const FT = 0.3048, KT = 1852 / 3600;
  function flightLevel(prefix,altitude,speed) {
    const units = (value,scale,places) => value==null ? '' : +(value/scale).toFixed(places);
    return input(prefix+'altitude','Altitude · ft MSL',units(altitude,FT,1),
      'min="3.2" max="82021" required step="any"') +
      input(prefix+'speed','Speed · kt TAS',units(speed,KT,2),
      'min="1.94" max="1944" required step="any"');
  }
  function airStart(f) {
    const pos = f.start_position;
    const xy = pos && 'x' in pos;
    return `<div class="sq-grid">
      ${flightLevel('start_',f.start_altitude,f.start_speed)}
      ${select('position','Air start position',pos ? xy?'xy':'ll':'auto',
        {auto:'Automatic offset',ll:'Latitude / longitude',xy:'DCS X / Y'})}
      ${pos ? coordinates('start',pos) : ''}
    </div>`;
  }
  function coordinates(prefix,pos) {
    return ('x' in pos ? [['x','X · m'],['y','Y · m']] : [['lat','Latitude · °'],['lon','Longitude · °']])
      .map(([key,title]) => input(prefix+'-'+key,title,pos[key],'step="any" required')).join('');
  }
  function timing(f) {
    const local = support(f) || f.route === 'local';
    return `<h4>Timing</h4>
      <div class="sq-grid">
        ${input('delay',draft.tot && !local?'Min. delay · sec':'Start delay · sec',f.delay,'min="0" max="43200" required')}
        ${!local ? input('target','Target WP',f.target,'min="1" max="64" placeholder="Auto"') : ''}
        ${draft.tot && active && !local ? input('offset','TOT offset · sec',f.offset,'min="-3600" max="3600" required') : ''}
        ${input('endurance','Endurance · min',f.endurance,'min="1" max="1440" placeholder="Optional"')}
      </div>
      <p>Delay starts at mission start. ${local ? '' : 'WP 1 is the first point after departure. '}
      ${draft.tot && active && !local ? 'Negative offsets arrive early, positive offsets arrive late. ' : ''}
      Endurance is your planning limit.</p>`;
  }
  function route(f) {
    const wp = f.waypoints;
    return `<h4>Route</h4>
      <div class="sq-grid">
        ${select('route','Navigation',f.route,{lead:'Shared · Lead route',local:'Local circuit',custom:'Custom · Own waypoints'})}
        ${select('route_recovery','Recovery',f.route_recovery,[['home','Departure field'],['','No landing point'],...fieldChoices()])}
      </div>
      ${f.route === 'lead' ? '<p>Follows the lead’s navigation points. Choose Custom for an independent copy. Without targets or a lead route, the Builder adds a rendezvous waypoint and recovery.</p>' : ''}
      ${f.route === 'custom' ? `
        <p>Enter decimal degrees or DCS metres. Check terrain and speed limits. Purpose labels add no actions.</p>
        ${wp.map((w,i)=>point(w,i,wp.length)).join('')}
        <div class="sq-actions">
          ${button('new-point','+ Waypoint',wp.length>=32?'disabled':'')}
          ${base.waypoints?.length ? button('copy-points','Replace with lead points') : ''}
        </div>` : ''}`;
  }
  function point(w,i,length) {
    const id = 'wp-'+i+'-';
    return `<fieldset><legend>WP ${i+1}</legend>
      <div class="sq-grid">
        ${input(id+'name','Name',w.name,'maxlength="24" required','text')}
        ${select(id+'purpose','Purpose',w.purpose || 'transit',
          {transit:'Transit',rendezvous:'Rendezvous',ip:'IP',target:'Target',egress:'Egress'})}
        ${select(id+'position','Coordinates','x' in w.position ? 'xy':'ll',{ll:'Lat / lon',xy:'DCS X / Y'})}
        ${coordinates(id+'pos',w.position)}
        ${flightLevel(id,w.altitude,w.speed)}
      </div>
      <div class="sq-actions">
        ${i ? button(id+'up','Move up') : ''}
        ${i+1<length ? button(id+'down','Move down') : ''}
        ${length>1 ? button(id+'remove','Remove waypoint') : ''}
      </div></fieldset>`;
  }
  function setup(f) {
    if (!active) return `<p>${esc(f.home_airbase)} · ${esc(f.start)} · ${esc(crew(f.slots,f.clients))}.
      The Builder controls the lead’s aircraft, seats, departure and route. Human aircraft become client slots.</p>`;
    const ai = support(f);
    return `<div class="sq-grid sq-crew">
      ${select('role','Role',f.role,roleChoices())}
      ${select('aircraft','Aircraft',f.aircraft,aircraft(f.role).map(a => [a.key,acDisplay(a.key,a.label)]))}
      ${select('callsign','Callsign',f.callsign,catalog.callsigns.filter(c => c===f.callsign || unusedCall(c)).map(c=>[c,c]))}
    </div>
    <div class="sq-grid ${ai?'':'sq-assignment'}">
      ${input('frequency','Radio · MHz',f.frequency,'min="1" step="any" required')}
      ${!ai ? `
        ${select('slots','Aircraft count',f.slots,[1,2,3,4].map(n=>[n,n]))}
        ${select('clients','Human aircraft',f.clients,Array.from({length:f.slots+1},(_,i)=>[i,crew(f.slots,i)]))}
        ${select('loadout','Loadout',f.loadout,{light:'Light',standard:'Standard',heavy:'Heavy',clean:'Clean'})}` : ''}
    </div>
    <p>${ai ? 'One airborne AI support aircraft. Check for existing support in the Builder.' :
      'Each human aircraft gets one client slot. Remaining aircraft fly as AI. The package shares the tactical net. Each flight sets its own radio and loadout.'}</p>
    <h4>Departure</h4>
    <div class="sq-grid">
      ${select('home_airbase','Airfield',f.home_airbase,base.home_airbase==='CARRIER'?fieldChoices():[['home','Shared · Lead airfield'],...fieldChoices()])}
      ${!ai ? select('start','Start',f.start,{cold:'Cold ramp',warm:'Hot ramp',air:'Airborne'}) : ''}
    </div>
    ${f.start==='air'?airStart(f):''}`;
  }
  function render(focusId) {
    roster();
    const f = current() || lead();
    $('sq-flight').innerHTML = `
      <div class="sq-head"><h3>${esc(f.callsign)} · ${esc(flightName(f))}</h3>
        ${active ? button('duplicate','Duplicate',draft.flights.length>=5?'disabled':'') +
            (draft.flights.length>1 ? button('remove','Remove') : '') : ''}
      </div>
      ${setup(f)}
      <div id="sq-options"></div>
      ${timing(f)}
      ${active && !support(f)?route(f):''}`;
    if (!support(f)) loadFlightOptions(f);
    if (focusId) $(focusId)?.focus({preventScroll:true});
  }
  async function loadFlightOptions(f) {
    // Replacements detach the old host. A slow response can only paint its own
    // now-detached flight. Repeated edits reuse a single catalog request.
    const host = $('sq-options'), key=JSON.stringify([f.aircraft,f.home_airbase]);
    const cache = options;
    host.textContent = 'Loading liveries and parking…';
    try {
      const data = await queueBuild(async()=>{
        // Skip intermediate selections while the previous chart loads.
        if (!host.isConnected || cache!==options || !dlg.open) return null;
        if (!cache.has(key)) {
          const chart = await request({aircraft:f.aircraft,field:f.home_airbase==='home' ? catalog.home : f.home_airbase});
          cache.set(key,chart);
        }
        return cache.get(key);
      });
      if (!data || !host.isConnected || cache!==options || !dlg.open) return;
      const {stands,liveries,hint}=data;
      const parked = ['cold','warm'].includes(f.start) && f.home_airbase!=='CARRIER';
      const occupied=window.flightStands.claims([lead(),...draft.flights],active,catalog.home);
      const automatic = !f.parking?.length;
      let html = select('livery','Livery',f.livery,[['','Automatic'],...liveries.map(l => [l.id,l.label])]);
      if (parked && (stands.length || !automatic)) {
        html += select('custom-parking','Parking',automatic?'auto':'exact',
          {auto:'Automatic',exact:'Choose stands'});
        if (!automatic) for (let i=0; i<f.slots; i++) {
          const choices = stands.filter(s => !occupied.has(s.id) &&
            (f.parking[i]===s.id || !f.parking.includes(s.id)));
          html += select('stand-'+i,'Stand · '+(i+1),f.parking[i],[['','Pick a stand'],
            ...choices.map(s => [s.id,window.flightStands.slotLabel(s)])],'required');
        }
      }
      host.innerHTML = '<div class="sq-grid">'+html+'</div>';
      if (parked && (stands.length || !automatic)) {
        const open=document.createElement('button');
        open.type='button'; open.id='sq-stands'; open.textContent='Choose start stands';
        open.setAttribute('aria-haspopup','dialog');
        open.onclick=e=>{
          e.stopPropagation();
          const flight=current()||lead();
          window.flightStands.show(data,flight,occupied,values=>{
            if(active)flight.parking=values;
            else draft.lead_parking=values;
            changed();
            loadFlightOptions(current()||lead()).then(()=>$('sq-stands')?.focus({preventScroll:true}));
          },flight.home_airbase==='home'?catalog.home:flight.home_airbase);
        };
        host.append(open);
      }
      if(parked&&occupied.size){
        const note=document.createElement('p');
        note.textContent='Assigned elsewhere · '+[...occupied].map(([id,name])=>{
          const stand=stands.find(s=>s.id===id);
          return name+' on '+(stand?window.flightStands.slotLabel(stand):'ID '+id);
        }).join(' / ');
        host.append(note);
      }
      if (parked && hint && active) {
        const note=document.createElement('p');note.className='sq-conflict';
        note.textContent='No compatible parking at this field. '+hint;
        host.append(note);
      }
    } catch {
      cache.delete(key);
      host.innerHTML = '<p>Parking and liveries unavailable. Current choices will be retained.</p>'+button('reload','Retry');
    }
  }
  function newPoint(wp) {
    let n=wp.length+1;
    while (wp.some(w=>w.id==='wp'+n || w.name==='WP '+n)) n++;
    return {name:'WP '+n,id:'wp'+n,position:{lat:null,lon:null},purpose:'transit',altitude:5000,speed:180};
  }
  const position = type => type==='xy'?{x:null,y:null}:type==='ll'?{lat:null,lon:null}:null;
  function edit(el) {
    const id=el.id.slice(3), f=current();
    let value=el.value==='' ? null : el.type==='number' ? Number(el.value) : el.value;
    if (value!=null && id.endsWith('altitude')) value*=FT;
    if (value!=null && id.endsWith('speed')) value*=KT;
    changed();
    if (id==='start_time') {
      if (value) base.start_time=value;
      else delete base.start_time;
      $('sq-auto-start').disabled=!value;
      return;
    }
    if (id==='session_minutes' || id==='tot') {
      draft[id]=value;
      if (id==='tot') {
        $('sq-no-tot').disabled=!value;
        render();
      } else roster();
      return;
    }
    if (id==='custom-parking' || id.startsWith('stand-')) {
      const target=f || draft, prop=f?'parking':'lead_parking';
      if (id==='custom-parking') target[prop]=value==='exact'?Array((f||lead()).slots).fill(null):[];
      else target[prop][+id.split('-')[1]]=value===null ? null : Number(value);
      loadFlightOptions(f||lead()).then(()=>$(el.id)?.focus({preventScroll:true}));
      return;
    }
    if (!f) { draft['lead_'+id]=value; return; }
    if (id.startsWith('wp-')) {
      const [,idx,key,coord] = id.split('-'), wp=f.waypoints[idx];
      if (key==='position') { wp.position=position(value); render(el.id); }
      else if (key==='pos') wp.position[coord]=value;
      else wp[key]=value;
      return;
    }
    if (id.startsWith('start-')) { f.start_position[id.slice(6)]=value; return; }
    if (id==='position') f.start_position=position(value);
    else if (id==='slots') {
      f.clients=f.clients===f.slots ? +value : Math.min(f.clients,+value);
      f.slots=+value;
    } else if (id==='clients') f.clients=+value;
    else f[id]=value;

    if (id==='role') {
      if (support(f)) Object.assign(f,{slots:1,clients:0,start:'air',route:'local',
        waypoints:null,offset:0,target:null,parking:[],loadout:'standard',route_recovery:null,livery:null});
      if (!aircraft(value).some(a => a.key===f.aircraft)) {
        f.aircraft=aircraft(value)[0].key; f.livery=null; f.parking=[];
      }
    }
    if (id==='aircraft') f.livery=null;
    if (['slots','aircraft','start','home_airbase'].includes(id)) f.parking=[];
    if (id==='start' && value!=='air') {
      f.start_position=null; f.start_altitude=5000; f.start_speed=180;
    }
    if (id==='route') {
      if (f.waypoints) savedRoutes.set(f, f.waypoints);
      f.waypoints=value==='custom' ? savedRoutes.get(f) || clone(base.waypoints || [newPoint([])]) : null;
      if (value==='local') {f.offset=0; f.target=null;}
    }
    if (['callsign','role','aircraft','home_airbase','start','slots','position','route'].includes(id)) render(el.id);
    else if (id==='clients') roster();
  }
  form.addEventListener('input',e=>{ if (e.target.tagName==='INPUT') edit(e.target); });
  form.addEventListener('change',e=>{ if (e.target.tagName==='SELECT') edit(e.target); });
  form.addEventListener('submit',e=>{ e.preventDefault(); rehearse(false); });
  form.addEventListener('click',e=>{
    const btn=e.target.closest('button');
    if (!btn || btn.disabled) return;
    const id=btn.id.slice(3), f=current();
    if (id==='auto-start' || id==='no-tot') {
      const field=$(id==='auto-start'?'sq-start_time':'sq-tot');
      field.value=''; edit(field); field.focus();
      return;
    }
    if (btn.hasAttribute('data-flight')) {
      active=+btn.dataset.flight;
      render();
    } else if (id==='reload') { loadFlightOptions(f||lead()); return; }
    else {
      changed();
      if (id==='add' || id==='duplicate') add(id==='duplicate');
      else if (id==='remove') { draft.flights.splice(active-1,1); active=Math.min(active,draft.flights.length); }
      else {
        const wp=f.waypoints;
        let index;
        if (id==='new-point') { index=wp.length; wp.push(newPoint(wp)); }
        else if (id==='copy-points') { index=0; f.waypoints=clone(base.waypoints); }
        else {
          const [,i,action]=id.split('-');
          const [w]=wp.splice(+i,1);
          if (action==='remove') index=Math.min(+i,wp.length-1);
          else { index=+i+(action==='up'?-1:1); wp.splice(index,0,w); }
        }
        render(); $('sq-wp-'+index+'-name').focus();
        return;
      }
      render();
    }
    const destination = active ? $('sq-role') : $('sq-delay');
    destination.focus({preventScroll:true});
    if (window.innerWidth<=640 || $('sq-flight').getBoundingClientRect().top < $('sq-scroll').getBoundingClientRect().top) {
      $('sq-flight').scrollIntoView({block:'start'});
    }
  });

  // A slider changes only the same published recipe fields as the form.
  // Rehearse a copy first so an impossible drag can't spoil a checked plan.
  function adjustments(plan) {
    const rows=plan.flights.map((flight,index)=>{
      const spec=index ? draft.flights[index-1] : lead();
      const gate=plan.tot!=null && (index===0 || (!support(spec) && spec.route!=='local'));
      const at=gate ? flight.target : flight.start;
      if (!Number.isInteger(at)) return '';
      const mode=gate ? (index ? 'offset':'tot') : 'delay';
      const label=mode==='tot' ? 'Shared TOT' : gate ? 'Target' : 'Start';
      return `<div class="sq-adjust">
        <label for="sq-marker-${index}">${esc(flight.name || flight.callsign)} · ${label}</label>
        <output for="sq-marker-${index}">${clock(at)}</output>
        <input id="sq-marker-${index}" type="range" data-index="${index}" data-mode="${mode}"
          min="${plan.start}" max="${Math.max(plan.session_end,at)}" value="${at}" step="1"
          aria-valuetext="${clock(at)} local"></div>`;
    }).join('');
    return `<h4>Adjust the timeline</h4>
      <p>Drag a marker or use the arrow keys for one-second steps. ${plan.tot==null ?
        'Move each start independently.' : 'Moving the shared TOT shifts every linked flight. Move a target to change only that offset. Local and support flights use start times.'}
        Apply flights to save.</p>
      <div class="sq-axis"><span>${clock(plan.start)}</span><span>${clock(plan.session_end)}</span></div>
      ${rows}<p id="sq-adjust-status" role="status"></p>`;
  }
  function markerTime(el, at) {
    el.previousElementSibling.textContent=clock(at);
    el.setAttribute('aria-valuetext',clock(at)+' local');
  }
  result.addEventListener('input',e=>{
    if(e.target.matches('input[data-index]')) markerTime(e.target,+e.target.value);
  });
  result.addEventListener('change',async e=>{
    const el=e.target;
    if(!el.matches('input[data-index]') || !checked || form.inert) return;
    const token=generation, original=checked.schedule, proposed=clone(draft);
    const index=+el.dataset.index, at=+el.value;
    if(el.dataset.mode==='tot') proposed.tot=clock(at%86400);
    else if(el.dataset.mode==='offset') proposed.flights[index-1].offset=at-original.tot;
    else if(index) proposed.flights[index-1].delay=at-original.start;
    else proposed.lead_delay=at-original.start;
    const note=$('sq-adjust-status');
    note.textContent='Recalculating all flights…';
    note.classList.remove('sq-error');
    busy(true); form.inert=true;
    const sliders=result.querySelectorAll('input[data-index]');
    sliders.forEach(s=>s.disabled=true);
    try {
      const schedule=await queueBuild(()=>token===generation ? window.previewSquadron({...base,squadron:clone(proposed)}) : null);
      if(token!==generation) return;
      // Keep the existing per-flight objects (and their unsaved custom routes).
      draft.tot=proposed.tot;
      draft.lead_delay=proposed.lead_delay;
      if(index) Object.assign(draft.flights[index-1],proposed.flights[index-1]);
      checked={revision:++revision,schedule};
      session(); render(); showSchedule(schedule,false);
      $('sq-adjust-status').textContent='Recalculated all flights. Review the times before applying.';
    } catch(err) {
      if(token!==generation) return;
      el.value=el.defaultValue; markerTime(el,+el.value);
      note.classList.add('sq-error');
      note.textContent=err.message+' Previous times kept.';
    } finally {
      if(token===generation) {
        sliders.forEach(s=>s.disabled=false);
        busy(false); form.inert=false;
        $(el.id)?.focus({preventScroll:true});
      }
    }
  });
  function showSchedule(schedule, scroll=true) {
    result.innerHTML = `<h3>Flight plan · local time</h3>
      <p>Mission start ${clock(schedule.start)} · ${schedule.session_minutes} min.
      Client starts are crew cues. Pilots fly the plan.</p>
      <table><thead><tr><th>Flight</th><th>Start</th><th>Target / orbit</th><th>End</th></tr></thead>
        <tbody>${schedule.flights.map(f=>`<tr><th scope="row">${esc(f.callsign || f.name)}${f.on_station!=null?' · orbit':f.target_index?' · WP'+esc(f.target_index):''}</th>
          <td>${clock(f.start ?? (schedule.start+f.delay))}</td><td>${clock(f.target ?? f.on_station)}</td><td>${clock(f.end)}</td>
        </tr>`).join('')}</tbody></table>
      ${schedule.warnings.length ? '<h4>Review before flying</h4><ul>'+
        schedule.warnings.map(w=>'<li>'+esc(w)+'</li>').join('')+'</ul>' : '<p>No timing warnings.</p>'}
      ${adjustments(schedule)}`;
    result.hidden=false;
    if (!scroll) return;
    result.focus({preventScroll:true});
    result.scrollIntoView({block:'start'});
  }
  async function rehearse(apply) {
    if (!form.reportValidity()) return;
    const roster=[lead(),...draft.flights];
    for(const [i,flight] of roster.entries()){
      if(!flight.parking?.length)continue;
      const others=window.flightStands.claims(roster,i,catalog.home);
      for(const id of flight.parking){
        if(others.has(id))return status(flight.callsign+' shares stand ID '+id+' with '+others.get(id)+'. Choose another stand.',true);
        if(id==null)return status('Finish choosing stands for '+flight.callsign+' or use Automatic.',true);
      }
    }
    if (!draft.tot) draft.flights.forEach(g=>g.offset=0);
    const token=generation;
    busy(true); form.inert=true;
    try {
      if (checked?.revision!==revision) {
        status('Building a preview to check routes and timing…');
        const schedule=await queueBuild(()=>token===generation ? window.previewSquadron({...base,squadron:clone(draft)}) : null);
        if (token!==generation) return;
        checked={revision,schedule};
      }
      status('');
      if (apply) {
        S.engineSettings ||= {};
        S.engineSettings.squadron=clone(draft);
        delete S.engineSettings.start_parking;
        if (base.start_time) S.engineSettings.start_time=base.start_time;
        else delete S.engineSettings.start_time;
        sum();
        dlg.close();
      } else showSchedule(checked.schedule);
    } catch(e) {
      if (token===generation) status(e.message,true);
    } finally {
      if (token===generation) {busy(false); form.inert=false;}
    }
  }
  $('sq-clear').onclick=()=>{
    const exact=S.engineSettings.squadron?.lead_parking;
    if(Array.isArray(exact)&&exact.length)S.engineSettings.start_parking=exact;
    delete S.engineSettings.squadron;
    // Shared squadron recipes serialize the effective Client mode. Restore
    // ordinary automatic seating when the roster is removed.
    if (!S.engineSettings.separate_client_groups && S.engineSettings.player_slot==='client')
      delete S.engineSettings.player_slot;
    sum();
  };
  $('sq-open').onclick=$('sq-retry').onclick=open;
  $('sq-workspace').onclick=()=>window.openSquadronWorkspace();
  $('sq-cancel').onclick=()=>dlg.close();
  dlg.addEventListener('close',()=>{generation++;});
  $('sq-preview').onclick=()=>rehearse(false);
  $('sq-apply').onclick=()=>rehearse(true);
  window.squadronEditor={sync,open,usable};
})();
