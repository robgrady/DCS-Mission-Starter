"""Cross-check the bundled geometry and rehearse both real workspace entry points."""
import json
from pathlib import Path

import pytest
from PIL import Image

from missiongen.chart_context import runway_references, street_frame
from missiongen.resolver import load_json, resolve_terrain
from test_refactor_browser import site
from test_mission_layers import mission, miz


def test_local_chart_coverage_and_stand_axes():
    charts = Path(__file__).resolve().parents[1]/'frontend/assets/charts'
    for key, cfg in load_json('maps').items():
        data = json.loads((charts/f'{key}.json').read_text())
        assert data['land'] and data['cities']
        with Image.open(charts/f'{key}.webp') as raster:
            raster.verify()
        south,north,west,east = data['bounds']
        t = resolve_terrain(cfg['terrain_class'])()
        for field in t.airports.values():
            p = field.position
            assert south < p.x < north and west < p.y < east, (key, field.name)
            for strip in runway_references(key,field.id):
                a,b = strip['ends']
                assert abs((a['x']+b['x'])/2-p.y) < 1651
                assert abs((a['y']+b['y'])/2+p.x) < 1651
            if field.name in ('Nellis','Kutaisi'):
                strips = runway_references(key,field.id)
                assert len(strips) == (2 if field.name=='Nellis' else 1)
                x,y,u,v,a,b,c,d=street_frame(key,p.x,p.y)
                assert (x,y)==(p.y,-p.x) and a*d>b*c and 0<u<1 and 0<v<1


@pytest.mark.parametrize('upload',[False,True])
def test_workspace_selection_measure_return(site,upload):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch()
        page=browser.new_page(viewport=dict(width=390 if upload else 1280,height=850))
        page.set_default_timeout(18000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(site+'/?v=builder')
        page.wait_for_function('NAV_READY')
        loc=page.locator
        if upload:
            page.click('#sec_era .open-layers')
            page.set_input_files('#layer-file',dict(name='test.miz',mimeType='application/octet-stream',
                                                     buffer=miz(mission())))
            page.click('#ws-upload')
        else:
            before=page.evaluate('recipe()')
            page.click('#ws-review' if loc('#ws-review').is_visible() else '#ws-open')
        expect(loc('#ws-chart .local-chart')).to_be_attached(timeout=18000)
        assert loc('#workspace').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        if not upload:
            compare=loc('#ws-list input[type=checkbox]')
            compare.nth(0).check()
            compare.nth(1).check()
            expect(loc('#ws-isolate')).to_contain_text('(2)')
            page.click('#ws-isolate')
            page.click('#ws-reset')
            expect(loc('#ws-isolate')).to_be_disabled()
        page.click('#ws-ruler')
        for x in (65,170):
            loc('#ws-chart').click(position=dict(x=x,y=80))
        expect(loc('#ws-readout')).to_contain_text('90° grid')
        if upload:
            page.click('#ws-switch')
        loc('#ws-category').select_option('airfields')
        field=loc('#ws-list button').first.evaluate('e=>e.firstChild.textContent')
        loc('#ws-search').fill(field)
        loc('#ws-list button').first.click()
        expect(loc('#ws-summary')).to_contain_text(field)
        expect(loc('#ws-chart')).to_be_visible()
        if upload:
            page.click('#ws-close')
            expect(loc('#layer-file')).to_be_visible()
        else:
            loc('#ws-route').click()
            expect(loc('#route_mode')).to_be_visible()
            assert before == page.evaluate('recipe()')
        assert not errors
        browser.close()
