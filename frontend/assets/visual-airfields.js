// Stand coordinates are DCS metres. The server rechecks the final mission before export.
window.visualAirfields = (() => {
  const dialog = document.getElementById('va'), el = key => document.getElementById('va-'+key);
  const chart=el('map'), status=text=>{el('status').textContent=text;};
  const on=(name,fn)=>{el(name).onclick=fn;};
  let data, plan, selected, done, pending, history, scale, centre, drag, builderState;
  const standsById=new Map();
  const stand=id=>standsById.get(id);
  const row=id=>plan.items.find(item=>item[0]===id);
  const reserved=id=>plan.reserve.includes(id);
  const storageKey=()=>['ss-airfield-1',plan.map,plan.field,plan.era,plan.country].join('/');
  const layoutKey=()=>{
    const name=el('layout-name').value.trim();
    return storageKey()+(name?'/'+encodeURIComponent(name):'');
  };
  function layoutNames(){
    const options=el('layout-names');
    options.replaceChildren();
    try{
      const prefix=storageKey()+'/';
      for(const key of Object.keys(localStorage).filter(k=>k.startsWith(prefix)).sort()){
        const name=decodeURIComponent(key.slice(prefix.length));
        options.append(new Option(name,name));
      }
    }catch{/* The explicit save/load actions report unavailable storage. */}
  }
  let undoFuture, editRun, uploadMode, moving, initialPlan;
  const drafts=new Map();
  const labels=new Map();
  const keyOf=p=>[p.map,p.field,p.era,p.country].join('/');
  const label=s=>s.name && s.name!=='None' ?
    s.name+(labels.get(s.name)>1?' · ID '+s.id.replace(/^x/,''):'') : s.id;
  const title=p=>p.name+' · '+p.items.length+' aircraft · '+p.reserve.length+' reserved';
  const bearing=n=>n.toFixed(1)+'°';
  const displayType=type=>type.replace(/_(50|hornet)$/,'').replaceAll('_','-');
  const remember=()=>{
    history.push(structuredClone(plan));
    if(history.length>32)history.shift();
    undoFuture=[]; editRun=false;
  };
  function conflict([key,type,angle,paint],others) {
    const s=stand(key), ac=data.aircraft[type];
    if(!s||!ac)return 'Stand or aircraft unavailable. Review the layout.';
    if(s.owner)return 'Stand '+label(s)+' · '+(s.unit?.name||s.owner)+'. Existing position protected.';
    if(reserved(key))return 'Kept clear. Release this stand to add scenery.';
    if(!s.fits.includes(type)){
      if(s.width && s.width<ac.span)return type+' needs '+ac.span.toFixed(1)+' m of width. Stand '+label(s)+' has '+s.width.toFixed(1)+' m.';
      if(s.length && s.length<ac.length)return type+' is too long for stand '+label(s)+'.';
      return 'Insufficient clearance for '+type+' at '+label(s)+'.';
    }
    if(paint && !ac.paints.includes(paint))return 'Select an available livery.';
    if(angle===null && !s.surveyed && !plan.estimate)return 'Set a heading or allow estimates.';
    if(angle!==null && !(Number.isFinite(angle) && angle>=0 && angle<360))return 'Enter a heading from 0 to below 360°.';
    for(const [other,model] of others){
      const t=stand(other);
      if(!t || !data.aircraft[model])return 'Review the saved layout.';
      if(Math.hypot(t.x-s.x,t.y-s.y)<ac.radius+data.aircraft[model].radius)
        return 'Insufficient clearance from '+label(t)+'.';
    }
    return '';
  }
  function check(){
    for(const key of plan.reserve)if(!stand(key)||stand(key).owner)return 'Release unavailable stand '+(stand(key)?label(stand(key)):key)+'.';
    for(const [i,item] of plan.items.entries()){
      const why=conflict(item,plan.items.slice(0,i));
      if(why)return why;
    }
    return '';
  }
  function controls(){
    const a=el('angle');
    return [selected,el('type').value,a.validity.badInput?NaN:a.value===''?null:a.valueAsNumber,el('paint').value];
  }
  function eligible(s){
    const type=el('type').value;
    return !s.owner&&!row(s.id)&&!reserved(s.id)&&
      !conflict([s.id,type,null,''],plan.items.filter(i=>i[0]!==moving));
  }
  function draftItem(){
    const item=controls();
    if(!selected||row(selected)||moving||conflict(item,plan.items))return null;
    return item;
  }
  function overhang([key,type,angle]){
    const s=stand(key),ac=data.aircraft[type];
    if(!s||!ac||angle===null||!s.width||!s.length)return false;
    const a=(angle-s.heading)*Math.PI/180,c=Math.abs(Math.cos(a)),d=Math.abs(Math.sin(a));
    return ac.length*c+ac.span*d>s.length+.01 || ac.span*c+ac.length*d>s.width+.01;
  }
  function describe(item){
    const [key,type,angle,paint]=item,s=stand(key);
    if(!s)return 'Unknown stand '+key;
    return label(s)+' · '+displayType(type)+' · '+(paint||'DCS default')+' · '+bearing(angle??s.heading)+
      (angle!==null?' manual':s.surveyed?' surveyed':' estimated')+(overhang(item)?' · Check stand limits':'');
  }
  // Keep display-only information outside the portable recipe.
  const manifests=new WeakMap();
  function manifest(host,value,lines){
    host.replaceChildren();host.hidden=!value;
    if(!value)return;
    const rows=lines||manifests.get(value)||[
      ...value.items.map(([k,t,a,p])=>k+' · '+t+' · '+(p||'DCS default')+' · '+(a===null?'stand heading':bearing(a))),
      ...value.reserve.map(k=>k+' · Keep clear')];
    const list=document.createElement('ul');
    for(const line of rows){
      const li=document.createElement('li');li.textContent=line;list.append(li);
    }
    const box=document.createElement('details'),summary=document.createElement('summary');
    box.open=rows.length<=3;
    summary.textContent='Review '+value.name+' · '+rows.length+' stand'+(rows.length===1?'':'s');
    box.append(summary,list);host.append(box);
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
  function focusStand(s){
    fullField=false;
    centre=[s.x,s.y];
    // Keep the complete rotated box and part of the adjacent ramp in view.
    const diagonal=Math.hypot(s.width||30,s.length||40);
    scale=Math.min(6,Math.min(chart.clientWidth,chart.clientHeight)*.58/diagonal);
  }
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
  groupKey.textContent='Suitable stands · zoom';
  dialog.querySelector('.va-legend').append(groupKey);
  // Normalized top views facing grid north. The aircraft catalog supplies
  // wingspan and length separately, so a rotation never distorts the footprint.
  const outlines={
    phantom:'M0 -50Q5 -49 7 -24L13 -21 15 -12 47 10 50 19 12 12 9 30 26 43 26 48 6 42 5 49 1 49 0 50',
    bomber:'M0 -50Q3 -49 3 -38L4 -24 49 13 50 19 3 -5 3 28 16 42 16 47 2 39 0 50M16 -20h5v15h-5ZM31 -7h5v13h-5Z',
    jet:'M0 -50Q5 -45 6 -20L9 -8 47 15 50 21 10 10 6 31 21 43 22 49 4 44 3 49 0 50'
  };
  function silhouette(node,parent,model,ac,angle,pixelsPerMetre=scale){
    const d=/^F-4E/.test(model)?outlines.phantom:model==='B-52H'?outlines.bomber:outlines.jet;
    const g=node('g',{class:'va-silhouette',transform:'rotate('+angle+') scale('+
      ac.span*pixelsPerMetre/100+' '+ac.length*pixelsPerMetre/100+')',fill:'currentColor','fill-rule':'nonzero'},parent);
    for(const sign of [1,-1])node('path',{d,transform:'scale('+sign+' 1)'},g);
    node('path',{d:'M0 -33V-15',stroke:'var(--panel)','stroke-width':2,'stroke-linecap':'round'},g);
  }
  function cluster(marks,w,h,runwayLabels) {
    groups=[];
    if(scale>=.85)return marks;
    const fixed=marks.filter(m=>m.priority>0 && m.state!=='unsuitable');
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
    return [...singles,...fixed,...marks.filter(m=>m.state==='unsuitable')];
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
    const draft=selected&&stand(selected)?draftItem():null;
    let marks=[];
    for(const s of data.stands){
      const x=x0+s.x*scale,y=y0+s.y*scale;
      if(x< -50||y< -50||x>w+50||y>h+50)continue;
      const active=selected===s.id, placed=row(s.id);
      const item=active && draft?.[0]===s.id ? draft : placed;
      const state=s.owner || (reserved(s.id)?'reserve':placed?'added':eligible(s)?'free':'unsuitable');
      const ac=data.aircraft[item?.[1]||s.unit?.model];
      const angle=item?.[2]??s.unit?.heading??s.heading;
      const priority=active?5:state==='player'?4:item?3:state==='reserve'?2:state==='free'?0:1;
      const r=Math.max(3,Math.min(9,8*scale))+(priority>=2?3:0);
      if(s.length&&s.width&&s.width*scale>10&&scale>=.6){
        const g=node('g',{'data-id':s.id,transform:'translate('+x+' '+y+') rotate('+s.heading+')'});
        const l=scale*s.length,b=scale*s.width;
        node('rect',{x:-b/2,y:-l/2,width:b,height:l,rx:s.shelter?b*.32:1,
          stroke:active?'var(--accent-small)':'var(--dim)',fill:'var(--panel)',
          'stroke-dasharray':s.surveyed?'':'4 3','stroke-opacity':active?1:.56,'fill-opacity':active ? .8 : .45},g);
        if(b>16)node('path',{d:'M0 0V'+(-l*.4)+'m-4 5l4 -5l4 5',stroke:'var(--dim)',fill:'none'},g);
      }
      marks.push({s,x,y,r,item,state,ac,angle,active,priority});
    }
    marks=cluster(marks,w,h,blocks);
    const layer=m=>m.state==='unsuitable'&&!m.active?-1:m.priority;
    marks.sort((a,b)=>layer(a)-layer(b));
    el('groups').hidden=!groups.length;
    chart.setAttribute('aria-label','Parking chart. Choose a stand here or from the stand list. Drag the background to pan or drag a planned aircraft to move it.'+
      (groups.length?' Numbered groups count compatible stands. Choose one to zoom in.':''));
    for(const [i,{x,y,points}] of groups.entries()){
      const g=node('g',{class:'va-group','data-group':i,transform:'translate('+x+' '+y+')',
        role:'button',tabindex:0,'aria-label':'Zoom to '+points.length+' suitable stands'});
      node('title',{},g).textContent=points.length+' suitable stands · zoom in';
      node('circle',{r:15,fill:'transparent'},g);
      node('circle',{r:12,fill:'var(--panel)',stroke:'currentColor','stroke-width':1.5,'stroke-dasharray':'4 2'},g);
      node('text',{y:4,'text-anchor':'middle','font-size':12,fill:'currentColor'},g).textContent=points.length;
      blocks.push([x-13,y-13,26,26]);
    }
    for(const {s,x,y,r,item,state,ac,angle,active} of marks){
      const g=node('g',{'data-id':s.id,transform:'translate('+x+' '+y+')',class:'va-'+state});
      const model=item?.[1]||s.unit?.model;
      let note=model||state;
      if(state==='unsuitable'){
        note=!s.fits.includes(el('type').value)?'Insufficient space for this aircraft':
          !s.surveyed&&!plan.estimate?'Set a heading or allow estimates':'Check clearance from planned aircraft';
        g.setAttribute('color','var(--dim)');
        // At field scale let suitable clusters win over muted stand dots.
        if(!active&&scale<.85){
          const underCluster=groups.some(group=>Math.hypot(group.x-x,group.y-y)<18);
          if(underCluster)g.setAttribute('visibility','hidden');
          g.setAttribute('opacity',.5);
        }
      }else if(state==='free'){
        g.setAttribute('color','var(--accent-small)');
        note=item?'Preview · '+model:'Suitable for '+el('type').value;
      }else if(state==='added')note+=' · Drag to move';
      node('title',{},g).textContent=label(s)+' · '+note;
      node('circle',{r:Math.max(r,Math.min(12,scale*12)),fill:'transparent'},g);
      const aircraft=ac&&(item||s.unit&&scale>.9)&&Math.max(ac.length,ac.span)*scale>=12;
      const outline=aircraft ? Math.max(r,Math.max(ac.length,ac.span)*scale*.54) : r;
      if(active){
        node('circle',{r:outline+4,fill:'none',stroke:'var(--panel)','stroke-width':4},g);
        node('circle',{r:outline+4,fill:'none',stroke:'var(--accent-small)','stroke-width':2},g);
      }
      if(aircraft){
        silhouette(node,g,model,ac,angle);
      }else if(state==='player'||state==='AI'){
        node('path',{d:state==='player'?'M0 -9L9 0L0 9L-9 0Z':'M0 -7L7 6H-7Z',fill:'currentColor',stroke:'var(--panel)','stroke-width':1.6},g);
      }else if(state==='reserve'){
        node('rect',{x:-r,y:-r,width:2*r,height:2*r,fill:'var(--panel)',stroke:'currentColor','stroke-width':2},g);
        node('path',{d:'M'+(-r)+' '+r+'L'+r+' '+(-r),stroke:'currentColor','stroke-width':2},g);
      }else if(state==='unsuitable'){
        node('path',{d:'M'+(-r)+' 0H'+r,stroke:'currentColor','stroke-width':2},g);
      }else if(state==='added'){
        node('path',{d:'M0 -9L7 6L0 3L-7 6Z',transform:'rotate('+angle+')',fill:'currentColor',stroke:'var(--panel)'},g);
      }else{
        node('circle',{r,fill:'var(--panel)',stroke:'currentColor','stroke-width':1.4},g);
        if(state!=='free')node('path',{d:'M-4 -4L4 4M4 -4L-4 4',stroke:'currentColor','stroke-width':1.5},g);
      }
      const pad=outline+(active?5:1);
      blocks.push([x-pad,y-pad,pad*2,pad*2]);
    }
    const free=(x,y,width)=>x>0&&x+width<w&&y>0&&y+19<h&&!blocks.some(([a,b,l,m])=>x<a+l+2&&x+width+2>a&&y<b+m+2&&y+20>b);
    for(const {s,x,y,r,item,state,active,ac} of marks.reverse()){
      if(!active&&state==='unsuitable'&&scale<1.5)continue;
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
  chart.onwheel=e=>{e.preventDefault();if(drag)return;const rect=chart.getBoundingClientRect();zoom(e.deltaY>0?.8:1.25,e.clientX-rect.left,e.clientY-rect.top);};
  chart.onkeydown=e=>{
    const group=groups[e.target.closest('g')?.dataset.group];
    if(!group||!['Enter',' '].includes(e.key))return;
    e.preventDefault();
    e.stopPropagation();  // Builder delegates role=button keys to HTMLElement.click().
    fit(group.points);
    el('fit').focus({preventScroll:true});
  };
  chart.onpointerdown=e=>{
    if(drag||!e.isPrimary||e.button!==0)return;
    const target=e.target.closest('g[data-id],g[data-group]')?.dataset;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,centre:[...centre],key:target?.id,
          group:groups[target?.group],item:target?.id&&row(target.id)};
    chart.setPointerCapture(e.pointerId);
  };
  function dropTarget(e){
    // Pointer capture keeps our move/cancel events on the chart. Hit-test the
    // visible stand underneath, never an unseen stand in a numbered cluster.
    const mark=document.elementFromPoint(e.clientX,e.clientY)?.closest('g[data-id]');
    return mark && chart.contains(mark) ? stand(mark.dataset.id) : null;
  }
  function showMove(e){
    const [key,type,manual,paint]=drag.item;
    if(!drag.preview){
      const source=[...chart.querySelectorAll('.va-added')].find(g=>g.dataset.id===key);
      if(!source)return;
      drag.preview=source.cloneNode(true);
      drag.preview.removeAttribute('class');
      drag.preview.removeAttribute('data-id');
      drag.preview.setAttribute('pointer-events','none');
      drag.preview.setAttribute('aria-hidden','true');
      drag.preview.setAttribute('opacity',.78);
      chart.append(drag.preview);
    }
    const target=dropTarget(e);
    const bounds=chart.getBoundingClientRect();
    let x=e.clientX-bounds.left,y=e.clientY-bounds.top;
    let message='Drop on an individual stand. Zoom in for more detail.', valid=false;
    if(target && target.id!==key){
      const issue=row(target.id)?'Stand already in plan.':
        conflict([target.id,type,manual,paint],plan.items.filter(item=>item[0]!==key));
      valid=!issue;
      message=issue||'Move '+type+' to '+label(target)+'.';
      if(valid){
        x=chart.clientWidth/2+(target.x-centre[0])*scale;
        y=chart.clientHeight/2+(target.y-centre[1])*scale;
      }
    }
    drag.preview.setAttribute('transform','translate('+x+' '+y+')');
    drag.preview.setAttribute('color',valid?'var(--green-small)':'var(--strike)');
    const outline=drag.preview.querySelector('.va-silhouette');
    if(outline){
      const angle=manual??(valid?target:stand(key)).heading;
      outline.setAttribute('transform',outline.getAttribute('transform').replace(/^rotate\([^)]+\)/,'rotate('+angle+')'));
    }
    if(message!==drag.message){drag.message=message;status(message);}
  }
  chart.onpointermove=e=>{
    if(drag?.id!==e.pointerId||!drag.moved&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5)return;
    drag.moved=true;
    if(drag.item)return showMove(e);
    fullField=false;
    centre=[drag.centre[0]-(e.clientX-drag.x)/scale,drag.centre[1]-(e.clientY-drag.y)/scale];draw();
  };
  chart.onpointerup=e=>{
    if(drag?.id!==e.pointerId)return;
    const {moved,item,key,group,preview}=drag;
    drag=null;
    preview?.remove();
    if(!moved){
      if(group)fit(group.points);
      else if(key)select(key,scale<1.3);
    }else if(item){
      const target=dropTarget(e);
      if(target&&target.id!==key)moveItem(key,target.id);
      else status('Aircraft unchanged. Drop on an individual stand or use Move.');
    }
  };
  chart.onpointercancel=chart.onlostpointercapture=e=>{
    if(drag?.id!==e.pointerId)return;
    drag.preview?.remove();
    if(drag.item&&drag.moved)status('Move cancelled. Aircraft unchanged.');
    drag=null;
  };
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
    if(value===''||choices.includes(value))el('paint').value=value;
  }
  function nearest(stands,origin){
    const distance=s=>Math.hypot(s.x-origin.x,s.y-origin.y);
    return stands.slice().sort((a,b)=>distance(a)-distance(b));
  }
  function standChoices(){
    const groups=['Suitable stands','In this plan','Other stands'].map(text=>{
      const g=document.createElement('optgroup');g.label=text;return g;
    });
    let free=0,valid=0;
    for(const s of data.stands){
      const item=row(s.id),hold=reserved(s.id),ok=eligible(s);
      if(!s.owner&&!item&&!hold)free++;
      if(ok)valid++;
      const note=item?displayType(item[1])+' · planned':hold?'Keep clear':s.unit?.name||s.owner||
        (!s.fits.includes(el('type').value)?'No fit':!s.surveyed&&!plan.estimate?'Set heading':!ok?'Clearance':bearing(s.heading));
      groups[ok?0:item||hold?1:2].append(new Option(label(s)+' · '+note,s.id));
    }
    el('stand').replaceChildren(...groups.filter(g=>g.childElementCount));
    el('stand').value=selected;
    el('fits').textContent=valid+' of '+free+' free stands fit '+displayType(el('type').value)+
      (plan.estimate?'':data.stands.some(s=>!s.surveyed)?' with surveyed headings':'');
    el('nearest').disabled=!valid;
    el('fits').classList.toggle('va-warning',!valid);
  }
  function select(key,focus=false){
    if(moving && key!==moving)return moveItem(moving,key);
    const s=stand(key);
    if(!s)return;
    const current=row(key),lastPaint=el('paint').value;
    selected=key;editRun=false;
    if(focus)focusStand(s);
    if(current && data.aircraft[current[1]])el('type').value=current[1];
    paints(current?current[3]:lastPaint);
    el('angle').value=current?.[2]??'';
    el('angle').placeholder=bearing(s.heading);
    el('estimate').checked=plan.estimate;
    refresh();
  }
  function refresh(){
    const s=stand(selected),current=row(selected),input=controls();
    const why=conflict(input,plan.items.filter(i=>i[0]!==selected));
    const problem=check(),hold=reserved(selected),count=plan.items.length;
    const occupant=s.unit?[s.unit.model,s.unit.name,s.unit.livery].filter(Boolean).join(' · '):s.owner||(hold?'Keep clear':current?displayType(current[1])+' · in plan':'Free');
    const angle=s.unit?.heading??(Number.isFinite(input[2])?input[2]:s.heading);
    const source=s.unit?.heading!=null?'mission':input[2]!=null?'manual':s.surveyed?'surveyed':'estimated';
    el('selection').textContent='Stand '+label(s)+' · '+occupant+' · '+bearing(angle)+' '+source+
      (s.length&&s.width?' · '+s.length.toFixed(1)+' × '+s.width.toFixed(1)+' m':'')+(s.shelter?' · shelter':'');
    el('flight').disabled=!flights().length;
    el('plan').disabled=!planned().length;
    el('count').textContent=count+' planned · '+plan.reserve.length+' reserved';
    el('undo').disabled=!history.length; el('redo').disabled=!undoFuture.length;
    el('clear').disabled=!count&&!plan.reserve.length;
    el('reserve').disabled=(!hold&&!!s.owner)||!!current;
    el('reserve').hidden=!!current;
    el('reserve').textContent=hold?'Release':'Keep clear';
    el('remove').disabled=!current;
    el('move').hidden=el('copy').hidden=!current;
    el('move').textContent=moving?'Cancel move':'Move';
    el('add').textContent=current?'Zoom to aircraft': 'Add '+displayType(input[1])+' at '+label(s);
    el('add').disabled=current?!!why:!!why||count>=64;
    el('apply').disabled=!!(problem||moving||current&&why||!count&&(uploadMode||!plan.reserve.length));
    for(const id of ['type','angle','paint','left','right','reset','estimate','copy','remove','flight','load']){
      el(id).disabled=!!moving||(id==='flight'&&!flights().length);
    }
    el('apply').textContent=count?'Use '+count+' parked aircraft':plan.reserve.length&&!uploadMode?'Use exclusions only':'Apply plan';
    el('save').disabled=!!(problem||current&&why||moving||!planned().length);
    el('state').textContent=why||overhang(input)&&('May extend beyond the stand. Restore '+bearing(s.heading)+' or check clearance.')||
      (current?'Changes update the plan immediately.':source==='estimated'?'Estimated direction. Verify in Mission Editor.':'Ready to place · '+bearing(angle)+' '+source);
    el('state').classList.toggle('va-warning',!!why||overhang(input));
    standChoices();previewFill();
    const lines=[...plan.items.map(describe),...plan.reserve.map(k=>(stand(k)?label(stand(k)):k)+' · Keep clear')];
    manifest(el('review'),lines.length?plan:null,lines);
    const warning=plan.items.filter(overhang).length;
    status(problem||moving&&'Select a free destination on the chart or in the stand list.'||
      current&&why||warning&&((warning===1?'One aircraft may extend beyond its stand.':warning+' aircraft may extend beyond their stands.')+' Check clearance.')||
      (uploadMode?count?'Your original mission and flight starts stay unchanged.':'Add an aircraft to create a copy. Existing flights are protected.':
       planned().length?'Replaces automatic aircraft, equipment and infrastructure at '+plan.name+'.':'Your flight starts are set in Flight. Add parked scenery here.'));
    el('remove').hidden=!current;
    draw();
  }
  function edit(coalesce=false){
    const current=row(selected),item=controls();
    if(current&&!conflict(item,plan.items.filter(i=>i[0]!==selected))){
      if(!editRun||!coalesce)remember();
      editRun=coalesce;
      plan.items[plan.items.indexOf(current)]=item;
    }
    refresh();
  }
  el('stand').onchange=()=>select(el('stand').value,true);
  el('type').onchange=()=>{
    paints();
    const compatible=data.stands.filter(eligible);
    if(!row(selected)&&!eligible(stand(selected))&&compatible.length)
      return select(nearest(compatible,stand(selected))[0].id,true);
    edit();
  };
  el('paint').onchange=()=>edit();
  el('angle').oninput=()=>edit(true);
  el('angle').onblur=()=>{editRun=false;};
  function rotate(delta){
    const a=el('angle');
    a.value=delta===0?'':+(((a.value===''?stand(selected).heading:+a.value)+delta+360)%360).toFixed(2)%360;
    edit();
  }
  on('left',()=>rotate(-15));on('right',()=>rotate(15));on('reset',()=>rotate(0));
  on('nearest',()=>{
    const options=nearest(data.stands.filter(eligible),stand(selected));
    const next=options.find(s=>s.id!==selected)||options[0];
    if(next)select(next.id,true);
  });
  on('add',()=>{
    if(row(selected))return select(selected,true);
    const item=controls(), why=conflict(item,plan.items);
    if(why||plan.items.length>=64)return status(why||'64 aircraft already planned.');
    remember();plan.items.push(item);select(selected,true);
  });
  function moveItem(fromId,toId,copy=false){
    const old=row(fromId);
    if(!old||fromId===toId)return;
    const item=[toId,...old.slice(1)];
    const why=row(toId)?'Already in this plan.':conflict(item,plan.items.filter(i=>copy||i[0]!==fromId));
    if(why||copy&&plan.items.length>=64){
      el('stand').value=selected;
      return status(why||'64 aircraft already planned.');
    }
    remember();moving=null;
    if(copy)plan.items.push(item);
    else plan.items[plan.items.indexOf(old)]=item;
    select(toId,true);
    status((copy?'Copied':'Moved')+' '+old[1]+' to '+label(stand(toId))+'.');
  }
  on('move',()=>{moving=moving?null:selected;refresh();if(moving)el('stand').focus({preventScroll:true});});
  on('copy',()=>{
    const old=row(selected);
    const target=nearest(data.stands,stand(selected)).find(s=>!row(s.id)&&!conflict([s.id,...old.slice(1)],plan.items));
    if(target)moveItem(selected,target.id,true);
    else status('No other free stand fits this aircraft.');
  });
  on('remove',()=>{remember();moving=null;plan.items=plan.items.filter(r=>r[0]!==selected);select(selected);});
  on('reserve',()=>{remember();plan.reserve=reserved(selected)?plan.reserve.filter(k=>k!==selected):[...plan.reserve,selected];select(selected);});
  el('estimate').onchange=()=>{remember();plan.estimate=el('estimate').checked;select(selected);};
  function batch(){
    const n=+el('qty').value;
    if(!Number.isInteger(n)||n<1||n>64)return [];
    const added=[],items=plan.items.slice();
    for(const s of nearest(data.stands,stand(selected)).sort((a,b)=>Number(b.surveyed)-Number(a.surveyed))){
      if(added.length===n||items.length===64)break;
      const item=[s.id,el('type').value,null,el('paint').value];
      if(row(s.id)||conflict(item,items))continue;
      added.push(item);items.push(item);
    }
    return added;
  }
  function previewFill(){
    const added=batch(),qty=+el('qty').value;
    el('batch').textContent=(!Number.isInteger(qty)||qty<1||qty>64)?'Enter a quantity from 1 to 64.':
      added.length+' of '+qty+' fit'+(added.length?' · '+added.map(i=>label(stand(i[0]))).join(', '):'')+
      (added.length<qty?' · Limited by available space, headings or the 64-aircraft cap.':'');
    el('fill').disabled=!added.length||!!moving;
  }
  el('qty').oninput=previewFill;
  on('fill',()=>{
    const added=batch();
    if(!added.length)return;
    remember();plan.items.push(...added);
    select(added[0][0]);fit(added.map(i=>stand(i[0])));
    status(added.length+' of '+el('qty').value+' placed. Undo removes this group.');
  });
  function restore(from,to){
    if(!from.length)return;
    moving=null;to.push(structuredClone(plan));plan=from.pop();
    select(selected);if(planned().length)fit(planned());
  }
  on('undo',()=>restore(history,undoFuture));on('redo',()=>restore(undoFuture,history));
  on('clear',()=>{remember();moving=null;plan.items=[];plan.reserve=[];select(selected);});
  on('save',()=>{
    if(check())return status(check());
    try{localStorage.setItem(layoutKey(),JSON.stringify(plan));layoutNames();status('Layout saved in this browser.');}
    catch{status('Browser storage is unavailable.');}
  });
  on('load',()=>{
    const old=plan;
    try{
      const saved=JSON.parse(localStorage.getItem(layoutKey()));
      if(!saved)return status('No layout saved for this field, era and country.');
      plan={...old,items:saved.items,reserve:saved.reserve,estimate:saved.estimate};
      if(plan.items.length>64||plan.reserve.length>500||check()){plan=old;return status('Saved layout conflicts with this mission. Current plan unchanged.');}
      history.push(old);undoFuture=[];moving=null;select(selected);fit();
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
  async function open(load, initial, callback, estimate=false, uploading=false){
    const task=pending=new AbortController();
    data=null; done=callback; history=[]; drag=null;
    undoFuture=[]; moving=null;selected=null;uploadMode=uploading;
    dialog.scrollTop=0;
    el('count').textContent='';
    el('undo').disabled=el('redo').disabled=true;
    el('qty').value=4;
    el('hold-hint').textContent=uploadMode?'Keep clear excludes new scenery in this plan. Existing starts are protected.':
      'Keep clear can move automatic flight starts. Choose start stands in Flight to pin a pilot.';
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
      initialPlan=JSON.stringify(plan);
      el('layout-name').value='';layoutNames();
      labels.clear();standsById.clear();
      for(const s of stands)standsById.set(s.id,s);
      for(const s of stands)labels.set(s.name,(labels.get(s.name)||0)+1);
      el('title').textContent=name;
      el('street').checked=false;
      el('strips').disabled=!data.references.length;
      el('strips').checked=!!data.references.length;
      el('context').textContent=stands.length+' fixed-wing stands · '+stands.filter(s=>s.surveyed).length+
        ' surveyed. '+(info.references.length?'Runways · OurAirports, modern reference only. ':'No matched runway geometry. ')+
        'Stand boxes show parking limits. Check pavement in DCS. Street map uses OpenStreetMap tiles.';
      if(!stands.length)throw Error('No fixed-wing stands available here.');
      el('body').hidden=el('apply').hidden=false;
      el('type').replaceChildren(...Object.entries(aircraft).sort((a,b)=>a[1].label.localeCompare(b[1].label))
        .map(([id,ac])=>new Option(ac.label,id)));
      const first=stands.find(s=>!s.owner && s.surveyed)||stands.find(s=>!s.owner)||stands[0];
      const preferred=info.preferred.find(id=>first.fits.includes(id))||first.fits[0];
      if(preferred)el('type').value=preferred;
      paints();
      selected=stand(plan.items[0]?.[0])?.id||first.id;
      el('angle').value='';
      fit();select(selected,!!plan.items.length);
      el('type').focus({preventScroll:true});dialog.scrollTop=0;
      if(!first.fits.length)status('No stands available for new aircraft at this field.');
    }catch(e){ if(task===pending)status(e.message); }
  }
  function closePlan(){
    if(!data||!plan||JSON.stringify(plan)===initialPlan||confirm('Discard unapplied changes to this layout?'))dialog.close();
  }
  on('close',closePlan);
  dialog.oncancel=e=>{e.preventDefault();closePlan();};
  dialog.onclose=()=>{pending?.abort();pending=null;data=null;done=null;standsById.clear();clearTimeout(tileTimer);tiles.replaceChildren();};
  on('apply',()=>{
    if(el('apply').disabled||check())return;
    const value=structuredClone(plan);
    manifests.set(value,[...plan.items.map(describe),...plan.reserve.map(k=>label(stand(k))+' · Keep clear')]);
    done(value);dialog.close();
  });
  function sync(state){
    builderState=state;
    const field=document.getElementById('home').value;
    const side=document.getElementById('coalition').value;
    const active=state.engineSettings?.visual_airfield;
    if(active) drafts.set(keyOf(active),active);
    if(active&&(active.name!==field||active.map!==state.map||active.era!==state.era||!active.country.startsWith(side+'-')))
      delete state.engineSettings.visual_airfield;
    if(!state.engineSettings?.visual_airfield){
      const saved=[...drafts.values()].find(p=>p.name===field&&p.map===state.map&&p.era===state.era&&p.country.startsWith(side+'-'));
      if(saved)(state.engineSettings||={}).visual_airfield=saved;
    }
    const current=state.engineSettings?.visual_airfield;
    manifest(el('builder-list'),current);
    el('other-fields').hidden=!current;
    el('discard').hidden=!current;
    el('builder').disabled=!field||field==='CARRIER';
    el('summary').textContent=current?title(current)+' · automatic dressing applies to other fields.':
      el('builder').disabled?'Choose a land airfield in Flight.':'Custom scenery at '+field+'. To assign pilots, open Flight → Choose start stands.';
  }
  function applyBuilder(value){
    builderState.engineSettings ||= {};
    if(value)builderState.engineSettings.visual_airfield=value;
    else {
      const old=builderState.engineSettings.visual_airfield;
      if(old)drafts.delete(keyOf(old));
      delete builderState.engineSettings.visual_airfield;
    }
    sum();
  }
  on('discard',()=>applyBuilder(null));
  on('builder',()=>{
    const rc=recipe(), initial=rc.visual_airfield;
    // Flight allocation must see the same exclusions as the exported mission.
    open(async signal=>{
      const reply=await request('/api/visual-airfield',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(rc)},signal);
      return reply.json();
    },initial,applyBuilder);
  });
  return {sync,title,silhouette,manifest,clearDrafts:()=>drafts.clear(),openUpload:(file,opts,initial,callback)=>
    open(signal=>upload(file,{...opts,layout:true},signal),initial,callback,opts.estimate,true)};
})();
