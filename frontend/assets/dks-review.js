/** Guided DKS handoff. One dialog owns the exact source file and one export at a time. */
globalThis.DksHandoff = (() => {
  'use strict';
  const MAX_BYTES = 32 * 1024 * 1024;
  const html = value => String(value ?? '').replace(/[&<>"']/g,
    ch => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[ch]);
  const number = Number.isFinite;
  const two = n => String(n).padStart(2, '0');
  function stamp(seconds, local = false) {
    if (!number(seconds)) return '—';
    const n = Math.round(Math.abs(seconds));
    const days = local ? Math.floor(n / 86400) : 0;
    const hours = Math.floor(n / 3600) - 24 * days;
    return (seconds < 0 ? '−' : '') + [hours, Math.floor(n / 60) % 60, n % 60].map(two).join(':')
      + (days ? ' +' + days + 'd' : '');
  }
  function interval(seconds) {
    const t = stamp(Math.abs(seconds));
    return t.startsWith('00:') ? t.slice(3) : t;
  }
  function when(clock, plan, flight, basis) {
    const zero = {local:0, mission:plan.start, air:flight.takeoff}[basis];
    return number(clock) && number(zero) ? stamp(clock - zero, basis === 'local') : '—';
  }
  function delta(a, b) {
    if (!number(a) || !number(b)) return 'Time missing';
    const change = b - a;
    return change ? interval(change) + (change < 0 ? ' early' : ' late') : 'Same time';
  }
  function radio(f) {
    return [f.radio_call, number(f.frequency) && f.frequency.toFixed(3) + ' MHz'].filter(Boolean).join(' · ');
  }
  function list(issues) {
    if (!issues?.length) return '';
    return '<ul class="dks-issues">' + issues.map(i => '<li>' + html(i) + '</li>').join('') + '</ul>';
  }
  function route(flight, plan, returned, basis) {
    const other = plan.comparison;
    const points = flight.points;
    if (points.length < 2) return '<p class="dks-warning">Needs review · Missing route</p>';
    return '<details open><summary>Route · ' + points.length + ' points</summary>' +
      '<table aria-label="Route for ' + html(flight.name) + '"><thead><tr><th scope="col">Point</th><th scope="col">Plan</th>' +
      (other ? '<th scope="col">Export</th>' : '') + '</tr></thead><tbody>' +
      points.map((point, i) => {
        const after = returned?.points[i];
        const changes = after && after.name !== point.name;
        return '<tr><th scope="row">' + html(point.name || point.type || 'WP ' + i) +
          (changes ? '<small>Now ' + html(after.name || after.type || 'unnamed') + '</small>' : '') +
          '</th><td>' + when(point.clock, plan, flight, basis) + '</td>' +
          (other ? '<td>' + (after ? when(after.clock, other, returned, basis) : '—') + '</td>' : '') + '</tr>';
      }).join('') + '</tbody></table></details>';
  }
  function flightCard(f, plan, basis) {
    const other = plan.comparison;
    const match = other?.flights.find(r => r.name === f.name && r.side === f.side);
    const gate = f.points[f.target_index]?.name || 'Gate';
    const offset = !number(f.offset) ? '' : f.offset === 0 ? 'On TOT' :
      (f.offset < 0 ? '−' : '+') + interval(f.offset) + ' vs TOT';
    const changed = other && (!match || match.issues.length || f.target !== match.target);
    const sameGate = match && (match.points[match.target_index]?.name || 'Gate') === gate;
    const difference = match && (sameGate ? delta(f.target, match.target) : 'Check changed gate');
    const read = (title, key) => '<dt>' + html(title) + '</dt><dd>' + when(f[key], plan, f, basis) +
      '</dd>' + (other ? '<dd>' + (match ? when(match[key], other, match, basis) : '—') + '</dd>' : '');
    const crew = [f.aircraft, f.clients + ' human', f.ai && f.ai + ' AI', f.base].filter(Boolean).join(' · ');
    return '<article class="dks-flight">' +
      '<div class="dks-flex"><h4>' + html(f.name) + '</h4><span class="dks-side">' + html(f.side) + '</span></div>' +
      '<p>' + html(crew) + '</p><p>' + html(radio(f)) + '</p>' +
      '<dl class="' + (other ? 'dks-pair' : '') + '">' +
      (other ? '<dt></dt><dd>Plan</dd><dd>Export</dd>' : '') +
      read('Start', 'start') + read('Airborne', 'takeoff') +
      '<dt class="dks-gate">' + html(gate) + (offset ? '<small>' + offset + '</small>' : '') +
      '</dt><dd class="dks-gate">' + when(f.target, plan, f, basis) + '</dd>' +
      (other ? '<dd class="dks-gate">' + (match ? when(match.target, other, match, basis) : '—') + '</dd>' : '') +
      read('Recovery', 'recovery') + '</dl>' +
      (other ? '<p class="' + (changed ? 'dks-warning' : '') + '">' +
        (match ? 'Gate · ' + difference : 'Flight missing from export') + '</p>' : '') +
      route(f, plan, match, basis) + '</article>';
  }
  function aircraftCount(row) {
    return [row.players && row.players + (row.players === 1 ? ' Player' : ' Players'),
      row.clients && row.clients + (row.clients === 1 ? ' Client' : ' Clients'),
      row.ai && row.ai + ' AI'].filter(Boolean).join(' · ');
  }
  function fileFacts(file, label) {
    const info = file.inspector;
    const action = info.findings.filter(i => i.level === 'review');
    const notes = info.findings.filter(i => i.level !== 'review');
    const finding = i => '<li><strong>' + html([i.area, i.flight, i.side].filter(Boolean).join(' · ')) +
      '</strong> ' + html(i.message) + '</li>';
    const signal = action.length ? action.length + ' to review' : 'No readiness flags';
    const item = (count, noun) => count + ' ' + noun + (count === 1 ? '' : 's');
    const facts = [info.date || 'Unknown date', item(info.triggers, 'editable trigger'), item(info.zones, 'zone'),
      item(info.pages, 'kneeboard image')].join(' · ');
    return '<div class="dks-readiness-file"><div class="dks-flex"><h4>' + label + '</h4>' +
      '<strong class="' + (action.length ? 'dks-warning' : '') + '">' + signal +
      (notes.length ? ' · ' + item(notes.length, 'note') : '') + '</strong></div>' +
      '<p>' + html(facts) + '</p><p>' + html(aircraftCount(info) || 'No aircraft in scope') + '</p>' +
      '<div class="dks-readiness-detail">' +
      (action.length ? '<ul class="dks-issues">' + action.map(finding).join('') + '</ul>' : '') +
      (notes.length ? '<ul class="dks-notes">' + notes.map(finding).join('') + '</ul>' : '') +
      '<p class="dks-checksum">SHA-256 · ' + html(file.sha256) + '</p></div></div>';
  }
  function flightReadiness(plan, exported, comparing) {
    const row = plan || exported;
    const names = [row.name, row.side].join(' · ');
    const label = !plan ? 'Export only · no unique match' : comparing && !exported ? 'Original only · no unique match' : '';
    const both = plan && exported;
    const value = (key, read) => {
      const original = read(row);
      const result = both && read(exported);
      const changed = both && original !== result;
      return '<tr><th scope="row">' + key + (changed ? '<small>Changed</small>' : '') +
        '</th><td>' + html(original) + '</td>' +
        (both ? '<td' + (changed ? ' class="dks-warning"' : '') + '>' + html(result) + '</td>' : '') + '</tr>';
    };
    return '<div class="dks-readiness-flight"><strong>' + html(names) + '</strong>' +
      (label ? '<p class="dks-warning">' + label + '</p>' : '') +
      '<table aria-label="Squadron readiness for ' + html(names) + '">' +
      (both ? '<thead><tr><th scope="col">Check</th><th scope="col">Original</th><th scope="col">Export</th></tr></thead>' : '') +
      '<tbody>' + value('Aircraft', r => r.aircraft) + value('Slots', aircraftCount) +
      value('Timed points', r => r.timed + ' / ' + r.waypoints) +
      value('Radio (MHz)', r => number(r.frequency) ? r.frequency.toFixed(3) : '—') +
      value('Presets', r => r.presets) +
      value('Fuel (kg)', r => r.fuel_kg.map(kg => number(kg) ? kg.toLocaleString('en-US') : '—').join(' / ') || '—') +
      value('Parking', r => r.parking.join(' / ') || '—') + '</tbody></table></div>';
  }
  function inspect(dialog, report) {
    const section = dialog.querySelector('[data-inspector]');
    section.hidden = !report?.inspector;
    const files = section.querySelector('[data-readiness]');
    const flights = section.querySelector('.dks-readiness-flights');
    files.replaceChildren();
    flights.replaceChildren();
    if (section.hidden) return;
    const comparing = !!report.comparison?.inspector;
    files.innerHTML = fileFacts(report, 'Original .miz') +
      (comparing ? fileFacts(report.comparison, 'DKS export') : '');
    // Pair only unique names on the same side. Keep ambiguous rows separate.
    const original = report.inspector.flights;
    const remaining = [...(report.comparison?.inspector?.flights || [])];
    flights.innerHTML = original.map(row => {
      const matches = f => row.name === f.name && row.side === f.side;
      const unique = original.filter(matches).length === 1 && remaining.filter(matches).length === 1;
      const exported = unique ? remaining.splice(remaining.findIndex(matches), 1)[0] : null;
      return flightReadiness(row, exported, comparing);
    }).join('') + remaining.map(row => flightReadiness(null, row, true)).join('');
  }
  function render(panel, report, basis) {
    const other = report.comparison;
    const issues = [...new Set([...report.issues, ...(other?.issues || [])])];
    const warn = report.needs_review || other?.needs_review || issues.length;
    const identical = other && other.sha256 === report.sha256;
    const heading = warn ? 'Needs review' : identical ? 'Identical files' :
      other ? 'No differences flagged' : 'Awaiting DKS export';
    const count = report.flights.length;
    const human = report.flights.reduce((n, f) => n + f.clients, 0);
    const summary = [report.theatre, stamp(report.start, true) + ' local start',
      count + ' playable flight' + (count === 1 ? '' : 's'), human + ' human aircraft',
      number(report.tot) && 'TOT ' + stamp(report.tot, true) + ' local'].filter(Boolean).join(' · ');
    panel.innerHTML = '<div class="dks-flex"><h3>Flight check</h3><span class="dks-flag ' +
      (warn ? 'dks-warning' : '') + '">' + heading + '</span></div>' +
      '<p>' + html(summary) + '</p>' + list(issues) +
      '<p class="dks-help"><b>Check Plan → Waypoints</b> against <b>Since mission start</b> (T+). A ground SP can mean activation. Use the brief for wheels-up. Mission Editor’s Timeline may recalculate gates or show multi-day recoveries for zero-speed landing points.</p>' +
      '<p class="dks-help">Check radios and home fields. Use custom settings for sections that differ from the package.</p>' +
      '<p class="dks-help"><b>Empty route in DKS?</b> Choose <b>More options → Import MIZ</b> for that flight. Select the matching flight and <b>Waypoints</b> only. Then choose <b>Waypoints → Use custom → Keep Local</b> and check the times again.</p>' +
      (identical ? '<p class="dks-help">Both files are byte-for-byte identical. Confirm you chose the fresh DKS export.</p>' :
        other ? '<p class="dks-help">Gate differences use local clocks. Compare routes in sequence and confirm the same fix.</p>' : '') +
      (report.support.length ? '<div class="dks-support"><strong>AI support</strong>' + report.support.map(f =>
        '<p>' + html([f.side.toUpperCase(), f.name, f.role, f.aircraft, radio(f), number(f.on_station) && 'On station ' +
          stamp(f.on_station, true) + ' local'].filter(Boolean).join(' · ')) + '</p>').join('') + '</div>' : '') +
      '<div class="dks-cards">' + report.flights.map(f => flightCard(f, report, basis)).join('') + '</div>';
    return heading;
  }

  async function checkResponse(response) {
    if (response.ok) return;
    const data = await response.json().catch(() => null);
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'Request failed (' + response.status + '). Please try again.');
  }
  function open({blob, filename, url, label}) {
    const dialog = document.createElement('dialog');
    dialog.id = 'dks-review';
    dialog.setAttribute('aria-labelledby', 'dks-title');
    dialog.innerHTML = `
      <header class="dks-flex">
        <h2 id="dks-title">Prepare for DKS</h2>
        <button type="button" data-close aria-label="Close DKS review" autofocus>Done</button>
      </header>
      <div class="dks-body">
        <div class="dks-source">
          <div><strong data-label></strong><p data-file></p></div>
          <div class="dks-actions">
            <a data-download hidden>Download .miz</a>
            <a href="https://www.digitalkneeboardsimulator.com/missions" target="_blank" rel="noopener noreferrer">Open DKS ↗</a>
          </div>
        </div>
        <ol>
          <li>In DKS, choose <b>Open .miz</b>. Select this file and switch from your wing to <b>Only me</b> before choosing <b>Open in editor</b>.</li>
          <li>Choose <b>More → Plan flights</b>. Select one side’s playable flights, then <b data-add>Add flights</b> → <b>Create Package</b>. Return via <b>Open plan</b>.</li>
          <li>Check each route and seat. Use <b>Update MIZ → Use linked mission</b> to download a separate copy for comparison.</li>
        </ol>
        <p data-state role="status"></p>
        <button type="button" data-retry hidden>Try again</button>
        <section data-controls hidden aria-label="Compare mission files">
          <div class="dks-flex">
            <label>Time basis
              <select data-basis>
                <option value="local">Local clock</option>
                <option value="mission">Since mission start</option>
                <option value="air">Since takeoff</option>
              </select>
            </label>
            <label class="dks-upload">Compare DKS export
              <input type="file" accept=".miz" aria-describedby="dks-processing">
            </label>
          </div>
          <p class="dks-help" id="dks-processing">Sortie Starter checks the files on its server. Nothing goes to DKS automatically. Limit 32 MiB per file.</p>
          <p class="dks-help" data-clock></p>
        </section>
        <section data-pages aria-label="Copy DKS kneeboard pages" hidden>
          <div class="dks-flex">
            <div>
              <strong>Keep the original flight data</strong>
              <p id="dks-pages-help">Add only aircraft-specific DKS kneeboard PNGs to a new .miz. Verify the pages match the original flight plan before sharing.</p>
            </div>
            <button type="button" data-copy-pages aria-describedby="dks-pages-help"></button>
          </div>
          <p role="status"></p>
        </section>
        <section data-inspector aria-label="Mission Inspector" hidden>
          <div class="dks-flex">
            <h3>Mission Inspector</h3>
            <button type="button" data-readiness-toggle aria-expanded="false" aria-controls="dks-readiness">Squadron readiness</button>
          </div>
          <p class="dks-help">These checks use the selected .miz files. Review the live package in DKS separately.</p>
          <div id="dks-readiness">
            <div data-readiness></div>
            <div class="dks-readiness-flights dks-readiness-detail"></div>
            <p class="dks-help dks-readiness-detail">Aircraft counts include playable flights and their AI support. Timed points include start and landing. Presets span all aircraft radios. Fuel shows each aircraft’s starting internal load, without a range estimate. A dash means unavailable or inapplicable.</p>
          </div>
        </section>
        <section data-report aria-label="Flight check"></section>
        <p class="dks-help">Before sharing a package link, check the actual pilot kneeboards, assigned seats and radio presets. File comparison cannot verify a live DKS plan or DCS flight.</p>
        <div class="dks-flex dks-audit">
          <p id="dks-campaign-help">Open SimTeam MCP audit files in a separate tab.</p>
          <a href="/dks-inspector" target="dks-campaign" rel="noopener noreferrer" aria-describedby="dks-campaign-help">Open campaign review ↗</a>
        </div>
      </div>`;
    const find = q => dialog.querySelector(q);
    const pending = new AbortController();
    const status = find('[data-state]');
    const select = find('[data-basis]');
    const input = find('input');
    const retry = find('[data-retry]');
    const download = find('[data-download]');
    const controls = find('[data-controls]');
    const panel = find('[data-report]');
    const pages = find('[data-pages]');
    const readinessToggle = find('[data-readiness-toggle]');
    readinessToggle.onclick = () => {
      const expand = readinessToggle.getAttribute('aria-expanded') !== 'true';
      readinessToggle.setAttribute('aria-expanded', String(expand));
    };
    const copy = find('[data-copy-pages]');
    const pageStatus = pages.querySelector('p[role=status]');
    let report, sourceUrl, pageSource;
    find('[data-label]').textContent = label;
    dialog.addEventListener('close', () => {
      pending.abort();
      pageSource = null;
      if (sourceUrl) URL.revokeObjectURL(sourceUrl);
      dialog.remove();
    }, {once:true});
    // The underlying Library drawer has a separate keyboard trap.
    dialog.addEventListener('keydown', event => event.stopPropagation());
    find('[data-close]').onclick = () => dialog.close();

    function refresh() {
      find('[data-clock]').textContent = {
        local:'Convert Zulu to mission local time. +1d means the following day. A dash means no time was available.',
        mission:'Elapsed from mission start, including each delayed start and ground preparation.',
        air:'Negative times show preparation before takeoff. A dash means the mission lacks a takeoff time or ETA.'
      }[select.value];
      return render(panel, report, select.value);
    }
    async function submit(endpoint, comparison) {
      const body = new FormData();
      body.append('mission', blob, filename);
      if (comparison) body.append('comparison', comparison, comparison.name);
      const response = await fetch(endpoint, {method:'POST', body, signal:pending.signal});
      await checkResponse(response);
      return response;
    }
    copy.onclick = async () => {
      if (!pageSource || copy.disabled) return;
      const selected = pageSource;
      copy.disabled = input.disabled = true;
      pageStatus.className = '';
      pageStatus.textContent = 'Adding kneeboard pages…';
      try {
        const response = await submit('/api/dks-pages', selected);
        const miz = await response.blob();
        if (await miz.slice(0, 4).text() !== 'PK\x03\x04') throw new Error('Expected a .miz archive.');
        if (!dialog.open || selected !== pageSource) return;
        const link = document.createElement('a');
        link.href = URL.createObjectURL(miz);
        link.download = filename.replace(/\.miz$/i, '') + '-with-DKS-pages.miz';
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
        pageStatus.textContent = 'Download started · ' + link.download;
      } catch (err) {
        if (!dialog.open || selected !== pageSource) return;
        pageStatus.className = 'dks-warning';
        pageStatus.textContent = 'Could not add pages. ' + err.message;
      } finally {
        copy.disabled = input.disabled = false;
      }
    };
    async function review(comparison) {
      pageSource = null;
      pages.hidden = true;
      pageStatus.textContent = '';
      input.disabled = true;
      select.disabled = true;
      retry.hidden = true;
      panel.replaceChildren();
      inspect(dialog, null);
      status.textContent = comparison ? 'Comparing files…' : 'Reading the mission…';
      status.className = '';
      try {
        if (!blob) {
          const response = await fetch(url, {mode:'same-origin', signal:pending.signal});
          await checkResponse(response);
          blob = await response.blob();
          filename = response.headers.get('Content-Disposition')?.match(/filename="?([^";]+)/i)?.[1]
            || 'mission.miz';
        }
        if (!dialog.open) return;
        if (!sourceUrl) {
          sourceUrl = URL.createObjectURL(blob);
          download.href = sourceUrl;
          download.download = filename;
          download.hidden = false;
          find('[data-file]').textContent = filename;
        }
        if (blob.size > MAX_BYTES || comparison?.size > MAX_BYTES)
          throw new Error('Choose a .miz of 32 MiB or smaller for each file.');
        const response = await submit('/api/dks-review', comparison);
        const result = await response.json();
        if (!dialog.open) return;
        report = result;
        inspect(dialog, report);
        const roster = report.flights;
        find('[data-add]').textContent = roster.length && roster.every(f => f.side === roster[0].side)
          ? 'Add ' + roster.length + (roster.length === 1 ? ' flight' : ' flights') : 'Add flights';
        controls.hidden = false;
        const summary = refresh();
        const count = report.page_count;
        if (comparison && report.comparison && Number.isInteger(count) && count > 0) {
          pageSource = comparison;
          copy.textContent = 'Download original + ' + count + ' DKS page' + (count === 1 ? '' : 's');
          pages.hidden = false;
        }
        status.textContent = comparison ? comparison.name + ' · ' + summary : '';
      } catch (err) {
        if (!dialog.open) return;
        // Never leave a prior successful comparison attached to a failed selection.
        if (report) {
          report.comparison = null;
          inspect(dialog, report);
          refresh();
        }
        status.className = 'dks-warning';
        status.textContent = (comparison ? 'Export not compared. ' : 'Mission not checked. ') + err.message;
        retry.hidden = !!comparison;
      } finally {
        input.disabled = false;
        select.disabled = false;
      }
    }
    input.onchange = () => {
      const file = input.files[0];
      if (!file) return;
      input.value = '';
      review(file);
    };
    retry.onclick = () => review();
    select.onchange = () => {
      const expanded = Array.from(panel.querySelectorAll('details'), d => d.open);
      refresh();
      panel.querySelectorAll('details').forEach((d, i) => { d.open = expanded[i]; });
    };
    document.body.append(dialog);
    dialog.showModal();
    review();
  }
  return {open};
})();
