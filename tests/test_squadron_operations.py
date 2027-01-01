"""Public contract, saved recipes and end-to-end export of group schedules."""
from zipfile import ZipFile

import dcs.lua
from fastapi.testclient import TestClient
import pytest

from missiongen import Recipe, generate
from missiongen.recipe import RecipeError
from missiongen.share import encode_recipe, decode_recipe
from server.app import app
from server.mission_manifest import navigation_manifest
from test_squadron_editor import flight
from test_refactor_browser import site


def group(**updates):
    return dict(map='caucasus', era='modern', aircraft='F_14B_U', callsign='Dodge',
                start='cold', home_airbase='Kutaisi', start_time='12:00', slots=2,
                bb_tanker=False, bb_awacs=False, bb_targets=False, bb_dressing=False,
                bb_ambient=False, bb_sams=False, bb_range=False,
                squadron=dict(tot='12:30', flights=[
                    dict(aircraft='F_16C_50', callsign='Ford', role='cover',
                         slots=2, clients=1, offset=-120, home_airbase='Batumi'),
                    dict(aircraft='F_14B_U', callsign='Colt', role='escort', offset=90),
                    dict(aircraft='KC_135', callsign='Chevy', role='tanker', delay=90),
                ], **updates))


@pytest.mark.parametrize('change', [
    {'clients':True}, {'clients':3}, {'delay':-1}, {'role':[]}, {'slots':0},
    {'callsign':'Dodge'}, {'callsign':'Colt'}, {'client':1}, {'start':'catapult'},
    {'parking':[2,2]}, {'frequency':243}, {'frequency':251.001}, {'frequency':True},
    {'loadout':'fictional'}, {'livery':'unknown'}, {'route':'custom','waypoints':[]},
    {'aircraft':'E_3A'}, {'target':False}, {'endurance':0}, {'start_position':{'x':1,'y':1}},
])
def test_reject_independent_invalid_settings(change):
    settings=group()
    settings['squadron']['flights'][0].update(change)
    with pytest.raises(RecipeError,match='Flight 3' if change.get('callsign')=='Colt' else 'Flight 2'):
        Recipe.from_dict(settings)


def test_public_catalog_and_build_errors():
    with TestClient(app) as client:
        settings=group()
        body={'recipe':settings}
        catalog=client.post('/api/squadron-catalog',json=body).json()
        assert (catalog['lead_callsign'],catalog['home']) == ('Dodge','Kutaisi')
        assert 'F_14B_U' in {a['key'] for a in catalog['aircraft']}
        assert 'IL_78M' not in {a['key'] for a in catalog['support']['tanker']}
        stands=client.post('/api/squadron-catalog',json=dict(body,aircraft='F_14B_U',field='Kutaisi')).json()['stands']
        ids=[s['id'] for s in stands[:2]]
        settings['squadron']['lead_parking']=ids
        settings['squadron']['flights'][1]['parking']=ids[:1]
        error=client.post('/api/workspace-preview',json=body)
        assert error.status_code==400 and 'parking' in error.json()['detail'].lower()
        settings['squadron']['lead_parking']=[]
        response=client.post('/api/workspace-preview',json=body)
        assert response.status_code==200, response.text[:260]
        lead, _, colt, _=response.json()['squadron']['flights']
        assert colt['parking']==ids[:1] and ids[0] not in lead['parking']
        settings['squadron']['tot']='12:01'
        error=client.post('/api/workspace-preview',json=body)
        assert error.status_code==400 and 'Earliest' in error.json()['detail']


def test_recipe_kit_clock_readback_and_lead_cartridge(tmp_path):
    recipe=Recipe.from_dict(group())
    saved=decode_recipe(encode_recipe(recipe))
    assert saved==recipe and saved.player_slot=='client'
    path=tmp_path/'group.miz'
    result=generate(saved,str(path),brief_dir=str(tmp_path))
    assert result['readiness']['flight']['human_aircraft']==4
    assert result['readiness']['flight']['ai_aircraft']==2
    assert result['stats']['dtc_units_tagged']==2
    assert (tmp_path/'Mission_Brief.pdf').stat().st_size>10000
    text=(tmp_path/'Mission_Brief.md').read_text()
    assert all(t in text for t in ('12:28:00','12:30:00','12:31:30','CUM FROM T/O'))
    manifest=navigation_manifest(result['stats'],path)
    schedule=manifest['squadron']
    with ZipFile(path) as z:
        assert z.testzip() is None
        assert len([n for n in z.namelist() if n.startswith('KNEEBOARD/')])>=4
        native=dcs.lua.loads(z.read('mission').decode())['mission']
        dictionary=dcs.lua.loads(z.read('l10n/DEFAULT/dictionary').decode())['dictionary']
        assert 'SQUADRON OPERATIONS' in dictionary[native['descriptionText']]
        groups={g['groupId']:g for c in native['coalition']['blue']['country'].values()
                for g in c.get('plane',{}).get('group',{}).values()}
        for f in schedule['flights']:
            g=groups[f['id']]
            assert g['frequency']==f['frequency']
            assert g['start_time']+native['start_time']==f['start']
            for i,p in enumerate(f['points'],1):
                assert g['route']['points'][i]['ETA']+native['start_time']==p['clock']
    again=tmp_path/'again.miz'
    generate(recipe,str(again))
    assert path.read_bytes()==again.read_bytes()


def test_workspace_timeline_and_mobile_flight_focus(flight):
    page=flight
    data=Recipe.from_dict(group()).to_dict()
    page.evaluate("r=>{applyRecipe(r);showScreen('flight');sum()}",data)
    page.click('#sq-workspace')
    page.click('#ws-group')
    assert page.locator('#ws-plan .gt-flight').count()==4
    assert '12:31:30' in page.inner_text('#ws-plan')
    assert '12:28:00' in page.inner_text('#ws-plan')
    page.locator('.gt-flight summary').first.click()
    assert 'Cumulative' in page.inner_text('#ws-plan')
    page.set_viewport_size(dict(width=375,height=740))
    assert page.locator('#ws-plan').evaluate("e=>e.scrollWidth<=e.clientWidth")
    page.locator('.gt-head button').nth(1).click()
    assert page.is_visible('#ws-chart') and page.is_hidden('#ws-plan')
    page.click('#ws-close')
    page.click('#sq-clear')
    page.click('#ws-open')
    page.wait_for_selector('#ws-body')
    assert not page.is_visible('#ws-group')


def test_automatic_basing_uses_fitting_field_without_overriding_named_starts():
    from missiongen.builder import StarterBuilder
    settings=dict(map='marianas',era='wwii',aircraft='P_51D',start='cold',callsign='Dodge',
                  squadron={'flights':[dict(aircraft='P_47D_30',callsign='Colt')]})
    b=StarterBuilder(Recipe.from_dict(settings))
    b.build()
    assert {f['base'] for f in b.stats['squadron']['flights']}=={'Tinian Intl'}
    settings['home_airbase']='North West Field'
    with pytest.raises(RecipeError,match='Try Tinian Intl'):
        StarterBuilder(Recipe.from_dict(settings)).build()
    with TestClient(app) as client:
        catalog=client.post('/api/squadron-catalog',json={'recipe':settings}).json()
        assert catalog['home']=='North West Field' and 'Tinian Intl' in catalog['parking_hint']
