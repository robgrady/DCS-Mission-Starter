"""Browser checks for the local field plot and the opt-in, mocked street overlay."""
from io import BytesIO

from PIL import Image
import pytest

from test_mission_layers import mission, miz
from test_refactor_browser import site


def open_field(page, site, upload=False):
    page.goto(site+'/?v=builder')
    page.wait_for_function('NAV_READY')
    if upload:
        page.click('#sec_era .open-layers')
        page.set_input_files('#layer-file',dict(name='flight.miz', mimeType='application/octet-stream',
                                                 buffer=miz(mission())))
        page.click('#va-upload')
    else:
        page.click('.rstep[data-key="airfields"]')
        page.click('#va-builder')
    page.wait_for_selector('#va-map .va-player')


@pytest.fixture
def chart():
    pw = pytest.importorskip('playwright.sync_api')
    with pw.sync_playwright() as p, p.chromium.launch() as browser:
        page = browser.new_page(viewport={'width':1280,'height':900})
        page.set_default_timeout(6000)
        errors = []
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        # Never go to a live tile service, including on an unexpected default fetch.
        page.route('**://*.openstreetmap.org/**',lambda route: route.abort())
        yield page
        assert not errors


def span(page):
    return float(page.inner_text('#va-position').split()[-2])


@pytest.mark.parametrize('upload,width,mode', [(False,1280,'paper'),(True,390,'night')])
def test_flight_field_and_free_stand_clusters(chart, site, upload, width, mode):
    page = chart
    page.set_viewport_size({'width':width,'height':850})
    open_field(page,site,upload)
    page.evaluate('mode=>document.body.dataset.mode=mode',mode)
    assert page.eval_on_selector('#va', 'd=>d.scrollWidth <= d.clientWidth')
    field_span = span(page)
    n = page.locator('#va-stand option').count()
    assert page.eval_on_selector('#va-map', '''map=>map.querySelectorAll("g[data-id][class]").length+
        [...map.querySelectorAll(".va-group text")].reduce((sum, t)=>sum+Number(t.textContent),0)''') == n
    assert page.locator('#va-map .va-runway').count() > 0
    assert page.eval_on_selector('#va-map', '''map=>{
        const boxes=[...map.querySelectorAll('text')].map(n=>n.getBoundingClientRect());
        return boxes.every((a,i)=>boxes.slice(i+1).every(b=>
            a.right<=b.left || b.right<=a.left || a.bottom<=b.top || b.bottom<=a.top));
    }''')
    initial = page.input_value('#va-stand')
    cluster = page.locator('#va-map .va-group').first
    if upload:
        cluster.click()
    else:
        cluster.press('Enter')
    assert span(page) < field_span
    assert page.input_value('#va-stand') == initial
    page.click('#va-fit')
    assert span(page) == field_span
    pilot = page.locator('#va-map .va-player').first.get_attribute('data-id')
    page.click('#va-flight')
    assert span(page) < field_span
    assert page.input_value('#va-stand') == pilot
    assert page.is_disabled('#va-add') and page.is_disabled('#va-reserve')
    assert 'PILOT' in page.locator('#va-map').text_content()
    assert page.eval_on_selector('#va-map', '''map=>{
        const m=map.querySelector(".va-player").transform.baseVal.getItem(0).matrix;
        return Math.abs(m.e-map.clientWidth/2)<1 && Math.abs(m.f-map.clientHeight/2)<1;
    }''')
    page.click('#va-fit')
    page.uncheck('#va-strips')
    assert page.locator('#va-map .va-runway').count() == 0
    page.check('#va-strips')
    assert page.locator('#va-map .va-runway').count() > 0
    page.select_option('#va-stand', initial)
    page.click('#va-reserve')
    page.fill('#va-qty','3')
    page.click('#va-fill')
    page.click('#va-fit')
    page.click('#va-plan')
    assert page.locator('#va-map .va-added').count() == 3
    assert page.locator('#va-map .va-reserve').count() == 1
    assert page.inner_text('#va-count') == '3 planned · 1 reserved'
    if upload:
        page.click('#va-fit')
        for width in (320, 375, 768, 1190):
            page.set_viewport_size({'width':width,'height':850})
            page.wait_for_function("""n=> {
                const map = document.querySelector('#va-map');
                return map.querySelectorAll("g[data-id][class]").length +
                    [...map.querySelectorAll(".va-group text")].reduce((sum,t)=>sum+Number(t.textContent),0) === n
                    && map.querySelector(".va-player");
            }""",arg=n)
            assert page.eval_on_selector('#va', 'd=>d.scrollWidth <= d.clientWidth')


