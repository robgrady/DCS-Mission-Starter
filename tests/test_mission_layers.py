"""Exercise the additive editor independently of private template installations."""
from io import BytesIO
import json
import math
from zipfile import ZipFile

import pytest
from dcs import lua
from fastapi import FastAPI
from fastapi.testclient import TestClient

from missiongen import mission_layers as layers
from missiongen.miz_edit import Document, InvalidMission
from server import layer_routes
from test_refactor_browser import site


def mission(theatre='Nevada'):
    plane = dict(unitId=200, name='Pilot', skill='Client', x=0, y=0, parking=142)
    group = dict(groupId=199, name='Lead', units={1: plane},
                 route={'points': {1: {'airdromeId': 4}}})
    country = dict(name='USA', id=2, plane={'group': {1: group}})
    return dict(theatre=theatre, date={'Year': 1980}, coalition={'blue': {'country': {1: country}}},
                trig={'actions': {1: 'do_script("unchanged")'}},
                drawings={'layers': {3: {'name': 'Common', 'objects': {7: {'name': 'Keep'}}}}})


def miz(m, resource='l10n/DEFAULT/radio.ogg'):
    buf = BytesIO()
    with ZipFile(buf, 'w') as z:
        z.writestr('mission', lua.dumps(m, 'mission'))
        z.writestr(resource, b'original')
    return buf.getvalue()


def read(data):
    with ZipFile(BytesIO(data)) as z:
        assert z.read('l10n/DEFAULT/radio.ogg') == b'original'
        return lua.loads(z.read('mission').decode())['mission']


PARK = dict(parking=True, density='normal', field=4, country='blue-2')


def test_survey_preserves_client_reservations_and_resources():
    source = mission()
    raw = miz(source)
    info, _ = layers.process(raw, None)
    assert (info['field'], info['country'], info['era']) == (4, 'blue-2', 'coldwar')
    report, out = layers.process(raw, PARK)
    result = read(out)
    added = result['coalition']['blue']['country'][1].pop('static')['group']
    assert result == source
    assert report['parked'] == len(added) == 18 and report['estimated'] == 0
    state = layers.Layers(Document(lua.dumps(source, 'mission')))
    field = state.fields[4]
    slots = {layers.slot_key(s): s for s in field.parking_slots}
    ids = set()
    for g in added.values():
        u = g['units'][1]
        slot = slots[g['name'].split()[-1]]
        assert slot.crossroad_idx != 142
        assert (u['x'],u['y']) == (slot.position.x,slot.position.y)
        assert u['heading'] == pytest.approx(math.radians(
            layers._measured_slot_heading(state.headings[field.name], slot)))
        assert g['route']['points'][1]['x'] == u['x']
        ids.update((g['groupId'],u['unitId']))
    assert min(ids) > 200 and len(ids) == 36
    assert not layers.process(out, PARK)[1]


@pytest.mark.parametrize('parking', [False, True])
def test_scenery_keeps_original_and_does_not_import_template_aircraft(monkeypatch, parking):
    source = mission('Falklands')
    template = mission('Falklands')
    template['drawings']['layers'][3]['objects'][8] = {'name':'Chart'}
    country = template['coalition']['blue']['country'][1]
    country['static'] = {'group': {
        i:dict(name='S'+str(i), groupId=i, units={1:dict(name='U'+str(i), category=cat,
                  unitId=i, x=1000*i, y=300, heading=1.2, type='test')})
        for i,cat in enumerate(['Fortifications','Planes','Helicopters','Cargos'],1)}}
    monkeypatch.setattr(layers.bases, '_read', lambda base: miz(template))
    opts = dict(PARK, parking=parking, field=1, scenery=True, estimate=True)
    report, out = layers.process(miz(source), opts)
    assert report['drawings'] == report['statics'] == 1
    assert bool(report['parked']) == parking
    assert report['estimated'] == report['parked']
    result = read(out)
    assert result['drawings']['layers'][3]['objects'].pop(8) == {'name':'Chart'}
    added = result['coalition']['blue']['country'][1].pop('static')['group']
    assert added[1]['units'][1]['heading'] == 1.2
    assert result == source
    assert not layers.process(out, opts)[1]
    assert not layers.process(miz(source),dict(PARK,field=1))[1]


