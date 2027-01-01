"""Exercise the real v2.13 Builder controls and preview. No simulator claims."""
import pytest

from test_refactor_browser import site
from test_route_chart import route


@pytest.fixture
def flight(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as driver:
        browser = driver.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(10000)
        errors, requests = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda req: requests.append(req.url))
        page.goto(site + '/?v=builder')
        page.wait_for_function('NAV_READY')
        page.evaluate("""r => {
            applyRecipe(r);
            showView('builder');
            showScreen('flight');
            sum();
        }""", route())
        assert not any('/api/squadron-catalog' in url for url in requests)
        yield page
        assert not errors
        browser.close()


def check_timing(page):
    page.click('#sq-preview')
    page.wait_for_function("""!document.querySelector('#sq-preview').disabled""", timeout=30000)
    assert page.is_visible('#sq-result'), page.inner_text('#sq-message')
    return page.inner_text('#sq-result')


def test_independent_flights_timing_and_restore(flight):
    page = flight
    page.click('#fm_mixed')
    page.wait_for_selector('#sq-aircraft')
    assert page.input_value('#sq-route') == 'lead'
    page.select_option('#sq-aircraft', 'F_16C_50')
    page.select_option('#sq-role', 'strike')
    page.select_option('#sq-clients', '1')
    page.select_option('#sq-loadout', 'heavy')
    page.fill('#sq-frequency', '258.5')
    page.select_option('#sq-route', 'custom')
    page.fill('#sq-wp-0-name', 'STRIKE JOIN')
    page.select_option('#sq-wp-1-purpose', 'target')
    page.click('#sq-duplicate')
    page.select_option('#sq-role', 'awacs')
    assert page.locator('#sq-clients').count() == 0
    page.click('[data-flight="0"]')
    page.fill('#sq-target', '2')
    page.fill('#sq-endurance', '1')
    page.fill('#sq-tot', '10:00:00')
    page.click('[data-flight="1"]')
    page.fill('#sq-offset', '-90')
    assert page.input_value('#sq-wp-0-name') == 'STRIKE JOIN'
    text = check_timing(page)
    assert '10:00:00' in text and '09:58:30' in text and 'endurance' in text
    assert 'orbit' in text
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden')
    saved = page.evaluate('recipe()')
    sq = saved['squadron']
    assert sq['lead_target'] == 2 and sq['lead_endurance'] == 1
    assert saved['waypoints'] == route()['waypoints']
    strike, radar = sq['flights']
    assert (strike['clients'], strike['slots'], strike['frequency']) == (1, 2, 258.5)
    assert strike['aircraft'] == 'F_16C_50' and strike['loadout'] == 'heavy'
    assert strike['waypoints'][0]['name'] == 'STRIKE JOIN' and strike['offset'] == -90
    assert radar['callsign'] != strike['callsign'] and radar['clients'] == 0
    assert radar['waypoints'] is None and radar['route_recovery'] is None
    assert saved['player_slot'] == 'client'
    assert page.evaluate("JSON.parse(localStorage.getItem('ms_recipe')).squadron") == sq
    code = page.evaluate("encodeRecipe(recipe())")
    page.click('#sq-clear')
    assert page.evaluate('recipe().squadron == null')
    page.goto(page.url.split('?')[0] + '?r=' + code)
    page.wait_for_function('NAV_READY')
    page.evaluate("showScreen('flight')")
    assert page.evaluate('recipe().squadron') == sq
    assert '3 flights' in page.inner_text('#sq-summary')
    page.click('#sq-open')
    page.click('#sq-remove')
    page.keyboard.press('Escape')
    assert page.evaluate('recipe().squadron') == sq


def test_mobile_crew_parking_and_recovery_after_timing_error(flight):
    page = flight
    page.set_viewport_size({'width': 390, 'height': 844})
    page.click('#sq-open')
    page.select_option('#sq-aircraft', 'F_16C_50')
    page.select_option('#sq-home_airbase', 'Kutaisi')
    page.select_option('#sq-start', 'warm')
    page.select_option('#sq-custom-parking', 'exact')
    stand1 = page.select_option('#sq-stand-0', index=1)[0]
    page.wait_for_function("""v=>![...document.querySelector('#sq-stand-1').options]
                            .some(o=>o.value===v)""", arg=stand1)
    stand2 = page.select_option('#sq-stand-1', index=1)[0]
    assert stand1 != stand2
    assert page.input_value('#sq-start_time') == '09:17:23'
    page.fill('#sq-start_time', '09:20:34')
    page.fill('#sq-tot', '09:20:35')
    page.click('#sq-preview')
    page.wait_for_selector('#sq-message.sq-error', timeout=30000)
    assert page.evaluate('recipe().squadron == null')
    assert page.evaluate('recipe().start_time') == '09:17:23'
    assert page.input_value('#sq-stand-0') == stand1
    page.fill('#sq-tot', '10:05:00')
    page.fill('#sq-offset', '180')
    plan = check_timing(page)
    assert '10:08:00' in plan and '09:20:34' in plan
    assert page.eval_on_selector('#sq-scroll', 's=>s.scrollWidth<=s.clientWidth')
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden')
    assert page.evaluate('recipe().squadron.flights[0].parking') == [int(stand1), int(stand2)]
    assert page.evaluate('recipe().start_time') == '09:20:34'
    page.click('#sq-open')
    page.click('#sq-auto-start')
    page.click('#sq-cancel')
    assert page.evaluate('recipe().start_time') == '09:20:34'
    page.click('#sq-clear')
    assert page.evaluate('recipe().start_time') == '09:20:34'
    page.click('#sq-open')
    page.click('#sq-auto-start')
    assert page.input_value('#sq-start_time') == ''
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden', timeout=30000)
    assert page.evaluate('recipe().start_time == null')


