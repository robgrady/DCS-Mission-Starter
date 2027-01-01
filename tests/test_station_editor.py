"""Real Builder, date-filtered catalog and complete station recipe readback."""
import pytest

from missiongen import Recipe
from missiongen.authoring_catalog import entries
from test_refactor_browser import site


BASE = dict(map='syria', era='coldwar', aircraft='F_14B_U', mission_date='1971-11-15',
            mission_kind='a2a', player_arm=True, player_load='standard', start='air')


@pytest.fixture
def flight(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(7000)
        errors, requests = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: requests.append(r.url))
        page.goto(site+'/?v=builder')
        page.wait_for_function('NAV_READY')
        page.evaluate('r=>{applyRecipe(r); showView("builder"); showScreen("flight"); sum()}', BASE)
        assert not any('/api/authoring-catalog' in url for url in requests)
        yield page
        assert not errors
        browser.close()


@pytest.mark.parametrize('width', [1280, 390])
def test_stations_match_all_catalog_pages_and_survive_restore(flight, width, tmp_path):
    page = flight
    page.set_viewport_size({'width':width,'height':850})
    page.click('#station_open')
    page.wait_for_selector('#station_work')
    assert '1971-11-15' in page.inner_text('#station_context')
    assert page.eval_on_selector('#station_editor', 'd=>d.scrollWidth <= d.clientWidth')
    rows = entries('stores', BASE['aircraft'], BASE['era'], BASE['mission_date'])
    assert len(rows) > 50
    assert any(r['historical_status'] == 'outside_recorded_window' for r in rows)
    actual = page.eval_on_selector_all('#station_board select', '''nodes=>Object.fromEntries(
        nodes.map(s=>[s.id.split('_').pop(), [...s.options].slice(1).map(o=>o.value)]))''')
    expected = {}
    for row in rows:
        for station in row['stations']:
            stores = expected.setdefault(str(station), [])
            if row['historical_status'] != 'outside_recorded_window':
                stores.append(row['clsid'])
    assert actual == expected
    page.select_option('#station_preset','heavy')
    page.click('#station_apply')
    presets = entries('loadouts', BASE['aircraft'], BASE['era'], BASE['mission_date'])
    heavy = next(row for row in presets if row['key'] == 'a2a:heavy')
    assert page.evaluate('recipe().player_stores') == heavy['player_stores']
    page.click('#station_open')
    page.click('#station_clean')
    page.select_option('#station_store_3', '{F14-300gal}')
    page.click('#station_apply')
    result = page.evaluate('recipe()')
    assert result['player_stores'] == {'3':'{F14-300gal}'}
    Recipe.from_dict(result)
    if width == 1280:
        from test_exact_authoring import build
        from test_precision_recipe import human_group
        _, native = build(result, tmp_path/'editor.miz')
        pylons = human_group(native)['units'][1]['payload']['pylons']
        assert {str(k):v['CLSID'] for k,v in pylons.items()} == result['player_stores']
    page.evaluate('r=>{applyRecipe(r); sum()}', result)
    assert page.is_hidden('#player_load')
    page.click('#station_open')
    page.wait_for_selector('#station_work')
    assert page.input_value('#station_store_3') == '{F14-300gal}'
    page.click('#station_clean')
    page.keyboard.press('Escape')
    assert page.evaluate('recipe().player_stores') == result['player_stores']
    page.click('#station_open')
    page.click('#station_clean')
    page.click('#station_apply')
    assert page.evaluate('recipe().player_stores') == {}
    page.click('#station_auto')
    assert 'player_stores' not in page.evaluate('recipe()')
    assert page.is_enabled('#player_load')


def test_disarm_aircraft_change_and_fixed_flights(flight):
    page = flight
    page.click('#station_open')
    page.click('#station_clean')
    page.click('#station_apply')
    page.uncheck('#player_arm')
    assert 'player_stores' not in page.evaluate('recipe()')
    assert page.is_disabled('#station_open')
    page.check('#player_arm')
    # An imported fictional load must remain intact on cancel. Editing cannot
    # silently carry its exception forward to a new fit or aircraft.
    imported = {**BASE, 'player_stores':{'5':'{AIM_54A_Mk47}'}, 'allow_anachronistic_stores':True}
    page.evaluate('r=>{applyRecipe(r);sum()}',imported)
    page.click('#station_open')
    page.wait_for_selector('#station_work')
    assert page.is_disabled('#station_apply')
    assert 'unavailable' in page.inner_text('#station_note')
    page.click('#station_cancel')
    assert page.evaluate('recipe().player_stores') == imported['player_stores']
    page.select_option('#aircraft','F_4E_45MC')
    result = page.evaluate('recipe()')
    assert 'player_stores' not in result and 'allow_anachronistic_stores' not in result
    assert result['mission_date'] == BASE['mission_date']
    page.evaluate('S.engineSettings.player_fit="clean";sum()')
    assert page.is_disabled('#station_open')
    page.evaluate('S.engineSettings.player_fit="auto";S.template="pp_1_drag";sum()')
    assert page.is_disabled('#station_open')


def test_catalog_failure_keeps_stores_and_allows_retry(flight):
    page = flight
    page.route('**/api/authoring-catalog?*',lambda route:route.abort())
    page.click('#station_open')
    page.get_by_text('Could not load the station catalog',exact=False).wait_for()
    assert page.is_disabled('#station_apply')
    page.click('#station_cancel')
    assert page.evaluate('recipe().player_stores == null')
    page.unroute('**/api/authoring-catalog?*')
    page.click('#station_open')
    page.wait_for_selector('#station_work')
    assert page.is_enabled('#station_apply')


def test_airfield_lineup_date_and_long_mobile_store_names(flight):
    page = flight
    page.set_viewport_size({'width':390, 'height':844})
    recipe = dict(map='sinai', era='coldwar', aircraft='F_4E_45MC', lineup='proud_phantom',
                  mission_kind='a2a', player_arm=True)
    page.evaluate('r=>{applyRecipe(r);sum()}',recipe)
    page.click('#station_open')
    page.wait_for_selector('#station_work')
    assert '1980-07-10' in page.inner_text('#station_context')
    assert page.locator('#station_board select').count() >= 10
    assert page.eval_on_selector_all('.station-choice',
        'nodes=>nodes.every(node=>node.scrollWidth <= node.clientWidth)')
    page.click('#station_apply')
    assert page.evaluate('recipe().lineup') == 'proud_phantom'
    assert 'mission_date' not in page.evaluate('recipe()')
