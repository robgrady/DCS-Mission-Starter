"""Verify the parking selection in the actual serialized DCS mission."""
import zipfile

import pytest
from dcs import lua
from missiongen import Recipe, generate
from missiongen.deck import _is_large, _sep_ok, hulls_for_options
from missiongen.resolver import load_json, resolve

SHIPS = ('forrestal', 'stennis', 'cvn_71', 'cvn_72', 'cvn_73', 'cvn_75')


def test_intruder_is_a_large_jet_only_on_us_catapult_decks():
    assert _is_large('A6E')
    assert {k for k, h in hulls_for_options().items()
            if 'planes.A6E' in h.get('deck_aircraft', [])} == set(SHIPS)


@pytest.mark.parametrize('hull', SHIPS)
@pytest.mark.parametrize('layout', ['underway', 'launch', 'recovery', 'packed'])
def test_mixed_deck_spots_intruders_on_selected_ship(hull, layout, tmp_path):
    options = hulls_for_options()[hull]
    selected = [ref.split('.')[-1] for ref in options['deck_aircraft']]
    path = tmp_path / 'deck.miz'
    generate(Recipe.from_dict(dict(
        map='syria', era='coldwar', aircraft='F_14A_135_GR', seed=68,
        bb_carrier=True, carrier_hull=hull, carrier_layout=layout,
        carrier_deck_aircraft=selected, bb_dressing=False, bb_ambient=False,
        bb_kneeboard=False, bb_sams=False)), str(path))
    with zipfile.ZipFile(path) as archive:
        m = lua.loads(archive.read('mission').decode())['mission']
    countries = m['coalition']['blue']['country'].values()
    def groups(kind):
        for country in countries:
            yield from country.get(kind, {}).get('group', {}).values()
    ship_type = resolve(load_json('carrier_decks')['hulls'][hull]['ship']).id
    ship = next(u for g in groups('ship') for u in g['units'].values()
                if u['type'] == ship_type)
    parked = []
    for g in groups('static'):
        if not g['name'].startswith('DECK '):
            continue
        unit = g['units'][1]
        if unit['type'] == 'A6E':
            assert unit['linkUnit'] == g['route']['points'][1]['linkUnit'] == ship['unitId']
            assert unit['category'] == 'Planes'
        offset = unit['offsets']
        if hull != 'forrestal':
            assert _sep_ok(parked, offset['x'], offset['y'], unit['type'])
        parked.append((offset['x'], offset['y'], unit['type']))
    assert any(t == 'A6E' for _, _, t in parked)


def test_wing_presets_match_ship_and_keep_explicit_edits():
    from missiongen.recipe import RecipeError
    wings = load_json('carrier_wings')
    assert set(wings) == set(hulls_for_options()) - {'_layouts'}
    for hull, presets in wings.items():
        available = {r.split('.')[-1] for r in hulls_for_options()[hull]['deck_aircraft']}
        assert presets
        for key, row in presets.items():
            assert row['source'].startswith('https://') and row['units']
            assert row['aircraft'] and set(row['aircraft']) <= available
            cfg = dict(carrier_hull=hull, carrier_air_wing=key)
            assert Recipe.from_dict(cfg).carrier_deck_aircraft == row['aircraft']
            assert Recipe.from_dict(dict(cfg, carrier_deck_aircraft=[])).carrier_deck_aircraft == []
    with pytest.raises(RecipeError, match='carrier_air_wing'):
        Recipe.from_dict(dict(carrier_hull='essex', carrier_air_wing='forrestal-1986-cvw-6'))


def test_preview_matches_downloaded_wing_and_equipment(tmp_path):
    from fastapi.testclient import TestClient
    from server.app import app
    import math
    wing = 'cvn_75-2003-cvw-3'
    recipe = Recipe.from_dict(dict(map='syria', era='modern', bb_carrier=True,
        carrier_hull='cvn_75', carrier_layout='packed', carrier_air_wing=wing))
    request = dict(hull='cvn_75', layout='packed', aircraft=recipe.carrier_deck_aircraft, wing=wing)
    with TestClient(app) as client:
        spots = client.post('/api/deck-preview', json=request).json()['spots']
        for change in [dict(hull='_layouts'), dict(aircraft=['bogus']), dict(layout='bogus'),
                       dict(wing='bogus'), dict(hull='essex')]:
            assert client.post('/api/deck-preview', json={**request, **change}).status_code == 422
    path = tmp_path / 'wing.miz'
    generate(recipe, str(path))
    with zipfile.ZipFile(path) as archive:
        mission = lua.loads(archive.read('mission').decode())['mission']
    statics = [g['units'][1] for country in mission['coalition']['blue']['country'].values()
               for g in country.get('static', {}).get('group', {}).values()
               if g['name'].startswith(('DECK ', 'DECKEQ '))]
    assert any(s['livery'] == 'VFA-37' for s in spots)
    assert any(s['key'] is None for s in spots)
    assert sorted((s['type'], s['x'], s['y'], round(s['heading'], 4), s['livery'] or '')
                  for s in spots) == sorted(
        (u['type'], u['offsets']['x'], u['offsets']['y'],
         round(math.degrees(u['offsets']['angle']), 4), u.get('livery_id') or '') for u in statics)