def test_street_tiles_manual_only_and_local_fallback(chart, site):
    page = chart
    image = BytesIO()
    Image.new('RGB',(16,16),'#dce4da').save(image,'PNG')
    requests = []
    def local_tile(route):
        requests.append(route.request.url)
        route.fulfill(content_type='image/png',body=image.getvalue())
    page.route('https://tile.openstreetmap.org/**',local_tile)
    open_field(page,site)
    page.click('#va-flight')
    page.wait_for_timeout(320)  # Beyond the 240 ms tile debounce.
    assert not requests and page.is_hidden('#va-attribution')
    selected = page.input_value('#va-stand')
    transform = page.locator('#va-map .va-player').first.get_attribute('transform')
    page.check('#va-street')
    page.wait_for_function('document.querySelector("#va-tiles img")?.naturalWidth===16')
    assert requests and page.is_visible('#va-attribution')
    assert page.eval_on_selector_all('#va-tiles img',
        'tiles=>tiles.every(img=>img.style.transform.startsWith("matrix("))')
    assert page.locator('#va-map .va-player').first.get_attribute('transform') == transform
    page.uncheck('#va-street')
    assert not page.locator('#va-tiles img').count()
    # Change zoom to ensure a fresh tile URL even with a browser image cache.
    page.click('#va-fit')
    transform = page.locator('#va-map .va-player').first.get_attribute('transform')
    page.route('https://tile.openstreetmap.org/**',lambda route: route.abort())
    page.check('#va-street')
    page.wait_for_function('!document.getElementById("va-street").checked')
    assert 'local stand chart' in page.inner_text('#va-status')
    assert page.is_hidden('#va-attribution') and page.input_value('#va-stand') == selected
    assert page.locator('#va-map .va-player').first.get_attribute('transform') == transform


def test_last_visible_heading_is_exported_and_draft_restored(chart,site):
    import math
    from test_mission_layers import read
    open_field(chart, site, True)
    chart.select_option('#va-type','F-4E')
    chart.select_option('#va-stand','x2')
    chart.fill('#va-angle','145')
    chart.click('#va-add')
    chart.fill('#va-angle','215')
    chart.click('#va-apply')
    chart.click('#layer-preview')
    with chart.expect_download() as download:
        chart.click('#layer-save')
    saved=read(download.value.path().read_bytes())
    groups=saved['coalition']['blue']['country'][1]['static']['group']
    unit=next(iter(groups.values()))['units'][1]
    assert math.degrees(unit['heading']) == pytest.approx(215)
    field=chart.input_value('#layer-field')
    chart.select_option('#layer-field',value=chart.locator('#layer-field option:not(:checked)').first.get_attribute('value'))
    chart.select_option('#layer-field',value=field)
    assert '1 aircraft' in chart.inner_text('#va-upload-summary')
    chart.click('#va-upload')
    chart.wait_for_selector('#va-map:visible')
    assert chart.input_value('#va-angle') == '215'


def test_opening_chart_does_not_replace_automatic_dressing(chart,site):
    open_field(chart, site)
    assert chart.is_disabled('#va-apply')
    chart.keyboard.press('Escape')
    assert chart.evaluate('recipe().visual_airfield == null')


