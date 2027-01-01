"""Additive layers for an authored mission. Never regenerate the exercise."""
from copy import deepcopy
import math
import random

from dcs.countries import country_dict

from . import terrain_bases as bases
from .dressing import (AUTO_CAP_PER_FIELD, _measured_slot_heading, _pick_livery,
                       airframe_box, stand_fits)
from .miz_edit import Document, InvalidMission, Table, archive, copy_archive
from .packfmt import _THEATRE_MAP
from .placement import AirfieldKeepOut, slot_key
from .resolver import load_json, resolve, resolve_terrain


def put(table, key, value):
    if isinstance(table, Table):
        table.insert(key, value)
    else:
        table[key] = value


def child(table, key):
    if key not in table:
        put(table, key, {})
    return table[key]


def append(table, value):
    put(table, max(table, default=0) + 1, value)


def groups(country):
    for category in ('plane', 'helicopter', 'ship', 'vehicle', 'static'):
        yield from country.get(category, {}).get('group', {}).values()


def pos(u):
    return float(u['x']), float(u['y'])


def _stand_unit(u):
    angle = u.get('heading')
    return dict(name=str(u.get('name', ''))[:64], model=str(u.get('type', ''))[:40],
                livery=str(u.get('livery_id') or '')[:160],
                heading=round(math.degrees(angle) % 360, 1) % 360
                if type(angle) in (float, int) and math.isfinite(angle) else None)


def scenery(source):
    for side in ('blue', 'red'):
        for country in source['coalition'].get(side, {}).get('country', {}).values():
            for g in country.get('static', {}).get('group', {}).values():
                if g.get('dead') or len(g['units']) != 1:
                    continue
                u = next(iter(g['units'].values()))
                if (u['category'] not in ('Planes', 'Helicopters', 'Cargos')
                        and 'linkUnit' not in u and 'linkUnit' not in g):
                    yield side, country['id'], g, u


