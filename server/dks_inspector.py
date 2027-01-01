"""Readiness checks on native, literal DCS data. No planner or simulator calls."""
from math import isfinite
import re

from dcs.helicopters import helicopter_map
from dcs.planes import plane_map

from missiongen.workspace import _label, _mission_date, _rows

_PAGE = re.compile(r'KNEEBOARD/(?:[^/]+/)?IMAGES/[^/]+\.(?:png|jpe?g|bmp)', re.I)


def fuel_kg(unit):
    """DCS sometimes saves the payload's internal fuel mass as a decimal string."""
    value = unit.get('payload', {}).get('fuel')
    if isinstance(value, str) and len(value) <= 32:
        try:
            value = float(value)
        except ValueError:
            return None
    if type(value) in (int, float) and isfinite(value) and abs(value) <= 1e9:
        return value
    return None


def _stand(unit):
    # parking is the DCS terminal index. parking_id is the pilot-facing label.
    index = unit.get('parking')
    if type(index) is not int or index < 0:
        index = None
    label = _label(unit.get('parking_id'))[:32]
    return index, label or (f'Slot {index}' if index is not None else '—')


def _presets(unit):
    return sum(type(freq) in (int, float) and freq > 0
               for radio in unit.get('Radio', {}).values()
               for freq in (radio.get('channels') or {}).values())


def _issue_area(message):
    if 'aircraft types' in message or 'flight name' in message:
        return 'Crew'
    if 'position' in message or 'route' in message:
        return 'Route'
    return 'Timing'


def _count(table):
    return sum(type(k) is int for k in table) if isinstance(table, dict) else 0


def _parking(group, units, row, stands, starts, finding):
    # Slot numbers repeat across different airports. A delayed spawn can
    # legitimately reuse the same spot. Report one example of each issue.
    parking = []
    points, name = row['points'], row['name']
    conflicts = {}
    if points and points[0]['type'] in ('TakeOffParking', 'TakeOffParkingHot'):
        first = next(_rows(group['route']['points']))
        base = next(((k, first[k]) for k in ('linkUnit', 'helipadId', 'airdromeId')
                     if type(first.get(k)) is int and first[k] > 0), None)
        if not base:
            finding('Parking', 'Parking start lacks an airfield, ship or helipad reference. Check the start point.')
        for unit in units:
            index, label = _stand(unit)
            parking.append(label)
            if base and index is not None:
                key = base, index
                if key in stands:
                    same_start = starts.get((key, row['start']))
                    previous = same_start or stands[key]
                    level = 'review' if same_start else 'note'
                    conflicts.setdefault(level, (index, previous))
                stands[key] = name
                if row['start'] is not None:
                    starts[key, row['start']] = name
        for level, (index, previous) in conflicts.items():
            finding('Parking', f'Slot {index} also assigned to {previous}. Check ramp clearance.', level)
        if '—' in parking:
            finding('Parking', 'A parking start lacks a saved stand. Verify placement in the editor.', 'note')
    return parking


def _aircraft_limits(units, fuel, frequency, finding):
    # Compare only declared limits for an exact native type. Preset frequencies
    # alone cannot establish what a radio can tune. Mods may be absent here.
    fuel_warning, radio_warning = set(), set()
    for unit, kg in zip(units, fuel):
        kind = unit.get('type')
        if not isinstance(kind, str):
            continue
        model = plane_map.get(kind) or helicopter_map.get(kind)
        maximum = getattr(model, 'fuel_max', None)
        if kind not in fuel_warning and maximum and kg is not None and kg > maximum:
            finding('Fuel', f'{kg:g} kg exceeds the {_label(kind)} catalog value of {maximum:g} kg. Check the module version.')
            fuel_warning.add(kind)
        bands = getattr(model, 'radio_bands_mhz', ())
        if (kind not in radio_warning and bands and frequency and frequency > 0
                and not any(lo <= frequency <= hi for lo, hi in bands)):
            finding('Radios', f'{frequency:g} MHz falls outside the listed {_label(kind)} radio bands. Check the flight net.')
            radio_warning.add(kind)


