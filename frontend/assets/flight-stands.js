/* Native ramp assignments. All state stays in the dialog until Use stands.
   Stand IDs are crossroad indices scoped to one airfield, never display names. */
window.flightStands = (() => {
  'use strict';
  const $ = id => document.getElementById('fs-'+id);
  const value = id => document.getElementById(id).value;
  const slotLabel = stand => stand.name && stand.name !== 'None' && stand.name !== String(stand.id)
    ? stand.name+' · ID '+stand.id : 'ID '+stand.id;
  const ramp = start => start==='cold' || start==='warm';
  const fieldOf = (flight,home) => flight.home_airbase==='home' ? home : flight.home_airbase;
  function claims(flights,index,home) {
    const field=fieldOf(flights[index],home), result=new Map();
    flights.forEach((flight,i)=>{
      if(i===index || !ramp(flight.start) || fieldOf(flight,home)!==field || !Array.isArray(flight.parking))return;
      flight.parking.forEach((id,j)=>{
        if(Number.isInteger(id))result.set(id,flight.callsign+' · '+(j+1)+(j<flight.clients?' pilot':' AI'));
      });
    });
    return result;
  }
  const host=document.getElementById('flight-stands');
  const dlg=document.createElement('dialog');
  dlg.id='fs-picker';
  dlg.setAttribute('aria-labelledby','fs-title');
  dlg.innerHTML=`
    <header><div><small>FLIGHT STARTS</small><h2 id="fs-title">Choose start stands</h2></div>
      <button type="button" id="fs-close">Cancel</button></header>
    <div id="fs-body">
      <p id="fs-description"></p>
      <section id="fs-pick" hidden>
        <div id="fs-inputs">
          <label>Aircraft<select id="fs-seat"></select></label>
          <label>Stand<select id="fs-stand"></select></label>
        </div>
        <div id="fs-meta">
          <span id="fs-count"></span>
          <button id="fs-fit" type="button">Fit field</button>
          <button id="fs-near" type="button">Zoom to stand</button>
        </div>
        <svg id="fs-map" role="img" aria-label="Compatible parking. Use the stand list to assign by keyboard."></svg>
        <div id="fs-key"><span>○ Available</span><strong>◆ This flight</strong><span>× Other flight</span><span>↑ Grid N</span></div>
        <p id="fs-occupied"></p>
      </section>
      <p id="fs-status" role="status"></p>
    </div>
    <footer><button id="fs-auto" type="button">Automatic</button>
      <button id="fs-use" type="button" disabled>Use stands</button></footer>`;
  document.body.append(dlg);
  let view,loading;
  function draw(){
    if(!view || !dlg.open)return;
    const map=$('map'), w=map.clientWidth, h=map.clientHeight;
    if(!w || !h)return;
    const {stands,refs,values,occupied,seat,focus,dimensions}=view;
    const extent=focus || [...stands,...refs.flatMap(r=>r.ends)];
    if(!extent.length){map.replaceChildren();return;}
    const xs=extent.map(s=>s.x),ys=extent.map(s=>s.y);
    const l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys);
    const minimum=focus?.length===1?Math.max(75,Math.hypot(focus[0].length,focus[0].width)||0):50;
    const scale=Math.min((w-70)/Math.max(minimum,r-l),(h-66)/Math.max(minimum,b-t));
    const x=s=>w/2+(s.x-(r+l)/2)*scale, y=s=>h/2+(s.y-(b+t)/2)*scale;
    const svg=(name,attrs,parent=map)=>{
      const el=document.createElementNS('http://www.w3.org/2000/svg',name);
      Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v));
      parent.append(el);return el;
    };
    map.replaceChildren();
    for(const ref of refs){
      const [a,b]=ref.ends;
      const line={x1:x(a),x2:x(b),y1:y(a),y2:y(b)};
      svg('line',{...line,stroke:'#52666e','stroke-width':Math.max(8,scale*(ref.width||16))});
      svg('line',{...line,stroke:'#fff','stroke-width':1.4,'stroke-dasharray':'8 6'});
    }
    const visible=stands.filter(s=>x(s)>0&&x(s)<w&&y(s)>0&&y(s)<h);
    for(const s of visible){
      if(!s.surveyed || s.width*scale<13 || !s.length)continue;
      const width=s.width*scale,height=s.length*scale;
      svg('rect',{transform:'translate('+x(s)+' '+y(s)+') rotate('+s.heading+')',width,height,
        x:-width/2,y:-height/2,fill:'var(--panel)',stroke:'var(--dim)','stroke-opacity':.6,'fill-opacity':.5});
    }
    // Count only usable stands in the zoom buttons. Keep claimed positions
    // visible even if they are surrounded by free parking.
    const groups=[],pinned=[];
    for(const s of visible){
      if(occupied.has(s.id)||values.includes(s.id)){pinned.push(s);continue;}
      const group=groups.find(g=>Math.hypot(x(g[0])-x(s),y(g[0])-y(s))<32);
      if(group)group.push(s);
      else groups.push([s]);
    }
    // Nudge cluster badges away from occupied stands. Individual stand
    // markers stay at native coordinates, even in a dense parking row.
    const anchors=[...pinned];
    for(const group of [...groups,...pinned.map(s=>[s])]){
      const cluster=group.length>1;
      const clear=s=>anchors.every(a=>Math.hypot(x(a)-x(s),y(a)-y(s))>=31);
      const s=(cluster&&group.find(clear))||group[0],block=occupied.get(s.id),own=values.indexOf(s.id);
      anchors.push(s);
      const g=svg('g',{transform:'translate('+x(s)+' '+y(s)+')'});
      const label=cluster?group.length+' available stands · zoom in':'Stand '+slotLabel(s)+(block?' · '+block:'');
      svg('title',{},g).textContent=label;
      if(!cluster)g.dataset.stand=s.id;
      const color=block?'var(--dim)':own>=0?'var(--accent-small)':'var(--text)';
      svg('circle',{r:16,fill:'transparent'},g);
      if(own>=0 && dimensions && s.surveyed && dimensions.length*scale>=28 && window.visualAirfields?.silhouette){
        g.setAttribute('color','var(--accent-small)');
        window.visualAirfields.silhouette(svg,g,view.flight.aircraft.replaceAll('_','-'),dimensions,s.heading,scale);
        const radius=Math.max(dimensions.length,dimensions.span)*scale*.55;
        if(own===seat)svg('circle',{r:radius+3,fill:'none',stroke:color,'stroke-width':2},g);
        const title=slotLabel(s),offset=y(s)>h/2?-radius-19:radius+19;
        const width=title.length*7.5+12;
        svg('rect',{width,height:21,rx:4,x:-width/2,y:offset-10,fill:color},g);
        svg('text',{y:offset+4,'text-anchor':'middle',fill:'var(--panel)'},g).textContent=title;
      }else if(own>=0){
        svg('path',{d:'M0 -14L14 0L0 14L-14 0Z',fill:color,stroke:'var(--panel)','stroke-width':2},g);
      }else svg('circle',{r:cluster?13:7,fill:'var(--panel)',stroke:color,'stroke-width':1.6,
        'stroke-dasharray':cluster?'4 2':'none'},g);
      const silhouette=g.querySelector('.va-silhouette');
      if(!silhouette&&(cluster||block||own>=0))svg('text',{y:4,'text-anchor':'middle',fill:own>=0?'var(--panel)':color},g)
        .textContent=cluster?group.length:block?'×':own+1;
      if(!silhouette&&own===seat)svg('circle',{r:16,fill:'none',stroke:color,'stroke-width':2},g);
      g.onclick=()=>{
        if(cluster){view.focus=group;draw();return;}
        if(block){$('status').textContent=label;return;}
        if(own>=0){view.seat=own;view.focus=[s];render();return;}
        assign(s.id);
      };
    }
    $('fit').disabled=!focus;
  }
  new ResizeObserver(draw).observe($('map'));
  function render(){
    const {values,occupied,seat,stands,flight}=view;
    const available=stands.filter(s=>!occupied.has(s.id));
    const find=id=>available.find(s=>s.id===id);
    $('seat').replaceChildren(...values.map((id,i)=>new Option(
      (i+1)+' · '+(i<flight.clients?'Pilot':'AI')+' · '+(find(id)?slotLabel(find(id)):'Choose stand'),i)));
    $('seat').value=seat;
    const choices=available.filter(s=>s.id===values[seat]||!values.includes(s.id));
    $('stand').replaceChildren(new Option('Select on map or list',''),...choices.map(s=>new Option(slotLabel(s),s.id)));
    $('stand').value=find(values[seat])?values[seat]:'';
    $('near').disabled=!find(values[seat]);
    const count=values.filter(find).length;
    $('count').textContent=count+' of '+values.length+' assigned';
    $('use').disabled=count!==values.length||new Set(values).size!==values.length;
    $('occupied').textContent=Array.from(occupied,([id,owner])=>{
      const s=stands.find(s=>s.id===id);
      return owner+' on '+(s?slotLabel(s):'ID '+id);
    }).join('  /  ');
    const active=find(values[seat]);
    $('status').textContent=available.length<values.length?
      'Only '+available.length+' stands available. Change airfield or review other flight assignments.' :
      active?'Stand '+slotLabel(active)+(active.surveyed?' · '+active.heading.toFixed(1)+'° surveyed':' · Heading unsurveyed') :
      'Choose a stand for aircraft '+(seat+1)+'. Numbered circles zoom in.';
    draw();
  }
  function assign(id){
    view.values[view.seat]=id;
    const next=view.values.indexOf(null);
    if(id!==null && next>=0)view.seat=next;
    if(id!==null && next<0)view.focus=view.stands.filter(s=>s.id===id);
    render();
  }
  function show(data,flight,occupied,save,field){
    const selected=Array.isArray(flight.parking)?flight.parking:[];
    const values=Array.from({length:flight.slots},(_,i)=>selected[i]??null);
    view={stands:data.stands,refs:data.references||[],dimensions:data.dimensions,occupied,flight,values,save,seat:0};
    $('title').textContent=field+' · '+flight.callsign;
    $('description').textContent=flight.slots+' × '+acDisplay(flight.aircraft,flight.aircraft)+
      ' · '+(flight.start==='cold'?'Cold':'Hot')+' ramp. Existing crew assignments stay in place.';
    $('pick').hidden=false;
    $('auto').disabled=false;
    if(!dlg.open)dlg.showModal();
    render();
    $('seat').focus();
  }
  $('seat').onchange=()=>{view.seat=+$('seat').value;view.focus=null;render();};
  $('stand').onchange=()=>{view.focus=null;assign($('stand').value===''?null:+$('stand').value);};
  $('fit').onclick=()=>{view.focus=null;draw();};
  $('near').onclick=()=>{view.focus=view.stands.filter(s=>s.id===view.values[view.seat]);draw();};
  $('close').onclick=()=>dlg.close();
  $('auto').onclick=()=>{view.save([]);dlg.close();};
  $('use').onclick=()=>{view.save(view.values);dlg.close();};
  dlg.onclose=()=>{loading?.abort();view=null;};

  const labels=new Map();
  let current,context,notice='',previousSquadron,previousField;
  const getParking=settings=>settings?.squadron?.lead_parking||settings?.start_parking;
  function setParking(settings,values){
    if(settings.squadron)settings.squadron.lead_parking=values;
    if(!settings.squadron&&values.length)settings.start_parking=values;
    else delete settings.start_parking;
  }
  function sync(state){
    if(!host)return;
    const settings=state.engineSettings;
    const home=value('home'), slots=+value('slots'), type=value('aircraft');
    const key=JSON.stringify([state.map,home,type,slots]);
    const tpl=OPT.templates?.[state.template];
    const enabled=home && home!=='CARRIER' && ramp(value('start')) && !settings?.formation &&
      !settings?.cq_ride && !tpl?.fixed_stores &&
      !['backseat_izlid','backseat_intercept','rio_fleet_defense'].includes(state.template) &&
      !(value('pattern_mode')!=='landing' && document.getElementById('bb_pattern').checked && document.getElementById('pattern_lineup').checked);
    let park=getParking(settings);
    if(park!==current)notice='';
    const field=JSON.stringify([state.map,home]);
    const sq=settings?.squadron;
    // When the user moves the Builder's home field, a linked departure
    // follows it. Never reinterpret its old stand IDs on the new terrain.
    const linked=sq && sq===previousSquadron && field!==previousField && Array.isArray(sq.flights)
      ?sq.flights.filter(f=>f?.home_airbase==='home'&&f.parking?.length):[];
    for(const flight of linked)flight.parking=[];
    previousSquadron=sq;
    previousField=field;
    if(Array.isArray(park)&&park.length && (!enabled || park.length!==slots || (current===park&&context!==key))){
      setParking(settings,[]);
      park=getParking(settings);
      notice='Flight changed. Parking returned to automatic.';
    }
    if(linked.length)notice+=' Automatic parking for '+linked.map(f=>f.callsign).join(', ')+'.';
    current=park;
    context=key;
    host.hidden=!enabled&&!notice;
    $('open').hidden=!enabled;
    const names=labels.get(field);
    $('summary').textContent=notice || (Array.isArray(park)&&park.length
      ? home+' · '+park.map(id=>names?.get(id)||'ID '+id).join(', ')
      : 'Automatic parking for your flight. Parked scenery is in Airfields.');
  }
  async function open(){
    const base=recipe(), sq=base.squadron;
    delete base.start_parking;
    delete base.squadron;
    const task=loading=new AbortController();
    $('title').textContent=base.home_airbase;
    $('pick').hidden=$('auto').disabled=$('use').disabled=true;
    $('description').textContent='Checking flight parking…';
    $('status').textContent='';
    dlg.showModal();
    try{
      const res=await fetch('/api/squadron-catalog',{method:'POST',signal:task.signal,
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({recipe:base,aircraft:base.aircraft,field:base.home_airbase})});
      const data=await res.json();
      if(!res.ok)throw Error(data.detail||'Could not check parking.');
      if(!dlg.open||task.signal.aborted)return;
      labels.set(JSON.stringify([base.map,base.home_airbase]),new Map(data.stands.map(s=>[s.id,slotLabel(s)])));
      const lead={...base,callsign:data.lead_callsign||base.callsign||'Lead',parking:current,
        clients:base.slots-(base.veteran_wingmen||0)};
      const roster=[lead,...(window.squadronEditor.usable(sq)?sq.flights:[])];
      show(data,lead,claims(roster,0,base.home_airbase),values=>{
        S.engineSettings||={};
        setParking(S.engineSettings,values);
        notice='';
        sum();
      },base.home_airbase);
    }catch(e){
      if(task.signal.aborted)return;
      $('description').textContent='Could not check parking.';
      $('status').textContent=e.message;
    }
  }
  if(host){
    host.innerHTML='<button type="button" id="fs-open" aria-haspopup="dialog">Choose start stands</button><span id="fs-summary" role="status"></span>';
    $('open').onclick=open;
    document.getElementById('start').addEventListener('change',()=>sum());
  }
  return {sync,show,claims,slotLabel};
})();
