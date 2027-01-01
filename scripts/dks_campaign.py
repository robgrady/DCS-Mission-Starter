"""Audit an approved local .sspack against its authored claims, without changing it.

Use PYTHONPATH=.:vendor python -m scripts.dks_campaign path/to/pack.sspack.
Install pypdf for guide and data-card evidence. This is an offline editorial
tool for trusted packs. It never installs a pack, runs Lua or contacts DKS.
"""
import argparse
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import re
from zipfile import BadZipFile, ZipFile

from dcs.helicopters import helicopter_map
from dcs.planes import plane_map

from missiongen.acnames import display
from missiongen.miz_edit import Document, LIMIT, MIB, archive
from missiongen.packfmt import upgrade
from missiongen.workspace import _MAPS, _rows
from server.dks_review import _fields, _groups

_START = {'TakeOffParkingHot': 'HOT', 'TakeOffParking': 'COLD', 'TakeOff': 'RUNWAY',
          'TakeOffGroundHot': 'HOT', 'TakeOffGround': 'COLD', 'Turning Point': 'AIR'}


def _read(pack, name, limit):
    if pack.getinfo(name).file_size > limit:
        raise ValueError('Pack member exceeds the audit size limit.')
    return pack.read(name)


def _pages(pack, name, count):
    if not name:
        return []
    try:
        from pypdf import PdfReader
        pdf = PdfReader(BytesIO(_read(pack, name, LIMIT)))
        return [' '.join(page.extract_text().split()) for page in pdf.pages[:count]]
    except Exception:
        # Missing, image-only and unsupported PDFs cannot substantiate a claim.
        return []


def _native(raw):
    with archive(raw) as miz:
        m = Document(miz.read('mission').decode()).mission
        loading = m.get('descriptionText') or ''
        if loading.startswith('DictKey_') and 'l10n/DEFAULT/dictionary' in miz.namelist():
            try:
                text = _read(miz, 'l10n/DEFAULT/dictionary', 2 * MIB).decode('utf-8-sig')
                table = Document(re.sub(r'^\s*dictionary\s*=', 'mission=', text, count=1)).mission
                loading = table.get(loading, '')
            except ValueError:
                loading = ''
    flights = [(g, units, n) for g, _, units, n in _groups(m) if n]
    people = [u for _, units, _ in flights for u in units if u.get('skill') in ('Player', 'Client')]
    modes, fields = set(), set()
    theatre = m['theatre']
    for g, _, _ in flights:
        route = list(_rows(g.get('route', {}).get('points', {})))
        if route:
            modes.add(_START.get(route[0].get('type'), 'Unknown'))
            # At an air start only the destination is evidenced.
            field = route[-1] if route[0].get('type') == 'Turning Point' else route[0]
            if field.get('airdromeId') is not None and theatre in _MAPS:
                fields.add(_fields(theatre).get(field['airdromeId'], ''))
    dt = m['date']
    day = date(dt['Year'], dt['Month'], dt['Day'])
    days, seconds = divmod(int(m['start_time']), 86400)
    hours, rest = divmod(seconds, 3600)
    radio = people[0].get('callsign') if people else None
    return dict(date=(day + timedelta(days=days)).isoformat(), theatre=theatre,
                start_time=f'{hours:02}:{rest // 60:02}:{rest % 60:02}',
                aircraft=', '.join(sorted({u['type'] for u in people})),
                players=len(people), ai=sum(len(units) - n for _, units, n in flights),
                start=', '.join(sorted(modes)), field=', '.join(sorted(fields)),
                flight=', '.join(g.get('name', '') for g, _, _ in flights),
                lead_radio=radio.get('name', '') if isinstance(radio, dict) else '',
                loading=' '.join(loading.replace('\\\n', ' ').split()))


def _expect(row, source, observed, expected):
    if expected in (None, '', []) or observed in (None, '', 'Unknown'):
        row['unverified'].append(f'{source} lacks comparable evidence.')
    elif observed == expected:
        row['checks'].append(f'{source} matches {observed}.')
    else:
        row['findings'].append(f'{source} expects {expected}. Mission has {observed}.')


