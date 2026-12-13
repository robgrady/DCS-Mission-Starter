from io import BytesIO
from zipfile import ZipFile

from dcs.lua.parse import loads
from fastapi.testclient import TestClient

from missiongen import commplan
from missiongen.authoring import aircraft_type
from server.app import app


def test_starfighter_catalog_and_native_cold_start():
    with TestClient(app) as client:
        payload = client.get('/api/options').json()
        entry, = [a for a in payload['aircraft'] if a['key'] == 'F_104G']
        assert entry['id'] == 'F-104G'
        assert entry['service'] == [1962, 1987]
        assert entry['can_refuel'] is False
        assert not entry.get('upcoming')

        recipe = {
            'map': 'germany', 'era': 'coldwar', 'aircraft': 'F_104G',
            'home_airbase': 'Norvenich', 'start': 'cold', 'slots': 1,
            'player_arm': False, 'comms': {'flight_common': 350.0}, 'seed': 104,
        }
        response = client.post('/api/generate', json={'recipe': recipe})
    assert response.status_code == 200
    with ZipFile(BytesIO(response.content)) as archive:
        mission = loads(archive.read('mission').decode())['mission']

    unit, = [
        unit
        for country in mission['coalition']['blue']['country'].values()
        for group in country.get('plane', {}).get('group', {}).values()
        for unit in group['units'].values()
        if unit['skill'] == 'Player'
    ]
    assert unit['type'] == 'F-104G'
    assert unit['parking_id']
    assert unit['payload']['fuel'] == 2709
    assert unit['payload']['pylons'] == {}
    assert unit['Radio'][1]['channels'][1] == 350.0
    assert unit['Radio'][1]['channels'][27] == 243
    assert unit['Radio'][2] == {'channels': {1: 242, 2: 244}}
    assert commplan.radios_for(aircraft_type('F_104G')) == [
        {'id': 1, 'channels': 27, 'last': 27},
    ]
