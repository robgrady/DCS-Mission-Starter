"""Operator tests. No network, account or write-capable DKS client needed."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts.dks_bridge import Connection, DKSError
from scripts.dks_capture import private_copies
from scripts.dks_operations import _routes, _seconds, _clock, compare
from scripts.dks_plans import plans
from server.app import app


class QA:
    tools = {'create_package_from_mission'}
    def __init__(self):
        self.writes = []
        self.wing = dict(name='QA',id='wing',canEdit=True)
        self.mission = dict(id='m',name='Demo01',theatre='SinaiMap',revision=3,mine=True,sharedWith=None)
        self.draft = dict(name='Demo01',revision=3,theater='Sinai',canRequestCreation=True,packages=[],
                          flights=[dict(leadKey='a',side='blue',eligible=True)],
                          drafts=[dict(side='blue',input=dict(missionId='m',revision=3,squadronId='wing',
                          flights=[dict(leadKey='a')],another=True))])
        self.matches = [self.mission]

    def read(self,tool,**args):
        if tool == 'list_designs':
            return {'squadrons':[self.wing]}
        if tool == 'list_missions':
            return dict(missions=self.matches)
        if tool == 'get_planning_context':
            assert args == dict(squadronId='wing',theater='Sinai')
            return {}
        assert tool == 'get_mission_plan_options'
        return self.draft

    def _invoke(self,tool,args):
        self.writes.append((tool,args))
        return {'created':True}


def test_package_is_preview_only_until_an_exact_save(tmp_path):
    c = QA()
    plans(c,'QA','Demo',tmp_path)
    assert not c.writes and json.loads((tmp_path/'01.plan.json').read_text()) == c.draft
    plans(c,'QA','Demo',tmp_path,save_number=1)
    assert c.writes == [('create_package_from_mission',dict(missionId='m',revision=3,
           squadronId='wing',name='Demo01',flights=[dict(leadKey='a')],includeBriefing=False))]


@pytest.mark.parametrize('condition',['stale','wing','duplicate','denied','linked','shared','ineligible','bad_id'])
def test_plan_guards(tmp_path, condition):
    c = QA()
    if condition == 'ineligible':
        c.draft['flights'][0]['eligible'] = False
    if condition == 'bad_id':
        c.draft['drafts'][0]['input']['missionId'] = 'other'
    if condition == 'linked':
        c.draft['packages'].append({'id':'active'})
    plans(c,'QA','Demo',tmp_path)
    if condition == 'stale':
        c.draft['revision'] += 1
    if condition == 'wing':
        c.wing['name'] = 'other'
    if condition == 'duplicate':
        c.matches.append(dict(c.mission,id='other'))
    if condition == 'denied':
        c.wing['canEdit'] = False
    if condition == 'shared':
        c.mission['sharedWith'] = 'group'
    with pytest.raises(DKSError):
        plans(c,'QA','Demo',tmp_path,save_number=1)
    assert not c.writes


def test_reject_absent_privacy_annotation_or_unrelated_operations():
    c = QA()
    del c.mission['sharedWith']
    with pytest.raises(DKSError):
        private_copies(c,'Demo')
    conn = Connection.__new__(Connection)
    conn.tools = {'get_mission':{}, 'edit_mission':{'annotations':{'readOnlyHint':True}}}
    for name in ('get_mission','edit_mission','share_mission','delete_mission'):
        with pytest.raises(DKSError):
            conn.read(name)
    with pytest.raises(DKSError):
        conn._invoke('delete_mission',{})


def test_day_overflow_and_mismatched_waypoints():
    assert _seconds('02:00:00 +2d') == 180000
    assert _clock(180000) == '02:00:00 +2d'
    assert _seconds('03:80:33') is _clock(None) is None
    point = dict(name='Gate',x=1,y=2,alt=100,speed=40,clock=10)
    local = dict(start=0,flights=[dict(side='blue',name='One',aircraft='Jet',slots=1,points=[point])])
    group = dict(name='One',side='blue',units=1,types=['Jet'],route=[dict(index=0,
                 at=dict(x=1,y=2),altM=100,speedMps=40)])
    timing = dict(group='One',timeReference='mission local time',error=None,
                  waypoints=[dict(waypoint=0,eta='01:00:00 +2d',etaLocked=False)])
    remote = dict(groups=[dict(group=group,timing=timing)])
    issues = []
    route, = _routes(local,remote,issues)
    assert route['points'][0]['native'] == '00:00:10'
    assert route['points'][0]['elapsed'] == '01:00:00 +2d'
    assert len(issues) == 2
    point['x'] += 20
    with pytest.raises(ValueError):
        _routes(local,remote,[])
    with pytest.raises(ValueError,match='Different theatre'):
        compare(dict(date='2011',theatre='Nevada',start_time='07:00:00'),local,
                dict(mission=dict(date='2011',theatre='SinaiMap',start='07:00:00')),None)


def test_public_example_is_sanitized_and_versioned(monkeypatch):
    monkeypatch.setenv('GA_MEASUREMENT_ID', 'G-ABCDE12345')
    with TestClient(app) as client:
        page = client.get('/dks-inspector')
        assert page.status_code == 200 and '{{' not in page.text
        landing = client.get('/').text
        assert 'href="/dks-inspector"' in landing
        assert 'G-ABCDE12345' in landing and 'googletagmanager' not in page.text
        assert "connect-src 'self'" in page.headers['content-security-policy']
        res = client.get('/assets/dks-proud-phantom.json')
    rows = res.json()['sorties']
    assert [r['number'] for r in rows] == list(range(1,19))
    assert sum(len(s['checks']) for s in rows) == 180
    assert sum(s['dks']['pages'] for s in rows) == 90
    assert all(r['dks']['eligible']==1 and not r['findings'] for r in rows)
    for word in ('missionId','squadronId','https://',str(Path.home()),'uploadUrl','owner','PP114-QA-'):
        assert word not in res.text