def _module_matches(airframe, modules):
    # Use the same display conventions as scripts/build_pack.py without
    # assuming similar-looking labels represent the same aircraft variant.
    cls = plane_map.get(airframe) or helicopter_map.get(airframe)
    if cls and display(cls.__name__).replace('·', '—') in modules:
        return True
    return any(m.split(' — ')[0] == airframe for m in modules)


def _manifest(row, manifest, entry):
    requires = manifest.get('requires') or {}
    library = manifest.get('library') or {}
    _expect(row, 'Manifest date', row['date'], entry.get('scenario_date'))
    if entry.get('start'):
        start = entry['start'].upper()
        _expect(row, 'Manifest start', row['start'], 'HOT' if start == 'WARM' else start)
    terrains = [entry['map']] if entry.get('map') else requires.get('terrains') or library.get('maps')
    terrain = _MAPS.get(row['theatre'], row['theatre'].lower())
    if terrains:
        terrains = [_MAPS.get(t, t.lower()) for t in terrains]
        _expect(row, 'Manifest terrain', terrain, terrain if terrain in terrains else ' or '.join(terrains))
    else:
        row['unverified'].append('No terrain specified.')
    if not row['players']:
        row['findings'].append('No playable Player or Client aircraft.')
    elif library.get('players') == 'SP':
        _expect(row, 'Single-player aircraft count', row['players'], 1)
    if entry.get('aircraft'):
        _expect(row, 'Manifest aircraft', row['aircraft'], entry['aircraft'])
    else:
        # Display labels may describe an add-on, or several alternative modules.
        modules = requires.get('modules') or []
        types = [m.split(' — ')[0] for m in modules]
        if row['aircraft'] and all(_module_matches(t, modules) for t in row['aircraft'].split(', ')):
            row['checks'].append(f"Required modules cover {row['aircraft']}.")
        elif types and row['aircraft'] and all(t in plane_map or t in helicopter_map for t in types):
            row['findings'].append(f"Required aircraft {', '.join(types)} exclude {row['aircraft']}.")
        else:
            row['unverified'].append('No exact aircraft ID match in the module labels.')


def _proud(row, pages, card, loading):
    """Read the numbered Proud Phantom campaign guide, separate from narrated M01."""
    n, title = row['number'], row['title']
    intro = pages[0] if pages else ''
    if 'second aircraft is AI except on 04, which is solo' in intro:
        _expect(row, 'Guide p. 1 AI wingmen', row['ai'], 0 if n == 4 else 1)
    else:
        row['unverified'].append('Guide crew rule unavailable.')
    if 'Nevada for 01–04 and Sinai for 05–18' in intro:
        _expect(row, 'Guide p. 1 theatre', row['theatre'], 'Nevada' if n <= 4 else 'SinaiMap')
    else:
        row['unverified'].append('Guide terrain assignments unavailable.')
    if 'F-4E Phantom II' in intro:
        _expect(row, 'Guide p. 1 variant', row['aircraft'], 'F-4E-45MC')
    else:
        row['unverified'].append('Guide aircraft evidence unavailable.')
    if 'independent single-player scenarios' in intro:
        row['continuity'].append('Standalone start. No result carryover promised by the guide.')
    prefix = f'FLIGHT {n:02} / '
    page = next(((i, text) for i, text in enumerate(pages, 1) if text.startswith(prefix)), None)
    if page:
        p, text = page
        row['guide_page'] = p
        header = text.partition(' PROUD PHANTOM /')[0]
        expected = f"{prefix}{row['date']} / {row['field'].upper()} / {row['start']} {title}"
        _expect(row, f'Guide p. {p} route header', expected, header)
        if row['context'] and row['context'] not in text:
            row['findings'].append(f'Guide p. {p} needs review against the manifest context.')
        if 'Skip the second pass' in text and 'civil twilight' in text:
            row['continuity'].append(f'Guide p. {p} allows skipping pass two. Confirm the daylight cutoff in DCS.')
        if 'End at 07 or continue via 08 to 09' in text:
            row['continuity'].append(f'Guide p. {p} ends offshore at 07 or via 08 to 09. Ignore the trailing landing for this exercise.')
    else:
        row['unverified'].append('No readable matching guide page.')
    stamp = row['start_time'].replace(':', '')[:4]
    if card and card[0].startswith('MISSION DATA CARD'):
        day = date.fromisoformat(row['date'])
        month = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()[day.month - 1]
        expected = (f"{day.day:02} {month} {day.year % 100:02} PP {n:02} / 1 {title} "
                    f"{row['flight']} FLIGHT {row['players'] + row['ai']}"
                    f" F-4E FIELD {row['field']} START {row['start']} LOCAL {stamp}")
        if expected.upper() in card[0].upper():
            row['checks'].append('Brief sheet 1 matches date, flight, size, field, start and local clock.')
        else:
            row['findings'].append('Brief sheet 1 disagrees with the date, title, flight, size, field, start or local clock.')
    else:
        row['unverified'].append('No readable matching data card.')
    if loading.startswith('PP '):
        expected = f"PP {n:02} / {title} {row['date']} {stamp} L {row['field']} {row['start']} {row['flight']}"
        if loading.upper().startswith(expected.upper()):
            row['checks'].append('Loading brief agrees on title, date, clock, field, start and flight.')
        else:
            row['findings'].append('Loading brief differs from the scheduled flight.')
    else:
        row['unverified'].append('Loading brief unavailable in the expected format.')


