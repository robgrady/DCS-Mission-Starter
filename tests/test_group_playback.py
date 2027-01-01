"""Synchronize the Squadron Operations board and mission map without mutating the recipe."""
import pytest

from missiongen import Recipe
from test_refactor_browser import site
from test_squadron_editor import flight
from test_squadron_operations import group


@pytest.mark.parametrize('width,start,tot', [(1280,'12:00','12:30'), (320,'23:40','00:10')])
def test_group_playback(flight, width, start, tot):
    page = flight
    page.set_viewport_size(dict(width=width, height=840))
    recipe = group()
    recipe['start_time'] = start
    recipe['squadron']['tot'] = tot
    data = Recipe.from_dict(recipe).to_dict()
    page.evaluate("r=>{applyRecipe(r);showScreen('flight');sum()}", data)
    before = page.evaluate('recipe()')
    with page.expect_response('**/api/workspace-preview') as preview:
        page.click('#sq-workspace')
    plan = preview.value.json()['squadron']
    page.wait_for_selector('#ws-play')
    page.get_by_role('button', name='Fit group').click()
    assert page.input_value('#ws-clock') == tot + ':00'
    assert page.input_value('#ws-scrub') == str(plan['tot'])
    assert page.locator('#workspace').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    assert page.locator('#ws-chart .ws-positions [data-flight]').count() == 3
    lead, _, _, tanker = plan['flights']
    def move(clock):
        page.eval_on_selector('#ws-scrub', '(e,t)=>{e.value=t;e.dispatchEvent(new Event("input"))}',clock)
    marker = page.locator(f'[data-flight="{tanker["name"]}"]')
    move(tanker['on_station'])
    assert marker.count()==1
    initial = marker.get_attribute('transform')
    move(tanker['on_station'] + 5)
    assert marker.get_attribute('transform') != initial
    move(tanker['points'][-1]['clock']+1)
    assert marker.count()==0
    page.click('#ws-group')
    assert page.locator('.gt-scrubbable').count()==4
    page.fill('#ws-clock', tot + ':00')
    page.locator('#ws-clock').blur()
    assert page.input_value('#ws-scrub') == str(plan['tot'])
    assert page.locator('#ws-playback label span').is_visible() == (width==320)
    assert page.locator('#ws-plan').evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    page.locator('.gt-track').first.click(position={'x':2,'y':5})
    assert int(page.input_value('#ws-scrub')) < lead['takeoff']
    page.click('#ws-play')
    page.wait_for_function("t=>Number(document.querySelector('#ws-scrub').value)>t",arg=tanker['start']+2)
    page.click('#ws-play')
    assert page.inner_text('#ws-play')=='Play 60×'
    paused=page.input_value('#ws-scrub')
    page.click('#ws-group')
    assert page.input_value('#ws-scrub')==paused
    page.click('#ws-play')
    page.click('#ws-close')
    page.wait_for_selector('#ws-playback',state='detached')
    assert page.evaluate('recipe()') == before
