// Inspect the actual mission table, never run imported scripts or insert imported HTML.
(() => {
  const dialog=document.getElementById('workspace'), el=id=>document.getElementById('ws-'+id);
  const chart=el('chart'), list=el('list'), category=el('category');
  const layers={flights:'Flights',airfields:'Airfields',ships:'Ships',threats:'Threats',
    objectives:'Objectives',drawings:'Drawings',history:'History'};
  const ink={airfields:'var(--dim)',ships:'var(--accent-small)',threats:'var(--strike)',
    objectives:'var(--training)',drawings:'var(--sead)',history:'var(--historic)'};
  const nm=1852;
  const human=s=>s.replaceAll('_',' ').replace(/^FA-18C hornet$/i,'F/A-18C Hornet');
  const timeLabel=(p,key)=>p[key]!=null?formatTime(p[key],key==='eta')
    : p['estimated_'+key]!=null?'~'+formatTime(p['estimated_'+key],key==='eta'):'—';
  const pinned=new Set();
  let redraw, pending,mission,objects,active,visible,checks,view,drag,measure,marks,waypoint;
  const title=o=>o.name||o.type||o.kind||layers[o.layerKey];
  const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  const points=o=>o.points?.length?o.points:[o];
  const formatTime=(n,elapsed=false)=>{
    if(!Number.isFinite(n))return '—';
    const s=Math.round(n), h=Math.floor(s/3600),two=i=>String(i).padStart(2,'0');
    return [elapsed?h:h%24,Math.floor(s/60)%60,s%60].map(two).join(':')+(!elapsed&&h>=24?' +1':'');
  };
  function make(parent,tag,text){
    const n=document.createElement(tag);
    if(text!=null)n.textContent=text;
    parent.append(n);return n;
  }
  const xy=p=>[chart.clientWidth/2+(p.y-view.y)*view.k,chart.clientHeight/2+(view.x-p.x)*view.k];
  const coords=(x,y)=>({x:view.x-(y-chart.clientHeight/2)/view.k,y:view.y+(x-chart.clientWidth/2)/view.k});
  const color=o=>ink[o.layerKey]||(o.side==='red'?'var(--strike)':o.side==='blue'?'var(--accent-small)':'var(--dim)');
  function fit(group){
    if(!group.length)group=mission.airfields;
    let left=Infinity,top=-Infinity,right=-Infinity,bottom=Infinity;
    for(const o of group)for(const p of points(o)){
      const r=group.length===1?Math.max(0,o.radius||0):0;
      left=Math.min(left,p.y-r);right=Math.max(right,p.y+r);
      bottom=Math.min(bottom,p.x-r);top=Math.max(top,p.x+r);
    }
    if(!isFinite(top))return;
    view={x:(top+bottom)/2,y:(right+left)/2,
      k:Math.max(.00004,Math.min((chart.clientWidth-110)/Math.max(22000,right-left),
        (chart.clientHeight-102)/Math.max(22000,top-bottom)))};
    draw();
  }
  const inView=o=>visible.has(o.layerKey)&&(o.layerKey!=='flights'||!pinned.size||pinned.has(o.idx));
  function compare(){
    el('isolate').disabled=el('reset').disabled=!pinned.size;
    el('isolate').textContent=pinned.size?'Fit selected ('+pinned.size+')':'Fit selected';
    if(pinned.size){
      if(active?.layerKey==='flights'){
        visible.add('flights');checks.flights.checked=true;
      }
      if(active?.layerKey==='flights'&&!pinned.has(active.idx)){
        active=objects[[...pinned][0]];waypoint=null;
        for(const btn of list.querySelectorAll('button'))btn.setAttribute('aria-current',String(+btn.dataset.index===active.idx));
      }
    }
    details();draw();
  }
  function overview(){
    const core=objects.filter(o=>['flights','ships','objectives','threats'].includes(o.layerKey)&&inView(o));
    fit(core.length?core:mission.airfields);
  }
  function zoom(factor,x=chart.clientWidth/2,y=chart.clientHeight/2){
    if(!view)return;
    const prev=coords(x,y);
    view.k=Math.max(.00004,Math.min(.09,view.k*factor));
    const next=coords(x,y);
    view.x+=prev.x-next.x;view.y+=prev.y-next.y;draw();
  }
  function legText(start,end){
    const course=(Math.round(Math.atan2(end.y-start.y,end.x-start.x)*180/Math.PI)+360)%360;
    return String(course).padStart(3,'0')+'°G · '+(distance(start,end)/nm).toFixed(1)+' NM';
  }
  // One scrubber for the board and chart. Clock seconds stay monotonic across
  // midnight. Move only the small overlay, never repaint terrain on every tick.
  let playback;
  function groupPlayback(plan){
    const {start,session_end,flights}=plan;
    const tracks=flights.map(f=>({f,o:objects.find(o=>o.layerKey==='flights'&&o.id===f.id)}))
      .filter(({f,o})=>o && f.points.length===o.points.length && f.points.length>1);
    if(!tracks.length)return;
    const first=Math.min(...tracks.map(({f})=>f.start));
    const last=Math.max(...tracks.map(({f})=>f.points.at(-1).clock));
    const limit=Math.max(session_end,last);
    const bar=document.createElement('section');
    bar.id='ws-playback';bar.setAttribute('aria-label','Group playback');
    el('plan').before(bar);
    const play=make(bar,'button','Play 60×');
    play.id='ws-play';play.type='button';
    const label=make(bar,'label','Local');
    const clock=make(label,'input');clock.id='ws-clock';clock.type='time';clock.step='1';
    const day=make(label,'span','+1');
    const scrub=make(bar,'input');scrub.type='range';scrub.id='ws-scrub';
    scrub.min=start;scrub.max=limit;scrub.step='1';
    scrub.setAttribute('aria-label','Group timeline, local time');
    const frame=make(bar,'button','Fit group');frame.type='button';
    frame.onclick=()=>{
      showPlan(false);toggleMobile(false);
      visible.add('flights');checks.flights.checked=true;
      pinned.clear();renderList();compare();fit(tracks.map(t=>t.o));
    };
    const note=make(bar,'small','Estimated positions between planned fixes. Tracks stop at the last timed point.');
    note.id='ws-playback-note';scrub.setAttribute('aria-describedby',note.id);
    let timer,time,blocked=[];
    const overlay=document.createElementNS(chart.namespaceURI,'g');
    overlay.setAttribute('class','ws-positions');
    // Waiting on the ramp is distinct from flying the first leg. Do not
    // extend tanker orbits past the known track, or infer a recovery.
    function paint(boxes){
      if(boxes)blocked=boxes;
      if(!view||!el('plan').hidden||!chart.clientWidth)return;
      overlay.replaceChildren();
      const labels=blocked.map(([x,y,w,h])=>[x,y+h-4,w]);
      for(const {f,o} of tracks){
        if(!inView(o)||time<f.start||time>f.points.at(-1).clock)continue;
        const i=f.points.findIndex((p,i)=>i>0&&p.clock>=time);
        if(i<1)continue;
        const at=i===1?f.takeoff:f.points[i-1].clock, until=f.points[i].clock;
        if(until<=at)continue;
        const fraction=Math.max(0,(time-at)/(until-at));
        const a=o.points[i-1],b=o.points[i];
        const [x,y]=xy({x:a.x+(b.x-a.x)*fraction,y:a.y+(b.y-a.y)*fraction});
        if(x<0||y<0||x>chart.clientWidth||y>chart.clientHeight)continue;
        const marker=document.createElementNS(chart.namespaceURI,'g');
        marker.dataset.flight=f.name;
        marker.setAttribute('transform','translate('+x+' '+y+')');
        const icon=document.createElementNS(chart.namespaceURI,'path');
        icon.setAttribute('d',time<f.takeoff?'M-6 -6H6V6H-6Z':'M0 -12L8 9L0 5L-8 9Z');
        if(time>=f.takeoff)icon.setAttribute('transform','rotate('+Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI+')');
        marker.append(icon);
        const text=document.createElementNS(chart.namespaceURI,'text');
        text.textContent=f.name;
        const w=Math.min(135,8*f.name.length+10);
        // Keep the callsign off permanent map badges, including its own gate.
        for(const left of [false,true]){
          const cx=left?x-12-w:x+12;
          if(cx<0||cx+w>chart.clientWidth)continue;
          const cy=[4,-17,25,-38,46,-59].map(d=>y+d).find(bottom=>
            bottom>13&&bottom<chart.clientHeight-3&&
            !labels.some(([u,v,width])=>cx<u+width&&cx+w>u&&Math.abs(bottom-v)<19));
          if(cy==null)continue;
          labels.push([cx,cy,w]);
          text.setAttribute('x',left?-12:12);text.setAttribute('y',cy-y);
          text.setAttribute('text-anchor',left?'end':'start');
          marker.append(text);break;
        }
        overlay.append(marker);
      }
      chart.append(overlay);
    }
    function pause(){
      clearInterval(timer);timer=null;play.textContent='Play 60×';
    }
    function seek(t){
      time=Math.max(start,Math.min(limit,Math.round(t)));
      const stamp=formatTime(time);
      clock.value=stamp.slice(0,8);day.hidden=time<86400;
      clock.setCustomValidity('');
      scrub.value=time;scrub.setAttribute('aria-valuetext',stamp+' local');
      el('plan').style.setProperty('--playhead',(time-start)/(limit-start)*100+'%');
      paint();
    }
    function jump(t){pause();seek(t);}
    scrub.oninput=()=>jump(scrub.valueAsNumber);
    clock.onfocus=pause;
    clock.onchange=()=>{
      let value=clock.valueAsNumber/1000;
      if(value<start&&limit>=86400)value+=86400;
      if(!Number.isFinite(value)||value<start||value>limit){
        clock.setCustomValidity('Enter a local time between '+formatTime(start)+' and '+formatTime(limit)+'.');
        clock.reportValidity();return;
      }
      jump(value);
    };
    clock.onblur=()=>{if(!clock.validity.valid)seek(time);};
    play.onclick=()=>{
      if(timer!=null){pause();return;}
      if(time>=last||time<first)seek(first);
      const from=time, epoch=performance.now();
      play.textContent='Pause';
      timer=setInterval(()=>{
        if(!dialog.open||document.hidden){pause();return;}
        seek(Math.min(last,from+(performance.now()-epoch)*.06));
        if(time>=last)pause();
      },50);
    };
    document.addEventListener('visibilitychange',pause);
    seek(plan.tot??first);
    return {limit,paint,jump,dispose(){
      pause();document.removeEventListener('visibilitychange',pause);
      bar.remove();overlay.remove();el('plan').style.removeProperty('--playhead');
    }};
  }
  function draw(){
    if(!mission||!dialog.open||!view||!chart.clientWidth)return;
    const w=chart.clientWidth,h=chart.clientHeight;
    chart.replaceChildren();
    window.drawLocalChart(chart,mission.map,xy);
    const step=[.5,1,2,5,10,20,50,100,200,500,1000].find(i=>i*nm*view.k>43)||1000;
    el('scale').textContent=step+' NM';el('scale').style.width=step*nm*view.k+'px';
    const frag=document.createDocumentFragment(),labels=[],boxes=[];
    const detail=view.k>.003, fine=view.k>.007;
    function svg(tag,attrs,text){
      const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
      for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);
      if(text!=null)n.textContent=text;
      frag.append(n);return n;
    }
    const inside=(x,y)=>x>=-8&&y>=-8&&x<w+8&&y<h+8;
    function badge(x,y,text,o,priority,fill=color(o)){
      if(text && inside(x,y))labels.push({x,y,text:text.length>26?text.slice(0,25)+'…':text,o,priority,fill});
    }
    function marker(o,x,y,d,stroke,fill){
      if(!inside(x,y))return;
      boxes.push([x-7,y-7,14,14]);
      const attrs={'data-index':o.idx};
      svg('circle',{...attrs,cx:x,cy:y,r:11,fill:'transparent'});
      svg('path',{...attrs,transform:'translate('+x+' '+y+')',d,stroke,fill,'stroke-width':1.8});
    }
    const order=['drawings','history','airfields','ships','threats','objectives','flights'];
    const ordered=objects.filter(inView).sort((a,b)=>
      (a===active?20:order.indexOf(a.layerKey))-(b===active?20:order.indexOf(b.layerKey)));
    for(const o of ordered){
      const [x,y]=xy(o),stroke=color(o),focus=o===active,layer=o.layerKey;
      const attrs={stroke,'stroke-width':focus?3:1.5,'data-index':o.idx,opacity:focus?1:.77};
      if(o.radius>0)svg('circle',{...attrs,cx:x,cy:y,r:o.radius*view.k,fill:stroke,'fill-opacity':.07,'stroke-dasharray':'6 4'});
      if(layer==='drawings'||layer==='history'){
        if(o.points?.length>1)svg(o.kind==='polygon'?'polygon':'polyline',{...attrs,points:o.points.map(p=>xy(p).join(',')).join(' '),
          fill:o.kind==='polygon'?stroke:'none','fill-opacity':.1,'stroke-dasharray':layer==='history'?'7 3':'none'});
        if(focus||(o.kind==='text'&&detail)||layer==='history')badge(...xy(points(o)[0]),title(o),o,focus?10:2);
      }else if(layer==='flights'){
        const track=points(o).map(xy);
        if(track.length>1){
          const path=track.map(p=>p.join(',')).join(' ');
          if(focus)svg('polyline',{points:path,fill:'none',stroke:'var(--panel)','stroke-width':5,opacity:.85});
          svg('polyline',{...attrs,points:path,fill:'none','stroke-dasharray':focus||o.player?'none':'5 4',opacity:focus?1:.55});
        }
        if(focus)for(let i=1;i<track.length;i++){
          const [ax,ay]=track[i-1],[bx,by]=track[i];
          if(Math.hypot(bx-ax,by-ay)<145)continue;
          const mx=(ax+bx)/2,my=(ay+by)/2;
          if(!inside(mx,my))continue;
          const angle=Math.atan2(by-ay,bx-ax)*180/Math.PI;
          svg('path',{d:'M-6 -5L5 0L-6 5Z',transform:'translate('+mx+' '+my+') rotate('+angle+')',
            stroke:'var(--panel)',fill:stroke,'stroke-width':1,'pointer-events':'none'});
          badge(mx,my,legText(o.points[i-1],o.points[i]),o,8);
        }
        const shared=focus && track.length>1 &&
          Math.hypot(track[0][0]-track.at(-1)[0],track[0][1]-track.at(-1)[1])<16;
        for(const [i,[cx,cy]] of track.entries()){
          if(shared&&i===track.length-1)continue;
          if(!inside(cx,cy)||(!focus&&i))continue;
          const combined=shared&&i===0;
          const hot=focus&&(i===waypoint||(combined&&waypoint===track.length-1));
          if(hot)svg('circle',{cx,cy,r:14,fill:'none',stroke,'stroke-width':2});
          svg('circle',{cx,cy,r:focus?9:5,stroke:'var(--panel)','stroke-width':1.6,fill:stroke,'data-index':o.idx,'data-point':i});
          if(focus)svg('text',{x:cx,y:cy+3.7,'text-anchor':'middle',fill:'var(--panel)','font-size':11,'pointer-events':'none'},i);
          boxes.push([cx-9,cy-9,18,18]);
          if(focus||o.player||detail||pinned.has(o.idx))badge(cx,cy,combined?title(o)+' · 0 / '+(track.length-1):i?o.points[i].name:title(o),o,hot?12:focus?9:o.player?6:3);
        }
      }else if(layer==='airfields'&&fine&&o.references?.length){
        // Strip coordinates use the east/south display convention from the stand chart.
        for(const strip of o.references){
          const [[x1,y1],[x2,y2]]=strip.ends.map(p=>xy({x:-p.y,y:p.x}));
          svg('line',{...attrs,x1,y1,x2,y2,'stroke-width':Math.max(3,(strip.width||20)*view.k)});
        }
        badge(x,y,title(o),o,focus?10:1);
      }else if(inside(x,y)){
        const d={airfields:'M-5 5L-2 7L6 -5L3 -7Z',ships:'M0 -8L5 3L0 6L-5 3Z',threats:'M0 -7L7 6H-7Z',objectives:'M0 -7L7 0L0 7L-7 0Z'};
        marker(o,x,y,d[layer],stroke,'var(--panel)');
        if(focus)svg('circle',{cx:x,cy:y,r:12,fill:'none',stroke,'stroke-width':2});
        if(focus||layer==='objectives'||layer==='ships'||(layer==='airfields'&&detail)||fine)
          badge(x,y,title(o),o,focus?10:layer==='airfields'?1:4);
      }
    }
    for(const l of labels.sort((a,b)=>b.priority-a.priority)){
      const len=Math.min(205,Math.ceil(l.text.length*6.8)+14);
      const choices=[[l.x+14,l.y-11],[l.x-len-14,l.y-11],[l.x-len/2,l.y+14],[l.x-len/2,l.y-34]];
      const pos=choices.find(([x,y])=>x>=2&&y>=1&&x+len<w-1&&y+20<h&&
        !boxes.some(([a,b,width,height])=>a<x+len+2&&a+width+2>x&&b<y+22&&b+height+2>y));
      if(!pos)continue;
      const [x,y]=pos;boxes.push([x,y,len,20]);
      const attrs={'data-index':l.o.idx},highlight=l.priority>8;
      svg('rect',{...attrs,x,y,width:len,height:20,rx:4,fill:'var(--panel)',opacity:highlight?.98:.82,stroke:highlight?l.fill:'none'});
      svg('text',{...attrs,x:x+len/2,y:y+14,'font-size':12,'text-anchor':'middle',fill:l.fill},l.text);
    }
    if(measure){
      if(marks.length===2)svg('line',{x1:xy(marks[0])[0],y1:xy(marks[0])[1],x2:xy(marks[1])[0],y2:xy(marks[1])[1],
        stroke:'var(--historic)','stroke-width':2.5,'stroke-dasharray':'5 3'});
      for(const p of marks)svg('circle',{cx:xy(p)[0],cy:xy(p)[1],r:6,stroke:'var(--historic)',fill:'var(--panel)','stroke-width':3});
    }
    chart.append(frag);playback?.paint(boxes);
  }
  function summary(o){
    if(o.layerKey==='flights'){
      const t=mission.timeline.find(t=>t.id===o.id);
      const last=o.points.at(-1);
      const flight=mission.squadron?.flights.find(f=>f.id===o.id);
      if(flight) return [flight.slots+' × '+human(o.type),flight.clients+' Client',flight.role,
        formatTime(flight.start)+' – '+(flight.on_station!=null?'on station '+formatTime(flight.on_station):formatTime(flight.end))].join(' · ');
      const times=t?.start==null?'Unscheduled':formatTime(t.start)+(last?.index>1&&timeLabel(last,'clock')!=='—'?' – '+timeLabel(last,'clock'):'');
      return (o.player?'Pilot · ':'')+o.count+' × '+human(o.type)+' · '+o.side+' · '+o.role+' · '+times;
    }
    if(o.layerKey==='history')return [o.confidence,o.era,o.date].filter(Boolean).join(' · ');
    return [o.layer||layers[o.layerKey],o.type,o.side,o.radius>0?(o.radius/nm).toFixed(1)+' NM radius':''].filter(Boolean).join(' · ');
  }
  function renderList(){
    const q=el('search').value.trim().toLowerCase();
    el('compare').hidden=category.value!=='flights'||mission.flights.length<2;
    list.replaceChildren();
    let count=0;
    for(const o of objects){
      if(category.value&&category.value!==o.layerKey)continue;
      if(q&&!(title(o)+' '+summary(o)).toLowerCase().includes(q))continue;
      const line=make(list,'div');line.className='ws-line';
      if(o.layerKey==='flights'&&!el('compare').hidden){
        const pin=make(line,'input');pin.type='checkbox';
        pin.setAttribute('aria-label','Compare '+title(o));
        pin.checked=pinned.has(o.idx);
        pin.onchange=()=>{
          if(pin.checked){pinned.add(o.idx);visible.add('flights');checks.flights.checked=true;}
          else pinned.delete(o.idx);
          compare();
        };
      }
      const btn=make(line,'button',title(o));btn.className='ws-object';btn.dataset.index=o.idx;
      btn.setAttribute('aria-current',String(o===active));make(btn,'span',summary(o));
      count++;
    }
    if(!count)make(list,'p','No matches. Try another name or choose All objects.');
  }
  function details(){
    const o=active,h=el('detail');
    h.replaceChildren();
    el('focus').disabled=!o;
    el('summary').textContent=o?title(o)+' · '+summary(o):'Select a flight or object to see its details.';
    if(!o)return;
    make(h,'small',layers[o.layerKey].toUpperCase()+(inView(o)?'':' · HIDDEN'));
    make(h,'strong',title(o));make(h,'div',summary(o));
    if(o.layerKey==='flights'){
      if(o.frequency)make(h,'div',o.frequency+' MHz');
      const selected=o.points[waypoint];
      if(selected)make(h,'div',[selected.name,selected.action,
        selected.altitude!=null?Math.round(selected.altitude/.3048)+' ft '+(selected.altitude_type==='RADIO'?'AGL':'MSL'):'',
        selected.speed!=null?Math.round(selected.speed*3600/nm)+' kt':''].filter(Boolean).join(' · '));
      const table=make(h,'table'),row=make(table,'tr');
      for(const head of ['Waypoint','NM','Elapsed','Local'])make(row,'th',head);
      let miles=0;
      for(const [i,p] of o.points.entries()){
        if(i)miles+=distance(o.points[i-1],p)/nm;
        const r=make(table,'tr'),btn=make(make(r,'td'),'button',i+' · '+p.name);
        btn.setAttribute('aria-pressed',String(i===waypoint));
        btn.onclick=()=>{waypoint=i;view.x=p.x;view.y=p.y;toggleMobile(false);details();draw();};
        make(r,'td',miles.toFixed(1));make(r,'td',timeLabel(p,'eta'));make(r,'td',timeLabel(p,'clock')+(p.locked&&p.clock!=null?' *':''));
      }
      make(h,'p','Distance from launch · Time from mission start. ~ Estimated · * Locked · — Unknown.');
    }else if(o.layerKey==='airfields'&&o.references?.length){
      make(h,'p',o.references.map(strip=>strip.ends.map(p=>p.name).join('/')).join(' · ')+
        ' · Modern runway references from OurAirports. Check DCS pavement.');
    }else if(o.layerKey==='history'){
      for(const v of [o.geometry_accuracy,o.validity,o.source])if(v)make(h,'p',typeof v==='string'&&!v.includes('/')?v.replaceAll('_',' '):v);
      make(h,'p','Reference only. A source date does not establish continuous use.');
    }else if(o.layerKey==='threats')make(h,'p',o.radius?'Estimated range for a recognized battery.':'Range unknown.');
  }
  function choose(o,focus=false,i=null){
    if(!o)return;
    active=o;waypoint=i;
    if(o.layerKey==='flights'&&pinned.size)pinned.add(o.idx);
    visible.add(o.layerKey);checks[o.layerKey].checked=true;
    if(category.value&&category.value!==o.layerKey)category.value=o.layerKey;
    el('search').value='';renderList();
    const row=list.querySelector('[aria-current=true]');
    if(row)list.scrollTop=row.parentNode.offsetTop-list.firstElementChild.offsetTop;
    compare();
    if(focus){toggleMobile(false);fit([o]);}
  }
  function toggleMobile(show){
    el('body').classList.toggle('show-list',show);
    el('switch').textContent=show?'Show map':'Show list';
  }
  function ruler(on){
    measure=on;marks=[];chart.dataset.ruler=String(on);
    el('ruler').setAttribute('aria-pressed',String(on));
    el('readout').textContent=on?'Pick first point':'Drag to pan';
    draw();
  }
  function setup(data,base,uploaded){
    pinned.clear();mission=data;objects=[];view=null;active=null;checks={};drag=null;waypoint=null;
    visible=new Set(['flights','ships','threats','objectives','airfields']);
    el('title').textContent=[mission.theatre.replace(/Map$/,''),mission.date,formatTime(mission.start_time)].filter(Boolean).join(' · ');
    el('layers').replaceChildren();category.replaceChildren(new Option('All objects',''));
    for(const [key,label] of Object.entries(layers)){
      const group=mission[key]||[];
      if(!group.length)continue;
      if(key==='flights')group.sort((a,b)=>Number(b.player)-Number(a.player));
      category.add(new Option(label+' ('+group.length+')',key));
      for(const obj of group)objects.push({...obj,idx:objects.length,layerKey:key});
      const node=make(el('layers'),'label'),check=checks[key]=make(node,'input');
      check.type='checkbox';check.checked=visible.has(key);
      node.append(label+' '+group.length);
      check.onchange=()=>{if(check.checked)visible.add(key);else visible.delete(key);details();draw();};
    }
    category.value=checks.flights?'flights':'';
    el('search').value='';
    el('notes').replaceChildren();
    make(el('notes'),'div',(uploaded?'Original upload':'Builder preview')+' · '+(base?'Natural Earth / OurAirports · modern references':'Geography unavailable · schematic only'));
    if(mission.warnings?.length){
      const notes=make(el('notes'),'details');make(notes,'summary',mission.warnings.length+' planning notes');
      for(const warning of mission.warnings)make(notes,'div',warning);
    }
    el('group').hidden=!mission.squadron;
    el('status').hidden=true;el('switch').hidden=false;el('body').hidden=false;
    el('actions').hidden=uploaded;toggleMobile(false);ruler(false);
    if(mission.squadron)playback=groupPlayback(mission.squadron);
    renderList();details();overview();
    const first=objects.find(o=>o.player)||objects[0];
    if(first)choose(first);
  }
  function showPlan(show){
    const board=el('plan');
    board.hidden=!show;el('body').hidden=el('switch').hidden=show;
    el('group').setAttribute('aria-expanded',String(show));
    el('group').textContent=show?'Mission map':'Group timeline';
    if(!show)playback?.paint();
    if(!show || board.childElementCount)return;
    const plan=mission.squadron, flights=plan.flights;
    const {start,session_end:end,tot}=plan;
    const limit=playback?.limit??Math.max(end,...flights.map(f=>f.end??f.on_station??f.takeoff));
    const percent=t=>(t-start)/(limit-start)*100;
    const clients=flights.reduce((n,f)=>n+f.clients,0);
    const count=flights.reduce((n,f)=>n+f.slots,0);
    make(board,'h2','Group timeline');
    make(board,'p',flights.length+' flights · '+clients+' Client aircraft · '+(count-clients)+
      ' AI · '+formatTime(start)+' – '+formatTime(end)+' local'+(tot!=null?' · Common TOT '+formatTime(tot):''));
    const legend=make(board,'div');legend.className='gt-legend';
    for(const [key,label] of [['taxi','Ground'],['leg','Airborne'],['gate','Gate / station'],['orbit','Open orbit']]){
      const l=make(legend,'span');make(l,'i').className='gt-'+key;make(l,'span',label);
    }
    const axis=make(board,'div');axis.className='gt-axis';
    for(let i=0;i<=4;i++)make(axis,'span',formatTime(start+(limit-start)*i/4).slice(0,8));
    for(const [index,f] of flights.entries()){
      const card=make(board,'article');card.className='gt-flight';
      const head=make(card,'div');head.className='gt-head';
      const btn=make(head,'button',f.name);btn.title='Show '+f.name+' on the map';
      btn.setAttribute('aria-label',btn.title);
      btn.onclick=()=>{
        showPlan(false);
        const obj=objects.find(o=>o.layerKey==='flights' && o.id===f.id);
        choose(obj,true);el('group').focus();
      };
      const role=index?f.role:'Lead';
      make(head,'b',role.toUpperCase()+' · '+f.slots+' × '+(f.designation||human(f.aircraft)));
      make(head,'span',f.clients+' Client'+(f.clients===1?'':'s')+' / '+(f.slots-f.clients)+' AI');
      make(head,'span',f.frequency.toFixed(3)+' MHz'+(f.radio_call?' · '+f.radio_call:''));
      const track=make(card,'div');track.className='gt-track';track.setAttribute('aria-hidden','true');
      if(playback){
        track.classList.add('gt-scrubbable');
        track.title='Jump to this local time';
        track.onclick=e=>{
          const box=track.getBoundingClientRect();
          playback.jump(start+(limit-start)*(e.clientX-box.left)/box.width);
        };
      }
      const mark=(key,t,until)=>{
        if(t==null)return;
        const node=make(track,'i');node.className='gt-'+key;
        node.style.left=percent(t)+'%';
        if(until!=null)node.style.width=Math.max(.25,percent(until)-percent(t))+'%';
      };
      if(f.takeoff>f.start)mark('taxi',f.start,f.takeoff);
      if(f.end!=null||f.on_station!=null)mark('leg',f.takeoff,f.end??f.on_station);
      if(f.on_station!=null)mark('orbit',f.on_station,limit);
      if(end<limit)mark('limit',end);
      if(tot!=null && tot<=limit)mark('tot',tot);
      mark('gate',f.target??f.on_station);
      const info=make(card,'div');info.className='gt-times';
      for(const [label,t] of [['Start',f.start],['Airborne',f.takeoff],
            [f.on_station!=null?'On station':f.target_index?'WP'+f.target_index+' gate':'Gate',f.target??f.on_station],
            [f.recovery!=null?'Recover':'Last fix',f.end]]){
        if(t==null)continue;
        const cell=make(info,'div');
        make(cell,'small',label);make(cell,'b',formatTime(t));
      }
      const more=make(card,'details');
      make(more,'summary','Waypoint times · '+(f.start_type==='air'?'Air start':f.base+' / '+f.start_type)+
        (f.parking?.length?' · Stand IDs '+f.parking.join(', '):''));
      if(f.livery)make(more,'p','Livery · '+f.livery);
      const table=make(more,'table'),h=make(make(table,'thead'),'tr'),body=make(table,'tbody');
      for(const col of ['Fix','Leg','Cumulative','Local'])make(h,'th',col).scope='col';
      for(const p of f.points){
        const row=make(body,'tr');
        if(p.index===f.target_index)row.className='gt-fix';
        make(row,'th',p.name).scope='row';
        for(const val of [p.leg_s,p.cum_s])make(row,'td',p.index?formatTime(val,true):'—');
        make(row,'td',formatTime(p.clock));
      }
      make(more,'p','Cumulative time from takeoff · '+(f.endurance?f.endurance+' min planned endurance':'Endurance unspecified'));
    }
    const stock=mission.timeline.filter(t=>!flights.some(f=>f.id===t.id) &&
      t.side===mission.flights.find(o=>o.id===flights[0].id)?.side && /refuel|awacs|tanker|escort|cap/i.test(t.role));
    if(stock.length){
      const extra=make(board,'details');
      make(extra,'summary','Other friendly flights · '+stock.length);
      for(const t of stock) make(extra,'p',[t.name,t.role,'Start '+formatTime(t.start)].join(' · '));
    }
    if(plan.warnings.length){
      const alerts=make(board,'section');alerts.className='gt-notes';
      make(alerts,'h3','Check before flight');
      const ul=make(alerts,'ul');
      for(const note of plan.warnings)make(ul,'li',note);
    }
    make(board,'p','All times are planned. Client crews fly the schedule. +1 marks the next day. Check spacing and fuel before launch.');
    const edit=make(board,'button','Edit flights');
    edit.onclick=()=>{dialog.close();window.squadronEditor.open();};
  }
  el('group').onclick=()=>showPlan(el('plan').hidden);
  async function open(file){
    const request=pending=new AbortController();
    showPlan(false);
    el('group').hidden=true;
    mission=null;view=null;el('body').hidden=el('switch').hidden=true;
    el('status').hidden=false;el('status').textContent=file?'Reading your original mission…':'Building the preview from your current settings…';
    el('title').textContent='Mission map';dialog.showModal();
    try{
      const response=await fetch(file?'/api/mission-layers':'/api/workspace-preview',{
        signal:request.signal,method:'POST',
        headers:file?{'Content-Type':'application/octet-stream','X-Mission-Layers':'{"workspace":true}'}:{'Content-Type':'application/json'},
        body:file||JSON.stringify({recipe:recipe()})});
      const data=await response.json();
      if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:'Review your mission settings.');
      const base=await window.loadLocalChart(data.map);
      if(pending===request)setup(data,base,!!file);
    }catch(e){
      if(pending===request)el('status').textContent='Preview unavailable. '+e.message;
    }
  }
  el('close').onclick=()=>dialog.close();
  dialog.onclose=()=>{
    playback?.dispose();playback=null;
    el('plan').replaceChildren();
    pending?.abort();pending=null;mission=null;objects=[];active=null;view=null;
    for(const n of [chart,list,el('summary'),el('notes'),el('detail'),el('layers')])n.replaceChildren();
  };
  el('switch').onclick=()=>toggleMobile(!el('body').classList.contains('show-list'));
  window.previewSquadron = async input => {
    const response = await fetch('/api/workspace-preview', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({recipe:{...input, player_slot:'client', separate_client_groups:false}})
    });
    const data = await response.json();
    if (!response.ok || !data.squadron) throw new Error(typeof data.detail==='string'?data.detail:'Review your flight settings.');
    return data.squadron;
  };
  window.openSquadronWorkspace = () => open();
  el('open').onclick=el('review').onclick=window.openSquadronWorkspace;
  el('upload').onclick=()=>open(document.getElementById('layer-file').files[0]);
  el('flight').onclick=()=>{dialog.close();showScreen('flight');};
  el('route').onclick=()=>{dialog.close();showScreen('world');document.getElementById('route_mode').focus();};
  el('ruler').onclick=()=>ruler(!measure);
  el('in').onclick=()=>zoom(1.55);el('out').onclick=()=>zoom(1/1.55);
  el('isolate').onclick=()=>{toggleMobile(false);compare();fit(objects.filter(o=>pinned.has(o.idx)));};
  el('reset').onclick=()=>{pinned.clear();visible.add('flights');checks.flights.checked=true;renderList();compare();overview();};
  el('fit').onclick=overview;el('focus').onclick=()=>choose(active,true);
  category.onchange=renderList;el('search').oninput=renderList;
  list.onclick=e=>{const row=e.target.closest('[data-index]');if(row)choose(objects[row.dataset.index],true);};
  chart.onwheel=e=>{
    e.preventDefault();const box=chart.getBoundingClientRect();
    zoom(e.deltaY<0?1.25:.8,e.clientX-box.left,e.clientY-box.top);
  };
  chart.onpointerdown=e=>{
    const {index,point}=e.target.dataset;
    drag={x:e.clientX,y:e.clientY,view:{...view},index,point};
    chart.setPointerCapture(e.pointerId);
  };
  chart.onpointermove=e=>{
    if(!drag||!view)return;
    view.x=drag.view.x+(e.clientY-drag.y)/view.k;
    view.y=drag.view.y-(e.clientX-drag.x)/view.k;
    if(!redraw)redraw=requestAnimationFrame(()=>{redraw=null;draw();});
  };
  chart.onpointercancel=()=>{drag=null;};
  chart.onpointerup=e=>{
    const d=drag;drag=null;
    if(!d||Math.hypot(e.clientX-d.x,e.clientY-d.y)>5)return;
    if(measure){
      if(marks.length===2)marks=[];
      const box=chart.getBoundingClientRect();
      marks.push(coords(e.clientX-box.left,e.clientY-box.top));
      const [a,b]=marks;
      el('readout').textContent=b?(distance(a,b)/nm).toFixed(1)+' NM · '+
        (Math.round(Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI)+360)%360+'° grid':'Pick second point';
      draw();
    }else if(d.index!=null)choose(objects[d.index],false,d.point==null?null:+d.point);
  };
  new ResizeObserver(draw).observe(chart);
})();
