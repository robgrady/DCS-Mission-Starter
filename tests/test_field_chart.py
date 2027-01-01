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
