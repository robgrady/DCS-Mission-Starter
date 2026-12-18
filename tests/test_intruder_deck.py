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
