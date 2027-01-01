"""Prepare local DKS flight package drafts. A saved DKS package is wing-shared.

Local operator tool only. An explicit confirmation is required per wing and
sortie. Never forwards arbitrary JSON edits or requests a second package.
"""
import argparse
import json
from pathlib import Path

from scripts.dks_bridge import DKSError, connect
from scripts.dks_capture import private_copies


def prepare(conn, item, wing, contexts):
    # Mission Editor stores the DCS terrain ID. Plan uses its display name.
    theater = {'SinaiMap':'Sinai'}.get(item['theatre'], item['theatre'])
    key = (wing['id'], theater)
    if key not in contexts:
        conn.read('get_planning_context', squadronId=wing['id'], theater=theater)
        contexts.add(key)
    options = conn.read('get_mission_plan_options', missionId=item['id'], squadronId=wing['id'])
    if (options['revision'] != item['revision'] or options['name'] != item['name']
            or options['theater'] != theater):
        raise DKSError('Mission changed or the plan belongs to a different mission.')
    return options


def save(conn, item, wing, options, side):
    if 'create_package_from_mission' not in conn.tools or not wing.get('canEdit'):
        raise DKSError('Design editing unavailable for this wing.')
    if options['packages'] or not options['canRequestCreation']:
        raise DKSError('A linked package exists or creation is unavailable. Inspect the DKS plan.')
    draft, = [d['input'] for d in options['drafts'] if d['side'] == side]
    if (draft['missionId'],draft['revision'],draft['squadronId']) != (item['id'],item['revision'],wing['id']):
        raise DKSError('Stale mission, wing or revision.')
    eligible = {f['leadKey'] for f in options['flights'] if f['eligible'] and f['side'] == side}
    keys = [f['leadKey'] for f in draft['flights']]
    if not eligible or set(keys) != eligible or len(keys) != len(eligible):
        raise DKSError('Flight selection needs manual review.')
    args = dict(missionId=item['id'], squadronId=wing['id'], revision=item['revision'],
                name=item['name'], flights=[dict(leadKey=k) for k in keys], includeBriefing=False)
    return conn._invoke('create_package_from_mission', args)


def plans(conn, wing_name, prefix, folder, *, save_number=None, side='blue'):
    wings = conn.read('list_designs')['squadrons']
    matching = [w for w in wings if w['name'] == wing_name]
    if len(matching) != 1:
        raise DKSError('Choose one exact, unambiguous DKS wing name.')
    wing = matching[0]
    copies = private_copies(conn, prefix)
    if not copies or save_number is not None and save_number not in copies:
        raise DKSError('No matching private missions.')
    folder.mkdir(exist_ok=True, parents=True)
    contexts = set()
    for number in sorted(copies) if save_number is None else [save_number]:
        item = copies[number]
        path = folder / f'{number:02}.plan.json'
        options = prepare(conn, item, wing, contexts)
        if save_number is not None:
            saved = json.loads(path.read_text())
            if saved != options:
                raise DKSError('DKS preview has changed. Review a fresh draft before saving.')
            response = save(conn, item, wing, options, side)
            print('Created' if response.get('created') else 'Returned existing plan',item['name'])
            return
        with path.open('x') as out:
            json.dump(options, out, indent=2)
        print(item['name'], len(options['drafts']), 'drafts', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('prefix')
    parser.add_argument('folder',type=Path)
    parser.add_argument('--wing',required=True)
    parser.add_argument('--share-sortie',type=int,help='Number of one previously reviewed sortie')
    parser.add_argument('--side',choices=['blue','red'],default='blue')
    parser.add_argument('--confirm-wing',help='Repeat the exact wing name to create a wing-visible package')
    args = parser.parse_args()
    if args.share_sortie is not None and args.confirm_wing != args.wing:
        parser.error('Saving a package shares it with the wing. Repeat its name in --confirm-wing.')
    with connect() as conn:
        plans(conn,args.wing,args.prefix,args.folder,save_number=args.share_sortie,side=args.side)
