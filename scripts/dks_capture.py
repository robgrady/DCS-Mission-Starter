"""Read only private, owned DKS QA copies into an operator-local evidence directory."""
import json
from datetime import datetime, timezone
from pathlib import Path
import re

from scripts.dks_bridge import DKSError


def private_copies(conn, prefix):
    if not re.fullmatch(r'[A-Za-z0-9_ .-]{3,60}', prefix):
        raise ValueError('Give a distinct name prefix, followed in DKS by a two-digit sortie number.')
    by_number = {}
    for item in conn.read('list_missions', query=prefix)['missions']:
        name = item['name']
        if not re.fullmatch(re.escape(prefix) + r'[0-9]{2,3}', name):
            continue
        if item.get('mine') is not True or item.get('sharedWith', 'missing') not in (None, []):
            raise DKSError('Only private, operator-owned missions are eligible.')
        number = int(name[len(prefix):])
        if number in by_number:
            raise DKSError(f'Multiple matches for sortie {number}. Use a unique prefix.')
        by_number[number] = item
    return by_number


def capture(conn, item):
    record = {'captured': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'server': conn.version,
              'mission': {k: item[k] for k in ('id', 'name', 'revision', 'theatre')}}
    def read(tool, **args):
        answer = conn.read(tool, missionId=item['id'], **args)
        if answer.get('revision', item['revision']) != item['revision']:
            raise DKSError('Mission changed during review. Run the capture again.')
        return answer

    overview = read('get_mission')
    if overview['id'] != item['id'] or overview['name'] != item['name'] or overview['theatre'] != item['theatre']:
        raise DKSError('DKS mission identity changed.')
    record['mission'].update(date=overview['date'], start=overview['startTime'])
    for tool in ('review_mission_design', 'get_mission_timeline', 'get_trigger_graph',
                 'list_mission_files', 'get_mission_links', 'check_mission'):
        record[tool] = read(tool)
    flights = [f for f in record['review_mission_design']['flights'] if f['clients'] or f['players']]
    record['groups'] = []
    for f in flights:
        group = read('get_group', group=f['name'])['group']
        if group['id'] != f['id']:
            raise DKSError('Ambiguous group identity.')
        timing = read('get_route_timing', group=f['name'])
        record['groups'].append({'group':group, 'timing':timing})
    read('get_mission')  # Catch concurrent updates during the route queries.
    return record


def refresh(conn, prefix, numbers, destination):
    copies = private_copies(conn, prefix)
    folder = Path(destination)
    folder.mkdir(exist_ok=True, parents=True)
    missing = []
    for number in numbers:
        if number not in copies:
            missing.append(number)
            continue
        item = copies[number]
        data = capture(conn, item)
        path = folder / f'{number:02}.json'
        with path.open('x', encoding='utf-8') as out:
            json.dump(data, out, ensure_ascii=False)
        print('Read', item['name'], 'revision',item['revision'], flush=True)
    if missing:
        raise DKSError(f'Missing private copies for {missing}. No other missions substituted.')
