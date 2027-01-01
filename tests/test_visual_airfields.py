from io import BytesIO
import json
import math
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest
from dcs import lua
from dcs.mission import Mission

from missiongen import Recipe, generate
from missiongen.mission_layers import process
from missiongen.miz_edit import InvalidMission
from missiongen.recipe import RecipeError
from missiongen.share import encode_recipe, decode_recipe
from server.app import app
from test_mission_layers import miz, mission
from test_refactor_browser import site


def make_plan(info):
    slot = next(s for s in info['stands'] if 'F-4E' in s['fits'] and s['surveyed'])
    assert 'af standard' in info['aircraft']['F-4E']['paints']
    plan = {key: info[key] for key in ('map','field','name','country','era')}
    plan.update(items=[[slot['id'],'F-4E',215,'af standard']], estimate=False, reserve=[])
    return plan, slot


def check_download(out, slot):
    with ZipFile(BytesIO(out)) as z:
        m = lua.loads(z.read('mission').decode())['mission']
    matches = [g for c in m['coalition']['blue']['country'].values()
               for g in c.get('static',{}).get('group',{}).values()
               if g['name'].startswith('SS Ramp ')]
    assert len(matches) == 1
    u = matches[0]['units'][1]
    assert (u['type'],u['livery_id']) == ('F-4E','af standard')
    assert u['heading'] == pytest.approx(math.radians(215))
    assert (u['x'],u['y']) == (-slot['y'],slot['x'])


def test_builder_preview_share_generate_and_reload(tmp_path):
    rc = dict(map='nevada', era='coldwar', aircraft='F_5E_3', home_airbase='Nellis')
    with TestClient(app) as client:
        response = client.post('/api/visual-airfield', json=rc)
        assert response.status_code == 200
        info = response.json()
    assert any(s['owner']=='player' and not s['fits'] for s in info['stands'])
    plan,slot = make_plan(info)
    rc['visual_airfield'] = plan
    r = Recipe.from_dict(rc)
    shared = decode_recipe(encode_recipe(r))
    assert shared.visual_airfield == plan
    target = tmp_path/'custom.miz'
    generate(shared,str(target))
    check_download(target.read_bytes(),slot)
    Mission().load_file(str(target))
    with pytest.raises(RecipeError):
        Recipe.from_dict(dict(rc,home_airbase='Creech'))


def test_uploaded_plan_rechecks_stands_and_uses_body():
    raw = miz(mission())
    info,_ = process(raw,dict(layout=True,field=4,era='coldwar',country='blue-2'))
    plan, slot = make_plan(info)
    prefix = json.dumps(dict(parking=True,visual=plan)).encode()
    with TestClient(app) as c:
        response = c.post('/api/mission-layers',content=prefix+raw,headers={
            'Content-Type':'application/octet-stream','X-Plan-Bytes':str(len(prefix))})
        assert response.status_code == 200
        check_download(response.content,slot)
        reopened, _ = process(response.content, dict(layout=True, field=4, era='coldwar', country='blue-2'))
        existing = next(s for s in reopened['stands'] if s['id'] == slot['id'])
        assert existing['owner'] == 'occupied' and not existing['fits']
        unit = existing['unit']
        assert (unit['model'], unit['livery'], unit['heading']) == ('F-4E', 'af standard', 215)
        with pytest.raises(InvalidMission):
            process(response.content,dict(parking=True,visual=plan))
    for pos,value in [(0,'x142'),(1,'unknown'),(2,360),(3,'unknown')]:
        broken, _ = make_plan(info)
        broken['items'][0][pos] = value
        with pytest.raises(InvalidMission):
            process(raw,dict(parking=True,visual=broken))
    plan['reserve'] = [slot['id']]
    with pytest.raises(InvalidMission):
        process(raw,dict(parking=True,visual=plan))


@pytest.mark.parametrize('builder,width', [(True,1240),(False,390)])
def test_interactive_layout(site, builder, width):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p, p.chromium.launch() as browser:
        page = browser.new_page(viewport=dict(width=width,height=840))
        page.goto(site+'/?v=builder')
        loc = page.locator
        if builder:
            loc('.rstep[data-key="airfields"]').click()
            loc('#va-builder').click()
        else:
            loc('#sec_era .open-layers').click()
            loc('#layer-file').set_input_files(dict(name='flight.miz',
                mimeType='application/octet-stream',buffer=miz(mission())))
            loc('#va-upload').click()
        loc('#va-reserve').click()
        loc('#va-qty').fill('3')
        loc('#va-fill').click()
        pw.expect(loc('#va-count')).to_have_text('3 planned · 1 reserved')
        loc('#va-angle').fill('170')
        loc('#va-add').click()
        loc('#va-save').click()
        loc('#va-clear').click()
        loc('#va-load').click()
        pw.expect(loc('#va-count')).to_have_text('3 planned · 1 reserved')
        assert loc('#va').evaluate('d=>d.scrollWidth<=d.clientWidth')
        loc('#va-apply').click()
        pw.expect(loc('#va-summary' if builder else '#va-upload-summary')).to_contain_text('3 aircraft')


def _read_flights(blob):
    with ZipFile(BytesIO(blob)) as archive:
        native = lua.loads(archive.read('mission').decode())['mission']
    return {g['name']: g for c in native['coalition']['blue']['country'].values()
            for g in c.get('plane', {}).get('group', {}).values()}


