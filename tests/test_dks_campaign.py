"""SimTeam's offline evidence checks use only miniature authored archives."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from dcs import lua
from reportlab.pdfgen.canvas import Canvas

from scripts.dks_campaign import campaign


def _zip(**files):
    raw = BytesIO()
    with ZipFile(raw, 'w') as out:
        for name, contents in files.items():
            out.writestr(name, contents)
    return raw.getvalue()


def _mission(day=3, skill='Player', theatre='SinaiMap', wingman=True):
    units = {1: {'type': 'F-4E-45MC', 'skill': skill, 'callsign': {'name': 'Enfield11'}}}
    if wingman:
        units[2] = {'type': 'F-4E-45MC', 'skill': 'High'}
    group = dict(name='LANCER 1', units=units, route={'points': {
        2: {'type': 'Land', 'airdromeId': 18},
        1: {'type': 'TakeOffParkingHot', 'airdromeId': 18}}})
    mission = dict(start_time=18000, theatre=theatre, date=dict(Year=1980, Month=10, Day=day),
                   coalition=dict(blue=dict(country={1: dict(plane=dict(group={1: group}))})),
                   descriptionText='DictKey_1')
    text = 'PP 16 / TEST 1980-10-03 0500 L CAIRO WEST HOT LANCER 1'
    return _zip(mission=lua.dumps(mission, 'mission'), **{
        'l10n/DEFAULT/dictionary': lua.dumps({'DictKey_1': text}, 'dictionary')})


def _pack(entries, *, name='example', **files):
    manifest = dict(format=2, id=name, version='1.1.4', docs={'guide': 'guide.pdf'},
                    library={'players': 'SP', 'sequence': True}, requires={'terrains': ['sinai'], 'modules': ['F-4E-45MC']},
                    syllabus=entries)
    return BytesIO(_zip(**{'pack.json': json.dumps(manifest)}, **files))


def _entry(n, label='Test', **kw):
    return dict(n=n, label=label, files=dict(mission=f'{n}.miz', brief=f'{n}.pdf'), **kw)


def _pdf(*texts):
    raw = BytesIO()
    canvas = Canvas(raw)
    for text in texts:
        canvas.drawString(10, 800, text)
        canvas.showPage()
    canvas.save()
    return raw.getvalue()


def test_guide_card_and_native_agree_and_story_restarts_after_egress():
    guide = _pdf('Use Nevada for 01–04 and Sinai for 05–18. F-4E Phantom II. '
                 'The second aircraft is AI except on 04, which is solo. All are independent single-player scenarios.',
                 'FLIGHT 16 / 1980-10-03 / CAIRO WEST / HOT Test PROUD PHANTOM / F-4E '
                 'End at 07 or continue via 08 to 09.')
    card = _pdf('MISSION DATA CARD 03 OCT 80 PP 16 / 1 TEST LANCER 1 '
                'FLIGHT 2 F-4E FIELD CAIRO WEST START HOT LOCAL 0500')
    first = _mission()
    source = _pack([_entry(16, scenario_date='1980-10-03'), _entry(17)], name='pp_campaign',
                   **{'16.miz': first, '17.miz': _mission(4), 'guide.pdf': guide, '16.pdf': card})
    original = source.getvalue()
    a, b = campaign(source)
    assert a['sha256'] == sha256(first).hexdigest() and source.getvalue() == original
    assert a['guide_page'] == 2 and not a['findings'] and not a['unverified']
    assert a['start'] == 'HOT' and a['start_time'] == '05:00:00'
    assert a['flight'] == 'LANCER 1' and a['lead_radio'] == 'Enfield11'
    assert any('offshore' in item for item in a['continuity'])
    assert any('16 → 17' in item and 'fictional' in item for item in b['continuity'])
    assert b['unverified'] and not b['guide_page']
    assert json.loads(json.dumps(a)) == a


def test_declared_mismatch_is_not_missing_evidence():
    a, b = campaign(_pack([_entry(1, scenario_date='1980-09-01', start='cold', aircraft='F-14B'),
                           _entry(2)], **{'1.miz': _mission(), '2.miz': _mission(2, theatre='Nevada')}))
    assert len(a['findings']) == 3
    assert any('date' in issue for issue in b['unverified'])
    assert any('goes back' in issue for issue in b['findings'])
    assert any('terrain' in issue for issue in b['findings'])
    assert any('changes theatre' in change for change in b['continuity'])
    assert not any('fictional' in change for change in b['continuity'])


def test_absent_member_and_unsupported_lua_cannot_silently_pass_or_skip_rows():
    a, b, c = campaign(_pack([_entry(1), _entry(2), _entry(3)], **{
        '2.miz': _zip(mission='mission = {}; run_script()'), '3.miz': _mission(skill='High')}))
    assert not a['sha256'] and a['unverified'] and not a['checks']
    assert b['sha256'] and b['unverified'] and not b['checks']
    assert c['players'] == 0 and any('No playable' in issue for issue in c['findings'])


def test_wrong_card_and_solo_guide_promise_are_detected():
    guide = _pdf('The second aircraft is AI except on 04, which is solo.',
                 'FLIGHT 04 / 1980-10-03 / NELLIS / AIR Test PROUD PHANTOM / F-4E')
    row, = campaign(_pack([_entry(4)], name='pp_campaign', **{
        '4.miz': _mission(), 'guide.pdf': guide, '4.pdf': _pdf('MISSION DATA CARD 06 DEC 80 PP 01')}))
    assert any('AI wingmen' in issue for issue in row['findings'])
    assert any('Brief sheet 1' in issue for issue in row['findings'])
    assert any('Guide p. 2' in issue for issue in row['findings'])


def test_display_names_use_the_same_variant_as_the_pack_builder():
    from scripts.dks_campaign import _module_matches

    assert _module_matches('FA-18C_hornet', ['FA-18C — Hornet'])
    assert _module_matches('F-16C_50', ['F-16C-50 — Viper'])
    assert not _module_matches('F-16A', ['F-16C-50 — Viper'])


def test_format_one_missing_claims_and_reversed_timing_are_informational():
    legacy = dict(format=1, events=[{'miz': 'a.miz'}, {'miz': 'b.miz'}])
    raw = _zip(**{'pack.json': json.dumps(legacy), 'a.miz': _mission(), 'b.miz': _mission(2)})
    a, b = campaign(BytesIO(raw))
    assert [a['number'], b['number']] == [1, 2]
    assert not a['findings'] and not b['findings']
    assert a['unverified'] and any('goes back' in note for note in b['continuity'])