def test_unsafe_unsupported_and_duplicate_input(monkeypatch):
    with pytest.raises(InvalidMission):
        layers.process(miz(mission(), '../outside'), PARK)
    with pytest.raises(InvalidMission):
        layers.process(miz(mission('unknown')), None)
    with pytest.raises(InvalidMission):
        Document('mission={["x"]=1,["x"]=2}')
    with pytest.raises(InvalidMission):
        Document('mission={} os.execute("invalid")')
    monkeypatch.delenv('SORTIE_TERRAIN_DIR', raising=False)
    assert layers.process(miz(mission()),None)[0]['edition'] is None
    with pytest.raises(InvalidMission):
        layers.process(miz(mission()),dict(scenery=True))


def test_private_upload_http(monkeypatch):
    app = FastAPI()
    app.include_router(layer_routes.router)
    headers = {'Content-Type': 'application/octet-stream'}
    with TestClient(app) as c:
        def post(raw):
            return c.post('/api/mission-layers', content=raw, headers=headers)
        assert post(b'bad').status_code == 400
        raw = miz(mission())
        assert post(raw).json()['field'] == 4
        headers['X-Mission-Layers'] = json.dumps(PARK)
        reply = post(raw)
        assert reply.status_code == 200 and reply.headers['cache-control'] == 'no-store'
        assert json.loads(reply.headers['x-mission-report'])['parked'] == 18
        assert read(reply.content)['trig'] == mission()['trig']
        monkeypatch.setattr(layer_routes,'LIMIT',100)
        assert post(raw).status_code == 413


def test_existing_stand_and_adjacent_object_are_skipped():
    source = mission()
    fresh = read(layers.process(miz(source), PARK)[1])
    country = source['coalition']['blue']['country'][1]
    added = fresh['coalition']['blue']['country'][1]['static']['group']
    first, second = added[1], added[2]
    pilot = country['plane']['group'][1]['units'][1]
    pilot['parking'] = int(first['name'].split(' x')[1])
    pilot['x'], pilot['y'] = second['x'], second['y']
    result = read(layers.process(miz(source), PARK)[1])
    parked = result['coalition']['blue']['country'][1]['static']['group']
    names = {g['name'] for g in parked.values()}
    assert first['name'] not in names and second['name'] not in names


def test_mobile_mission_copy_and_invalidation(site, tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p, p.chromium.launch() as browser:
        page = browser.new_page(viewport=dict(width=390, height=840))
        page.goto(site + '/?v=builder')
        page.locator('#sec_era .open-layers').click()
        page.locator('#layer-file').set_input_files(dict(
            name='Flight.miz', mimeType='application/octet-stream', buffer=miz(mission())))
        page.locator('#layer-preview').click()
        pw.expect(page.locator('#layer-save')).to_be_visible()
        assert page.locator('#layers').evaluate('d => d.scrollWidth <= d.clientWidth')
        with page.expect_download() as event:
            page.locator('#layer-save').click()
        assert event.value.suggested_filename == 'Flight-enhanced.miz'
        path = tmp_path / 'copy.miz'
        event.value.save_as(path)
        assert read(path.read_bytes())['trig'] == mission()['trig']
        page.locator('#layer-park').uncheck()
        pw.expect(page.locator('#layer-save')).to_be_hidden()


def test_blank_editor_template_uses_assigned_countries_only(monkeypatch):
    source = mission()
    source['coalition']['blue']['country'] = {}
    source['coalitions'] = {'blue': {1: 2, 2: 80}}
    report, data = layers.process(miz(source), PARK)
    assert report['parked'] == 18
    result = read(data)
    countries = result['coalition']['blue']['country']
    assert list(countries) == [1] and countries[1]['id'] == 2
    assert result['coalitions'] == source['coalitions']
    source.pop('coalitions')
    template = mission()
    template['drawings']['layers'][3]['objects'][8] = {'name':'New'}
    monkeypatch.setattr(layers.bases, '_read', lambda base: miz(template))
    report, data = layers.process(miz(source), {'scenery': True})
    assert report['drawings'] == 1 and read(data)['coalition'] == source['coalition']
