"""Shared contract for the Squadron Operations editor and native DCS build."""
import re
from dataclasses import replace

from . import aar, callsign, commplan, support_air
from .authoring import aircraft_type
from .authoring_catalog import entries
from .build_context import aircraft_in_era, CREW_OPS_TEMPLATES, _scenario_templates
from .precision import _number, validate_position
from .recipe import RecipeError
from .resolver import load_json
from .timing import parse_hhmm

ROLES = ('escort', 'cover', 'sead', 'strike', 'training', 'tanker', 'awacs')
PLAN = dict(session_minutes=120, tot=None, lead_delay=0, lead_target=None,
            lead_parking=[], lead_livery=None, lead_endurance=None, flights=[])
FLIGHT = dict(callsign=None, aircraft=None, role='escort', slots=1, clients=1,
              start='warm', home_airbase='home', parking=[], frequency=None,
              livery=None, loadout='standard', route='lead', waypoints=None,
              route_recovery='home', delay=0, offset=0, target=None, endurance=None,
              start_altitude=5000, start_speed=180, start_position=None)


def lead_call(r, western=None):
    table = load_json("callsigns")
    default = table.get('_fallback_' + r.coalition, {}).get('cs', 'Colt')
    wanted = r.callsign or table.get(r.aircraft, {}).get('cs', default)
    if western is False or (western is None and r.coalition == 'red' and callsign.is_bort(wanted)):
        return wanted if callsign.is_bort(wanted) else table.get('_fallback_red', {}).get('cs', '201')
    return callsign.dcs_name(wanted)


def support_catalog(r):
    tankers = [e['type'] for k, e in aar.TANKERS.items() if k != 'il78'
               if r.coalition == 'blue' and r.era in e['eras']]
    awacs = support_air.AWACS_TYPES.get(r.era, {}).get(r.coalition)
    surveillance = [awacs] if awacs else []
    if awacs and r.coalition == 'blue':
        from dcs.planes import E_2C
        surveillance.append(E_2C)
    return {role: [{'key': cls.__name__, 'label': cls.id} for cls in types]
            for role, types in [('tanker', tankers), ('awacs', surveillance)]}


def liveries(r, aircraft):
    rows = entries('liveries', aircraft, r.era)
    return [{'id': name, 'label': name} for name in sorted({x['livery_id'] for x in rows})]


def _bounded(value, lo, hi, label, *, integer=True):
    if not _number(value) or (integer and type(value) is not int) or not lo <= value <= hi:
        raise RecipeError(f'{label} must be {"an integer " if integer else ""}from {lo} to {hi}.')


def _settings(data, defaults):
    if not isinstance(data, dict) or set(data) - defaults.keys():
        raise RecipeError('Expected an object with only these fields: ' + ', '.join(defaults))
    return {**defaults, **data}


def _common(r, f, prefix, slots, start, aircraft):
    _bounded(f[prefix+'delay'], 0, 43200, 'Start delay (seconds)')
    for key, hi in [('endurance', 1440), ('target', 64)]:
        if f[prefix+key] is not None:
            _bounded(f[prefix+key], 1, hi, key)
    stands = f[prefix+'parking']
    if (not isinstance(stands, list) or len(stands) not in (0, slots)
            or any(type(i) is not int or i < 0 for i in stands) or len(set(stands)) != len(stands)):
        raise RecipeError('Select one distinct parking stand per aircraft or use automatic parking.')
    if stands and (start not in ('cold', 'warm') or (prefix and r.home_airbase == 'CARRIER')):
        raise RecipeError('Parking requires a cold or warm airfield start.')
    f[prefix+'parking'] = stands.copy()
    skin = f[prefix+'livery']
    if skin is not None and skin not in [x['id'] for x in liveries(r, aircraft)]:
        raise RecipeError(f'Choose a listed {aircraft} livery for this era.')


