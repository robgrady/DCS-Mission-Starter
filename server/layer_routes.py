"""Stateless .miz upload. Never extract archive members or retain a user mission."""
import asyncio
import json
import os
import subprocess
import sys
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from . import ROOT
from .generation import capacity
from missiongen.miz_edit import LIMIT

router = APIRouter()
_capacity = BoundedSemaphore(1)


def run_worker(raw, options):
    # Prevent a cancelled request from releasing the worker slot too early.
    try:
        with capacity.slot():
            result = subprocess.run(
                [sys.executable, '-m', 'server.layer_worker', options],
                cwd=ROOT, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=25, check=True,
                env={k: os.environ[k] for k in ('PATH', 'SYSTEMROOT', 'SORTIE_TERRAIN_DIR',
                     'SORTIE_HOSTED_TEMPLATES', 'FLY_APP_NAME') if k in os.environ})
        line, _, data = result.stdout.partition(b'\n')
        return json.loads(line), data
    finally:
        _capacity.release()


@router.post('/api/mission-layers')
async def mission_layers(request: Request):
    if request.headers.get('content-type') != 'application/octet-stream':
        raise HTTPException(415, 'Upload a .miz file.')
    options = request.headers.get('x-mission-layers', 'null')
    try:
        if len(options) > 512 or not isinstance(json.loads(options), (dict, type(None))):
            raise ValueError
    except (ValueError, RecursionError):
        raise HTTPException(400, 'Invalid layer settings.')
    if not _capacity.acquire(blocking=False):
        raise HTTPException(429, 'Another mission is processing. Try again shortly.')
    handed_off = False
    try:
        raw = bytearray()
        async with asyncio.timeout(60):
            async for part in request.stream():
                if len(raw) + len(part) > LIMIT:
                    raise HTTPException(413, 'Choose a mission up to 32 MiB.')
                raw.extend(part)
        if not raw.startswith(b'PK\x03\x04'):
            raise HTTPException(400, 'Choose a DCS .miz archive.')
        task = asyncio.get_running_loop().run_in_executor(None, run_worker, raw, options)
        handed_off = True
        info, data = await asyncio.shield(task)
    except TimeoutError:
        raise HTTPException(408, 'Upload timed out. Try again.')
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, 'Could not process this mission within the upload limits.')
    finally:
        if not handed_off:
            _capacity.release()
    if 'error' in info:
        raise HTTPException(422, info['error'])
    headers = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}
    if not data:
        return JSONResponse(info, headers=headers)
    headers.update({'Content-Disposition': 'attachment; filename="mission-enhanced.miz"',
                    'X-Mission-Report': json.dumps(info)})
    return Response(data, media_type='application/octet-stream', headers=headers)
