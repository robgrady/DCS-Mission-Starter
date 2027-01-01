"""Native mission checks require neither DKS credentials nor a simulator."""
from copy import deepcopy

from fastapi.testclient import TestClient
import pytest

from server.app import app
from server.dks_review import review
from test_dks_review import _flight, _mission, _zip


def _parked(name='Dodge 1', number=1, base=4, spot=9, skill='Client'):
    group = _flight(name, skill)
    group['groupId'] = number
    group['route']['points'][1].update(type='TakeOffParkingHot', airdromeId=base)
    group['units'][1].update(unitId=number, parking=spot, parking_id=f'F{spot:02d}', payload={'fuel': '5510.5'})
    return group


def _find(report, area):
    return [item for item in report['findings'] if item['area'] == area]


def test_inspector_counts_saved_aircraft_and_points_and_keeps_scripts_private():
    lead = _parked(skill='Player')
    lead['units'][2] = deepcopy(lead['units'][1])
    lead['units'][2].update(unitId=2, skill='Excellent', parking=10, parking_id='F10')
    mission = _mission(lead)
    mission['date'] = dict(Year=1980, Month=6, Day=2)
    mission['triggers']['zones'][2] = {'name': 'private zone'}
    mission['trigrules'][2] = {'action': 'private script'}
    with TestClient(app) as client:
        response = client.post('/api/dks-review', files={'mission': ('example.miz', _zip(mission))})
    assert response.status_code == 200 and 'private' not in response.text
    report = response.json()['inspector']
    assert report['date'] == '1980-06-02'
    assert (report['players'], report['clients'], report['ai']) == (1, 0, 1)
    assert (report['triggers'], report['zones'], report['pages']) == (2, 1, 1)
    row, = report['flights']
    assert row == dict(name='Dodge 1', side='blue', group_id=1, aircraft='F-4E-45MC',
                       players=1, clients=0, ai=1, waypoints=3, timed=3, parking=['F09', 'F10'],
                       fuel_kg=[5510.5, 5510.5], presets=2, frequency=305.725)
    assert not report['needs_review'] and not report['findings']


def test_shared_net_is_a_note_and_parking_is_scoped_to_the_base_and_start():
    lead, other = _parked(), _parked('Ford 1', 2, base=7)
    report = review(_zip(_mission(lead, other)))['inspector']
    assert not report['needs_review'] and not _find(report, 'Parking')
    assert _find(report, 'Radios')[0]['level'] == 'note'
    other['route']['points'][1]['airdromeId'] = 4
    other['modulation'] = 1
    report = review(_zip(_mission(lead, other)))['inspector']
    assert report['needs_review'] and not _find(report, 'Radios')
    clash, = _find(report, 'Parking')
    assert clash['level'] == 'review' and 'Dodge 1' in clash['message'] and clash['flight'] == 'Ford 1'
    other['start_time'] = other['route']['points'][1]['ETA'] = 30
    report = review(_zip(_mission(lead, other)))['inspector']
    assert not report['needs_review'] and _find(report, 'Parking')[0]['level'] == 'note'


def test_unknown_data_is_never_invented_and_no_clients_gets_actionable_feedback():
    mission = _mission(_flight('AI', 'High'))
    mission['date'] = dict(Year=1980, Month=2, Day=31)
    empty = review(_zip(mission, 'KNEEBOARD/IMAGES/hidden.lua'))['inspector']
    assert empty['date'] is None and empty['pages'] == 0
    assert empty['needs_review'] and _find(empty, 'Crew')
    unknown = _flight()
    unknown.pop('frequency')
    unknown['units'][1].pop('Radio')
    unknown['units'][1]['payload'] = {'fuel': 'NaN'}
    unknown['lateActivation'] = True
    report = review(_zip(_mission(unknown)))['inspector']
    row, = report['flights']
    assert row['timed'] == 0 and row['presets'] == 0 and row['frequency'] is None
    assert row['fuel_kg'] == [None] and not row['parking']
    assert {i['area'] for i in report['findings']} == {'Radios', 'Fuel', 'Timing'}


def test_changed_fuel_and_parking_and_removed_gate_appear_on_returned_file_only():
    group = _parked()
    before = _zip(_mission(group))
    group['units'][1].update(parking=14, parking_id='F14', payload={'fuel': 0})
    group['route']['points'][2]['ETA'] = 0
    result = review(before, _zip(_mission(group)))
    assert not result['inspector']['needs_review']
    other = result['comparison']
    assert all(word in ' '.join(other['issues']) for word in ('internal fuel', 'parking', 'WP1'))
    inspector = other['inspector']
    assert inspector['needs_review'] and inspector['flights'][0]['timed'] == 2
    assert {i['area'] for i in inspector['findings']} == {'Fuel', 'Timing'}


def test_missing_route_and_duplicate_players_are_reported_separately():
    lead, other = _parked(skill='Player'), _parked('Ford 1', 2, spot=10, skill='Player')
    other.pop('route')
    inspector = review(_zip(_mission(lead, other)))['inspector']
    assert inspector['players'] == 2 and _find(inspector, 'Crew')
    assert _find(inspector, 'Route')[0]['flight'] == 'Ford 1'


@pytest.mark.parametrize('offset', [0, 10])
def test_matching_gate_requires_same_saved_position_and_time(offset):
    lead, other = _parked(), _parked('Ford 1', 2, spot=10)
    other['route']['points'][2]['ETA'] += offset
    mission = _mission(lead, other)
    mission['descriptionText'] = ('SQUADRON OPERATIONS\nLOCAL TOT 00:00:40+1\n'
                                  'Dodge 1\nFlight\nSTART 23:59:10 AIRBORNE 23:59:30 WP1 GATE\n'
                                  'Ford 1\nFlight\nSTART 23:59:10 AIRBORNE 23:59:30 WP1 GATE\n')
    result = review(_zip(mission))
    assert [f['target_source'] for f in result['flights']] == ['schedule', 'schedule']
    assert bool(_find(result['inspector'], 'Timing')) == (offset == 0)


def test_known_limits_only_and_later_wingman_over_capacity():
    group = _parked()
    group['units'][1].update(type='F-104G', payload={'fuel': 2709})
    group['units'][2] = deepcopy(group['units'][1])
    group['units'][2].update(unitId=2, parking=10, parking_id='F10')
    group['frequency'] = 127.5
    group['units'][2]['payload']['fuel'] = 5000
    report = review(_zip(_mission(group)))['inspector']
    assert len(_find(report, 'Radios')) == len(_find(report, 'Fuel')) == 1
    assert '2709 kg' in _find(report, 'Fuel')[0]['message']
    for unit in group['units'].values():
        unit['type'] = 'Unknown module'
    assert not review(_zip(_mission(group)))['inspector']['findings']