@pytest.mark.parametrize('width', [1280, 390])
def test_aircraft_filters_chart_clusters_and_stand_list(chart, site, width):
    from missiongen.mission_layers import process

    chart.set_viewport_size({'width': width, 'height': 844})
    open_field(chart, site, upload=True)
    chart.evaluate('document.fonts.ready')
    # The inspector must be usable before scrolling, even with sticky actions.
    assert chart.eval_on_selector('#va', '''dialog => {
        const top = dialog.querySelector('header').getBoundingClientRect().bottom;
        const bottom = dialog.querySelector('footer').getBoundingClientRect().top;
        return ['#va-type', '#va-stand', '#va-map', '#va-add'].every(id => {
            const box = dialog.querySelector(id).getBoundingClientRect();
            return box.height > 0 && box.top >= top && box.bottom <= bottom;
        });
    }''')
    assert chart.evaluate('document.activeElement.id') == 'va-type'
    chart.keyboard.press('Tab')
    assert chart.evaluate('document.activeElement.id') == 'va-stand'
    inventory, _ = process(miz(mission()), dict(layout=True, field=4, country='blue-2', era='coldwar'))
    stands = inventory['stands']
    free_count = sum(not s['owner'] for s in stands)
    for model in ('B-52H', 'F-4E'):
        chart.select_option('#va-type', model)
        chart.click('#va-fit')
        suitable = {s['id'] for s in stands if model in s['fits']}
        assert 0 < len(suitable) <= free_count
        assert chart.inner_text('#va-fits').startswith(f'{len(suitable)} of {free_count} free stands')
        assert set(chart.locator('#va-stand optgroup[label="Suitable stands"] option')
                   .evaluate_all('options => options.map(o => o.value)')) == suitable
        counts = chart.eval_on_selector('#va-map', '''map => {
            const clustered = [...map.querySelectorAll('.va-group text')]
                .reduce((total, t) => total + Number(t.textContent), 0);
            const boxes = [...map.querySelectorAll('text')].map(t => t.getBoundingClientRect());
            const overlap = boxes.some((a, i) => boxes.slice(i + 1).some(b =>
                a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom));
            return {total: clustered + map.querySelectorAll('g[data-id][class]').length,
                    fits: clustered + map.querySelectorAll('.va-free').length, overlap};
        }''')
        assert counts == {'total': len(stands), 'fits': len(suitable), 'overlap': False}
        assert chart.eval_on_selector('#va', 'd => d.scrollWidth <= d.clientWidth')
        if model == 'B-52H':
            chart.select_option('#va-stand', 'x2')  # F162 fits a Phantom, not a B-52H.
            assert chart.is_disabled('#va-add')
            assert 'width' in chart.inner_text('#va-state')
            chart.click('#va-nearest')
            assert chart.input_value('#va-stand') in suitable
            assert chart.is_enabled('#va-add')


def test_drag_parked_aircraft_undo_redo_and_review(chart, site):
    open_field(chart, site, upload=True)
    chart.select_option('#va-type', 'F-4E')
    chart.select_option('#va-stand', 'x3')
    chart.fill('#va-angle', '130')
    assert chart.locator('.va-free[data-id="x3"] .va-silhouette').get_attribute(
        'transform').startswith('rotate(130)')
    chart.click('#va-add')
    chart.locator('#va-map').scroll_into_view_if_needed()

    def point(key):
        # Use the actual centre of the stand, independent of labels and aircraft heading.
        return chart.eval_on_selector(f'#va-map g[data-id="{key}"][class]',
                                      'g => {const m=g.getScreenCTM(); return [m.e, m.f]}')

    def assert_placement(key, name):
        assert chart.locator('#va-map .va-added').get_attribute('data-id') == key
        assert chart.inner_text('#va-count') == '1 planned · 0 reserved'
        assert name in chart.inner_text('#va-review')
        assert '130.0° manual' in chart.inner_text('#va-review')

    assert_placement('x3', 'F174')
    # Adjacent stands are too close for a duplicate. Moving must release the source.
    start, finish = point('x3'), point('x4')
    chart.mouse.move(*start)
    chart.mouse.down()
    chart.mouse.move(*finish, steps=8)
    chart.mouse.up()
    assert_placement('x4', 'F173')
    chart.click('#va-undo')
    assert_placement('x3', 'F174')
    chart.click('#va-redo')
    assert_placement('x4', 'F173')
    chart.click('#va-apply')
    assert 'F173' in chart.inner_text('#va-upload-list')


