"""Mission Inspector reads the selected files and keeps the live DKS plan separate."""
from hashlib import sha256

from test_dks_review import _flight, _mission, _zip
from test_dks_ui import download_bytes, page
from test_refactor_browser import site


def _prepare(page, source):
    page.route('**/api/generate', lambda r: r.fulfill(body=source, headers={
        'Content-Disposition': 'attachment; filename="readiness.miz"'}))
    page.evaluate("showView('builder'); showScreen('review')")
    assert download_bytes(page, '#gen2') == source
    page.locator('#kit_box .kit_dks').click()
    dialog = page.locator('#dks-review')
    dialog.locator('[data-inspector]').wait_for()
    return dialog


def test_inspector_reports_crew_fuel_and_parking_without_losing_clock_or_export_state(page):
    original = _flight('Dodge <img src=x>')
    original['route']['points'][1].update(type='TakeOffParkingHot', airdromeId=2)
    original['units'][1].update(payload={'fuel': '3400'}, parking=38, parking_id='J-<img src=x>')
    mission = _mission(original)
    mission['date'] = dict(Year=1980, Month=6, Day=2)
    raw = _zip(mission)
    dialog = _prepare(page, raw)
    box = dialog.locator('[data-inspector]')
    toggle = box.get_by_role('button', name='Squadron readiness')
    summary = box.inner_text()
    for text in ('1980-06-02', '1 editable trigger', '0 zones', '1 kneeboard image', '1 Client', 'live package'):
        assert text in summary
    assert toggle.get_attribute('aria-expanded') == 'false'
    toggle.focus()
    page.keyboard.press('Enter')
    assert toggle.get_attribute('aria-expanded') == 'true'
    facts = box.locator('.dks-readiness-file').first
    native = facts.inner_text()
    flight = box.locator('.dks-readiness-flight').first
    for text in ('3 / 3', '305.725', '3,400', 'J-<img src=x>', sha256(raw).hexdigest()):
        assert text in box.inner_text()
    assert not box.locator('img').count()
    dialog.locator('select').select_option('mission')
    assert toggle.get_attribute('aria-expanded') == 'true'
    assert box.locator('.dks-readiness-file').first.inner_text() == native

    def compare(export):
        with page.expect_response('**/api/dks-review'):
            dialog.locator('input').set_input_files(
                {'name':'updated.miz', 'mimeType':'application/octet-stream', 'buffer':export})
        page.wait_for_function("!document.querySelector('#dks-review input').disabled")

    original['units'][1]['payload']['fuel'] = 0
    compare(_zip(mission))
    files = box.locator('.dks-readiness-file')
    assert files.count() == 2 and files.first.inner_text() == native
    assert 'DKS export' in files.last.inner_text() and 'Fuel' in files.last.inner_text()
    assert 'to review' in files.last.inner_text()
    assert 'Changed' in flight.inner_text()
    assert '3,400' in flight.inner_text()
    for width in (1280, 820, 390, 320):
        page.set_viewport_size({'width':width, 'height':850})
        assert dialog.evaluate('e => e.scrollWidth <= e.clientWidth')
        assert files.evaluate_all('nodes => nodes.every(e => e.scrollWidth <= e.clientWidth)')
    compare(b'bad archive')
    assert files.count() == 1 and files.first.inner_text() == native
    assert 'DKS export' not in box.inner_text()
    toggle.click()
    assert flight.is_hidden()


def test_campaign_review_opens_separately_without_sending_the_mission(page, site):
    raw = _zip(_mission(_flight()))
    dialog = _prepare(page, raw)
    link = dialog.get_by_role('link', name='Open campaign review')
    assert 'noopener' in link.get_attribute('rel')
    with page.expect_popup() as opened:
        link.click()
    review = opened.value
    review.wait_for_load_state()
    assert review.url == site + '/dks-inspector'
    assert review.evaluate('window.opener === null')
    review.close()
    assert dialog.is_visible()
    assert download_bytes(page, '#dks-review [data-download]') == raw


def test_same_name_on_two_export_flights_never_creates_a_false_pair(page):
    dialog = _prepare(page, _zip(_mission(_flight())))
    dialog.locator('[data-readiness-toggle]').click()
    dialog.locator('input').set_input_files({
        'name': 'ambiguous.miz', 'mimeType':'application/octet-stream',
        'buffer': _zip(_mission(_flight(), _flight()))})
    page.wait_for_function("!document.querySelector('#dks-review input').disabled")
    box = dialog.locator('[data-inspector]')
    assert box.locator('.dks-readiness-flight').count() == 3
    assert box.inner_text().count('no unique match') == 3
    assert not box.locator('thead').count()
