"""One stand inventory and clearance rule for the visual editor and export."""
import math
from pathlib import Path

from .chart_context import runway_references, street_frame
from .dressing import (_measured_slot_heading, _verified_static_liveries,
                       airframe_box, stand_fits)
from .miz_edit import InvalidMission
from .placement import AirfieldKeepOut, slot_key
from .resolver import load_json, resolve


def flight_chart(map_key, field, stands, aircraft):
    """Flight picker uses the same east/south chart axes as the static editor."""
    length, span = airframe_box(aircraft)
    dimensions = dict(length=length, span=span)
    if not field:
        return dict(stands=[], references=[], dimensions=dimensions)
    measured = load_json("parking_headings").get(map_key, {}).get(field.name)
    rows = []
    for s in stands:
        angle = _measured_slot_heading(measured, s)
        rows.append(dict(id=s.crossroad_idx, name=str(s.slot_name), x=s.position.y, y=-s.position.x,
                         heading=angle, surveyed=angle is not None, length=s.length, width=s.width))
    return dict(stands=rows, references=runway_references(map_key, field.id), dimensions=dimensions)


def inventory(world, options):
    a = world.fields.get(options.get('field'))
    country = world.countries.get(options.get('country'))
    era = options.get('era')
    if not a or not country or era not in load_json('eras'):
        raise InvalidMission('Choose an airfield, country and era.')
    side = options['country'].split('-')[0]
    catalog = load_json('static_catalog')['types']
    default_refs = load_json('eras')[era][side]['parked_planes']
    refs = set(default_refs)
    refs.update('planes.'+k for k,v in catalog.items() if v['side'] == side
                and v['size'] != 'helo' and era in v['eras'])
    models = {}
    aircraft = {}
    for ref in sorted(refs):
        cls = resolve(ref)
        models[cls.id] = cls
        length, span = airframe_box(cls)
        aircraft[cls.id] = dict(label=catalog.get(ref.split('.')[1], {}).get('name', cls.id),
                                length=length, span=span, radius=math.hypot(length, span)/2+2,
                                paints=_verified_static_liveries(cls.id, country['name'], era, a.name))
    ko = AirfieldKeepOut(a, map_key=world.key)
    estimates = ko.slot_headings()
    field = world.headings.get(a.name)
    stands = []
    for s in a.parking_slots:
        if not s.airplanes:
            continue
        xy = (s.position.x, s.position.y)
        key = slot_key(s)
        angle = _measured_slot_heading(field, s)
        owner = world.claims.get((a.id, 'parking', str(s.crossroad_idx)))
        if not owner and world.is_reserved(a, s):
            owner = world.claims.get((a.id, 'parking_id', str(s.slot_name)), 'reserved')
        distance = min((math.dist(xy, pt)-r for pt,r in world.occupied), default=1e9)
        if not owner and distance <= 0:
            owner = 'occupied'
        allowed = [k for k,model in models.items() if not owner and stand_fits(model, s)
                   and distance >= aircraft[k]['radius']]
        if f'SS Ramp {a.id} {key}' in world.names:
            owner = 'occupied'
        if owner:
            allowed = []
        if not allowed and not owner:
            owner = 'clearance'
        unit = (world.parking_units.get((a.id, 'parking', str(s.crossroad_idx)))
                or world.parked_statics.get(xy)
                or world.parking_units.get((a.id, 'parking_id', str(s.slot_name))))
        stands.append(dict(length=s.length, width=s.width, shelter=s.shelter, unit=unit, id=key, name=str(s.slot_name), x=xy[1], y=-xy[0],
                           heading=angle if angle is not None else estimates.get(key, ko.runway_axis_heading()) % 360,
                           surveyed=angle is not None, owner=owner, fits=allowed))
    return dict(map=world.key, field=a.id, name=a.name, era=era, country=options['country'],
                preferred=[resolve(ref).id for ref in default_refs],
                street=street_frame(world.key, a.position.x, a.position.y),
                references=runway_references(world.key, a.id),
                bearing=ko.runway_axis_heading() if a.runways else None,
                stands=stands, aircraft=aircraft, runways=[r.name for r in a.runways])


def validate_shape(plan):
    if (not isinstance(plan, dict) or set(plan) != {'map','field','name','country','era','estimate','items','reserve'}
            or not all(isinstance(plan[k],str) for k in ('map','name','country','era'))
            or type(plan['field']) is not int or type(plan['estimate']) is not bool
            or not isinstance(plan['items'],list) or len(plan['items']) > 64
            or not isinstance(plan['reserve'],list) or len(plan['reserve']) > 500
            or not all(isinstance(k,str) for k in plan['reserve'])):
        raise InvalidMission('Invalid airfield plan. Reopen Visual Airfields.')
    used = set(plan['reserve'])
    for row in plan['items']:
        if (not isinstance(row,list) or len(row) != 4 or not isinstance(row[0],str)
                or not isinstance(row[1],str) or not isinstance(row[3],str)
                or row[0] in used or (row[2] is not None and
                (type(row[2]) not in (int,float) or not 0 <= row[2] < 360))):
            raise InvalidMission('Invalid aircraft, heading or reserved stand.')
        used.add(row[0])


def apply_plan(world, plan, report):
    validate_shape(plan)
    info = inventory(world, plan)
    stands = {s['id']: s for s in info['stands']}
    if (info['map'] != plan['map'] or info['name'] != plan['name']
            or any(k not in stands or stands[k]['owner'] for k in plan['reserve'])):
        raise InvalidMission('The airfield or reserved stands have changed. Review your plan.')
    for key, model, manual, paint in plan['items']:
        s = stands.get(key)
        if not s or s['owner'] or model not in s['fits']:
            raise InvalidMission(f'Stand {key} is unavailable or too small. Review your plan.')
        ac = info['aircraft'][model]
        if paint and paint not in ac['paints']:
            raise InvalidMission('Choose a listed livery for the aircraft, country and era.')
        estimated = manual is None and not s['surveyed']
        if estimated and not plan['estimate']:
            raise InvalidMission('Set a manual heading or allow estimates.')
        xy = (-s['y'], s['x'])
        if not world.clear(xy, ac['radius']):
            raise InvalidMission(f'Clearance conflict at stand {key}. Review your plan.')
        if not world.add_plane(world.countries[plan['country']], plan['field'], key, xy, model,
                        s['heading'] if manual is None else manual, paint, ac['radius']):
            raise InvalidMission('This static name already exists. Select a different stand.')
        report['parked'] += 1
        report['estimated'] += int(estimated)


def apply_builder(recipe, path, stats):
    from .mission_layers import process
    from .recipe import RecipeError
    try:
        report, data = process(Path(path).read_bytes(), {'parking':True, 'visual':recipe.visual_airfield})
    except (ValueError, KeyError, TypeError) as exc:
        raise RecipeError(f'Visual Airfields: {exc}') from exc
    if data:
        Path(path).write_bytes(data)
    stats['visual_airfield'] = report