def test_builder_export_keeps_solo_pilot_and_last_static_edit(chart, site):
    import math
    import zipfile
    from dcs import lua
    chart.goto(site+'/?v=builder')
    chart.wait_for_function('NAV_READY')
    chart.evaluate("""()=>{
        applyRecipe({map:'caucasus',era:'modern',aircraft:'F_16C_50',home_airbase:'Kutaisi',
                     start:'cold',slots:1,player_slot:'player'});
        showScreen('flight');sum();
    }""")
    chart.click('#fs-open')
    chart.select_option('#fs-stand','35')
    chart.click('#fs-use')
    chart.click('.rstep[data-key="airfields"]')
    chart.click('#va-builder')
    chart.wait_for_selector('#va-map .va-player')
    assert chart.locator('#va-map .va-player').get_attribute('data-id') == 'x35'
    chart.click('#va-add')
    chart.fill('#va-angle','145')
    chart.click('#va-copy')
    assert '2 planned' in chart.inner_text('#va-count')
    chart.click('#va-undo')
    chart.select_option('#va-stand',chart.evaluate("document.querySelector('#va-map .va-added').dataset.id"))
    chart.fill('#va-angle','215')
    chart.click('#va-apply')
    assert '215.0° manual' in chart.inner_text('#va-builder-list')
    planned=chart.evaluate('recipe().visual_airfield.items[0]')
    chart.click('.rstep[data-key="review"]')
    with chart.expect_download(timeout=20000) as result:
        chart.click('#gen2')
    with zipfile.ZipFile(result.value.path()) as z:
        mission=lua.loads(z.read('mission').decode())['mission']
    countries=mission['coalition']['blue']['country'].values()
    pilots=[u for c in countries for g in c.get('plane',{}).get('group',{}).values()
            for u in g['units'].values() if u['skill'] in ('Player','Client')]
    assert [(u['skill'],u['parking']) for u in pilots] == [('Player',35)]
    parked=[g for c in countries for g in c.get('static',{}).get('group',{}).values()
            if g['name'].startswith('SS Ramp ')]
    assert len(parked)==1 and parked[0]['name'].endswith(' '+planned[0])
    u=parked[0]['units'][1]
    assert u['type']==planned[1]
    assert math.degrees(u['heading'])==pytest.approx(215)


def test_layout_names_are_reusable_and_livery_survives_change(chart,site):
    open_field(chart,site,upload=True)
    chart.select_option('#va-type','F-4E')
    chart.select_option('#va-paint','')
    chart.select_option('#va-stand','x3')
    assert chart.input_value('#va-paint')==''
    chart.click('#va-add')
    for name,heading in [('Visitors',120),('Home',145)]:
        chart.fill('#va-angle',str(heading))
        chart.fill('#va-layout-name',name)
        chart.click('#va-save')
    chart.click('#va-clear')
    chart.fill('#va-layout-name','Visitors')
    chart.click('#va-load')
    assert '120.0° manual' in chart.inner_text('#va-review')
    chart.click('#va-move')
    chart.select_option('#va-stand','x4')
    assert 'F173' in chart.inner_text('#va-review')
    assert 'DCS default' in chart.inner_text('#va-review')