def test_cold_war_custom_route_and_catalog_retry(flight):
    page = flight
    page.evaluate("""r => {applyRecipe(r); showScreen('flight'); sum()}""",
                  {**route(), 'aircraft': 'F_4E_45MC', 'era': 'coldwar',
                   'mission_date': '1980-06-01'})
    page.route('**/api/squadron-catalog',
               lambda r: r.fulfill(status=503, json={'detail': 'Catalog busy'}), times=1)
    page.click('#sq-open')
    page.click('#sq-retry')
    page.select_option('#sq-role', 'cover')
    page.select_option('#sq-clients', '0')
    page.select_option('#sq-position', 'll')
    page.fill('#sq-start_altitude', '15000')
    page.fill('#sq-start_speed', '350')
    page.fill('#sq-start-lat', '42.25')
    page.fill('#sq-start-lon', '42.25')
    page.select_option('#sq-route', 'custom')
    page.click('#sq-new-point')
    page.fill('#sq-wp-3-name', 'TURN SOUTH')
    page.fill('#sq-wp-3-altitude', '12500')
    page.fill('#sq-wp-3-speed', '360')
    page.fill('#sq-wp-3-pos-lat', '42.15')
    page.fill('#sq-wp-3-pos-lon', '42.15')
    page.click('#sq-wp-3-up')
    page.click('#sq-wp-3-remove')
    page.select_option('#sq-route', 'local')
    page.select_option('#sq-route', 'custom')
    assert page.input_value('#sq-wp-2-name') == 'TURN SOUTH'
    page.select_option('#sq-route_recovery', 'Kobuleti')
    check_timing(page)
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden')
    cover = page.evaluate('recipe().squadron.flights[0]')
    assert cover['aircraft'] == 'F_4E_45MC' and cover['clients'] == 0
    assert cover['start_position'] == {'lat': 42.25, 'lon': 42.25}
    assert cover['start_altitude'] == pytest.approx(4572)
    assert cover['start_speed'] == pytest.approx(350 * 1852 / 3600)
    assert cover['waypoints'][2]['altitude'] == pytest.approx(3810)
    assert cover['waypoints'][2]['speed'] == pytest.approx(185.2)
    assert cover['route_recovery'] == 'Kobuleti'
    assert [p['name'] for p in cover['waypoints']] == ['JOIN', 'OUT', 'TURN SOUTH']


def test_squadron_timing_markers_recalculate_and_reject_impossible_drags(flight):
    page = flight
    page.click('#sq-open')
    page.wait_for_selector('#sq-aircraft')
    page.fill('#sq-start_time', '09:00:00')
    page.fill('#sq-tot', '10:00:00')
    page.fill('#sq-offset', '-90')
    check_timing(page)

    def move(index, key):
        marker = page.locator(f'#sq-marker-{index}')
        marker.press(key)
        page.wait_for_function("!document.querySelector('#sq-preview').disabled", timeout=30000)

    move(0, 'ArrowRight')
    assert page.input_value('#sq-tot') == '10:00:01'
    assert page.input_value('#sq-offset') == '-90'
    assert '09:58:31' in page.inner_text('#sq-result')
    move(1, 'ArrowRight')
    assert page.input_value('#sq-offset') == '-89'
    assert '09:58:32' in page.inner_text('#sq-result')
    move(0, 'Home')
    assert 'Previous times kept' in page.inner_text('#sq-adjust-status')
    assert page.input_value('#sq-tot') == '10:00:01'
    assert page.input_value('#sq-marker-0') == '36001'
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden')
    plan = page.evaluate('recipe().squadron')
    assert plan['tot'] == '10:00:01' and plan['flights'][0]['offset'] == -89


def open_land_flight(page, slots=1):
    setup = {**route(), 'aircraft': 'F_16C_50', 'start': 'cold', 'slots': slots}
    for name in ('start_position', 'start_altitude'):
        setup.pop(name)
    page.evaluate('r=>{ applyRecipe(r); showScreen("flight"); sum(); }', setup)
    page.click('#fs-open')
    page.wait_for_selector('#fs-stand')