def inspect_mission(mission, resources, roster):
    """Summarize the same playable and friendly support groups as the review."""
    day = _mission_date(mission)
    zones = mission.get('triggers') or {}
    report = dict(date=day.isoformat() if day else None,
                  triggers=_count(mission.get('trigrules')),
                  zones=_count(zones.get('zones') if isinstance(zones, dict) else {}),
                  pages=sum(bool(_PAGE.fullmatch(name.replace('\\', '/'))) for name in resources),
                  players=0, clients=0, ai=0, flights=[], findings=[], needs_review=False)
    stands, starts, frequencies, gates, group_ids = {}, {}, {}, {}, {}
    players = sum(u.get('skill') == 'Player' for _, units, _ in roster for u in units)
    clients = sum(row['clients'] for _, _, row in roster) - players
    if not players and not clients:
        report['findings'].append(dict(area='Crew', flight='', side='', level='review',
                                       message='Assign a Player or Client aircraft to fly this mission.'))
        report['needs_review'] = True

    for group, units, row in roster:
        name, side, points = row['name'], row['side'], row['points']

        def finding(area, message, level='review'):
            report['findings'].append(dict(area=area, flight=name, side=side, level=level, message=message))
            if level == 'review':
                report['needs_review'] = True

        for issue in row['issues']:
            finding(_issue_area(issue), issue)

        player_count = sum(u.get('skill') == 'Player' for u in units)
        if player_count and players > 1:
            finding('Crew', 'Multiple Player aircraft. Keep one for solo play or use Client for multiplayer.')
        elif player_count and clients:
            finding('Crew', 'This Player aircraft shares a mission with Client slots. Check the intended play mode.', 'note')
        group_id = group.get('groupId')
        if type(group_id) is not int or not 0 < group_id <= 2**53 - 1:
            group_id = None
        elif group_id in group_ids:
            finding('Crew', f'Group ID {group_id} also belongs to {group_ids[group_id]}. Assign a unique ID.')
        else:
            group_ids[group_id] = name

        # A shared flight frequency can be intentional. Compare like modulations.
        freq = row['frequency']
        if freq is None or freq <= 0:
            finding('Radios', 'No positive flight frequency. Confirm the flight net before briefing.')
        else:
            modulation = group.get('modulation', 0)
            if type(modulation) is int:
                net = side, freq, modulation
                if net in frequencies:
                    finding('Radios', f'{freq:g} MHz also used by {frequencies[net]}. Confirm a shared net.', 'note')
                else:
                    frequencies[net] = name
        presets = [_presets(u) for u in units]
        if any(not count and u.get('skill') in ('Player', 'Client') for u, count in zip(units, presets)):
            finding('Radios', 'Some playable aircraft have no saved presets. Check module defaults or brief manual tuning.', 'note')

        # Check only actual scheduled gates. A shared first waypoint is often
        # the origin of a departure procedure, even for unrelated flights.
        if row['target_source'] == 'schedule' and row['target'] is not None:
            point = points[row['target_index']]
            if point['x'] is not None and point['y'] is not None:
                gate = side, point['x'], point['y'], row['target']
                if gate in gates:
                    finding('Timing', f'Same gate position and time as {gates[gate]}. Brief altitude or time separation.', 'note')
                else:
                    gates[gate] = name

        parking = _parking(group, units, row, stands, starts, finding)
        fuel = [fuel_kg(u) for u in units]
        if any(kg is not None and kg <= 0 for kg in fuel):
            finding('Fuel', 'An aircraft has zero or negative internal fuel. Check its payload before launch.')
        _aircraft_limits(units, fuel, freq, finding)
        if None in fuel:
            finding('Fuel', 'Internal fuel missing or unreadable. Confirm the starting load.', 'note')

        flight = dict(name=name, side=side, group_id=group_id, aircraft=row['aircraft'],
                      players=player_count, clients=row['clients'] - player_count, ai=row['ai'],
                      waypoints=len(points), timed=sum(p['clock'] is not None for p in points),
                      parking=parking, fuel_kg=fuel, presets=sum(presets), frequency=freq)
        report['flights'].append(flight)
        for key in ('players', 'clients', 'ai'):
            report[key] += flight[key]
    return report