def _flight(r, data, n, plan, used):
    from .authored_route import validate_route
    from .map_bounds import check_position
    f = _settings(data, FLIGHT)
    if f['callsign'] not in callsign.pool() or f['callsign'] in used:
        raise RecipeError('Choose a different radio callsign for each flight, including the lead.')
    used.add(f['callsign'])
    key, role = f['aircraft'], f['role']
    if not isinstance(key, str) or len(key) > 80 or role not in ROLES:
        raise RecipeError('Choose a listed aircraft and flight role.')
    support = role in ('tanker', 'awacs')
    if support:
        if key not in [x['key'] for x in support_catalog(r)[role]]:
            raise RecipeError(f'{key} is unavailable for {role} on this side in this era.')
        for k, value in dict(start='air', slots=1, clients=0, route='local', route_recovery=None,
                             livery=None, loadout='standard').items():
            if k in data and data[k] != value:
                raise RecipeError('Support uses one AI aircraft, air start, local orbit and standard fit.')
            if k not in data:
                f[k] = value
        unit = None
    else:
        unit = aircraft_type(key)
        if not aircraft_in_era(key, load_json('eras')[r.era]):
            raise RecipeError(f'Choose an aircraft in service in {r.era}.')
    _bounded(f['slots'], 1, 4, 'Aircraft')
    _bounded(f['clients'], 0, f['slots'], 'Client aircraft')
    if unit is not None and f['slots'] > unit.group_size_max:
        raise RecipeError(f'{unit.id} supports at most {unit.group_size_max} aircraft per group.')
    _bounded(f['offset'], -3600, 3600, 'TOT offset (seconds)')
    if f['route'] not in ('lead', 'local', 'custom') or f['start'] not in ('cold', 'warm', 'air'):
        raise RecipeError('Select a valid route and start type.')
    if f['loadout'] not in ('standard', 'light', 'heavy', 'clean'):
        raise RecipeError('Choose a loadout preset or clean.')
    if f['offset'] and not plan['tot']:
        raise RecipeError('Set a common TOT before entering an offset.')
    if f['route'] == 'local' and (f['offset'] or f['target'] is not None):
        raise RecipeError('Local routes use start delay only. Clear the TOT offset and gate.')
    for k in ('home_airbase', 'route_recovery'):
        if f[k] is not None and (not isinstance(f[k], str) or not 1 <= len(f[k]) <= 120):
            raise RecipeError(f'{k} requires an airfield name.')
    f['home_airbase'] = f['home_airbase'] or 'home'
    if f['route'] == 'custom':
        if not isinstance(f['waypoints'], list):
            raise RecipeError('Add at least one custom waypoint.')
        validate_route(replace(r, waypoints=f['waypoints'], route_recovery=None, bb_route=False,
                               timing_anchor='takeoff', timing_at=None, timing_hold_min=0,
                               timing_coach=False, timing_package=False, squadron=None))
    elif f['waypoints'] is not None:
        raise RecipeError('Only a custom route can contain waypoints.')
    _bounded(f['start_altitude'], 1, 25000, 'Air start altitude (m)', integer=False)
    _bounded(f['start_speed'], 1, 1000, 'Air start speed (m/s)', integer=False)
    if f['start_position'] is not None:
        if f['start'] != 'air':
            raise RecipeError('A start position requires an air start.')
        validate_position(f['start_position'], 'start_position')
        check_position(f['start_position'], r.map, 'start_position')
    if 'frequency' not in data:
        from .saydo import in_band_flight_freqs
        f['frequency'] = (in_band_flight_freqs(unit, 251.0+n, 254.325)[0] if unit else 251.0+n)
    if not _number(f['frequency']):
        raise RecipeError('Frequency must be a number in MHz.')
    radio = commplan.validate({'flight_common': f['frequency']}, unit)
    if not radio['ok']:
        raise RecipeError(radio['errors'][0]['msg'])
    _common(r, f, '', f['slots'], f['start'], key)
    return f


