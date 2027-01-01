"""Browser rehearsal of the v2.12 authored route workspace, without simulator claims."""
import pytest

from test_authored_route import BASE
from test_refactor_browser import site


def route():
    # Two 10 NM legs. At 100 then 200 m/s they take 185 then 93 seconds.
    return {**BASE, "home_airbase": "Kutaisi", "route_recovery": "Kobuleti",
            "waypoints": [
                dict(name=name, id=name.lower(), position={"x": x, "y": y}, altitude=3048, speed=speed)
                for name, x, y, speed in [
                    ("JOIN", -280000, 650000, 150),
                    ("OUT", -280000, 668520, 100),
                    ("TURN", -261480, 668520, 200),
                ]
            ]}


def open_route(page, site):
    page.goto(site + '/?v=builder')
    page.wait_for_function("NAV_READY")
    page.evaluate("""recipe => {
        applyRecipe(recipe);
        showView('builder');
        showScreen('world');
    }""", route())
    page.wait_for_selector('#route_map .route-marker')


@pytest.mark.parametrize('width', [1280, 390])
def test_local_route_chart_read_measure_and_edit(site, width):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_route(page, site)
        chart = page.locator('#route_map')
        assert chart.locator('.local-chart image').count() == 1
        assert chart.locator('.route-scale').count() == 1
        labels = chart.text_content() + page.locator('.route-key').text_content()
        assert 'Home · Kutaisi' in labels and 'Recover · Kobuleti' in labels
        assert page.locator('.route-row small').all_text_contents() == [
            "Elapsed from WP1 · 00:00:00",
            "090° · 10.0 NM · +00:03:05",
            "000° · 10.0 NM · +00:04:38",
        ]
        assert '20.0 NM' in page.locator('.route-details').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        original = page.evaluate('recipe().waypoints')
        original_home = page.locator('#home').input_value()
        page.locator('#route_search').select_option('Batumi')
        assert 'centered on Batumi' in page.locator('#route_status').inner_text()
        assert page.locator('#home').input_value() == original_home
        assert page.locator('#route_recovery').input_value() == 'Kobuleti'
        page.locator('#route_search').select_option('')
        water = page.locator("#route_map .local-chart rect").get_attribute("fill")
        page.evaluate("document.body.dataset.mode=document.body.dataset.mode==='night'?'paper':'night'")
        page.wait_for_function("color => document.querySelector('#route_map .local-chart rect').getAttribute('fill') !== color", arg=water)
        chart.press('ArrowDown')
        page.locator('#route_fit').click()
        chart.click(position={"x": 70, "y": 85})
        box = chart.bounding_box()
        page.mouse.move(box["x"] + 70, box["y"] + 85)
        page.mouse.down()
        page.mouse.move(box["x"] + 105, box["y"] + 110)
        page.mouse.up()
        page.locator('#route_in').click()
        page.locator('#route_out').click()
        page.locator('#route_measure').click()
        chart.click(position={"x": 70, "y": 120})
        chart.click(position={"x": 155, "y": 120})
        assert chart.locator('line.route-ruler').count() == 1
        assert '090°' in page.locator('#route_status').inner_text()
        assert page.evaluate('recipe().waypoints') == original
        assert page.locator('#route_undo').is_disabled()
        page.locator('#route_move').click()
        chart.click(position={"x": 112, "y": 185})
        page.wait_for_function("document.querySelector('#route_map').dataset.tool === 'pan'")
        moved = page.evaluate('recipe().waypoints')
        assert moved[0]['position'] != original[0]['position']
        assert moved[1:] == original[1:]
        page.locator('#route_undo').click()
        assert page.evaluate('recipe().waypoints') == original
        page.locator('#route_redo').click()
        assert page.evaluate('recipe().waypoints') == moved
        page.locator('#route_undo').click()
        page.locator('#route_down').click()
        assert page.locator('#route_redo').is_disabled()
        assert not errors
        browser.close()


def test_no_backdrop_preserves_the_editable_schematic(site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route('**/assets/charts/*.json', lambda r: r.abort())
        open_route(page, site)
        assert 'Schematic only' in page.locator('.route-workspace').inner_text()
        assert page.locator('#route_map .route-airfield').count() > 0
        assert page.locator('#route_map .local-chart').count() == 0
        page.locator('#route_move').click()
        page.keyboard.press('Escape')
        assert page.locator('#route_move').get_attribute('aria-pressed') == 'false'
        page.locator('#route_delete').click()
        page.locator('#route_undo').click()
        assert page.evaluate('recipe().waypoints') == route()['waypoints']
        page.unroute('**/assets/charts/*.json')
        page.locator('#route_retry').click()
        page.wait_for_selector('#route_map .local-chart')
        assert page.evaluate('recipe().waypoints') == route()['waypoints']
        browser.close()