def test_solo_stand_map_keeps_player_and_restores_link(flight):
    page = flight
    open_land_flight(page)
    # An empty selection cannot replace the original automatic allocation.
    assert page.is_disabled('#fs-use')
    assert page.locator('#fs-map line').count() >= 2
    page.locator('#fs-map g').first.click()
    if page.is_disabled('#fs-use'):  # a numbered marker zooms into its stands
        page.locator('#fs-map [data-stand]').first.click()
    assert page.locator('#fs-map .va-silhouette').count() == 1
    chosen = int(page.input_value('#fs-stand'))
    page.click('#fs-use')
    saved = page.evaluate('recipe()')
    assert saved['start_parking'] == [chosen]
    assert not saved.get('squadron') and saved.get('player_slot') != 'client'
    code = page.evaluate('encodeRecipe(recipe())')
    page.goto(page.url.split('?')[0]+'?r='+code)
    page.wait_for_function('NAV_READY')
    page.evaluate('showScreen("flight")')
    assert page.evaluate('recipe().start_parking') == [chosen]
    page.click('#fs-open')
    page.wait_for_selector('#fs-stand')
    assert int(page.input_value('#fs-stand')) == chosen
    page.click('#fs-close')
    page.select_option('#start', 'warm')
    assert page.evaluate('recipe().start_parking') == [chosen]
    page.select_option('#home', 'Batumi')
    assert page.evaluate('recipe().start_parking==null')
    assert 'automatic' in page.inner_text('#fs-summary')
    page.select_option('#start', 'air')
    assert not page.is_visible('#fs-open')


def test_start_stands_mobile_roster_claims_and_automatic(flight):
    page = flight
    page.set_viewport_size({'width': 390, 'height': 844})
    open_land_flight(page, slots=2)
    assert page.eval_on_selector('#fs-picker', 'e=>e.scrollWidth<=e.clientWidth')
    a = page.select_option('#fs-stand', index=1)[0]
    assert page.input_value('#fs-seat') == '1'
    assert page.locator(f'#fs-stand option[value="{a}"]').count() == 0
    b = page.select_option('#fs-stand', index=1)[0]
    page.click('#fs-use')
    assert page.evaluate('recipe().start_parking') == [int(a), int(b)]
    page.click('#sq-open')
    page.select_option('#sq-start', 'warm')
    page.click('#sq-stands')
    assert page.locator(f'#fs-stand option[value="{a}"]').count() == 0
    assert page.locator(f'#fs-stand option[value="{b}"]').count() == 0
    assert page.inner_text('#fs-occupied')
    c = page.select_option('#fs-stand', index=1)[0]
    d = page.select_option('#fs-stand', index=1)[0]
    page.click('#fs-use')
    assert page.input_value('#sq-stand-0') == c
    assert page.input_value('#sq-stand-1') == d
    page.click('[data-flight="0"]')
    page.wait_for_selector('#sq-stand-0')
    assert page.locator(f'#sq-stand-0 option[value="{c}"]').count() == 0
    assert page.input_value('#sq-stand-0') == a
    check_timing(page)
    page.click('#sq-apply')
    page.wait_for_selector('#sq-editor', state='hidden')
    saved = page.evaluate('recipe()')
    assert saved['squadron']['lead_parking'] == [int(a), int(b)]
    assert saved['squadron']['flights'][0]['parking'] == [int(c), int(d)]
    assert not saved.get('start_parking')
    page.click('#sq-clear')
    assert page.evaluate('recipe().start_parking') == [int(a), int(b)]
    page.click('#fs-open')
    page.click('#fs-auto')
    assert page.evaluate('recipe().start_parking==null')


def test_changing_aircraft_during_catalog_load_queues_latest_stands(flight):
    """The generator admits one request at a time, even on quick mobile edits."""
    page = flight
    held, seen = [], []

    def hold_initial_chart(route):
        payload = route.request.post_data_json
        if payload.get("aircraft"):
            seen.append(payload["aircraft"])
            if len(seen) == 1:
                held.append(route)
                return
        route.continue_()

    page.route("**/api/squadron-catalog", hold_initial_chart)
    with page.expect_request(lambda r: r.url.endswith("/api/squadron-catalog")
                             and r.post_data_json.get("aircraft")):
        page.click("#sq-open")
    page.select_option("#sq-aircraft", "F_16C_50")
    page.select_option("#sq-home_airbase", "Kutaisi")
    page.select_option("#sq-start", "warm")
    assert len(seen) == 1
    held[0].continue_()
    page.wait_for_selector("#sq-stands")
    assert seen == [seen[0], "F_16C_50"]
    page.click("#sq-stands")
    assert page.locator("#fs-stand option").count() > 2
