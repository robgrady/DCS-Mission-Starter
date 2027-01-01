/** Read one SimTeam report in memory. Only the bundled example uses the network. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const MAX = 4 * 1024 * 1024;
  const node = (tag, text, style) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (style) el.className = style;
    return el;
  };
  function theme(mode) {
    document.body.dataset.mode = mode;
    $('shelf_theme').textContent = mode === 'night' ? 'Light mode' : 'Dark mode';
  }
  try { if (localStorage.getItem('fl_mode') === 'night') theme('night'); } catch {}
  $('shelf_theme').onclick = () => {
    theme(document.body.dataset.mode === 'night' ? 'paper' : 'night');
    try { localStorage.setItem('fl_mode', document.body.dataset.mode); } catch {}
  };

  const text = x => typeof x === 'string' && x.length <= 8192;
  const integer = x => Number.isSafeInteger(x) && x >= 0;
  const timestamp = x => text(x) && /^\d{4}-\d\d-\d\dT/.test(x) && Number.isFinite(Date.parse(x));
  const time = x => x === null || (text(x) && /^\d{2,6}:[0-5]\d:[0-5]\d( \+\d+d)?$/.test(x));
  const array = (items, max, valid) => Array.isArray(items) && items.length <= max && items.every(valid);
  const lists = ['findings', 'unverified', 'checks', 'continuity', 'issues', 'native'];
  function valid(report) {
    const point = p => p && text(p.name) && time(p.native) && time(p.dks) && time(p.elapsed) &&
      typeof p.locked === 'boolean';
    const dks = d => d === null || (d && timestamp(d.captured) &&
      (d.eligible === null || integer(d.eligible)) &&
      ['revision','groups','pages','triggers','packages','turns'].every(k => integer(d[k])) &&
      array(d.routes,128,r => r && text(r.name) && array(r.points,4096,point)));
    const sortie = s => s && integer(s.number) && text(s.title) &&
      ['date','theatre','aircraft','flight','field','start','start_time','context','sha256'].every(k => text(s[k])) &&
      integer(s.players) && integer(s.ai) && lists.every(k => array(s[k],2048,text)) && dks(s.dks);
    return report?.format === 'sortiestarter.dks-audit.v1' && timestamp(report.captured) &&
      text(report.label) && text(report.version) && ['DKS MCP','Local files'].includes(report.source) &&
      array(report.sorties,512,sortie) && report.sorties.length > 0;
  }
  const joined = (...parts) => parts.filter(Boolean).join(' · ');
  const timestampUTC = t => new Date(t).toISOString().slice(0,16).replace('T',' ') + ' UTC';
  const number = s => String(s.number).padStart(2,'0');
  const terrain = s => s.theatre === 'SinaiMap' ? 'Sinai' : s.theatre || 'Unknown terrain';
  const flags = s => s.findings.length + s.issues.length + s.native.length;
  const flagged = s => Boolean(flags(s) || s.unverified.length);
  const filters = {
    flagged, documents:s => s.findings.length, missing:s => s.unverified.length,
    native:s => s.native.length, issues:s => s.issues.length, absent:s => !s.dks,
    clearance:s => s.issues.some(i => i.startsWith('route-below-terrain ·')),
    placement:s => s.issues.some(i => i.startsWith('vehicle-deviation ·')),
    trigger:s => s.issues.some(i => i.startsWith('Check trigger flags'))
  };
  function notes(container, title, messages, alert = false) {
    if (!messages.length) return;
    const group = node('div');
    const list = node('ul');
    for (const message of messages) list.append(node('li',message));
    group.append(node('h3',title,alert ? 'review' : ''),list);
    container.append(group);
  }
  function timings(dks) {
    const details = node('details');
    details.append(node('summary','Compare route times'),
      node('p','Mission and DKS clocks are local. Elapsed uses the DKS estimate from mission start. DKS estimates can differ from saved times. +2d means two days later. A dash means no value was available.'));
    for (const route of dks.routes) {
      const table = node('table');
      table.createCaption().textContent = route.name || 'Flight';
      const head = table.createTHead().insertRow();
      for (const label of ['Point','Mission','DKS','Elapsed']) {
        const th = node('th',label);
        th.scope = 'col';
        head.append(th);
      }
      const body = table.createTBody();
      route.points.forEach((point, i) => {
        const row = body.insertRow();
        const th = node('th', point.name || 'WP ' + i);
        th.scope = 'row';
        if (point.locked) th.append(node('span','Locked','sub'));
        row.append(th);
        for (const clock of [point.native,point.dks,point.elapsed]) {
          const cell = row.insertCell();
          cell.textContent = clock ?? '—';
          if (clock?.includes('+')) cell.className = 'review';
        }
      });
      details.append(table);
    }
    return details;
  }
  function evidence(s) {
    const box = node('div',null,'evidence');
    const d = s.dks;
    box.append(node('p',joined(s.flight, s.aircraft, s.start, s.field, s.sha256 && s.players + ' playable', s.sha256 && s.ai + ' AI')));
    const count = (n, term) => n + ' ' + term + (n === 1 ? '' : 's');
    box.append(node('p',d ? joined('DKS revision ' + d.revision, timestampUTC(d.captured),
      count(d.groups,'playable group'), count(d.triggers,'trigger'), count(d.pages,'page'),
      d.eligible === null ? 'Eligibility unchecked' : count(d.eligible,'eligible flight'),
      count(d.packages,'package'), count(d.turns,'campaign turn')) :
      'No matching DKS snapshot. This sortie has only file and document evidence.'));
    const sections = node('div',null,'notes');
    const secondary = node('div');
    notes(sections,'DKS findings',s.issues,true);
    notes(secondary,'Mission file flags',s.native,true);
    notes(secondary,'Document conflicts',s.findings,true);
    notes(secondary,'Unverified evidence',s.unverified,true);
    notes(secondary,'Campaign continuity',s.continuity);
    if (secondary.childElementCount) sections.append(secondary);
    box.append(sections);
    if (d?.routes.length) box.append(timings(d));
    const historical = node('details');
    historical.append(node('summary','Historical and document checks · ' + s.checks.length),
      node('p','These checks compare the mission with the campaign’s own records. Independent historical verification is separate.'));
    if (text(s.organization) && s.organization) historical.append(node('p',s.organization));
    if (text(s.date_precision) && s.date_precision) historical.append(node('p','Date evidence · ' + s.date_precision));
    notes(historical,'Matching evidence',s.checks);
    box.append(historical);
    if (s.sha256) box.append(node('p','Original .miz SHA-256 · ' + s.sha256,'hash'));
    return box;
  }
  function item(s) {
    const details = node('details',null,'sortie');
    const summary = node('summary');
    const title = node('span',s.title || 'Untitled sortie','name');
    title.append(node('span',joined(s.aircraft,s.context),'sub'));
    const place = node('span',terrain(s),'place');
    place.append(node('span',joined(s.date,s.start_time),'sub'));
    const state = node('span',flagged(s) ? 'Needs review' : 'No flags',flagged(s) ? 'state review' : 'state');
    const count = flags(s);
    const label = joined(count && count + (count === 1 ? ' finding' : ' findings'),
      s.unverified.length && s.unverified.length + ' unverified', !s.dks && 'No DKS snapshot');
    state.append(node('span',label || 'DKS snapshot','sub'));
    summary.append(node('span',number(s),'index'),title,place,state);
    details.append(summary);
    details.ontoggle = () => {
      if (details.open && details.childElementCount === 1) details.append(evidence(s));
    };
    return details;
  }

  let sorties = [];
  function filter() {
    const query = $('search').value.trim().toLowerCase();
    const map = $('terrain').value;
    const predicate = filters[$('review').value];
    const selected = sorties.filter(s => (!map || terrain(s) === map) && (!predicate || predicate(s)) &&
      (!query || [number(s),s.title,s.aircraft,s.flight,s.context,s.field,terrain(s),s.date,...lists.map(k => s[k].join(' '))]
        .join(' ').toLowerCase().includes(query)));
    $('count').textContent = selected.length ?
      selected.length + ' of ' + sorties.length + (sorties.length === 1 ? ' sortie' : ' sorties') + ' · Select a sortie to inspect its evidence.' :
      'No matching sorties. Clear the filters or try a different search.';
    $('sorties').replaceChildren(...selected.map(item));
  }
  function reset() {
    $('search').value = $('review').value = $('terrain').value = '';
    filter();
  }
  let lookup = 0;
  function show(report, example) {
    lookup++;
    $('matched').textContent = 'Check an exact copy against this report. Your file stays in this tab.';
    sorties = report.sorties;
    $('campaign').textContent = report.label;
    $('source').textContent = (example ? 'EXAMPLE' : 'YOUR FILE') + ' · AUDIT SNAPSHOT';
    $('stamp').textContent = joined(report.source,'Pack v' + report.version,timestampUTC(report.captured));
    $('totals').replaceChildren();
    for (const [label,count] of [
      ['Sorties',sorties.length], ['With DKS data',sorties.filter(s=>s.dks).length],
      ['Need review',sorties.filter(flagged).length], ['With document conflicts',sorties.filter(filters.documents).length]
    ]) {
      const pair = node('div');
      pair.append(node('dt',label),node('dd',count));
      $('totals').append(pair);
    }
    $('terrain').replaceChildren(new Option('All terrains',''),
      ...Array.from(new Set(sorties.map(terrain))).sort().map(name => new Option(name,name)));
    reset();
    $('audit').hidden = false;
  }

  let request = 0;
  async function load(file) {
    const current = ++request;
    const example = !file;
    $('error').textContent = '';
    $('loading').textContent = file ? 'Checking your file…' : 'Opening the Proud Phantom example…';
    let error = file ? 'Choose a valid SimTeam campaign audit in JSON format.' :
      'Could not load the example. Retry with Load Proud Phantom or open a local report.';
    try {
      if (!file) {
        const response = await fetch('/assets/dks-proud-phantom.json',{credentials:'omit'});
        if (!response.ok) throw new Error();
        file = await response.blob();
      }
      if (file.size > MAX) {
        error = 'Choose a report of 4 MiB or less.';
        throw new Error();
      }
      const data = JSON.parse(await file.text());
      if (current !== request) return;
      if (!valid(data)) throw new Error();
      show(data, example);
      $('loading').textContent = '';
    } catch {
      if (current !== request) return;
      $('loading').textContent = '';
      $('error').textContent = error + (sorties.length ? ' The previous report is still displayed.' : '');
    }
  }
  $('match').onclick = () => $('local-miz').click();
  $('local-miz').onchange = async event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    const id = ++lookup;
    const status = $('matched');
    if (!file.name.toLowerCase().endsWith('.miz') || !file.size || file.size > 32 * 1024 * 1024) {
      status.textContent = 'Choose a .miz file up to 32 MiB.';
      return;
    }
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      if (lookup !== id) return;
      const hash = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2,'0')).join('');
      const matches = sorties.filter(s => s.sha256 === hash);
      if (!matches.length) {
        status.textContent = 'No exact match. A different version, added pages or a new export can change the file.';
        return;
      }
      reset();
      status.textContent = 'Exact match · ' + matches.map(s => number(s) + ' ' + s.title).join(' · ');
      const rows = $('sorties').children;
      for (const s of matches) rows[sorties.indexOf(s)].open = true;
      rows[sorties.indexOf(matches[0])].querySelector('summary').focus();
    } catch {
      if (lookup === id) status.textContent = 'Unable to check this file. Use HTTPS or localhost and try again.';
    }
  };
  $('open-report').onclick = () => $('report-file').click();
  $('report-file').onchange = event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (file) load(file);
  };
  $('example').onclick = () => load();
  $('clear').onclick = reset;
  $('search').oninput = $('terrain').onchange = $('review').onchange = filter;
  load();
})();
