"""Campaign snapshots stay local and retain their provenance and clock basis."""
import json

import pytest

from test_refactor_browser import site


def _report():
    captured = '2026-12-31T23:59:00+00:00'
    point = dict(name='Recovery', native=None, dks='03:41:12 +2d', elapsed='40:41:12', locked=False)
    snapshot = dict(revision=2, captured=captured, groups=2, pages=5, triggers=7,
                    packages=0, turns=0, eligible=1, routes=[dict(name='Dodge', points=[point])])
    common = dict(start_time='11:00:00', field='Cairo West', aircraft='F-4E-45MC', flight='Dodge',
                  players=1, ai=1, start='HOT', date='1980-10-04', context='Alternate history',
                  sha256='a'*64, checks=['Flight matches'], native=[], unverified=[], continuity=['New story'])
    return dict(format='sortiestarter.dks-audit.v1', label='Test <img src=x>', captured=captured,
                source='DKS MCP', version='1.2.3', sorties=[
                    dict(common, number=1, title='Dodge <script>', theatre='SinaiMap', findings=[],
                         issues=['Timing gate needs review'], dks=snapshot),
                    dict(common, number=2, title='Alternates', theatre='Nevada',
                         findings=['Check the guide date'], issues=[], dks=None)])


@pytest.fixture
def page(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as runner:
        browser = runner.chromium.launch()
        tab = browser.new_page()
        tab.set_default_timeout(6000)
        errors = []
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.route('**/assets/dks-proud-phantom.json', lambda route: route.fulfill(json=_report()))
        tab.goto(site + '/dks-inspector')
        tab.locator('#audit').wait_for()
        yield tab
        browser.close()
        assert not errors


def test_sortie_readback_search_and_filter_at_phone_width(page):
    assert 'AUDIT SNAPSHOT' in page.locator('#source').inner_text()
    assert page.locator('#campaign').inner_text() == 'Test <img src=x>'
    assert not page.locator('#audit img').count()
    rows = page.locator('.sortie')
    assert rows.count() == 2
    page.get_by_label('Terrain').select_option('Sinai')
    assert rows.count() == 1
    page.get_by_label('Review status').select_option('documents')
    assert 'No matching' in page.locator('#count').inner_text()
    page.get_by_role('button', name='Clear filters').click()
    page.get_by_label('Search sorties').fill('timing gate')
    assert rows.count() == 1
    rows.locator('summary').first.focus()
    page.keyboard.press('Enter')
    rows.get_by_text('Compare route times').click()
    assert '03:41:12 +2d' in rows.locator('table').inner_text()
    assert '40:41:12' in rows.locator('table').inner_text()
    rows.get_by_text('Historical and document checks').click()
    assert 'Flight matches' in rows.inner_text() and 'New story' in rows.inner_text()
    for width in (1280, 820, 390, 320):
        page.set_viewport_size(dict(width=width,height=850))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.get_by_role('button',name='Dark mode').click()
    assert page.locator('body').get_attribute('data-mode') == 'night'


def test_local_files_never_leave_page_and_bad_inputs_keep_previous_snapshot(page):
    private = _report()
    private['label'] = 'My private review'
    del private['sorties'][0]
    requests = []
    page.wait_for_load_state('networkidle')
    page.on('request', lambda req: requests.append(req.url))

    def choose(data):
        page.locator('#report-file').set_input_files(dict(name='review.json',mimeType='application/json',
                                                         buffer=data))

    choose(json.dumps(private).encode())
    page.get_by_text('My private review').wait_for()
    assert 'YOUR FILE' in page.locator('#source').inner_text()
    assert 'No DKS snapshot' in page.locator('.sortie').inner_text()
    choose(b'{}')
    page.get_by_text('Choose a valid SimTeam').wait_for()
    choose(b' '*(4*1024*1024+1))
    page.get_by_text('Choose a report of 4 MiB').wait_for()
    assert page.locator('#campaign').inner_text() == 'My private review'
    assert not requests
    page.get_by_role('button',name='Load Proud Phantom').click()
    page.get_by_text('Test <img src=x>').wait_for()
    assert page.locator('.sortie').count() == 2


def test_bundled_snapshot_opens_in_campaign_order_and_preserves_overnight_times(site):
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as runner:
        browser = runner.chromium.launch()
        page = browser.new_page(viewport={'width': 320, 'height': 840})
        page.set_default_timeout(6000)
        page.goto(site + '/dks-inspector')
        page.locator('#audit').wait_for()
        rows = page.locator('.sortie')
        assert rows.count() == 18
        assert 'Proud Phantom' in page.locator('#campaign').inner_text()
        for row in rows.all():
            row.locator('summary').first.click()
            row.get_by_text('Compare route times').click()
            row.get_by_text('Historical and document checks').click()
        assert page.locator('tbody tr').count() == 192
        assert '16 → 17' in rows.nth(16).inner_text()
        assert '+2d' in rows.first.locator('table').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.get_by_label('Review status').select_option('clearance')
        assert rows.count() == 1 and 'Red Flag' in rows.first.inner_text()
        page.get_by_role('button', name='Clear filters').click()
        page.get_by_label('Terrain').select_option('Sinai')
        assert rows.count() == 14
        browser.close()


def test_identify_exact_original_matches_locally_even_after_rename(page):
    from hashlib import sha256
    payload = b'PK' + b'123' * 10
    report = _report()
    report['sorties'][0]['sha256'] = sha256(payload).hexdigest()
    page.locator('#report-file').set_input_files(dict(name='audit.json', mimeType='application/json',
                                                     buffer=json.dumps(report).encode()))
    page.locator('#source').filter(has_text='YOUR FILE').wait_for()
    requests = []
    page.on('request', lambda req: requests.append(req.url))
    for raw, expected in [(payload, 'Exact match'),(payload+b'X','No exact match')]:
        page.locator('#local-miz').set_input_files(dict(name='renamed.miz',mimeType='application/zip',buffer=raw))
        page.locator('#matched').filter(has_text=expected).wait_for()
    assert page.locator('details.sortie[open]').count() == 1
    assert not requests
