"""Extract a planning roster from native .miz data in the isolated upload worker.

Read literal tables only. A card can identify a planned gate and wheels-up time,
but never fills a missing native route or ETA in the incoming mission.
"""
from hashlib import sha256
from math import hypot, remainder, tau
import re

from missiongen.miz_edit import Document, InvalidMission, archive
from missiongen.resolver import load_json, resolve_terrain
from missiongen.workspace import _MAPS, _label, _number, _rows

from .dks_inspector import fuel_kg, inspect_mission

_SUPPORT = {'Refueling': 'Tanker', 'AWACS': 'AWACS', 'AFAC': 'FAC', 'FAC': 'FAC'}
_CLOCK = r'((?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\+1)?)'


def _seconds(stamp):
    h, m, s = map(int, stamp.removesuffix('+1').split(':'))
    return 3600 * h + 60 * m + s + (86400 if stamp.endswith('+1') else 0)


def _schedule(z, mission):
    # Native tables don't identify the chosen gate or a separate taxi period.
    # Read only the Sortie Starter schedule, never interpret dictionary Lua.
    file = 'l10n/DEFAULT/dictionary'
    text = mission.get('descriptionText') or ''
    if 'SQUADRON OPERATIONS' not in text and file in z.namelist():
        with z.open(file) as stream:
            text = stream.read(1024 * 1024).decode('utf-8', 'replace')
    block = text.partition('SQUADRON OPERATIONS')[2][:8192]
    lines = block.replace('\\\n', '\n').replace('\\n', '\n').splitlines()
    tot, roster = None, {}
    for i, line in enumerate(lines):
        if line.startswith('LOCAL') and (hit := re.search(r'TOT +' + _CLOCK, line)):
            tot = _seconds(hit[1])
        if i >= 2 and (hit := re.match('START ' + _CLOCK + ' +AIRBORNE ' + _CLOCK +
                                      r' +(WP\d{1,3}|STATION|GATE) ', line)):
            name = lines[i-2].partition('  ·  ')[0]
            gate = int(hit[3][2:]) if hit[3].startswith('WP') else None
            roster[name] = (_seconds(hit[1]), _seconds(hit[2]), gate)
    return tot, roster


def _fields(theatre):
    key = _MAPS.get(theatre)
    if not key:
        return {}
    terrain = resolve_terrain(load_json('maps')[key]['terrain_class'])()
    return {a.id: a.name for a in terrain.airports.values()}


def _groups(mission):
    for side in ('blue', 'red', 'neutrals'):
        for country in mission['coalition'].get(side, {}).get('country', {}).values():
            for kind in ('plane', 'helicopter'):
                for group in _rows(country.get(kind, {}).get('group', {})):
                    units = list(_rows(group.get('units', {})))
                    clients = sum(u.get('skill') in ('Player', 'Client') for u in units)
                    if units and (clients or group.get('task') in _SUPPORT):
                        yield group, side, units, clients


def _seconds_or_none(value):
    number = _number(value)
    return round(number) if number is not None and number >= 0 else None


