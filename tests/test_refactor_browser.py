"""Exercise the assembled controllers and offline release label in a real browser."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

import pytest
from missiongen import __version__
from ui_source import ROOT

@pytest.fixture(scope='module')
def site(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port = sock.getsockname()[1]
    directory = tmp_path_factory.mktemp('refactor-browser')
    env = dict(os.environ, PACKS_DATA_DIR=str(directory/'packs'),
               ANALYTICS_DATA_DIR=str(directory/'analytics'))
    env.pop('PACKS_OWNER_MACHINE',None); env.pop('FLY_MACHINE_ID',None)
    server = subprocess.Popen([sys.executable,'-m','uvicorn','server.app:app','--port',str(port)],
                              cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url = f'http://127.0.0.1:{port}'
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url+'/api/health',timeout=1); break
            except Exception:
                if server.poll() is not None:pytest.fail('local server failed to start')
                time.sleep(.1)
        else:pytest.fail('local server did not become ready')
        yield url
    finally:
        server.terminate(); server.wait(timeout=10)


def test_offline_options_still_show_the_current_release_and_retry(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(); errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/api/options',lambda route:route.abort())
        page.goto(site+'/?v=library')
        page.wait_for_selector('#loaderror:not([hidden])')
        assert page.locator('#appver').inner_text() == 'v'+__version__
        assert not errors
        page.unroute('**/api/options')
        page.locator('#loadretry').click()
        page.wait_for_function('OPT !== null')
        assert page.evaluate('libItems().length') > 0
        assert not errors
        browser.close()


def test_navigation_during_slow_options_keeps_selection_and_does_not_throw(site):
    pw=pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser=p.chromium.launch(); page=browser.new_page(); errors=[]; pending=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/api/options',lambda route:pending.append(route))
        page.goto(site,wait_until='domcontentloaded')
        assert page.locator('#loadstatus').is_hidden()
        with page.expect_request('**/api/options'):
            page.locator('#viewtabs button[data-v="library"]').click()
        page.wait_for_selector('#loadstatus:not([hidden])')
        assert page.evaluate('CURRENT_VIEW') == 'library'
        assert page.locator('#library').is_hidden()
        assert page.url.endswith('?v=library')
        assert not errors
        assert len(pending)==1
        pending[0].continue_()
        page.wait_for_function('NAV_READY')
        assert page.locator('#library').evaluate('el=>el.classList.contains("on")')
        assert page.locator('#lgrid .libcard').count()>0
        assert page.locator('#loadstatus').is_hidden()
        assert not errors
        browser.close()


@pytest.mark.parametrize('width', [1280, 390])
def test_library_has_no_static_new_module_promotions_and_veterans_roundtrip(site, width):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width':width,'height':900}); errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(site+'/?v=builder'); page.wait_for_function('OPT !== null')
        page.locator('#viewtabs button[data-v="library"]').click()
        assert 'New in DCS' not in page.locator('#library').inner_text()
        page.locator('[data-lib-shelf="all"]').click()
        assert page.locator('#lfeat .libcard').count() > 0
        page.locator('#viewtabs button[data-v="builder"]').click()
        page.evaluate('showScreen("flight")')
        page.locator('#flightmode .card[data-k="4"]').click()
        page.locator('#veteran_wingmen').select_option('3')
        assert 'You + 3 veteran AI' in page.locator('#wingmen_hint').inner_text()
        assert 'Single-player' in page.evaluate('postGenNote()')
        assert '3 veteran AI' in page.evaluate('flightModeLabel()')
        settings = page.evaluate('decodeRecipe(encodeRecipe(recipe()))')
        assert settings['slots'] == 4 and settings['veteran_wingmen'] == 3
        page.evaluate('(r)=>applyRecipe(r)', settings)
        assert page.locator('#veteran_wingmen').input_value() == '3'
        page.locator('#flightmode .card[data-k="2"]').click()
        assert page.locator('#veteran_wingmen').input_value() == '1'
        page.locator('#veteran_wingmen').select_option('0')
        assert '2 client seats' in page.evaluate('postGenNote()')
        page.reload(); page.wait_for_function('OPT !== null')
        assert page.evaluate('recipe().veteran_wingmen') == 0
        assert not errors
        browser.close()


@pytest.mark.parametrize('width',[1280,390])
def test_carrier_restore_share_and_library_use_the_assembled_controllers(site,width):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width':width,'height':900}); errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(site+'/?v=builder'); page.wait_for_function('OPT !== null')
        rc={'map':'caucasus','era':'coldwar','aircraft':'F_14A_135_GR',
            'bb_carrier':True,'home_airbase':'CARRIER','carrier_hull':'forrestal',
            'carrier_layout':'launch','carrier_cap':True,'seed':19,
            'comms':{'tanker':253.650},'slots':2}
        page.evaluate('(rc)=>{applyRecipe(rc);showView("builder");showScreen("review");}',rc)
        restored = page.evaluate('decodeRecipe(encodeRecipe(recipe()))')
        assert restored['map'] == 'caucasus' and restored['carrier_hull'] == 'forrestal'
        assert restored['home_airbase'] == 'CARRIER' and restored['slots'] == 2
        assert restored['comms']['tanker'] == 253.650
        page.evaluate('showView("library")')
        assert page.locator('#appver').inner_text() == 'v'+__version__
        assert page.evaluate('libItems().length') > 0
        page.evaluate('openDetail("qf_bfm")')
        page.wait_for_selector('#libdetail.on')
        page.keyboard.press('Escape')
        assert not page.locator('#libdetail').evaluate('(el)=>el.classList.contains("on")')
        page.go_back()
        assert page.evaluate('CURRENT_VIEW') == 'builder'
        assert not errors
        browser.close()


@pytest.mark.parametrize('width',[1280,390])
def test_historical_details_follow_the_selected_era_without_overflow(site,width):
    pw=pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={'width':width,'height':900});errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(site+'/?v=library');page.wait_for_function('OPT !== null')
        page.evaluate('showView("library");openDetail("berlin_corridor_transit")')
        box=page.locator('#dHistorical')
        assert box.locator('time').get_attribute('datetime') == '1978-06-21'
        box.locator('summary').click()
        assert 'exercise limit' in box.inner_text()
        assert box.locator('.source-links a').count()==4
        assert box.evaluate('(el)=>el.scrollWidth <= el.clientWidth+1')
        page.keyboard.press('Escape')
        page.evaluate('openDetail("qf_bfm");pickEra("coldwar")')
        assert page.locator('#dHistorical time').get_attribute('datetime') == '1978-06-21'
        page.evaluate('pickEra("modern")')
        assert page.locator('#dHistorical time').get_attribute('datetime') == '2011-06-21'
        assert not errors
        browser.close()


def test_manual_capture_waits_for_slow_options_and_initial_navigation(site):
    from scripts.capture_screenshots import enter_builder
    pw=pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page()
        page.add_init_script('''const realFetch=window.fetch;window.fetch=async(...args)=>{
          const response=await realFetch(...args);
          if(String(args[0]).includes('/api/options'))await new Promise(resolve=>setTimeout(resolve,2000));
          return response;
        };''')
        page.goto(site)
        enter_builder(page)
        assert page.evaluate('NAV_READY && OPT !== null')
        assert page.locator('main').is_visible()
        page.wait_for_timeout(400)
        assert page.locator('main').is_visible()
        browser.close()


@pytest.mark.parametrize('width', [390, 1280])
def test_cold_war_carrier_ops_selects_forrestal_and_links_the_flight(site, tmp_path, width):
    import zipfile
    from dcs import lua
    from missiongen import Recipe, generate

    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': width, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(site + '/?v=builder&step=theater')
        page.click('#eras [data-k=coldwar]')
        page.click('#maps [data-k=syria]')
        assert 'USS Forrestal' in page.locator('#home option[value=CARRIER]').inner_text()
        assert page.input_value('#home') != 'CARRIER'
        page.click('#kinds [data-k=carrier]')
        page.click('.rstep[data-key=flight]')
        assert page.is_visible('#carrier_hull')
        assert page.input_value('#carrier_hull') == 'forrestal'
        assert page.input_value('#home') == 'CARRIER'
        assert page.input_value('#aircraft').startswith('F_14')
        page.select_option('#carrier_hull', 'invincible')
        assert page.input_value('#aircraft') == 'AV8BNA'
        assert 'Invincible' in page.locator('#home option:checked').inner_text()
        page.select_option('#carrier_hull', 'forrestal')
        page.select_option('#aircraft', 'F_14B_U')
        rc = page.evaluate('decodeRecipe(encodeRecipe(recipe()))')
        assert rc['home_airbase'] == 'CARRIER' and rc['carrier_hull'] == 'forrestal'
        assert rc['bb_carrier'] and rc['aircraft'] == 'F_14B_U'
        page.select_option('#coalition', 'red')
        assert page.locator('#home option[value=CARRIER]').count() == 0
        assert not page.is_visible('#carrier_hull')
        assert not errors
        browser.close()

    path = tmp_path / 'forrestal.miz'
    generate(Recipe.from_dict(rc), str(path))
    with zipfile.ZipFile(path) as archive:
        mission = lua.loads(archive.read('mission').decode())['mission']
    countries = mission['coalition']['blue']['country'].values()
    def groups(kind):
        for country in countries:
            yield from country.get(kind, {}).get('group', {}).values()
    ship = next(u for g in groups('ship') for u in g['units'].values()
                if 'Forrestal' in u['name'])
    player = next(g for g in groups('plane') if any(
        u['skill'] in ('Player', 'Client') for u in g['units'].values()))
    assert player['route']['points'][1]['linkUnit'] == ship['unitId']


def test_every_cold_war_deck_survives_sharing_and_generation(site, tmp_path):
    import zipfile
    from dcs import lua
    from missiongen import Recipe, generate
    from missiongen.resolver import load_json, resolve
    from missiongen.readiness import selection_report

    hulls = load_json('carrier_decks')['hulls']
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(site + '/?v=builder&step=theater')
        page.click('#eras [data-k=coldwar]')
        page.click('#maps [data-k=syria]')
        page.click('#kinds [data-k=carrier]')
        page.click('.rstep[data-key=flight]')
        assert page.input_value('#carrier_hull') == 'forrestal'
        choices = page.locator('#carrier_hull option').evaluate_all(
            'opts => Object.fromEntries(opts.map(o => [o.value, o.text]))')
        assert choices.keys() == hulls.keys()
        for key, hull in hulls.items():
            training = 'coldwar' not in hull['eras']
            assert ('Cross-era training' in choices[key]) == training
            page.select_option('#carrier_hull', key)
            rc = page.evaluate('decodeRecipe(encodeRecipe(recipe()))')
            assert rc['carrier_hull'] == key and rc['era'] == 'coldwar'
            assert rc['home_airbase'] == 'CARRIER' and rc['aircraft']
            if key == 'essex':
                assert rc['aircraft'] == 'F4U_1D'
            recipe = Recipe.from_dict(rc)
            warnings = selection_report(recipe)['warnings']
            assert any('Cross-era training' in w for w in warnings) == training
            path = tmp_path / f'{key}.miz'
            generate(recipe, str(path))
            with zipfile.ZipFile(path) as archive:
                m = lua.loads(archive.read('mission').decode())['mission']
            countries = m['coalition']['blue']['country'].values()
            ships = [u for c in countries for g in c.get('ship', {}).get('group', {}).values()
                     for u in g['units'].values() if u['type'] == resolve(hull['ship']).id]
            assert len(ships) == 1, key
            player = next(g for c in countries for g in c.get('plane', {}).get('group', {}).values()
                          if any(u.get('skill') in ('Player', 'Client') for u in g['units'].values()))
            assert player['route']['points'][1]['linkUnit'] == ships[0]['unitId']
            assert 1965 <= m['date']['Year'] <= 1985
        page.select_option('#carrier_hull', 'stennis')
        page.reload()
        page.wait_for_function("document.getElementById('carrier_hull').value === 'stennis'")
        assert page.evaluate("recipe().home_airbase") == 'CARRIER'
        browser.close()


@pytest.mark.parametrize('width', [390, 1440])
def test_intruder_is_optional_on_nimitz_and_persists_without_changing_player(site, width):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': width, 'height': 900})
        page.goto(site + '/?v=builder&step=theater')
        page.click('#eras [data-k=coldwar]')
        page.click('#maps [data-k=syria]')
        page.click('#kinds [data-k=carrier]')
        page.click('.rstep[data-key=flight]')
        option = page.get_by_role('checkbox', name='A-6E Intruder')
        assert option.is_checked()
        page.select_option('#carrier_hull', 'stennis')
        assert not option.is_checked()
        player = page.input_value('#aircraft')
        option.check()
        page.select_option('#carrier_layout', 'recovery')
        assert page.input_value('#aircraft') == player
        assert page.evaluate("decodeRecipe(encodeRecipe(recipe())).carrier_deck_aircraft.includes('A6E')")
        page.reload()
        page.wait_for_function("document.getElementById('carrier_hull').value === 'stennis'")
        page.click('.rstep[data-key=flight]')
        assert option.is_checked()
        option.uncheck()
        assert not page.evaluate("recipe().carrier_deck_aircraft.includes('A6E')")
        page.select_option('#carrier_hull', 'invincible')
        assert option.count() == 0
        browser.close()


@pytest.mark.parametrize('width', [390, 1440])
def test_wing_preview_and_custom_deck_share(site, width):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': width, 'height': 900})
        page.set_default_timeout(8000)
        page.goto(site + '/?v=builder&step=theater')
        page.click('#eras [data-k=coldwar]')
        page.click('#maps [data-k=syria]')
        page.click('#kinds [data-k=carrier]')
        page.click('.rstep[data-key=flight]')
        page.select_option('#carrier_hull', 'cvn_75')
        player = page.input_value('#aircraft')
        page.select_option('#wing-year', '2003')
        page.select_option('#carrier_layout', 'packed')
        page.wait_for_selector('#deck-map .plane[data-key="F_14B"]')
        page.click('#deck-zoom')
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
        page.click('#deck-legend button:has-text("F-14B")')
        assert page.locator('#deck-map .faded').count()
        page.click('#deck-clear')
        page.wait_for_function("document.querySelector('#deck-count').textContent.startsWith('0 parked')")
        assert page.input_value('#aircraft') == player
        page.reload()
        page.wait_for_function("document.getElementById('carrier_hull').value === 'cvn_75'")
        page.click('.rstep[data-key=flight]')
        assert page.input_value('#wing-year') == '2003'
        assert page.evaluate('recipe().carrier_deck_aircraft') == []
        page.click('#wing-reset')
        page.wait_for_selector('#deck-map .plane')
        page.select_option('#carrier_hull', 'forrestal')
        assert page.evaluate('recipe().carrier_air_wing') is None
        browser.close()