def test_four_flight_preview_keeps_exclusions_when_an_ai_wingman_joins():
    rc = dict(map='caucasus', era='modern', aircraft='F_14B_U', callsign='Dodge',
              home_airbase='Kutaisi', slots=2, start='cold', bb_dressing=False,
              squadron=dict(flights=[
                  dict(callsign='Colt', aircraft='F_16C_50', home_airbase='Batumi', slots=2, clients=1),
                  dict(callsign='Ford', aircraft='FA_18C_hornet', slots=2, clients=2,
                       start='cold', role='training'),
                  dict(callsign='Chevy', aircraft='KC_135', role='tanker')]))
    with TestClient(app) as client:
        base = client.post('/api/visual-airfield', json=rc).json()
        held = next(s for s in base['stands'] if s['name'] == '26')
        assert held['id'] == 'x10' and not held['owner']
        rc['visual_airfield'] = dict(map='caucasus', field=base['field'], name='Kutaisi',
                                       country=base['country'], era='modern', estimate=False,
                                       items=[], reserve=[held['id']])
        rc['squadron']['flights'][1]['slots'] = 3
        response = client.post('/api/visual-airfield', json=rc)
        assert response.status_code == 200, response.text[:250]
        stands = {s['name']: s for s in response.json()['stands']}
        assert not stands['26']['owner']
        assert stands['27']['unit']['name'] == 'Ford 1 Pilot #3'
        assert stands['27']['owner'] == 'AI'
        download = client.post('/api/generate', json={'recipe': rc})
        assert download.status_code == 200
        native = _read_flights(download.content)
        assert [u['parking'] for u in native['Ford 1']['units'].values()] == [9, 36, 37]
        assert native['Ford 1']['units'][3]['parking_id'] == '27'
        # Batumi and Kutaisi have independent parking ID namespaces.
        assert native['Colt 1']['units'][1]['parking'] == 9
        assert 'parking' not in native['Chevy 1']['units'][1]


@pytest.mark.parametrize('aircraft,era,start,skill', [
    ('F_4E_45MC', 'coldwar', 'cold', 'player'),
    ('F_16C_50', 'modern', 'warm', 'client'),
])
def test_standalone_flight_picks_exact_stands_and_keeps_seats(aircraft, era, start, skill):
    rc = dict(map='caucasus', era=era, aircraft=aircraft, callsign='Dodge', home_airbase='Kutaisi',
              start=start, slots=2, veteran_wingmen=1, player_slot=skill, bb_dressing=False)
    with TestClient(app) as client:
        catalog = client.post('/api/squadron-catalog', json=dict(
            recipe=rc, aircraft=aircraft, field='home')).json()
        assert (catalog['home'], catalog['lead_callsign']) == ('Kutaisi', 'Dodge')
        assert catalog['references']
        assert catalog['dimensions']['length'] > 0 and catalog['dimensions']['span'] > 0
        stands = {s['id']: s for s in catalog['stands']}
        rc['start_parking'] = [35, 8]
        shared = decode_recipe(encode_recipe(Recipe.from_dict(rc)))
        assert shared.start_parking == [35, 8] and not shared.squadron
        preview = client.post('/api/visual-airfield', json=rc).json()
        visible = {s['id']: s for s in preview['stands']}
        response = client.post('/api/generate', json={'recipe': shared.to_dict()})
        assert response.status_code == 200
        flight = _read_flights(response.content)['Dodge 1']
        assert flight['route']['points'][1]['type'] == ('TakeOffParkingHot' if start == 'warm' else 'TakeOffParking')
        assert [u['skill'] for u in flight['units'].values()] == [skill.title(), 'High']
        for u, index in zip(flight['units'].values(), rc['start_parking']):
            expected = stands[index]
            assert u['parking'] == index
            assert u['parking_id'] == expected['name']
            assert (u['x'], u['y']) == (-expected['y'], expected['x'])
            assert expected['surveyed']
            assert math.degrees(u['heading']) == pytest.approx(expected['heading'])
            assert visible[f'x{index}']['unit']['heading'] == round(expected['heading'], 1)
            assert visible[f'x{index}']['unit']['name'] == u['name']
        rc['visual_airfield'] = dict(map='caucasus', name='Kutaisi', field=preview['field'],
                                       country=preview['country'], era=era, estimate=False,
                                       items=[], reserve=['x35'])
        available = client.post('/api/squadron-catalog', json=dict(
            recipe=rc, aircraft=aircraft, field='home')).json()
        assert 35 not in {s['id'] for s in available['stands']}
        conflict = client.post('/api/generate', json={'recipe': rc})
        assert conflict.status_code == 400 and '35' in conflict.json()['detail']


@pytest.mark.parametrize('change', [
    dict(start_parking=[True]), dict(start_parking=[1.0]), dict(start_parking=['8']),
    dict(start_parking=[-1]), dict(start_parking=[1, 1], slots=2), dict(slots=2),
    dict(start='air'), dict(start='runway'), dict(home_airbase=None),
    dict(home_airbase='CARRIER'),
    dict(squadron=dict(flights=[dict(aircraft='F_16C_50', callsign='Colt')])),
])
def test_reject_bad_standalone_parking(change):
    rc = dict(map='caucasus', era='modern', aircraft='F_16C_50', callsign='Dodge',
              home_airbase='Kutaisi', start='warm', slots=1, start_parking=[8])
    with pytest.raises(RecipeError, match='start_parking'):
        Recipe.from_dict({**rc, **change})
