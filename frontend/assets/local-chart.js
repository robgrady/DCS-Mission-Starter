// Local Natural Earth extracts in DCS x=north, y=east. No mission data leaves the app.
(() => {
  const charts = new Map(), pending = new Map();
  const url = key => '/assets/charts/'+encodeURIComponent(key);
  window.loadLocalChart = key => {
    if (charts.has(key)) return Promise.resolve(charts.get(key));
    if (!pending.has(key)) pending.set(key, fetch(url(key)+'.json').then(r=>{
      if (!r.ok) throw new Error('Chart unavailable');
      return r.json();
    }).then(c=>{
      // Paths stay in metres. Only the transform changes while panning.
      for (const layer of ['land','lakes','rivers']) {
        c[layer]=c[layer].map(line=>'M'+line.map(([x,y])=>y+','+(-x)).join('L')+
          (layer==='rivers'?'':'Z')).join('');
      }
      charts.set(key,c);
      return c;
    }).catch(()=>null).finally(()=>pending.delete(key)));
    return pending.get(key);
  };
  function add(parent,tag,attrs,label) {
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [name,value] of Object.entries(attrs)) node.setAttribute(name,value);
    if (label) node.textContent=label;
    parent.appendChild(node);
    return node;
  }
  window.drawLocalChart = (svg,key,px) => {
    const c=charts.get(key);
    if(!c) return;
    const [south,north,west,east]=c.bounds, [x,y]=px({x:0,y:0});
    const k=(px({x:0,y:10000})[0]-x)/10000;
    const dark=document.body.dataset.mode==='night';
    const water=dark?'#122637':'#b5d6e8', shore=dark?'#567a8e':'#779faf';
    const group=add(svg,'g',{'pointer-events':'none','aria-hidden':true,class:'local-chart'});
    const map=add(group,'g',{transform:'translate('+x+' '+y+') scale('+k+')'});
    const bounds={x:west,y:-north,width:east-west,height:north-south};
    add(map,'rect',{...bounds,fill:water});
    add(map,'path',{d:c.land,'fill-rule':'evenodd',fill:dark?'#354549':'#eef1e9',
      stroke:shore,'stroke-width':1/k});
    add(map,'image',{...bounds,href:url(key)+'.webp',preserveAspectRatio:'none',
      opacity:(dark ? .42 : .44)*Math.min(1,.0025/k),style:'mix-blend-mode:'+(dark?'soft-light':'multiply')});
    add(map,'path',{d:c.lakes,'fill-rule':'evenodd',fill:water,stroke:shore,'stroke-width':.65/k});
    add(map,'path',{d:c.rivers,fill:'none',stroke:dark?'#628ba5':'#83b4cf','stroke-width':1.2/k});
    const labels=[], w=svg.viewBox.baseVal.width||svg.clientWidth, h=svg.viewBox.baseVal.height||svg.clientHeight;
    for(const [nx,ey,name,pop] of c.cities){
      if(k<.0025&&pop<125000)continue;
      const [cx,cy]=px({x:nx,y:ey});
      const len=6*name.length+16;
      if(cx<4||cy<10||cx>w-len||cy>h-10||labels.some(([a,b,l])=>cx<a+l+14&&a<cx+len+14&&Math.abs(cy-b)<28))continue;
      labels.push([cx,cy,len]);
      const fill=dark?'#c3d0d6':'#4b6067',major=pop>400000;
      add(group,'circle',{cx,cy,r:major?2.8:1.8,fill});
      add(group,'text',{x:cx+6,y:cy+4,fill,'font-family':'var(--font-body)','font-size':major?13:11,
        'font-weight':major?650:500,stroke:dark?'#354549':'#eef1e9','stroke-width':2.5,'paint-order':'stroke'},name);
    }
  };
})();
