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
