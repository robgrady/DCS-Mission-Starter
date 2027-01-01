"""Round-trip only aircraft kneeboard pages. Nothing else can enter the source mission."""
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from server.app import app
from server.dks_review import review
from test_dks_review import _flight, _mission, _zip


FOLDER = 'KNEEBOARD/F-4E-45MC/IMAGES/'


def _png(width=300):
    out = BytesIO()
    Image.new('RGB', (width, 96), 'white').save(out, 'PNG')
    return out.getvalue()


def _add(raw, files):
    out = BytesIO(raw)
    with ZipFile(out, 'a') as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


def test_only_new_pages_preserve_every_original_file_over_http():
    f = _flight()
    old = _add(_zip(_mission(f)), {FOLDER + 'keep.png': _png(220)})
    f['frequency'] = 251.0
    f['route']['points'][2].update(ETA=0, x=8000.035)
    back = _add(_zip(_mission(f)), {
        FOLDER + '01_New-page.png': _png(), FOLDER + 'Keep.png': _png(),
        FOLDER + 'code.lua': b'junk', FOLDER + 'Extra.lua.png': _png(),
        'KNEEBOARD/F-14BU/IMAGES/other.png': _png(),
        'KNEEBOARD/IMAGES/shared.png': _png(),
        'l10n/DEFAULT/other.ogg': b'junk'})
    with TestClient(app) as c:
        body = {'mission': ('original.miz', old), 'comparison': ('dks.miz', back)}
        report = c.post('/api/dks-review', files=body).json()
        assert report['page_count'] == 1 and report['comparison']['needs_review']
        reply = c.post('/api/dks-pages', files=body)
        assert reply.status_code == 200
        assert reply.headers['cache-control'] == 'no-store'
        assert reply.headers['x-dks-pages'] == '1'
        assert 'mission-dks-pages.miz' in reply.headers['content-disposition']
        assert c.post('/api/dks-pages', files={'mission': body['mission']}).status_code == 400
        body['comparison'] = body['mission']
        assert c.post('/api/dks-pages', files=body).status_code == 422
    with ZipFile(BytesIO(old)) as source, ZipFile(BytesIO(reply.content)) as out:
        assert out.testzip() is None
        assert out.namelist() == source.namelist() + [FOLDER + '01_New-page.png']
        assert all(out.read(k) == source.read(k) for k in source.namelist())
        assert out.read(FOLDER + '01_New-page.png') == _png()
    assert review(reply.content, back)['page_count'] == 0


@pytest.mark.parametrize('change', ['terrain', 'start', 'flight', 'crew', 'route', 'location', 'slot'])
def test_require_same_mission_and_roster(change):
    f = _flight()
    m = _mission(f)
    old = _zip(m)
    if change == 'terrain':
        m['theatre'] = 'Caucasus'
    elif change == 'start':
        m['start_time'] += 12
    elif change == 'flight':
        f['name'] = 'Ford 1'
    elif change == 'crew':
        f['units'][2] = f['units'][1]
    elif change == 'route':
        f['route']['points'][2]['x'] += 30
    elif change == 'location':
        del f['route']['points'][2]['y']
    else:
        f['units'][1]['skill'] = 'Player'
    assert review(old, _add(_zip(m), {FOLDER + 'new.png': _png()}))['page_count'] == 0


@pytest.mark.parametrize('payload', [b'not a PNG', _png() + b'unexpected', _png(4097), _png()[:-12]])
def test_ineligible_images_are_rejected(payload):
    old = _zip(_mission(_flight()))
    assert review(old, _add(old, {FOLDER + 'fake.png': payload}))['page_count'] == 0


def test_page_count_and_size_are_bounded():
    old = _zip(_mission(_flight()))
    payload = _png()
    assert review(old, _add(old, {FOLDER + f'{i}.png': payload for i in range(49)}))['page_count'] == 0
    assert review(old, _add(old, {FOLDER + 'huge.png': b'0' * (4*1024*1024+1)}))['page_count'] == 0