def _flight(group, side, units, clients, report, fields, roster):
    lead, issues = units[0], []
    name = _label(group.get('name'), 'Unnamed flight')
    task = _label(group.get('task'))
    start = report['start']
    late = group.get('lateActivation') or group.get('uncontrolled')
    delay = None if late else _seconds_or_none(group.get('start_time', 0))
    spawn = start + delay if start is not None and delay is not None else None
    route = list(_rows(group.get('route', {}).get('points', {})))
    first = route[0] if route else {}
    field = first.get('airdromeId')
    base = fields.get(field) or (f'Airfield {field}' if field else None)
    if first.get('linkUnit') or first.get('helipadId'):
        base = 'Ship / helipad'
    air = first.get('type') == 'Turning Point' and not base
    if air:
        base = 'Airborne'
    if spawn is None:
        issues.append('No fixed start time.')
    takeoff = spawn if air else None
    gate = None
    if name in roster:
        planned_start, planned_takeoff, gate = roster[name]
        if planned_start == spawn and planned_takeoff >= planned_start:
            takeoff = planned_takeoff
        else:
            issues.append('Flight start disagrees with the embedded schedule.')
    points, nav, missing = [], [], []
    previous = takeoff if takeoff is not None else spawn
    for i, point in enumerate(route):
        kind = _label(point.get('type'))
        if i and kind != 'Land' and not kind.startswith('TakeOff'):
            nav.append(i)
        label = 'START' if not i else 'RECOVERY' if kind == 'Land' else f'WP{i}'
        elapsed = _seconds_or_none(point.get('ETA')) if spawn is not None else None
        if not i:
            if elapsed is not None and elapsed != delay:
                issues.append('Start point ETA differs from group start.')
            elapsed = delay
        elif not elapsed:
            # DCS writes zeroes for untimed routes. Never invent an ETA.
            elapsed = None
            missing.append(i)
        clock = start + elapsed if start is not None and elapsed is not None else None
        cumulative = None
        if i and clock is not None:
            if previous is not None and clock <= previous:
                issues.append(f'WP{i} time is out of order.')
            previous = clock
            if takeoff is not None and clock >= takeoff:
                cumulative = clock - takeoff
        x, y = _number(point.get('x')), _number(point.get('y'))
        if x is None or y is None:
            issues.append(f'WP{i} has no usable position.')
        points.append(dict(name=_label(point.get('name'), label), type=kind, clock=clock,
                           elapsed=elapsed, cum_s=cumulative, x=x, y=y, alt=_number(point.get('alt')),
                           speed=_number(point.get('speed')), locked=bool(point.get('ETA_locked'))))
    if not nav:
        issues.append('No in-flight route points.')
    if missing:
        issues.append('Missing native ETA at ' + ', '.join(f'WP{i}' for i in missing[:8]) +
                      (' and more.' if len(missing) > 8 else '.'))
    recovery = points[-1]['clock'] if points and points[-1]['type'] == 'Land' else None
    if clients and recovery is None:
        issues.append('No timed recovery.')
    if gate is not None and gate not in nav:
        issues.append('Scheduled gate is absent from the route.')
        gate = None
    source = 'schedule' if gate is not None else None
    if name not in roster and clients and nav:
        named = [i for i in nav if points[i]['name'].upper() in ('TARGET', 'OBJECTIVE', 'TGT')]
        gate, source = (named[0], 'name') if named else (nav[0], 'first waypoint')
    target = points[gate]['clock'] if gate is not None else None
    if len({u.get('type') for u in units}) > 1:
        issues.append('Mixed aircraft types in one group.')
    callsign = lead.get('callsign')
    if isinstance(callsign, dict):
        callsign = callsign.get('name')
    offset = target - report['tot'] if target is not None and report['tot'] is not None else None
    station = None
    if not clients:
        for i in nav:
            tasks = route[i].get('task', {}).get('params', {}).get('tasks', {})
            if points[i]['name'] == 'TRACK IN' or any(t.get('id') == 'Orbit' for t in tasks.values()):
                station = points[i]['clock']
                break
    return dict(name=name, side=side, slots=len(units), clients=clients, ai=len(units)-clients,
                role=task if clients else _SUPPORT[task], aircraft=_label(lead.get('type')),
                base=base, radio_call=_label(callsign), frequency=_number(group.get('frequency')),
                start=spawn, delay=delay, takeoff=takeoff, target=target, target_index=gate,
                target_source=source, offset=offset, recovery=recovery, on_station=station,
                points=points, issues=issues)


def _different(left, right, tolerance, *, radians=False):
    """Permit editor precision loss, never absence of a saved value."""
    if left is None or right is None:
        return left != right
    delta = left - right
    return abs(remainder(delta, tau) if radians else delta) > tolerance


def _moved(left, right):
    if any(p[k] is None for p in (left, right) for k in ('x', 'y')):
        return any(left[k] != right[k] for k in ('x', 'y'))
    return hypot(left['x']-right['x'], left['y']-right['y']) > 1


def _changed_start(before, after):
    if len(before) != len(after):
        return True
    return any(_moved(a, b) or _different(a['heading'], b['heading'], 1e-6, radians=True)
               for a, b in zip(before, after))


def _checks(group, units):
    """Keep native metadata only for internal comparison, never send scripts to the client."""
    points = list(_rows(group.get('route', {}).get('points', {})))
    pylons = [u.get('payload', {}).get('pylons', {}) for u in units]
    radios = [u.get('Radio', {}) for u in units]
    # A planner can add fuze options without changing stores, or clear
    # channel names while preserving the programmed frequencies.
    presets = {'human radio presets': {}, 'AI radio presets': {}}
    for i, (unit, sets) in enumerate(zip(units, radios)):
        kind = 'human radio presets' if unit.get('skill') in ('Client', 'Player') else 'AI radio presets'
        for radio, values in sets.items():
            if values.get('channels'):
                presets[kind][i, radio] = values['channels']
    return {
        'slots': [(u.get('skill'), u.get('type')) for u in units],
        'internal fuel': [fuel_kg(u) for u in units],
        'parking': [(u.get('parking'), u.get('parking_id')) for u in units],
        'IDs': (group.get('groupId'), [u.get('unitId') for u in units]),
        **presets,
        'radio metadata': {(i, r, k): v for i, sets in enumerate(radios)
                           for r, values in sets.items() for k, v in values.items() if k != 'channels'},
        'stores': [{n: p.get('CLSID') for n, p in stations.items()} for stations in pylons],
        'store settings': {(i, n, k): v for i, stations in enumerate(pylons)
                           for n, p in stations.items() for k, v in p.items() if k != 'CLSID'},
        'start position or heading': [{k: _number(u.get(k)) for k in ('x', 'y', 'heading')} for u in units],
        'waypoint metadata': [p.get('properties') for p in points],
        'callsigns': [u.get('callsign') for u in units],
        'route tasks': [p.get('task') for p in points],
        'route settings': [tuple(p.get(k) for k in ('alt_type', 'action', 'speed_locked',
                                                     'airdromeId', 'linkUnit', 'helipadId')) for p in points]
    }