class Layers:
    def __init__(self, doc):
        m = self.m = doc.mission
        self.key = {**_THEATRE_MAP, 'Iraq': 'iraq', 'Sinai': 'sinai'}.get(m['theatre'])
        if not self.key:
            raise InvalidMission("No placement data for this terrain.")
        cfg = load_json('maps')[self.key]
        terrain = resolve_terrain(cfg['terrain_class'])()
        self.headings = load_json('parking_headings').get(self.key, {})
        self.fields = {a.id: a for a in terrain.airports.values()
                       if any(s.airplanes for s in a.parking_slots)}
        self.countries = {}
        self.names, self.reserved, self.occupied = set(), set(), []
        self.last_id = 0
        for t in doc.tables:
            for k in ('groupId', 'unitId'):
                if k in t and type(t[k]) is int:
                    self.last_id = max(t[k], self.last_id)
            if 'name' in t:
                self.names.add(t['name'])
        self.claims = {}
        self.parking_units = {}
        self.parked_statics = {}
        preferred = None
        for side in ('blue', 'red', 'neutrals'):
            for c in m['coalition'].get(side, {}).get('country', {}).values():
                identity = f"{side}-{c['id']}"
                if side != 'neutrals':
                    self.countries[identity] = c
                for g in groups(c):
                    start = g.get('route', {}).get('points', {}).get(1, {}).get('airdromeId')
                    for u in g['units'].values():
                        self.occupied.append((pos(u), 20))
                        # Statics have no parking ID. A prior editor export is
                        # anchored at the native stand coordinates. Never infer
                        # occupancy from a label alone or unlock the aircraft.
                        if u.get('category') == 'Planes':
                            self.parked_statics[pos(u)] = _stand_unit(u)
                        for attr in ('parking', 'parking_id'):
                            if u.get(attr) is not None:
                                claim = (start, attr, str(u[attr]))
                                self.reserved.add(claim)
                                self.parking_units[claim] = _stand_unit(u)
                                self.claims[claim] = 'player' if u.get('skill') in ('Player','Client') else 'AI'
                        if (u.get('skill') in ('Client', 'Player') and side != 'neutrals'
                                and (preferred is None or u['skill'] == 'Player')):
                            preferred = (identity, start, pos(u))
        # Empty Mission Editor templates list coalition members separately.
        # Only materialize their unit container when actually placing a static.
        self.inactive = {}
        for side in ('blue', 'red'):
            for cid in m.get('coalitions', {}).get(side, {}).values():
                identity = f"{side}-{cid}"
                if identity not in self.countries and cid in country_dict:
                    c = dict(id=cid, name=country_dict[cid].name)
                    self.countries[identity] = c
                    self.inactive[id(c)] = side
        year = m.get('date', {}).get('Year')
        self.era = 'modern' if not year or year >= 1992 else 'wwii' if year <= 1946 else 'coldwar'
        field = preferred[1] if preferred else None
        if preferred and field not in self.fields and self.fields:
            field = min(self.fields, key=lambda i: math.dist(preferred[2],
                        (self.fields[i].position.x, self.fields[i].position.y)))
        self.info = dict(terrain=cfg['label'], year=year, era=self.era, field=field,
                         country=preferred[0] if preferred else None,
                         countries={k: c['name'] for k, c in self.countries.items()},
                         fields=[], edition=None, drawings=0, statics=0)
        # A late activation or client slot can claim a stand even when its
        # saved x/y is elsewhere. Protect those coordinates from scenery too.
        for airport in self.fields.values():
            for s in airport.parking_slots:
                if self.is_reserved(airport, s):
                    self.occupied.append(((s.position.x, s.position.y), 20))
        self.objects, self.statics = [], []
        base = bases.BASES.get(self.key)
        if base:
            try:
                source = bases._parse(base, bases._read(base))
            except bases.RecipeError:
                return
            self.objects = [obj for obj in bases._common(source)['objects'].values()
                            if self.key != 'falklands' or not any(
                                tag in obj['name'] for tag in ('-AAR-', '-REFUEL-', '-RRH-'))]
            self.statics = list(scenery(source))
            self.info.update(edition=base.edition, drawings=len(self.objects), statics=len(self.statics))

    def inspect(self):
        for a in sorted(self.fields.values(), key=lambda a: a.name):
            slots = [s for s in a.parking_slots if s.airplanes]
            measured = sum(_measured_slot_heading(self.headings.get(a.name), s) is not None
                           for s in slots)
            self.info['fields'].append(dict(id=a.id, name=a.name, surveyed=measured, total=len(slots)))
        return self.info

    def is_reserved(self, airport, slot):
        return any((field, attr, str(value)) in self.reserved
                   for field in (airport.id, None)
                   for attr, value in [('parking', slot.crossroad_idx),
                                       ('parking_id', slot.slot_name)])

    def clear(self, xy, radius):
        return all(math.dist(xy, pt) >= radius + r for pt, r in self.occupied)

    def place(self, country, g, u, name, radius):
        if name in self.names or name+'-1' in self.names:
            return False
        side = self.inactive.pop(id(country), None)
        if side:
            append(child(child(self.m['coalition'], side), 'country'), country)
        self.last_id += 2
        u.update(name=name+'-1', unitId=self.last_id)
        g.update(name=name, groupId=self.last_id-1, units={1:u})
        append(child(child(country, 'static'), 'group'), g)
        self.names.update([name, name+'-1'])
        self.occupied.append((pos(u), radius))
        return True

    def add_scenery(self, report):
        if not self.info['edition']:
            raise InvalidMission("No verified Dark_S3ntry template for this terrain.")
        layers = child(child(self.m, 'drawings'), 'layers')
        common = next((v for v in layers.values() if v.get('name') == 'Common'), None)
        if common is None:
            common = {'name': 'Common', 'visible': True, 'objects': {}}
            append(layers, common)
        objects = child(common, 'objects')
        existing = {v.get('name') for layer in layers.values()
                    for v in layer.get('objects', {}).values()}
        index = max(objects, default=0)
        for obj in self.objects:
            if obj['name'] not in existing:
                index += 1
                put(objects, index, obj)
                report['drawings'] += 1
        # Preserve the template author's adjacent formations. Check against the
        # uploaded world only, then protect every new object from ramp placement.
        prior = self.occupied.copy()
        for side, cid, g, u in self.statics:
            country = self.countries.get(f'{side}-{cid}')
            if country is None:
                country = next((c for k,c in self.countries.items() if k.startswith(side+'-')), None)
            if country is None or any(math.dist(pos(u), pt) < 4+r for pt,r in prior) or u['name'] in self.names:
                continue
            if self.place(country, deepcopy(g), deepcopy(u), f"SS S3 {g['groupId']}", 4):
                report['statics'] += 1
        report['skipped'] = len(self.objects)+len(self.statics)-report['statics']-report['drawings']

    def add_plane(self, country, field_id, key, xy, model, angle, paint, radius):
        point = dict(x=xy[0], y=xy[1], alt=0, speed=0, action='', name='',
                     formation_template='', type='')
        g = dict(x=xy[0], y=xy[1], heading=0, dead=False, hidden=False,
                 linkOffset=False, hiddenOnPlanner=False, hiddenOnMFD=False,
                 route={'points': {1: point}})
        u = dict(x=xy[0], y=xy[1], heading=math.radians(angle),
                 canCargo=False, category='Planes', type=model)
        if paint:
            u['livery_id'] = paint
        return self.place(country, g, u, f'SS Ramp {field_id} {key}', radius)

    def park(self, opts, report):
        a = self.fields.get(opts.get('field'))
        identity = opts.get('country')
        country = self.countries.get(identity)
        cap = AUTO_CAP_PER_FIELD['static'].get(opts.get('density'))
        era = opts.get('era', self.era)
        eras = load_json('eras')
        if a is None or country is None or not cap or era not in eras:
            raise InvalidMission("Choose a listed airfield, country, density and era.")
        side = identity.split('-')[0]
        planes = [resolve(ref) for ref in eras[era][side]['parked_planes']]
        rng = random.Random(a.id)
        slots = [s for s in a.parking_slots if s.airplanes]
        rng.shuffle(slots)
        angles = {slot_key(s): _measured_slot_heading(self.headings.get(a.name), s) for s in slots}
        slots.sort(key=lambda s: angles[slot_key(s)] is None)
        estimates = None
        prefix = f'SS Ramp {a.id} '
        remaining = cap - sum(isinstance(n, str) and n.startswith(prefix) and not n.endswith('-1')
                              for n in self.names)
        for s in slots:
            if remaining <= 0:
                break
            if self.is_reserved(a, s):
                continue
            angle = angles[slot_key(s)]
            estimated = angle is None
            if estimated:
                if opts.get('estimate') is not True:
                    continue
                if estimates is None:
                    keepout = AirfieldKeepOut(a, map_key=self.key)
                    estimates = keepout.slot_headings()
                angle = estimates.get(slot_key(s), keepout.runway_axis_heading())
            xy = (s.position.x, s.position.y)
            rng.shuffle(planes)
            for plane in planes:
                radius = math.hypot(*airframe_box(plane))/2 + 2
                if not stand_fits(plane,s) or not self.clear(xy, radius):
                    continue
                paint = _pick_livery(plane.id, country['name'], rng, era=era, base=a.name)
                if self.add_plane(country, a.id, slot_key(s), xy, plane.id, angle, paint, radius):
                    report['parked'] += 1
                    report['estimated'] += int(estimated)
                    remaining -= 1
                break