def validate(r):
    tpl = _scenario_templates().get(r.template, {})
    if (r.formation or r.cq_ride or r.bb_bfm or r.check_ride or r.pattern_lineup
            or r.template in CREW_OPS_TEMPLATES or tpl.get('wk_ride') or tpl.get('formation')):
        raise RecipeError('Squadron Operations requires a regular lead flight. Fixed training owns its slots and route.')
    if r.player_slot not in (None, 'client') or r.separate_client_groups:
        raise RecipeError('Use multiplayer Client seats in one lead group for Squadron Operations.')
    p = _settings(r.squadron, PLAN)
    _bounded(p['session_minutes'], 15, 720, 'Session length (minutes)')
    if p['tot'] is not None and (not isinstance(p['tot'], str)
            or not re.fullmatch(r'[0-9]{2}:[0-9]{2}(:[0-9]{2})?', p['tot']) or parse_hhmm(p['tot']) is None):
        raise RecipeError('Enter the common TOT as a local HH:MM or HH:MM:SS clock.')
    if (p['tot'] or p['lead_delay']) and (r.timing_coach or r.timing_package or r.timing_anchor != 'takeoff'):
        raise RecipeError('Use a takeoff anchor and turn off the timing coach and AI timing package before retiming the lead.')
    _common(r, p, 'lead_', r.slots, r.start, r.aircraft)
    if not isinstance(p['flights'], list) or not 1 <= len(p['flights']) <= 5:
        raise RecipeError('Squadron Operations requires 1–5 additional flights.')
    used, flights = {lead_call(r)}, []
    for index, item in enumerate(p['flights'], 1):
        try:
            flights.append(_flight(r, item, index, p, used))
        except RecipeError as exc:
            raise RecipeError(f'Flight {index+1}: {exc}') from exc
    r.squadron = {**p, 'flights': flights}
    r.player_slot = 'client'
    if r.waypoints is None and (p['tot'] or p['lead_target'] or any(f['route']=='lead' for f in flights)):
        r.bb_route = True


def lead_stands(field, aircraft, r, count, fields):
    from .squadron_flights import available_stands
    stands = {s.crossroad_idx: s for s in available_stands(field, aircraft, r)}
    exact = r.squadron['lead_parking'] if r.squadron else r.start_parking
    claims = {n: lead_call(r) for n in exact or []}
    for flight in (r.squadron or {}).get('flights', []):
        if flight['home_airbase'] in ('home', field.name):
            for number in flight['parking']:
                if number in claims:
                    raise RecipeError(f"Duplicate parking stand ID {number} at {field.name} for "
                                      f"{claims[number]} and {flight['callsign']}. Choose another stand.")
                claims[number] = flight['callsign']
                stands.pop(number, None)
    if exact:
        for number in exact:
            if number not in stands:
                raise RecipeError(f'Lead parking stand ID {number} at {field.name} is reserved or incompatible. '
                                  'Choose another stand or return to automatic parking.')
    if len(stands) < count:
        hint = parking_hint(fields, field, aircraft, count, r)
        raise RecipeError(f'Lead parking at {field.name} is occupied, reserved or incompatible. {hint}')
    return [stands[i] for i in exact] if exact else list(stands.values())[:count]


def select_home(r, fields):
    """Keep named fields and explicit stands fixed. Only move an automatic home.

    Check every linked ramp flight in placement order against one set of stand
    IDs. Friendly airfields can have stands for helicopters only.
    """
    from .squadron_flights import available_stands
    home = fields[0]
    if r.home_airbase or r.start not in ('cold', 'warm') or r.visual_airfield:
        return home
    plan = r.squadron or {}
    flights = plan.get('flights', [])
    if plan.get('lead_parking') or any(f['home_airbase']=='home' and f['parking'] for f in flights):
        return home
    for field in fields:
        extras = [f for f in flights if f['start'] != 'air' and f['home_airbase'] in ('home', field.name)]
        used = {i for f in extras for i in f['parking']}
        sizes = [(r.aircraft, r.slots)] + [(f['aircraft'], f['slots']) for f in extras if not f['parking']]
        for key, count in sizes:
            free = [s.crossroad_idx for s in available_stands(field, aircraft_type(key), r)
                    if s.crossroad_idx not in used]
            if len(free) < count:
                break
            used.update(free[:count])
        else:
            return field
    return home


def parking_hint(fields, field, aircraft, count, r):
    from .squadron_flights import available_stands
    alternative = next((a for a in fields if a != field and
                        len(available_stands(a, aircraft, r)) >= count), None)
    return (f'Try {alternative.name} for {aircraft.id} or use an airborne start.'
            if alternative else 'Choose other stands or an airborne start.')
