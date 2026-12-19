"""Reviewed native contracts pin seeded parking, stores, triggers and documents.

v1.108.3 intentionally corrects dated content and base nationality. The
pre-refactor v1.108.2 facts and field-level review are retained in release
evidence; these hashes now pin the reviewed historical-content release.

v1.114.0 adds bounded historical reading links and their presentation stats.
All eight native group/route/trigger/weather/drawing contracts were compared
with the prior release; old briefing text is retained after removing only the
new reading block. Evidence: outputs/releases/1.114.0/native-contract-review.json.

v1.128.0 adds Afghanistan provenance notes and sources. The two affected
contracts differ only in historical context and the embedded briefing dictionary.

The exercise briefing correction changes only l10n/DEFAULT/dictionary in all
eight cases. No native placement, route, trigger, or support changes.
"""
import hashlib
import json
from pathlib import Path
import pytest
from missiongen import __version__, Recipe, generate
from scripts.audit_library import inspect_archive

BASELINES=json.loads((Path(__file__).parent/'fixtures/placement-contracts.json').read_text())

@pytest.mark.parametrize('baseline',BASELINES,ids=lambda b:b['recipe'].get('template') or b['recipe']['map'])
def test_seeded_native_content_matches_the_reviewed_release_contract(baseline,tmp_path):
    recipe=Recipe.from_dict(baseline['recipe']); path=tmp_path/'m.miz'
    result=generate(recipe,str(path))
    # The historic projection predates the additive flight-count presentation
    # field. Its native roles/counts are checked against emitted units in
    # test_readiness; keep every pre-existing stat and native resource pinned.
    stats = dict(result['stats'])
    stats.pop('flight_counts', None)
    facts=json.loads(json.dumps({'stats':stats,'warnings':result['warnings'],
                                 'mission':inspect_archive(path)},default=str))
    briefing = facts['mission']['embedded_text']['l10n/DEFAULT/dictionary']
    assert 'This is a STARTER,' not in briefing
    if recipe.start in ('air', 'runway'):
        assert 'parked and ready' not in briefing
        assert 'set it before you taxi' not in briefing
    text=json.dumps(facts,sort_keys=True).replace(__version__,'<release>')
    assert hashlib.sha256(text.encode()).hexdigest() == baseline['sha256'], (
        'Native mission facts changed; investigate before updating the reviewed release baseline')


def test_published_exercise_repair_preserves_native_files_and_authored_text():
    from io import BytesIO
    from zipfile import ZipFile
    from scripts.repair_briefings import repair_briefing
    from dcs import lua

    source = BytesIO()
    dictionary = "l10n/DEFAULT/dictionary"
    text = """dictionary = { ["intro"] = ">> YOUR FLIGHT: F-4E at Cairo West, air start. It's parked and ready — click Fly, or find it in the Mission Editor.\\
This is a STARTER, not a scripted mission: the theater is dressed, air\\
defenses are up, and tanker/AWACS are on station - but there are NO\\
objectives, tasking or waypoints (no A/A, A/G, SEAD packages). Take off\\
and free-fly, or open it in the Mission Editor and build your mission on top.\\
\\
Home plate: Cairo West\\
Altimeter (QNH): 30.12 inHg - set it before you taxi.\\
Join the tanker.", ["other"] = "Exercise 1" }"""
    with ZipFile(source, "w") as z:
        z.writestr(dictionary, text)
        z.writestr("mission", b"mission = {}")
        z.writestr("KNEEBOARD/IMAGES/01.png", b"image")
    result = repair_briefing(source.getvalue())
    assert repair_briefing(result) == result
    with ZipFile(BytesIO(result)) as z:
        assert z.read("mission") == b"mission = {}"
        assert z.read("KNEEBOARD/IMAGES/01.png") == b"image"
        strings = lua.loads(z.read(dictionary).decode())["dictionary"]
        assert strings["other"] == "Exercise 1"
        assert strings["intro"].splitlines() == [
            ">> YOUR FLIGHT: F-4E, airborne. Home field is Cairo West.",
            "Home plate: Cairo West", "Altimeter (QNH): 30.12 inHg", "Join the tanker."]
