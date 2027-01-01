"""Add checked aircraft-specific DKS kneeboard images to a copy of the source archive."""
from io import BytesIO
import re
from zipfile import ZipFile, ZipInfo

from PIL import Image

from missiongen.miz_edit import archive, InvalidMission, LIMIT, MIB
from .dks_review import _changed_start, _different, _moved

_PAGE = re.compile(r'KNEEBOARD/([A-Za-z0-9_()+-]{1,64})/IMAGES/([A-Za-z0-9_][A-Za-z0-9_ -]{0,119})\.png')
_DEVICE = re.compile(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])', re.I)


def _matching(before, after):
    """A returned file is only an image source. Never merge its timings, radios or Lua."""
    source, a, old = before
    result, b, new = after
    if (not source['flights'] or source['start'] is None or source['start'] != result['start']
            or source['theatre'] != result['theatre'] or old['Mission date'] != new['Mission date']
            or a.keys() != b.keys()):
        return False
    for report in (source, result):
        if len(report['flights']) + len(report['support']) != len(a):
            return False  # Duplicate flight names cannot be matched safely.
    for category in ('flights', 'support'):
        returned = {(f['side'], f['name']): f for f in result[category]}
        for f in source[category]:
            key = f['side'], f['name']
            g = returned.get(key)
            if (g is None or f['start'] is None or f['start'] != g['start']
                    or f['base'] != g['base'] or a[key]['slots'] != b[key]['slots']
                    or a[key]['callsigns'] != b[key]['callsigns']
                    or _changed_start(a[key]['start position or heading'], b[key]['start position or heading'])
                    or len(f['points']) < 2 or len(f['points']) != len(g['points'])):
                return False
            for p, q in zip(f['points'], g['points']):
                if (p['x'] is None or p['y'] is None or p['name'] != q['name'] or p['type'] != q['type']
                        or _moved(p, q) or _different(p['alt'], q['alt'], 1)):
                    return False
    return True


def _pixels(data):
    # DKS raster pages have no active content. Reject animation, free-form
    # metadata, unknown chunks and anything after IEND before decoding.
    pos = 8
    for _ in range(4096):
        tag = data[pos+4:pos+8]
        pos += 12 + int.from_bytes(data[pos:pos+4], 'big')
        if tag == b'IEND' and pos == len(data) and data[-12:] == b'\x00\x00\x00\x00IEND\xaeB`\x82':
            break
        if tag not in (b'IHDR', b'PLTE', b'tRNS', b'sRGB', b'pHYs', b'gAMA', b'cHRM', b'IDAT'):
            return 0
    else:
        return 0
    try:
        with Image.open(BytesIO(data), formats=['PNG']) as image:
            pixels = image.width * image.height
            if max(image.size) > 4096 or pixels > 8_000_000:
                return 0
            image.verify()
        with Image.open(BytesIO(data), formats=['PNG']) as image:
            image.load()
        return pixels
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return 0


def eligible(original, comparison, before, after):
    if not _matching(before, after):
        return []
    aircraft = {u[1] for f in before[0]['flights'] for u in before[1][f['side'], f['name']]['slots']
                if u[0] in ('Player', 'Client')}
    with archive(original) as source, archive(comparison) as returned:
        existing = {n.replace('\\', '/').casefold() for n in source.namelist()}
        pages = []
        total = pixels = 0
        for entry in returned.infolist():
            name = entry.filename
            match = _PAGE.fullmatch(name)
            if not match or match[1] not in aircraft or name.casefold() in existing:
                continue
            if _DEVICE.fullmatch(match[2].rstrip()) or match[2].endswith(' '):
                continue
            total += entry.file_size
            if len(pages) >= 48 or entry.file_size > 4*MIB or total > 24*MIB:
                return []
            size = _pixels(returned.read(entry))
            pixels += size
            if not size or pixels > 64_000_000:
                return []
            pages.append(name)
        # Reserve room for central directory and file headers. Keep the copy
        # within the same limits so it can be checked again after download.
        if (len(existing) + len(pages) > 2048 or len(original) + total + 1024*len(pages) > LIMIT
                or sum(f.file_size for f in source.infolist()) + total > 96*MIB):
            return []
        return sorted(pages)


def append_pages(original, comparison, pages):
    if not pages:
        raise InvalidMission('No eligible new DKS pages. Check the original and returned missions match.')
    output = BytesIO(original)
    with ZipFile(output, 'a') as dest, archive(comparison) as returned:
        for name in pages:
            # A new entry retains none of the source export's ZIP attributes.
            dest.writestr(ZipInfo(name), returned.read(name))
    return output.getvalue()
