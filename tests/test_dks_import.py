"""Operator-only import with a fake MCP server and fake HTTPS transport."""
from contextlib import nullcontext
from hashlib import sha256
import json
from types import SimpleNamespace

import pytest

from scripts import dks_import as importer
from test_dks_review import _flight, _mission, _zip


class FakeDKS:
    def __init__(self):
        self.tools = dict.fromkeys(('list_missions', 'get_mission', 'request_mission_miz_upload',
                                   'import_mission_miz'))
        self.calls, self.sent, self.matches = [], [], []
        self.status = 200
        self.ticket = dict(uploadId='private-ticket', method='PUT',
                           uploadUrl=f'https://{importer._HOST}/dks-uploads/tmp/abcd.miz?sig=secret',
                           headers={'content-type': 'application/zip', 'cache-control': 'private',
                                    'content-disposition': 'attachment'})
        self.row = dict(id='verified', revision=0, name='QA 01', mine=True, sharedWith=None)
        self.overview = dict(id='verified', revision=0, name='QA 01', theatre='SinaiMap', date='1980-06-02')

    def read(self, tool, **args):
        if tool == 'list_missions':
            assert args == {'query': 'QA 01'}
            return {'missions': self.matches}
        assert tool == 'get_mission' and args == {'missionId': 'verified'}
        return self.overview

    def _invoke(self, tool, args):
        self.calls.append((tool, args))
        if tool == 'request_mission_miz_upload':
            return self.ticket
        assert tool == 'import_mission_miz'
        self.matches = [self.row]
        return {'id': 'verified', 'description': 'secret'}

    def https(self, host, timeout):
        assert host == importer._HOST and 0 < timeout <= 60

        def request(method, target, body, headers):
            self.sent.append((method, target, body, headers))
        return SimpleNamespace(request=request, getresponse=lambda: SimpleNamespace(status=self.status),
                               close=lambda: None)


@pytest.fixture
def case(tmp_path, monkeypatch):
    src = tmp_path / 'original.miz'
    mission = _mission(_flight())
    mission['date'] = dict(Year=1980, Month=6, Day=2)
    src.write_bytes(_zip(mission))
    fake = FakeDKS()
    monkeypatch.setattr(importer, 'connect', lambda: nullcontext(fake))
    monkeypatch.setattr(importer, 'HTTPSConnection', fake.https)
    return src, fake


def test_preview_is_offline_and_apply_requires_the_exact_flag(case, monkeypatch, capsys):
    src, _ = case
    monkeypatch.setattr(importer, 'connect', lambda: pytest.fail('unexpected connection'))
    importer.main([str(src), '--name', 'QA 01'])
    plan = json.loads(capsys.readouterr().out)
    assert not plan['applied'] and plan['sha256'] == sha256(src.read_bytes()).hexdigest()
    assert plan['date'] == '1980-06-02' and plan['private']
    for args in (['--app'], ['--shareWith', 'wing']):
        with pytest.raises(SystemExit):
            importer.main([str(src), '--name', 'QA 01', *args])
    with pytest.raises(importer.ImportFailure):
        importer.run(src, '  ', apply=True)
    src.write_bytes(_zip('mission = {} return 1'))
    with pytest.raises(importer.ImportFailure):
        importer.run(src, 'QA 01', apply=True)
    monkeypatch.setattr(importer, 'LIMIT', 10)
    with pytest.raises(importer.ImportFailure):
        importer.run(src, 'QA 01', apply=True)


def test_exact_archive_and_private_creation_with_identity_readback(case, capsys):
    src, fake = case
    raw = src.read_bytes()
    importer.main([str(src), '--name', 'QA 01', '--apply'])
    output = capsys.readouterr()
    assert all(secret not in output.out + output.err for secret in ('private-ticket', 'secret', 'uploadUrl'))
    result = json.loads(output.out)
    assert result['missionId'] == 'verified' and result['revision'] == 0 and result['applied']
    (_, upload), (_, create) = fake.calls
    assert upload == {'sizeBytes': len(raw), 'fileName': sha256(raw).hexdigest()[:16] + '.miz'}
    assert set(create) == {'name', 'reason', 'uploadId'} and create['uploadId'] == 'private-ticket'
    assert fake.sent == [('PUT', '/dks-uploads/tmp/abcd.miz?sig=secret', raw, fake.ticket['headers'])]
    assert src.read_bytes() == raw


@pytest.mark.parametrize('entry', [
    'http://{host}/dks-uploads/test?sig=secret', 'https://{host}.example/dks-uploads/test?sig=secret',
    'https://{host}@localhost/dks-uploads/test?sig=secret', 'https://{host}/other/test?sig=secret',
    'https://{host}/dks-uploads/../test?sig=secret', 'https://{host}/dks-uploads/test',
    'https://{host}/dks-uploads/%2e%2e/test?sig=secret', 'https://{host}/dks-uploads/test?sig=secret\r\n',
])
def test_rejects_other_destinations_before_connection(case, monkeypatch, entry):
    _, fake = case
    fake.ticket['uploadUrl'] = entry.format(host=importer._HOST)
    monkeypatch.setattr(importer, 'HTTPSConnection', lambda *a, **kw: pytest.fail('unexpected destination'))
    with pytest.raises(ValueError):
        importer._put(fake.ticket, b'local')


def test_no_write_on_collision_or_missing_permission(case):
    _, fake = case
    plan = dict(name='QA 01')
    fake.matches = [dict(name='qa 01')]
    with pytest.raises(importer.ImportFailure, match='already'):
        importer._private_import(fake, b'local', plan)
    del fake.tools['import_mission_miz']
    with pytest.raises(importer.ImportFailure, match='access'):
        importer._private_import(fake, b'local', plan)
    assert not fake.calls and not fake.sent


@pytest.mark.parametrize('failure', ['redirect', 'headers', 'shared', 'revision', 'date', 'missing', 'raw error'])
def test_untrusted_response_cannot_redirect_leak_or_be_retried(case, failure, capsys):
    src, fake = case
    if failure == 'redirect':
        fake.status = 307
    elif failure == 'headers':
        fake.ticket['headers']['host'] = 'localhost'
    elif failure == 'shared':
        fake.row['sharedWith'] = ['wing']
    elif failure == 'missing':
        del fake.row['sharedWith']
    elif failure == 'raw error':
        def fail(*args):
            raise importer.DKSError('secret ' + fake.ticket['uploadUrl'])
        fake._invoke = fail
    else:
        fake.overview[failure] = 2
    with pytest.raises(SystemExit):
        importer.main([str(src), '--name', 'QA 01', '--apply'])
    output = capsys.readouterr()
    assert not output.out and 'secret' not in output.err
    assert len(fake.sent) <= 1
    assert len(fake.calls) <= (1 if failure in ('redirect', 'headers') else 2)
