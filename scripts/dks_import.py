"""Create one new, private DKS mission from an operator-selected .miz.

Run locally with python -m scripts.dks_import sortie.miz --name 'SimTeam QA 01'.
Without --apply the preflight is entirely offline. There is no update or sharing
mode. The live path never prints a storage URL, upload ticket or raw MCP result.
"""
import argparse
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

from server import ROOT
from missiongen.miz_edit import LIMIT
from scripts.dks_bridge import DKSError, connect

_HOST = '7004d499239e5ed79df050d1cdb7a9fe.r2.cloudflarestorage.com'
_PREFIX = '/dks-uploads/'
_HEADERS = {'content-type', 'cache-control', 'content-disposition'}
_UPLOAD = 'request_mission_miz_upload'
_IMPORT = 'import_mission_miz'


class ImportFailure(DKSError):
    """An operator-facing message containing no raw MCP or storage output."""


def _preflight(path, name):
    if not re.fullmatch(r'[\w][\w .()+-]{0,119}', name) or name.strip() != name:
        raise ImportFailure('Choose a unique mission name of 1–120 letters, digits, spaces or ._()+- characters.')
    path = Path(path)
    if path.suffix.casefold() != '.miz' or not path.is_file():
        raise ImportFailure('Choose a local .miz file.')
    with path.open('rb') as src:
        raw = src.read(LIMIT + 1)
    if len(raw) > LIMIT or not raw.startswith(b'PK\x03\x04'):
        raise ImportFailure('Choose a native .miz archive up to 32 MiB.')

    # Inspect the exact bytes we will send using the app's constrained worker.
    # The worker validates each ZIP member and reads only literal mission data.
    result = subprocess.run(
        [sys.executable, '-m', 'server.layer_worker', str(len(raw)), 'dks'],
        cwd=ROOT, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=25, check=True, env={k: os.environ[k] for k in ('PATH', 'SYSTEMROOT') if k in os.environ})
    summary = json.loads(result.stdout)
    digest = sha256(raw).hexdigest()
    if summary.get('sha256') != digest:
        raise ImportFailure('Mission preflight failed. Check the archive in Mission Inspector.')
    return raw, dict(name=name, sizeBytes=len(raw), sha256=digest, theatre=summary['theatre'],
                     date=summary['inspector']['date'], private=True, needsReview=summary['inspector']['needs_review'])


def _put(ticket, raw):
    """PUT directly to the known DKS storage host. Never follow redirects."""
    url = ticket['uploadUrl']
    if (ticket['method'] != 'PUT' or len(url) > 8192 or not url.isascii()
            or not url.isprintable() or ' ' in url or '\\' in url):
        raise ValueError()
    dest = urlsplit(url)
    if (dest.scheme != 'https' or dest.netloc != _HOST or not dest.path.startswith(_PREFIX)
            or not dest.query or dest.fragment or '..' in dest.path
            or not re.fullmatch(r'/[a-zA-Z0-9_./-]+', dest.path)):
        raise ValueError()
    headers = ticket['headers']
    if set(headers) != _HEADERS or headers['content-type'] != 'application/zip' or any(
            not isinstance(v, str) or len(v) > 1024 or not v.isascii() or not v.isprintable()
            for v in headers.values()):
        raise ValueError()
    connection = HTTPSConnection(_HOST, timeout=45)
    try:
        connection.request('PUT', dest.path + '?' + dest.query, body=raw, headers=headers)
        if connection.getresponse().status not in (200, 201, 204):
            raise ValueError()
    finally:
        connection.close()


def _matches(conn, name):
    matches = conn.read('list_missions', query=name)
    if (not isinstance(matches.get('missions'), list) or matches.get('nextCursor')
            or matches.get('truncated') or matches.get('hasMore')):
        raise ImportFailure('Incomplete name search. Use a more specific mission name.')
    return [row for row in matches['missions'] if row['name'].strip().casefold() == name.casefold()]


def _private_import(conn, raw, plan):
    name = plan['name']
    if not {_UPLOAD, _IMPORT, 'get_mission', 'list_missions'}.issubset(conn.tools):
        raise ImportFailure('Connect DKS with mission read and write access before applying.')
    if _matches(conn, name):
        raise ImportFailure('This name is already in DKS. Check the existing mission or choose a unique name.')
    try:
        ticket = conn._invoke(_UPLOAD, {'fileName': plan['sha256'][:16] + '.miz', 'sizeBytes': len(raw)})
        upload_id = ticket['uploadId']
        if not isinstance(upload_id, str) or not 1 <= len(upload_id) <= 200:
            raise ValueError()
        _put(ticket, raw)
    except Exception:
        raise ImportFailure('Private upload failed. No import requested. Check the connection and DKS storage policy.') from None

    try:
        # DKS makes the new mission private when shareWith is absent.
        created = conn._invoke(_IMPORT, dict(uploadId=upload_id, name=name,
                                            reason='Private SimTeam review of ' + plan['sha256']))
        row, = _matches(conn, name)
        key = row['id']
        if (row.get('mine') is not True or row.get('sharedWith', 'missing') not in (None, [])
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', key)
                or created.get('missionId', created.get('id', key)) != key):
            raise ValueError()
        overview = conn.read('get_mission', missionId=key)
        revision = overview['revision']
        if (overview['id'] != key or overview['name'] != name or overview['theatre'] != plan['theatre']
                or type(revision) is not int or revision != row['revision']
                or plan['date'] and overview.get('date') != plan['date']):
            raise ValueError()
    except Exception:
        # Do not repeat a potentially completed non-idempotent operation.
        raise ImportFailure('Import may have completed. Verify the new mission and its privacy in DKS before retrying.') from None
    return dict(plan, applied=True, missionId=key, revision=revision,
                url='https://www.digitalkneeboardsimulator.com/missions/' + key)


def run(path, name, *, apply=False):
    raw, plan = _preflight(path, name)
    if not apply:
        return dict(plan, applied=False)
    try:
        with connect() as conn:
            return _private_import(conn, raw, plan)
    except ImportFailure:
        raise
    except Exception:
        raise ImportFailure('Could not verify the DKS connection. Check DKS before retrying.') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('mission', type=Path)
    parser.add_argument('--name', required=True, help='Unique name for the new private mission')
    parser.add_argument('--apply', action='store_true', help='Upload the file and create one private mission')
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(args.mission, args.name, apply=args.apply), indent=2))
    except ImportFailure as exc:
        parser.error(str(exc))
    except Exception:
        parser.error('Could not validate the local file or verify DKS. Check DKS before retrying.')


if __name__ == '__main__':
    main()