def _transition(row, previous, sequence):
    if previous is None:
        return
    label = f"{previous['number']:02} → {row['number']:02}"
    if row['number'] != previous['number'] + 1:
        row['findings'].append(f'{label} breaks the manifest sequence.')
    if row['pack_id'] == 'pp_campaign' and (previous['number'], row['number']) == (16, 17):
        row['continuity'].append(f'{label} resets the story. Sortie 16 closes the deployment. '
                                 'Sorties 17 and 18 are fictional alternate history.')
    if not row['date'] or not previous['date']:
        row['unverified'].append(f'{label} cannot be compared without both native missions.')
        return
    if (row['date'], row['start_time']) < (previous['date'], previous['start_time']):
        channel = 'findings' if sequence else 'continuity'
        row[channel].append(f'{label} goes back in scenario time. Confirm the intended order.')
    for key in ('theatre', 'aircraft', 'field', 'start'):
        if previous[key] and row[key] and previous[key] != row[key]:
            row['continuity'].append(f"{label} changes {key} from {previous[key]} to {row[key]}.")


def campaign(path):
    """Return manifest-order evidence. Missing evidence stays distinct from conflicting facts."""
    with ZipFile(path) as pack:
        if len(set(pack.namelist())) != len(pack.namelist()):
            raise ValueError('Duplicate pack member names would make the evidence ambiguous.')
        manifest = upgrade(json.loads(_read(pack, 'pack.json', MIB)))
        entries = manifest['syllabus']
        proud = manifest.get('id') == 'pp_campaign'
        pages = _pages(pack, (manifest.get('docs') or {}).get('guide'), 64) if proud else []
        results = []
        for index, entry in enumerate(entries, 1):
            files = entry.get('files') or {}
            row = dict(number=int(entry.get('n', index)), title=entry.get('label', entry.get('id', '')),
                       pack_id=manifest.get('id', ''), pack_version=manifest.get('version', ''),
                       context=entry.get('context_label', ''), date_precision=entry.get('date_precision', ''),
                       organization=(manifest.get('library') or {}).get('unit', ''),
                       sha256='', date='', start_time='', theatre='', aircraft='', flight='',
                       start='', field='', lead_radio='', players=0, ai=0, guide_page=None,
                       findings=[], unverified=[], checks=[], continuity=[])
            if proud:
                row['title'] = row['title'].split(' — ')[-1]
            try:
                raw = _read(pack, files['mission'], LIMIT)
                row['sha256'] = sha256(raw).hexdigest()
                native = _native(raw)
            except (KeyError, TypeError, ValueError, BadZipFile, OverflowError, AttributeError):
                row['unverified'].append('Missing or unsupported native mission. Check the pack member.')
            else:
                loading = native.pop('loading')
                row.update(native)
                _manifest(row, manifest, entry)
                if proud:
                    _proud(row, pages, _pages(pack, files.get('brief'), 1), loading)
                else:
                    row['unverified'].append('Guide and data card require separate review for this pack format.')
            _transition(row, results[-1] if results else None,
                        (manifest.get('library') or {}).get('sequence'))
            results.append(row)
        return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack')
    print(json.dumps(campaign(parser.parse_args().pack), ensure_ascii=False, indent=2))
