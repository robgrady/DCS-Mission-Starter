// Stand coordinates are DCS metres. The server rechecks the final mission before export.
window.visualAirfields = (() => {
  const dialog = document.getElementById('va'), el = key => document.getElementById('va-'+key);
  const chart=el('map'), status=text=>{el('status').textContent=text;};
  const on=(name,fn)=>{el(name).onclick=fn;};
  let data, plan, selected, done, pending, history, scale, centre, drag, builderState;
  const stand=id=>data.stands.find(s=>s.id===id);
  const row=id=>plan.items.find(item=>item[0]===id);
  const reserved=id=>plan.reserve.includes(id);
  const storageKey=()=>['ss-airfield-1',plan.map,plan.field,plan.era,plan.country].join('/');
  const remember=()=>{history.push(structuredClone(plan)); if(history.length>32) history.shift();};
  const label=s=>s.name && s.name!=='None' ? s.name+' · '+s.id : s.id;
  const title=p=>p.name+' · '+p.items.length+' aircraft · '+p.reserve.length+' reserved';

  function conflict(item, others) {
    const [key,type,angle,paint]=item, s=stand(key);
    if(!s || s.owner || !s.fits.includes(type)) return 'Stand '+key+' is occupied or unsuitable.';
    if(reserved(key)) return 'Release this reserved stand first.';
    if(paint && !data.aircraft[type].paints.includes(paint)) return 'Select an available livery.';
    if(angle===null && !s.surveyed && !plan.estimate) return 'Set a heading or allow estimates.';
    if(angle!==null && !(Number.isFinite(angle) && angle>=0 && angle<360)) return 'Use a heading from 0 to below 360°.';
    for(const [other,model] of others){
      const t=stand(other);
      if(!t || !data.aircraft[model]) return 'Review the saved layout.';
      if(Math.hypot(t.x-s.x,t.y-s.y)<data.aircraft[type].radius+data.aircraft[model].radius)
        return 'Insufficient clearance from '+label(t)+'.';
    }
    return '';
  }
  function check() {
    for(const key of plan.reserve) if(!stand(key) || stand(key).owner) return 'Release unavailable stand '+key+'.';
    for(const [i,item] of plan.items.entries()){
      const why=conflict(item,plan.items.slice(0,i));
      if(why) return item[0]+' · '+why;
    }
    return '';
  }
  // Modern street context is opt-in. Reuse visible tiles and keep the DCS plot
  // independent of network status, attribution, and the availability of pavement.
  const tiles=el('tiles');
  let tileTimer;
  function streets(w,h){
    clearTimeout(tileTimer);
    const enabled=el('street').checked;
    el('attribution').hidden=!enabled;
    if(!enabled){tiles.replaceChildren(); return;}
    const [x,y,u,v,a,b,c,d]=data.street, det=a*d-b*c;
    const dx=centre[0]-x,dy=centre[1]-y;
    const z=Math.min(18,Math.max(0,Math.round(Math.log2(scale/(256*Math.sqrt(det))))));
    const n=2**z,k=scale/(det*n*256);
    const ex=(u+a*dx+b*dy)*n,sy=(v+c*dx+d*dy)*n;
    const rx=(Math.abs(a)*w+Math.abs(b)*h)*n/(2*scale),ry=(Math.abs(c)*w+Math.abs(d)*h)*n/(2*scale);
    if(!Number.isFinite(rx+ry)||rx+ry>28||Math.hypot(dx,dy)>12000){
      tiles.replaceChildren();el('street').checked=false;el('attribution').hidden=true;
      status('Street detail is limited to the airfield. Fit field to return.');return;
    }
    const visible=new Map();
    for(let i=Math.floor(ex-rx);i<=ex+rx;i++)for(let j=Math.floor(sy-ry);j<=sy+ry;j++){
      const tx=(i-ex)*256,ty=(j-sy)*256;
      visible.set(z+'/'+i+'/'+j,'matrix('+[k*d,-k*c,-k*b,k*a,w/2+k*(d*tx-b*ty),h/2+k*(a*ty-c*tx)]+')');
    }
    for(const tile of [...tiles.children]){
      const id=tile.dataset.tile;
      if(!visible.has(id)){tile.remove();continue;}
      tile.style.transform=visible.get(id);visible.delete(id);
    }
    tileTimer=setTimeout(()=>{
      if(!dialog.open||!data)return;
      for(const [id,transform] of visible){
        const img=new Image();img.alt='';img.dataset.tile=id;img.style.transform=transform;
        img.referrerPolicy='strict-origin-when-cross-origin';
        img.onerror=()=>{
          if(!img.isConnected)return;
          el('street').checked=false;tiles.replaceChildren();el('attribution').hidden=true;
          status('Street tiles unavailable. The local stand chart is still active.');
        };
        img.src='https://tile.openstreetmap.org/'+id+'.png';tiles.append(img);
      }
    },240);
  }
  const planned=()=>data.stands.filter(s=>row(s.id)||reserved(s.id));
  const flights=()=>data.stands.filter(s=>s.owner==='player');
  let fullField=false;
  function fit(points){
    fullField=!Array.isArray(points);
    if(fullField)points=[...data.stands,...(el('strips').checked?data.references.flatMap(r=>r.ends):[])];
    if(!points.length)return;
    const xs=points.map(s=>s.x), ys=points.map(s=>s.y);
    const bounds=[Math.min(...xs),Math.max(...xs),Math.min(...ys),Math.max(...ys)];
    centre=[(bounds[0]+bounds[1])/2,(bounds[2]+bounds[3])/2];
    scale=Math.min(3,(chart.clientWidth-84)/Math.max(100,bounds[1]-bounds[0]),
                   (chart.clientHeight-86)/Math.max(100,bounds[3]-bounds[2]));
    draw();
  }
  // Aggregate free stands only at field scale. A bubble is a zoom control,
  // never a stand. Selection and exports always use the original DCS positions.
  let groups=[];
  const groupKey=document.createElement('span');
  groupKey.id='va-groups';
  groupKey.textContent='Free stands · zoom';
  dialog.querySelector('.va-legend').append(groupKey);
  function cluster(marks,w,h,runwayLabels) {
    groups=[];
    if(scale>=.85)return marks;
    const fixed=marks.filter(m=>m.priority>0);
    const loose=marks.filter(m=>!m.priority && m.x>=0 && m.x<=w && m.y>=0 && m.y<=h);
    const radius=Math.min(scale<.3?54:34,(w-84)/3,(h-86)/3);
    const buckets=[];
    for(const m of loose.sort((a,b)=>a.x-b.x||a.y-b.y)){
      const match=buckets.find(g=>Math.hypot(m.x-g.x,m.y-g.y)<radius);
      if(match)match.members.push(m);
      else buckets.push({x:m.x,y:m.y,members:[m]});
    }
    const singles=[],crowded=[];
    for(const {members} of buckets){
      if(members.length===1){singles.push(members[0]);continue;}
      const mean=key=>members.reduce((sum,m)=>sum+m[key],0)/members.length;
      const x=mean('x'),y=mean('y');
      // Preserve an unobstructed target around pilot, occupied and edited stands.
      const clear=(px,py)=>px>15&&px<w-15&&py>15&&py<h-15&&
        !runwayLabels.some(([rx,ry,rw,rh])=>px>rx-15&&px<rx+rw+15&&py>ry-15&&py<ry+rh+15)&&
        !fixed.some(m=>Math.hypot(px-m.x,py-m.y)<m.r+18)&&
        !groups.some(g=>Math.hypot(px-g.x,py-g.y)<33);
      const anchor=clear(x,y)?{x,y}:members.find(m=>clear(m.x,m.y));
      if(anchor)groups.push({x:anchor.x,y:anchor.y,points:members.map(m=>m.s)});
      else crowded.push(...members);
    }
    // Give obstructed buckets a second pass after all their neighbors exist.
    for(const m of crowded){
      let best,dist=radius;
      for(const g of groups){
        const d=Math.hypot(m.x-g.x,m.y-g.y);
        if(d<dist){best=g;dist=d;}
      }
      if(best)best.points.push(m.s);
      else singles.push(m);
    }
    return [...singles,...fixed];
  }
  function draw(){
    if(!dialog.open || !data) return;
    const w=chart.clientWidth,h=chart.clientHeight;
    if(w<=0||h<=0||!(scale>0))return;
    const x0=w/2-centre[0]*scale,y0=h/2-centre[1]*scale;
    const step=[5,10,20,50,100,200,500,1000,2000,5000].find(d=>d*scale>=46)||5000;
    el('scale').textContent=step+' m';
    el('scale').style.width=step*scale+'px';
    el('position').textContent='Field '+data.field+' · '+(w/scale/1000).toFixed(2)+' km';
    streets(w,h);
    const nodes=[],blocks=[];
    function node(tag,attrs,parent){
      const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
      for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);
      if(parent)parent.append(n);else nodes.push(n);
      return n;
    }
    for(let i=x0%(step*scale);i<w;i+=step*scale)node('path',{d:'M'+i+' 0V'+h,stroke:'var(--dim)',opacity:.15});
    for(let i=y0%(step*scale);i<h;i+=step*scale)node('path',{d:'M0 '+i+'H'+w,stroke:'var(--dim)',opacity:.15});
    const strips=el('strips').checked?data.references:[];
    for(const strip of strips){
      const [a,b]=strip.ends, dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)*scale,thick=Math.max(8,(strip.width||16)*scale);
      const g=node('g',{class:'va-runway',transform:'translate('+(x0+a.x*scale)+' '+(y0+a.y*scale)+') rotate('+Math.atan2(dy,dx)*180/Math.PI+')'});
      node('rect',{width:len,height:thick,y:-thick/2,fill:'#52666e',stroke:'#96a7ac','stroke-width':2},g);
      node('path',{d:'M0 0H'+len,'stroke-dasharray':'8 6',stroke:'white',opacity:.8},g);
    }
    // Parallel thresholds can be only a few pixels apart at field scale.
    // Move the text, never the reference line or its measured endpoints.
    for(const p of strips.flatMap(strip=>strip.ends)){
      const tx=x0+p.x*scale,ty=y0+p.y*scale;
      if(tx<0||tx>w||ty<0||ty>h)continue;
      const positions=[[tx,ty]];
      for(const distance of [6,12,18,24,32])positions.push(
        [tx,ty-distance],[tx,ty+distance],[tx-distance,ty],[tx+distance,ty]);
      const pos=positions.find(([x,y])=>x>16&&x<w-16&&y>10&&y<h-10&&
        !blocks.some(([a,b])=>Math.abs(a+15-x)<33&&Math.abs(b+9-y)<21));
      if(!pos)continue;
      const [cx,cy]=pos;
      node('path',{d:'M'+tx+' '+ty+'L'+cx+' '+cy,stroke:'#364c56','stroke-width':2});
      node('rect',{x:cx-15,y:cy-9,width:30,height:18,rx:3,fill:'#364c56'});
      node('text',{x:cx,y:cy+4,fill:'#fff','text-anchor':'middle','font-size':12}).textContent=p.name;
      blocks.push([cx-15,cy-9,30,18]);
    }
    let marks=[];
    for(const s of data.stands){
      const x=x0+s.x*scale,y=y0+s.y*scale;
      if(x< -50||y< -50||x>w+50||y>h+50)continue;
      const item=row(s.id), state=s.owner || (reserved(s.id)?'reserve':item?'added':'free');
      const ac=data.aircraft[item?.[1]||s.unit?.model];
      const angle=item?.[2]??s.unit?.heading??s.heading;
      const active=selected===s.id, priority=active?5:state==='player'?4:item?3:state==='reserve'?2:state==='free'?0:1;
      const r=Math.max(3,Math.min(9,8*scale))+(priority>=2?3:0);
      if(s.length&&s.width&&s.width*scale>10&&scale>=.6){
        const g=node('g',{'data-id':s.id,transform:'translate('+x+' '+y+') rotate('+s.heading+')'});
        const l=scale*s.length,b=scale*s.width;
        node('rect',{x:-b/2,y:-l/2,width:b,height:l,rx:s.shelter?b*.32:1,stroke:'var(--dim)',fill:'var(--panel)',
          'stroke-dasharray':s.surveyed?'':'4 3','stroke-opacity':.56,'fill-opacity':.45},g);
        if(b>16)node('path',{d:'M0 0V'+(-l*.4)+'m-4 5l4 -5l4 5',stroke:'var(--dim)',fill:'none'},g);
      }
      marks.push({s,x,y,r,item,state,ac,angle,active,priority});
    }
    marks=cluster(marks,w,h,blocks);
    marks.sort((a,b)=>a.priority-b.priority);
    el('groups').hidden=!groups.length;
    chart.setAttribute('aria-label','Interactive parking stands. Drag to pan or select a stand from the list.'+
      (groups.length?' Choose a numbered group to zoom in.':''));
    for(const [i,{x,y,points}] of groups.entries()){
      const g=node('g',{class:'va-group','data-group':i,transform:'translate('+x+' '+y+')',
        role:'button',tabindex:0,'aria-label':'Zoom to '+points.length+' free stands'});
      node('title',{},g).textContent=points.length+' free stands · zoom in';
      node('circle',{r:15,fill:'transparent'},g);
      node('circle',{r:12,fill:'var(--panel)',stroke:'currentColor','stroke-width':1.5,'stroke-dasharray':'4 2'},g);
      node('text',{y:4,'text-anchor':'middle','font-size':12,fill:'currentColor'},g).textContent=points.length;
      blocks.push([x-13,y-13,26,26]);
    }
    for(const {s,x,y,r,item,state,ac,angle,active} of marks){
      const g=node('g',{'data-id':s.id,transform:'translate('+x+' '+y+')',class:'va-'+state});
      node('title',{},g).textContent=label(s)+' · '+(item?.[1]||s.unit?.model||state);
      node('circle',{r:Math.max(r,Math.min(12,scale*12)),fill:'transparent'},g);
      const aircraft=ac&&(item||s.unit&&scale>.9);
      const outline=aircraft ? Math.max(r,Math.max(ac.length,ac.span)*scale*.54) : r;
      if(active){
        node('circle',{r:outline+4,fill:'none',stroke:'var(--panel)','stroke-width':4},g);
        node('circle',{r:outline+4,fill:'none',stroke:'var(--accent-small)','stroke-width':2},g);
      }
      if(aircraft){
        const length=Math.max(17,ac.length*scale),width=Math.max(15,ac.span*scale);
        node('path',{d:'M0 -11Q2 -10 2 -4L10 1V3L2 1L1 7L4 9V10L0 9L-4 10V9L-1 7L-2 1L-10 3V1L-2 -4Q-2 -10 0 -11Z',
          fill:'currentColor',stroke:'var(--panel)','stroke-width':.9,'vector-effect':'non-scaling-stroke',
          transform:'rotate('+angle+') scale('+width/20+' '+length/21+')'},g);
      }else if(state==='player'||state==='AI'){
        node('path',{d:state==='player'?'M0 -9L9 0L0 9L-9 0Z':'M0 -7L7 6H-7Z',fill:'currentColor',stroke:'var(--panel)','stroke-width':1.6},g);
      }else if(state==='reserve'){
        node('rect',{x:-r,y:-r,width:2*r,height:2*r,fill:'var(--panel)',stroke:'currentColor','stroke-width':2},g);
        node('path',{d:'M'+(-r)+' '+r+'L'+r+' '+(-r),stroke:'currentColor','stroke-width':2},g);
      }else{
        node('circle',{r,fill:'var(--panel)',stroke:state==='free'?'var(--dim)':'currentColor','stroke-width':1.4},g);
        if(state!=='free')node('text',{'text-anchor':'middle',y:r*.52,fill:'currentColor','font-size':r*1.6},g).textContent='×';
      }
      const pad=outline+(active?5:1);
      blocks.push([x-pad,y-pad,pad*2,pad*2]);
    }
    const free=(x,y,width)=>x>0&&x+width<w&&y>0&&y+19<h&&!blocks.some(([a,b,l,m])=>x<a+l+2&&x+width+2>a&&y<b+m+2&&y+20>b);
    for(const {s,x,y,r,item,state,active,ac} of marks.reverse()){
      if(!active&&state!=='player'&&scale<(item||state==='reserve' ? .4 : 1.1))continue;
      if(x<0||x>w||y<0||y>h)continue;
      const name=s.name&&s.name!=='None'?s.name:s.id;
      const prefix=state==='player'?'PILOT · ':state==='reserve'?'HOLD · ':item&&scale>=1.25?item[1]+' · ':'';
      const title=prefix+name;
      const width=title.length*7.4+12,offset=Math.max(r,(Math.max(ac?.length||0,ac?.span||0))*scale*.54)+(active?9:5);
      const xx=Math.min(w-width-4,Math.max(4,x-width/2));
      const options=[[xx,y-offset-19],[xx,y+offset],[x+offset,y-9],[x-offset-width,y-9]];
      let pos=options.find(([a,b])=>free(a,b,width));
      if(!pos&&(active||state==='player'||item&&scale>=.85)){
        for(let i=1;i<=5&&!pos;i++)pos=[[xx,y-offset-19-i*20],[xx,y+offset+i*20]].find(([a,b])=>free(a,b,width));
      }
      if(!pos)continue;
      const [a,b]=pos;
      blocks.push([a,b,width,19]);
      const g=node('g',{class:'va-badge'}), highlighted=active||state==='player';
      const color=state==='player'?'var(--a2a)':active?'var(--accent-small)':item?'var(--green-small)':
        state==='reserve'?'var(--strike)':'var(--text)';
      const dx=a+width/2-x,dy=b+9-y,ratio=Math.min(.94,(offset-4)/Math.hypot(dx,dy));
      node('path',{d:'M'+(x+ratio*dx)+' '+(y+ratio*dy)+'L'+(a+width/2)+' '+(b+9),stroke:color,opacity:.85},g);
      node('rect',{x:a,y:b,width,height:19,rx:4,stroke:highlighted?'var(--panel)':item?color:'var(--line)',
        fill:highlighted?color:'var(--panel)'},g);
      node('text',{x:a+width/2,y:b+13.5,'text-anchor':'middle',fill:highlighted?'var(--panel)':color,'font-size':12},g).textContent=title;
    }
    chart.replaceChildren(...nodes);
  }
  function zoom(factor,x=chart.clientWidth/2,y=chart.clientHeight/2){
    const next=Math.max(.01,Math.min(12,scale*factor));
    centre[0]+=(x-chart.clientWidth/2)*(1/scale-1/next);
    centre[1]+=(y-chart.clientHeight/2)*(1/scale-1/next);
    fullField=false; scale=next; draw();
  }
  chart.onwheel=e=>{e.preventDefault();const rect=chart.getBoundingClientRect();zoom(e.deltaY>0?.8:1.25,e.clientX-rect.left,e.clientY-rect.top);};
  chart.onkeydown=e=>{
    const group=groups[e.target.closest('g')?.dataset.group];
    if(!group||!['Enter',' '].includes(e.key))return;
    e.preventDefault();
    e.stopPropagation();  // Builder delegates role=button keys to HTMLElement.click().
    fit(group.points);
    el('fit').focus({preventScroll:true});
  };
  chart.onpointerdown=e=>{
    const target=e.target.closest('g')?.dataset;
    drag={x:e.clientX,y:e.clientY,centre:[...centre],key:target?.id,group:groups[target?.group]};
    chart.setPointerCapture(e.pointerId);
  };
  chart.onpointermove=e=>{
    if(!drag||Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5)return;
    fullField=false;
    centre=[drag.centre[0]-(e.clientX-drag.x)/scale,drag.centre[1]-(e.clientY-drag.y)/scale];draw();
  };
  chart.onpointerup=e=>{
    if(drag && Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5){
      if(drag.group)fit(drag.group.points);
      else if(drag.key)select(drag.key,scale<.65);
    }
    drag=null;
  };
  chart.onpointercancel=()=>{drag=null;};
  on('flight',()=>{
    const units=flights();if(!units.length)return;
    select(units[0].id);fit(units);
  });
  on('plan',()=>fit(planned()));
  el('strips').onchange=()=>fullField?fit():draw();
  el('street').onchange=()=>draw();
  on('in',()=>zoom(1.7)); on('out',()=>zoom(1/1.7)); on('fit',fit);
  new ResizeObserver(()=>{
    if(!data||!dialog.open||!chart.clientWidth)return;
    if(fullField)fit();else draw();
  }).observe(chart);
  function paints(value){
    const choices=data.aircraft[el('type').value]?.paints||[];
    el('paint').replaceChildren(...choices.map(p=>new Option(p,p)),new Option('DCS default',''));
    if(value!==undefined) el('paint').value=value;
  }
  function select(key,focus=false){
    selected=key;
    const s=stand(key), current=row(key);
    if(focus){fullField=false;centre=[s.x,s.y];scale=Math.max(scale,1.7);}
    el('flight').disabled=!flights().length;
    el('plan').disabled=!planned().length;
    const occupant=s.unit ? [s.unit.model,s.unit.name].join(' · ') : (current?.[1]||s.owner||(reserved(key)?'Reserved':'Free'));
    const bearing=current?.[2]??s.unit?.heading??s.heading;
    const source=current?.[2]!=null?'manual':s.unit?.heading!=null?'mission':s.surveyed?'surveyed':'estimated';
    el('selection').textContent='Stand '+label(s)+' · '+occupant+' · '+bearing.toFixed(1)+'° '+source+
      (s.length&&s.width?' · '+Math.round(s.length)+' × '+Math.round(s.width)+' m':'')+(s.shelter?' · shelter':'');
    el('stand').value=key;
    for(const o of el('type').options){
      const ac=data.aircraft[o.value];
      o.textContent=ac.label+' · '+o.value+(s.owner||s.fits.includes(o.value)?'':' (no fit here)');
    }
    if(current && data.aircraft[current[1]])el('type').value=current[1];
    paints(current?.[3]);
    el('angle').value=current?.[2]??'';
    el('angle').placeholder=s.heading.toFixed(1)+'° · '+(s.surveyed?'surveyed':'estimated');
    el('state').textContent=label(s)+' · '+(s.owner||(reserved(key)?'Reserved':current?.[1]||'Free'));
    el('add').textContent=current?'Update':'Place aircraft';
    el('add').disabled=!!s.owner || reserved(key);
    el('reserve').disabled=!!s.owner || !!current;
    el('reserve').textContent=reserved(key)?'Release':'Reserve';
    el('remove').disabled=!current;
    el('estimate').checked=plan.estimate;
    el('undo').disabled=!history.length;
    el('count').textContent=plan.items.length+' planned · '+plan.reserve.length+' reserved';
    const why=check();
    status(why || (s.owner ? 'This stand is unavailable. Choose a free stand to add an aircraft.' : 'Choose a stand to place or reserve. Numbered groups zoom in.'));
    el('apply').disabled=!!why;
    draw();
  }
  el('stand').onchange=()=>select(el('stand').value,true);
  el('type').onchange=()=>paints();
  function rotate(delta){
    const input=el('angle');
    input.value=+(((input.value===''?stand(selected).heading:+input.value)+delta+360)%360).toFixed(2)%360;
  }
  on('left',()=>rotate(-15)); on('right',()=>rotate(15)); on('reset',()=>{el('angle').value='';});
  on('add',()=>{
    const angle=el('angle'), item=[selected,el('type').value,angle.value===''?null:+angle.value,el('paint').value];
    if(angle.validity.badInput)return status('Enter a valid angle.');
    const others=plan.items.filter(r=>r[0]!==selected);
    if(others.length>=64)return status('64 aircraft already planned.');
    const why=conflict(item,others); if(why)return status(why);
    remember(); plan.items=[...others,item]; select(selected);
  });
  on('remove',()=>{remember();plan.items=plan.items.filter(r=>r[0]!==selected);select(selected);});
  on('reserve',()=>{remember();plan.reserve=reserved(selected)?plan.reserve.filter(k=>k!==selected):[...plan.reserve,selected];select(selected);});
  el('estimate').onchange=()=>{remember();plan.estimate=el('estimate').checked; select(selected);};
  on('fill',()=>{
    const n=+el('qty').value;
    if(!Number.isInteger(n)||n<1||n>64)return status('Enter a quantity from 1 to 64.');
    remember();
    const origin=stand(selected), dist=s=>Math.hypot(s.x-origin.x,s.y-origin.y);
    let placed=0;
    for(const s of [...data.stands].sort((a,b)=>Number(b.surveyed)-Number(a.surveyed)||dist(a)-dist(b))){
      if(placed===n||plan.items.length===64)break;
      const item=[s.id,el('type').value,null,el('paint').value];
      if(s.owner||row(s.id)||conflict(item,plan.items))continue;
      plan.items.push(item);placed++;
    }
    if(placed){
      fullField=false;
      const added=plan.items.slice(-placed).map(item=>stand(item[0]));
      const xs=added.map(s=>s.x), ys=added.map(s=>s.y);
      centre=[(Math.min(...xs)+Math.max(...xs))/2,(Math.min(...ys)+Math.max(...ys))/2];
      scale=Math.min(3,(chart.clientWidth-65)/Math.max(1,Math.max(...xs)-Math.min(...xs)),
                     (chart.clientHeight-65)/Math.max(1,Math.max(...ys)-Math.min(...ys)));
      select(added[0].id);
    } else select(selected);
    status(placed+' of '+n+' placed. '+(placed<n?'Check stand size, clearance, reservations and heading coverage.':''));
  });
  on('undo',()=>{if(history.length){plan=history.pop();select(selected);}});
  on('clear',()=>{remember();plan.items=[];plan.reserve=[];select(selected);});
  on('save',()=>{
    if(check())return status(check());
    try{localStorage.setItem(storageKey(),JSON.stringify(plan));status('Layout saved in this browser.');}
    catch{status('Browser storage is unavailable.');}
  });
  on('load',()=>{
    const old=plan;
    try{
      const saved=JSON.parse(localStorage.getItem(storageKey()));
      if(!saved)return status('No layout saved for this field, era and country.');
      plan={...old,items:saved.items,reserve:saved.reserve,estimate:saved.estimate};
      if(plan.items.length>64||plan.reserve.length>500||check()){plan=old;return status('Saved layout conflicts with this mission. Current plan unchanged.');}
      history.push(old);select(selected);fit();
    } catch{plan=old;status('Could not load this layout.');}
  });
  async function request(url, init, signal){
    const response=await fetch(url,{...init,signal});
    if(!response.ok){
      const error=await response.json().catch(()=>({}));
      throw Error(typeof error.detail==='string'?error.detail:'Could not prepare the mission. Check settings and retry.');
    }
    return response;
  }
  async function upload(file, opts, signal){
    return (await request('/api/mission-layers',{method:'POST',body:file,
      headers:{'Content-Type':'application/octet-stream','X-Mission-Layers':JSON.stringify(opts)}},signal)).json();
  }
  async function open(load, initial, callback, estimate=false){
    const task=pending=new AbortController();
    data=null; done=callback; history=[]; drag=null;
    el('title').textContent='Stand plan';
    el('body').hidden=el('apply').hidden=true;
    status('Checking the mission, parking and existing aircraft…');
    dialog.showModal();
    try{
      const info=await load(task.signal);
      if(task!==pending)return;
      data=info;
      const {map,field,name,country,era,stands,aircraft}=info;
      plan=initial?structuredClone(initial):{map,field,name,country,era,estimate,items:[],reserve:[]};
      el('title').textContent=name+' · '+era.toUpperCase();
      el('street').checked=false;
      el('strips').disabled=!data.references.length;
      el('strips').checked=!!data.references.length;
      el('context').textContent=stands.length+' fixed-wing stands · '+stands.filter(s=>s.surveyed).length+
        ' surveyed. '+(info.references.length?'Runways · OurAirports, modern reference only. ':'No matched runway geometry. ')+
        'Stand boxes show parking limits. Check pavement in DCS. Street map uses OpenStreetMap tiles.';
      el('body').hidden=el('apply').hidden=false;
      el('stand').replaceChildren(...stands.map(s=>new Option(label(s)+(s.owner?' · '+s.owner:''),s.id)));
      el('type').replaceChildren(...Object.entries(aircraft).sort((a,b)=>a[1].label.localeCompare(b[1].label))
        .map(([id,ac])=>new Option(ac.label+' · '+id,id)));
      const first=stands.find(s=>!s.owner && s.surveyed)||stands.find(s=>!s.owner)||stands[0];
      const preferred=info.preferred.find(id=>first.fits.includes(id))||first.fits[0];
      if(preferred)el('type').value=preferred;
      fit(); select(stand(plan.items[0]?.[0])?.id||first.id,!!plan.items.length);
      if(!first.fits.length)status('No stands available for new aircraft at this field.');
    }catch(e){ if(task===pending)status(e.message); }
  }
  on('close',()=>dialog.close());
  dialog.onclose=()=>{pending?.abort();pending=null;data=null;done=null;clearTimeout(tileTimer);tiles.replaceChildren();};
  on('apply',()=>{
    if(check())return status(check());
    done(structuredClone(plan)); dialog.close();
  });
  function sync(state){
    builderState=state;
    const field=document.getElementById('home').value;
    const side=document.getElementById('coalition').value;
    const active=state.engineSettings?.visual_airfield;
    if(active&&(active.name!==field||active.map!==state.map||active.era!==state.era||!active.country.startsWith(side+'-')))
      delete state.engineSettings.visual_airfield;
    const current=state.engineSettings?.visual_airfield;
    el('discard').hidden=!current;
    el('builder').disabled=!field||field==='CARRIER';
    el('summary').textContent=current?title(current)+' · replaces automatic dressing here.':
      el('builder').disabled?'Choose a land airfield in Flight.':'Plan stands at '+field+'. A custom plan replaces automatic dressing here.';
  }
  function applyBuilder(value){
    builderState.engineSettings ||= {};
    if(value)builderState.engineSettings.visual_airfield=value;
    else delete builderState.engineSettings.visual_airfield;
    sum();
  }
  on('discard',()=>applyBuilder(null));
  on('builder',()=>{
    const rc=recipe(), initial=rc.visual_airfield;
    delete rc.visual_airfield;
    open(async signal=>{
      const reply=await request('/api/visual-airfield',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(rc)},signal);
      return reply.json();
    },initial,applyBuilder);
  });
  return {sync,title,openUpload:(file,opts,initial,callback)=>
    open(signal=>upload(file,{...opts,layout:true},signal),initial,callback,opts.estimate)};
})();
