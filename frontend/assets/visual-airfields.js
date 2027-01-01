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
  function fit(){
    const xs=data.stands.map(s=>s.x), ys=data.stands.map(s=>s.y);
    const bounds=[Math.min(...xs),Math.max(...xs),Math.min(...ys),Math.max(...ys)];
    centre=[(bounds[0]+bounds[1])/2,(bounds[2]+bounds[3])/2];
    scale=Math.min((chart.clientWidth-54)/Math.max(100,bounds[1]-bounds[0]),
                   (chart.clientHeight-54)/Math.max(100,bounds[3]-bounds[2]));
    draw();
  }
  function draw(){
    if(!dialog.open || !data) return;
    const w=chart.clientWidth,h=chart.clientHeight;
    const x0=w/2-centre[0]*scale,y0=h/2-centre[1]*scale;
    const step=[5,10,20,50,100,200,500,1000,2000,5000].find(d=>d*scale>=48)||5000;
    el('scale').textContent=step+' m';
    el('scale').style.width=step*scale+'px';
    const nodes=[];
    function node(tag,attrs,parent){
      const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
      for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);
      if(parent)parent.append(n);else nodes.push(n);
      return n;
    }
    for(let i=x0%(step*scale);i<w;i+=step*scale)node('path',{d:'M'+i+' 0V'+h,stroke:'var(--line)',opacity:.4});
    for(let i=y0%(step*scale);i<h;i+=step*scale)node('path',{d:'M0 '+i+'H'+w,stroke:'var(--line)',opacity:.4});
    const baseSize=Math.min(14,Math.max(3.6,scale*10));
    for(const s of [...data.stands].sort((a,b)=>Number(a.id===selected)-Number(b.id===selected))){
      const x=x0+s.x*scale,y=y0+s.y*scale;
      if(x< -20||y< -20||x>w+20||y>h+20)continue;
      const item=row(s.id), state=s.owner || (reserved(s.id)?'reserve':item?'added':'free');
      const r=item?Math.min(15,baseSize*1.45+1):baseSize;
      const g=node('g',{'data-id':s.id,transform:'translate('+x+' '+y+')',class:'va-'+state});
      node('title',{},g).textContent=label(s)+' · '+(item?.[1]||state);
      if(s.id===selected)node('circle',{r:r+4,fill:'none',stroke:'var(--accent-small)','stroke-width':2},g);
      node('circle',{r,fill:'var(--panel)',stroke:item?'none':state==='free'?'var(--dim)':'currentColor','stroke-width':1.4},g);
      if(item){
        node('path',{d:'M0 -11L2 -4L10 1V3L2 1L1 7L4 9V10L0 9L-4 10V9L-1 7L-2 1L-10 3V1L-2 -4Z',
          fill:'currentColor',transform:'rotate('+(item[2]??s.heading)+') scale('+r/11+')'},g);
      } else if(state!=='free'){
        node('text',{'text-anchor':'middle',y:r*.52,fill:'currentColor','font-size':r*1.6},g).textContent=
          ({player:'◆',AI:'▲',reserve:'▧'})[state]||'×';
      }
      if(scale>1.45 || (item && scale>.6) || s.id===selected)node('text',{'text-anchor':'middle',y:-r-7,fill:'var(--text)',
        'font-size':11,'paint-order':'stroke',stroke:'var(--panel2)','stroke-width':3},g).textContent=s.name||s.id;
    }
    chart.replaceChildren(...nodes);
  }
  function zoom(factor,x=chart.clientWidth/2,y=chart.clientHeight/2){
    const next=Math.max(.01,Math.min(12,scale*factor));
    centre[0]+=(x-chart.clientWidth/2)*(1/scale-1/next);
    centre[1]+=(y-chart.clientHeight/2)*(1/scale-1/next);
    scale=next; draw();
  }
  chart.onwheel=e=>{e.preventDefault();const rect=chart.getBoundingClientRect();zoom(e.deltaY>0?.8:1.25,e.clientX-rect.left,e.clientY-rect.top);};
  chart.onpointerdown=e=>{
    drag={x:e.clientX,y:e.clientY,centre:[...centre],key:e.target.closest('g')?.dataset.id};
    chart.setPointerCapture(e.pointerId);
  };
  chart.onpointermove=e=>{
    if(!drag)return;
    centre=[drag.centre[0]-(e.clientX-drag.x)/scale,drag.centre[1]-(e.clientY-drag.y)/scale];draw();
  };
  chart.onpointerup=e=>{
    if(drag?.key && Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5) select(drag.key,scale<.65);
    drag=null;
  };
  chart.onpointercancel=()=>{drag=null;};
  on('in',()=>zoom(1.7)); on('out',()=>zoom(1/1.7)); on('fit',fit);
  new ResizeObserver(()=>{if(data && scale)draw();}).observe(chart);
  function paints(value){
    const choices=data.aircraft[el('type').value]?.paints||[];
    el('paint').replaceChildren(...choices.map(p=>new Option(p,p)),new Option('DCS default',''));
    if(value!==undefined) el('paint').value=value;
  }
  function select(key,focus=false){
    selected=key;
    const s=stand(key), current=row(key);
    if(focus){centre=[s.x,s.y];scale=Math.max(scale,1);}
    el('stand').value=key;
    for(const o of el('type').options){
      const ac=data.aircraft[o.value];
      o.textContent=ac.label+' · '+o.value+(s.fits.includes(o.value)?'':' (no fit here)');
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
    status(why || 'Select a stand, then place an aircraft or reserve it. Zoom for labels.');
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
      el('context').textContent=stands.length+' fixed-wing stands · '+stands.filter(s=>s.surveyed).length+
        ' surveyed · '+(info.runways.length?'Runways '+info.runways.join(', ')+' · Primary axis '+info.bearing+'° · ':'')+'Stand schematic only. Check taxiways in Mission Editor.';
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
  dialog.onclose=()=>{pending?.abort();pending=null;data=null;done=null;};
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
