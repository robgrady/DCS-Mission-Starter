// Builder and the share codec retain explicit edits, including an empty deck.
window.deckPreview = (() => {
  const byId = id => document.getElementById(id);
  const year = byId('wing-year'), choice = byId('wing-choice'), map = byId('deck-map');
  const ship = () => byId('carrier_hull').value;
  const boxes = () => [...document.querySelectorAll('.deckac')];
  const selected = () => hull === ship() && wings[choice.value] ? choice.value : null;
  let hull, wings = {}, requestKey, pending;

  function options(items, placeholder){
    return [new Option(placeholder, ''), ...items.map(([id, label]) => new Option(label, id))];
  }
  function populate(id){
    hull = ship();
    wings = OPT?.carriers?.[hull]?.wings || {};
    const entries = Object.entries(wings);
    const years = [...new Set(Object.values(wings).map(w => w.year))];
    year.replaceChildren(...options(years.map(y => [y,y]), 'All years'));
    choice.replaceChildren(...options(entries.map(([key,w]) => [key, w.wing+' · '+w.year]), 'Custom deck'));
    choice.value = wings[id] ? id : '';
    year.value = String(wings[id]?.year || '');
  }
  function apply(){
    const wing = wings[choice.value];
    year.value = String(wing?.year || '');
    if (wing) boxes().forEach(c => { c.checked = wing.aircraft.includes(c.value); });
    sum();
  }
  byId('deck-clear').onclick = () => {
    boxes().forEach(c => { c.checked=false; });
    sum();
  };
  year.onchange = () => {
    choice.value = Object.keys(wings).find(id => String(wings[id].year) === year.value) || '';
    apply();
  };
  choice.onchange = byId('wing-reset').onclick = apply;
  byId('deck-zoom').onclick = event => {
    const zoomed = byId('deck-scroll').classList.toggle('zoomed');
    event.currentTarget.setAttribute('aria-pressed', String(zoomed));
    event.currentTarget.textContent = zoomed ? 'Fit deck' : 'Enlarge';
  };
  const colors = {F_14A:'historic', F_14B:'historic', A6E:'strike', FA_18C_hornet:'accent-small',
    S_3B:'carrier', E_2C:'training', SH_60B:'cas', AV8BNA:'carrier', F4U_1D:'accent-small'};
  const tomcat = 'M10 0L4 1L2 2L-6 5L-5 2L-9 4L-8 1L-7 0L-8 -1L-9 -4L-5 -2L-6 -5L2 -2L4 -1Z';
  const shapes = {
    F_14A:tomcat,F_14B:tomcat,
    FA_18C_hornet:'M9 0L3 1L-2 5L-4 5L-3 2L-7 3.5L-8 1L-7 0L-8 -1L-7 -3.5L-3 -2L-4 -5L-2 -5L3 -1Z',
    A6E:'M8 0Q8 2 3 2L-2 6L-4 6L-2 1L-7 3L-8 1L-7 0L-8 -1L-7 -3L-2 -1L-4 -6L-2 -6L3 -2Q8 -2 8 0',
    E_2C:'M9 0L6 1.5H2V6H-1V1L-6 1.5V4H-8V-4H-6V-1.5L-1 -1V-6H2V-1.5L6 -1.5Z',
    S_3B:'M8 0Q8 2 2 2L-1 6H-3L-2 1L-6 3H-8L-7 0L-8 -3H-6L-2 -1L-3 -6H-1L2 -2Q8 -2 8 0',
    SH_60B:'M6 0Q5 3 0 2L-8 0.5V2H-9V-2H-8V-0.5L0 -2Q5 -3 6 0',
    AV8BNA:'M7 0L2 2L-2 5H-4L-2 1L-6 2H-7L-6 0L-7 -2H-6L-2 -1L-4 -5H-2L2 -2Z',
    F4U_1D:'M5 1H2L0 5H-2L-1 1L-4 2H-5V-2H-4L-1 -1L-2 -5H0L2 -1H5Z'
  };
  function svg(tag, attrs, parent=map){
    const node = document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    parent.append(node);
    return node;
  }
  function drawDeck(){
    const straight = hull==='essex' || hull==='invincible';
    const length = {essex:266,invincible:206,forrestal:318}[hull] || 338;
    const edge = length/2;
    const h = straight ? 34 : 51;
    map.setAttribute('viewBox',[-edge-8,-h,length+16,h*2].join(' '));
    const surface = svg('g',{transform:'scale('+(length/338)+' 1)'});
    svg('path',{class:'steel',d:straight
      ? 'M-167 -12L-159 -17H140L168 -11V11L145 17H-154L-167 12Z'
      : 'M-169 -19L-146 -28H-111L-85 -40H42L61 -31L135 -26L168 -19V19L133 28H88L76 40H-29L-41 44H-115L-127 35H-146L-169 20Z'},surface);
    const line = (d, cls='')=>svg('path',{class:'mark '+cls,d},surface);
    if(straight){
      line('M-164 -12H165M-164 7H161');
      line('M-164 -3H161','stripe');
    } else {
      line('M-168 -8L41 -39M-165 19L104 -21M53 -12H159M53 12H159');
      line('M-167 5L77 -31','stripe');
      line('M-126 -14L-122 12M-119 -15L-115 11M-112 -16L-108 10M-105 -17L-101 9');
      line('M-90 26H-69V38H-90ZM26 22H47V35H26ZM52 22H73V35H52Z');
    }
    const y=straight?12:29;
    svg('rect',{x:-21,y:y-4,width:37,height:8,rx:2,class:'island'},surface);
    for(const x of [-14,-5,7]) svg('circle',{cx:x,cy:y,r:2.6,class:'steel'},surface);
    svg('text',{x:-edge+1,y:-h+7}).textContent='STERN';
    svg('text',{x:edge-1,y:-h+7,'text-anchor':'end'}).textContent='BOW →';
    svg('text',{x:edge-14,y:straight?5:2,'text-anchor':'middle'}).textContent=
      ({essex:'9',invincible:'R05',forrestal:'59',stennis:'74'})[hull] || hull.slice(-2);
  }
  function render(data, input){
    drawDeck();
    const counts = new Map(input.aircraft.map(k=>[k,0]));
    let gear = 0;
    for(const s of data.spots){
      const g = svg('g',{transform:'translate('+s.x+' '+s.y+') rotate('+s.heading+')',
        class:s.key?'plane':'gear','data-key':s.key || 'gear',fill:'var(--'+(colors[s.key]||'dim')+')'});
      svg('title',{},g).textContent=[DECK_LABELS[s.key] || s.type,s.livery,s.heading+'°'].filter(Boolean).join(' · ');
      if(!s.key){
        gear++;
        svg('rect',{x:-1.5,y:-.8,width:3,height:1.6,rx:.4},g);
        continue;
      }
      counts.set(s.key,counts.get(s.key)+1);
      svg('path',{d:shapes[s.key]},g);
      if(s.key==='E_2C') svg('circle',{cx:-2,cy:0,r:3.6},g);
      if(s.key==='SH_60B') svg('path',{d:'M-4 -5L6 5M-4 5L6 -5',stroke:'var(--cas)','stroke-width':1},g);
    }
    byId('deck-count').textContent=(data.spots.length-gear)+' parked · '+gear+' ground items';
    for(const [k,n] of counts){
      const button = document.createElement('button');
      button.type='button';
      button.textContent = DECK_LABELS[k].split(' ')[0]+' × '+n;
      const dot=document.createElement('i');
      dot.style.background='var(--'+colors[k]+')';
      button.prepend(dot);
      button.setAttribute('aria-pressed','false');
      button.disabled=!n;
      button.onclick=()=>{
        const on=button.getAttribute('aria-pressed')!=='true';
        for(const other of byId('deck-legend').children)
          other.setAttribute('aria-pressed',String(on && other===button));
        map.querySelectorAll('.plane').forEach(g=>g.classList.toggle('faded',on && g.dataset.key!==k));
      };
      byId('deck-legend').append(button);
    }
    const missing = [...counts].filter(([,n])=>!n).map(([k])=>DECK_LABELS[k]);
    byId('deck-status').textContent=[
      input.layout==='packed'?'Packed is a no-fly layout.':'',
      missing.length?'No spot in this layout for '+missing.join(', ')+'. Try another layout.':'',
      data.warnings.length?'Some spots were skipped for spacing.':''
    ].filter(Boolean).join(' ');
  }
  async function sync(){
    if(!byId('bb_carrier').checked || !byId('carrierstep').getClientRects().length || !ship()) return;
    if(hull!==ship()) populate();
    const wing=wings[selected()];
    const aircraft=boxes().filter(c=>c.checked).map(c=>c.value);
    byId('wing-info').hidden=!wing;
    if(wing){
      const edited=aircraft.length!==wing.aircraft.length || aircraft.some(k=>!wing.aircraft.includes(k));
      byId('wing-name').textContent=wing.wing+' · '+wing.year+(edited?' · Customized':'');
      byId('wing-units').textContent=wing.units;
      byId('wing-note').textContent='Selected units only. '+wing.note;
      byId('wing-source').href=wing.source;
      byId('wing-reset').hidden=!edited;
    }
    const input={hull,aircraft,wing:selected(),layout:byId('carrier_layout').value,equipment:byId('carrier_equipment').checked};
    const key=JSON.stringify(input);
    if(!input.layout || key===requestKey) return;
    requestKey=key;
    pending?.abort();
    const controller=pending=new AbortController();
    map.replaceChildren();
    byId('deck-legend').replaceChildren();
    byId('deck-status').textContent='';
    byId('deck-count').textContent='Updating deck…';
    byId('deck-retry').hidden=true;
    try {
      const response=await fetch('/api/deck-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:key,signal:controller.signal});
      if(!response.ok) throw Error();
      const data=await response.json();
      if(controller===pending) render(data,input);
    } catch {
      if(controller!==pending) return;
      requestKey=null;
      byId('deck-count').textContent='Deck preview unavailable';
      byId('deck-retry').hidden=false;
    }
  }
  byId('deck-retry').onclick=sync;
  return {sync, selected, restore:populate};
})();
