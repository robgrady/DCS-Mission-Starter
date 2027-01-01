"""Bounded, stateless comparison of an original .miz and optional DKS export."""
import asyncio
import subprocess

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.formparsers import MultiPartException, MultiPartParser

from missiongen.miz_edit import LIMIT
from .layer_routes import run_worker, upload_capacity

router = APIRouter()


class _Files(MultiPartParser):
    """Starlette's max_part_size applies only to text fields, not uploaded files."""
    complete = False
    header_bytes = 0

    def on_part_begin(self):
        self.file_bytes = 0
        super().on_part_begin()

    def on_part_data(self, data, start, end):
        self.file_bytes += end - start
        if self.file_bytes > LIMIT:
            raise HTTPException(413, 'Choose .miz files up to 32 MiB each.')
        super().on_part_data(data, start, end)

    def _header(self, size):
        self.header_bytes += size
        if self.header_bytes > 16384:
            raise MultiPartException('Upload headers too large.')

    def on_header_field(self, data, start, end):
        self._header(end-start)
        super().on_header_field(data, start, end)

    def on_header_value(self, data, start, end):
        self._header(end-start)
        super().on_header_value(data, start, end)

    def on_end(self):
        self.complete = True


async def _parts(request):
    # Bound even chunked uploads before the multipart spool can grow.
    remaining = 2 * LIMIT + 65536
    async for chunk in request.stream():
        remaining -= len(chunk)
        if remaining < 0:
            raise HTTPException(413, 'Choose up to two .miz files of 32 MiB each.')
        yield chunk


async def _read(request):
    parser = _Files(request.headers, _parts(request), max_files=2, max_fields=0)
    form = await parser.parse()
    try:
        keys = [key for key, _ in form.multi_items()]
        if not parser.complete or sorted(keys) not in (['mission'], ['comparison', 'mission']):
            raise HTTPException(400, 'Choose one original mission and optionally one DKS export.')
        raw = bytearray()
        for field in ('mission', 'comparison'):
            if field not in form:
                continue
            part = form[field]
            if await part.read(4) != b'PK\x03\x04':
                raise HTTPException(400, 'Choose a DCS .miz archive.')
            raw.extend(b'PK\x03\x04')
            while chunk := await part.read(256 * 1024):
                raw.extend(chunk)
        return raw, str(form['mission'].size)
    finally:
        await form.close()


@router.post('/api/dks-review')
async def dks_review(request: Request):
    return await _process(request, 'dks')


@router.post('/api/dks-pages')
async def dks_pages(request: Request):
    return await _process(request, 'dks-pages')


async def _process(request, operation):
    if request.headers.get('content-type', '').partition(';')[0].strip().lower() != 'multipart/form-data':
        raise HTTPException(415, 'Send the .miz files as multipart form data.')
    if not upload_capacity.acquire(blocking=False):
        raise HTTPException(429, 'Another mission is processing. Try again shortly.')
    handed_off = False
    try:
        async with asyncio.timeout(60):
            raw, split = await _read(request)
        if operation == 'dks-pages' and len(raw) == int(split):
            raise HTTPException(400, 'Choose a returned DKS .miz as well as the original.')
        task = asyncio.get_running_loop().run_in_executor(None, run_worker, raw, split, operation)
        handed_off = True
        info, payload = await asyncio.shield(task)
    except TimeoutError:
        raise HTTPException(408, 'Upload timed out. Try again.')
    except MultiPartException:
        raise HTTPException(400, 'Choose only the original .miz and an optional DKS .miz.')
    except (subprocess.SubprocessError, ValueError):
        raise HTTPException(422, 'Could not review this mission within the upload limits.')
    finally:
        if not handed_off:
            upload_capacity.release()
    if 'error' in info:
        raise HTTPException(422, info['error'])
    headers = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}
    if operation == 'dks-pages':
        headers['Content-Disposition'] = 'attachment; filename="mission-dks-pages.miz"'
        headers['X-DKS-Pages'] = str(info['page_count'])
        return Response(payload, media_type='application/octet-stream', headers=headers)
    return JSONResponse(info, headers=headers)
