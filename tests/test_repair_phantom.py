"""Native Proud Phantom fixes. Set PHANTOM_PACK to audit a repaired .sspack."""
import io
import json
import os
from pathlib import Path
import zipfile

import pytest
from dcs import lua
from dcs.planes import F_4E_45MC

from missiongen import packfmt
from scripts.repair_phantom import BOMB, MAVERICK, NOTES, PRACTICE, _groups, repair_mission


@pytest.mark.parametrize("station,store", [(7, BOMB), (7, PRACTICE), (3, MAVERICK)])
def test_corrected_loads_are_native_phantom_stations(station, store):
    pylon = getattr(F_4E_45MC, f"Pylon{station}")
    assert (station, store) in [(x[0], x[1]["clsid"]) for x in vars(pylon).values()
                                if isinstance(x, tuple) and len(x) == 2]


def test_red_flag_repairs_both_aircraft_without_losing_resources():
    flight = {"units": {i: {"skill": skill, "payload": {"pylons": {}}}
                        for i, skill in enumerate(("Player", "High"), 1)},
              "route": {"points": {1: {"task": {"params": {"tasks": {1: {"key": "CAP"}}}}}}}}
    m = {"descriptionText": "intro", "coalition": {"blue": {"country": {
        1: {"plane": {"group": {1: flight}}}}}}}
    source = io.BytesIO()
    with zipfile.ZipFile(source, "w") as z:
        z.writestr("mission", lua.dumps(m, "mission"))
        z.writestr("l10n/DEFAULT/dictionary", lua.dumps({"intro": "Existing context"}, "dictionary"))
        z.writestr("KNEEBOARD/IMAGES/chart.png", b"keep")
    with zipfile.ZipFile(io.BytesIO(repair_mission(source.getvalue(), 1))) as z:
        m = lua.loads(z.read("mission").decode())["mission"]
        assert z.read("KNEEBOARD/IMAGES/chart.png") == b"keep"
        assert b"Existing context" in z.read("l10n/DEFAULT/dictionary")
        group = next(_groups(m, "blue", "plane"))
        assert group["task"] == "Ground Attack"
        assert not group["route"]["points"][1]["task"]["params"]["tasks"]
        assert [u["payload"]["pylons"][7]["CLSID"] for u in group["units"].values()] == [BOMB, BOMB]


# The original repair used prose. Current crew cards list a per-aircraft
# stores field followed by abbreviated checks, in both the .miz and the PDF.
STORES = {
    1: ("6 X MK-82", 7, BOMB),
    8: ("6 X BDU-33", 7, PRACTICE),
    12: ("6 X MK-82", 7, BOMB),
    13: ("1 X AGM-65A", 3, MAVERICK),
    18: ("6 X MK-82", 7, BOMB),
}
CHECKS = {
    1: ("TARGET • REVETMENT",),
    2: ("GUNS ONLY", "BELTED PEAK • FIRST SET", "COYOTE PK • SECOND SET"),
    8: ("BOMB CIRCLE A", "BOMB CIRCLE B", "STRAFE RUN-IN"),
    12: ("LIVE MK-82", "TEAM SCORE • 1 EACH / 2 MAX"),
    13: ("MAVERICK RUN 1 • LEAD", "MAVERICK RUN 2 • WINGMAN"),
    14: ("BLOCK ENTRY • FRIENDLY MIG-21", "NO ENGAGEMENT • HOLD FIRE"),
    18: ("LOW LEVEL ENTRY • FRIENDLY MIGS", "IP / TARGET"),
}


def crew_card(num, count, description, pdf):
    def lines(text):
        return [" ".join(line.upper().replace("×", "X").split()) for line in text.splitlines()]

    miz, card = lines(description), lines(pdf)
    expected = STORES[num][0] if num in STORES else "A/A"
    assert miz[0].startswith(f"PP {num:02} / "), miz[0]
    assert f"PP {num:02} / 1" in card[0], card[0]
    flight = [line for line in miz if line.startswith("LANCER 1 / ")]
    assert flight == [f"LANCER 1 / {count} F-4E / {expected}"], (num, flight)
    assert card[card.index("FLIGHT") + 1] == f"{count} F-4E", num
    assert card[card.index("EXERCISE STORES") + 1] == expected, num
    for cue in CHECKS.get(num, ()):
        assert any(cue in line for line in miz), (num, "mission", cue)
        assert any(cue in line for line in card), (num, "PDF", cue)


