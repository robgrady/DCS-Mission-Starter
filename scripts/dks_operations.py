"""Build a campaign audit from a trusted pack and optional live DKS QA copies.

Use python -m scripts.dks_operations --help. Only --refresh contacts DKS.
The viewer accepts the summary JSON, never the operator's raw captures.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

from missiongen.packfmt import upgrade
from scripts.dks_bridge import connect
from scripts.dks_campaign import campaign
from scripts.dks_capture import refresh
from scripts.dks_plans import plans
from server.dks_review import review


def _clock(value):
    if value is None or value < 0:
        return None
    days, seconds = divmod(round(value), 86400)
    hours, rem = divmod(seconds, 3600)
    return f'{hours:02}:{rem//60:02}:{rem%60:02}' + (f' +{days}d' if days else '')


def _seconds(value):
    match = re.fullmatch(r'(\d{2}):([0-5]\d):([0-5]\d)(?: \+(\d+)d)?', value or '')
    if not match:
        return None
    h, m, s, days = map(int, match.groups('0'))
    return days * 86400 + h * 3600 + m * 60 + s


def _routes(local, data, issues):
    results = []
    flights = local['flights']
    groups = data['groups']
    if not flights or len(flights) != len(groups):
        raise ValueError('Playable group count differs.')
    for f in flights:
        candidate, = [x for x in groups if x['group']['name'] == f['name'] and x['group']['side'] == f['side']]
        group, timing = candidate['group'], candidate['timing']
        if (f['aircraft'] not in group['types'] or f['slots'] != group['units']
                or timing['group'] != f['name'] or not group['route']):
            raise ValueError('DKS crew, aircraft or route differs.')
        if timing['error']:
            issues.append(f"{f['name']} · timing constraints conflict.")
        if timing['timeReference'] != 'mission local time':
            issues.append(f"{f['name']} · route times are relative to activation.")
        points = []
        for i, (native, point, at) in enumerate(zip(f['points'], group['route'], timing['waypoints'], strict=True)):
            if (point['index'] != i or at['waypoint'] != i or
                    math.hypot(point['at']['x']-native['x'], point['at']['y']-native['y']) > 2):
                raise ValueError('Waypoint order or position differs.')
            if (abs(point['altM']-native['alt']) > 1 or abs(point['speedMps']-native['speed']) > .11):
                issues.append(f"{f['name']} · waypoint {i+1} speed or altitude differs.")
            absolute = timing['timeReference'] == 'mission local time'
            when = _seconds(at.get('eta')) if absolute else None
            elapsed = when - local['start'] if when is not None else None
            if elapsed is not None and elapsed >= 86400:
                issues.append(f"{f['name']} · {native['name']} falls more than a day after start in DKS. "
                              "Check landing speed and the brief before using that time.")
            if native['clock'] is not None and (when is None or abs(native['clock'] - when) > 2):
                issues.append(f"{f['name']} · {native['name']} has different or missing DKS timing.")
            points.append(dict(name=native['name'], native=_clock(native['clock']),
                               dks=at.get('eta') if absolute else None, elapsed=_clock(elapsed),
                               locked=bool(at['etaLocked'])))
        results.append(dict(name=f['name'], points=points))
    return results


def compare(row, local, data, preview):
    """Refuse to attach even a plausible-looking report to the wrong mission."""
    m = data['mission']
    if (m['theatre'], m['date'], m['start']) != (row['theatre'], row['date'], row['start_time']):
        raise ValueError('Different theatre, date or start.')
    if (any(v.get('revision', m['revision']) != m['revision'] for v in data.values() if isinstance(v, dict))
            or data['get_mission_timeline']['missionStart'] != m['start']):
        raise ValueError('Inconsistent DKS revision or start.')
    issues = []
    routes = _routes(local, data, issues)
    graph, files = data['get_trigger_graph'], data['list_mission_files']
    links, check = data['get_mission_links'], data['check_mission']
    if check['failed'] or check['notRun'] or check['truncated'] or check.get('unscannedScripts'):
        issues.append('DKS preflight was incomplete. Review in Mission Editor.')
    for problem in check['findings']:
        target = problem.get('target') or {}
        point = next((p.get('name') for pair in data['groups'] for p in pair['group']['route']
                      if target.get('pointId') and p.get('id') == target['pointId']), None)
        issues.append(' · '.join(str(x) for x in (problem['check'], problem.get('name'), point, problem['text']) if x))
    issues.extend(map(str, data['review_mission_design']['findings']))
    if data['get_mission_timeline']['clashes']:
        issues.append('Review the conflicts on the DKS mission timeline.')
    for field, label in (('missingObjects','missing references'), ('loops','loops'),
                         ('unscannedScripts','unscanned scripts')):
        if graph[field]:
            issues.append(f'Trigger graph · {len(graph[field])} {label}.')
    flags = [str(x['flag']) for x in graph['flags'] if x.get('readNeverSet')]
    if flags:
        issues.append('Check trigger flags read without a detected setter · ' + ', '.join(flags) +
                      '. Verify initial values and external scripts.')
    pages, triggers = len(files['kneeboardPages']), len(graph['triggers'])
    if pages != local['inspector']['pages'] or triggers != local['inspector']['triggers']:
        issues.append('Kneeboard page or trigger count differs from the original.')
    eligible = None
    if preview is not None:
        if ((m['name'], m['revision']) != (preview['name'], preview['revision'])
                or preview['theater'] != {'SinaiMap':'Sinai'}.get(m['theatre'], m['theatre'])
                or any(draft['input']['missionId'] != m.get('id') for draft in preview['drafts'])):
            raise ValueError('Plan and capture have different revisions or names.')
        eligible = sum(bool(f['eligible']) for f in preview['flights'])
        if eligible < len(routes):
            issues.append('Check package eligibility for each playable flight.')
    return dict(revision=m['revision'], captured=data['captured'], groups=len(routes), pages=pages,
                triggers=triggers, packages=len(links['packages']), turns=len(links['campaignTurns']),
                eligible=eligible, routes=routes), issues


def report(pack, evidence=None, previews=None):
    rows = campaign(pack)
    with ZipFile(pack) as z:
        manifest = upgrade(json.loads(z.read('pack.json')))
        for row, entry in zip(rows, manifest['syllabus'], strict=True):
            row.update(issues=[], native=[], dks=None)
            if not row['sha256']:
                continue
            payload = z.read(entry['files']['mission'])
            if hashlib.sha256(payload).hexdigest() != row['sha256']:
                raise ValueError('Pack changed during review.')
            local = review(payload)
            row['native'] = [f"{i['area']} · {i['flight']} · {i['message']}" for i in local['inspector']['findings']]
            if evidence is None:
                continue
            try:
                stem = f"{row['number']:02}"
                data = json.loads((evidence / (stem+'.json')).read_text())
                options = json.loads((previews / (stem+'.plan.json')).read_text()) if previews else None
                row['dks'], row['issues'] = compare(row, local, data, options)
            except (OSError, KeyError, IndexError, TypeError, ValueError):
                row['unverified'].append('Missing, stale or inconsistent DKS evidence. Recheck this mission.')
    stamps = [r['dks']['captured'] for r in rows if r['dks']]
    return dict(format='sortiestarter.dks-audit.v1', label=manifest['label'], version=manifest['version'],
                captured=max(stamps) if stamps else datetime.now(timezone.utc).isoformat(timespec='seconds'),
                source='DKS MCP' if stamps else 'Local files', sorties=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('pack',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--evidence',type=Path,help='Local capture directory. Use an empty directory with --refresh.')
    p.add_argument('--previews',type=Path,help='Existing local DKS preview directory')
    p.add_argument('--refresh',metavar='PRIVATE_PREFIX',help='Query numbered private copies using the local DKS connection')
    p.add_argument('--wing',help='Also prepare unsaved package previews for this wing')
    args = p.parse_args()
    if args.output.exists():
        p.error('Choose a new output file.')
    if args.refresh:
        if not args.evidence or args.previews or args.evidence.exists() and any(args.evidence.iterdir()):
            p.error('Use --evidence with a fresh directory for a new capture. Omit --previews.')
        with connect() as conn:
            refresh(conn, args.refresh, [r['number'] for r in campaign(args.pack)], args.evidence)
            if args.wing:
                plans(conn,args.wing,args.refresh,args.evidence)
                args.previews = args.evidence
    elif args.wing or args.previews and not args.evidence:
        p.error('--wing needs --refresh. Existing --previews need --evidence.')
    audit = report(args.pack, args.evidence, args.previews)
    with args.output.open('x',encoding='utf-8') as out:
        json.dump(audit, out, ensure_ascii=False, indent=2, allow_nan=False)
    matched = sum(r['dks'] is not None for r in audit['sorties'])
    print('DKS captures matched',matched,'of',len(audit['sorties']))
    if args.evidence and matched != len(audit['sorties']):
        raise SystemExit(2)


if __name__ == '__main__':
    main()