def _snapshot(raw):
    with archive(raw) as z:
        if z.testzip() is not None:
            raise InvalidMission('The mission contains a damaged file.')
        mission = Document(z.read('mission').decode()).mission
        tot, roster = _schedule(z, mission)
        # Ignore regenerated .miz metadata and container timestamps. Keep the
        # archived resource inventory private and compare verified ZIP CRCs.
        resources = {f.filename: (f.file_size, f.CRC) for f in z.infolist()
                     if not f.is_dir() and f.filename not in
                     ('mission', 'warehouses', 'options', 'l10n/DEFAULT/dictionary')}
    theatre = _label(mission.get('theatre'))
    if not theatre or not isinstance(mission.get('coalition'), dict):
        raise InvalidMission('Expected a DCS mission with terrain and coalitions.')
    start = _seconds_or_none(mission.get('start_time'))
    report = dict(theatre=theatre, sha256=sha256(raw).hexdigest(), start=start, tot=tot,
                  flights=[], support=[], issues=[])
    fields = _fields(theatre)
    checks, count = {}, 0
    inspected = []
    groups = list(_groups(mission))
    sides = {side for _, side, _, clients in groups if clients}
    for group, side, units, clients in groups:
        if side not in sides:
            continue
        count += len(group.get('route', {}).get('points', {}))
        if count > 4096 or len(report['flights']) + len(report['support']) >= 128:
            raise InvalidMission('Review up to 128 flights and 4,096 route points per mission.')
        row = _flight(group, side, units, clients, report, fields, roster)
        report['flights' if clients else 'support'].append(row)
        key = (side, row['name'])
        if key in checks:
            row['issues'].append('Duplicate flight name. Match groups manually.')
        checks[key] = _checks(group, units)
        inspected.append((group, units, row))
        report['issues'].extend(f"{row['name']}: {message}" for message in row['issues'])
    if not report['flights']:
        report['issues'].append('No playable Player or Client flights.')
    if len(sides) > 1:
        report['issues'].append('Plan each coalition separately in DKS.')
    report['needs_review'] = bool(report['issues'])
    report['inspector'] = inspect_mission(mission, resources, inspected)
    compiled = dict(mission.get('trig', {}))
    # DKS writes an empty custom table on export even when no action exists.
    if compiled.get('custom') == {}:
        del compiled['custom']
    return report, checks, {
        'Mission date': mission.get('date'),
        'Editable triggers': mission.get('trigrules'),
        'Compiled triggers': compiled,
        'Trigger zones': mission.get('triggers'),
        'Resources (files, kneeboards or cartridges)': resources,
    }


def _compare(before, after):
    original, baseline, old_metadata = before
    returned, current, metadata = after
    issues = returned['issues']
    if original['theatre'] != returned['theatre']:
        issues.append('Theatre changed.')
    if original['tot'] != returned['tot']:
        issues.append('Embedded time on target changed or is missing.')
    if original['start'] != returned['start']:
        issues.append('Mission start time changed.')
    issues.extend(f'{key} changed.' for key in old_metadata if old_metadata[key] != metadata[key])
    for category in ('flights', 'support'):
        old = {(f['side'], f['name']): f for f in original[category]}
        new = {(f['side'], f['name']): f for f in returned[category]}
        for key, row in old.items():
            if key not in new:
                issues.append(f"{row['name']}: missing from the returned {category} roster.")
                continue
            other = new[key]
            changes = [k.replace('target_index', 'gate') for k in
                       ('aircraft', 'base', 'frequency', 'role', 'start', 'takeoff', 'target_index')
                       if row[k] != other[k]]
            for k, old_value in baseline[key].items():
                value = current[key][k]
                differs = (_changed_start(old_value, value) if k == 'start position or heading'
                           else old_value != value)
                if differs:
                    changes.append(k)
            if len(row['points']) != len(other['points']):
                changes.append('route length')
            for i, (left, right) in enumerate(zip(row['points'], other['points'])):
                if left['clock'] != right['clock']:
                    changes.append(f'WP{i} time')
                if (any(left[k] != right[k] for k in ('name', 'type', 'locked'))
                        or _moved(left, right)
                        or _different(left['alt'], right['alt'], 1)
                        or _different(left['speed'], right['speed'], 0.1)):
                    changes.append(f'WP{i} route data')
            if changes:
                message = 'Changed ' + ', '.join(changes[:12]) + (' and more.' if len(changes) > 12 else '.')
                other['issues'].append(message)
                issues.append(f"{row['name']}: {message}")
        issues.extend(f"{new[k]['name']}: added to the {category} roster." for k in new if k not in old)
    returned['needs_review'] = bool(issues)


def review(original, comparison=None, *, pages_only=False):
    from .dks_pages import eligible, append_pages
    pages = []
    before = _snapshot(original)
    result = before[0]
    result['comparison'] = None
    if comparison is not None:
        after = _snapshot(comparison)
        _compare(before, after)
        result['comparison'] = after[0]
        pages = eligible(original, comparison, before, after)
    result['page_count'] = len(pages)
    if pages_only:
        return {'page_count': len(pages)}, append_pages(original, comparison, pages)
    return result
