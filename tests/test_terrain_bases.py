"""Native readback for private bases. No author's data is shipped here."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from zipfile import ZipFile

from dcs import lua
from fastapi.testclient import TestClient
import pytest

from missiongen import Recipe, generate
from missiongen.recipe import RecipeError
from missiongen.share import encode_recipe, decode_recipe
from missiongen.terrain_bases import BASES, TRAINING, catalog
from server.app import app


def read(path):
    with ZipFile(path) as z:
        assert z.testzip() is None
        return lua.loads(z.read('mission').decode())['mission']


def common(m):
    return next(l['objects'] for l in m['drawings']['layers'].values() if l['name'] == 'Common')


def references(key, **settings):
    return Recipe.from_dict(dict(map=key, era='modern', start='air', player_arm=False,
        bb_tanker=False, bb_awacs=False, bb_dressing=False, bb_sams=False,
        bb_ambient=False, bb_kneeboard=False, **settings))


@pytest.fixture
def fixture_base(tmp_path, monkeypatch):
    monkeypatch.delenv('FLY_APP_NAME', raising=False)
    monkeypatch.delenv('SORTIE_HOSTED_TEMPLATES', raising=False)
    monkeypatch.setenv('SORTIE_TERRAIN_DIR', str(tmp_path))
    base = BASES['nevada']
    path = tmp_path / base.file
    source = {'theatre': 'Nevada', 'drawings': {'layers': {4: {'name': 'Common', 'objects': {
        3: {'name': 'T-US-R-NA-R-4808N-1'}, 2: {'name': 'second'}, 1: {'name': 'first'}}}}},
        'coalition': {'blue': {'nav_points': {1: {'id': 1000, 'callsign': 7000, 'comment': 'TEST'}}}}}
    with ZipFile(path, 'w') as z:
        z.writestr('mission', lua.dumps(source, 'mission'))
        z.writestr('l10n/DEFAULT/unrelated.lua', b'ignored')
    monkeypatch.setitem(BASES, 'nevada', replace(base, digest=sha256(path.read_bytes()).hexdigest()))
    return path


@pytest.mark.parametrize('suffix', ['', '-nav', '-chart'])
def test_layer_choices_keep_the_exercise_and_ignore_extraneous_files(fixture_base, tmp_path, suffix):
    code = BASES['nevada'].key + suffix
    r = references('nevada', terrain_base=code, template='qf_bfm', bb_briefing=False)
    assert decode_recipe(encode_recipe(r)) == r
    path = tmp_path / 'result.miz'
    generate(r, str(path))
    first = path.read_bytes()
    output = read(path)
    with ZipFile(path) as z:
        assert not any(n.endswith('.lua') for n in z.namelist())
        assert b'Dark_S3ntry' in z.read('l10n/DEFAULT/dictionary')
    assert bool(output['coalition']['blue'].get('nav_points')) == (suffix != '-chart')
    assert not output['coalition']['red'].get('nav_points')
    objects = common(output)
    assert not any(o['name'] == 'T-US-R-NA-R-4808N-1' for o in objects.values())
    if suffix != '-nav':
        assert [objects[i]['name'] for i in (1, 2)] == ['first', 'second']
    else:
        assert not any(o['name'] == 'first' for o in objects.values())
    generate(replace(r, terrain_base=None), str(path))
    original = read(path)
    for side in original['coalition']:
        assert output['coalition'][side]['country'] == original['coalition'][side]['country']
    for key in ('date', 'weather', 'trigrules', 'trig', 'triggers', 'map', 'start_time'):
        assert original[key] == output[key]
    generate(r, str(path))
    assert first == path.read_bytes()


def test_catalog_and_validation_are_local_and_pinned(fixture_base, monkeypatch):
    assert list(catalog()) == ['nevada']
    key = BASES['nevada'].key
    with TestClient(app) as client:
        assert client.get('/api/options').json()['terrain_bases']['nevada']['author'] == 'Dark_S3ntry'
        for map_key, selection in [('sinai', key), ('nevada', '../test.miz'), ('nevada', key+'-training')]:
            result = client.post('/api/generate', json={'recipe': {'map': map_key, 'terrain_base': selection}})
            assert result.status_code == 400 and 'terrain_base' in result.text
        monkeypatch.setenv('FLY_APP_NAME', 'cloud')
        assert catalog() == {}
        monkeypatch.delenv('FLY_APP_NAME')
        fixture_base.write_bytes(b'changed')
        assert not catalog()
        result = client.post('/api/generate', json={'recipe': {'map':'nevada', 'terrain_base':key}})
        assert result.status_code == 400 and 'missing or changed' in result.text
    monkeypatch.delenv('SORTIE_TERRAIN_DIR')
    assert not catalog()
    assert decode_recipe(encode_recipe(references('nevada'))).terrain_base is None


def test_hosted_templates_require_opt_in_and_verify_local_bytes(fixture_base, monkeypatch):
    monkeypatch.setenv('FLY_APP_NAME', 'dcs-mission-starter')
    key = BASES['nevada'].key
    with TestClient(app) as client:
        assert client.get('/api/health').json()['terrain_bases'] == {}
        monkeypatch.setenv('SORTIE_HOSTED_TEMPLATES', '1')
        assert client.get('/api/health').json()['terrain_bases'] == {'nevada': key}
        assert client.get('/api/options').json()['terrain_bases']['nevada']['id'] == key
        payload = {'recipe': references('nevada', terrain_base=key).to_dict()}
        resp = client.post('/api/generate', json=payload)
        assert resp.status_code == 200
        with ZipFile(BytesIO(resp.content)) as z:
            assert b'Dark_S3ntry' in z.read('l10n/DEFAULT/dictionary')
        fixture_base.write_bytes(b'tampered')
        assert client.get('/api/health').json()['terrain_bases'] == {}
        assert client.post('/api/generate', json=payload).status_code == 400
        assert client.get('/' + fixture_base.name).status_code == 404


@pytest.mark.parametrize('field,value', [('start','cold'),('era','coldwar'),('bb_tanker',True),
                                         ('bb_ambient',True), ('mission_date','1982-05-21')])
def test_training_prevents_incompatible_overrides(field, value):
    with pytest.raises(RecipeError, match=field):
        Recipe.from_dict({'terrain_base':TRAINING, field:value})


@pytest.fixture
def installed(monkeypatch):
    path = os.getenv('SORTIE_TEST_TERRAIN_DIR')
    if not path:
        pytest.skip('Local template integration checks require SORTIE_TEST_TERRAIN_DIR')
    monkeypatch.setenv('SORTIE_TERRAIN_DIR', path)
    assert set(catalog()) == set(BASES)
    return Path(path)


@pytest.mark.parametrize('key', list(BASES))
def test_installed_maps_retain_their_real_chart_and_blue_points(installed, key, tmp_path):
    base = BASES[key]
    source = read(installed / base.file)
    r = references(key, terrain_base=base.key, slots=2)
    path = tmp_path / 'mission.miz'
    generate(r, str(path))
    out = read(path)
    assert out['theatre'] == base.theatre
    assert out['coalition']['blue']['nav_points'] == source['coalition']['blue']['nav_points']
    entries = [v for _,v in sorted(common(source).items())
               if not (key == 'nevada' and '-R-4808N-' in v['name'])
               and not (key == 'falklands' and any(x in v['name'] for x in ('-AAR-','-REFUEL-','-RRH-')))]
    assert [common(out)[i] for i in range(1,len(entries)+1)] == entries
    with ZipFile(path) as z:
        assert not any(n.endswith('.lua') for n in z.namelist())
        assert b'Dark_S3ntry' in z.read('l10n/DEFAULT/dictionary')


def test_installed_falklands_world_retains_services_cues_and_assets(installed, tmp_path):
    from server.mission_kit import build_kit
    from missiongen.falklands_training import _groups
    r = Recipe.from_dict({'terrain_base': TRAINING, 'slots': 2, 'player_arm': False})
    original = installed / BASES['falklands'].file
    source = read(original)
    assert decode_recipe(encode_recipe(r)) == r
    kit = build_kit(r, tmp_path)
    assert kit['manifest']['warnings'] == []
    out = read(kit['miz'])
    for key in ('weather', 'date', 'start_time', 'trig','triggers','trigrules'):
        assert out[key] == source[key]
    assert len(out['trigrules']) == 7
    assert out['coalition']['blue']['country'][1] == source['coalition']['blue']['country'][1]
    assert out['coalition']['red'] == source['coalition']['red']
    groups = [g for _,_,_,g in _groups(out)]
    units = [u for g in groups for u in g['units'].values()]
    assert len(set(g['groupId'] for g in groups)) == len(groups)
    assert len(set(u['unitId'] for u in units)) == len(units) == 278
    assert sum(u.get('skill') == 'Client' for u in units) == 2
    with ZipFile(kit['miz']) as z, ZipFile(original) as src:
        assert all(z.read(n)==src.read(n) for n in src.namelist() if n not in ('mission','l10n/DEFAULT/dictionary'))
        desc = z.read('l10n/DEFAULT/dictionary').decode()
        assert 'not a scripted mission' not in desc and 'parked and ready' not in desc
        assert 'Dark_S3ntry' in desc and '14:50' in desc
        assert any(n.startswith('KNEEBOARD/') for n in z.namelist())
    with ZipFile(kit['bundle']) as bundle:
        assert b'Dark_S3ntry' in bundle.read('brief.md')
        assert all(f in bundle.read('comms.json') for f in (b'268.950', b'296.400', b'128.550'))
