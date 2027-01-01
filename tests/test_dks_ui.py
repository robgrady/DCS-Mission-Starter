"""Rehearse private DKS handoff in Chromium, without contacting DKS or publishing."""
from pathlib import Path

import pytest

from test_dks_review import _flight, _mission, _zip
from test_refactor_browser import site


@pytest.fixture
def page(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as runner:
        browser = runner.chromium.launch()
        tab = browser.new_page()
        errors, remote = [], []
        tab.set_default_timeout(10000)
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.route('https://www.digitalkneeboardsimulator.com/**',
                  lambda r: (remote.append(r.request.url), r.abort()))
        tab.goto(site + '/?v=builder')
        tab.wait_for_function('typeof NAV_READY !== "undefined" && NAV_READY')
        yield tab
        browser.close()
        assert not errors and not remote


def download_bytes(page, selector):
    with page.expect_download() as download:
        page.locator(selector).click()
    return Path(download.value.path()).read_bytes()


def test_kit_reviews_exact_download_and_flags_changed_export(page):
    # Serve a known archive with a midnight rollover, then change the live Builder.
    baseline = _zip(_mission(_flight(), _flight('Colt 1')))
    page.route('**/api/generate', lambda r: r.fulfill(body=baseline, headers={
        'Content-Disposition': 'attachment; filename="original.miz"'}))
    page.evaluate("showView('builder'); showScreen('review')")
    assert download_bytes(page, '#gen2') == baseline
    page.evaluate("document.getElementById('seed').value = '782'")
    page.locator('#kit_box .kit_dks').click()
    dialog = page.locator('#dks-review')
    flag = dialog.locator('.dks-flag')
    assert flag.inner_text() == 'Awaiting DKS export'
    assert dialog.locator('[data-retry]').is_hidden()
    assert dialog.locator('a[target=_blank]').get_attribute('href') == 'https://www.digitalkneeboardsimulator.com/missions'
    for prompt in ('Only me', 'More → Plan flights', 'Add 2 flights', 'Plan → Waypoints', 'Keep Local'):
        assert prompt in dialog.inner_text()
    assert download_bytes(page, '#dks-review [data-download]') == baseline
    gate = dialog.locator('.dks-flight').first.locator('dd.dks-gate').first
    assert gate.inner_text() == '00:00:40 +1d'
    dialog.locator('summary').first.click()
    assert not dialog.locator('details').first.evaluate('e => e.open')
    dialog.locator('select').select_option('mission')
    assert gate.inner_text() == '00:01:30'
    assert not dialog.locator('details').first.evaluate('e => e.open')

    def compare(data):
        with page.expect_response('**/api/dks-review'):
            dialog.locator('input').set_input_files(
                {'name':'new.miz', 'mimeType':'application/octet-stream', 'buffer':data})
        page.wait_for_function("!document.querySelector('#dks-review input').disabled")

    compare(baseline)
    assert flag.inner_text() == 'Identical files'
    compare(b'bad archive')
    assert 'Export not compared' in dialog.locator('[data-state]').inner_text()
    assert dialog.locator('.dks-pair').count() == 0
    flight = _flight()
    flight['route']['points'].clear()
    compare(_zip(_mission(flight, _flight('Colt 1'))))
    assert flag.inner_text() == 'Needs review'
    assert 'No in-flight route points' in dialog.inner_text()
    flight = _flight()
    flight['route']['points'][2].update(ETA=110)
    compare(_zip(_mission(flight)))
    assert flag.inner_text() == 'Needs review'
    assert 'Flight missing from export' in dialog.inner_text()
    assert '00:20 late' in dialog.inner_text()
    dialog.locator('select').select_option('air')
    for width in (1280, 390, 320):
        page.set_viewport_size({'width':width,'height':850})
        assert dialog.evaluate('e => e.scrollWidth <= e.clientWidth')


def test_library_original_overlay_and_edited_copy_stay_separate(page):
    original = _zip(_mission(_flight('Dodge <img src=x>')))
    edited = _zip(_mission(_flight('Springfield 1')))
    requested, edits = [], []

    def serve(route):
        request = route.request
        if request.method == 'POST':
            edits.append(request.post_data_json)
            route.fulfill(body=edited)
        else:
            requested.append(request.url)
            route.fulfill(body=original)

    page.route('**/api/pack/dks_case/**', serve)
    page.evaluate("""() => {
      showView('library');
      OPT.terrain_bases = {nevada:{}, sinai:{}};
      OPT.templates.pack_dks_case = {label:'My exercise', pack:{
        id:'dks_case', revision:'edition1', map_overlays:true, events:[
          {label:'First night', miz:'mission.miz', id:'night',
           exercise_settings:['weather'], exercise_settings_url:'/api/pack/dks_case/edit?revision=edition1'}
        ]}};
      openDetail('pack_dks_case');
    }""")
    page.locator('#campaign-map').select_option('both')
    page.locator('#libdetail [data-dks-source]').click()
    assert 'Dodge <img src=x>' in page.locator('#dks-review .dks-flight h4').inner_text()
    assert page.locator('#dks-review img').count() == 0
    assert requested[0].endswith('/mission.miz?revision=edition1&overlay=both')
    page.keyboard.press('Escape')
    page.wait_for_selector('#dks-review', state='detached')
    assert page.locator('#libdetail').is_visible()
    page.locator('.exercise-settings summary').click()
    page.locator('.exercise-settings select').select_option('overcast')
    assert download_bytes(page, '.exercise-settings button:not([data-dks-copy])') == edited
    page.locator('[data-dks-copy]').click()
    assert page.locator('#dks-review .dks-flight h4').inner_text() == 'Springfield 1'
    assert download_bytes(page, '#dks-review [data-download]') == edited
    assert edits == [{'weather':'overcast'}]
    page.locator('#dks-review [data-close]').click()
    page.locator('.exercise-settings select').select_option('clear')
    page.locator('[data-dks-copy]').click()
    assert 'Clear' in page.locator('#dks-review [data-label]').inner_text()
    assert edits[-1] == {'weather':'clear'}


def test_dks_pages_are_opt_in_and_bound_to_reviewed_pair(page):
    """Exercise button state independently from the worker's PNG filtering tests."""
    from server.dks_review import review

    source = _zip(_mission(_flight()))
    export = _zip(_mission(_flight('Colt 1')))
    merged = _zip(_mission(_flight()), 'KNEEBOARD/F-4E-45MC/IMAGES/01.png')
    requests = []

    def add_pages(route):
        requests.append(route.request.post_data_buffer)
        if len(requests) == 1:
            route.fulfill(status=422, json={'detail':'Try <b>again</b>'})
        else:
            route.fulfill(body=merged)

    page.route('**/api/dks-pages', add_pages)
    page.route('**/api/generate', lambda r: r.fulfill(body=source, headers={
        'Content-Disposition': 'attachment; filename="flight.miz"'}))
    page.evaluate("showView('builder'); showScreen('review')")
    assert download_bytes(page, '#gen2') == source
    page.locator('#kit_box .kit_dks').click()
    dialog = page.locator('#dks-review')
    dialog.locator('.dks-flag').wait_for()
    pages = dialog.locator('[data-pages]')
    assert pages.is_hidden()
    result = review(source, export)
    result['page_count'] = 18
    page.route('**/api/dks-review', lambda r: r.fulfill(json=result), times=1)
    dialog.locator('input').set_input_files(
        {'name':'export.miz','mimeType':'application/octet-stream','buffer':export})
    pages.wait_for()
    assert 'Download original + 18 DKS pages' in pages.inner_text()
    assert not requests
    button = pages.locator('button')
    button.click()
    pages.locator('.dks-warning').wait_for()
    assert 'Try <b>again</b>' in pages.inner_text()
    with page.expect_download() as event:
        button.click()
    assert event.value.suggested_filename == 'flight-with-DKS-pages.miz'
    assert Path(event.value.path()).read_bytes() == merged
    assert len(requests) == 2 and all(source in req and export in req for req in requests)
    assert dialog.locator('.dks-flag').inner_text() == 'Needs review'
    assert download_bytes(page, '#dks-review [data-download]') == source
    dialog.locator('input').set_input_files(
        {'name':'invalid.miz','mimeType':'application/octet-stream','buffer':b'invalid'})
    page.wait_for_function("!document.querySelector('#dks-review input').disabled")
    assert pages.is_hidden() and len(requests) == 2