def process(raw, opts):
    with archive(raw) as z:
        doc = Document(z.read('mission').decode())
        if 'theatre' in z.namelist() and z.read('theatre').decode().strip() != doc.mission['theatre']:
            raise InvalidMission("Terrain identifiers disagree. Re-save in the Mission Editor.")
        if opts and opts.get('workspace') is True:
            from .workspace import mission_workspace
            return mission_workspace(doc.mission), b''
        layers = Layers(doc)
        if opts is None:
            return layers.inspect(), b''
        report = dict(parked=0, estimated=0, drawings=0, statics=0, skipped=0)
        if opts.get('scenery') is True:
            layers.add_scenery(report)
        if opts.get('layout') is True:
            from .visual_airfields import inventory
            return inventory(layers, opts), b''
        if opts.get('parking') is True:
            if 'visual' in opts:
                from .visual_airfields import apply_plan
                plan = opts['visual']
                if not isinstance(plan, dict) or any(k in opts and opts[k] != plan.get(k)
                                                     for k in ('country','field','era','estimate')):
                    raise InvalidMission('Settings changed. Reopen Visual Airfields.')
                apply_plan(layers, plan, report)
            else:
                layers.park(opts, report)
        elif opts.get('scenery') is not True:
            raise InvalidMission("Select at least one layer.")
        if not any(report[k] for k in ('parked','drawings','statics')):
            return report, b''
        return report, copy_archive(z, doc.render())