def test_red_flag_card_accepts_short_form_and_rejects_conflicting_stores():
    description = "PP 01 / RED FLAG\nLANCER 1 / 2 F-4E / 6 × MK-82\nTARGET • REVETMENT"
    card = "PP 01 / 1\nFLIGHT\n2 F-4E\nEXERCISE STORES\n6 x Mk-82\n01 TARGET • REVETMENT"
    crew_card(1, 2, description, card)
    with pytest.raises(AssertionError):
        crew_card(1, 2, description.replace("6 ×", "3 ×") + "\n6 × MK-82", card)
    with pytest.raises(AssertionError):
        crew_card(1, 2, description, card.replace("Mk-82", "BDU-33"))
    with pytest.raises(AssertionError):
        crew_card(1, 2, description, card.replace("REVETMENT", "BRIDGE"))


@pytest.mark.skipif(not os.getenv("PHANTOM_PACK"), reason="Requires authored campaign release")
def test_published_phantom_native_exercises():
    files = packfmt.read_archive(Path(os.environ["PHANTOM_PACK"]).read_bytes())
    manifest = json.loads(files["pack.json"])
    packfmt.verify(manifest, files)
    assert manifest["id"] == "pp_campaign" and len(manifest["syllabus"]) == 18
    modern = tuple(map(int, manifest["version"].split("."))) >= (1, 1, 0)
    for num, entry in enumerate(manifest["syllabus"], 1):
        names = entry["files"]
        with zipfile.ZipFile(io.BytesIO(files[names["mission"]])) as z:
            m = lua.loads(z.read("mission").decode())["mission"]
            dictionary = lua.loads(z.read("l10n/DEFAULT/dictionary").decode())["dictionary"]
        flight = next(g for g in _groups(m, "blue", "plane") if g["units"][1]["skill"] == "Player")
        description = dictionary[m["descriptionText"]]
        if modern:
            from pypdf import PdfReader
            first_page = PdfReader(io.BytesIO(files[names["brief"]])).pages[0]
            crew_card(num, len(flight["units"]), description, first_page.extract_text())
        elif num in NOTES:
            assert NOTES[num][1] in description
        pts = {p["name"]: p for p in flight["route"]["points"].values()}
        if num in STORES:
            _, station, store = STORES[num]
            assert len(flight["units"]) == 2
            for unit in flight["units"].values():
                assert unit["payload"]["pylons"][station]["CLSID"] == store
        if num in (1, 18):
            assert any((g["x"], g["y"]) == (pts["TARGET"]["x"], pts["TARGET"]["y"])
                       for g in _groups(m, "red", "static"))
        if num in (8, 12, 13):
            targets = [g for g in _groups(m, "red", "vehicle") if g["name"].startswith("Range ")]
            assert len(targets) == (3 if num == 8 else 2)
            if num == 12:
                for j,g in enumerate(targets, 1):
                    assert str(g["units"][1]["unitId"]) in m["trig"]["conditions"][j]
                    assert f"DictKey_PP12_{j}" in m["trig"]["actions"][j]
        if num in (2, 14, 18):
            groups = [g for g in _groups(m, "red" if num == 2 else "blue", "plane")
                      if g.get("lateActivation")]
            assert len(groups) == (2 if num == 2 else 1)
            for j,g in enumerate(groups, 1):
                assert g["units"][1]["type"] == ("F-5E-3" if num == 2 else "MiG-21Bis")
                assert f"a_activate_group({g['groupId']})" in m["trig"]["actions"][j]
                assert str(flight["units"][1]["unitId"]) in m["trig"]["conditions"][j]
            ai = groups[0]["route"]["points"][1]["task"]["params"]["tasks"][1]
            if num == 14:
                assert ai["params"]["action"]["params"] == {"name": 0, "value": 4}
            if num == 18:
                assert ai["id"] == "Escort" and ai["params"]["groupId"] == flight["groupId"]
