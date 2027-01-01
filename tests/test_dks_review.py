"""Saved-file DKS handoff checks. These tests make no live connector calls."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from dcs import lua
from fastapi.testclient import TestClient
import pytest

from missiongen import Recipe
from missiongen.builder import StarterBuilder
from server import dks_routes
from server.app import app
from server.dks_review import review


def _zip(mission, extra='KNEEBOARD/IMAGES/01.png'):
    raw = BytesIO()
    with ZipFile(raw, 'w') as z:
        z.writestr('mission', mission if isinstance(mission, str) else lua.dumps(mission, 'mission'))
        z.writestr(extra, b'unchanged')
    return raw.getvalue()


def _flight(name='Dodge 1', skill='Client'):
    return dict(name=name, groupId=7, start_time=0, frequency=305.725,
                units={1: dict(skill=skill, unitId=13, type='F-4E-45MC', callsign={'name': 'Dodge11'},
                               Radio={1: {'channels': {1: 305.725}}})},
                route=dict(points={1: dict(x=0, y=0, type='Turning Point', ETA=0),
                                   2: dict(x=8000, y=100, type='Turning Point', name='GATE', ETA=90),
                                   3: dict(x=15000, y=100, type='Land', ETA=190)}))


def _mission(*groups):
    return dict(start_time=86350, theatre='SinaiMap', trig={'actions': {1: 'sensitive text'}},
                trigrules={1: dict(action='original')}, triggers={'zones': {}},
                coalition={'blue': dict(country={1: dict(plane=dict(group=dict(enumerate(groups, 1))))})})


def test_read_actual_four_flight_archive_from_multipart(tmp_path):
    recipe = Recipe.from_dict(dict(map='caucasus', era='modern', aircraft='F_14B_U', callsign='Dodge',
        home_airbase='Kutaisi', slots=2, player_slot='client', start='cold', start_time='09:00:00',
        mission_kind='open', seed=424, bb_route=True, bb_tanker=False, bb_awacs=False, bb_dressing=False,
        bb_targets=False, bb_kneeboard=False, bb_sams=False, bb_ambient=True,
        squadron=dict(tot='09:30:00', flights=[
            dict(aircraft='F_16C_50', callsign='Colt', role='cover', slots=2, clients=1,
                 home_airbase='Batumi', frequency=254.5, start='warm', offset=-120, route='lead'),
            dict(aircraft='FA_18C_hornet', callsign='Ford', role='training', slots=2, clients=2,
                 frequency=253, start='cold', offset=90, route='lead'),
            dict(aircraft='KC_135', callsign='Chevy', role='tanker', clients=0, slots=1,
                 start='air', delay=360, route='local', frequency=258.5)])))
    path = tmp_path / 'original.miz'
    builder = StarterBuilder(recipe)
    builder.build().save(str(path))
    raw = path.read_bytes()
    with TestClient(app) as client:
        r = client.post('/api/dks-review', files={'comparison': ('return.miz', raw),
                                                  'mission': ('original.miz', raw)})
        assert r.status_code == 200, r.text[:180]
        assert r.headers['cache-control'] == 'no-store'
    data = r.json()
    assert data['sha256'] == data['comparison']['sha256'] == sha256(raw).hexdigest()
    assert not data['needs_review'] and not data['comparison']['needs_review'], data['issues']
    assert data['start'] == 9 * 3600 and data['tot'] == 34200
    assert [f['offset'] for f in data['flights']] == [0, -120, 90]
    assert [f['clients'] for f in data['flights']] == [2, 1, 2]
    assert [f['ai'] for f in data['flights']] == [0, 1, 0]
    assert [f['base'] for f in data['flights']] == ['Kutaisi', 'Batumi', 'Kutaisi']
    assert len(data['support']) == 1
    tanker, = data['support']
    assert (tanker['role'], tanker['radio_call'], tanker['frequency']) == ('Tanker', 'Texaco41', 258.5)
    expected = builder.context.stats['squadron']['flights']
    assert tanker['on_station'] == expected[-1]['on_station']
    for row, reference in zip(data['flights'], expected[:3], strict=True):
        for key in ('start', 'takeoff', 'target_index', 'target', 'recovery', 'frequency', 'radio_call'):
            assert row[key] == reference[key]
        for point, plan in zip(row['points'][1:], reference['points'][1:], strict=True):
            for key in ('elapsed', 'clock', 'cum_s'):
                assert point[key] == plan[key]


@pytest.mark.parametrize('empty', [False, True])
def test_two_group_roster_never_masks_missing_plans(empty):
    groups = [_flight('Dodge 1'), _flight('Springfield 1')]
    for group in groups:
        for point in group['route']['points'].values():
            point['ETA'] = 0
        if empty:
            group.pop('route')
    data = review(_zip(_mission(*groups)))
    assert data['needs_review'] and len(data['flights']) == 2
    assert len(data['issues']) == 4
    for f in data['flights']:
        assert f['target'] is None and f['recovery'] is None
        assert 'No timed recovery.' in f['issues']
        assert any(('route' if empty else 'ETA') in i for i in f['issues'])


def test_preserves_midnight_clock_and_unknown_times():
    group = _flight(skill='Player')
    data = review(_zip(_mission(group)))
    f, = data['flights']
    assert not data['needs_review'] and data['comparison'] is None
    assert f['target'] == 86440 and f['recovery'] == 86540
    assert f['clients'] == 1 and f['points'][1]['cum_s'] == 90
    group['lateActivation'] = True
    after = review(_zip(_mission(group)))
    assert after['needs_review'] and after['flights'][0]['takeoff'] is None
    assert all(p['clock'] is None for p in after['flights'][0]['points'])


def test_clock_role_preset_resource_and_trigger_drift_in_returned_copy():
    original = _flight()
    other = deepcopy(original)
    other['units'][2] = dict(skill='High', type='F-4E-45MC')
    other['units'][1]['Radio'][1]['channels'][1] = 251
    other['route']['points'][2].update(ETA=211, y=520)
    after = _mission(other)
    after['trigrules'] = {}
    after['trig'] = {}
    data = review(_zip(_mission(original, _flight('Colt 1'))), _zip(after, 'DTC/test.dtc'))
    changed = data['comparison']
    assert not data['needs_review'] and changed['needs_review']
    assert changed['flights'][0]['issues'] and not data['flights'][0]['issues']
    summary = ' '.join(changed['issues'])
    for term in ('Editable triggers', 'Compiled triggers', 'Resources', 'Colt 1', 'slots',
                 'WP1 route data', 'WP1 time', 'radio presets', 'out of order'):
        assert term in summary
    assert 'sensitive text' not in str(data)


def test_upload_bounds_no_extra_fields_or_executable_lua(monkeypatch):
    with TestClient(app) as client:
        def post(*parts):
            return client.post('/api/dks-review', files=list(parts))
        original = _zip(_mission(_flight()))
        item = ('mission', ('orig.miz', original))
        assert client.post('/api/dks-review', content=b'nope').status_code == 415
        assert post(('mission', ('orig.miz', b'bad zip'))).status_code == 400
        assert post(item, item).status_code == 400
        assert post(item, ('unknown', ('x', b'file'))).status_code == 400
        assert post(item, ('comparison', ('x.miz', _zip('mission={} return 1')))).status_code == 422
        assert post(('mission', ('x.miz', _zip(_mission(_flight()), '../outside')))).status_code == 422
        assert post(item).json()['comparison'] is None
        monkeypatch.setattr(dks_routes, 'LIMIT', len(original) - 1)
        assert post(item).status_code == 413


def test_no_mission_clock_is_reported_without_guessing_or_using_opposing_support():
    mission = _mission(_flight())
    mission.pop('start_time')
    opposition = _flight('Overlord', 'High')
    opposition['task'] = 'AWACS'
    mission['coalition']['red'] = _mission(opposition)['coalition']['blue']
    data = review(_zip(mission))
    assert data['needs_review'] and data['support'] == []
    assert len(data['flights']) == 1
    assert all(point['clock'] is None for point in data['flights'][0]['points'])


def test_truncated_second_file_never_returns_original_only_result():
    body = (b'--test\r\nContent-Disposition: form-data; name="mission"; filename="a.miz"\r\n\r\n'
            + _zip(_mission(_flight())) +
            b'\r\n--test\r\nContent-Disposition: form-data; name="comparison"; filename="b.miz"\r\n\r\nPK')
    with TestClient(app) as client:
        response = client.post('/api/dks-review', content=body,
                               headers={'content-type': 'multipart/form-data; boundary=test'})
        assert response.status_code == 400


def test_roundtrip_ignores_only_precision_and_empty_custom_triggers():
    original = _flight()
    original['units'][1].update(x=152, y=118, heading=5.5654129268137)
    original['route']['points'][2].update(alt=6000, speed=222.22222222)
    other = deepcopy(original)
    other['units'][1].update(x=152.035, heading=-0.7177723803658477)
    other['route']['points'][2].update(x=8000.031, alt=5999.988, speed=222.24)
    returned = _mission(other)
    returned['trig']['custom'] = {}
    before = _zip(_mission(original))
    assert not review(before, _zip(returned))['comparison']['issues']
    returned['trig']['custom'][1] = 'added'
    other['units'][1]['heading'] += 0.01
    other['route']['points'][2].update(ETA=0, name='NEW GATE')
    issues = ' '.join(review(before, _zip(returned))['comparison']['issues'])
    for term in ('Compiled triggers', 'start position or heading', 'Missing native ETA', 'WP1 time',
                 'WP1 route data'):
        assert term in issues


@pytest.mark.parametrize('key,value', [('x', 8002), ('alt', 6002), ('speed', 222.4), ('speed', None)])
def test_substantive_route_changes_survive_roundoff_filter(key, value):
    original = _flight()
    original['route']['points'][2].update(alt=6000, speed=222.2)
    other = deepcopy(original)
    other['route']['points'][2][key] = value
    data = review(_zip(_mission(original)), _zip(_mission(other)))
    assert 'WP1 route data' in ' '.join(data['comparison']['issues'])


def test_dks_store_and_radio_metadata_separate_from_load_and_frequency_changes():
    original = _flight()
    original['units'][1]['payload'] = {'pylons': {1: {'CLSID': 'original'}}}
    original['route']['points'][2]['properties'] = {'steer': 2}
    original['units'][2] = deepcopy(original['units'][1])
    original['units'][2].update(unitId=14, skill='High')
    before = _zip(_mission(original))
    other = deepcopy(original)
    other['units'][1]['payload']['pylons'][1]['settings'] = {'setting': 1}
    other['units'][1]['Radio'][1]['channelsNames'] = {1: 'New name'}
    other['route']['points'][2].pop('properties')
    first = ' '.join(review(before, _zip(_mission(other)))['comparison']['issues'])
    assert all(k in first for k in ('store settings', 'radio metadata', 'waypoint metadata'))
    assert 'stores' not in first and 'radio presets' not in first
    other['units'][2].pop('Radio')
    other['units'][1]['payload']['pylons'][1]['CLSID'] = 'new'
    second = ' '.join(review(before, _zip(_mission(other)))['comparison']['issues'])
    assert 'stores' in second and 'AI radio presets' in second and 'human radio presets' not in second
