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
upload_capacity = BoundedSemaphore(1)


def run_worker(raw, options, operation="layers"):
    # Prevent a cancelled request from releasing the worker slot too early.
    try:
        with capacity.slot():
            result = subprocess.run(
                [sys.executable, '-m', 'server.layer_worker', options, operation],
                cwd=ROOT, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=25, check=True,
                env={k: os.environ[k] for k in ('PATH', 'SYSTEMROOT', 'SORTIE_TERRAIN_DIR',
                     'SORTIE_HOSTED_TEMPLATES', 'FLY_APP_NAME') if k in os.environ})
        line, _, data = result.stdout.partition(b'\n')
        return json.loads(line), data
    finally:
        upload_capacity.release()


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
    # Large visual plans travel in the request body, never in a URL or log.
    length = request.headers.get('x-plan-bytes', '0')
    if not length.isdecimal() or len(length) > 5 or int(length) > 24000:
        raise HTTPException(400, 'Invalid plan length.')
    size = int(length)
    if not upload_capacity.acquire(blocking=False):
        raise HTTPException(429, 'Another mission is processing. Try again shortly.')
    handed_off = False
    try:
        raw = bytearray()
        async with asyncio.timeout(60):
            async for part in request.stream():
                if len(raw) + len(part) > LIMIT + size:
                    raise HTTPException(413, 'Choose a mission up to 32 MiB.')
                raw.extend(part)
        if size:
            try:
                plan = json.loads(raw[:size])
                if not isinstance(plan, dict):
                    raise ValueError
                options = json.dumps(plan, ensure_ascii=True)
                if len(options) > 30000:
                    raise ValueError
                del raw[:size]
            except (ValueError, RecursionError):
                raise HTTPException(400, 'Invalid mission plan.')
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
            upload_capacity.release()
    if 'error' in info:
        raise HTTPException(422, info['error'])
    headers = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}
    if not data:
        return JSONResponse(info, headers=headers)
    headers.update({'Content-Disposition': 'attachment; filename="mission-enhanced.miz"',
                    'X-Mission-Report': json.dumps(info)})
    return Response(data, media_type='application/octet-stream', headers=headers)


@router.post('/api/visual-airfield')
def builder_airfield(recipe: dict):
    """Preview the actual flight and AI claims without recording a download."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from missiongen.recipe import Recipe
    from missiongen.miz_edit import Document, InvalidMission, archive
    from missiongen.mission_layers import Layers
    from missiongen.visual_airfields import inventory
    from missiongen.artifacts import save_before_airfield
    from .artifact_service import USER_ERRORS, generation_capacity

    try:
        r = Recipe.from_dict(recipe)
        if not r.home_airbase or r.home_airbase == 'CARRIER':
            raise InvalidMission('Choose a land airfield in Flight.')
        r.dress_overrides = {**r.dress_overrides, r.home_airbase: 0}
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'preview.miz'
            with generation_capacity.slot():
                save_before_airfield(r, str(path))
            with archive(path.read_bytes()) as z:
                world = Layers(Document(z.read('mission').decode()))
        airport = next((a for a in world.fields.values() if a.name == r.home_airbase), None)
        if not airport:
            raise InvalidMission('No fixed-wing stands at the selected airfield.')
        country = world.info['country']
        if not country or not country.startswith(r.coalition+'-'):
            country = next((key for key in world.countries if key.startswith(r.coalition+'-')), None)
        return inventory(world, dict(field=airport.id, country=country, era=r.era))
    except (*USER_ERRORS, InvalidMission) as exc:
        raise HTTPException(400, str(exc)) from exc
