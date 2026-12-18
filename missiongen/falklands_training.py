"""Preserve the verified Falklands world, adding only the requested human flight."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile
from dcs import lua
from .recipe import RecipeError
from .terrain_bases import BASES, _read, _parse, _common, _ordered, _numbered


def _groups(mission):
    for side, coalition in mission['coalition'].items():
        for country in coalition['country'].values():
            for kind in ('plane', 'helicopter', 'vehicle', 'ship', 'static'):
                for group in country.get(kind, {}).get('group', {}).values():
                    yield side, country, kind, group


def prepare(builder, ctx):
    """Expose base services to the actual cockpit, comms card and document renderers."""
    base = BASES['falklands']
    source = _parse(base, _read(base))
    flights = {g['name']: g['frequency'] for _, _, kind, g in _groups(source) if kind == 'plane'}
    ctx.mission.terrain_frequencies = set(flights.values())
    for group, label, callsign, tacan, note in (
            ('Texaco-1', 'Tanker', 'Texaco', '98X', 'Boom, FL250'),
            ('Arco-1', 'Tanker 2', 'Arco', '79X', 'Drogue, FL250'),
            ('ATIS_MPA', 'ATIS', 'EGYP', '-', 'Mount Pleasant')):
        ctx.comms.add(label, callsign, f'{flights[group]:.3f}', tacan, note)
    ctx.stats.update(start_clock='14:50', threat_level='Peacetime training',
                     statics=sum(len(g['units']) for _, _, kind, g in _groups(source) if kind == 'static'),
                     sam_sites=[g['name'] for _, _, _, g in _groups(source) if g['name'].startswith('SAM ')],
                     support=['Texaco', 'Arco', 'Mount Pleasant ATIS', 'Second Creek Range'])
    ctx.mission.weather.qnh = source['weather']['qnh']
    builder._qnh_hpa = 1022  # METAR recorded in the source mission
    return source['coalition']['blue']['bullseye']


def _remap_ids(flight, groups):
    units = [u for g in groups for u in g['units'].values()]
    names = {i['name'] for i in groups + units}
    if any(o['name'] in names for o in [flight, *flight['units'].values()]):
        raise RecipeError('Flight name conflicts with Falklands training. Choose a different callsign.')
    ids = {'groupId': {flight['groupId']: max(g['groupId'] for g in groups) + 1},
           'unitId': {u['unitId']: i for i, u in enumerate(_ordered(flight['units']),
                        max(u['unitId'] for u in units) + 1)}}

    def visit(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in ids:
                    obj[key] = ids[key].get(value, value)
                else:
                    visit(value)
    visit(flight)


def add_flight(source, raw, generated, files, recipe):
    groups = list(_groups(generated))
    if len(groups) != 1 or generated['trigrules'] or generated['triggers'].get('zones'):
        raise RecipeError('Falklands training accepts one flight without extra groups, zones or triggers.')
    side, country, kind, flight = groups[0]
    if (side != 'blue' or kind not in ('plane', 'helicopter') or country['name'] != 'UK'
            or not any(u['skill'] in ('Client', 'Player') for u in flight['units'].values())):
        raise RecipeError('Falklands training requires a Blue player flight at Mount Pleasant.')
    mission = deepcopy(source)
    _remap_ids(flight, [g for _, _, _, g in _groups(source)])
    countries = mission['coalitions']
    countries['neutrals'] = _numbered(c for c in _ordered(countries['neutrals']) if c != country['id'])
    countries['blue'] = _numbered([*_ordered(countries['blue']), country['id']])
    blue = mission['coalition']['blue']['country']
    blue[max(blue) + 1] = dict(id=country['id'], name=country['name'], **{kind: {'group': {1: flight}}})
    for key in ('usedModules', 'requiredModules'):
        mission.setdefault(key, {}).update(generated.get(key, {}))
    if recipe.map_view:
        mission['map'] = generated['map']
        mission['forcedOptions'].update(generated['forcedOptions'])
    own = _common(mission)
    own['objects'] = _numbered(_ordered(own['objects']) + _ordered(_common(generated)['objects']))
    # Keep all original trigger rules, flags, warehouses, audio, scripts and
    # resource keys. No tenant-supplied scripts are accepted or executed.
    with ZipFile(BytesIO(raw)) as z:
        result = {n: z.read(n) for n in z.namelist() if n != 'mission'}
    key = 'l10n/DEFAULT/dictionary'
    texts = lua.loads(result[key].decode())['dictionary']
    added = lua.loads(files[key].decode())['dictionary']
    desc = mission['descriptionText']
    texts[desc] = added[generated['descriptionText']] + '\n\n' + texts[desc]
    result[key] = lua.dumps(texts, 'dictionary', indent=1).encode()
    return mission, result
