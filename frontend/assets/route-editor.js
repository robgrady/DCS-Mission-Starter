/** Authored route editor. No map/data request until the user opens it. */
function createRouteEditor({state:S, document, fetch, changed}) {
  const $ = id => document.getElementById(id);
  const clone = value => JSON.parse(JSON.stringify(value));
  let draft=[], selected=0, frame=null, signature='', generation=0, history=[], projection=null, fitted=false;
  const points=()=>S.engineSettings?.waypoints;
  const active=()=>Array.isArray(points());
  const positions=()=>points().map(p=>p.position);
  const currentFrame=()=>frame&&frame.source===JSON.stringify(positions());
  const status=text=>{$('route_status').textContent=text;};
  const snapshot=()=>({selected,waypoints:clone(points()||[]),recovery:S.engineSettings?.route_recovery??null});
  function remember(){future=[];history.push(snapshot()); if(history.length>30)history.shift();}
  function commit(){gesture=null;tool='pan';ruler=[];draft=clone(points()||[]); signature=''; changed();}
  function restore(){signature='';history=[];future=[];resetView();draft=clone(points()||[]);selected=0;sync();}
  function sync(){
    $('route_mode').value=active()?'authored':'existing';
    $('route_custom').hidden=!active();
    const auto=$('bb_route'); if(auto)auto.disabled=active();
    if(!active()){if(signature||frame)resetView();signature='';return;}
    if(frame&&frame.map!==S.map){resetView();history=[];future=[];}
    const next=JSON.stringify([S.map,$('home').value,points(),S.engineSettings?.route_recovery]);
    if(next===signature)return;
    signature=next; selected=Math.max(0,Math.min(selected,points().length-1));
    render();
    if(currentFrame()){
      generation++;
      recoveryChoices();setTool('pan');moveButton.disabled=!points().length;
    }else load();
  }
  async function load(){
    const id=++generation, map=S.map;
    if(!map)return;
    if(!currentFrame()){
      // Never let an old marker edit a new recipe while positions are projecting.
      projection=null;
      $('route_map').replaceChildren();
    }
    status('Loading route map…');
    moveButton.disabled=true;
    details.textContent='';key.textContent='';
    const requested=positions();
    const chartPromise=Promise.resolve().then(()=>window.loadLocalChart?.(map)).catch(()=>undefined);
    try{
      const response=await fetch('/api/route-preview',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({map,positions:requested})});
      const data=await response.json();
      if(id!==generation||!active()||map!==S.map)return;
      if(!response.ok)throw Error(data.detail||'Unable to load route.');
      const background=await chartPromise;
      if(id!==generation||!active()||map!==S.map)return;
      chart=!!background&&typeof window.drawLocalChart==='function';
      note.textContent=(chart?'Geographic reference only. ':'Schematic only. ')+
        'Grid headings · elapsed from WP1, excluding start and recovery. Check terrain and recovery in DCS.';
      frame={...data,source:JSON.stringify(requested)};
      populateAirfields();
      recoveryChoices();updateLegs();setTool('pan');
      moveButton.disabled=!points().length;
    }catch(error){if(id!==generation)return;frame=null;projection=null;$('route_map').replaceChildren();status('Route needs attention: '+error.message);}
  }
  function recoveryChoices(){
    const select=$('route_recovery'), value=S.engineSettings?.route_recovery??'';
    select.replaceChildren(new Option('End at last waypoint',''),new Option('Recover at home (airfield or carrier)','home'));
    for(const a of frame.airfields)select.add(new Option(a.name,a.name));
    if(value&&![...select.options].some(o=>o.value===value))select.add(new Option(value+' (check map)',value));
    select.value=value;
  }
  function render(){
    const list=$('route_list');list.replaceChildren();
    points().forEach((p,i)=>{
      const row=document.createElement('button');row.type='button';row.className='route-row'+(i===selected?' selected':'');
      row.textContent=String(i+1).padStart(2,'0')+'  '+p.name;
      row.setAttribute('aria-pressed',String(i===selected));row.onclick=()=>{focusPoint(i);};
      list.appendChild(row);
    });
    $('route_empty').hidden=points().length>0;$('route_fields').hidden=!points().length;
    $('route_add').disabled=points().length>=32;
    $('route_undo').disabled=!history.length;
    $('route_redo').disabled=!future.length;
    if(currentFrame())updateLegs();
    const p=points()[selected];if(!p)return;
    $('wp_name').value=p.name;$('wp_purpose').value=p.purpose||'transit';
    $('wp_system').value='lat'in p.position?'geo':'local';
    const geo=$('wp_system').value==='geo';
    $('wp_a_label').textContent=geo?'Latitude (decimal degrees)':'X north (metres)';
    $('wp_b_label').textContent=geo?'Longitude (decimal degrees)':'Y east (metres)';
    $('wp_a').value=geo?p.position.lat:p.position.x;$('wp_b').value=geo?p.position.lon:p.position.y;
    $('wp_alt').value=String(Math.round(p.altitude/0.3048*10)/10);
    $('wp_speed').value=String(Math.round(p.speed/0.5144444444444445*100)/100);
    $('route_up').disabled=selected===0;$('route_down').disabled=selected===points().length-1;
    $('route_point_label').textContent='Waypoint '+(selected+1)+' of '+points().length;
  }
  function svg(tag,attrs,text){const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);if(text!=null)n.textContent=text;return n;}
  // All navigation controls are transient. Persist only the authored recipe.
  const map=$('route_map');
  const toolbar=document.createElement('div');
  toolbar.className='route-actions route-chart-tools';
  toolbar.setAttribute('role','group'); toolbar.setAttribute('aria-label','Route map controls');
  map.before(toolbar); map.after($('route_status'));
  map.setAttribute('aria-label','Route map, grid north up');
  map.setAttribute('tabindex','0');
  const note=$('route_status').nextElementSibling;
  const search=document.createElement('select');
  search.id='route_search';search.setAttribute('aria-label','Find airfield on map');
  function populateAirfields(){
    const previous=search.value;
    search.replaceChildren(new Option('Find airfield…',''));
    for(const field of [...frame.airfields].sort((a,b)=>a.name.localeCompare(b.name))){
      search.add(new Option(field.name,field.name));
    }
    if(previous)search.value=previous;
  }
  search.onchange=()=>{
    const field=frame?.airfields.find(a=>a.name===search.value);
    if(field){
      camera={x:field.x,y:field.y,scale:Math.max(projection?.scale||0,.003)};
      setTool('pan');
      status('Map centered on '+field.name+'. Home and recovery unchanged.');
    }else overview();
  };
  function overview(){
    search.value='';camera=null;contextView=true;fitted=false;
    $('route_fit').textContent='Fit route';
    setTool('pan');
  }
  function button(id,text,fn,title){
    const b=document.createElement('button');
    b.id=id; b.type='button'; b.textContent=text; b.onclick=fn;
    if(title){b.title=title;b.setAttribute('aria-label',title);}
    return b;
  }
  let contextView=true, future=[], tool='pan', ruler=[], camera=null, gesture=null, chart=false;
  const moveButton=button('route_move','Move point',()=>setTool(tool==='move'?'pan':'move'));
  const measureButton=button('route_measure','Measure',()=>setTool(tool==='measure'?'pan':'measure'));
  toolbar.append(button('route_out','−',()=>zoom(.5),'Zoom out'),
    button('route_in','+',()=>zoom(2),'Zoom in'),$('route_fit'),measureButton,moveButton,search,$('route_retry'));
  $('route_undo').after(button('route_redo','Redo',()=>stepHistory(future,history)));
  const details=document.createElement('div');details.className='route-details';
  const key=document.createElement('div');key.className='route-key';
  map.after(key,details);
  function guidance(){
    if(tool==='measure'){
      if(!ruler.length)return 'Select the first point to measure. Esc cancels.';
      if(ruler.length===1)return 'Select the second point to measure. Esc cancels.';
      return legText(leg(ruler[0],ruler[1]))+' · Select another point to restart.';
    }
    if(tool==='move')return 'Select a new position for '+points()[selected].name+'. Esc cancels.';
    return points().length?'Drag the chart to pan. Drag a marker or use Move point to reposition it.':
      'Add your first waypoint. The aircraft start is configured separately.';
  }
  function setTool(next){
    tool=next; ruler=[];gesture=null;
    moveButton.setAttribute('aria-pressed',String(tool==='move'));
    measureButton.setAttribute('aria-pressed',String(tool==='measure'));
    map.dataset.tool=tool;
    if(active()){status(guidance());draw();}
  }
  function resetView(){
    frame=null;projection=null;chart=false;generation++;
    overview();
  }
  function stepHistory(from,to){
    const old=from.pop(); if(!old)return;
    to.push(snapshot());selected=old.selected;
    S.engineSettings.waypoints=old.waypoints;S.engineSettings.route_recovery=old.recovery;commit();
  }
  // Use ties-to-even for the same whole-second rounding as the generated kit.
  function roundEven(v){
    const n=Math.floor(v);
    return v-n===.5&&n%2===0?n:Math.round(v);
  }
  function leg(a,b){
    // Match missiongen.routing.leg_card: x north, y east, tenth-NM distance.
    const dx=b.x-a.x,dy=b.y-a.y;
    return {nm:Math.round(Math.hypot(dx,dy)/185.2)/10,
      heading:dx||dy?String((roundEven(Math.atan2(dy,dx)*180/Math.PI)+360)%360).padStart(3,'0')+'°':'—'};
  }
  function legText(l){return l.heading+' · '+l.nm.toFixed(1)+' NM';}
  function duration(seconds){
    return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(n=>String(n).padStart(2,'0')).join(':');
  }
  function updateLegs(){
    details.textContent='';
    const rows=$('route_list').children;
    if(!frame||frame.points.length!==rows.length)return;
    let total=0,elapsed=0;
    frame.legs=frame.points.map((p,i)=>{
      const info=rows[i].querySelector('small')||document.createElement('small');
      rows[i].appendChild(info);
      if(i===0){info.textContent='Elapsed from WP1 · 00:00:00';return null;}
      const l=leg(frame.points[i-1],p);
      total+=l.nm;
      elapsed+=roundEven(l.nm*1852/points()[i].speed);
      info.textContent=legText(l)+' · +'+duration(elapsed);
      return l;
    });
    const row=rows[selected],list=$('route_list');
    if(row){
      const top=row.offsetTop;
      if(top<list.scrollTop)list.scrollTop=top;
      else if(top+row.offsetHeight>list.scrollTop+list.clientHeight)list.scrollTop=top+row.offsetHeight-list.clientHeight;
    }
    if(rows.length>1)details.textContent='WP1 → WP'+rows.length+' · '+total.toFixed(1)+' NM · '+duration(elapsed)+' at planned TAS';
  }
  function home(){
    const value=$('home').value;
    if(value==='CARRIER'&&frame.carrier)return {...frame.carrier,name:'Carrier anchor'};
    return frame.airfields.find(a=>a.name===value);
  }
  function recovery(base){
    const name=S.engineSettings.route_recovery;
    return name==='home'?base:frame.airfields.find(a=>a.name===name);
  }
  function focusPoint(i){
    selected=i;render();setTool('pan');
    const p=frame?.points[i];
    if(p&&projection){
      const [x,y]=projection.px(p);
      if(x<24||y<24||x>projection.w-24||y>projection.h-24){
        camera={x:p.x,y:p.y,scale:projection.scale};draw();
      }
    }
  }
  function zoom(factor){
    if(!projection)return;
    const {x,y,scale,minimum}=projection;
    camera={x,y,scale:Math.max(minimum,Math.min(1,scale*factor))};
    draw();
  }
  function draw(){
    key.textContent='';map.replaceChildren();if(!frame||!active())return;
    const w=map.clientWidth||640,h=map.clientHeight||400;
    if(w<100||h<100)return;
    map.setAttribute('viewBox','0 0 '+w+' '+h);
    const b=frame.bounds, route=frame.points;
    const base=home(),end=recovery(base);
    const minimum=Math.min((w-32)/(b.y_max-b.y_min),(h-42)/(b.x_max-b.x_min));
    let x=(b.x_max+b.x_min)/2,y=(b.y_max+b.y_min)/2,scale=minimum;
    const targets=contextView?[...route,base,end].filter(Boolean):route;
    if((contextView||fitted)&&targets.length){
      const xs=targets.map(p=>p.x),ys=targets.map(p=>p.y);
      const dx=Math.max(...xs)-Math.min(...xs),dy=Math.max(...ys)-Math.min(...ys);
      const margin=contextView?(route.length?75000:240000):0;
      x=Math.min(...xs)+dx/2;y=Math.min(...ys)+dy/2;
      scale=Math.max(minimum,Math.min((w-94)/Math.max(20000,dy+margin),(h-100)/Math.max(20000,dx+margin)));
    }
    if(camera)({x,y,scale}=camera);
    scale=Math.max(minimum,scale);
    function clampAxis(value,lo,hi,span){
      const inset=Math.min((hi-lo)/2,span*.4/scale);
      return Math.max(lo+inset,Math.min(hi-inset,value));
    }
    x=clampAxis(x,b.x_min,b.x_max,h);
    y=clampAxis(y,b.y_min,b.y_max,w);
    const px=p=>[w/2+(p.y-y)*scale,h/2+(x-p.x)*scale];
    projection={x,y,scale,minimum,px,w,h};
    const [edgeX,edgeY]=px({x:b.x_max,y:b.y_min});
    map.appendChild(svg('rect',{x:edgeX,y:edgeY,width:(b.y_max-b.y_min)*scale,height:(b.x_max-b.x_min)*scale,class:'route-envelope'}));
    if(chart)window.drawLocalChart(map,frame.map,px);
    const blocked=[],tracks=[];
    // A leg label over a neighbouring leg looks like the wrong course.
    // Clip each segment against the proposed text box before accepting it.
    function crosses([[x1,y1],[x2,y2]],x,y,w,h){
      let start=0,end=1;
      for(const [origin,delta,lo,hi] of [[x1,x2-x1,x,x+w],[y1,y2-y1,y,y+h]]){
        if(!delta){if(origin<lo||origin>hi)return false;continue;}
        const a=(lo-origin)/delta,b=(hi-origin)/delta;
        start=Math.max(start,Math.min(a,b));end=Math.min(end,Math.max(a,b));
        if(start>end)return false;
      }
      return true;
    }
    const reserve=(x,y,width,height)=>blocked.push([x,y,x+width,y+height]);
    const inside=(x,y)=>x>=0&&x<=w&&y>=0&&y<=h;
    const free=(x,y,width,height)=>inside(x-4,y-4)&&inside(x+width+4,y+height+4)&&
      !tracks.some(segment=>crosses(segment,x-2,y-2,width+4,height+4))&&
      !blocked.some(([l,t,r,b])=>x+width+3>l&&y+height+3>t&&x<r+3&&y<b+3);
    function tag(x,y,text,active=false){
      const width=text.length*7.3+14,cls=active?' is-active':'';
      reserve(x,y,width,22);
      map.append(svg('rect',{x,y,width,height:22,rx:4,class:'route-tag'+cls}),
        svg('text',{x:x+7,y:y+15,class:'route-ink'+cls},text));
    }
    function label([x,y],text,active=false,vertical=false){
      const width=text.length*7.3+14;
      const sides=[[x+17,y-11],[x-width-17,y-11]];
      const ends=[[x-width/2,y-41],[x-width/2,y+19]];
      const options=vertical?[...ends,...sides]:[...sides,...ends];
      const edge=Math.max(6,Math.min(w-width-6,x+6));
      options.push([x+12,y-34],[x+12,y+12],[x-width-12,y-34],[x-width-12,y+12],
        [edge,y-41],[edge,y+19]);
      for(const [l,t] of options){
        if(free(l,t,width,22)){tag(l,t,text,active);return true;}
      }
    }
    function line(a,b,cls){
      const [x1,y1]=px(a),[x2,y2]=px(b);
      map.appendChild(svg('line',{x1,y1,x2,y2,class:cls}));
    }
    const fields=frame.airfields.filter(a=>inside(...px(a)));
    for(const a of fields){
      const [x,y]=px(a),mark=svg('circle',{cx:x,cy:y,r:3.3,class:'route-airfield'});
      mark.appendChild(svg('title',{},a.name));map.appendChild(mark);
    }
    if(!currentFrame())return;
    if(route.length>1)map.appendChild(svg('polyline',{points:route.map(p=>px(p).join(',')).join(' '),class:'route-line'}));
    if(end&&route.length)line(route.at(-1),end,'route-track-extra');
    const markers=route.map(px);
    markers.forEach(([x,y],i)=>{
      reserve(x-15,y-15,30,30);
      if(i)tracks.push([markers[i-1],markers[i]]);
    });
    if(end&&route.length)tracks.push([markers.at(-1),px(end)]);
    const maxNm=90/scale/1852,baseNm=10**Math.floor(Math.log10(maxNm));
    const nm=[5,2,1].find(f=>f*baseNm<=maxNm)*baseNm;
    const size=nm*1852*scale;
    reserve(7,h-37,110,31);
    map.append(svg('rect',{x:7,y:h-37,width:Math.max(70,size+16),height:30,rx:4,class:'route-tag'}),
      svg('text',{x:15,y:h-22,class:'route-ink'},Number(nm.toPrecision(2))+' NM'),
      svg('path',{d:'M15 '+(h-18)+'v5h'+size+'v-5',class:'route-scale'}));
    tag(8,8,'N ↑');
    const found=fields.find(a=>a.name===search.value);
    const terminals=new Set([base,end,found].filter(Boolean));
    for(const a of terminals){
      const [x,y]=px(a);reserve(x-6,y-6,12,12);
    }
    if(route.length&&inside(...markers[selected]))label(markers[selected],points()[selected].name,true);
    for(const a of terminals){
      const [x,y]=px(a);
      const role=a===base?(a===end?'Home / recover':'Home'):a===end?'Recover':'';
      if(inside(x,y)){
        map.appendChild(svg('rect',{x:x-5,y:y-5,width:10,height:10,class:'route-terminal'}));
        if(label([x,y],role?role+' · '+a.name:a.name))continue;
      }
      // Use a text key when the chart is too tight or zoomed beyond the field.
      if(role){
        const entry=document.createElement('span');entry.textContent=role+' · '+a.name;
        key.appendChild(entry);
      }
    }
    for(let i=1;i<markers.length;i++){
      const [a,b]=markers[i-1],[c,d]=markers[i];
      if(Math.hypot(c-a,d-b)>70&&frame.legs?.[i]){
        label([(a+c)/2,(b+d)/2],legText(frame.legs[i]),false,Math.abs(c-a)>Math.abs(d-b));
      }
    }
    for(const a of fields){
      if(terminals.has(a))continue;
      const [x,y]=px(a),width=a.name.length*6.7;
      if(free(x+6,y-8,width,16)){
        reserve(x+6,y-8,width,16);
        map.appendChild(svg('text',{x:x+6,y:y+4,class:'route-airfield-name'},a.name));
      }
    }
    // Keep the mission overlay legible when city and airfield names coincide.
    for(const city of map.querySelectorAll('.local-chart text')){
      const x=+city.getAttribute('x'),y=+city.getAttribute('y');
      if(!free(x,y-12,city.textContent.length*6.5,16))city.remove();
    }
    markers.forEach(([x,y],i)=>{
      const g=svg('g',{tabindex:0,role:'button','aria-label':'Select waypoint '+(i+1)+' '+points()[i].name,
        'aria-pressed':String(i===selected),class:'route-marker'+(i===selected?' selected':'')});
      g.append(svg('circle',{cx:x,cy:y,r:13}),svg('text',{x,y:y+4.5,'text-anchor':'middle'},String(i+1)),
        svg('title',{},points()[i].name));
      g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();focusPoint(i);$('wp_name').focus();}};
      g.onpointerdown=e=>{if(tool==='pan'){e.stopPropagation();begin(e,i);}};
      map.appendChild(g);
    });
    if(ruler.length===2)line(ruler[0],ruler[1],'route-ruler');
    for(const a of ruler){
      const [cx,cy]=px(a);map.appendChild(svg('circle',{cx,cy,r:5,class:'route-ruler'}));
    }
  }
  function localAt(event,view=projection){
    const p=map.createSVGPoint();p.x=event.clientX;p.y=event.clientY;
    const q=p.matrixTransform(map.getScreenCTM().inverse());
    return {x:Math.round(view.x+(view.h/2-q.y)/view.scale),y:Math.round(view.y+(q.x-view.w/2)/view.scale)};
  }
  function move(event){
    if(!active()||!points().length||!projection)return;
    const area=map.getBoundingClientRect();
    if(event.clientX<area.left||event.clientX>area.right||event.clientY<area.top||event.clientY>area.bottom){
      status('Move cancelled. Release the marker inside the map.');return;
    }
    const pos=localAt(event),b=frame.bounds;
    if(pos.x<b.x_min||pos.x>b.x_max||pos.y<b.y_min||pos.y>b.y_max){status('Choose a point inside the map authoring envelope.');return;}
    remember();points()[selected].position=pos;commit();
  }
  function begin(e,index=null){
    if(!projection||!currentFrame()||!e.isPrimary||e.button!==0)return;
    map.setPointerCapture(e.pointerId);
    gesture={index,id:e.pointerId,x:e.clientX,y:e.clientY,view:projection,moved:false};
  }
  map.onpointerdown=e=>begin(e);
  map.onpointermove=e=>{
    const g=gesture;if(!g||g.id!==e.pointerId)return;
    const dx=e.clientX-g.x,dy=e.clientY-g.y;
    if(!g.moved&&Math.hypot(dx,dy)<5)return;
    g.moved=true;
    if(g.index===null){
      const {x,y,scale}=g.view;
      camera={x:x+dy/scale,y:y-dx/scale,scale};draw();
    }else{
      const mark=map.querySelectorAll('.route-marker')[g.index];
      mark?.setAttribute('transform','translate('+dx+' '+dy+')');
    }
  };
  map.onpointerup=e=>{
    const g=gesture;if(!g||g.id!==e.pointerId)return;
    gesture=null;
    if(g.index!==null){
      selected=g.index;render();draw();
      if(g.moved)move(e);
    }else if(!g.moved){
      if(tool==='move')move(e);
      if(tool==='measure'){
        if(ruler.length===2)ruler=[];
        ruler.push(localAt(e));status(guidance());draw();
      }
    }
  };
  map.onpointercancel=()=>{gesture=null;draw();};
  $('route_custom').addEventListener('keydown',e=>{
    if(e.key==='Escape')setTool('pan');
    if(e.target!==map||!projection)return;
    if(['+','-','='].includes(e.key)){e.preventDefault();zoom(e.key==='-' ? .5 : 2);}
    const offset={ArrowUp:[1,0],ArrowDown:[-1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[e.key];
    if(offset){
      e.preventDefault();
      const {x,y,scale}=projection;
      camera={x:x+offset[0]*60/scale,y:y+offset[1]*60/scale,scale};
      draw();
    }
  });
  new ResizeObserver(()=>{if(active()&&map.clientWidth)draw();}).observe(map);
  new MutationObserver(()=>{if(active()&&frame)draw();}).observe(document.body,{attributes:true,attributeFilter:['data-mode']});
  $('route_mode').onchange=()=>{
    S.engineSettings||={};
    if($('route_mode').value==='authored'){
      S.engineSettings.waypoints=clone(draft);S.engineSettings.route_recovery=null;
      $('bb_route').checked=false;
      $('timing_anchor').value='takeoff';$('timing_at').value='';$('timing_hold_min').value='0';
      $('timing_coach').checked=false;$('timing_package').checked=false;
    }else{draft=clone(points()||[]);delete S.engineSettings.waypoints;delete S.engineSettings.route_recovery;}
    resetView();signature='';changed();
  };
  $('route_add').onclick=()=>{
    if(!currentFrame()||points().length>=32){status('Wait for the map, or retry loading it.');return;}
    remember(); const b=frame.bounds;
    const last=frame.points.at(-1)||home()||{x:(b.x_min+b.x_max)/2,y:(b.y_min+b.y_max)/2};
    let number=1;while(points().some(p=>p.id==='wp'+number||p.name.toUpperCase()==='WP'+number))number++;
    points().push({id:'wp'+number,name:'WP'+number,position:{x:last.x,y:last.y+10000<=b.y_max?last.y+10000:last.y-10000},altitude:3048,speed:205.7777777777778,purpose:'transit'});
    selected=points().length-1;search.value='';camera=null;contextView=false;fitted=true;$('route_fit').textContent='Show theatre';commit();
  };
  $('route_retry').onclick=load;
  $('route_fit').onclick=()=>{search.value='';camera=null;contextView=false;fitted=!fitted;$('route_fit').textContent=fitted?'Show theatre':'Fit route';draw();};
  $('route_recovery').onchange=()=>{remember();S.engineSettings.route_recovery=$('route_recovery').value||null;commit();};
  $('route_undo').onclick=()=>stepHistory(history,future);
  for(const [id,delta]of [['route_up',-1],['route_down',1]])$(id).onclick=()=>{remember();const j=selected+delta;[points()[selected],points()[j]]=[points()[j],points()[selected]];selected=j;commit();};
  $('route_delete').onclick=()=>{remember();points().splice(selected,1);commit();};
  function update(event){
    if(!event.target.reportValidity()){status('Invalid value was not applied.');render();return;}
    const name=$('wp_name').value.trim();
    if(!name||points().some((p,i)=>i!==selected&&p.name.toLowerCase()===name.toLowerCase())||name.toLowerCase()==='recovery'){status('Choose a unique waypoint name; RECOVERY is reserved.');render();return;}
    remember();const p=points()[selected];
    p.name=name;p.purpose=$('wp_purpose').value;
    if(event.target.id==='wp_alt')p.altitude=+$('wp_alt').value*0.3048;
    if(event.target.id==='wp_speed')p.speed=+$('wp_speed').value*0.5144444444444445;
    if(['wp_a','wp_b'].includes(event.target.id))p.position=$('wp_system').value==='geo'?{lat:+$('wp_a').value,lon:+$('wp_b').value}:{x:+$('wp_a').value,y:+$('wp_b').value};commit();
  }
  for(const id of ['wp_name','wp_alt','wp_speed','wp_a','wp_b','wp_purpose'])$(id).onchange=update;
  $('wp_system').onchange=()=>{
    const p=frame?.points[selected];if(!p||!currentFrame()){render();return;}
    remember();points()[selected].position=$('wp_system').value==='geo'?{lat:p.lat,lon:p.lon}:{x:p.x,y:p.y};commit();
  };
  return {sync,restore};
}
